from __future__ import annotations

import argparse
import asyncio
import logging
import time
from typing import Any

from .app_server import CodexAppServer
from .payload import build_dashboard_payload, parse_rate_limits

EPD_CHARACTERISTIC_UUID = "62750002-d828-918d-fb46-b6c11c675aec"
LOGGER = logging.getLogger("codex_epd_bridge")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Sync local Codex rate limits and the current minute to EPD-nRF5 over BLE."
    )
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--address", help="BLE address (or CoreBluetooth UUID on macOS)")
    target.add_argument(
        "--name-prefix",
        default="NRF_EPD_",
        help="advertised device-name prefix (default: %(default)s)",
    )
    parser.add_argument("--codex", default="codex", help="Codex CLI executable (default: %(default)s)")
    parser.add_argument("--interval", type=float, default=60, help="sync interval in seconds (default: %(default)s)")
    parser.add_argument("--scan-timeout", type=float, default=15, help="BLE scan timeout (default: %(default)s)")
    parser.add_argument(
        "--retry-delay",
        type=float,
        default=5,
        help="delay after a BLE failure (default: %(default)s)",
    )
    parser.add_argument("--once", action="store_true", help="sync once, then disconnect")
    parser.add_argument("-v", "--verbose", action="store_true", help="enable debug logging")
    return parser


async def run(args: argparse.Namespace) -> None:
    if args.interval <= 0:
        raise ValueError("--interval must be greater than zero")

    async with CodexAppServer(args.codex) as codex:
        while True:
            try:
                device = await find_epd(args.address, args.name_prefix, args.scan_timeout)
                if device is None:
                    target = args.address or f"name prefix {args.name_prefix!r}"
                    raise RuntimeError(f"no EPD device found for {target}")
                await sync_connected(device, codex, args)
                if args.once:
                    return
            except asyncio.CancelledError:
                raise
            except Exception as error:
                if args.once:
                    raise
                LOGGER.warning("%s; retrying in %.0fs", error, args.retry_delay)
                await asyncio.sleep(args.retry_delay)


async def find_epd(address: str | None, name_prefix: str, timeout: float) -> Any:
    from bleak import BleakScanner

    if address:
        return await BleakScanner.find_device_by_address(address, timeout=timeout)

    def matches(_device: Any, advertisement: Any) -> bool:
        local_name = advertisement.local_name or _device.name or ""
        return local_name.startswith(name_prefix)

    return await BleakScanner.find_device_by_filter(matches, timeout=timeout)


async def sync_connected(device: Any, codex: CodexAppServer, args: argparse.Namespace) -> None:
    from bleak import BleakClient

    LOGGER.info("connecting to %s", device.name or device.address)
    async with BleakClient(device) as client:
        LOGGER.info("connected to %s", device.name or device.address)
        while client.is_connected:
            result = await codex.read_rate_limits()
            reading = parse_rate_limits(result)
            payload = build_dashboard_payload(reading)
            await client.write_gatt_char(EPD_CHARACTERISTIC_UUID, payload, response=True)
            windows = ", ".join(
                f"{window.window_minutes}min={100 - window.used_percent}% left"
                for window in reading.windows
                if 0 <= window.used_percent <= 100
            )
            plan = f" ({reading.plan_type})" if reading.plan_type else ""
            LOGGER.info("synced %s%s", windows or "no rate-limit windows", plan)
            if args.once:
                return
            await asyncio.sleep(seconds_to_next_sync(args.interval))


def seconds_to_next_sync(interval: float) -> float:
    if interval == 60:
        return max(0.2, 60 - time.time() % 60 + 0.2)
    return interval


def main() -> None:
    args = build_parser().parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        LOGGER.info("stopped")
    except Exception as error:
        LOGGER.error("%s", error)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
