"""Check each hub's live weather before it is scored.

A model will happily score nonsense: a temperature of 999 F from a garbled report, or a report
that is a day old because the feed stalled. These checks name the problem in plain words so a bad
hub is left off the board (and shown as "no weather report") instead of producing a confident
number that means nothing."""
import math
from datetime import datetime, timedelta, timezone

# (lowest, highest) believable value for each reading, wide enough for any real weather on Earth.
LIMITS = {"temp_f": (-80.0, 135.0), "vis_mi": (0.0, 100.0), "wind_kt": (0.0, 200.0),
          "gust_kt": (0.0, 250.0), "ceiling_ft": (0.0, 100000.0)}
MAX_AGE = timedelta(hours=3)        # a METAR is normally hourly; three hours old means a stalled feed
MAX_FUTURE = timedelta(minutes=15)  # a report stamped later than this is a wrong clock, not fresh news


def _missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


def parse_time(value) -> datetime | None:
    """A datetime or an ISO 8601 string ending in Z -> an aware UTC datetime; anything else -> None."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def problems(weather: dict, now: datetime) -> list[str]:
    """Plain-English problems with one hub's weather; an empty list means it is fine to score."""
    found = []
    if all(_missing(weather.get(c)) for c in ("temp_f", "vis_mi")):
        found.append("no temperature or visibility in the report")
    for column, (lo, hi) in LIMITS.items():
        v = weather.get(column)
        if not _missing(v) and not lo <= v <= hi:
            found.append(f"{column} is {v:g}, outside {lo:g} to {hi:g}")
    if weather.get("thunder") not in (0, 1, None):
        found.append(f"thunder flag is {weather['thunder']!r}, not 0 or 1")
    observed = parse_time(weather.get("obs_utc"))
    if observed is not None:
        age = now - observed
        if age > MAX_AGE:
            found.append(f"report is {age.total_seconds() / 3600:.1f} hours old")
        elif age < -MAX_FUTURE:
            found.append("report is dated in the future")
    return found


def split(weather: dict[str, dict], now: datetime) -> tuple[dict[str, dict], dict[str, list[str]]]:
    """(hubs fit to score, hub -> why it was left out)."""
    good, bad = {}, {}
    for hub, w in weather.items():
        found = problems(w, now)
        if found:
            bad[hub] = found
        else:
            good[hub] = w
    return good, bad
