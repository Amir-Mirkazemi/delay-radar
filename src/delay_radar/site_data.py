"""Turn live scores and saved model metrics into the plain data the page shows.

Kept separate from the HTML so the wording and the numbers can be tested without parsing markup."""
import csv
import io
from datetime import timedelta

import pandas as pd

from delay_radar import weather_words as ww

SCHEMA_VERSION = 1       # bump when a key in data.json is renamed or removed
LOW, HIGH = 0.15, 0.30   # risk bands: under 15% low, 15-30% moderate, 30%+ high


def level(risk: float) -> str:
    return "Low" if risk < LOW else "Moderate" if risk < HIGH else "High"


def level_of_pct(pct: int) -> str:
    """The band for the whole percent the page shows, so a reading that displays as 30% is never
    labeled below the 'High: 30% or more' that the legend promises."""
    return level(pct / 100)


def _pct(x: float) -> int:
    return int(round(x * 100))


def _pct1(x: float) -> float:
    """Tested accuracies keep one decimal so the page matches the README (94.7, not 95)."""
    return round(x * 100, 1)


TREND_MAX_POINTS = 48    # 24 hours of readings at one every 30 minutes


def trend(history: dict | None, hub: str, airline: str, direction: str) -> list[int]:
    """The last day's readings, oldest first, as whole percents (empty when there is no history)."""
    pts = (history or {}).get((hub, airline, direction), [])
    return [pct for _, pct in pts][-TREND_MAX_POINTS:]


CHANGE_HOURS = 3
CHANGE_TOLERANCE_MIN = 45    # how far from exactly 3 hours ago the comparison reading may be


def change_3h(history: dict | None, hub: str, airline: str, direction: str, current: int) -> int | None:
    """Points up or down from the reading about three hours before the newest one.

    None when the log has no reading close enough to that moment, so the page says nothing rather
    than comparing against something stale."""
    pts = (history or {}).get((hub, airline, direction), [])
    if not pts:
        return None
    target = pts[-1][0] - timedelta(hours=CHANGE_HOURS)
    when, pct = min(pts, key=lambda p: abs(p[0] - target))
    if abs(when - target) > timedelta(minutes=CHANGE_TOLERANCE_MIN):
        return None
    return int(current) - int(pct)


def board(scored: pd.DataFrame, airlines: list[dict], history: dict | None = None) -> list[dict]:
    """One row per airline at its hub, in the order given in config.yaml."""
    rows = []
    for a in airlines:
        sub = scored[(scored["hub"] == a["hub"]) & (scored["airline"] == a["name"])]
        if sub.empty:
            continue
        by_dir = sub.set_index("direction")
        row = {"hub": a["hub"], "airline": a["name"], "local_hour": int(sub["local_hour"].iloc[0]),
               "faa_program": bool(sub["faa_program"].any())}
        for d in ("departure", "arrival"):
            r = float(by_dir.loc[d, "risk"])
            pct = _pct(r)
            row[d] = {"pct": pct, "level": level_of_pct(pct)}
        row["trend"] = {d: trend(history, a["hub"], a["name"], d) for d in ("departure", "arrival")}
        row["change_3h"] = {d: change_3h(history, a["hub"], a["name"], d, row[d]["pct"])
                            for d in ("departure", "arrival")}
        rows.append(row)
    return rows


WEATHER_COLS = ["temp_f", "vis_mi", "wind_kt", "gust_kt", "ceiling_ft", "thunder"]


def conditions(scored: pd.DataFrame) -> dict:
    """Current weather per hub in plain words, keyed by hub code.

    Hubs whose weather columns are missing or empty are left out, so a page built from a table
    without weather (older snapshots, tests) simply shows nothing."""
    if scored.empty or not set(WEATHER_COLS) <= set(scored.columns):
        return {}
    out = {}
    for hub, g in scored.groupby("hub", sort=True):
        w = {c: g[c].iloc[0] for c in WEATHER_COLS}
        if all(pd.isna(v) for v in w.values()):
            continue
        w = {c: (None if pd.isna(v) else (float(v) if c != "thunder" else int(v))) for c, v in w.items()}
        cat = ww.flight_category(w["vis_mi"], w["ceiling_ft"])
        seen = g["obs_utc"].iloc[0] if "obs_utc" in g.columns else None
        out[hub] = {"category": cat, "category_words": ww.CATEGORY_WORDS.get(cat, ""),
                    "summary": ww.summary(w), "watch": ww.drivers(w), **w,
                    "observed_utc": None if pd.isna(seen) else str(seen)}
    return out


