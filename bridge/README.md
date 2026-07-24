# Codex EPD bridge

This small host service reads the authenticated local Codex CLI's rate-limit
snapshot and sends it to the e-paper display over Bluetooth LE. It never reads,
copies, or transmits the contents of `~/.codex/auth.json`.

## Install

Requirements:

- Python 3.9 or newer
- A Codex CLI signed in with ChatGPT and supporting `codex app-server`
- Bluetooth enabled on the host
- Firmware from the `codex-quota-dashboard` branch flashed on the display

```bash
cd bridge
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

On macOS, grant Bluetooth access to your terminal when prompted.

API-key authentication uses OpenAI Platform billing instead of ChatGPT Codex
subscription limits, so it may not report the dashboard windows this bridge
expects.

## Run

The default device-name prefix matches the firmware's `NRF_EPD_XXXX` name. The
bridge syncs immediately after connecting and then at every minute boundary.

```bash
codex-epd-sync
```

Select a specific device when more than one is nearby:

```bash
codex-epd-sync --address YOUR_BLE_ADDRESS_OR_MACOS_UUID
```

Run one update while testing:

```bash
codex-epd-sync --once -v
```

The display accepts one BLE central at a time. Stop the bridge before connecting
with the original browser-based control panel.

The bridge uses the Codex app-server method `account/rateLimits/read`. That
protocol ships with the Codex CLI but is currently marked experimental, so a
future CLI release may require a small compatibility update in
`codex_epd_bridge/app_server.py`.

## Firmware packet

The update deliberately fits in one default ATT packet, including its command
byte, so it also works on nRF51 without MTU negotiation.

| Offset | Size | Field |
| ---: | ---: | --- |
| 0 | 1 | command `0x22` |
| 1 | 1 | payload version `1` |
| 2 | 4 | current local wall-clock timestamp, big-endian |
| 6 | 1 | first window used percentage, or `0xFF` |
| 7 | 2 | first window duration in minutes |
| 9 | 4 | first window local reset timestamp |
| 13 | 1 | second window used percentage, or `0xFF` |
| 14 | 2 | second window duration in minutes |
| 16 | 4 | second window local reset timestamp |

The display converts `used percentage` into the more actionable `percentage
left`. Windows are ordered from shortest to longest, and a missing second
window is hidden rather than shown as zero.
