"""The shape the published JSON files promise to have, written once and checked on every build.

Anyone reading data.json, history.json or status.json (the page, a spreadsheet, a monitor) relies
on these keys and types. Extra keys are allowed (the files grow additively under the same
schema_version); a missing key, a wrong type or an impossible value is not. site_build checks the
contract before it writes anything, so a bad build fails instead of publishing a broken file.
"""
from dataclasses import dataclass

LEVELS = ("Low", "Moderate", "High")


@dataclass(frozen=True)
class ListOf:
    item: object


@dataclass(frozen=True)
class MapOf:
    value: object


@dataclass(frozen=True)
class Maybe:
    """The value, or null."""
    item: object


@dataclass(frozen=True)
class OneOf:
    choices: tuple


@dataclass(frozen=True)
class Range:
    low: float
    high: float


INT, STR, BOOL, NUM = "int", "str", "bool", "num"      # NUM is an int or a float
PCT = Range(0, 100)
LEVEL = OneOf(LEVELS)
DIRECTION = OneOf(("departure", "arrival"))

READING = {"hub": STR, "airline": STR, "direction": DIRECTION, "pct": PCT, "level": LEVEL}
PER_DIRECTION = {"pct": PCT, "level": LEVEL}
PER_FLIGHT_BLOCK = {"accuracy": NUM, "always_on_time": NUM, "simple_rule": Maybe(NUM)}

# The last seven days at one hub, from the page's own log (weekly.py). Empty until there are two days of runs.
WEEK_FIELDS = {"days": INT, "runs": INT, "mean_pct": PCT, "max_pct": PCT, "share_high_pct": PCT,
               "calmest_hour_utc": Range(0, 23), "busiest_hour_utc": Range(0, 23)}

# How long each hub has been in its current band, from the page's own log (streaks.py).
STREAK_FIELDS = {"level": LEVEL, "pct": PCT, "since_utc": STR, "hours": NUM}

DATA = {
    "schema_version": OneOf((1,)),
    "generated_at_utc": STR,
    "board": ListOf({"hub": STR, "airline": STR, "local_hour": Range(0, 23), "faa_program": BOOL,
                     "departure": PER_DIRECTION, "arrival": PER_DIRECTION,
                     "trend": {"departure": ListOf(PCT), "arrival": ListOf(PCT)},
                     "change_3h": {"departure": Maybe(INT), "arrival": Maybe(INT)}}),
    "highest": Maybe(READING),
    "network": Maybe({"average_pct": PCT, "level": LEVEL,
                      "counts": {"Low": INT, "Moderate": INT, "High": INT},
                      "readings": INT, "calmest": READING, "trend": ListOf(PCT)}),
    "hubs": ListOf({"hub": STR, "city": STR, "lat": Range(-90, 90), "lon": Range(-180, 180),
                    "airlines": ListOf(STR), "pct": PCT, "level": LEVEL, "faa_program": BOOL}),
    "outlook": Maybe(STR),
    "bands": {"low_below": PCT, "high_from": PCT},
    "missing": ListOf(STR),
    "live_model": {"auc": Range(0, 1), "accuracy": Range(0, 100), "always_on_time": Range(0, 100), "n_test": INT},
    "conditions": MapOf({"category": STR, "summary": STR, "watch": ListOf(STR)}),
    "day_strip": ListOf({"hub": STR, "airline": STR,
                         "hours": ListOf({"start_utc": STR, "pct": Maybe(PCT), "level": Maybe(LEVEL)})}),
    "scenarios": ListOf({"hub": STR, "now_pct": PCT, "now_level": LEVEL,
                         "cases": ListOf({"key": STR, "label": STR, "pct": PCT, "level": LEVEL, "change": INT})}),
    "sensitivity": ListOf({"key": STR, "label": STR, "unit": STR,
                           "points": ListOf({"x": Range(-1000, 1000000), "pct": PCT})}),
    "usual": ListOf({"hub": STR, "now_pct": PCT, "usual_pct": PCT, "days": INT, "change": INT, "word": STR}),
    "week": ListOf({"hub": STR, **WEEK_FIELDS}),
    "streaks": ListOf({"hub": STR, **STREAK_FIELDS}),
    "calibration": ListOf({"predicted": PCT, "observed": PCT, "n": INT}),
    "calibration_gap": Maybe(Range(0, 100)),
    "per_flight": Maybe({"data_to": STR, "rows": INT,
                         "arrivals_after_takeoff": PER_FLIGHT_BLOCK,
                         "departures_before_departure": PER_FLIGHT_BLOCK}),
}

