"""Constants for the Bluetooth Controller integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "btcontroller"
PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR]

CONF_MAC_ADDRESS = "mac_address"
CONF_FRIENDLY_NAME = "friendly_name"
CONF_MIN_RSSI = "min_rssi"
CONF_UNAVAILABLE_TIMEOUT = "unavailable_timeout"
CONF_SCAN_SECONDS = "scan_seconds"
CONF_SHOW_ALL_DEVICES = "show_all_devices"
CONF_TARGET_MAC = "target_mac"
CONF_FORCE_ADD_TARGET = "force_add_target"

DEFAULT_MIN_RSSI = -110
DEFAULT_UNAVAILABLE_TIMEOUT = 30
DEFAULT_SCAN_SECONDS = 20
DEFAULT_TARGET_MAC = ""

# Small lookup for common controller vendors by OUI prefix.
OUI_VENDOR_MAP: dict[str, str] = {
    "00:1A:7D": "Microsoft",
    "2C:41:A1": "Nintendo",
    "54:C9:DF": "Sony",
    "6C:5D:3A": "Sony",
    "B8:27:EB": "Sony",
}


def vendor_from_address(address: str) -> str | None:
    """Best-effort OUI lookup from a MAC address."""
    normalized = address.upper().replace("-", ":")
    prefix = ":".join(normalized.split(":")[:3])
    return OUI_VENDOR_MAP.get(prefix)
