"""Check that this machine can run the project, and say what to fix when it cannot.

The saved model only loads reliably under the package versions it was trained with, and those versions have
no builds for the newest Python. Running this first turns "pip fails with a long traceback" into one plain line.

    python -m delay_radar.doctor        # exits 1 if anything must be fixed
"""
import re
import sys
from importlib import metadata
from pathlib import Path

from delay_radar import registry
from delay_radar.config import ROOT

SCIENTIFIC = {"pandas", "numpy", "scipy", "scikit-learn", "pyarrow", "joblib"}   # must match the pins exactly
OPTIONAL = {"duckdb": "the warehouse (requirements-warehouse.txt)", "dbt-core": "the warehouse (requirements-warehouse.txt)",
            "fastapi": "the API (requirements-api.txt)", "ruff": "make lint"}


def wanted_python(root: Path = ROOT) -> str | None:
    f = root / ".python-version"
    return f.read_text().strip() if f.exists() else None


def pins(root: Path = ROOT) -> dict[str, str]:
    """{'pandas': '2.2.2', ...} from requirements.txt."""
    f = root / "requirements.txt"
    out = {}
    for line in f.read_text().splitlines() if f.exists() else []:
        m = re.match(r"^([A-Za-z0-9_.\-]+)==([^\s#;]+)", line.strip())
        if m:
            out[m.group(1).lower().replace("_", "-")] = m.group(2)
    return out


def installed(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def check(root: Path = ROOT, version=None, prefix=None, base_prefix=None, get=installed) -> list[tuple[str, str]]:
    """Return (level, message) pairs; level is 'error', 'warn' or 'ok'."""
    version = version or sys.version_info[:2]
    out = []
    want = wanted_python(root)
    have = f"{version[0]}.{version[1]}"
    if want and have != want:
        out.append(("error", f"Python {have} found, but this project is pinned for {want} (see .python-version). "
                             f"Create the environment with python{want}: python{want} -m venv .venv"))
    else:
        out.append(("ok", f"Python {have}"))
    if (prefix or sys.prefix) == (base_prefix or sys.base_prefix):
        out.append(("warn", "Not inside a virtual environment: installs would change your global Python. "
                            "Run: python3.12 -m venv .venv && source .venv/bin/activate"))
    for name, pinned in sorted(pins(root).items()):
        have_v = get(name)
        if have_v is None:
            out.append(("error", f"{name} is not installed (pinned {pinned}). Run: make install"))
        elif have_v != pinned:
            level = "error" if name in SCIENTIFIC else "warn"
            out.append((level, f"{name} {have_v} is installed but requirements.txt pins {pinned}"
                               + (": the saved model may not load" if level == "error" else "")))
    for name, why in OPTIONAL.items():
        if get(name) is None:
            out.append(("warn", f"{name} is not installed (needed for {why}); fine if you do not use that part"))
    model = root / "models" / "live.joblib"
    if model.exists():
        problem = registry.problem(model)
        out.append(("error", "The saved live model does not match models/registry.json") if problem
                   else ("ok", "The saved live model matches its checksum"))
    else:
        out.append(("warn", "models/live.joblib is missing; run: make live-model"))
    return out


def main() -> int:
    results = check()
    marks = {"ok": "ok   ", "warn": "warn ", "error": "FIX  "}
    for level, msg in results:
        print(f"{marks[level]} {msg}")
    bad = sum(level == "error" for level, _ in results)
    print(f"\n{bad} problem(s) to fix." if bad else "\nReady to go.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
