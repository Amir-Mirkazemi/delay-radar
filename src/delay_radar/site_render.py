"""Render the live page as ONE self-contained HTML file (inline CSS, no scripts, no external
requests), so it deploys anywhere and cannot break because a CDN is down."""
import hashlib
import json
from datetime import datetime, timedelta
from html import escape
from urllib.parse import unquote

from delay_radar import site_visuals as sv

REPO = "https://github.com/Amir-Mirkazemi/delay-radar"
SITE = "https://amir-mirkazemi.github.io/delay-radar/"
REFRESH_SECONDS = 900   # the page is rebuilt every 30 minutes; an open tab re-checks every 15
TITLE = "Delay Radar: flight delay risk at five airline hubs"
DESCRIPTION = "Current chance that a typical flight is 15+ minutes late, for five US airlines at their main hubs."
# Inline SVG icon (a radar sweep) so the page still needs no extra file or request.
FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
           "%3Crect width='32' height='32' rx='8' fill='%230a1220'/%3E"
           "%3Ccircle cx='16' cy='16' r='9' fill='none' stroke='%2343d9a0' stroke-width='2'/%3E"
           "%3Cpath d='M16 16 L25 11' stroke='%235aa9ff' stroke-width='2.5' stroke-linecap='round'/%3E"
           "%3Ccircle cx='16' cy='16' r='2' fill='%23eaf0fa'/%3E%3C/svg%3E")

ICON_SVG = unquote(FAVICON.split(",", 1)[1])     # the same radar icon, as a file the app manifest can point to
THEME_DARK, THEME_LIGHT = "#0a1220", "#eef2f9"


def render_manifest() -> str:
    """A web app manifest, so a phone can add the board to the home screen with its own icon and colors."""
    return json.dumps({"name": "Delay Radar", "short_name": "Delay Radar", "description": DESCRIPTION,
                       "start_url": ".", "scope": ".", "display": "standalone",
                       "background_color": THEME_DARK, "theme_color": THEME_DARK,
                       "icons": [{"src": "icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any"}]},
                      indent=1) + "\n"


