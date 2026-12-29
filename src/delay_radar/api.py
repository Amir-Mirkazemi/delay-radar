"""A small read-only HTTP API over what Delay Radar publishes.

    uvicorn delay_radar.api:app --port 8000          # then open http://localhost:8000/docs

It never scores anything itself. It serves the files the live build already wrote (`hubs/<HUB>.json`,
`quality.json`, `data.json`), read from a folder (DELAY_RADAR_SITE) or, by default, from the public page,
plus daily history from the warehouse when one has been built. Every response is checked by a response
model, so the OpenAPI document at /docs is exactly what is returned."""
import hashlib
import json
import os
import re
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import requests
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict

from delay_radar import movers, slo, warehouse
from delay_radar.config import ROOT
from delay_radar.site_render import REPO

SITE = os.environ.get("DELAY_RADAR_SITE", "https://amir-mirkazemi.github.io/delay-radar")
TTL_SECONDS = 60
_cache: dict[str, tuple[float, object]] = {}


class Reading(BaseModel):
    pct: int
    level: str


class HubSummary(BaseModel):
    hub: str
    city: str
    pct: int
    level: str


class HubList(BaseModel):
    generated_at_utc: str
    hubs: list[HubSummary]


LEVELS = ("Low", "Moderate", "High")
# How /v1/hubs can be ordered. Ties on risk fall back to the hub code, so the order never wobbles between calls.
SORTS = {"name": lambda h: h["hub"], "risk": lambda h: (-h["pct"], h["hub"]), "city": lambda h: (h["city"], h["hub"])}


class Highest(BaseModel):
    hub: str
    airline: str
    direction: str
    pct: int
    level: str


class Summary(BaseModel):
    generated_at_utc: str
    outlook: str | None
    average_pct: int | None
    level: str | None
    counts: dict[str, int]
    highest: Highest | None


class Week(BaseModel):
    hub: str
    generated_at_utc: str
    days: int
    runs: int
    mean_pct: int
    max_pct: int
    share_high_pct: int
    calmest_hour_utc: int
    busiest_hour_utc: int


class Bands(BaseModel):
    low_below: int
    high_from: int
    levels: list[str]


class Compared(BaseModel):
    generated_at_utc: str
    hubs: list[HubSummary]
    highest: str
    lowest: str
    spread_pts: int


class Network(BaseModel):
    generated_at_utc: str
    average_pct: int
    level: str
    counts: dict[str, int]
    readings: int
    calmest: Highest | None


class Usual(BaseModel):
    hub: str
    generated_at_utc: str
    pct: int
    usual_pct: int
    days: int
    change: int
    word: str


class WhatIfRow(BaseModel):
    key: str
    label: str
    pct: int
    level: str
    change: int


class WhatIf(BaseModel):
    hub: str
    generated_at_utc: str
    note: str
    scenarios: list[WhatIfRow]


class AirlineReading(BaseModel):
    airline: str
    local_hour: int
    faa_program: bool
    departure: Reading
    arrival: Reading


class Airlines(BaseModel):
    hub: str
    generated_at_utc: str
    airlines: list[AirlineReading]


class Index(BaseModel):
    name: str
    api_version: str
    docs: str
    openapi: str
    start_here: list[str]


class Move(BaseModel):
    hub: str
    airline: str
    direction: str
    pct: int
    level: str
    change: int


class Movers(BaseModel):
    generated_at_utc: str
    window_hours: int
    rising: list[Move]
    falling: list[Move]


class HubDocument(BaseModel):
    """The hub file as published. The fields every client needs are typed; the rest (airlines, series, week, ...)
    pass through unchanged, and their shapes are in docs/data-files.md."""
    model_config = ConfigDict(extra="allow")
    schema_version: int
    generated_at_utc: str
    hub: str
    city: str
    pct: int
    level: str
    summary: str | None = None


class Live(BaseModel):
    status: str


class Streak(BaseModel):
    level: str
    pct: int
    since_utc: str
    hours: float


class HubStreak(Streak):
    hub: str
    generated_at_utc: str


class Streaks(BaseModel):
    generated_at_utc: str
    streaks: list[HubStreak]


class Version(BaseModel):
    api_version: str
    data_schema_version: int
    site_commit: str | None
    model_sha256: str | None


class ReadingPoint(BaseModel):
    time_utc: str
    risk_pct: int


class ReadingSeries(BaseModel):
    airline: str
    direction: str
    readings: list[ReadingPoint]


class Readings(BaseModel):
    hub: str
    generated_at_utc: str
    series: list[ReadingSeries]


class Health(BaseModel):
    ok: bool
    problems: list[str]
    generated_at_utc: str
    log_runs: int


