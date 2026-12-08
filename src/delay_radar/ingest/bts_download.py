"""Download new BTS monthly zips into data/raw/bts.

BTS publishes each month roughly 6-8 weeks after it ends, so the newest months are often
not there yet. A 404 is therefore normal and means "not published yet", not a failure.

Downloads are written to a .part file, checked as a real zip, then renamed, so a cut-off
download can never be mistaken for a finished one."""
import zipfile
from datetime import date
from pathlib import Path

import requests

NAME = "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{year}_{month}.zip"
URL = "https://transtats.bts.gov/PREZIP/" + NAME


def filename(year: int, month: int) -> str:
    return NAME.format(year=year, month=month)


def months_between(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    out, (y, m) = [], start
    while (y, m) <= end:
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def have(raw_dir: Path) -> set[tuple[int, int]]:
    found = set()
    for p in raw_dir.glob("*On_Time*.zip"):
        try:
            y, m = p.stem.rsplit("_", 2)[-2:]
            found.add((int(y), int(m)))
        except ValueError:
            continue
    return found


def missing_months(raw_dir: Path, start: tuple[int, int], today: date,
                   lag_months: int = 1) -> list[tuple[int, int]]:
    """Months from `start` up to (today - lag_months) that are not on disk yet."""
    y, m = today.year, today.month - lag_months
    while m < 1:
        y, m = y - 1, m + 12
    return [ym for ym in months_between(start, (y, m)) if ym not in have(raw_dir)]


def download(year: int, month: int, raw_dir: Path, session=None, timeout: int = 600) -> Path | None:
    """Returns the saved path, or None if BTS has not published that month yet."""
    session = session or requests
    raw_dir.mkdir(parents=True, exist_ok=True)
    dest = raw_dir / filename(year, month)
    resp = session.get(URL.format(year=year, month=month), timeout=timeout)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    part = dest.with_suffix(".part")
    part.write_bytes(resp.content)
    try:
        with zipfile.ZipFile(part) as z:
            bad = z.testzip()
        if bad:
            raise zipfile.BadZipFile(f"corrupt member {bad}")
    except zipfile.BadZipFile:
        part.unlink(missing_ok=True)
        raise
    part.rename(dest)
    return dest


def download_missing(raw_dir: Path, start: tuple[int, int], today: date | None = None,
                     session=None) -> dict:
    today = today or date.today()
    got, not_yet = [], []
    for y, m in missing_months(raw_dir, start, today):
        path = download(y, m, raw_dir, session)
        (got if path else not_yet).append(f"{y}-{m:02d}")
        print(f"{y}-{m:02d}: {'downloaded' if path else 'not published yet'}")
    return {"downloaded": got, "not_published": not_yet}


if __name__ == "__main__":
    from delay_radar.config import ROOT
    print(download_missing(ROOT / "data" / "raw" / "bts", start=(2023, 9)))