STRIP_HOURS = 24


def day_strip(history: dict | None, airlines: list[dict]) -> list[dict]:
    """One cell per clock hour (UTC) for the last 24 hours, per hub: the worst reading in that hour.

    The newest hour is the last cell. Hours with no reading are None, so a gap in the log shows as
    a gap. Empty list when there is no history at all."""
    if not history:
        return []
    newest = max(t for pts in history.values() for t, _ in pts)
    last = newest.replace(minute=0, second=0, microsecond=0)
    starts = [last - timedelta(hours=STRIP_HOURS - 1 - i) for i in range(STRIP_HOURS)]
    out = []
    for a in airlines:
        worst: dict = {}
        for d in ("departure", "arrival"):
            for t, pct in history.get((a["hub"], a["name"], d), []):
                h = t.replace(minute=0, second=0, microsecond=0)
                worst[h] = max(worst.get(h, pct), pct)
        if not worst:
            continue
        out.append({"hub": a["hub"], "airline": a["name"],
                    "hours": [{"start_utc": h.strftime("%Y-%m-%dT%H:00Z"),
                               "pct": worst.get(h),
                               "level": level_of_pct(worst[h]) if h in worst else None} for h in starts]})
    return out


HISTORY_HOURS = 24


def history_doc(history: dict | None, generated_at_utc: str) -> dict:
    """The last day of readings as a published file, one entry per hub, airline and direction.

    Times are ISO 8601 UTC. Series are sorted by hub, airline and direction so the file does not
    change order from one build to the next."""
    out = []
    for (hub, airline, direction), pts in sorted((history or {}).items()):
        if not pts:
            continue
        out.append({"hub": hub, "airline": airline, "direction": direction,
                    "readings": [{"time_utc": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "risk_pct": int(pct)}
                                 for t, pct in pts]})
    return {"schema_version": SCHEMA_VERSION, "generated_at_utc": generated_at_utc,
            "hours": HISTORY_HOURS, "series": out}


def hub_sentence(city: str, band: str, airlines: list[dict]) -> str:
    """'Seattle is in the high band: the highest reading is 34% (Alaska, departures).' One line a hub page,
    a link preview and a script can all quote."""
    best = None
    for row in airlines:
        for d in ("departure", "arrival"):
            if best is None or row[d]["pct"] > best[1]["pct"]:
                best = (row["airline"], row[d], d)
    if best is None:
        return f"{city} has no current reading."
    airline, cell, direction = best
    return f"{city} is in the {band.lower()} band: the highest reading is {int(cell['pct'])}% ({airline}, {direction}s)."


def hub_docs(data: dict, history_doc_: dict) -> dict[str, dict]:
    """One small document per hub, keyed by file name ("hubs/ATL.json"), for people who want one
    airport without parsing the whole of data.json. Built only from the data already assembled."""
    out = {}
    for h in data.get("hubs") or []:
        hub = h["hub"]
        what_if = next((e["cases"] for e in data.get("scenarios") or [] if e["hub"] == hub), None)
        usual = next(({k: e[k] for k in ("usual_pct", "days", "change", "word")}
                      for e in data.get("usual") or [] if e["hub"] == hub), None)
        week = next(({k: e[k] for k in e if k != "hub"} for e in data.get("week") or [] if e["hub"] == hub), None)
        streak = next(({k: e[k] for k in e if k != "hub"} for e in data.get("streaks") or [] if e["hub"] == hub), None)
        out[f"hubs/{hub}.json"] = {
            "schema_version": SCHEMA_VERSION, "generated_at_utc": data["generated_at_utc"],
            "hub": hub, "city": h["city"], "pct": h["pct"], "level": h["level"],
            "summary": hub_sentence(h["city"], h["level"], [r for r in data["board"] if r["hub"] == hub]),
            "airlines": [r for r in data["board"] if r["hub"] == hub],
            "what_if": what_if, "usual": usual, "week": week, "streak": streak,
            "series": [{k: v for k, v in s.items() if k != "hub"}
                       for s in history_doc_.get("series", []) if s["hub"] == hub]}
    return out