class DailyRow(BaseModel):
    date_utc: str
    runs: int
    readings: int
    mean_pct: float
    max_pct: float
    share_high_pct: float


class Daily(BaseModel):
    hub: str
    days: list[DailyRow]


class SourceUptime(BaseModel):
    source: str
    checks: int
    ok: int
    uptime_pct: float
    slowest_seconds: float
    last_failure_utc: str | None


class Sources(BaseModel):
    generated_at_utc: str
    window_days: int
    sources: list[SourceUptime]


class Incident(BaseModel):
    opened_utc: str
    closed_utc: str | None
    minutes: float | None
    problems: list[str]


class Incidents(BaseModel):
    generated_at_utc: str
    incidents: list[Incident]


class Objective(BaseModel):
    generated_at_utc: str
    window_days: int
    expected_slots: int
    covered_slots: int
    coverage_pct: float | None
    longest_gap_hours: float
    met: bool
    target_coverage_pct: float
    max_gap_hours: float


class ModelInfo(BaseModel):
    auc: float
    accuracy: float
    accuracy_always_on_time: float
    brier: float
    n_test: int
    sha256: str | None


app = FastAPI(
    title="Delay Radar API",
    version="1",
    summary="Airline delay risk at five US hubs, read-only.",
    description=("Risk means the chance a typical flight of an airline leaves or arrives 15 or more minutes late, "
                 "from a weather-only model. It is a gauge, not a verdict for one flight. Numbers refresh every 30 minutes. "
                 f"The guide is at {REPO}/blob/main/docs/api.md."),
    contact={"name": "Delay Radar on GitHub", "url": REPO},
    openapi_tags=[
        {"name": "risk", "description": "The current readings: per hub, per airline, bands, comparisons and movers."},
        {"name": "history", "description": "Readings over time: the last day, the week, streaks, and the warehouse's daily rollup."},
        {"name": "status", "description": "Is the service, the data and the page healthy and fresh?"},
        {"name": "model", "description": "What the live model is and how it did on its test data."},
    ],
)


@app.middleware("http")
async def cache_header(request, call_next):
    """Tell browsers and proxies a good answer is fine for a minute, matching the server-side cache, and
    give it an ETag so a client that already has it gets a 304 with no body. Errors are never cached."""
    response = await call_next(request)
    if request.method == "GET" and response.status_code == 200 and request.url.path != "/docs":
        body = b"".join([chunk async for chunk in response.body_iterator])
        tag = '"' + hashlib.sha1(body).hexdigest()[:16] + '"'
        headers = {"Cache-Control": f"public, max-age={TTL_SECONDS}", "ETag": tag}
        if tag in [t.strip() for t in request.headers.get("if-none-match", "").split(",")]:
            return Response(status_code=304, headers=headers)
        out = Response(body, status_code=200, media_type=response.media_type, headers=headers)
        return out
    if response.status_code >= 400:
        response.headers["Cache-Control"] = "no-store"
    if response.status_code == 503:
        response.headers["Retry-After"] = str(TTL_SECONDS)       # the server-side cache is the soonest it can differ
    return response


# Registered last so it is the outermost layer: the id is added to the final response, also a 304 or an error.
REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")


@app.middleware("http")
async def request_id(request, call_next):
    """Give every response an X-Request-ID, so one call can be found in a log. A caller's own id is kept when it
    is short and made of letters, digits and . _ - only; anything else is replaced, never echoed."""
    given = request.headers.get("x-request-id", "")
    rid = given if REQUEST_ID.fullmatch(given) else uuid.uuid4().hex[:16]
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    response.headers["Link"] = '</docs>; rel="service-doc", </openapi.json>; rel="service-desc"'
    response.headers["X-Content-Type-Options"] = "nosniff"       # JSON stays JSON, whatever a browser guesses
    return response


def code(hub: str) -> str:
    """A 3-letter airport code, upper-cased. Anything else is a 422, which also keeps odd characters
    out of file names and queries."""
    if not (len(hub) == 3 and hub.isascii() and hub.isalpha()):
        raise HTTPException(422, "A hub is a 3-letter airport code, such as ATL.")
    return hub.upper()


def fetch(name: str):
    """One published JSON file, from a folder or from the site, cached for TTL_SECONDS."""
    now = time.monotonic()
    hit = _cache.get(name)
    if hit and now - hit[0] < TTL_SECONDS:
        return hit[1]
    try:
        if "://" in SITE:
            reply = requests.get(f"{SITE}/{name}", timeout=15)
            if reply.status_code == 404:
                raise HTTPException(404, f"{name} is not published")
            reply.raise_for_status()
            value = reply.json()
        else:
            path = Path(SITE) / name
            if not path.is_file():
                raise HTTPException(404, f"{name} is not published")
            value = json.loads(path.read_text())
    except (requests.RequestException, ValueError) as e:
        raise HTTPException(503, f"Could not read {name}: {type(e).__name__}") from e
    _cache[name] = (now, value)
    return value


