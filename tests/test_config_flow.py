"""Tests for btcontroller config flow discovery helpers."""

from datetime import datetime, timezone
from types import SimpleNamespace

from custom_components.btcontroller.config_flow import BTControllerConfigFlow


class _FakeServiceInfo:
    """Minimal fake Bluetooth service info."""

    def __init__(self, address: str, name: str | None, device_name: str | None) -> None:
        self.address = address
        self.name = name
        self.device = SimpleNamespace(name=device_name)
        self.rssi = -50
        self.time = datetime.now(timezone.utc)


def test_discovered_devices_uses_advertised_name(monkeypatch) -> None:
    """When available, advertised name should be used in labels."""
    flow = BTControllerConfigFlow()
    flow.hass = object()

    monkeypatch.setattr(
        "custom_components.btcontroller.config_flow.bluetooth.async_discovered_service_info",
        lambda _hass, connectable=False: [
            _FakeServiceInfo("AA:BB:CC:DD:EE:FF", "Gamepad Pro", None)
        ],
    )

    discovered = flow._async_discovered_devices()
    assert "AA:BB:CC:DD:EE:FF" in discovered
    assert "Gamepad Pro" in discovered["AA:BB:CC:DD:EE:FF"].label


def test_discovered_devices_falls_back_to_vendor(monkeypatch) -> None:
    """When no name is present, fallback label should use vendor + MAC tail."""
    flow = BTControllerConfigFlow()
    flow.hass = object()

    monkeypatch.setattr(
        "custom_components.btcontroller.config_flow.bluetooth.async_discovered_service_info",
        lambda _hass, connectable=False: [
            _FakeServiceInfo("54:C9:DF:11:22:33", None, None)
        ],
    )

    discovered = flow._async_discovered_devices()
    label = discovered["54:C9:DF:11:22:33"].label
    assert "Sony" in label
    assert "11:22:33" in label
