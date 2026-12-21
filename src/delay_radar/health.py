"""One small file that says whether the data behind the page is healthy: quality.json (health.py).

It folds the log check (bad rows, duplicates, gaps, silent hubs), the drift check (did the model's
outputs shift or freeze) and the model-file checksum into one document that a monitor or a person
can read without running anything. `ok` is false when something deserves a look. It only reads the
log and the saved model; it never changes either."""
from pathlib import Path

from delay_radar import history as hist
from delay_radar import log_check, log_drift, registry, slo
from delay_radar import sources as src


def document(generated_at_utc: str, log_path: Path, hubs: list[str] | None = None,
             model_path: Path | None = None, sources_path: Path | None = None, now=None) -> dict:
    facts = log_check.inspect(log_path, hubs=hubs)
    frame = hist.load(log_path)
    drift = log_drift.inspect(frame)
    stuck = [" ".join(k) for k in drift["stuck"]]
    model_problem = registry.problem(model_path) if model_path else None
    problems = []
    if facts["bad_rows"]:
        problems.append(f"{facts['bad_rows']} bad log rows")
    if facts["duplicate_rows"]:
        problems.append(f"{facts['duplicate_rows']} repeated log rows")
    if facts["gaps"]:
        problems.append(f"{len(facts['gaps'])} gaps between runs")
    if facts["silent_hubs"]:
        problems.append("silent hubs: " + ", ".join(facts["silent_hubs"]))
    if stuck:
        problems.append("stuck readings: " + ", ".join(stuck))
    if drift["verdict"] == "moved":
        problems.append("model outputs moved")
    if model_problem:
        problems.append("model file does not match its checksum")
    return {"schema_version": 1, "generated_at_utc": generated_at_utc, "ok": not problems,
            "problems": problems,
            "log": {"rows": facts["rows"], "usable_rows": facts["valid_rows"], "runs": facts["runs"],
                    "first_utc": facts["first"], "last_utc": facts["last"], "gaps": len(facts["gaps"])},
            "drift": {"verdict": drift["verdict"], "psi": drift["psi"], "stuck": stuck},
            "model": {"checksum_ok": None if model_path is None else model_problem is None},
            # Informational: how the two outside feeds have answered over the last 7 days. Never a problem by itself.
            "sources": src.summary(src.read(sources_path)) if sources_path else [],
            "incidents": [],     # filled in by the build, which knows where the incident history is kept
            # Informational: the freshness objective over the last 7 days (see slo.py). Not a problem by itself.
            "slo": slo.measure(frame, now)}


def badge(doc: dict) -> dict:
    """A shields.io 'endpoint' badge for the README: green when the data is healthy, amber with the first
    problem when it is not."""
    if doc["ok"]:
        return {"schemaVersion": 1, "label": "data quality", "message": "healthy", "color": "brightgreen"}
    first = doc["problems"][0] if doc["problems"] else "needs a look"
    more = f" (+{len(doc['problems']) - 1})" if len(doc["problems"]) > 1 else ""
    return {"schemaVersion": 1, "label": "data quality", "message": first + more, "color": "orange"}