CSS = """
:root{--bg:#0a1220;--panel:#111c30;--raised:#172540;--line:#2a3d63;--text:#eaf0fa;--muted:#9fb0cc;
--low:#43d9a0;--mid:#ffc443;--high:#ff7a6b;--link:#7cc0ff;--accent:#5aa9ff}
@media (prefers-color-scheme:light){
:root{--bg:#eef2f9;--panel:#ffffff;--raised:#f6f8fc;--line:#c9d4e8;--text:#0d1b30;--muted:#4b5b76;
--low:#0f7a4d;--mid:#8a5800;--high:#b32d1c;--link:#1550c0;--accent:#1a5fd6}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1040px;margin:0 auto;padding:40px 20px 64px}
h1{font-size:clamp(2.2rem,5vw,3.2rem);line-height:1.05;margin:0 0 10px;letter-spacing:-.03em;font-weight:800}
h2{font-size:1.35rem;letter-spacing:-.015em;margin:56px 0 8px;padding-top:20px;border-top:1px solid var(--line)}
p{margin:0 0 12px;max-width:68ch}
.lede{color:var(--muted);font-size:1.05rem}
.outlook{font-size:1.15rem;font-weight:600;letter-spacing:-.01em;margin:0 0 10px}
.nav{position:sticky;top:0;z-index:2;display:flex;gap:6px 20px;align-items:center;flex-wrap:wrap;padding:10px max(20px,calc(50% - 500px));
background:color-mix(in srgb,var(--bg) 86%,transparent);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);border-bottom:1px solid var(--line);font-size:.88rem}
.nav b{margin-right:auto;letter-spacing:-.01em}.nav a{color:var(--muted);text-decoration:none}.nav a:hover,.nav a:focus-visible{color:var(--text);text-decoration:underline}
html{scroll-behavior:smooth;scroll-padding-top:64px}
h2:target{animation:flash 1.6s ease-out}
@keyframes flash{from{background:color-mix(in srgb,var(--accent) 22%,transparent)}to{background:transparent}}
@media (prefers-reduced-motion:reduce){h2:target{animation:none}}
a:focus-visible,summary:focus-visible,.scroll:focus-visible{outline:2px solid var(--accent);outline-offset:3px;border-radius:4px}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
.top{display:grid;grid-template-columns:1.15fr .85fr;gap:24px 40px;align-items:center;margin-bottom:8px}
.live{display:inline-flex;align-items:center;gap:8px;margin:0 0 14px;padding:5px 12px;border:1px solid var(--line);
border-radius:99px;background:var(--panel);color:var(--muted);font-size:.82rem}
.live i{width:8px;height:8px;border-radius:50%;background:var(--low);animation:beat 2.4s ease-out infinite}
@keyframes beat{0%{box-shadow:0 0 0 0 color-mix(in srgb,var(--low) 60%,transparent)}70%,100%{box-shadow:0 0 0 8px transparent}}
@media (prefers-reduced-motion:reduce){.live i{animation:none}}
.scope{min-width:0}
@media (max-width:820px){.top{grid-template-columns:1fr}}
@media (max-width:560px){.nav{flex-wrap:nowrap;overflow-x:auto;white-space:nowrap;scrollbar-width:none}.nav b{display:none}.nav a{padding:2px 0}}
.board{margin-top:28px;border:1px solid var(--line);border-radius:16px;overflow:hidden;background:var(--panel);box-shadow:0 14px 36px -22px color-mix(in srgb,var(--bg) 70%,black)}
.head,.row{display:grid;grid-template-columns:84px 1.2fr 1fr 1fr 64px;gap:16px;align-items:center;padding:14px 18px}
.head{color:var(--muted);font-size:.82rem;border-bottom:1px solid var(--line);background:var(--raised)}
.row+.row{border-top:1px solid var(--line)}
.hub{font:800 1.7rem ui-monospace,"SF Mono",Menlo,Consolas,monospace;letter-spacing:.04em;color:var(--accent)}
.hub a{color:inherit;text-decoration:none;border-bottom:2px solid transparent}
.hub a:hover,.hub a:focus-visible{border-bottom-color:currentColor}
.row{transition:background .2s}.row:hover{background:var(--raised)}
.air{font-weight:600}.sub{color:var(--muted);font-size:.85rem}
.risk b{font:700 1.35rem ui-monospace,"SF Mono",Menlo,Consolas,monospace}
.risk span{margin-left:8px;font-size:.85rem;color:var(--muted)}
.risk .chg{display:block;margin:2px 0 0;font-size:.78rem}
.bar{height:8px;background:var(--line);border-radius:4px;margin-top:8px;overflow:hidden}
.bar i{display:block;height:100%;border-radius:4px}
.Low i{background:var(--low)}.Moderate i{background:var(--mid)}.High i{background:var(--high)}
.flag{font-size:.8rem;color:var(--mid)}
@keyframes rise{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@keyframes fill{from{width:0}}
.row{animation:rise .5s ease-out both}
.row:nth-child(3){animation-delay:.07s}.row:nth-child(4){animation-delay:.14s}
.row:nth-child(5){animation-delay:.21s}.row:nth-child(6){animation-delay:.28s}
.bar i{animation:fill .9s .25s ease-out both}
@media (prefers-reduced-motion:reduce){.row,.bar i{animation:none}}
@supports (animation-timeline:view()){
@keyframes reveal{from{opacity:0;transform:translateY(24px)}to{opacity:1;transform:none}}
.strips,.scroll,.map,h2{animation:reveal linear both;animation-timeline:view();animation-range:entry 0% entry 35%}}
@media (prefers-reduced-motion:reduce){.strips,.scroll,.map,h2{animation:none}}
.legend{display:flex;flex-wrap:wrap;gap:6px 22px;margin:14px 0 0;padding:0;list-style:none;color:var(--muted);font-size:.88rem}
.legend li:before{content:"";display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:7px;background:var(--line)}
.legend .Low:before{background:var(--low)}.legend .Moderate:before{background:var(--mid)}.legend .High:before{background:var(--high)}
.lbl{display:none}
.reli{display:block;width:100%;max-width:340px;margin:14px 0 8px;overflow:visible}
.reli .diag{stroke:var(--muted);stroke-dasharray:4 4;stroke-width:1}
.reli .axis{stroke:var(--line);stroke-width:1.5}
.reli circle{fill:var(--link);fill-opacity:.8;stroke:var(--bg);stroke-width:1}
.reli .tick{fill:var(--muted);font:11px system-ui,sans-serif}
.faq details{border-bottom:1px solid var(--line);padding:2px 0}
.faq summary{cursor:pointer;padding:10px 0;font-weight:600}
.faq details p{margin:0 0 12px;color:var(--muted)}
.reli-table summary{cursor:pointer;color:var(--link);margin:4px 0 8px}
.acc{margin:18px 0;padding:0;max-width:520px}
.acc figcaption{color:var(--muted);font-size:.88rem;margin-bottom:6px}
.acc ul{list-style:none;margin:0;padding:0}
.acc li{display:grid;grid-template-columns:150px 1fr 52px;gap:10px;align-items:center;margin:5px 0;font-size:.9rem}
.acc .track{display:block;height:12px;border-radius:3px;background:var(--line);overflow:hidden}
.acc .track i{display:block;height:100%;background:var(--muted)}
.acc .model .track i{background:var(--link)}
.acc b{font:700 .9rem ui-monospace,"SF Mono",Menlo,Consolas,monospace;text-align:right}
.acc .model{font-weight:600}
@media (max-width:560px){.acc li{grid-template-columns:110px 1fr 48px}}
.summary{display:grid;grid-template-columns:auto 1fr;gap:6px 28px;align-items:center;margin:20px 0 0;padding:18px 22px;border:1px solid var(--line);border-radius:16px;background:var(--panel);box-shadow:0 1px 0 color-mix(in srgb,var(--text) 6%,transparent),0 12px 32px -18px color-mix(in srgb,var(--bg) 80%,black)}
.summary .avg b{display:block;font:700 2.4rem/1 ui-monospace,"SF Mono",Menlo,Consolas,monospace}
.summary .avg span{color:var(--muted);font-size:.85rem}
.summary .avg.Low b{color:var(--low)}.summary .avg.Moderate b{color:var(--mid)}.summary .avg.High b{color:var(--high)}
.summary .counts{display:flex;flex-wrap:wrap;gap:8px;list-style:none;margin:0;padding:0;font-size:.92rem}
.summary .counts li{padding:4px 12px;border-radius:99px;background:var(--raised);border:1px solid var(--line)}
.usual{display:flex;flex-wrap:wrap;gap:8px;list-style:none;margin:-4px 0 18px;padding:0;font-size:.9rem}
.usual li{padding:5px 12px;border-radius:12px;background:var(--panel);border:1px solid var(--line)}
.usual li.up{border-color:var(--high)}
.usual a{color:inherit;text-decoration:none;border-bottom:1px solid transparent}
.usual a:hover,.usual a:focus-visible{border-bottom-color:currentColor}
.usual small{display:block;color:var(--muted);font-size:.78rem}
.summary .counts .Low b{color:var(--low)}.summary .counts .Moderate b{color:var(--mid)}.summary .counts .High b{color:var(--high)}
.summary .calm{grid-column:1 / -1;margin:6px 0 0;color:var(--muted);font-size:.9rem}
.summary .spark{grid-column:1 / -1;margin-top:4px}
@media (max-width:560px){.summary{grid-template-columns:1fr}}
.wx{margin-top:4px;color:var(--muted);font-size:.8rem;line-height:1.35}
.cat{font-weight:700;color:var(--text);margin-right:4px}
.cat:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px;background:var(--line)}
.cat.Low:before{background:var(--low)}.cat.Moderate:before{background:var(--mid)}.cat.High:before{background:var(--high)}
.watch{margin-top:2px;color:var(--text);font-size:.8rem}
.strips{margin:16px 0 6px;padding:16px 18px;border:1px solid var(--line);border-radius:16px;background:var(--panel)}
.strip{display:grid;grid-template-columns:48px 1fr 120px;gap:10px;align-items:center;margin:4px 0}
.hub2{color:var(--accent);font:800 .9rem ui-monospace,"SF Mono",Menlo,Consolas,monospace}
.hub2 a{color:inherit;text-decoration:none;border-bottom:1px solid transparent}
.hub2 a:hover,.hub2 a:focus-visible{border-bottom-color:currentColor}
.peak{font-size:.78rem;color:var(--muted);text-align:right;white-space:nowrap}
@media(max-width:480px){.strip{grid-template-columns:48px 1fr}.peak{grid-column:2;text-align:left}}
.cells{display:grid;grid-template-columns:repeat(24,1fr);gap:3px}
.cells i{display:block;height:22px;border-radius:4px;background:var(--line);transition:transform .15s}
.cells i:hover{transform:scaleY(1.25)}
.cells i.Low{background:var(--low)}.cells i.Moderate{background:var(--mid)}.cells i.High{background:var(--high)}
.cells i.none{background:transparent;border:1px dashed var(--line)}
.spark{display:block;width:100%;height:26px;margin-top:8px;overflow:visible}
.spark polyline{fill:none;stroke:currentColor;stroke-width:1.6;stroke-linejoin:round;stroke-linecap:round;vector-effect:non-scaling-stroke}
.spark .dot{stroke-width:5}
.spark.Low{color:var(--low)}.spark.Moderate{color:var(--mid)}.spark.High{color:var(--high)}
table{border-collapse:collapse;width:100%;max-width:520px;margin:10px 0}
.scroll{overflow-x:auto;margin:10px 0;border:1px solid var(--line);border-radius:16px;background:var(--panel)}
.scroll table.whatif,.scroll table.week{max-width:none;min-width:540px;margin:0}
.week td,.week th{white-space:nowrap}
.whatif td{white-space:nowrap}
.whatif td.Low{box-shadow:inset 3px 0 var(--low);background:color-mix(in srgb,var(--low) 9%,transparent)}
.whatif td.Moderate{box-shadow:inset 3px 0 var(--mid);background:color-mix(in srgb,var(--mid) 10%,transparent)}
.whatif td.High{box-shadow:inset 3px 0 var(--high);background:color-mix(in srgb,var(--high) 12%,transparent)}
.whatif small{display:block;color:var(--muted);font-size:.75rem}
.whatif tbody th{font:700 .95rem ui-monospace,"SF Mono",Menlo,Consolas,monospace;color:var(--text)}
th,td{text-align:left;padding:8px 12px;border-bottom:1px solid var(--line)}
th{color:var(--muted);font-weight:500;font-size:.85rem}
td.n{font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace}
.note{color:var(--muted);font-size:.92rem}
.callout{margin:20px 0 0;padding:12px 16px;border-left:4px solid var(--line);background:var(--panel);border-radius:0 6px 6px 0}
.callout.Low{border-color:var(--low)}.callout.Moderate{border-color:var(--mid)}.callout.High{border-color:var(--high)}
a{color:var(--link)}
.skip{position:absolute;left:-999px;top:8px;background:var(--panel);color:var(--text);padding:8px 14px;border-radius:6px;z-index:1}
.skip:focus{left:8px}
@media (forced-colors:active){
.bar i,.cells i,.acc .track i,.legend li:before,.cat:before,.reli circle{forced-color-adjust:none}
.bar,.cells i,.acc .track{border:1px solid CanvasText}
.row,.board,.strips,.scroll,.summary{border-color:CanvasText}}
@media (prefers-contrast:more){
.sub,.note,.lede,.wx,.peak,.legend,th,.summary .avg span{color:var(--text)}
.board,.strips,.scroll,.summary,.callout,.usual li,.live{border-color:var(--text)}
.bar,.cells i.none{outline:1px solid var(--text)}}
footer{margin-top:56px;color:var(--muted);font-size:.85rem;border-top:1px solid var(--line);padding-top:24px;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:24px}
footer h3{margin:0 0 8px;font-size:.9rem;color:var(--text)}footer p{margin:0 0 6px}footer ul{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:4px 14px}
footer .fine{grid-column:1/-1;border-top:1px solid var(--line);padding-top:14px}
@media print{
:root{--bg:#fff;--panel:#fff;--raised:#fff;--line:#bbb;--text:#000;--muted:#444;--low:#0f7a4d;--mid:#8a5800;--high:#b32d1c;--link:#000;--accent:#000}
body{font-size:12pt}main{padding:0}
.skip{display:none}
.nav{display:none}
.radar .sweep{display:none}
.row,.bar i{animation:none}
.bar,.bar i{-webkit-print-color-adjust:exact;print-color-adjust:exact}
.board,.callout,table,figure,.usual li{break-inside:avoid}
a[href^="http"]:after{content:" (" attr(href) ")";font-size:.85em}}
@media(max-width:700px){
.head{display:none}
.row{grid-template-columns:1fr 1fr;gap:10px 16px}
.hub{grid-column:1}.who{grid-column:2}
.lbl{display:block;color:var(--muted);font-size:.8rem}
.row .flag{grid-column:1/-1}}
""" + sv.CSS