def highest(rows: list[dict]) -> dict | None:
    """The single riskiest hub and direction right now (first one wins a tie)."""
    best = None
    for r in rows:
        for d in ("departure", "arrival"):
            if best is None or r[d]["pct"] > best["pct"]:
                best = {"hub": r["hub"], "airline": r["airline"], "direction": d,
                        "pct": r[d]["pct"], "level": r[d]["level"]}
    return best


def hub_summary(rows: list[dict], airports: dict | None) -> list[dict]:
    """One entry per hub that was scored, for the map: where it is, its worst reading and band.

    Hubs come out in config order. A hub with no airport entry (or no reading) is left out."""
    out = []
    for hub, info in (airports or {}).items():
        mine = [r for r in rows if r["hub"] == hub]
        cells = [r[d] for r in mine for d in ("departure", "arrival")]
        if not cells:
            continue
        worst = max(cells, key=lambda c: c["pct"])
        out.append({"hub": hub, "city": info["city"], "lat": info["lat"], "lon": info["lon"],
                    "airlines": [r["airline"] for r in mine],
                    "pct": worst["pct"], "level": worst["level"],
                    "faa_program": any(r["faa_program"] for r in mine)})
    return out


def lowest(rows: list[dict]) -> dict | None:
    """The calmest hub and direction right now (first one wins a tie)."""
    best = None
    for r in rows:
        for d in ("departure", "arrival"):
            if best is None or r[d]["pct"] < best["pct"]:
                best = {"hub": r["hub"], "airline": r["airline"], "direction": d,
                        "pct": r[d]["pct"], "level": r[d]["level"]}
    return best


def network_trend(history: dict | None) -> list[int]:
    """Average risk across all series at each logged moment, oldest first, newest 48 at most.

    Every 30-minute run logs all hubs at the same timestamp, so averaging per timestamp gives
    the network's own line. A moment where only some hubs were logged still counts, from the
    hubs that were."""
    by_time: dict = {}
    for pts in (history or {}).values():
        for t, pct in pts:
            by_time.setdefault(t, []).append(pct)
    line = [int(sum(v) / len(v) + 0.5) for _, v in sorted(by_time.items())]
    return line[-TREND_MAX_POINTS:]


def network(rows: list[dict], history: dict | None = None) -> dict | None:
    """The whole picture in one object: average risk across every hub and direction, how many of
    them sit in each band, and the calmest reading. None when no hub could be scored."""
    cells = [r[d] for r in rows for d in ("departure", "arrival")]
    if not cells:
        return None
    avg = int(sum(c["pct"] for c in cells) / len(cells) + 0.5)       # half up, as people round
    counts = {lv: sum(1 for c in cells if c["level"] == lv) for lv in ("Low", "Moderate", "High")}
    return {"average_pct": avg, "level": level_of_pct(avg), "counts": counts, "readings": len(cells),
            "calmest": lowest(rows), "trend": network_trend(history)}


