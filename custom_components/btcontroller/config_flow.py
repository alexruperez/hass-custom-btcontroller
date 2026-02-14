"""Config flow for Bluetooth Controller integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.components import bluetooth
from homeassistant.const import CONF_NAME
from homeassistant.core import callback

from .const import (
    CONF_FRIENDLY_NAME,
    CONF_MAC_ADDRESS,
    CONF_MIN_RSSI,
    CONF_SCAN_SECONDS,
    CONF_UNAVAILABLE_TIMEOUT,
    DEFAULT_MIN_RSSI,
    DEFAULT_SCAN_SECONDS,
    DEFAULT_UNAVAILABLE_TIMEOUT,
    DOMAIN,
    vendor_from_address,
)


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

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Start the onboarding flow and trigger a short scan wait."""
        if user_input is not None:
            self._scan_seconds = user_input[CONF_SCAN_SECONDS]
            await asyncio.sleep(self._scan_seconds)
            return await self.async_step_select()

        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_SECONDS, default=self._scan_seconds): vol.All(
                    vol.Coerce(int), vol.Range(min=3, max=30)
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_select(self, user_input: dict[str, Any] | None = None):
        """Select a discovered controller and create the config entry."""
        errors: dict[str, str] = {}
        discovered = self._async_discovered_devices()

        if not discovered:
            if user_input is not None:
                self._scan_seconds = user_input[CONF_SCAN_SECONDS]
                await asyncio.sleep(self._scan_seconds)
                return await self.async_step_select()

            schema = vol.Schema(
                {
                    vol.Required(CONF_SCAN_SECONDS, default=self._scan_seconds): vol.All(
                        vol.Coerce(int), vol.Range(min=3, max=30)
                    ),
                }
            )
            return self.async_show_form(
                step_id="select", data_schema=schema, errors={"base": "no_devices_found"}
            )

        if user_input is not None:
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

    def _async_discovered_devices(self) -> dict[str, _DiscoveredDevice]:
        """Return discovered BLE devices from Home Assistant's bluetooth cache."""
        discovered: dict[str, _DiscoveredDevice] = {}

        for service_info in bluetooth.async_discovered_service_info(
            self.hass, connectable=False
        ):
            address = service_info.address.upper()
            if address in discovered:
                continue

            name = (
                service_info.name
                or service_info.device.name
                or f"{vendor_from_address(address) or 'Unknown Controller'} ({address[-8:]})"
            )
            label = f"{name} [{address}]"
            discovered[address] = _DiscoveredDevice(address=address, label=label)

        return discovered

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
