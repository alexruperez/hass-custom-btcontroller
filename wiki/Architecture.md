# Architecture

## Goal
Detect BLE controller advertisements and expose presence in Home Assistant.

## Main Files
- `manifest.json`: declares dependency on `bluetooth` and enables ConfigFlow.
- `config_flow.py`: interactive discovery and selection UI.
- `__init__.py`: config entry setup/unload.
- `binary_sensor.py`: passive BLE callback + timeout based ON/OFF state.
- `const.py`: shared constants and OUI fallback mapping.

## Data Model
Entry data:
- `mac_address`
- `friendly_name`

Entry options:
- `min_rssi`
- `unavailable_timeout`
