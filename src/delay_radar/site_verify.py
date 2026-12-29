"""Check a built site folder before it is published.

The tests check the page the code *would* build. This checks the files that *were* built: that every
expected file is there and parses, that the page's in-page links land somewhere, that no id repeats,
that headings do not skip a level, and that nothing on the page fetches from another site.

    python -m delay_radar.site_verify [folder]      # exit 1 and list the problems, or print OK
"""
import json
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

from delay_radar.site_build import OUT
from delay_radar.site_data import HUB_CSV_COLUMNS

HUB_CSV_HEADER = ",".join(HUB_CSV_COLUMNS)

JSON_FILES = ("data.json", "history.json", "status.json", "quality.json", "badge.json", "quality-badge.json", "feed.json")
XML_FILES = ("sitemap.xml", "feed.xml", "icon.svg")
REQUIRED = JSON_FILES + XML_FILES + ("index.html", "404.html", "data.csv", "robots.txt", "manifest.webmanifest", "security.txt")
FETCHING = {"script": "src", "img": "src", "link": "href", "iframe": "src", "source": "src",
            "video": "src", "audio": "src", "embed": "src", "object": "data"}


class _Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.dup, self.hrefs, self.levels, self.outside = [], [], [], [], []
        self.files = []
        self.lang, self.title = None, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "title":
            self.title = True
        if a.get("id"):
            (self.dup if a["id"] in self.ids else self.ids).append(a["id"])
        href = a.get("href") or ""
        if tag == "a" and href.startswith("#"):
            self.hrefs.append(href[1:])
        elif tag == "a" and href and not href.startswith(("http://", "https://", "//", "mailto:")):
            self.files.append(href.split("#")[0].split("?")[0])
        if tag in ("h1", "h2", "h3", "h4"):
            self.levels.append(int(tag[1]))
        want = FETCHING.get(tag)
        if tag == "link" and "canonical" in (a.get("rel") or "").split():
            want = None            # a canonical link names this page's own address; nothing is loaded from it
        url = a.get(want) if want else None
        if url and url.startswith(("http://", "https://", "//")):
            self.outside.append(f"<{tag}> loads {url}")
        if tag == "script":
            self.outside.append("<script> found; the page is meant to have no scripts")


def check_page(html: str, folder: Path | None = None, name: str = "index.html") -> list[str]:
    """Problems with a page. With `folder` (the folder the page sits in), links to files on this site must
    point at files that exist. `name` is only used to say which page a problem is on."""
    p = _Page()
    p.feed(html)
    out = []
    if not p.lang:
        out.append(f"{name}: <html> has no lang attribute")
    if not p.title:
        out.append(f"{name}: no <title>")
    if p.levels.count(1) != 1:
        out.append(f"{name}: expected one <h1>, found {p.levels.count(1)}")
    for before, after in zip(p.levels, p.levels[1:]):
        if after > before + 1:
            out.append(f"{name}: heading jumps from h{before} to h{after}")
            break
    out += [f"{name}: id used more than once: {i}" for i in sorted(set(p.dup))]
    out += [f"{name}: link to #{h} but nothing has that id" for h in sorted(set(p.hrefs) - set(p.ids + p.dup))]
    out += [f"{name}: {x}" for x in p.outside]
    if folder is not None:
        out += [f"{name}: links to {f} but that file is not in the folder"
                for f in sorted(set(p.files)) if f and not (folder / f).is_file()]
    return out


