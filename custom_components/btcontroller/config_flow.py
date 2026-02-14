"""Config flow for Bluetooth Controller integration."""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.components import bluetooth
from homeassistant.const import CONF_NAME
from homeassistant.core import callback

from .const import (
    CONF_FORCE_ADD_TARGET,
    CONF_FRIENDLY_NAME,
    CONF_MAC_ADDRESS,
    CONF_MIN_RSSI,
    CONF_SCAN_SECONDS,
    CONF_SHOW_ALL_DEVICES,
    CONF_TARGET_MAC,
    CONF_UNAVAILABLE_TIMEOUT,
    DEFAULT_MIN_RSSI,
    DEFAULT_SCAN_SECONDS,
    DEFAULT_TARGET_MAC,
    DEFAULT_UNAVAILABLE_TIMEOUT,
    DOMAIN,
    vendor_from_address,
)

CONTROLLER_NAME_KEYWORDS: tuple[str, ...] = (
    "controller",
    "gamepad",
    "xbox",
    "dualshock",
    "dualsense",
    "joy-con",
    "joycon",
    "nintendo",
    "wireless controller",
)
NON_CONTROLLER_NAME_KEYWORDS: tuple[str, ...] = (
    "tv",
    "bravia",
    "speaker",
    "soundbar",
    "headset",
    "earbuds",
    "phone",
    "iphone",
    "android",
    "watch",
)
CONTROLLER_SERVICE_UUIDS: set[str] = {
    "1812",
    "00001812-0000-1000-8000-00805f9b34fb",
    # Xbox vendor-specific service UUID (observed from SteamOS bluetoothctl info).
    "00000001-5f60-4c4f-9c83-a7953298d40d",
}
MAC_ADDRESS_RE = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")


@dataclass(slots=True)
class _DiscoveredDevice:
    """Normalized discovered Bluetooth device for the config flow."""

    address: str
    label: str


class BTControllerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Bluetooth Controller."""

    VERSION = 1

    def __init__(self) -> None:
        self._scan_seconds = DEFAULT_SCAN_SECONDS
        self._show_all_devices = False
        self._target_mac = DEFAULT_TARGET_MAC
        self._scan_snapshot: dict[str, bluetooth.BluetoothServiceInfoBleak] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Start the onboarding flow and trigger a short scan wait."""
        if user_input is not None:
            self._scan_seconds = user_input[CONF_SCAN_SECONDS]
            self._show_all_devices = user_input[CONF_SHOW_ALL_DEVICES]
            target_mac_input = user_input.get(CONF_TARGET_MAC, "")
            if target_mac_input:
                normalized_mac = self._normalize_mac(target_mac_input)
                if normalized_mac is None:
                    return self.async_show_form(
                        step_id="user",
                        data_schema=vol.Schema(
                            {
                                vol.Required(
                                    CONF_SCAN_SECONDS, default=self._scan_seconds
                                ): vol.All(vol.Coerce(int), vol.Range(min=3, max=30)),
                                vol.Required(
                                    CONF_SHOW_ALL_DEVICES, default=self._show_all_devices
                                ): bool,
                                vol.Optional(
                                    CONF_TARGET_MAC, default=target_mac_input
                                ): str,
                            }
                        ),
                        errors={CONF_TARGET_MAC: "invalid_mac"},
                    )
                self._target_mac = normalized_mac
            else:
                self._target_mac = ""
            self._scan_snapshot = await self._async_collect_scan_snapshot(
                self._scan_seconds
            )
            return await self.async_step_select()

        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_SECONDS, default=self._scan_seconds): vol.All(
                    vol.Coerce(int), vol.Range(min=3, max=30)
                ),
                vol.Required(
                    CONF_SHOW_ALL_DEVICES, default=self._show_all_devices
                ): bool,
                vol.Optional(CONF_TARGET_MAC, default=self._target_mac): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_select(self, user_input: dict[str, Any] | None = None):
        """Select a discovered controller and create the config entry."""
        errors: dict[str, str] = {}
        discovered = self._async_discovered_devices(
            controllers_only=not self._show_all_devices,
            target_mac=self._target_mac or None,
        )
        if not discovered and not self._show_all_devices:
            # Fallback: if strict controller heuristics find nothing, show full BLE list
            # so the user can still pick their device without restarting the flow.
            discovered = self._async_discovered_devices(
                controllers_only=False,
                target_mac=self._target_mac or None,
            )
            if discovered:
                errors["base"] = "no_controllers_found_showing_all"

        if not discovered:
            if user_input is not None:
                self._scan_seconds = user_input[CONF_SCAN_SECONDS]
                self._show_all_devices = user_input[CONF_SHOW_ALL_DEVICES]
                target_mac_input = user_input.get(CONF_TARGET_MAC, "")
                if target_mac_input:
                    normalized_mac = self._normalize_mac(target_mac_input)
                    if normalized_mac is None:
                        return self.async_show_form(
                            step_id="select",
                            data_schema=vol.Schema(
                                {
                                    vol.Required(
                                        CONF_SCAN_SECONDS, default=self._scan_seconds
                                    ): vol.All(vol.Coerce(int), vol.Range(min=3, max=30)),
                                    vol.Required(
                                        CONF_SHOW_ALL_DEVICES,
                                        default=self._show_all_devices,
                                    ): bool,
                                    vol.Optional(
                                        CONF_TARGET_MAC, default=target_mac_input
                                    ): str,
                                }
                            ),
                            errors={CONF_TARGET_MAC: "invalid_mac"},
                        )
                    self._target_mac = normalized_mac
                else:
                    self._target_mac = ""

                if user_input.get(CONF_FORCE_ADD_TARGET, False):
                    if not self._target_mac:
                        return self.async_show_form(
                            step_id="select",
                            data_schema=vol.Schema(
                                {
                                    vol.Required(
                                        CONF_SCAN_SECONDS, default=self._scan_seconds
                                    ): vol.All(vol.Coerce(int), vol.Range(min=3, max=30)),
                                    vol.Required(
                                        CONF_SHOW_ALL_DEVICES,
                                        default=self._show_all_devices,
                                    ): bool,
                                    vol.Optional(
                                        CONF_TARGET_MAC, default=self._target_mac
                                    ): str,
                                    vol.Required(
                                        CONF_MIN_RSSI, default=DEFAULT_MIN_RSSI
                                    ): vol.All(vol.Coerce(int), vol.Range(min=-127, max=20)),
                                    vol.Required(
                                        CONF_UNAVAILABLE_TIMEOUT,
                                        default=DEFAULT_UNAVAILABLE_TIMEOUT,
                                    ): vol.All(vol.Coerce(int), vol.Range(min=5, max=300)),
                                    vol.Required(CONF_FORCE_ADD_TARGET, default=False): bool,
                                }
                            ),
                            errors={CONF_TARGET_MAC: "manual_mac_required"},
                        )

                    await self.async_set_unique_id(self._target_mac)
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=f"Controller [{self._target_mac}]",
                        data={
                            CONF_MAC_ADDRESS: self._target_mac,
                            CONF_FRIENDLY_NAME: f"Controller [{self._target_mac}]",
                        },
                        options={
                            CONF_MIN_RSSI: user_input.get(
                                CONF_MIN_RSSI, DEFAULT_MIN_RSSI
                            ),
                            CONF_UNAVAILABLE_TIMEOUT: user_input.get(
                                CONF_UNAVAILABLE_TIMEOUT,
                                DEFAULT_UNAVAILABLE_TIMEOUT,
                            ),
                        },
                    )

                self._scan_snapshot = await self._async_collect_scan_snapshot(
                    self._scan_seconds
                )
                return await self.async_step_select()

            schema = vol.Schema(
                {
                    vol.Required(CONF_SCAN_SECONDS, default=self._scan_seconds): vol.All(
                        vol.Coerce(int), vol.Range(min=3, max=30)
                    ),
                    vol.Required(
                        CONF_SHOW_ALL_DEVICES, default=self._show_all_devices
                    ): bool,
                    vol.Optional(CONF_TARGET_MAC, default=self._target_mac): str,
                    vol.Required(CONF_MIN_RSSI, default=DEFAULT_MIN_RSSI): vol.All(
                        vol.Coerce(int), vol.Range(min=-127, max=20)
                    ),
                    vol.Required(
                        CONF_UNAVAILABLE_TIMEOUT, default=DEFAULT_UNAVAILABLE_TIMEOUT
                    ): vol.All(vol.Coerce(int), vol.Range(min=5, max=300)),
                    vol.Required(CONF_FORCE_ADD_TARGET, default=False): bool,
                }
            )
            return self.async_show_form(
                step_id="select",
                data_schema=schema,
                errors=errors
                or {
                    "base": "no_devices_found"
                    if self._show_all_devices
                    else "no_controllers_found"
                },
            )

        if user_input is not None:
            if CONF_MAC_ADDRESS not in user_input:
                self._scan_seconds = user_input[CONF_SCAN_SECONDS]
                self._show_all_devices = user_input[CONF_SHOW_ALL_DEVICES]
                target_mac_input = user_input.get(CONF_TARGET_MAC, "")
                if target_mac_input:
                    normalized_mac = self._normalize_mac(target_mac_input)
                    if normalized_mac is None:
                        return self.async_show_form(
                            step_id="select",
                            data_schema=vol.Schema(
                                {
                                    vol.Required(
                                        CONF_SCAN_SECONDS, default=self._scan_seconds
                                    ): vol.All(vol.Coerce(int), vol.Range(min=3, max=30)),
                                    vol.Required(
                                        CONF_SHOW_ALL_DEVICES,
                                        default=self._show_all_devices,
                                    ): bool,
                                    vol.Optional(
                                        CONF_TARGET_MAC, default=target_mac_input
                                    ): str,
                                }
                            ),
                            errors={CONF_TARGET_MAC: "invalid_mac"},
                        )
                    self._target_mac = normalized_mac
                else:
                    self._target_mac = ""
                self._scan_snapshot = await self._async_collect_scan_snapshot(
                    self._scan_seconds
                )
                return await self.async_step_select()

            address = user_input[CONF_MAC_ADDRESS]
            selected = discovered.get(address)
            if selected is None:
                errors["base"] = "device_not_available"
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=selected.label,
                    data={
                        CONF_MAC_ADDRESS: address,
                        CONF_FRIENDLY_NAME: selected.label,
                    },
                    options={
                        CONF_MIN_RSSI: user_input[CONF_MIN_RSSI],
                        CONF_UNAVAILABLE_TIMEOUT: user_input[CONF_UNAVAILABLE_TIMEOUT],
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_MAC_ADDRESS): vol.In(
                    {address: device.label for address, device in discovered.items()}
                ),
                vol.Required(CONF_MIN_RSSI, default=DEFAULT_MIN_RSSI): vol.All(
                    vol.Coerce(int), vol.Range(min=-127, max=20)
                ),
                vol.Required(
                    CONF_UNAVAILABLE_TIMEOUT, default=DEFAULT_UNAVAILABLE_TIMEOUT
                ): vol.All(vol.Coerce(int), vol.Range(min=5, max=300)),
            }
        )

        return self.async_show_form(step_id="select", data_schema=schema, errors=errors)

    def _async_discovered_devices(
        self, *, controllers_only: bool = True, target_mac: str | None = None
    ) -> dict[str, _DiscoveredDevice]:
        """Return discovered BLE devices from Home Assistant's bluetooth cache."""
        discovered: dict[str, _DiscoveredDevice] = {}

        # Use fresh scan snapshot first, then cache fallback.
        all_service_infos = [
            *self._scan_snapshot.values(),
            *bluetooth.async_discovered_service_info(self.hass, connectable=False),
            *bluetooth.async_discovered_service_info(self.hass, connectable=True),
        ]

        for service_info in all_service_infos:
            address = service_info.address.upper()
            if address in discovered:
                continue
            if target_mac is not None and address != target_mac:
                continue

            advertised_name = service_info.name or service_info.device.name or ""
            vendor = vendor_from_address(address)
            if controllers_only and not self._looks_like_controller(
                service_info, advertised_name, target_mac
            ):
                continue

            name = (
                advertised_name
                or f"{vendor or 'Unknown Controller'} ({address[-8:]})"
            )
            label = f"{name} [{address}]"
            discovered[address] = _DiscoveredDevice(address=address, label=label)

        return discovered

    async def _async_collect_scan_snapshot(
        self, scan_seconds: int
    ) -> dict[str, bluetooth.BluetoothServiceInfoBleak]:
        """Collect live BLE advertisements for a fixed scan window."""
        collected: dict[str, bluetooth.BluetoothServiceInfoBleak] = {}

        @callback
        def _on_advertisement(
            service_info: bluetooth.BluetoothServiceInfoBleak,
            _change: bluetooth.BluetoothChange,
        ) -> None:
            collected[service_info.address.upper()] = service_info

        cancel_callback = bluetooth.async_register_callback(
            self.hass,
            _on_advertisement,
            bluetooth.BluetoothCallbackMatcher(),
            bluetooth.BluetoothScanningMode.ACTIVE,
        )
        try:
            await asyncio.sleep(scan_seconds)
        finally:
            cancel_callback()

        return collected

    @staticmethod
    def _normalize_mac(mac: str) -> str | None:
        """Normalize a MAC address to uppercase colon notation."""
        candidate = mac.strip().upper().replace("-", ":")
        if MAC_ADDRESS_RE.match(candidate):
            return candidate
        return None

    @staticmethod
    def _service_uuids(service_info: bluetooth.BluetoothServiceInfoBleak) -> list[str]:
        """Return a normalized list of service UUID strings from service info."""
        service_uuids: list[str] | None = getattr(service_info, "service_uuids", None)
        if service_uuids is not None:
            return service_uuids

        advertisement = getattr(service_info, "advertisement", None)
        if advertisement is None:
            return []
        return getattr(advertisement, "service_uuids", [])

    def _looks_like_controller(
        self,
        service_info: bluetooth.BluetoothServiceInfoBleak,
        advertised_name: str,
        target_mac: str | None,
    ) -> bool:
        """Heuristic filter for game controller BLE advertisements."""
        if target_mac is not None and service_info.address.upper() == target_mac:
            return True

        lowered_name = advertised_name.lower()
        if any(keyword in lowered_name for keyword in NON_CONTROLLER_NAME_KEYWORDS):
            return False

        for service_uuid in self._service_uuids(service_info):
            if service_uuid.lower() in CONTROLLER_SERVICE_UUIDS:
                return True

        if any(keyword in lowered_name for keyword in CONTROLLER_NAME_KEYWORDS):
            return True

        return False

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Get the options flow for this handler."""
        return BTControllerOptionsFlow(config_entry)


class BTControllerOptionsFlow(config_entries.OptionsFlow):
    """Handle options for a Bluetooth Controller entry."""

    def __init__(self, config_entry) -> None:
        self.config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        """Manage the options for the integration."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_MIN_RSSI,
                    default=self.config_entry.options.get(
                        CONF_MIN_RSSI, DEFAULT_MIN_RSSI
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=-127, max=20)),
                vol.Required(
                    CONF_UNAVAILABLE_TIMEOUT,
                    default=self.config_entry.options.get(
                        CONF_UNAVAILABLE_TIMEOUT, DEFAULT_UNAVAILABLE_TIMEOUT
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=5, max=300)),
                vol.Optional(
                    CONF_NAME,
                    default=self.config_entry.data.get(CONF_FRIENDLY_NAME, ""),
                ): str,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