@app.get("/", response_model=Index, tags=["status"], summary="Where to start: the docs and the main endpoints")
def index():
    return {"name": "Delay Radar API", "api_version": app.version, "docs": "/docs", "openapi": "/openapi.json",
            "start_here": ["/v1/summary", "/v1/hubs?sort=risk", "/v1/compare?hubs=ATL,SEA", "/health"]}


@app.get("/livez", response_model=Live, tags=["status"], summary="Is this process up? (reads nothing, for container health checks)")
def livez():
    """A probe for the container platform. It answers without reading any file or site, so an outage of the
    public page can never get a healthy API process restarted. Use /health for the state of the data."""
    return {"status": "ok"}


@app.get("/health", response_model=Health, tags=["status"], summary="Is the data behind the numbers healthy?")
def health():
    doc = fetch("quality.json")
    return {"ok": doc["ok"], "problems": doc["problems"], "generated_at_utc": doc["generated_at_utc"],
            "log_runs": doc["log"]["runs"]}


@app.get("/v1/hubs", response_model=HubList, tags=["risk"], summary="Every hub's worst reading right now")
def hubs(level: str | None = Query(None, description="Only hubs in this band: Low, Moderate or High (any case)"),
         sort: str = Query("name", description="Order: name (A to Z, the default), risk (highest first) or city"),
         min_pct: int = Query(0, ge=0, le=100, description="Only hubs whose worst reading is at least this percent")):
    if sort not in SORTS:
        raise HTTPException(422, "sort must be name, risk or city.")
    wanted = None
    if level is not None:
        wanted = level.strip().capitalize()
        if wanted not in LEVELS:
            raise HTTPException(422, "level must be Low, Moderate or High.")
    data = fetch("data.json")
    rows = [{k: h[k] for k in ("hub", "city", "pct", "level")} for h in data["hubs"]
            if (wanted is None or h["level"] == wanted) and h["pct"] >= min_pct]
    return {"generated_at_utc": data["generated_at_utc"], "hubs": sorted(rows, key=SORTS[sort])}


@app.get("/v1/summary", response_model=Summary, tags=["risk"],
         summary="The whole board in one answer: the outlook sentence, the network average and the highest reading")
def summary():
    data = fetch("data.json")
    net = data.get("network") or {}
    return {"generated_at_utc": data["generated_at_utc"], "outlook": data.get("outlook"),
            "average_pct": net.get("average_pct"), "level": net.get("level"),
            "counts": net.get("counts") or {lv: 0 for lv in LEVELS}, "highest": data.get("highest")}


@app.get("/v1/network", response_model=Network, tags=["risk"],
         summary="The network as a whole: average, band counts, number of readings and the calmest reading")
def network():
    data = fetch("data.json")
    net = data.get("network")
    if not net:
        raise HTTPException(404, "This page has no network summary yet.")
    return {"generated_at_utc": data["generated_at_utc"],
            **{k: net[k] for k in ("average_pct", "level", "counts", "readings")}, "calmest": net.get("calmest")}


@app.get("/v1/movers", response_model=Movers, tags=["risk"],
         summary="The biggest rises and falls in the last three hours, across every airline and direction")
def movers_endpoint(n: int = Query(3, ge=1, le=10, description="How many rises and how many falls to return")):
    data = fetch("data.json")
    return {"generated_at_utc": data["generated_at_utc"], "window_hours": 3, **movers.movers(data, n)}


@app.get("/v1/bands", response_model=Bands, tags=["risk"],
         summary="Where Low, Moderate and High start, in percent")
def bands():
    data = fetch("data.json")
    return {**data["bands"], "levels": list(LEVELS)}


@app.get("/v1/compare", response_model=Compared, tags=["risk"],
         summary="Two to five hubs side by side, with the highest, the lowest and the gap between them")
