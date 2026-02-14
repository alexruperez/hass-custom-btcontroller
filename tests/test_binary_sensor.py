"""Tests for btcontroller binary sensor advertisement handling."""

from datetime import datetime, timezone
from types import SimpleNamespace

from custom_components.btcontroller.binary_sensor import BTControllerPresenceBinarySensor
from custom_components.btcontroller.const import (
    CONF_FRIENDLY_NAME,
    CONF_MAC_ADDRESS,
    CONF_MIN_RSSI,
    CONF_UNAVAILABLE_TIMEOUT,
)


def _entry(min_rssi: int = -90):
    return SimpleNamespace(
        data={
            CONF_MAC_ADDRESS: "AA:BB:CC:DD:EE:FF",
            CONF_FRIENDLY_NAME: "Controller",
        },
        options={
            CONF_MIN_RSSI: min_rssi,
            CONF_UNAVAILABLE_TIMEOUT: 30,
        },
    )


def _service_info(rssi: int):
    return SimpleNamespace(rssi=rssi, time=datetime.now(timezone.utc))


def test_process_service_info_turns_on_for_valid_rssi() -> None:
    """Packets above threshold should turn sensor on."""
    sensor = BTControllerPresenceBinarySensor(_entry())
    sensor._reset_unavailable_timer = lambda: None
    wrote = {"called": False}
    sensor.async_write_ha_state = lambda: wrote.update(called=True)

    sensor._async_process_service_info(_service_info(-65), None)

    assert sensor.is_on is True
    assert wrote["called"] is True


def test_process_service_info_ignores_low_rssi() -> None:
    """Packets below threshold should be ignored."""
    sensor = BTControllerPresenceBinarySensor(_entry(min_rssi=-70))
    sensor._reset_unavailable_timer = lambda: None
    wrote = {"called": False}
    sensor.async_write_ha_state = lambda: wrote.update(called=True)

    sensor._async_process_service_info(_service_info(-90), None)

    assert sensor.is_on is False
    assert wrote["called"] is False
