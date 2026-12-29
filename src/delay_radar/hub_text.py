"""One hub in plain text for a terminal, from the published `hubs/<HUB>.json`.

    python -m delay_radar.hub_text SEA [site url or folder] [--json]
    python -m delay_radar.hub_text                  # no hub named: list every hub, highest first

Prints the hub's one-line summary, each airline's departure and arrival reading, how the reading compares with
usual, the week, and what the live model says under made-up weather. Nothing is scored or logged here."""
import json
import sys
from datetime import date

from delay_radar import localtime, status


def _usual(usual: dict | None) -> str | None:
    return f'Compared with usual for this hour: {usual["word"]}' if usual and usual.get("word") else None


def _hours(week: dict, doc: dict) -> str:
    """'calmest around 04:00 UTC (8 p.m. PST), busiest around 20:00 UTC (noon PST)'."""
    try:
        day = date.fromisoformat(doc["generated_at_utc"][:10])
    except ValueError:
        day = None

    def one(hour: int) -> str:
        local = localtime.local_label(hour, doc["hub"], day) if day else None
        return f"{hour:02d}:00 UTC" + (f" ({local})" if local else "")

    return f'calmest around {one(week["calmest_hour_utc"])}, busiest around {one(week["busiest_hour_utc"])}'


def render(doc: dict) -> str:
    """The hub document as text. Parts the document does not have are left out."""
    lines = [f'{doc["city"]} ({doc["hub"]}), {doc["generated_at_utc"]} UTC', doc.get("summary") or ""]
    lines = [x for x in lines if x]
    for a in doc.get("airlines") or []:
        lines.append(f'{a["airline"]}: departures {int(a["departure"]["pct"])}% ({a["departure"]["level"]}), '
                     f'arrivals {int(a["arrival"]["pct"])}% ({a["arrival"]["level"]})')
    k = doc.get("streak")
    if k and k["hours"]:
        lines.append(f'In the {k["level"]} band for {k["hours"]:g} hours, since {k["since_utc"][11:16]} UTC')
    if _usual(doc.get("usual")):
        lines.append(_usual(doc["usual"]))
    week = doc.get("week")
    if week:
        lines.append(f'Last {week["days"]} days: average {int(week["mean_pct"])}%, peak {int(week["max_pct"])}%, '
                     f'{int(week["share_high_pct"])}% of the time in the high band')
        if "calmest_hour_utc" in week:
            lines.append("  " + _hours(week, doc))
    if doc.get("what_if"):
        lines += ["", "If the weather were different (the model's answer, not a forecast):"]
        width = max(len(w["label"]) for w in doc["what_if"])
        for w in doc["what_if"]:
            change = f'{w["change"]:+d}' if w.get("change") else "no change"
            lines.append(f'  {w["label"].ljust(width)}  {int(w["pct"])}% ({w["level"]}, {change})')
    return "\n".join(lines)


def listing(board: dict) -> str:
    """Every hub on the board, highest first, one line each: for when no hub was named."""
    rows = sorted(board.get("hubs") or [], key=lambda h: (-h["pct"], h["hub"]))
    if not rows:
        return "No hubs on the board."
    return "\n".join([f'Hubs on the board at {board["generated_at_utc"]} UTC (name one to see it in full):',
                      *(f'  {h["hub"]}  {h["city"]}: {h["pct"]}% ({h["level"]})' for h in rows)])


def main(argv: list[str], get=status.fetch) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    if not argv or argv[0].startswith("-"):
        if argv and argv[0] != "--list":
            print("Usage: python -m delay_radar.hub_text [HUB] [site url or folder] [--json]", file=sys.stderr)
            return 2
        site = argv[1] if len(argv) > 1 else status.SITE
        try:
            print(listing(get(site, "data.json")))
        except (OSError, ValueError, KeyError) as e:
            print(f"Could not read data.json from {site}: {type(e).__name__}", file=sys.stderr)
            return 1
        return 0
    hub = argv[0].upper()
    site = argv[1] if len(argv) > 1 else status.SITE
    try:
        doc = get(site, f"hubs/{hub}.json")
        print(json.dumps(doc, indent=1) if as_json else render(doc))
    except (OSError, ValueError, KeyError) as e:
        print(f"Could not read hubs/{hub}.json from {site}: {type(e).__name__}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
