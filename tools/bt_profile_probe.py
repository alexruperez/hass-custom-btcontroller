#!/usr/bin/env python3
"""Probe Bluetooth profile details for a target controller MAC.

This script combines:
- local macOS discovery hints (system_profiler + optional BLE advertisement scan), and
- remote SteamOS host introspection (bluetoothctl/sdptool/device info files)

It prints a JSON report suitable for deciding deterministic filter rules.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shlex
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MAC_RE = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")
TOKEN_LINE_RE = re.compile(r'^(IP|USER|PASS)="(.*)"$')
UUID_LINE_RE = re.compile(r"UUID:\s+([^\(]+)\(([^\)]+)\)")
SERVICE_NAME_RE = re.compile(r"Service Name:\s*(.+)")
SERVICE_ID_RE = re.compile(r"Service RecHandle:\s*(0x[0-9a-fA-F]+)")


@dataclass(slots=True)
class SteamCredentials:
    ip: str
    user: str
    password: str


def normalize_mac(mac: str) -> str:
    """Normalize MAC and validate format."""
    candidate = mac.strip().upper().replace("-", ":")
    if not MAC_RE.match(candidate):
        raise ValueError(f"Invalid MAC format: {mac}. Use AA:BB:CC:DD:EE:FF")
    return candidate


def read_token_file(path: Path) -> SteamCredentials:
    """Parse SteamOS token file with IP/USER/PASS entries."""
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = TOKEN_LINE_RE.match(line)
        if match:
            values[match.group(1)] = match.group(2)

    missing = [k for k in ("IP", "USER", "PASS") if not values.get(k)]
    if missing:
        raise ValueError(
            f"Token file missing required fields: {', '.join(missing)} in {path}"
        )

    return SteamCredentials(
        ip=values["IP"],
        user=values["USER"],
        password=values["PASS"],
    )


def run_cmd(cmd: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    """Run command and return completed process."""
    return subprocess.run(
        cmd,
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )


def collect_system_profiler(mac: str) -> dict[str, Any]:
    """Collect macOS system_profiler Bluetooth data for target MAC if present."""
    cmd = ["system_profiler", "SPBluetoothDataType", "-json"]
    proc = run_cmd(cmd)
    if proc.returncode != 0:
        return {
            "ok": False,
            "error": proc.stderr.strip() or "system_profiler failed",
        }

    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return {"ok": False, "error": f"Invalid JSON from system_profiler: {exc}"}

    text_blob = json.dumps(payload)
    found = mac in text_blob.upper()
    return {
        "ok": True,
        "target_mac_found": found,
        "raw": payload,
    }


async def collect_ble_advertisements(mac: str, seconds: int) -> dict[str, Any]:
    """Collect BLE advertisement details via bleak if available."""
    try:
        from bleak import BleakScanner
    except Exception as exc:
        return {
            "ok": False,
            "error": f"bleak unavailable: {exc}",
        }

    seen: list[dict[str, Any]] = []
    done = asyncio.Event()

    def _detection_callback(device, advertisement_data) -> None:
        address = (getattr(device, "address", "") or "").upper()
        if address != mac:
            return

        seen.append(
            {
                "address": address,
                "name": getattr(device, "name", None),
                "rssi": getattr(device, "rssi", None),
                "service_uuids": sorted(advertisement_data.service_uuids or []),
                "manufacturer_data": {
                    str(k): v.hex()
                    for k, v in (advertisement_data.manufacturer_data or {}).items()
                },
                "service_data": {
                    k: v.hex() for k, v in (advertisement_data.service_data or {}).items()
                },
                "tx_power": advertisement_data.tx_power,
                "local_name": advertisement_data.local_name,
                "platform_data": [str(x) for x in (advertisement_data.platform_data or ())],
            }
        )
        done.set()

    scanner = BleakScanner(detection_callback=_detection_callback)

    try:
        await scanner.start()
        try:
            await asyncio.wait_for(done.wait(), timeout=seconds)
        except asyncio.TimeoutError:
            pass
    finally:
        await scanner.stop()

    return {
        "ok": True,
        "target_mac_seen": bool(seen),
        "samples": seen,
    }


def parse_bluetoothctl_info(output: str) -> dict[str, Any]:
    """Parse selected fields from bluetoothctl info output."""
    result: dict[str, Any] = {
        "name": None,
        "alias": None,
        "paired": None,
        "trusted": None,
        "blocked": None,
        "connected": None,
        "legacy_pairing": None,
        "modalias": None,
        "uuids": [],
    }

    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.startswith("Name:"):
            result["name"] = line.split(":", 1)[1].strip()
        elif line.startswith("Alias:"):
            result["alias"] = line.split(":", 1)[1].strip()
        elif line.startswith("Paired:"):
            result["paired"] = line.endswith("yes")
        elif line.startswith("Trusted:"):
            result["trusted"] = line.endswith("yes")
        elif line.startswith("Blocked:"):
            result["blocked"] = line.endswith("yes")
        elif line.startswith("Connected:"):
            result["connected"] = line.endswith("yes")
        elif line.startswith("LegacyPairing:"):
            result["legacy_pairing"] = line.endswith("yes")
        elif line.startswith("Modalias:"):
            result["modalias"] = line.split(":", 1)[1].strip()
        else:
            uuid_match = UUID_LINE_RE.search(line)
            if uuid_match:
                result["uuids"].append(
                    {
                        "name": uuid_match.group(1).strip(),
                        "uuid": uuid_match.group(2).strip(),
                    }
                )

    return result


def parse_sdptool(output: str) -> dict[str, Any]:
    """Parse service names and record handles from sdptool browse output."""
    services: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for raw_line in output.splitlines():
        line = raw_line.rstrip()

        name_match = SERVICE_NAME_RE.search(line)
        if name_match:
            current = {"service_name": name_match.group(1).strip(), "handle": None}
            services.append(current)
            continue

        handle_match = SERVICE_ID_RE.search(line)
        if handle_match and current is not None:
            current["handle"] = handle_match.group(1)

    return {"services": services}


def run_steamos_probe(creds: SteamCredentials, mac: str) -> dict[str, Any]:
    """Collect Bluetooth profile details from SteamOS over SSH."""
    remote_script = f"""
