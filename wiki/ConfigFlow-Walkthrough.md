# ConfigFlow Walkthrough

## Step `user`
- User picks scan wait duration.
- Integration waits for advertisements to populate bluetooth cache.

## Step `select`
- Integration reads discovered devices from `bluetooth.async_discovered_service_info(..., connectable=False)`.
- UI shows `name [MAC]` options.
- User sets RSSI and timeout values.
- MAC is set as `unique_id`, preventing duplicates.

## Fallback Naming
If no advertised name is available:
- Try simple OUI vendor mapping.
- Render fallback label with MAC tail.