HISTORY = {
    "schema_version": OneOf((1,)), "generated_at_utc": STR, "hours": INT,
    "series": ListOf({"hub": STR, "airline": STR, "direction": DIRECTION,
                      "readings": ListOf({"time_utc": STR, "risk_pct": PCT})}),
}

STATUS = {
    "schema_version": OneOf((1,)), "generated_at_utc": STR, "ok": BOOL,
    "level": Maybe(LEVEL), "average_pct": Maybe(PCT), "hubs_scored": INT, "readings": INT,
    "history_points": INT, "missing": ListOf(STR), "skipped": MapOf(ListOf(STR)),
    "build": {"commit": Maybe(STR)},
}

# One small file per hub (hubs/ATL.json). Not in FILES: it is a family of files, checked by check_hub.
HUB = {
    "schema_version": OneOf((1,)), "generated_at_utc": STR, "hub": STR, "city": STR, "pct": PCT, "level": LEVEL,
    "summary": STR,
    "airlines": ListOf(DATA["board"].item),
    "what_if": Maybe(ListOf({"key": STR, "label": STR, "pct": PCT, "level": LEVEL, "change": INT})),
    "usual": Maybe({"usual_pct": PCT, "days": INT, "change": INT, "word": STR}),
    "week": Maybe(WEEK_FIELDS),
    "streak": Maybe(STREAK_FIELDS),
    "series": ListOf({"airline": STR, "direction": DIRECTION,
                      "readings": ListOf({"time_utc": STR, "risk_pct": PCT})}),
}

QUALITY = {
    "schema_version": OneOf((1,)), "generated_at_utc": STR, "ok": BOOL, "problems": ListOf(STR),
    "log": {"rows": INT, "usable_rows": INT, "runs": INT, "first_utc": Maybe(STR), "last_utc": Maybe(STR),
            "gaps": INT},
    "drift": {"verdict": STR, "psi": Maybe(NUM), "stuck": ListOf(STR)},
    "model": {"checksum_ok": Maybe(BOOL)},
    "sources": ListOf({"source": STR, "checks": INT, "ok": INT, "uptime_pct": PCT,
                       "slowest_seconds": NUM, "last_failure_utc": Maybe(STR)}),
    # The last ten times the data was unhealthy, newest first. `closed_utc` and `minutes` are null while one is open.
    "incidents": ListOf({"opened_utc": STR, "closed_utc": Maybe(STR), "minutes": Maybe(NUM),
                         "problems": ListOf(STR)}),
    # Freshness over the last 7 days: how many half-hour slots had a run, the longest gap, and whether the
    # objective (95% of slots, no gap over 3 hours) was met. `coverage_pct` is null until there is enough log.
    "slo": {"window_days": INT, "expected_slots": INT, "covered_slots": INT, "coverage_pct": Maybe(PCT),
            "longest_gap_hours": NUM, "met": BOOL},
}

FILES = {"data.json": DATA, "history.json": HISTORY, "status.json": STATUS, "quality.json": QUALITY}


def _type_name(value) -> str:
    return "null" if value is None else type(value).__name__


def problems(value, spec, path: str = "$") -> list[str]:
    """Every way `value` breaks `spec`, each as 'path: what is wrong'. Empty list means it holds."""
    if isinstance(spec, Maybe):
        return [] if value is None else problems(value, spec.item, path)
    if isinstance(spec, OneOf):
        return [] if value in spec.choices and not isinstance(value, bool) else \
            [f"{path}: {value!r} is not one of {list(spec.choices)}"]
    if isinstance(spec, Range):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return [f"{path}: expected a number, got {_type_name(value)}"]
        if value != value or not spec.low <= value <= spec.high:
            return [f"{path}: {value} is outside {spec.low} to {spec.high}"]
        return []
    if spec == BOOL:
        return [] if isinstance(value, bool) else [f"{path}: expected true or false, got {_type_name(value)}"]
    if spec == INT:
        ok = isinstance(value, int) and not isinstance(value, bool)
        return [] if ok else [f"{path}: expected a whole number, got {_type_name(value)}"]
    if spec == NUM:
        ok = isinstance(value, (int, float)) and not isinstance(value, bool) and value == value
        return [] if ok else [f"{path}: expected a number, got {_type_name(value)}"]
    if spec == STR:
        return [] if isinstance(value, str) else [f"{path}: expected text, got {_type_name(value)}"]
    if isinstance(spec, ListOf):
        if not isinstance(value, list):
            return [f"{path}: expected a list, got {_type_name(value)}"]
        return [p for i, v in enumerate(value) for p in problems(v, spec.item, f"{path}[{i}]")]
    if isinstance(spec, MapOf):
        if not isinstance(value, dict):
            return [f"{path}: expected an object, got {_type_name(value)}"]
        return [p for k, v in value.items() for p in problems(v, spec.value, f"{path}.{k}")]
    if isinstance(spec, dict):
        if not isinstance(value, dict):
            return [f"{path}: expected an object, got {_type_name(value)}"]
        out = []
        for key, sub in spec.items():
            if key not in value:
                out.append(f"{path}.{key}: missing")
            else:
                out += problems(value[key], sub, f"{path}.{key}")
        return out
    raise TypeError(f"unknown spec {spec!r}")        # a mistake in this file, not in the data