def description(data: dict) -> str:
    """The link-preview sentence: today's numbers when there are some, otherwise the standing text.
    Kept under 200 characters so chat apps and search engines show all of it."""
    n, h = data.get("network"), data.get("highest")
    if not n or not h:
        return DESCRIPTION
    text = (f'Right now: average delay risk {n["average_pct"]}% ({n["level"]}) across five airline hubs. '
            f'Highest: {h["airline"]} at {h["hub"]}, {h["direction"]}s, {int(h["pct"])}%.')
    return text if len(text) <= 200 else DESCRIPTION


def _hour(h: int) -> str:
    return f"{(h % 12) or 12} {'AM' if h < 12 else 'PM'} local"


SPARK_W, SPARK_H = 100, 22
SPARK_FLOOR = 30      # the chart is never scaled tighter than 0-30%, so a calm hour does not look wild


def sparkline(points: list[int], level: str) -> str:
    """A small inline SVG line of the last day's readings, oldest on the left. Needs two readings."""
    if len(points) < 2:
        return ""
    top = max(SPARK_FLOOR, max(points))
    n = len(points)
    xs = [1 + i * (SPARK_W - 2) / (n - 1) for i in range(n)]
    ys = [SPARK_H - 1 - (p / top) * (SPARK_H - 2) for p in points]
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    text = f"Last 24 hours: from {points[0]}% to {points[-1]}%, lowest {min(points)}%, highest {max(points)}%"
    return (f'<svg class="spark {escape(level)}" viewBox="0 0 {SPARK_W} {SPARK_H}" preserveAspectRatio="none" '
            f'role="img" aria-label="{escape(text)}"><title>{escape(text)}</title>'
            f'<polyline points="{path}"/><polyline class="dot" points="{xs[-1]:.1f},{ys[-1]:.1f} {xs[-1]:.1f},{ys[-1]:.1f}"/></svg>')


def change_note(change: int | None) -> str:
    """'Up 4 points in 3 hours' as a small line under the number; nothing when it is unknown."""
    if change is None:
        return ""
    if change == 0:
        return '<span class="chg flat">No change in 3 hours</span>'
    arrow, word = ("&#9650;", "Up") if change > 0 else ("&#9660;", "Down")
    n = abs(int(change))
    unit = "point" if n == 1 else "points"
    return (f'<span class="chg {"up" if change > 0 else "down"}"><span aria-hidden="true">{arrow}</span> '
            f'{word} {n} {unit} in 3 hours</span>')


