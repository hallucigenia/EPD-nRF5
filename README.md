# Codex Quota E-paper Dashboard

This fork turns EPD-nRF5 into an always-on Codex quota dashboard. It displays
the remaining percentage for every Codex rate-limit window reported by the
local CLI, their reset times, and the current `HH:MM`. Both usage and time are
updated at every minute boundary.

```text
Codex CLI app-server ── local rate-limit snapshot ──► Python bridge
                                                        │
                                                        │ Bluetooth LE
                                                        ▼
                                                nRF5 + e-paper display
```

The nRF51/nRF52 boards used by this project only provide Bluetooth LE, so a
computer or Raspberry Pi must run the bridge while the dashboard is active.
The bridge talks to the signed-in local Codex CLI through
`account/rateLimits/read`; it does not read or copy `~/.codex/auth.json`.

## Quick start

1. Build and flash the firmware from the `codex-quota-dashboard` branch.
2. Install the bridge:

   ```bash
   cd bridge
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install .
   ```

3. Make sure `codex` is installed and signed in, enable Bluetooth, then run:

   ```bash
   codex-epd-sync
   ```

The first update switches the display into Codex mode. The firmware keeps the
clock moving if Bluetooth is temporarily disconnected and marks quota data
stale after three minutes. See [bridge/README.md](bridge/README.md) for device
selection and troubleshooting.

> **E-paper note:** Minute-by-minute full refreshes use more power and can age
> a panel faster than the original daily calendar mode. This behavior is
> intentional for the requested live dashboard.

## Upstream features

E-paper display calendar firmware with support for Chinese lunar calendar, solar terms, and holiday schedules. It can also transmit images via Bluetooth to the e-paper display for use as a digital photo frame. The calendar interface is adapted for common 4.2-inch and 7.5-inch e-paper resolutions, and the same firmware can drive different screen sizes (screen size and driver can be switched online through the web interface).

Supported MCUs: `nrf51822` / `nrf51802` / `nrf52811` / `nrf52810`. For e-paper displays, it supports common `UC81xx` / `SSD16xx` series drivers (black & white / 3-color / 4-color). It also supports custom pin mapping from the e-paper display to the MCU, sleep/wake functionality (NFC / wireless charger), and Bluetooth OTA firmware updates.

![](docs/images/3.jpg)

## Web Interface

This project includes a web-based interface implemented using Web Bluetooth API. You can use it on your phone or computer by visiting the URL below, or by directly double-clicking `html/index.html` locally.

- URL: https://tsl0922.github.io/EPD-nRF5
- Demo Video: https://www.bilibili.com/video/BV1KWAVe1EKs
- Discussion Group: [1033086563](https://qm.qq.com/q/SckzhfDxuu) (Click the link to join the chat group)

![](docs/images/0.jpg)

The web interface supports multiple image dithering algorithms and allows you to doodle on images and add text. In addition to displaying images as a digital photo frame, it can also switch to calendar mode to display monthly calendars, Chinese lunar calendar solar terms, holidays, and work schedule adjustments.

## Supported Devices

[View Documentation](docs/devices.md).

## Development

[View Documentation](docs/develop.md).

## Acknowledgments

This project uses or references code from the following projects:

- [ZinggJM/GxEPD2](https://github.com/ZinggJM/GxEPD2)
- [waveshareteam/e-Paper](https://github.com/waveshareteam/e-Paper)
- [atc1441/ATC_TLSR_Paper](https://github.com/atc1441/ATC_TLSR_Paper)
