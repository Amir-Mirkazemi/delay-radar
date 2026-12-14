"""Plain-words descriptions of the current weather at a hub.

These are descriptions of what the weather IS, using the standard aviation thresholds. They are
not an explanation of why the model gave a particular number: the model weighs everything at once,
so the page says "conditions to watch" and never "this is why"."""
import math

CLEAR_CEILING_FT = 30000      # the live feed uses this for "no ceiling" (matches training)

CATEGORY_WORDS = {"VFR": "Clear flying weather", "MVFR": "Marginal visibility or low clouds",
                  "IFR": "Instrument conditions", "LIFR": "Very low visibility or clouds"}


def _num(x):
    """A float, or None for missing / NaN."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def flight_category(vis_mi, ceiling_ft) -> str | None:
    """FAA flight category from visibility (miles) and cloud ceiling (feet): VFR, MVFR, IFR or LIFR.
    The worse of the two decides. None when neither is known."""
    v, c = _num(vis_mi), _num(ceiling_ft)
    if v is None and c is None:
        return None
    if (v is not None and v < 1) or (c is not None and c < 500):
        return "LIFR"
    if (v is not None and v < 3) or (c is not None and c < 1000):
        return "IFR"
    if (v is not None and v <= 5) or (c is not None and c <= 3000):
        return "MVFR"
    return "VFR"


def drivers(w: dict, limit: int = 3) -> list[str]:
    """The weather worth a glance, most disruptive first, as short phrases."""
    found = []
    if _num(w.get("thunder")):
        found.append((5, "Thunderstorms in the area"))
    c = _num(w.get("ceiling_ft"))
    if c is not None and c < 1000:
        found.append((4, f"Low clouds ({int(round(c, -1)):,} ft)"))
    v = _num(w.get("vis_mi"))
    if v is not None and v < 3:
        found.append((4, f"Low visibility ({v:g} mi)"))
    gust, wind = _num(w.get("gust_kt")) or 0, _num(w.get("wind_kt")) or 0
    if gust >= 25 or wind >= 20:
        found.append((3, f"Strong wind ({int(max(gust, wind))} kt)"))
    t = _num(w.get("temp_f"))
    if t is not None and t <= 32:
        found.append((2, "Freezing temperatures"))
    elif t is not None and t >= 100:
        found.append((1, "Extreme heat"))
    found.sort(key=lambda p: -p[0])
    return [text for _, text in found[:limit]]


def summary(w: dict) -> str:
    """One line for the page: 'Wind 8 kt, visibility 10 mi, clear skies, 72 F'."""
    parts = []
    wind, gust = _num(w.get("wind_kt")), _num(w.get("gust_kt")) or 0
    if wind is not None:
        parts.append(f"wind {int(wind)} kt" + (f" gusting {int(gust)}" if gust > wind else ""))
    v = _num(w.get("vis_mi"))
    if v is not None:
        parts.append(f"visibility {v:g} mi")
    c = _num(w.get("ceiling_ft"))
    if c is not None:
        parts.append("clear skies" if c >= CLEAR_CEILING_FT else f"clouds at {int(round(c, -1)):,} ft")
    t = _num(w.get("temp_f"))
    if t is not None:
        parts.append(f"{int(round(t))} F")
    text = ", ".join(parts)
    return text[:1].upper() + text[1:]
