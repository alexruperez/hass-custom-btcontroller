# hass-custom-btcontroller

Home Assistant custom integration to detect Bluetooth controller presence using passive BLE advertisements.

![Bluetooth Controller Logo](custom_components/btcontroller/logo.svg)

## HACS
[![Open your Home Assistant instance and open the HACS add repository dialog for this integration.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=joeblack2k&repository=hass-custom-btcontroller&category=integration)

## Features
- ConfigFlow onboarding in Home Assistant UI.
- Device selection from discovered BLE advertisements.
- Duplicate prevention using MAC address as `unique_id`.
- Binary sensor that turns:
  - `on` when advertisements are received.
  - `off` after configurable inactivity timeout.
- Configurable RSSI threshold to reduce false positives.

## Component Layout
- `custom_components/btcontroller/manifest.json`
- `custom_components/btcontroller/__init__.py`
- `custom_components/btcontroller/config_flow.py`
- `custom_components/btcontroller/binary_sensor.py`
- `custom_components/btcontroller/const.py`
- `custom_components/btcontroller/strings.json`
- `custom_components/btcontroller/icon.svg`
- `custom_components/btcontroller/logo.svg`
- `custom_components/btcontroller/thumb.svg`

## Installation (HACS)
1. Open HACS.
2. Click the 3-dot menu -> `Custom repositories`.
3. Add `https://github.com/joeblack2k/hass-custom-btcontroller` as category `Integration`.
4. Install `Bluetooth Controller`.
5. Restart Home Assistant.

## Installation (manual)
1. Copy `custom_components/btcontroller` to your HA `/config/custom_components/` directory.
2. Restart Home Assistant.
3. Go to `Settings -> Devices & Services -> Add Integration`.
4. Search for `Bluetooth Controller`.

## Onboarding Flow
1. Turn on your controller so it starts BLE advertising.
2. Start scan step in the flow.
3. Select the discovered entry (`Name [MAC]`).
4. Set:
   - `Minimum RSSI (dBm)`
   - `Turn OFF after inactivity (seconds)`

## Entity Behavior
The integration creates one binary sensor per configured controller:
- Entity name: `Presence`
- Device key: configured MAC address
- Attributes:
  - `mac_address`
  - `last_seen`
  - `last_rssi`
  - `min_rssi`
  - `unavailable_timeout`

## Technical Notes
- Uses an active scan window during onboarding, then passive callbacks for runtime presence updates.
- Uses Home Assistant Bluetooth callbacks and cache for low-overhead detection.

## Development and Tests
Run tests with `uv`:

```bash
uv run --with pytest --with homeassistant --with aiousbwatcher --with pyserial pytest -q
```

Current status: `14 passed`.

## Limitations
- OUI vendor fallback mapping is intentionally small in v0.1.0.
- BLE advertisement names are controller-dependent and can be incomplete.
- Requires a Home Assistant host with working Bluetooth support.

## License
MIT

## Acknowledgements
- Big thanks to **Notorious** for always listening to my endless AI rambling.
