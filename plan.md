# Bluetooth Controller Advertising Detection (ConfigFlow Integration)

## 1. Doelstelling
Een Home Assistant custom integratie bouwen die Bluetooth-controllers detecteert via BLE advertenties, met een naadloze onboarding in de UI via ConfigFlow.

## 2. Architectuur en Gebruikersstroom
1. Gebruiker start `Add Integration`.
2. Integratie wacht kort zodat BLE advertenties kunnen binnenkomen.
3. ConfigFlow leest ontdekte BLE devices uit de bluetooth cache.
4. UI toont Friendly Name + MAC.
5. Gebruiker selecteert controller en configureert drempels.
6. Integratie slaat MAC als `unique_id` op om dubbele entries te voorkomen.

## 3. Implementatiecomponenten

### 3.1 `config_flow.py`
- `async_step_user`: start scan-wachtperiode.
- `async_step_select`: toont gevonden devices en instellingen.
- `unique_id`: MAC-adres.
- Opties:
  - `min_rssi`
  - `unavailable_timeout`

### 3.2 `__init__.py`
- `async_setup_entry`: laadt platformen en registreert options-listener.
- `async_unload_entry`: unload van platformen.

### 3.3 `binary_sensor.py`
- Registreert Bluetooth callback met matcher op MAC-adres.
- Gebruikt `BluetoothScanningMode.PASSIVE`.
- Status:
  - `ON` zodra geldig advertentiepakket binnenkomt.
  - `OFF` na timeout zonder nieuw pakket.

## 4. Technische specificaties
- Scanning mode: passief.
- Data in ConfigEntry:
  - `mac_address`
  - `friendly_name`
- Opties:
  - `min_rssi`
  - `unavailable_timeout`
- `manifest.json` dependency: `bluetooth`.

## 5. Bekende aandachtspunten
- RSSI-filtering tegen buren/spookdetecties.
- Timeout-tuning voor slaapstand en accuraatheid.
- Fallback naamgeving met OUI vendor lookup.

## 6. Roadmap
1. Skeleton integratie en manifest.
2. ConfigFlow discovery en selectie.
3. Binary sensor callback + timeout.
4. Testen en documenteren.