def _join(names: list[str]) -> str:
    """'Seattle', 'Seattle and Dallas', 'Seattle, Dallas and Atlanta'."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def outlook(hubs: list[dict]) -> str | None:
    """One plain sentence on the whole board, from each hub's worst reading.

    It names the hubs in the worst band that is present and says the rest are calmer, so a person who
    reads only this line still knows whether to look closer. None when there are no hubs."""
    if not hubs:
        return None
    n = len(hubs)
    for band, calmer in (("High", "Moderate or Low"), ("Moderate", "Low")):
        hit = [h["city"] for h in hubs if h["level"] == band]
        if not hit:
            continue
        verb = "is" if len(hit) == 1 else "are"
        if len(hit) == n:
            return f"All {n} hubs are in the {band.lower()} band right now." if n > 1 else \
                f"{hit[0]} is in the {band.lower()} band right now."
        rest = n - len(hit)
        return (f"{_join(hit)} {verb} in the {band.lower()} band right now. "
                f"The other {rest} {'hub is' if rest == 1 else 'hubs are'} {calmer}.")
    return f"A calm hour: all {n} hubs are in the low band." if n > 1 else f"A calm hour: {hubs[0]['city']} is in the low band."


def calibration(live_metrics: dict) -> list[dict]:
    return [{"predicted": _pct(r["predicted"]), "observed": _pct(r["observed"]), "n": r["n"]}
            for r in live_metrics.get("reliability", [])]


def calibration_gap(reliability: list[dict]) -> float | None:
    """How far off the model's readings were from what happened, in percentage points.

    The average of |said - actually late| over the reliability bins (raw fractions, so rounding the
    displayed bins does not blur it), weighted by flights in each bin. None when there are no bins or
    no flights, so the page says nothing rather than a made-up zero."""
    total = sum(r["n"] for r in reliability)
    if not reliability or total <= 0:
        return None
    return round(100 * sum(abs(r["predicted"] - r["observed"]) * r["n"] for r in reliability) / total, 1)


def per_flight(pipeline_metrics: dict | None) -> dict | None:
    """The sharper per-flight model's tested results (needs schedule data, so not live)."""
    if not pipeline_metrics:
        return None
    m = pipeline_metrics["metrics"]
    out = {"data_to": pipeline_metrics["data_to"], "rows": pipeline_metrics["rows"]}
    for key in ("arrivals_after_takeoff", "departures_before_departure"):
        part = m[key]
        out[key] = {"accuracy": _pct1(part["accuracy"]),
                    "always_on_time": _pct1(part["baseline_always_on_time"]),
                    "simple_rule": (None if part["baseline_simple_rule"] is None
                                    else _pct1(part["baseline_simple_rule"]))}
    return out


def assemble(scored: pd.DataFrame, airlines: list[dict], live_metrics: dict,
             pipeline_metrics: dict | None, generated_at_utc: str, history: dict | None = None,
             airports: dict | None = None, scenarios: list | None = None,
             sensitivity: list | None = None, usual: list | None = None, week: list | None = None,
             streaks: list | None = None) -> dict:
    rows = board(scored, airlines, history)
    shown = {r["airline"] for r in rows}
    hubs = hub_summary(rows, airports)
    return {"schema_version": SCHEMA_VERSION,
            "generated_at_utc": generated_at_utc,
            "board": rows,
            "highest": highest(rows),
            "network": network(rows, history),
            "hubs": hubs,
            "outlook": outlook(hubs),
            "bands": {"low_below": _pct(LOW), "high_from": _pct(HIGH)},
            "missing": [f'{a["name"]} ({a["hub"]})'
                        for a in airlines if a["name"] not in shown],
            "live_model": {"auc": round(live_metrics["auc"], 3),
                           "accuracy": _pct1(live_metrics["accuracy"]),
                           "always_on_time": _pct1(live_metrics["accuracy_always_on_time"]),
                           "n_test": live_metrics["n_test"]},
            "conditions": conditions(scored),
            "day_strip": day_strip(history, airlines),
            "scenarios": scenarios or [],
            "sensitivity": sensitivity or [],
            "usual": usual or [],
            "week": week or [],
            "streaks": streaks or [],
            "calibration": calibration(live_metrics),
            "calibration_gap": calibration_gap(live_metrics.get("reliability", [])),
            "per_flight": per_flight(pipeline_metrics)}


def quality_markdown(doc: dict | None) -> str:
    """Data health in a few Markdown lines, for the end of the run summary."""
    if not doc:
        return ""
    log = doc["log"]
    head = "Data health: **OK**" if doc["ok"] else "Data health: **needs a look**"
    lines = ["", f"### {head}", "",
             f'- Log: {log["usable_rows"]:,} usable rows over {log["runs"]:,} runs'
             + (f' ({log["first_utc"][:16]} to {log["last_utc"][:16]} UTC)' if log["first_utc"] else "")]
    lines.append(f'- Drift: {doc["drift"]["verdict"]}' + (f' (PSI {doc["drift"]["psi"]})' if doc["drift"]["psi"] is not None else ""))
    if doc["model"]["checksum_ok"] is not None:
        lines.append("- Model file: " + ("matches its checksum" if doc["model"]["checksum_ok"] else "DOES NOT match its checksum"))
    lines += [f"- Problem: {p}" for p in doc["problems"]]
    for f in doc.get("sources", []):
        last = f', last failure {f["last_failure_utc"][:16]} UTC' if f["last_failure_utc"] else ""
        lines.append(f'- Feed {f["source"]}: {f["uptime_pct"]}% of {f["checks"]} calls worked in 7 days{last}')
    objective = doc.get("slo")
    if objective and objective["coverage_pct"] is not None:
        lines.append(f'- Freshness objective: {objective["coverage_pct"]}% of half-hour slots in 7 days, longest gap '
                     f'{objective["longest_gap_hours"]} h, ' + ("met" if objective["met"] else "NOT met"))
    open_now = [i for i in doc.get("incidents", []) if i["closed_utc"] is None]
    if open_now:
        lines.append(f'- Incident open since {open_now[0]["opened_utc"][:16]} UTC')
    return "\n".join(lines) + "\n"


