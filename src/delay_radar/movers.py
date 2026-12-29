"""Which readings moved most in the last three hours: the biggest risers and the biggest fallers on the board.

    python -m delay_radar.movers [site url or folder] [--n 5]

Each airline at each hub has a departure and an arrival reading with a three-hour change in points
(`change_3h` in `data.json`). This ranks those changes. A change of 0 never makes the list, and a ranking of
fewer than `n` just returns what there is. Nothing is scored or logged here."""
import sys

from delay_radar import status


def rows(data: dict) -> list[dict]:
    """Every reading on the board as {hub, airline, direction, pct, level, change}; rows with no change skipped."""
    out = []
    for r in data.get("board") or []:
        for direction in ("departure", "arrival"):
            change = (r.get("change_3h") or {}).get(direction)
            if change:
                out.append({"hub": r["hub"], "airline": r["airline"], "direction": direction,
                            "pct": r[direction]["pct"], "level": r[direction]["level"], "change": change})
    return out


def movers(data: dict, n: int = 3) -> dict[str, list[dict]]:
    """{"rising": [...], "falling": [...]}, biggest move first, ties by hub, airline and direction."""
    every = rows(data)
    key = lambda r: (r["hub"], r["airline"], r["direction"])  # noqa: E731
    rising = sorted((r for r in every if r["change"] > 0), key=lambda r: (-r["change"], *key(r)))
    falling = sorted((r for r in every if r["change"] < 0), key=lambda r: (r["change"], *key(r)))
    return {"rising": rising[:n], "falling": falling[:n]}


def describe(r: dict) -> str:
    return (f'{r["airline"]} at {r["hub"]}, {r["direction"]}s: {r["change"]:+d} points in 3 hours, '
            f'now {int(r["pct"])}% ({r["level"]})')


def render(data: dict, n: int = 3) -> str:
    found = movers(data, n)
    if not found["rising"] and not found["falling"]:
        return "Nothing moved in the last 3 hours."
    lines = []
    for title, key in (("Rising", "rising"), ("Falling", "falling")):
        if found[key]:
            lines += [f"{title}:"] + [f"  {describe(r)}" for r in found[key]]
    return "\n".join(lines)


def split_args(argv: list[str]) -> tuple[str, int]:
    """(site, n) from `[site] [--n 5]`; n is 1 to 10. A bad option raises ValueError."""
    args, n = list(argv), 3
    if "--n" in args:
        i = args.index("--n")
        if i + 1 >= len(args) or not args[i + 1].isdigit() or not 1 <= int(args[i + 1]) <= 10:
            raise ValueError("--n needs a whole number from 1 to 10")
        n = int(args[i + 1])
        del args[i:i + 2]
    if len(args) > 1:
        raise ValueError("at most one site")
    return (args[0] if args else status.SITE), n


def main(argv: list[str], get=status.fetch) -> int:
    try:
        site, n = split_args(argv)
    except ValueError as e:
        print(f"{e}. Usage: python -m delay_radar.movers [site url or folder] [--n 5]", file=sys.stderr)
        return 2
    try:
        print(render(get(site, "data.json"), n))
    except (OSError, ValueError, KeyError) as e:
        print(f"Could not read data.json from {site}: {type(e).__name__}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
