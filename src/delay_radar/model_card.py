"""docs/model-card.md: what the live model is, what it was tested on, and what it cannot do.

The numbers come from models/live.json (written by live_model.py) and the feature list from the
code, so the card cannot disagree with the model that is deployed. The limits are written here
once, in plain words. A test fails when the committed card is out of date.

    python -m delay_radar.model_card
"""
import inspect
import json
from pathlib import Path

from delay_radar import contracts, live_model, site_data

ROOT = Path(__file__).resolve().parents[2]
CARD = ROOT / "docs" / "model-card.md"
METRICS = ROOT / "models" / "live.json"

TEST_DAYS = inspect.signature(live_model.train_and_save).parameters["test_days"].default

LIMITS = [
    "It sees weather and the calendar only. It does not know about the aircraft, the crew, the "
    "schedule or the flight's inbound leg, so it cannot see delays that start there.",
    "As a yes-or-no call it is only modestly better than always guessing \"on time\". Use it as a risk gauge.",
    "It was trained on past US flights from the five hubs in config.yaml and says nothing about other airports.",
    "Weather it has rarely seen (a major snowstorm, a hurricane) may get a less reliable number; "
    "the test above does not isolate those cases.",
    f"The test is on the most recent {TEST_DAYS} days of data it was fit without. Conditions that change later, "
    "such as a new schedule or a new airline operating pattern, are not tested.",
    "A reading is the chance a typical flight at that hub, airline and hour is late. It is not a statement "
    "about any one flight.",
]


def render(metrics: dict) -> str:
    gap = site_data.calibration_gap(metrics.get("reliability", []))
    rows = "\n".join(f"| {r['predicted'] * 100:.1f}% | {r['observed'] * 100:.1f}% | {r['n']:,} |"
                     for r in metrics.get("reliability", []))
    skill = metrics["brier_constant"] - metrics["brier"]
    lines = [
        "# Model card: the live delay model", "",
        "Generated from `models/live.json` by `python -m delay_radar.model_card`; do not edit by hand.", "",
        "## What it is", "",
        "A gradient-boosted classifier (scikit-learn `HistGradientBoostingClassifier`) that gives the chance a flight "
        "is late, from the current weather report at the hub and the time of day, week and year. "
        "\"Late\" means 15 or more minutes behind schedule, the US government (BTS) definition. "
        "It is scored every 30 minutes by GitHub Actions and published as one static page.", "",
        "## Inputs", "",
        "- Calendar and flight type: " + ", ".join(f"`{c}`" for c in live_model.CAT + live_model.NUM),
        "- Weather at the hub: " + ", ".join(f"`{c}`" for c in live_model.WEATHER), "",
        "## How it was tested", "",
        f"Trained on earlier flights and tested on the most recent flights it never saw "
        f"({metrics['n_test']:,} flights). The late rate in that test was {metrics['late_rate'] * 100:.1f}%.", "",
        "| Measure | Model | Do-nothing guess |", "|---|---|---|",
        f"| Accuracy | {metrics['accuracy'] * 100:.1f}% | {metrics['accuracy_always_on_time'] * 100:.1f}% (always \"on time\") |",
        f"| Brier score (lower is better) | {metrics['brier']:.3f} | {metrics['brier_constant']:.3f} (always the average) |",
        f"| AUC | {metrics['auc']:.3f} | 0.500 |", "",
        f"The Brier score is {skill:.3f} lower than the constant guess.", "",
        "## Does a reading mean what it says?", "",
        "| Model said | Actually late | Flights |", "|---|---|---|", rows, "",
    ]
    if gap is not None:
        lines += [f"On average the readings were {gap:g} points away from what happened, weighted by flights.", ""]
    lines += ["## How to look inside it", "",
              "These views only ask the saved model questions. None of them measures how good it is.", "",
              "- The what-if table (`src/delay_radar/scenarios.py`) re-scores each hub under made-up weather: clear, dense fog, "
              "strong gusts, a thunderstorm.",
              "- The reaction charts (`src/delay_radar/sensitivity.py`) change one weather input at a time and show how the "
              "model's average answer moves. They show what the model learned, which is not always cause and effect: "
              "weather inputs travel together in the real world.",
              "- The \"usual for this hour\" chips (`src/delay_radar/usual.py`) compare a hub with its own past readings from the log.", "",
              "## Which file is it?", "",
              "`models/registry.json` records the model file's SHA-256, size and headline metrics "
              "(`src/delay_radar/registry.py`). The file is checked against that record before it is loaded, so a swapped or "
              "damaged model is refused rather than used.", ""]
    lines += ["## Limits", ""] + [f"- {x}" for x in LIMITS]
    lines += ["", "## Bands used on the page", "",
              f"Low is under {site_data._pct(site_data.LOW)}%, Moderate is {site_data._pct(site_data.LOW)}% to "
              f"{site_data._pct(site_data.HIGH) - 1}%, High is {site_data._pct(site_data.HIGH)}% and above, "
              "judged on the rounded number the page shows.", "",
              f"The data files that carry these numbers are described in `docs/data-files.md` "
              f"({', '.join(contracts.FILES)}).", ""]
    return "\n".join(lines)


def main() -> None:
    CARD.write_text(render(json.loads(METRICS.read_text())))
    print(f"Wrote {CARD}")


if __name__ == "__main__":
    main()