def _risk(cell: dict, label: str, trend: list[int] | None = None, change: int | None = None) -> str:
    return (f'<div class="risk {escape(cell["level"])}" role="cell"><div class="lbl">{escape(label)}</div>'
            f'<b>{int(cell["pct"])}%</b><span>{escape(cell["level"])}</span>{change_note(change)}'
            f'<div class="bar"><i style="width:{min(int(cell["pct"]), 100)}%"></i></div>'
            f'{sparkline(trend or [], cell["level"])}</div>')


def _outlook(text: str | None) -> str:
    return f'<p class="outlook">{escape(text)}</p>' if text else ""


def _highest(h: dict | None) -> str:
    if not h:
        return ""
    where = f'{escape(h["airline"])} at {escape(h["hub"])}, {escape(h["direction"])}s'
    if h["level"] == "Low":
        text = f'Calm everywhere: the highest reading is <b>{int(h["pct"])}%</b> ({where}).'
    else:
        text = f'Highest risk right now: <b>{where}</b>, <b>{int(h["pct"])}%</b> ({escape(h["level"])}).'
    return f'<p class="callout {escape(h["level"])}">{text}</p>'


def network_summary(n: dict | None) -> str:
    """One strip that answers 'is today a good day to fly?': the average, how many readings sit in
    each band, the calmest reading and the network's own 24-hour line. Left out with no data."""
    if not n:
        return ""
    c = n["counts"]
    chips = "".join(f'<li class="{lv}"><b>{c[lv]}</b> {lv.lower()}</li>' for lv in ("Low", "Moderate", "High"))
    calm = n.get("calmest")
    where = (f'Calmest: {escape(calm["airline"])} at {escape(calm["hub"])}, {escape(calm["direction"])}s, '
             f'{int(calm["pct"])}%.') if calm else ""
    line = sparkline(n.get("trend") or [], n["level"])
    return ('<section class="summary" aria-label="Network summary">'
            f'<div class="avg {escape(n["level"])}"><b>{int(n["average_pct"])}%</b>'
            f'<span>average across {n["readings"]} readings ({escape(n["level"])})</span></div>'
            f'<ul class="counts" aria-label="Readings by band">{chips}</ul>'
            f'<p class="calm">{where}</p>{line}</section>')


CATEGORY_LEVEL = {"VFR": "Low", "MVFR": "Moderate", "IFR": "High", "LIFR": "High"}


def weather_note(c: dict | None) -> str:
    """Under the airline name: the flight category as a colored dot plus words, the one-line summary
    and, when there is any, what to watch. The dot's meaning is always also in text."""
    if not c or not c.get("category"):
        return ""
    lv = CATEGORY_LEVEL.get(c["category"], "Moderate")
    watch = c.get("watch") or []
    extra = f'<div class="watch">Watch: {escape("; ".join(watch))}</div>' if watch else ""
    seen = c.get("observed_utc")
    when = (f' <span class="obs">Report from {escape(seen[11:16])} UTC.</span>'
            if isinstance(seen, str) and len(seen) >= 16 else "")
    return (f'<div class="wx"><span class="cat {lv}">{escape(c["category"])}</span> '
            f'{escape(c.get("summary", ""))}{when}</div>{extra}')


def hub_link(hub: str, pages: dict | None) -> str:
    """The hub code, as a link to that hub's page when there is one. `pages` maps hub code to city."""
    code = escape(hub)
    if not pages or hub not in pages:
        return code
    return f'<a href="hubs/{code}.html" aria-label="{escape(pages[hub])} ({code}) hub page">{code}</a>'


def _board(rows: list[dict], conditions: dict | None = None, pages: dict | None = None) -> str:
    head = ('<div class="head" role="row"><div role="columnheader">Hub</div>'
            '<div role="columnheader">Airline</div><div role="columnheader">Departures late</div>'
            '<div role="columnheader">Arrivals late</div><div role="columnheader">FAA</div></div>')
    body = ""
    for r in rows:
        flag = ('<div class="flag" role="cell">FAA program active</div>' if r["faa_program"]
                else '<div role="cell"></div>')
        body += (f'<div class="row" role="row"><div class="hub" role="cell">{hub_link(r["hub"], pages)}</div>'
                 f'<div class="who" role="cell"><div class="air">{escape(r["airline"])}</div>'
                 f'<div class="sub">{_hour(r["local_hour"])}</div>{weather_note((conditions or {}).get(r["hub"]))}</div>'
                 f'{_risk(r["departure"], "Departures late", r.get("trend", {}).get("departure"), r.get("change_3h", {}).get("departure"))}'
                 f'{_risk(r["arrival"], "Arrivals late", r.get("trend", {}).get("arrival"), r.get("change_3h", {}).get("arrival"))}{flag}</div>')
    return (f'<div class="board" id="board" role="table" aria-label="Current delay risk by hub">'
            f'{head}{body}</div>')


def _legend(bands: dict | None) -> str:
    if not bands:
        return ""
    lo, hi = int(bands["low_below"]), int(bands["high_from"])
    return ('<ul class="legend" aria-label="What the colors mean">'
            f'<li class="Low">Low: under {lo}%</li>'
            f'<li class="Moderate">Moderate: {lo}% to {hi - 1}%</li>'
            f'<li class="High">High: {hi}% or more</li></ul>')


def day_peak(hours: list[dict]) -> str:
    """'peak 34%' for the busiest hour in the strip (the latest one if tied), or '' when none had a reading.

    The number repeats what the colors say, so the strip reads without relying on color alone."""
    known = [(h["pct"], h["start_utc"]) for h in hours if h["pct"] is not None]
    if not known:
        return ""
    best = max(known, key=lambda k: (k[0], k[1]))
    return f"peak {int(best[0])}% at {best[1][11:13]}:00"


