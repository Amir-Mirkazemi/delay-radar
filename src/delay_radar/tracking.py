"""Look back over past training runs: compare them in a table, see what changed, optionally copy them to MLflow.

`retrain.run` already saves one JSON record per run in models/runs/ (data span, features, settings, metrics
and whether it was promoted). This reads those records; it never trains anything or changes them.

    python -m delay_radar.tracking                 # a table of every run, newest last
    python -m delay_radar.tracking changes         # what features and settings changed between runs
    python -m delay_radar.tracking mlflow [uri]    # copy the runs into an MLflow experiment (needs `pip install mlflow`)
"""
import json
import sys
from pathlib import Path

from delay_radar.config import ROOT

RUNS = ROOT / "models" / "runs"
SLICES = ("all_flights", "arrivals_after_takeoff", "departures_before_departure")


def load_runs(folder: Path = RUNS) -> list[dict]:
    """Every readable run record, oldest first. Files that are not run records are skipped."""
    out = []
    for path in sorted(folder.glob("*.json")) if folder.exists() else []:
        try:
            rec = json.loads(path.read_text())
            rec["trained_at"], rec["metrics"]
        except (ValueError, KeyError, TypeError):
            continue
        rec["file"] = path.name
        out.append(rec)
    return sorted(out, key=lambda r: r["trained_at"])


def rows(runs: list[dict]) -> list[dict]:
    """One flat row per run for display: when, how much data, headline accuracy and AUC, promotion."""
    out = []
    for r in runs:
        m = r["metrics"].get("all_flights", {})
        out.append({"trained_at": r["trained_at"], "rows": r.get("rows"), "features": len(r.get("features", [])),
                    "accuracy": m.get("accuracy"), "baseline": m.get("baseline_always_on_time"), "auc": m.get("auc"),
                    "promoted": r.get("promoted"), "reason": r.get("reason", "")})
    return out


def changes(a: dict, b: dict) -> dict:
    """What differs between two runs: features added and removed, settings that changed, and accuracy moves."""
    fa, fb = set(a.get("features", [])), set(b.get("features", []))
    pa, pb = a.get("params", {}), b.get("params", {})
    moved = {}
    for name in SLICES:
        x, y = a["metrics"].get(name, {}), b["metrics"].get(name, {})
        for k in ("accuracy", "auc"):
            if k in x and k in y and x[k] != y[k]:
                moved[f"{name}.{k}"] = round(y[k] - x[k], 4)
    return {"features_added": sorted(fb - fa), "features_removed": sorted(fa - fb),
            "params_changed": {k: [pa.get(k), pb.get(k)] for k in sorted(set(pa) | set(pb)) if pa.get(k) != pb.get(k)},
            "metric_changes": moved}


def flat_metrics(rec: dict) -> dict:
    """{'all_flights.accuracy': 0.896, ...}, the shape MLflow wants."""
    return {f"{s}.{k}": v for s, d in rec["metrics"].items() for k, v in d.items() if isinstance(v, (int, float))}


def to_mlflow(runs: list[dict], tracking_uri: str | None = None, experiment: str = "delay-radar") -> int:
    """Copy runs into an MLflow experiment and return how many were new. Safe to run again: a run whose
    `trained_at` tag is already there is skipped."""
    import mlflow
    if tracking_uri:
        mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(experiment)
    known = {r.get("tags.trained_at") for r in _existing(mlflow, experiment)}
    added = 0
    for rec in runs:
        if rec["trained_at"] in known:
            continue
        with mlflow.start_run(run_name=rec["trained_at"]):
            mlflow.set_tags({"trained_at": rec["trained_at"], "promoted": str(rec.get("promoted")),
                             "reason": rec.get("reason", ""), "data_from": rec.get("data_from", ""),
                             "data_to": rec.get("data_to", "")})
            mlflow.log_params({**rec.get("params", {}), "rows": rec.get("rows"), "n_features": len(rec.get("features", []))})
            mlflow.log_metrics(flat_metrics(rec))
            mlflow.log_dict({"features": rec.get("features", [])}, "features.json")
        added += 1
    return added


def _existing(mlflow, experiment: str) -> list[dict]:
    found = mlflow.search_runs(experiment_names=[experiment], output_format="list")
    return [{"tags.trained_at": r.data.tags.get("trained_at")} for r in found]


def format_table(table: list[dict]) -> str:
    if not table:
        return "No training runs recorded yet (models/runs is empty)."
    head = f"{'trained at':<22}{'rows':>10}{'feats':>7}{'accuracy':>10}{'baseline':>10}{'auc':>7}  promoted"
    lines = [head]
    for r in table:
        pct = lambda v: "-" if v is None else f"{v:.1%}"  # noqa: E731
        auc = "-" if r["auc"] is None else f"{r['auc']:.3f}"
        lines.append(f"{r['trained_at']:<22}{r['rows'] or 0:>10,}{r['features']:>7}{pct(r['accuracy']):>10}"
                     f"{pct(r['baseline']):>10}{auc:>7}  {'yes' if r['promoted'] else 'no'}: {r['reason']}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    runs = load_runs()
    cmd = argv[0] if argv else "table"
    if cmd == "table":
        print(format_table(rows(runs)))
    elif cmd == "changes":
        for a, b in zip(runs, runs[1:]):
            print(f"{a['trained_at']} -> {b['trained_at']}: {json.dumps(changes(a, b))}")
        if len(runs) < 2:
            print("Need at least two runs to compare.")
    elif cmd == "mlflow":
        try:
            print(f"Copied {to_mlflow(runs, argv[1] if len(argv) > 1 else None)} new run(s) to MLflow.")
        except ImportError:
            print("MLflow is not installed. Run: pip install mlflow")
            return 1
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