def compare(hubs: str = Query(..., description="Hub codes separated by commas, such as ATL,SEA")):
    wanted = list(dict.fromkeys(code(h.strip()) for h in hubs.split(",") if h.strip()))
    if not 2 <= len(wanted) <= 5:
        raise HTTPException(422, "Give between 2 and 5 different hub codes, separated by commas.")
    data = fetch("data.json")
    by_code = {h["hub"]: h for h in data["hubs"]}
    missing = [h for h in wanted if h not in by_code]
    if missing:
        raise HTTPException(404, "Not on the board: " + ", ".join(missing))
    rows = [{k: by_code[h][k] for k in ("hub", "city", "pct", "level")} for h in wanted]
    ranked = sorted(rows, key=SORTS["risk"])
    return {"generated_at_utc": data["generated_at_utc"], "hubs": rows, "highest": ranked[0]["hub"],
            "lowest": ranked[-1]["hub"], "spread_pts": ranked[0]["pct"] - ranked[-1]["pct"]}


@app.get("/v1/hubs/{hub}", response_model=HubDocument, tags=["risk"], summary="One hub: its airlines, what-if answers, usual comparison and 24 hours")
def hub_detail(hub: str):
    return fetch(f"hubs/{code(hub)}.json")


@app.get("/v1/hubs/{hub}/readings", response_model=Readings, tags=["history"],
         summary="Every logged reading at a hub in the last 24 hours, per airline and direction, oldest first")
def hub_readings(hub: str, airline: str | None = Query(None, description="Only this airline (any case), such as Delta"),
                 hours: int = Query(24, ge=1, le=24, description="Only the newest this many hours of readings")):
    doc = fetch(f"hubs/{code(hub)}.json")
    series = doc.get("series", [])
    if airline is not None:
        series = [s for s in series if s["airline"].lower() == airline.strip().lower()]
        if not series:
            raise HTTPException(404, f"No readings for {airline} at {doc['hub']}.")
    if hours < 24:
        newest = max((r["time_utc"] for s in series for r in s["readings"]), default=None)
        if newest is not None:
            cutoff = (datetime.fromisoformat(newest.replace("Z", "+00:00")) - timedelta(hours=hours))
            series = [{**s, "readings": [r for r in s["readings"]
                                         if datetime.fromisoformat(r["time_utc"].replace("Z", "+00:00")) > cutoff]}
                      for s in series]
    return {"hub": doc["hub"], "generated_at_utc": doc["generated_at_utc"], "series": series}


@app.get("/v1/streaks", response_model=Streaks, tags=["history"],
         summary="How long each hub has been in its current band, longest first")
def all_streaks():
    data = fetch("data.json")
    rows = [{**s, "generated_at_utc": data["generated_at_utc"]} for s in data.get("streaks") or []]
    return {"generated_at_utc": data["generated_at_utc"], "streaks": sorted(rows, key=lambda s: (-s["hours"], s["hub"]))}


@app.get("/v1/hubs/{hub}/streak", response_model=HubStreak, tags=["history"],
         summary="How long this hub has been in its current band (a gap over 90 minutes between runs ends it)")
def hub_streak(hub: str):
    doc = fetch(f"hubs/{code(hub)}.json")
    if not doc.get("streak"):
        raise HTTPException(404, f"No streak for {doc['hub']} yet: the log has no runs for it.")
    return {"hub": doc["hub"], "generated_at_utc": doc["generated_at_utc"], **doc["streak"]}


@app.get("/v1/hubs/{hub}/airlines", response_model=Airlines, tags=["risk"],
         summary="Each airline at a hub: its departure and arrival risk now, without the 24-hour trend")
def hub_airlines(hub: str):
    doc = fetch(f"hubs/{code(hub)}.json")
    keep = ("airline", "local_hour", "faa_program", "departure", "arrival")
    return {"hub": doc["hub"], "generated_at_utc": doc["generated_at_utc"],
            "airlines": [{k: a[k] for k in keep} for a in doc.get("airlines", [])]}


@app.get("/v1/hubs/{hub}/usual", response_model=Usual, tags=["history"],
         summary="Is this hub's number high for this time of day? Compared with the page's own earlier days")
def hub_usual(hub: str):
    doc = fetch(f"hubs/{code(hub)}.json")
    if not doc.get("usual"):
        raise HTTPException(404, f"No comparison for {doc['hub']} yet: it needs three earlier days at this hour.")
    return {"hub": doc["hub"], "generated_at_utc": doc["generated_at_utc"], "pct": doc["pct"], **doc["usual"]}


@app.get("/v1/hubs/{hub}/what-if", response_model=WhatIf, tags=["risk"],
         summary="What the model says for the hub's worst reading if the weather were different")
def hub_what_if(hub: str):
    doc = fetch(f"hubs/{code(hub)}.json")
    if not doc.get("what_if"):
        raise HTTPException(404, f"No what-if answers for {doc['hub']} on this page.")
    return {"hub": doc["hub"], "generated_at_utc": doc["generated_at_utc"],
            "note": "The model's answer for made-up weather, not a forecast.", "scenarios": doc["what_if"]}


