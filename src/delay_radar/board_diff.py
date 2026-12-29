"""What changed between two copies of the board? Which hubs moved a band or 3 points

Reads two `data.json` files (or sites) and prints each hub that moved a band or by 3 points or more.

    python -m delay_radar.board_diff OLD NEW [--json]   # each a data.json path, a site folder or a site url

Useful after a failed or odd run: save `data.json` before, build, and see exactly what moved. It reads only the
published board, never the log or the model."""
import json
import sys
from pathlib import Path

from delay_radar import status

MOVE = 3          # points; a smaller move is noise at the half-hour rhythm


def load(where: str) -> dict:
    """A board from a data.json file, a folder holding one, or a site address."""
    path = Path(where)
    if path.is_file():
        return json.loads(path.read_text())
    return status.fetch(where, "data.json")


def changes(old: dict, new: dict) -> list[dict]:
    """Per hub in either board, in hub order: {"hub","old_pct","new_pct","old_level","new_level","moved","band"}.
    Only hubs that changed band, moved by MOVE points or more, or appeared or disappeared are returned."""
    before = {h["hub"]: h for h in old.get("hubs") or []}
    after = {h["hub"]: h for h in new.get("hubs") or []}
    out = []
    for hub in sorted(set(before) | set(after)):
        a, b = before.get(hub), after.get(hub)
        row = {"hub": hub, "old_pct": a and a["pct"], "new_pct": b and b["pct"],
               "old_level": a and a["level"], "new_level": b and b["level"]}
        row["moved"] = b["pct"] - a["pct"] if a and b else None
        row["band"] = bool(a and b and a["level"] != b["level"])
        if a is None or b is None or row["band"] or abs(row["moved"]) >= MOVE:
            out.append(row)
    return out


def describe(row: dict) -> str:
    if row["old_pct"] is None:
        return f'{row["hub"]}: new on the board at {row["new_pct"]}% ({row["new_level"]})'
    if row["new_pct"] is None:
        return f'{row["hub"]}: no longer on the board (was {row["old_pct"]}%)'
    band = f', {row["old_level"]} to {row["new_level"]}' if row["band"] else ""
    return f'{row["hub"]}: {row["old_pct"]}% to {row["new_pct"]}% ({row["moved"]:+d} points{band})'


def band_counts(board: dict) -> dict[str, int]:
    """How many hubs are in each band, in the order Low, Moderate, High."""
    counts = {"Low": 0, "Moderate": 0, "High": 0}
    for h in board.get("hubs") or []:
        counts[h["level"]] = counts.get(h["level"], 0) + 1
    return counts


def _counts_line(board: dict) -> str:
    c = band_counts(board)
    return f'{c["High"]} High, {c["Moderate"]} Moderate, {c["Low"]} Low'


def render(old: dict, new: dict) -> str:
    rows = changes(old, new)
    head = f'Board {old.get("generated_at_utc", "?")} to {new.get("generated_at_utc", "?")} UTC'
    lines = [head, *(describe(r) for r in rows)] if rows else [head, f"No hub moved a band or by {MOVE} points."]
    if old.get("hubs") and new.get("hubs") and band_counts(old) != band_counts(new):
        lines.append(f"Hubs by band: {_counts_line(old)} to {_counts_line(new)}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    if len(argv) != 2:
        print("Usage: python -m delay_radar.board_diff OLD NEW [--json]", file=sys.stderr)
        return 2
    try:
        old, new = load(argv[0]), load(argv[1])
        print(json.dumps({"from": old.get("generated_at_utc"), "to": new.get("generated_at_utc"),
                          "changes": changes(old, new)}, indent=1) if as_json else render(old, new))
    except (OSError, ValueError, KeyError) as e:
        print(f"Could not read a board: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
