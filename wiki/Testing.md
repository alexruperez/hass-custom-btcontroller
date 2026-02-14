# Testing

## Test Scope
- OUI vendor lookup helper.
- ConfigFlow device labeling and fallback behavior.
- Binary sensor packet handling (RSSI threshold and state transitions).

## Command
```bash
uv run --with pytest --with homeassistant --with aiousbwatcher --with pyserial pytest -q
```

## Result
- 6 tests passed.
