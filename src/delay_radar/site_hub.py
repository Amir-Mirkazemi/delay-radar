"""One static page per hub (hubs/ATL.html), built from the same data as the board.

The board answers "where is it bad right now". A hub page answers "what is going on at my airport":
its readings, weather, what-if answers, how it compares with its usual, and the last 24 hours, with
a table of every reading behind the strip. Like the board it is one file with inline CSS, no scripts
and no outside requests, and every number on it is already in `data.json` and `hubs/<HUB>.json`."""
from datetime import date
from html import escape

from delay_radar import localtime
from delay_radar import site_data as sd
from delay_radar import site_render as sr

HUB_CSS = """
.nav b a{color:inherit;text-decoration:none}
.nav a[aria-current=page]{color:var(--text);font-weight:600}
.crumb{margin:0 0 6px;font-size:.88rem}
.hubline{margin:0 0 10px;font-size:1.15rem;font-weight:600;letter-spacing:-.01em}
footer h2{margin:0 0 8px;padding:0;border:0;font-size:.9rem;color:var(--text);letter-spacing:0}
.others{display:flex;flex-wrap:wrap;gap:8px;list-style:none;margin:10px 0 0;padding:0}
.others li{padding:8px 14px;border-radius:12px;background:var(--panel);border:1px solid var(--line);border-left-width:4px}
.others li.Low{border-left-color:var(--low)}.others li.Moderate{border-left-color:var(--mid)}.others li.High{border-left-color:var(--high)}
.others small{display:block;color:var(--muted)}
.readings summary{cursor:pointer;color:var(--link);margin:4px 0 8px}
.readings caption{text-align:left;color:var(--muted);font-size:.88rem;padding:6px 0}
.readings table{max-width:420px}
"""


def sentence(doc: dict) -> str:
    """The hub's one-line summary, as written into its JSON file (made here for a file that predates it)."""
    return doc.get("summary") or sd.hub_sentence(doc["city"], doc["level"], doc["airlines"])


def description(doc: dict) -> str:
    """The link-preview sentence, kept under 200 characters like the board's."""
    text = f"{sentence(doc)} Updated every 30 minutes."
    return text if len(text) <= 200 else sentence(doc)


def hub_nav(data: dict, hub: str) -> str:
    links = "".join(
        f'<a href="{escape(h["hub"])}.html"' + (' aria-current="page"' if h["hub"] == hub else "")
        + f'>{escape(h["hub"])}</a>' for h in data.get("hubs") or [])
    return (f'<nav class="nav" aria-label="Hubs"><b><a href="../index.html">Delay Radar</a></b>'
            f'{links}</nav>')


def readings_table(doc: dict) -> str:
    """Every logged reading in the last day as a table, newest first, one table per airline. This is the data
    behind the strip, so a reader who cannot see the colors still has the numbers."""
    by_airline: dict[str, dict[str, dict]] = {}
    for s in doc.get("series") or []:
        slot = by_airline.setdefault(s["airline"], {})
        for r in s["readings"]:
            slot.setdefault(r["time_utc"], {})[s["direction"]] = r["risk_pct"]
    if not by_airline:
        return ""
    tables, total = "", 0
    for airline, times in sorted(by_airline.items()):
        rows = ""
        for t in sorted(times, reverse=True):
            dep, arr = times[t].get("departure"), times[t].get("arrival")
            rows += (f'<tr><td>{escape(t[11:16])}</td><td class="n">{"" if dep is None else f"{int(dep)}%"}</td>'
                     f'<td class="n">{"" if arr is None else f"{int(arr)}%"}</td></tr>')
            total += 1
        tables += (f'<table><caption>{escape(airline)}, times in UTC</caption><thead><tr><th scope="col">Time</th>'
                   f'<th scope="col">Departures late</th><th scope="col">Arrivals late</th></tr></thead>'
                   f'<tbody>{rows}</tbody></table>')
    return f'<details class="readings"><summary>Show every reading ({total})</summary>{tables}</details>'


def hour_words(utc_hour: int, doc: dict) -> str:
    """'04:00 UTC (8 p.m. PST)'; just the UTC time when the hub's time zone is not known."""
    stamp = doc["generated_at_utc"]
    try:
        day = date.fromisoformat(stamp[:10])
    except ValueError:
        return sr._hh(utc_hour)
    local = localtime.local_label(utc_hour, doc["hub"], day)
    return sr._hh(utc_hour) + (f" ({local})" if local else "")