def day_strips(strips: list[dict] | None, pages: dict | None = None) -> str:
    """A row of 24 hour-cells per hub, colored by the worst risk that hour. Left out with no history."""
    if not strips:
        return ""
    rows = ""
    for st in strips:
        cells, known = "", [h["pct"] for h in st["hours"] if h["pct"] is not None]
        for h in st["hours"]:
            hh = h["start_utc"][11:13]
            if h["pct"] is None:
                cells += f'<i class="none" title="{hh}:00 UTC: no reading"></i>'
            else:
                cells += f'<i class="{escape(h["level"])}" title="{hh}:00 UTC: {int(h["pct"])}%"></i>'
        label = (f'{st["airline"]} at {st["hub"]}: highest reading in the last 24 hours {max(known)}%, '
                 f'lowest hourly peak {min(known)}%')
        rows += (f'<div class="strip"><span class="hub2">{hub_link(st["hub"], pages)}</span>'
                 f'<span class="cells" role="img" aria-label="{escape(label)}">{cells}</span>'
                 f'<span class="peak">{day_peak(st["hours"])}</span></div>')
    return ('<h2 id="day">The last 24 hours</h2><p>Each square is one hour, oldest on the left. The color is the '
            'worst departure or arrival risk logged in that hour.</p>'
            f'<div class="strips">{rows}</div>')


def _hh(hour: int) -> str:
    return f"{int(hour):02d}:00 UTC"


def week_section(rows: list[dict] | None, pages: dict | None = None) -> str:
    """The last seven days per hub, as a table. Left out while the log is too young for it."""
    if not rows:
        return ""
    body = "".join(
        f'<tr><th scope="row">{hub_link(r["hub"], pages)}</th><td class="n">{int(r["mean_pct"])}%</td>'
        f'<td class="n">{int(r["max_pct"])}%</td><td class="n">{int(r["share_high_pct"])}%</td>'
        f'<td class="n">{_hh(r["calmest_hour_utc"])}</td><td class="n">{_hh(r["busiest_hour_utc"])}</td></tr>'
        for r in rows)
    days = max(int(r["days"]) for r in rows)
    return ('<h2 id="week">The last 7 days</h2>'
            f'<p>From this page&rsquo;s own log, over {days} {"day" if days == 1 else "days"} of readings. Each reading is the '
            'hub&rsquo;s worst departure or arrival risk in one run. Hours are UTC, the median reading at that hour.</p>'
            '<div class="scroll" role="region" aria-label="Seven-day table, scrolls sideways on small screens" tabindex="0">'
            '<table class="week"><thead><tr><th scope="col">Hub</th><th scope="col">Average</th>'
            '<th scope="col">Peak</th><th scope="col">Runs in the high band</th><th scope="col">Calmest hour</th>'
            f'<th scope="col">Busiest hour</th></tr></thead><tbody>{body}</tbody></table></div>')


RELI_SIZE, RELI_PAD = 260, 46


