"""Build a SAMPLE copy of the site with no network, so you can see the page and try the tools.

The weather reports and the 36-hour history below are invented (a different mood at each hub, a gentle
wave in the history). The model is the real saved one, so the numbers show what the page looks like, not
what the weather is. The page carries a banner saying so and the folder has a DEMO.txt, so it cannot be
mistaken for the live page.

    python -m delay_radar.demo [folder]      # default: site/demo, then open index.html in a browser
"""
import json
import math
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from delay_radar import live_model as lm
from delay_radar import live_score as ls
from delay_radar import site_build as sb
from delay_radar.config import ROOT, hubs, icao, load_config

OUT = ROOT / "site" / "demo"
BANNER_CSS = ".demo{background:var(--mid);color:var(--bg);text-align:center;padding:8px 12px;font-weight:600;margin:0}"
BANNER = '<p class="demo" role="note">Sample data. These weather reports and this history are invented. This is not the live page.</p>'
NOTE = ("This folder is a demo built by `python -m delay_radar.demo`.\n"
        "The weather and the history are invented; only the model is real. Do not publish it.\n")
VISIBILITY = ["10+", "3", "1/2", "6", "10+"]


def fake_reports(hub_list: list[str], now: datetime) -> list[dict]:
    """One invented METAR-shaped report per hub, each in a different mood: calm, breezy, foggy, gusty."""
    out = []
    for i, hub in enumerate(hub_list):
        out.append({"icaoId": icao(hub), "obsTime": int((now - timedelta(minutes=12 + i)).timestamp()),
                    "temp": 8 + i * 3, "wspd": 5 + i * 5, "wgst": 28 + i * 3 if i % 2 else None,
                    "visib": VISIBILITY[i % len(VISIBILITY)],
                    "rawOb": f"{icao(hub)} BKN012" if i == 2 else f"{icao(hub)} CLR"})
    return out


def fake_log(cfg: dict, now: datetime, path: Path, runs: int = 72) -> Path:
    """A synthetic 36-hour log, one reading per half hour, so the charts and the strips have something to draw."""
    rows = ["logged_at_utc,hub,airline,direction,local_date,local_hour,risk,faa_program"]
    air = {a["hub"]: a["name"] for a in cfg["airlines"]}
    for k in range(runs, 0, -1):
        t = now - timedelta(minutes=30 * k)
        for i, (hub, name) in enumerate(air.items()):
            for d in ("departure", "arrival"):
                r = 0.14 + 0.07 * math.sin((k + i * 9) / 7.0) + 0.03 * (d == "arrival") + 0.02 * i
                rows.append(f"{t.strftime('%Y-%m-%dT%H:%M:%SZ')},{hub},{name},{d},{t.date()},{t.hour},{max(0.02, r):.4f},False")
    path.write_text("\n".join(rows) + "\n")
    return path


def mark(page: Path) -> None:
    """Put the sample-data banner at the top of one HTML page."""
    html = page.read_text().replace("</style>", BANNER_CSS + "</style>", 1).replace("<body>", "<body>" + BANNER, 1)
    sb.write_atomic(page, html)


def build(out: Path = OUT, now: datetime | None = None) -> Path:
    """Write the sample site into `out` and return the path to its index.html."""
    now = now or datetime.now(timezone.utc)
    cfg = load_config()
    with tempfile.TemporaryDirectory() as tmp:
        log = fake_log(cfg, now, Path(tmp) / "log.csv")
        weather = {r["icaoId"][1:]: ls.weather_features(r) for r in fake_reports(hubs(cfg), now)}
        scored = ls.score(lm.load_bundle(), weather, {h: False for h in hubs(cfg)}, cfg, now)
        history = sb.read_history(now, log)
        live_metrics = json.loads((lm.MODELS / "live.json").read_text())
        sb.build(scored, cfg, live_metrics, None, out, now, history, sb.read_what_if(scored), None, None,
                 sb.read_sensitivity(scored), sb.read_usual(log), log, week=sb.read_week(log), streaks=sb.read_streaks(log))
    for name in ["index.html", "404.html", *sorted(f"hubs/{p.name}" for p in (out / "hubs").glob("*.html"))]:
        mark(out / name)                      # every page that shows invented numbers says so, not only the board
    (out / "DEMO.txt").write_text(NOTE)
    return out / "index.html"


def main(argv: list[str]) -> int:
    page = build(Path(argv[0]) if argv else OUT)
    print(f"Wrote the sample site. Open {page} in a browser. (Sample data; not the live page.)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
