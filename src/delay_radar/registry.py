"""A small record of which model file is which: models/registry.json.

It stores the saved model's SHA-256, size, feature list, scikit-learn version and headline metrics,
so a swapped, truncated or hand-edited model file is caught before it is used to score anything.
It never needs training data: it only reads the saved files.

    python -m delay_radar.registry            # write the record for models/live.joblib
    python -m delay_radar.registry --check    # exit 1 if the file no longer matches the record"""
import hashlib
import json
import sys
from pathlib import Path

from delay_radar.config import ROOT

MODELS = ROOT / "models"

NAME = "registry.json"
KEEP = ("n_test", "auc", "accuracy", "accuracy_always_on_time", "brier", "brier_constant", "sklearn_version")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def entry(model_path: Path) -> dict:
    """The record for one model file, using the metrics file that sits beside it if there is one."""
    meta = model_path.with_suffix(".json")
    metrics = json.loads(meta.read_text()) if meta.exists() else {}
    return {"file": model_path.name, "sha256": sha256(model_path), "bytes": model_path.stat().st_size,
            "metrics": {k: metrics[k] for k in KEEP if k in metrics}}


def write(model_path: Path = MODELS / "live.joblib") -> Path:
    out = model_path.with_name(NAME)
    out.write_text(json.dumps({"models": [entry(model_path)]}, indent=2) + "\n")
    return out


def problem(model_path: Path) -> str | None:
    """Why this model file does not match its record, or None if it matches or has no record."""
    reg = model_path.with_name(NAME)
    if not reg.exists():
        return None
    try:
        rows = json.loads(reg.read_text())["models"]
    except (ValueError, KeyError, TypeError):
        return f"{reg.name} is not valid. Rewrite it with `python -m delay_radar.registry`."
    mine = next((r for r in rows if r.get("file") == model_path.name), None)
    if mine is None:
        return None
    if sha256(model_path) != mine.get("sha256"):
        return (f"{model_path.name} does not match its checksum in {reg.name}. If you retrained on purpose, "
                "run `python -m delay_radar.registry` to record the new file; otherwise restore it from git.")
    return None


def main(argv: list[str]) -> int:
    path = MODELS / "live.joblib"
    if "--check" in argv:
        why = problem(path)
        print(why or "Model file matches its record.")
        return 1 if why else 0
    print(f"Wrote {write(path)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