def reliability_chart(rows: list[dict]) -> str:
    """Predicted against actual late share. A perfect model sits on the dashed diagonal; each dot is
    one prediction bucket, drawn bigger when more flights were checked."""
    if not rows:
        return ""
    top = max(20, -(-max(max(r["predicted"], r["observed"]) for r in rows) // 10) * 10)   # round up to 10
    span = RELI_SIZE - 2 * RELI_PAD
    def x(v): return RELI_PAD + v / top * span
    def y(v): return RELI_SIZE - RELI_PAD - v / top * span
    biggest = max(r["n"] for r in rows) or 1
    ticks = "".join(
        f'<text class="tick" x="{x(t):.1f}" y="{RELI_SIZE - RELI_PAD + 14}" text-anchor="middle">{t}%</text>'
        f'<text class="tick" x="{RELI_PAD - 6}" y="{y(t) + 3:.1f}" text-anchor="end">{t}%</text>'
        for t in range(0, top + 1, top // 2))
    dots = "".join(
        f'<circle cx="{x(r["predicted"]):.1f}" cy="{y(r["observed"]):.1f}" '
        f'r="{3 + 5 * (r["n"] / biggest) ** 0.5:.1f}"><title>Model said {r["predicted"]}%, '
        f'actually late {r["observed"]}% ({r["n"]:,} flights)</title></circle>' for r in rows)
    worst = max(rows, key=lambda r: abs(r["predicted"] - r["observed"]))
    gap = abs(worst["predicted"] - worst["observed"])
    label = (f"Chart of predicted against actual late share. Dots sit close to the diagonal; "
             f"the largest gap is {gap} points, at a predicted {worst['predicted']}%.")
    return (f'<svg class="reli" viewBox="0 0 {RELI_SIZE} {RELI_SIZE}" role="img" aria-label="{escape(label)}">'
            f'<line class="diag" x1="{x(0):.1f}" y1="{y(0):.1f}" x2="{x(top):.1f}" y2="{y(top):.1f}"/>'
            f'<line class="axis" x1="{x(0):.1f}" y1="{y(0):.1f}" x2="{x(top):.1f}" y2="{y(0):.1f}"/>'
            f'<line class="axis" x1="{x(0):.1f}" y1="{y(0):.1f}" x2="{x(0):.1f}" y2="{y(top):.1f}"/>'
            f'{ticks}{dots}'
            f'<text class="tick" x="{RELI_SIZE / 2}" y="{RELI_SIZE - 4}" text-anchor="middle">Model said</text>'
            f'<text class="tick" x="8" y="{RELI_SIZE / 2}" text-anchor="middle" '
            f'transform="rotate(-90 8 {RELI_SIZE / 2})">Actually late</text></svg>')


def _change(points: int) -> str:
    return "same" if points == 0 else f"+{points}" if points > 0 else f"&minus;{abs(points)}"


def what_if(rows: list[dict] | None) -> str:
    """A table of the model's answer if each hub's weather were something else (made-up cases, not
    forecasts). Every cell says its band in words as well as by the colored edge. Left out when empty."""
    if not rows:
        return ""
    heads = "".join(f'<th scope="col">{escape(c["label"])}</th>' for c in rows[0]["cases"])
    body = ""
    for r in rows:
        cells = "".join(f'<td class="n {escape(c["level"])}">{int(c["pct"])}%'
                        f'<small>{escape(c["level"])}, {_change(int(c["change"]))}</small></td>'
                        for c in r["cases"])
        body += (f'<tr><th scope="row">{escape(r["hub"])}</th>'
                 f'<td class="n {escape(r["now_level"])}">{int(r["now_pct"])}%'
                 f'<small>{escape(r["now_level"])}, right now</small></td>{cells}</tr>')
    return ('<h2 id="what-if">What would change the number?</h2>'
            '<p>The model&rsquo;s answer if the weather at each hub were different, with the airline, hour and '
            'day left as they are. These are made-up situations, not forecasts. They show what the model has '
            'learned about weather.</p>'
            f'<div class="scroll" role="region" aria-label="What-if table, scrolls sideways on small screens" tabindex="0"><table class="whatif"><thead><tr><th scope="col">Hub</th>'
            f'<th scope="col">Now</th>{heads}</tr></thead><tbody>{body}</tbody></table></div>')


def usual_line(rows: list[dict] | None, pages: dict | None = None) -> str:
    """One chip per hub saying whether its reading is high for this time of day, from the page's own log.
    Left out while the log is too young."""
    if not rows:
        return ""
    chips = "".join(f'<li class="{"up" if r["change"] > 0 and r["word"] != "about usual" else ""}">'
                    f'<b>{hub_link(r["hub"], pages)}</b> {escape(r["word"])}<small>usually {int(r["usual_pct"])}% '
                    f'at this hour, over {int(r["days"])} days</small></li>' for r in rows)
    return f'<ul class="usual" aria-label="Compared with this hub\'s usual">{chips}</ul>'


def reacts_section(curves: list[dict] | None) -> str:
    """How the model's average answer moves as one weather input changes. Left out when empty."""
    charts = sv.reacts(curves)
    if not charts:
        return ""
    return ('<h2 id="reacts">How does the model react to weather?</h2>'
            '<p>Each chart changes one thing, such as visibility, and shows the model&rsquo;s average answer '
            'across today&rsquo;s readings. All charts share one scale, so a steeper line means that input '
            'matters more to the model. This is what the model learned, not a forecast.</p>' + charts)


def _calibration(rows: list[dict]) -> str:
    if not rows:
        return ""
    return (reliability_chart(rows) + '<details class="reli-table"><summary>Show the numbers</summary>'
            + _calibration_table(rows) + "</details>")


def _calibration_table(rows: list[dict]) -> str:
    trs = "".join(f'<tr><td class="n">{r["predicted"]}%</td><td class="n">{r["observed"]}%</td>'
                  f'<td class="n">{r["n"]:,}</td></tr>' for r in rows)
    return ('<table><thead><tr><th>Model said</th><th>Actually late</th><th>Flights checked</th></tr>'
            f'</thead><tbody>{trs}</tbody></table>')


def accuracy_bars(title: str, d: dict) -> str:
    """Model against the do-nothing guesses, all on one 0-100% scale so the gap is honest."""
    items = [("Always guess &ldquo;on time&rdquo;", d["always_on_time"], "base")]
    if d.get("simple_rule") is not None:
        items.append(("Simple rule, no model", d["simple_rule"], "base"))
    items.append(("The model", d["accuracy"], "model"))
    rows = "".join(
        f'<li class="{kind}"><span class="nm">{name}</span>'
        f'<span class="track" aria-hidden="true"><i style="width:{min(max(v, 0), 100):g}%"></i></span>'
        f'<b>{v:g}%</b></li>' for name, v, kind in items)
    return f'<figure class="acc"><figcaption>{escape(title)}</figcaption><ul>{rows}</ul></figure>'


def _per_flight(p: dict | None) -> str:
    if not p:
        return ""
    def line(name, d):
        rule = f", a simple rule with no model gets {d['simple_rule']}%" if d["simple_rule"] is not None else ""
        return (f"<li><b>{name}:</b> {d['accuracy']}% correct (always guessing &ldquo;on time&rdquo; "
                f"gets {d['always_on_time']}%{rule}).</li>")
    return ("<h2 id=\"sharper\">The sharper model, and why it isn&rsquo;t live</h2>"
            "<p>With each flight&rsquo;s schedule and aircraft history, the model is much more accurate. "
            f"Tested on the last 61 days it had never seen (data through {escape(p['data_to'])}):</p><ul>"
            + line("Arrivals, forecast after takeoff", p["arrivals_after_takeoff"])
            + line("Departures, forecast before departure", p["departures_before_departure"])
            + "</ul>"
            + accuracy_bars("Arrivals, forecast after takeoff: share of flights called correctly", p["arrivals_after_takeoff"])
            + accuracy_bars("Departures, forecast before departure: share of flights called correctly", p["departures_before_departure"])
            + "<p class=\"note\">Free live feeds do not include per-flight schedules, so this page "
              "uses the weather-only model above. Adding a paid schedule feed would make live per-flight "
              "forecasts possible.</p>")


def faq(bands: dict | None) -> str:
    """Six short questions a first-time reader asks, as closed details elements (no script needed)."""
    lo, hi = (int(bands["low_below"]), int(bands["high_from"])) if bands else band_edges(None)
    items = [
        ("What does the percentage mean?",
         "The chance that a typical flight of that airline, leaving or arriving at that hub this hour, is 15 or more "
         "minutes late. Fifteen minutes is the definition the US Bureau of Transportation Statistics uses for &ldquo;late&rdquo;."),
        ("What do Low, Moderate and High mean?",
         f"Low is under {lo}%, Moderate is {lo}% to {hi - 1}% and High is {hi}% or more. In the training data about 27% "
         "of flights were late, so a reading near that is ordinary."),
        ("Is this a forecast for my flight?",
         "No. It is a gauge of current conditions at the hub, from the weather there, the time of day and the airline. "
         "It does not know your flight number, your aircraft or your gate."),
        ("How often does it update?",
         "The page is rebuilt every 30 minutes, and an open tab checks again every 15. The time at the top is when the "
         "last build scored the weather."),
        ("Why is a hub missing?",
         "A hub is left off when there is no recent weather report for it. The page never fills the gap with old weather."),
        ("Can I use the data?",
         "Yes. The files in the footer are the same numbers the page shows, and each hub has its own page and file. "
         "The feed posts a new item when a hub changes band."),
    ]
    body = "".join(f"<details><summary>{q}</summary><p>{a}</p></details>" for q, a in items)
    return f'<h2 id="faq">Questions</h2><div class="faq">{body}</div>'


def _missing(names: list[str]) -> str:
    if not names:
        return ""
    return ('<p class="note" style="margin-top:12px">No current weather report for: '
            + ", ".join(escape(n) for n in names) + ". They are left off until the next update.</p>")


ROBOTS = f"User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n"


def render_sitemap(lastmod: str, hubs: list[str] | None = None) -> str:
    """A sitemap of the board and each hub page, so search engines see the date they were last rebuilt
    (YYYY-MM-DD). Hub codes come from the build, in the order given."""
    urls = [SITE] + [f"{SITE}hubs/{h}.html" for h in hubs or []]
    body = "".join(f"  <url><loc>{escape(u)}</loc><lastmod>{escape(lastmod)}</lastmod>"
                   f"<changefreq>hourly</changefreq></url>\n" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + '</urlset>\n')


def feed_state(data: dict) -> str:
    """A short fingerprint of which band each hub is in. The feed entry id uses it, so a feed reader
    shows a new item when a hub changes band and not every half hour."""
    parts = ",".join(f'{h["hub"]}={h["level"]}' for h in data.get("hubs") or [])
    return hashlib.sha1(parts.encode()).hexdigest()[:8]


def render_feed(data: dict) -> str:
    """An Atom feed with one entry for today's current band pattern: the outlook sentence and each hub's
    worst reading. The entry id is the day plus the pattern (feed_state), so readers see a new item only
    when a hub changes band, and the same item is updated in place otherwise."""
    stamp = data["generated_at_utc"]
    day = stamp[:10]
    updated = f"{stamp[:10]}T{stamp[11:16]}:00Z" if len(stamp) >= 16 else stamp
    hubs = data.get("hubs") or []
    lines = "".join(f'<li>{escape(h["city"])} ({escape(h["hub"])}): {int(h["pct"])}%, {escape(h["level"])}</li>'
                    for h in hubs)
    title = data.get("outlook") or "Delay Radar update"
    body = escape(f"<p>{escape(title)}</p><ul>{lines}</ul>")
    summary = title + "".join(f' {h["city"]} {int(h["pct"])}%.' for h in hubs)      # plain text, for readers that show no html
    host = SITE.split("//", 1)[1].split("/", 1)[0]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<feed xmlns="http://www.w3.org/2005/Atom">\n'
            '  <title>Delay Radar</title>\n'
            '  <subtitle>When a hub changes delay band, one new item.</subtitle>\n'
            f'  <link href="{SITE}feed.xml" rel="self"/>\n'
            f'  <link href="{SITE}"/>\n'
            f'  <id>{SITE}</id>\n'
            f'  <updated>{escape(updated)}</updated>\n'
            '  <author><name>Delay Radar</name></author>\n'
            '  <entry>\n'
            f'    <title>{escape(title)}</title>\n'
            f'    <id>tag:{host},{escape(day)}:{feed_state(data)}</id>\n'
            f'    <link href="{SITE}"/>\n'
            f'    <updated>{escape(updated)}</updated>\n'
            f'    <summary>{escape(summary)}</summary>\n'
            f'    <content type="html">{body}</content>\n'
            '  </entry>\n'
            '</feed>\n')


def render_json_feed(data: dict) -> str:
    """The same single item as the Atom feed, as a JSON Feed 1.1 document (feed.json), for readers and scripts
    that would rather not parse XML. It uses the same item id, so a reader that follows both sees one item."""
    stamp = data["generated_at_utc"]
    day = stamp[:10]
    updated = f"{stamp[:10]}T{stamp[11:16]}:00Z" if len(stamp) >= 16 else stamp
    hubs = data.get("hubs") or []
    title = data.get("outlook") or "Delay Radar update"
    host = SITE.split("//", 1)[1].split("/", 1)[0]
    text = title + "".join(f' {h["city"]} {int(h["pct"])}%.' for h in hubs)
    items = "".join(f'<li>{escape(h["city"])} ({escape(h["hub"])}): {int(h["pct"])}%, {escape(h["level"])}</li>'
                    for h in hubs)
    doc = {"version": "https://jsonfeed.org/version/1.1", "title": "Delay Radar",
           "description": "When a hub changes delay band, one new item.",
           "home_page_url": SITE, "feed_url": f"{SITE}feed.json", "language": "en",
           "items": [{"id": f"tag:{host},{day}:{feed_state(data)}", "url": SITE, "title": title,
                      "content_text": text, "content_html": f"<p>{escape(title)}</p><ul>{items}</ul>",
                      "date_modified": updated}]}
    return json.dumps(doc, indent=1) + "\n"


SECURITY_VALID_DAYS = 90


def render_security(now: datetime) -> str:
    """security.txt (RFC 9116) at the site root: where to report a problem and when this file goes stale.
    The build rewrites it every run, so Expires always lies ahead of the live copy. GitHub's artifact upload
    skips hidden folders, so it lives at /security.txt, the location the RFC allows for older sites."""
    expires = (now + timedelta(days=SECURITY_VALID_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return (f"Contact: {REPO}/security/advisories/new\n"
            f"Expires: {expires}\n"
            f"Policy: {REPO}/blob/main/SECURITY.md\n"
            f"Canonical: {SITE}security.txt\n"
            "Preferred-Languages: en\n")


def render_404(hubs: list[dict] | None = None) -> str:
    """Shown by GitHub Pages for any address that does not exist. Same look, a way back to the board
    and, when the build has hubs, straight to each hub page (absolute addresses, as the page can be
    served from any path)."""
    chips = "".join(f'<li><a href="{SITE}hubs/{escape(h["hub"])}.html">{escape(h["city"])} ({escape(h["hub"])})</a></li>'
                    for h in hubs or [])
    jump = f'<p>Or go straight to a hub:</p><ul class="usual">{chips}</ul>' if chips else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark light">
<meta name="theme-color" content="#0a1220" media="(prefers-color-scheme:dark)">
<meta name="theme-color" content="#eef2f9" media="(prefers-color-scheme:light)">
<meta name="robots" content="noindex">
<title>Page not found | Delay Radar</title>
<link rel="icon" href="{FAVICON}">
<style>{CSS}</style></head>
<body><main>
<h1>Page not found</h1>
<p class="lede">There is nothing at this address. The live delay board is on the home page.</p>
<p><a href="{SITE}">Go to the Delay Radar board</a></p>
{jump}
</main></body></html>
"""


def gap_words(gap) -> str:
    """', within 0.5 points on average' for the trust note, or nothing when the gap is unknown."""
    if not isinstance(gap, (int, float)) or isinstance(gap, bool) or gap != gap or gap < 0:
        return ""
    return f", within {gap:g} {'point' if gap == 1 else 'points'} on average"


NAV = (("board", "Board"), ("day", "Last 24 hours"), ("week", "Last 7 days"), ("what-if", "What if"), ("reacts", "The model"), ("trust", "Trust the numbers"), ("faq", "Questions"))


def nav(data: dict) -> str:
    """A slim bar of links to the page's sections. Only links to sections that are on the page."""
    keep = [(i, t) for i, t in NAV if i in ("board", "trust", "faq") or (i == "day" and data.get("day_strip")) or (i == "week" and data.get("week"))
            or (i == "what-if" and data.get("scenarios")) or (i == "reacts" and data.get("sensitivity"))]
    links = "".join(f'<a href="#{i}">{t}</a>' for i, t in keep)
    return f'<nav class="nav" aria-label="Sections"><b>Delay Radar</b>{links}</nav>'


def scope(data: dict) -> str:
    """The radar and its caption, or nothing when there are no hubs to draw."""
    radar = sv.radar(data.get("hubs"), data.get("network"), *band_edges(data.get("bands")))
    if not radar:
        return ""
    return (f'<div class="scope">{radar}<p class="radar-cap">Each dot is a hub. '
            'The farther from the centre, the higher its worst reading.</p></div>')


def band_edges(bands: dict | None) -> tuple[int, int]:
    """The 15 and 30 that the radar rings sit on, from the data so they follow any change of bands."""
    b = bands or {}
    return int(b.get("low_below", 15)), int(b.get("high_from", 30))


FILES_LINKED = ("data.json", "data.csv", "history.json", "status.json", "quality.json", "feed.xml")


def reliability_note(quality: dict | None) -> str:
    """One sentence on how the two outside feeds have behaved over the last week, and whether the freshness
    objective held. Empty when there is nothing to say yet (no feed checks, or an older quality file)."""
    if not quality:
        return ""
    feeds = [f for f in quality.get("sources", []) if f["checks"]]
    names = {"weather": "weather feed", "faa": "FAA feed"}
    parts = [f'{names.get(f["source"], escape(f["source"]))} {f["uptime_pct"]:g}%' for f in feeds]
    note = f'Last 7 days, calls that worked: {", ".join(parts)}.' if parts else ""
    objective = quality.get("slo")
    if objective and objective.get("coverage_pct") is not None:
        note += (f' Fresh reading in {objective["coverage_pct"]:g}% of half-hour slots, longest gap '
                 f'{objective["longest_gap_hours"]:g} h.')
    return f"<p>{note.strip()}</p>" if note.strip() else ""


def footer(data: dict, commit: str | None, quality: dict | None = None) -> str:
    """Where the numbers come from, the files behind the page (links that stay on this site), and the code."""
    files = "".join(f'<li><a href="{n}">{n}</a></li>' for n in FILES_LINKED)
    hubs = "".join(f'<li><a href="hubs/{escape(h["hub"])}.html">{escape(h["hub"])}</a> '
                   f'(<a href="hubs/{escape(h["hub"])}.json">json</a>)</li>' for h in data.get("hubs") or [])
    per_hub = f'<h3>One page and one file per hub</h3><ul>{hubs}</ul>' if hubs else ""
    return ('<footer><div><h3>Where the numbers come from</h3>'
            '<p>BTS on-time data and Iowa Environmental Mesonet weather history trained the model. '
            'Live NOAA METAR reports and FAA airport status feed it every 30 minutes.</p>'
            f'{reliability_note(quality)}</div>'
            f'<div><h3>The files behind this page</h3><ul>{files}</ul></div>'
            f'<div>{per_hub}<h3 style="margin-top:12px">Code</h3>'
            f'<p><a href="{REPO}">github.com/Amir-Mirkazemi/delay-radar</a>: code, tests and method.{build_note(commit)}</p></div>'
            '</footer>')


def build_note(commit: str | None) -> str:
    """' Build 0983a09.' linking to that commit, or nothing when the build id is unknown or not a hex id."""
    if not commit or not all(c in "0123456789abcdef" for c in commit):
        return ""
    return f' Build <a href="{REPO}/commit/{commit}">{commit}</a>.'


def render(data: dict, commit: str | None = None, quality: dict | None = None) -> str:
    lm = data["live_model"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark light">
<meta name="theme-color" content="#0a1220" media="(prefers-color-scheme:dark)">
<meta name="theme-color" content="#eef2f9" media="(prefers-color-scheme:light)">
<meta http-equiv="refresh" content="{REFRESH_SECONDS}">
<title>{TITLE}</title>
<meta name="description" content="{escape(description(data))}">
<meta property="og:type" content="website">
<meta property="og:title" content="{TITLE}">
<meta property="og:description" content="{escape(description(data))}">
<meta property="og:url" content="{SITE}">
<meta name="twitter:card" content="summary">
<link rel="icon" href="{FAVICON}">
<link rel="manifest" href="manifest.webmanifest">
<link rel="alternate" type="application/atom+xml" title="Delay Radar: band changes" href="feed.xml">
<link rel="alternate" type="application/feed+json" title="Delay Radar: band changes (JSON Feed)" href="feed.json">
<link rel="alternate" type="application/json" title="Today's readings" href="data.json">
<style>{CSS}</style></head>
<body><a class="skip" href="#board">Skip to the delay board</a>
{nav(data)}
<main>
<header class="top">
<div class="intro">
<p class="live"><i aria-hidden="true"></i>Updated {escape(data["generated_at_utc"][11:16])} UTC, rebuilt every 30 minutes</p>
<h1>Delay Radar</h1>
<p class="lede">The chance that a typical flight is 15 or more minutes late right now, for five airlines at their main hubs.</p>
{_outlook(data.get("outlook"))}{_highest(data.get("highest"))}
</div>
{scope(data)}
</header>
{network_summary(data.get("network"))}
{usual_line(data.get("usual"), {h["hub"]: h["city"] for h in data.get("hubs") or []})}
{sv.hub_map(data.get("hubs"), linked=True)}
{_board(data["board"], data.get("conditions"), {h["hub"]: h["city"] for h in data.get("hubs") or []})}
{_legend(data.get("bands"))}
{_missing(data.get("missing", []))}
<p class="note" style="margin-top:12px">Updated {escape(data["generated_at_utc"])} (UTC). Each number is for a typical flight of that airline at that hub this hour, not for a specific flight number.</p>

{day_strips(data.get("day_strip"), {h["hub"]: h["city"] for h in data.get("hubs") or []})}
{week_section(data.get("week"), {h["hub"]: h["city"] for h in data.get("hubs") or []})}
{what_if(data.get("scenarios"))}
{reacts_section(data.get("sensitivity"))}
<h2 id="trust">Can you trust these numbers?</h2>
<p>I checked the model on {lm["n_test"]:,} flights it had never seen. When it said a flight had a given chance of being late, here is how often flights actually were:</p>
{_calibration(data["calibration"])}
<p class="note">The predictions line up with reality{gap_words(data.get("calibration_gap"))}, so a 40% reading means about 4 in 10 such flights ran late. As a yes-or-no call, though, this weather-only model is only modestly better than guessing: {lm["accuracy"]}% correct against {lm["always_on_time"]}% for always guessing &ldquo;on time&rdquo; (AUC {lm["auc"]}). Use it as a risk gauge, not a verdict.</p>
{_per_flight(data["per_flight"])}
{faq(data.get("bands"))}
{footer(data, commit, quality)}
</main></body></html>
"""
