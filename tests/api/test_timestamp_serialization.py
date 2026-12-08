from datetime import datetime, timedelta, timezone

from riboreg_api.main import _iso_utc


def test_naive_application_datetime_is_serialized_as_explicit_utc():
    assert _iso_utc(datetime(2026, 12, 6, 12, 30)) == "2026-12-06T12:30:00.000000Z"


def test_aware_datetime_is_converted_to_utc_before_serialization():
    value = datetime(2026, 12, 6, 20, 30, tzinfo=timezone(timedelta(hours=8)))
    assert _iso_utc(value) == "2026-12-06T12:30:00.000000Z"


def test_utc_serialized_value_preserves_instant_for_utc_plus_eight_display():
    value = _iso_utc(datetime(2026, 12, 6, 12, 30))
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    assert parsed.astimezone(timezone(timedelta(hours=8))).isoformat() == "2026-12-06T20:30:00+08:00"
