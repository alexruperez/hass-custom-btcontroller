"""Tests for btcontroller config flow discovery helpers."""

from datetime import datetime, timezone
from types import SimpleNamespace

from custom_components.btcontroller.config_flow import BTControllerConfigFlow


class _FakeServiceInfo:
    """Minimal fake Bluetooth service info."""

    def __init__(
        self,
        address: str,
        name: str | None,
        device_name: str | None,
        service_uuids: list[str] | None = None,
    ) -> None:
        self.address = address
        self.name = name
        self.device = SimpleNamespace(name=device_name)
        self.service_uuids = service_uuids or []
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

    discovered = flow._async_discovered_devices(controllers_only=False)
    label = discovered["54:C9:DF:11:22:33"].label
    assert "Sony" in label
    assert "11:22:33" in label


def test_discovered_devices_filters_non_controller_default(monkeypatch) -> None:
    """Non-controller devices should be filtered out by default."""
    flow = BTControllerConfigFlow()
    flow.hass = object()

    monkeypatch.setattr(
        "custom_components.btcontroller.config_flow.bluetooth.async_discovered_service_info",
        lambda _hass, connectable=False: [
            _FakeServiceInfo("12:34:56:78:90:AB", "Mi Thermometer", None)
        ],
    )

    discovered = flow._async_discovered_devices()
    assert discovered == {}


def test_discovered_devices_show_all_includes_non_controller(monkeypatch) -> None:
    """Show-all mode should include non-controller BLE devices."""
    flow = BTControllerConfigFlow()
    flow.hass = object()

    monkeypatch.setattr(
        "custom_components.btcontroller.config_flow.bluetooth.async_discovered_service_info",
        lambda _hass, connectable=False: [
            _FakeServiceInfo("12:34:56:78:90:AB", "Mi Thermometer", None)
        ],
    )

    discovered = flow._async_discovered_devices(controllers_only=False)
    assert "12:34:56:78:90:AB" in discovered


def test_discovered_devices_hid_service_uuid_recognized(monkeypatch) -> None:
    """BLE HID service UUID should be recognized as a likely controller."""
    flow = BTControllerConfigFlow()
    flow.hass = object()

    monkeypatch.setattr(
        "custom_components.btcontroller.config_flow.bluetooth.async_discovered_service_info",
        lambda _hass, connectable=False: [
            _FakeServiceInfo(
                "AA:00:11:22:33:44",
                None,
                None,
                service_uuids=["00001812-0000-1000-8000-00805F9B34FB"],
            )
        ],
    )

    discovered = flow._async_discovered_devices()
    assert "AA:00:11:22:33:44" in discovered


def test_discovered_devices_xbox_vendor_uuid_recognized(monkeypatch) -> None:
    """Xbox vendor UUID should also classify as controller profile."""
    flow = BTControllerConfigFlow()
    flow.hass = object()

    monkeypatch.setattr(
        "custom_components.btcontroller.config_flow.bluetooth.async_discovered_service_info",
        lambda _hass, connectable=False: [
            _FakeServiceInfo(
                "44:16:22:6A:1D:2B",
                None,
                None,
                service_uuids=["00000001-5f60-4c4f-9c83-a7953298d40d"],
            )
        ],
    )

    discovered = flow._async_discovered_devices()
    assert "44:16:22:6A:1D:2B" in discovered


def test_discovered_devices_excludes_sony_tv_name(monkeypatch) -> None:
    """Sony TVs should not match controller heuristics."""
    flow = BTControllerConfigFlow()
    flow.hass = object()

    monkeypatch.setattr(
        "custom_components.btcontroller.config_flow.bluetooth.async_discovered_service_info",
        lambda _hass, connectable=False: [
            _FakeServiceInfo("54:C9:DF:AA:BB:CC", "Sony Bravia TV", None)
        ],
    )

    discovered = flow._async_discovered_devices()
    assert discovered == {}


def test_discovered_devices_includes_connectable_scan(monkeypatch) -> None:
    """Controllers advertising as connectable should be included."""
    flow = BTControllerConfigFlow()
    flow.hass = object()

    def _fake_discover(_hass, connectable=False):
        if connectable:
            return [_FakeServiceInfo("11:22:33:44:55:66", "Xbox Wireless Controller", None)]
        return []

    monkeypatch.setattr(
        "custom_components.btcontroller.config_flow.bluetooth.async_discovered_service_info",
        _fake_discover,
    )

    discovered = flow._async_discovered_devices()
    assert "11:22:33:44:55:66" in discovered


def test_target_mac_filter_only_returns_exact_match(monkeypatch) -> None:
    """Target MAC filter should only include the exact configured MAC."""
    flow = BTControllerConfigFlow()
    flow.hass = object()

    monkeypatch.setattr(
        "custom_components.btcontroller.config_flow.bluetooth.async_discovered_service_info",
        lambda _hass, connectable=False: [
            _FakeServiceInfo("44:16:22:6A:1D:2B", "Xbox Wireless Controller", None),
            _FakeServiceInfo("54:C9:DF:11:22:33", "Sony Bravia TV", None),
        ],
    )

    discovered = flow._async_discovered_devices(
        controllers_only=False, target_mac="44:16:22:6A:1D:2B"
    )
    assert list(discovered.keys()) == ["44:16:22:6A:1D:2B"]


def test_normalize_mac_accepts_dash_and_rejects_invalid() -> None:
    """MAC normalization should accept dash notation and reject invalid strings."""
    assert BTControllerConfigFlow._normalize_mac("44-16-22-6a-1d-2b") == "44:16:22:6A:1D:2B"
    assert BTControllerConfigFlow._normalize_mac("not-a-mac") is None