def _json_or_none(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def cross_checks(folder: Path) -> list[str]:
    """Files that should agree with each other, checked when both say something: each hub file names its own hub
    and carries the board's build time, and the two feeds carry the same item id. A file that is missing or
    has no such field is not reported here (the other checks do that)."""
    out = []
    board = _json_or_none(folder / "data.json")
    stamp = board.get("generated_at_utc") if isinstance(board, dict) else None
    for f in sorted((folder / "hubs").glob("*.json")) if (folder / "hubs").is_dir() else []:
        doc = _json_or_none(f)
        if not isinstance(doc, dict):
            continue
        if doc.get("hub") not in (None, f.stem):
            out.append(f"hubs/{f.name} says it is hub {doc['hub']}")
        if stamp and doc.get("generated_at_utc") not in (None, stamp):
            out.append(f"hubs/{f.name} was built at {doc['generated_at_utc']} but data.json at {stamp}")
    feed = _json_or_none(folder / "feed.json")
    atom = folder / "feed.xml"
    if isinstance(feed, dict) and feed.get("items") and atom.is_file():
        try:
            ids = [e.findtext("{http://www.w3.org/2005/Atom}id") for e in
                   ET.fromstring(atom.read_text()).iter("{http://www.w3.org/2005/Atom}entry")]
        except ET.ParseError:
            return out                                              # reported as invalid XML already
        if ids and feed["items"][0].get("id") not in ids:
            out.append("feed.json and feed.xml carry different item ids")
    return out


def problems(folder: Path = OUT) -> list[str]:
    out = [f"{n} is missing" for n in REQUIRED if not (folder / n).is_file()]
    hubs = sorted((folder / "hubs").glob("*.json")) if (folder / "hubs").is_dir() else []
    for name in JSON_FILES + ("manifest.webmanifest",) + tuple(f"hubs/{h.name}" for h in hubs):
        f = folder / name
        if f.is_file():
            try:
                json.loads(f.read_text())
            except ValueError as e:
                out.append(f"{name} is not valid JSON: {e}")
    feed = folder / "feed.json"
    if feed.is_file():
        try:
            doc = json.loads(feed.read_text())
        except ValueError:
            doc = None                                              # not valid JSON: already reported above
        else:
            if not isinstance(doc, dict) or not str(doc.get("version", "")).startswith(
                    "https://jsonfeed.org/version/") or not doc.get("items"):
                out.append("feed.json is not a JSON Feed with at least one item")
    out += cross_checks(folder)
    for name in XML_FILES:
        f = folder / name
        if f.is_file():
            try:
                ET.fromstring(f.read_text())
            except ET.ParseError as e:
                out.append(f"{name} is not valid XML: {e}")
    for name in REQUIRED:
        f = folder / name
        if f.is_file() and f.stat().st_size == 0:
            out.append(f"{name} is empty")
    if (folder / "index.html").is_file():
        out += check_page((folder / "index.html").read_text(), folder)
    pages = {h.stem for h in (folder / "hubs").glob("*.html")} if (folder / "hubs").is_dir() else set()
    for code in sorted({h.stem for h in hubs} - pages):
        out.append(f"hubs/{code}.html is missing (hubs/{code}.json exists)")
    for code in sorted(pages - {h.stem for h in hubs}):
        out.append(f"hubs/{code}.html has no hubs/{code}.json beside it")
    sheets = {h.stem for h in (folder / "hubs").glob("*.csv")} if (folder / "hubs").is_dir() else set()
    out += [f"hubs/{code}.csv is missing (hubs/{code}.json exists)" for code in sorted({h.stem for h in hubs} - sheets)]
    for code in sorted(sheets & {h.stem for h in hubs}):
        first = (folder / "hubs" / f"{code}.csv").read_text().split("\n", 1)[0]
        if first != HUB_CSV_HEADER:
            out.append(f"hubs/{code}.csv: the first line should be {HUB_CSV_HEADER}")
    for code in sorted(pages):
        out += check_page((folder / "hubs" / f"{code}.html").read_text(), folder / "hubs", f"hubs/{code}.html")
    return out


def ok_line(folder: Path) -> str:
    """'OK: site/public looks right (5 hub pages).' so a log line says how much was checked."""
    n = len(list((folder / "hubs").glob("*.html"))) if (folder / "hubs").is_dir() else 0
    extra = f" ({n} hub page{'' if n == 1 else 's'})" if n else ""
    return f"OK: {folder} looks right{extra}."


def main(argv: list[str]) -> int:
    folder = Path(argv[0]) if argv else OUT
    found = problems(folder)
    print("\n".join(found) if found else ok_line(folder))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
