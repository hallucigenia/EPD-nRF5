from __future__ import annotations

import struct
import time
from dataclasses import dataclass
from datetime import datetime, timezone, tzinfo
from typing import Any

SET_CODEX_COMMAND = 0x22
PAYLOAD_VERSION = 1
UNKNOWN_PERCENT = 0xFF
PAYLOAD_SIZE = 20


@dataclass(frozen=True)
class RateLimitWindow:
    used_percent: int
    window_minutes: int
    resets_at: int


@dataclass(frozen=True)
class RateLimitReading:
    windows: tuple[RateLimitWindow, ...]
    plan_type: str | None = None


def parse_rate_limits(result: dict[str, Any], limit_id: str = "codex") -> RateLimitReading:
    by_limit_id = result.get("rateLimitsByLimitId")
    snapshot = by_limit_id.get(limit_id) if isinstance(by_limit_id, dict) else None
    if not isinstance(snapshot, dict):
        snapshot = result.get("rateLimits")
    if not isinstance(snapshot, dict):
        raise ValueError(f"Codex app-server did not report a {limit_id!r} rate-limit bucket")

    windows: list[RateLimitWindow] = []
    for key in ("primary", "secondary"):
        raw_window = snapshot.get(key)
        if not isinstance(raw_window, dict):
            continue
        used_percent = _bounded_int(raw_window.get("usedPercent"), 0, 100, UNKNOWN_PERCENT)
        duration = _bounded_int(raw_window.get("windowDurationMins"), 0, 0xFFFF, 0)
        resets_at = _bounded_int(raw_window.get("resetsAt"), 0, 0xFFFFFFFF, 0)
        windows.append(RateLimitWindow(used_percent, duration, resets_at))

    windows.sort(key=lambda window: window.window_minutes or 0xFFFF)
    plan_type = snapshot.get("planType")
    return RateLimitReading(tuple(windows[:2]), plan_type if isinstance(plan_type, str) else None)


def build_dashboard_payload(
    reading: RateLimitReading,
    now: int | None = None,
    local_timezone: tzinfo | None = None,
) -> bytes:
    current_time = int(time.time()) if now is None else now
    payload = bytearray((SET_CODEX_COMMAND, PAYLOAD_VERSION))
    payload.extend(struct.pack(">I", to_local_wall_timestamp(current_time, local_timezone)))

    for index in range(2):
        window = reading.windows[index] if index < len(reading.windows) else None
        if window is None:
            payload.extend(struct.pack(">BHI", UNKNOWN_PERCENT, 0, 0))
            continue
        payload.extend(
            struct.pack(
                ">BHI",
                _bounded_int(window.used_percent, 0, 100, UNKNOWN_PERCENT),
                _bounded_int(window.window_minutes, 0, 0xFFFF, 0),
                to_local_wall_timestamp(window.resets_at, local_timezone) if window.resets_at else 0,
            )
        )

    if len(payload) != PAYLOAD_SIZE:
        raise AssertionError(f"dashboard payload must be {PAYLOAD_SIZE} bytes, got {len(payload)}")
    return bytes(payload)


def to_local_wall_timestamp(epoch: int, local_timezone: tzinfo | None = None) -> int:
    utc_time = datetime.fromtimestamp(epoch, timezone.utc)
    local_time = utc_time.astimezone(local_timezone) if local_timezone else utc_time.astimezone()
    offset = local_time.utcoffset()
    return epoch + (int(offset.total_seconds()) if offset else 0)


def _bounded_int(value: object, minimum: int, maximum: int, default: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        number = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    return number if minimum <= number <= maximum else default