def summary_markdown(data: dict, quality: dict | None = None) -> str:
    """The board as a Markdown table, for the GitHub Actions run summary, then the data health."""
    lines = [f'### Delay Radar, built {data["generated_at_utc"]} UTC', ""]
    if data.get("outlook"):
        lines += [f'> {data["outlook"]}', ""]
    lines += ["| Hub | Airline | Departures late | Arrivals late | FAA program |",
              "|---|---|---|---|---|"]
    for r in data["board"]:
        lines.append(f'| {r["hub"]} | {r["airline"]} | {r["departure"]["pct"]}% {r["departure"]["level"]} '
                     f'| {r["arrival"]["pct"]}% {r["arrival"]["level"]} | {"yes" if r["faa_program"] else "no"} |')
    if data.get("missing"):
        lines += ["", "No weather report for: " + ", ".join(data["missing"])]
    return "\n".join(lines) + "\n" + quality_markdown(quality)


CSV_COLUMNS = ["generated_at_utc", "hub", "airline", "local_hour", "direction", "risk_pct", "level", "faa_program"]


def board_csv(data: dict) -> str:
    """The board as a CSV, one row per airline, hub and direction, for spreadsheets."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(CSV_COLUMNS)
    for r in data["board"]:
        for d in ("departure", "arrival"):
            w.writerow([data["generated_at_utc"], r["hub"], r["airline"], r["local_hour"], d,
                        r[d]["pct"], r[d]["level"], str(r["faa_program"]).lower()])
    return out.getvalue()


HUB_CSV_COLUMNS = ["hub", "airline", "direction", "time_utc", "risk_pct"]


def hub_csv(doc: dict) -> str:
    """One hub's last day of readings as a CSV (hubs/<HUB>.csv), oldest first, for a spreadsheet."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(HUB_CSV_COLUMNS)
    for s in doc.get("series") or []:
        for r in s["readings"]:
            w.writerow([doc["hub"], s["airline"], s["direction"], r["time_utc"], r["risk_pct"]])
    return out.getvalue()


BADGE_COLORS = {"Low": "brightgreen", "Moderate": "yellow", "High": "red"}


def status(data: dict, skipped: dict | None = None, commit: str | None = None) -> dict:
    """A tiny health summary for monitors and scripts: did this build score anything, and how much?

    `ok` is false when no hub could be scored, so a check can alert on it without parsing the page.
    `skipped` says why a hub was left out (hub -> reasons), so a monitor can tell a stalled weather
    feed from a hub that simply had no report. `build.commit` is the short code version that made
    this build (null when run locally), so a bad page can be traced to the change that produced it."""
    n = data.get("network")
    return {"schema_version": SCHEMA_VERSION, "generated_at_utc": data["generated_at_utc"],
            "ok": bool(n), "level": n["level"] if n else None,
            "average_pct": n["average_pct"] if n else None,
            "hubs_scored": len(data.get("hubs") or []) or len({r["hub"] for r in data["board"]}),
            "readings": n["readings"] if n else 0,
            "history_points": len(n["trend"]) if n else 0,
            "missing": data.get("missing", []),
            "skipped": {h: list(r) for h, r in sorted((skipped or {}).items())},
            "build": {"commit": commit or None}}


def badge(data: dict) -> dict:
    """A shields.io 'endpoint' badge: the riskiest hub and direction right now, for the README."""
    h = data.get("highest")
    if not h:
        return {"schemaVersion": 1, "label": "highest risk now", "message": "no data", "color": "lightgrey"}
    return {"schemaVersion": 1, "label": "highest risk now",
            "message": f'{h["airline"]} {h["hub"]} {h["direction"]}s {h["pct"]}%',
            "color": BADGE_COLORS[h["level"]]}