def check(name: str, value) -> list[str]:
    """Problems with one of the published files, by file name."""
    return problems(value, FILES[name], name)


def check_hub(value) -> list[str]:
    """Problems with one hub file."""
    return problems(value, HUB, "hubs/*.json")


class ContractError(ValueError):
    """A file the build was about to publish does not meet its contract."""


def require(files: dict) -> None:
    """Raise ContractError listing every problem in `files` (name -> parsed JSON), or return quietly."""
    found = [p for name, value in files.items()
             for p in (check_hub(value) if name.startswith("hubs/") else check(name, value))]
    if found:
        shown = "; ".join(found[:8]) + (f"; and {len(found) - 8} more" if len(found) > 8 else "")
        raise ContractError(f"Refusing to publish: {shown}")


def describe(spec) -> str:
    """A spec as short words for a table: 'whole number', 'one of Low, Moderate, High', 'list of text'."""
    if isinstance(spec, Maybe):
        return describe(spec.item) + " or null"
    if isinstance(spec, OneOf):
        return "one of " + ", ".join(str(c) for c in spec.choices)
    if isinstance(spec, Range):
        return f"number from {spec.low:g} to {spec.high:g}"
    if isinstance(spec, ListOf):
        return "list of " + (describe(spec.item) if not isinstance(spec.item, dict) else "objects")
    if isinstance(spec, MapOf):
        return "object keyed by name, each " + (describe(spec.value) if not isinstance(spec.value, dict) else "an object")
    if isinstance(spec, dict):
        return "object"
    return {INT: "whole number", STR: "text", BOOL: "true or false", NUM: "number"}[spec]


def _rows(spec, path: str, out: list) -> None:
    inner = spec
    while isinstance(inner, (Maybe, ListOf, MapOf)):
        inner = inner.item if not isinstance(inner, MapOf) else inner.value
    if isinstance(inner, dict):
        for key, sub in inner.items():
            out.append((f"{path}.{key}" if path else key, describe(sub)))
            _rows(sub, f"{path}.{key}" if path else key, out)


def markdown() -> str:
    """docs/data-files.md, generated so it cannot drift from what the build enforces."""
    lines = ["# The published data files", "",
             "Generated from `src/delay_radar/contracts.py` by `python -m delay_radar.contracts`; do not edit by hand.",
             "The build checks every file below before it writes anything, so a file that is published meets this.",
             "Extra keys may appear (the files grow additively under the same `schema_version`), so read the keys",
             "you need and ignore the rest. Inside a list, a path such as `board.departure.pct` means each item's `departure.pct`.", ""]
    for name, spec in FILES.items():
        rows: list = []
        _rows(spec, "", rows)
        lines += [f"## {name}", "", "| Key | Type |", "|---|---|"]
        lines += [f"| `{k}` | {t} |" for k, t in rows]
        lines.append("")
    from delay_radar import site_data          # imported here: site_data does not need contracts, but nor the reverse
    lines += ["## CSV files", "",
              "The CSV files have a header row, `\\n` line endings and values quoted only when they need it.", "",
              "| File | Columns |", "|---|---|",
              f"| `data.csv` | {', '.join(f'`{c}`' for c in site_data.CSV_COLUMNS)} |",
              f"| `hubs/<HUB>.csv` | {', '.join(f'`{c}`' for c in site_data.HUB_CSV_COLUMNS)} |", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    from pathlib import Path
    target = Path(__file__).resolve().parents[2] / "docs" / "data-files.md"
    target.write_text(markdown())
    print(f"Wrote {target}")