@app.get("/v1/hubs/{hub}/week", response_model=Week, tags=["history"],
         summary="A hub's last seven days from the page's own log: average, peak, time high, calmest and busiest hour")
def hub_week(hub: str):
    doc = fetch(f"hubs/{code(hub)}.json")
    if not doc.get("week"):
        raise HTTPException(404, f"Not enough history for {doc['hub']} yet: a week needs two days of runs.")
    return {"hub": doc["hub"], "generated_at_utc": doc["generated_at_utc"], **doc["week"]}


@app.get("/v1/hubs/{hub}/daily", response_model=Daily, tags=["history"],
         summary="Daily summary for a hub from the warehouse")
def hub_daily(hub: str, days: int = Query(14, ge=1, le=365, description="How many recent days")):
    hub = code(hub)
    db = Path(os.environ.get("DELAY_RADAR_WAREHOUSE", warehouse.DB))
    if not db.exists():
        raise HTTPException(503, "No warehouse has been built here. Run `make warehouse` first.")
    con = warehouse.connect(db)
    try:
        rows = con.execute(
            "select cast(date_utc as varchar) as date_utc, runs, readings, mean_pct, max_pct, share_high_pct "
            "from analytics.mart_daily_hub where hub = ? order by date_utc desc limit ?", [hub, days]).df()
    finally:
        con.close()
    if rows.empty:
        raise HTTPException(404, f"No history for {hub}.")
    return {"hub": hub, "days": json.loads(rows.sort_values("date_utc").to_json(orient="records"))}


@app.get("/v1/sources", response_model=Sources, tags=["status"],
         summary="How reliable the weather and FAA feeds have been over the last 7 days")
def sources():
    doc = fetch("quality.json")
    return {"generated_at_utc": doc["generated_at_utc"], "window_days": 7, "sources": doc.get("sources", [])}


@app.get("/v1/incidents", response_model=Incidents, tags=["status"],
         summary="The last ten times the data was unhealthy, newest first")
def incidents():
    doc = fetch("quality.json")
    return {"generated_at_utc": doc["generated_at_utc"], "incidents": doc.get("incidents", [])}


@app.get("/v1/slo", response_model=Objective, tags=["status"],
         summary="Did the page stay fresh? The objective and how the last 7 days measured against it")
def objective():
    doc = fetch("quality.json")
    if "slo" not in doc:
        raise HTTPException(404, "This page was published before the freshness objective existed")
    return {"generated_at_utc": doc["generated_at_utc"], **doc["slo"],
            "target_coverage_pct": slo.TARGET_COVERAGE_PCT, "max_gap_hours": slo.MAX_GAP_HOURS}


@app.get("/v1/version", response_model=Version, tags=["status"],
         summary="Which build of the page and which model file these answers come from")
def version():
    status = fetch("status.json")
    registry = json.loads((ROOT / "models" / "registry.json").read_text())["models"][0]
    return {"api_version": app.version, "data_schema_version": status["schema_version"],
            "site_commit": (status.get("build") or {}).get("commit"), "model_sha256": registry["sha256"]}


@app.get("/v1/model", response_model=ModelInfo, tags=["model"], summary="How good is the model, and which file is it?")
def model():
    metrics = json.loads((ROOT / "models" / "live.json").read_text())
    registry = json.loads((ROOT / "models" / "registry.json").read_text())["models"][0]
    return {**{k: metrics[k] for k in ("auc", "accuracy", "accuracy_always_on_time", "brier", "n_test")},
            "sha256": registry["sha256"]}


def cors_origins(value: str | None) -> list[str]:
    """The comma-separated origins from DELAY_RADAR_CORS_ORIGINS ('*' for any), ignoring blanks."""
    return [o.strip() for o in (value or "").split(",") if o.strip()]


def add_cors(application: FastAPI, origins: list[str]) -> bool:
    """Let browser pages on `origins` read the API. Off by default: with no origins nothing is added, so a
    deployment opts in by naming who may call it. Reads only (GET), no cookies."""
    if not origins:
        return False
    application.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET"],
                               allow_headers=["If-None-Match", "X-Request-ID"],
                               expose_headers=["ETag", "X-Request-ID"], max_age=600)
    return True


add_cors(app, cors_origins(os.environ.get("DELAY_RADAR_CORS_ORIGINS")))


def write_openapi(path: Path = ROOT / "docs" / "openapi.json") -> Path:
    """Write the API description to a file, so a change to it shows up in review.
    Run: python -m delay_radar.api"""
    path.write_text(json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n")
    return path


if __name__ == "__main__":
    print(f"Wrote {write_openapi()}")
