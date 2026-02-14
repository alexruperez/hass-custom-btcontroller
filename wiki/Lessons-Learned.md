# Lessons Learned

## 1. Bluetooth cache-first works well
Using HA bluetooth cache avoids custom scanner management and keeps flow responsive.

## 2. Passive mode is enough for presence
For advertisement-based detection, passive scanning is low overhead and practical.

## 3. RSSI threshold is essential
Without filtering, neighboring devices can cause false positives.

## 4. Names are unreliable in BLE ads
Friendly names are often missing or partial; MAC and fallback labels are mandatory.

## 5. Timeout tuning matters
Timeout must balance reliability (avoid rapid OFF) and responsiveness.