set -eu
MAC={shlex.quote(mac)}
echo '=== BLUETOOTHCTL_INFO ==='
bluetoothctl info "$MAC" || true
echo '=== SDPTOOL_BROWSE ==='
sdptool browse "$MAC" || true
echo '=== DEVICE_INFO_FILES ==='
for f in /var/lib/bluetooth/*/$MAC/info; do
  if [ -f "$f" ]; then
    echo "--- $f ---"
    cat "$f"
  fi
done
""".strip()

    cmd = [
        "sshpass",
        "-e",
        "ssh",
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "UserKnownHostsFile=/dev/null",
        f"{creds.user}@{creds.ip}",
        remote_script,
    ]

    env = os.environ.copy()
    env["SSHPASS"] = creds.password
    proc = run_cmd(cmd, env=env)

    if proc.returncode != 0:
        return {
            "ok": False,
            "returncode": proc.returncode,
            "stderr": proc.stderr.strip(),
            "stdout": proc.stdout.strip(),
        }

    stdout = proc.stdout
    sections = {
        "bluetoothctl": "",
        "sdptool": "",
        "device_info": "",
    }

    current = None
    for line in stdout.splitlines():
        if line.strip() == "=== BLUETOOTHCTL_INFO ===":
            current = "bluetoothctl"
            continue
        if line.strip() == "=== SDPTOOL_BROWSE ===":
            current = "sdptool"
            continue
        if line.strip() == "=== DEVICE_INFO_FILES ===":
            current = "device_info"
            continue
        if current:
            sections[current] += line + "\n"

    bluetoothctl_parsed = parse_bluetoothctl_info(sections["bluetoothctl"])
    sdptool_parsed = parse_sdptool(sections["sdptool"])

    hid_hits = []
    for item in bluetoothctl_parsed.get("uuids", []):
        uuid = item.get("uuid", "").lower()
        if uuid in {"1812", "00001812-0000-1000-8000-00805f9b34fb"}:
            hid_hits.append(item)

    return {
        "ok": True,
        "parsed": {
            "bluetoothctl": bluetoothctl_parsed,
            "sdptool": sdptool_parsed,
            "hid_profile_detected": bool(hid_hits),
            "hid_matches": hid_hits,
        },
        "raw": sections,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe Bluetooth profiles for a target MAC")
    parser.add_argument("--mac", required=True, help="Target MAC address (AA:BB:CC:DD:EE:FF)")
    parser.add_argument(
        "--steamos-token-file",
        default="/Users/nijssen/Tokens/steamos.txt",
        help="Path to SteamOS token file with IP/USER/PASS",
    )
    parser.add_argument(
        "--skip-steamos",
        action="store_true",
        help="Skip SteamOS SSH probe",
    )
    parser.add_argument(
        "--skip-local",
        action="store_true",
        help="Skip local macOS probe",
    )
    parser.add_argument(
        "--ble-scan-seconds",
        type=int,
        default=12,
        help="BLE scan timeout for local probe",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional path to write JSON report",
    )

    args = parser.parse_args()
    mac = normalize_mac(args.mac)

    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "target_mac": mac,
        "local": None,
        "steamos": None,
    }

    if not args.skip_local:
        local: dict[str, Any] = {
            "system_profiler": collect_system_profiler(mac),
            "ble_advertisements": asyncio.run(
                collect_ble_advertisements(mac=mac, seconds=max(1, args.ble_scan_seconds))
            ),
        }
        report["local"] = local

    if not args.skip_steamos:
        creds = read_token_file(Path(args.steamos_token_file))
        report["steamos"] = run_steamos_probe(creds=creds, mac=mac)

    output = json.dumps(report, indent=2, ensure_ascii=True)
    print(output)

    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
