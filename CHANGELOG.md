# Changelog

All notable changes to this project are documented in this file.

## 0.1.1 - 2026-02-14

### Added
- New event `btcontroller_packet_detected` fired for every valid controller packet.
- Event payload fields: `entity_id`, `mac_address`, `rssi`, `connectable`, `friendly_name`.

### Changed
- Runtime BLE listening now uses both scanning modes:
  - `BluetoothScanningMode.PASSIVE`
  - `BluetoothScanningMode.ACTIVE`
- Runtime matching now listens on both connectable and non-connectable advertisement paths.
- Default `min_rssi` lowered from `-90` to `-110` for better packet capture reliability.

### Why
- Improves reliability for the flow: "when controller turns on -> wake PC".
- Helps catch first packet faster, even when controller advertising behavior changes.

## 0.1.0 - 2026-02-14

### Added
- Initial custom integration release.
- Config Flow setup for controller detection and selection.
- BLE-based controller presence binary sensor.
- HACS metadata and repository setup.
- README improvements and integration artwork (`icon`, `logo`, `thumb`).
