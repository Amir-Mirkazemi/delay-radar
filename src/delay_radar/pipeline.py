"""The monthly refresh, as plain functions. The Airflow DAG only wires these together,
so every step can be run and tested without Airflow:

    download_new -> refresh_weather -> build_training -> validate -> retrain_model
"""
import calendar
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from delay_radar import build_dataset, quality, retrain
from delay_radar import train_baseline as tb
from delay_radar.config import ROOT, hubs, load_config
from delay_radar.ingest import bts_download, iem

RAW_BTS = ROOT / "data" / "raw" / "bts"
TRAINING = ROOT / "data" / "processed" / "training.parquet"
START = (2023, 9)
WEATHER_START = "2023-08-31"   # one day of padding for time zones


def newest_month(raw_dir: Path = RAW_BTS) -> tuple[int, int]:
    months = bts_download.have(raw_dir)
    if not months:
        raise SystemExit(f"No BTS zips in {raw_dir}")
    return max(months)


def weather_end(ym: tuple[int, int]) -> str:
    """Last day of the month, plus one day of padding for time zones."""
    last = date(ym[0], ym[1], calendar.monthrange(*ym)[1])
    return (last + timedelta(days=1)).isoformat()


def download_new(raw_dir: Path = RAW_BTS, today: date | None = None, session=None) -> dict:
    return bts_download.download_missing(raw_dir, START, today, session)


def refresh_weather(raw_dir: Path = RAW_BTS, pause: float = 5.0) -> list[str]:
    end = weather_end(newest_month(raw_dir))
    done = []
    for hub in hubs(load_config()):
        iem.fetch(hub, WEATHER_START, end)
        done.append(hub)
        time.sleep(pause)   # IEM rate-limits by IP
    return done


def build_training(raw_dir: Path = RAW_BTS, out: Path = TRAINING) -> int:
    table = build_dataset.build(raw_dir, load_config())
    out.parent.mkdir(parents=True, exist_ok=True)
    table.to_parquet(out, index=False)
    return len(table)


def validate(path: Path = TRAINING) -> int:
    table = pd.read_parquet(path)
    quality.assert_ok(quality.check_training(table, load_config()))
    return len(table)


FEATURES = (tb.NUM + tb.WEATHER + tb.CHAIN + tb.HISTORY + tb.RECENT + tb.ROUTE
            + tb.INFLIGHT + tb.EXTRA + tb.DIRRECENT)


def retrain_model() -> dict:
    return retrain.run(tb.load_features(), FEATURES)
