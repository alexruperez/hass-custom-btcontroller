"""Binary sensor platform for Bluetooth Controller presence detection."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components import bluetooth
from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_call_later

from .const import (
    CONF_FRIENDLY_NAME,
    CONF_MAC_ADDRESS,
    CONF_MIN_RSSI,
    CONF_UNAVAILABLE_TIMEOUT,
    DEFAULT_MIN_RSSI,
    DEFAULT_UNAVAILABLE_TIMEOUT,
    DOMAIN,
    vendor_from_address,
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the Bluetooth controller binary sensor from config entry."""
    async_add_entities([BTControllerPresenceBinarySensor(entry)])


class BTControllerPresenceBinarySensor(BinarySensorEntity):
    """Represent controller presence based on BLE advertisements."""

    _attr_has_entity_name = True
    _attr_name = "Presence"
    _attr_should_poll = False
    _attr_icon = "mdi:bluetooth-connect"

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry
        self._address = entry.data[CONF_MAC_ADDRESS].upper()
        self._friendly_name = entry.data[CONF_FRIENDLY_NAME]
        self._min_rssi = entry.options.get(CONF_MIN_RSSI, DEFAULT_MIN_RSSI)
        self._unavailable_timeout = entry.options.get(
            CONF_UNAVAILABLE_TIMEOUT, DEFAULT_UNAVAILABLE_TIMEOUT
        )

        self._attr_unique_id = f"{self._address}_presence"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, self._address)},
            "connections": {(CONNECTION_NETWORK_MAC, self._address)},
            "name": self._friendly_name,
            "manufacturer": vendor_from_address(self._address),
        }

        self._is_on = False
        self._last_seen: datetime | float | None = None
        self._last_rssi: int | None = None
        self._last_connectable: bool | None = None
        self._cancel_unavailable_timer = None

    @property
    def is_on(self) -> bool:
        """Return true while advertisements are seen within the timeout."""
        return self._is_on

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra sensor attributes."""
        if isinstance(self._last_seen, datetime):
            last_seen_value: str | float | None = self._last_seen.isoformat()
        else:
            last_seen_value = self._last_seen

        return {
            "mac_address": self._address,
            "last_seen": last_seen_value,
            "last_rssi": self._last_rssi,
            "last_connectable": self._last_connectable,
            "min_rssi": self._min_rssi,
            "unavailable_timeout": self._unavailable_timeout,
        }

    async def async_added_to_hass(self) -> None:
        """Register callbacks when entity is added."""
        last_infos: list[bluetooth.BluetoothServiceInfoBleak] = []
        for connectable in (False, True):
            last_info = bluetooth.async_last_service_info(
                self.hass, self._address, connectable=connectable
            )
            if last_info is not None and last_info.rssi >= self._min_rssi:
                last_infos.append(last_info)

        if last_infos:
            latest_info = max(last_infos, key=lambda info: info.time)
            self._is_on = True
            self._last_rssi = latest_info.rssi
            self._last_seen = latest_info.time
            self._last_connectable = getattr(latest_info, "connectable", None)
            self._reset_unavailable_timer()

        # Register both passive and active listeners for max reliability.
        # Some controllers only show up consistently in one scanning mode.
        for connectable in (False, True):
            for scanning_mode in (
                bluetooth.BluetoothScanningMode.PASSIVE,
                bluetooth.BluetoothScanningMode.ACTIVE,
            ):
                self.async_on_remove(
                    bluetooth.async_register_callback(
                        self.hass,
                        self._async_process_service_info,
                        bluetooth.BluetoothCallbackMatcher(
                            address=self._address, connectable=connectable
                        ),
                        scanning_mode,
                    )
                )

    async def async_will_remove_from_hass(self) -> None:
        """Handle entity removal."""
        self._cancel_timer()

    @callback
    def _async_process_service_info(
        self,
        service_info: bluetooth.BluetoothServiceInfoBleak,
        _change: bluetooth.BluetoothChange,
    ) -> None:
        """Process an incoming BLE advertisement packet."""
        rssi = service_info.rssi
        if rssi is not None and rssi < self._min_rssi:
            return

        self._is_on = True
        self._last_rssi = rssi
        self._last_seen = service_info.time
        self._last_connectable = getattr(service_info, "connectable", None)

        # Fire an event so automations can react immediately to the first packet.
        if self.hass is not None:
            self.hass.bus.async_fire(
                "btcontroller_packet_detected",
                {
                    "entity_id": self.entity_id,
                    "mac_address": self._address,
                    "rssi": rssi,
                    "connectable": self._last_connectable,
                    "friendly_name": self._friendly_name,
                },
            )

        self._reset_unavailable_timer()
        self.async_write_ha_state()

    @callback
    def _async_set_off(self, _now) -> None:
        """Set entity state to off if no advertisements arrived in time."""
        self._cancel_unavailable_timer = None
        if self._is_on:
            self._is_on = False
            self.async_write_ha_state()

    @callback
    def _reset_unavailable_timer(self) -> None:
        """Reset timer that transitions state from on to off."""
        self._cancel_timer()
        self._cancel_unavailable_timer = async_call_later(
            self.hass, self._unavailable_timeout, self._async_set_off
        )

    @callback
    def _cancel_timer(self) -> None:
        """Cancel timeout timer if active."""
        if self._cancel_unavailable_timer is not None:
            self._cancel_unavailable_timer()
            self._cancel_unavailable_timer = None
