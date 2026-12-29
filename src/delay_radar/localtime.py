"""A UTC hour as the clock on the wall at a hub, so a page can say "around 8 p.m. local" next to "04:00 UTC".

Daylight saving is handled by asking for a real date: the same UTC hour is 8 p.m. in Seattle in January and
9 p.m. in July. Only the hubs in `delay_radar.ingest.iem.HUB_TZ` are known; for any other code there is no
local time, and the caller just shows UTC."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from delay_radar.ingest.iem import HUB_TZ


def local_hour(utc_hour: int, hub: str, on: date) -> int | None:
    """The hour (0 to 23) on the wall at `hub` when it is `utc_hour` UTC on date `on`; None for an unknown hub."""
    zone = HUB_TZ.get(hub)
    if zone is None:
        return None
    moment = datetime(on.year, on.month, on.day, int(utc_hour) % 24, tzinfo=timezone.utc)
    return moment.astimezone(ZoneInfo(zone)).hour


def clock(hour: int) -> str:
    """12-hour wording for an hour 0 to 23: 'midnight', '6 a.m.', 'noon', '8 p.m.'."""
    if hour == 0:
        return "midnight"
    if hour == 12:
        return "noon"
    return f"{hour % 12} {'a.m.' if hour < 12 else 'p.m.'}"


def local_clock(utc_hour: int, hub: str, on: date) -> str | None:
    """'8 p.m.' for the hub's wall clock, or None when the hub's time zone is not known."""
    hour = local_hour(utc_hour, hub, on)
    return None if hour is None else clock(hour)


def zone_name(utc_hour: int, hub: str, on: date) -> str | None:
    """The time zone's short name at that moment ('PST', 'PDT', 'EST', 'CDT'), or None for an unknown hub."""
    zone = HUB_TZ.get(hub)
    if zone is None:
        return None
    moment = datetime(on.year, on.month, on.day, int(utc_hour) % 24, tzinfo=timezone.utc)
    return moment.astimezone(ZoneInfo(zone)).tzname()


def local_label(utc_hour: int, hub: str, on: date) -> str | None:
    """'8 p.m. PST': the hub's wall clock with its zone name, or None when the hub's zone is not known."""
    words = local_clock(utc_hour, hub, on)
    return None if words is None else f"{words} {zone_name(utc_hour, hub, on)}"
