import struct
import unittest
from datetime import timedelta, timezone

from codex_epd_bridge.payload import (
    PAYLOAD_SIZE,
    PAYLOAD_VERSION,
    SET_CODEX_COMMAND,
    UNKNOWN_PERCENT,
    RateLimitReading,
    RateLimitWindow,
    build_dashboard_payload,
    parse_rate_limits,
    to_local_wall_timestamp,
)


class PayloadTests(unittest.TestCase):
    def test_parse_prefers_codex_bucket_and_orders_windows_by_duration(self) -> None:
        result = {
            "rateLimits": {"primary": {"usedPercent": 99, "windowDurationMins": 60}},
            "rateLimitsByLimitId": {
                "codex": {
                    "planType": "plus",
                    "primary": {
                        "usedPercent": 35,
                        "windowDurationMins": 10080,
                        "resetsAt": 1_800_000_000,
                    },
                    "secondary": {
                        "usedPercent": 10,
                        "windowDurationMins": 300,
                        "resetsAt": 1_799_000_000,
                    },
                }
            },
        }

        reading = parse_rate_limits(result)

        self.assertEqual("plus", reading.plan_type)
        self.assertEqual([300, 10080], [window.window_minutes for window in reading.windows])
        self.assertEqual([10, 35], [window.used_percent for window in reading.windows])

    def test_payload_is_one_default_att_packet(self) -> None:
        local_tz = timezone(timedelta(hours=8))
        reading = RateLimitReading(
            (
                RateLimitWindow(10, 300, 1_800_000_000),
                RateLimitWindow(35, 10080, 1_801_000_000),
            )
        )

        payload = build_dashboard_payload(reading, now=1_799_000_000, local_timezone=local_tz)

        self.assertEqual(PAYLOAD_SIZE, len(payload))
        command, version, timestamp = struct.unpack(">BBI", payload[:6])
        self.assertEqual(SET_CODEX_COMMAND, command)
        self.assertEqual(PAYLOAD_VERSION, version)
        self.assertEqual(1_799_000_000 + 8 * 3600, timestamp)
        self.assertEqual((10, 300, 1_800_000_000 + 8 * 3600), struct.unpack(">BHI", payload[6:13]))
        self.assertEqual((35, 10080, 1_801_000_000 + 8 * 3600), struct.unpack(">BHI", payload[13:20]))

    def test_missing_second_window_is_encoded_as_unknown(self) -> None:
        payload = build_dashboard_payload(
            RateLimitReading((RateLimitWindow(23, 10080, 0),)),
            now=1_799_000_000,
            local_timezone=timezone.utc,
        )

        self.assertEqual((UNKNOWN_PERCENT, 0, 0), struct.unpack(">BHI", payload[13:20]))

    def test_local_wall_timestamp_uses_requested_offset(self) -> None:
        local_tz = timezone(timedelta(hours=-7))
        self.assertEqual(1_799_000_000 - 7 * 3600, to_local_wall_timestamp(1_799_000_000, local_tz))


if __name__ == "__main__":
    unittest.main()