def streak_note(doc: dict) -> str:
    """'It has been in the Moderate band for 5.5 hours, since 13:10 UTC.' Left out without a streak, and for a
    streak of a single run, which says nothing yet."""
    k = doc.get("streak")
    if not k or not k["hours"]:
        return ""
    hours = f'{k["hours"]:g}'
    return (f'<p class="note">{escape(doc["city"])} has been in the {escape(k["level"])} band for '
            f'{hours} {"hour" if hours == "1" else "hours"}, since {escape(k["since_utc"][11:16])} UTC.</p>')


def week_note(doc: dict) -> str:
    """The seven-day numbers for this hub in two plain sentences. Left out while the log is too young."""
    w = doc.get("week")
    if not w:
        return ""
    return (f'<h2 id="week">The last 7 days</h2><p>Over {int(w["days"])} {"day" if w["days"] == 1 else "days"} of '
            f'readings, {escape(doc["city"])} averaged <b>{int(w["mean_pct"])}%</b>, peaked at <b>{int(w["max_pct"])}%</b> '
            f'and spent <b>{int(w["share_high_pct"])}%</b> of runs in the high band.</p>'
            f'<p>It tends to be calmest around {hour_words(w["calmest_hour_utc"], doc)} and busiest around {hour_words(w["busiest_hour_utc"], doc)} '
            '(the median reading at that hour).</p>')


def others_section(data: dict, hub: str) -> str:
    """The other hubs, each with its worst reading now and its band in words, linking to its page.
    Left out when this is the only hub."""
    rest = [h for h in data.get("hubs") or [] if h["hub"] != hub]
    if not rest:
        return ""
    items = "".join(
        f'<li class="{escape(h["level"])}"><a href="{escape(h["hub"])}.html">{escape(h["city"])} ({escape(h["hub"])})</a>'
        f'<small>{int(h["pct"])}%, {escape(h["level"])}</small></li>' for h in rest)
    return f'<h2 id="others">The other hubs right now</h2><ul class="others">{items}</ul>'


def usual_for(doc: dict) -> str:
    u = doc.get("usual")
    return sr.usual_line([{"hub": doc["hub"], **u}]) if u else ""


def render(data: dict, doc: dict, commit: str | None = None) -> str:
    hub, city = doc["hub"], doc["city"]
    title = f"{city} ({hub}) flight delay risk | Delay Radar"
    scen = [e for e in data.get("scenarios") or [] if e["hub"] == hub]
    strips = [s for s in data.get("day_strip") or [] if s["hub"] == hub]
    conditions = {hub: data["conditions"][hub]} if hub in (data.get("conditions") or {}) else None
    page = f"{sr.SITE}hubs/{hub}.html"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark light">
<meta name="theme-color" content="{sr.THEME_DARK}" media="(prefers-color-scheme:dark)">
<meta name="theme-color" content="{sr.THEME_LIGHT}" media="(prefers-color-scheme:light)">
<meta http-equiv="refresh" content="{sr.REFRESH_SECONDS}">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description(doc))}">
<link rel="canonical" href="{escape(page)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description(doc))}">
<meta property="og:url" content="{escape(page)}">
<meta name="twitter:card" content="summary">
<link rel="icon" href="{sr.FAVICON}">
<link rel="manifest" href="../manifest.webmanifest">
<link rel="alternate" type="application/json" title="{escape(city)} readings" href="{escape(hub)}.json">
<link rel="alternate" type="text/csv" title="{escape(city)} readings as a table" href="{escape(hub)}.csv">
<style>{sr.CSS}{HUB_CSS}</style></head>
<body><a class="skip" href="#board">Skip to the readings</a>
{hub_nav(data, hub)}
<main>
<p class="crumb"><a href="../index.html">All hubs</a></p>
<p class="live"><i aria-hidden="true"></i>Updated {escape(doc["generated_at_utc"][11:16])} UTC, rebuilt every 30 minutes</p>
<h1>{escape(city)} ({escape(hub)})</h1>
<p class="hubline">{escape(sentence(doc))}</p>
{usual_for(doc)}
{streak_note(doc)}
{sr._board(doc["airlines"], conditions)}
{sr._legend(data.get("bands"))}
<p class="note" style="margin-top:12px">Each number is for a typical flight of that airline at {escape(city)} this hour, not for a specific flight number.</p>
{sr.day_strips(strips)}
{readings_table(doc)}
{week_note(doc)}
{sr.what_if(scen)}
{others_section(data, hub)}
<footer><div><h2>This hub&rsquo;s files</h2><ul><li><a href="{escape(hub)}.json">{escape(hub)}.json</a></li>
<li><a href="{escape(hub)}.csv">{escape(hub)}.csv</a></li>
<li><a href="../history.json">history.json</a></li></ul></div>
<div><h2>Code</h2><p><a href="{sr.REPO}">github.com/Amir-Mirkazemi/delay-radar</a>: code, tests and method.{sr.build_note(commit)}</p></div></footer>
</main></body></html>
"""
