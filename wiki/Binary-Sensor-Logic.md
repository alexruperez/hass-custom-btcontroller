# Binary Sensor Logic

## Event Source
- Register BLE callback with matcher filtered on configured MAC.
- Use passive scanning mode.

## State Machine
- Incoming packet with RSSI >= threshold:
  - Set `on`.
  - Update `last_seen` and `last_rssi`.
  - Reset OFF timer.
- No packet for `unavailable_timeout` seconds:
  - Set `off`.

## Why timer based OFF
Controllers can pause advertising briefly. A timeout avoids flickering and still gives near-real-time presence.
