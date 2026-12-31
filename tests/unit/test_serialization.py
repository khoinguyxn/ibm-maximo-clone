from datetime import UTC, datetime, timedelta, timezone

from app.common.serialization import format_timestamp


def test_format_timestamp_utc() -> None:
    assert format_timestamp(datetime(2026, 12, 30, 17, 0, tzinfo=UTC)) == "2026-12-30T17:00:00Z"


def test_format_timestamp_converts_offset_to_utc() -> None:
    dt = datetime(2026, 12, 31, 0, 0, tzinfo=timezone(timedelta(hours=7)))
    assert format_timestamp(dt) == "2026-12-30T17:00:00Z"
