from datetime import datetime, timezone

import pytest

from delay_radar import freshness as fr

NOW = datetime(2026, 12, 8, 20, 0, tzinfo=timezone.utc)


def test_age_is_measured_in_minutes_from_the_build_stamp():
    assert fr.age_minutes("2026-12-08 18:05", NOW) == 115
    assert fr.age_minutes("2026-12-08 20:00", NOW) == 0


def test_recent_build_passes_and_says_how_old_it_is():
    msg = fr.check(fetch=lambda url: {"generated_at_utc": "2026-12-08 19:35"}, now=NOW)
    assert msg == "Fresh: last built 2026-12-08 19:35 UTC, 25 minutes ago."


def test_old_build_fails_with_the_age_and_the_limit():
    with pytest.raises(SystemExit) as e:
        fr.check(fetch=lambda url: {"generated_at_utc": "2026-12-08 12:00"}, now=NOW)
    assert "stale" in str(e.value) and "480 minutes" in str(e.value) and "limit 180" in str(e.value)


def test_exactly_at_the_limit_still_passes():
    fr.check(fetch=lambda url: {"generated_at_utc": "2026-12-08 17:00"}, now=NOW)


def test_custom_limit_is_respected():
    with pytest.raises(SystemExit):
        fr.check(max_minutes=10, fetch=lambda url: {"generated_at_utc": "2026-12-08 19:35"}, now=NOW)


@pytest.mark.parametrize("payload", [{}, {"generated_at_utc": "yesterday"}])
def test_missing_or_garbled_stamp_fails_clearly(payload):
    with pytest.raises(SystemExit) as e:
        fr.check(fetch=lambda url: payload, now=NOW)
    assert "Cannot read the build time" in str(e.value)


def test_unreachable_page_fails_clearly():
    def boom(url):
        raise OSError("404 Not Found")
    with pytest.raises(SystemExit) as e:
        fr.check(fetch=boom, now=NOW)
    assert "404 Not Found" in str(e.value)
