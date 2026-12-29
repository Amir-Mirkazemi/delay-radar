"""A plain-text summary of the board for a terminal, a cron mail or a chat message.

    python -m delay_radar.digest [site url or folder]

It reads `data.json` only and prints the outlook sentence, one line per hub (now, band, how that compares with
its usual, its 7-day average), the highest and calmest readings and the biggest 3-hour rise and fall.
Nothing is scored or logged here."""
import sys

from delay_radar import movers, status


def _reading(r: dict | None) -> str:
    if not r:
        return "none"
    return f'{r["airline"]} at {r["hub"]}, {r["direction"]}s, {int(r["pct"])}% ({r["level"]})'


def digest(data: dict) -> str:
    """The summary as text, widest first column sized to the hub names. Sections with no data are left out."""
    lines = [f'Delay Radar, {data["generated_at_utc"]} UTC']
    if data.get("outlook"):
        lines += [data["outlook"]]
    hubs = data.get("hubs") or []
    if hubs:
        usual = {u["hub"]: u["word"] for u in data.get("usual") or []}
        week = {w["hub"]: w for w in data.get("week") or []}
        streak = {k["hub"]: k for k in data.get("streaks") or []}
        rows = [("Hub", "Now", "Band", "In band for", "Compared with usual", "7-day average")]
        for h in hubs:
            w = week.get(h["hub"])
            k = streak.get(h["hub"])
            rows.append((h["hub"], f'{int(h["pct"])}%', h["level"], f'{k["hours"]:g} h' if k else "-",
                         usual.get(h["hub"], "-"),
                         f'{int(w["mean_pct"])}%' if w else "-"))
        widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
        lines.append("")
        lines += ["  ".join(c.ljust(widths[i]) for i, c in enumerate(r)).rstrip() for r in rows]
    if data.get("highest"):
        lines += ["", f'Highest: {_reading(data["highest"])}']
    net = data.get("network") or {}
    if net.get("calmest"):
        lines += [f'Calmest: {_reading(net["calmest"])}']
    moved = movers.movers(data, n=1)
    for title, key in (("Biggest rise", "rising"), ("Biggest fall", "falling")):
        if moved[key]:
            lines += [f"{title}: {movers.describe(moved[key][0])}"]
    if not hubs and not data.get("highest"):
        lines += ["", "No hub could be scored in this build."]
    return "\n".join(lines)


def main(argv: list[str], get=status.fetch) -> int:
    site = argv[0] if argv else status.SITE
    try:
        data = get(site, "data.json")
        print(digest(data))
    except (OSError, ValueError, KeyError) as e:
        print(f"Could not read data.json from {site}: {type(e).__name__}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
