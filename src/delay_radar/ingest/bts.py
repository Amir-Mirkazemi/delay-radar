"""BTS Reporting Carrier On-Time Performance, monthly zip from transtats.bts.gov.
The file URL pattern changes occasionally: if the download fails, grab the file by hand
from the TranStats page and drop the zip into data/raw/bts/."""
import zipfile
from pathlib import Path
import pandas as pd

KEEP = ["FlightDate", "Reporting_Airline", "Origin", "Dest", "CRSDepTime", "CRSArrTime", "DepDelay",
        "ArrDelay", "ArrDel15", "Cancelled", "Diverted"]


def load_zip(path: Path, airlines: list[str], hubs: list[str], threshold: int = 15) -> pd.DataFrame:
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        df = pd.read_csv(z.open(name), usecols=KEEP, low_memory=False)
    df = df[df["Reporting_Airline"].isin(airlines) & (df["Origin"].isin(hubs) | df["Dest"].isin(hubs))]
    df = df[(df["Cancelled"] == 0) & (df["Diverted"] == 0)].copy()
    df["delayed"] = (df["ArrDelay"] >= threshold).astype(int)
    return df


CHAIN_COLS = ["FlightDate", "Reporting_Airline", "Tail_Number", "Origin", "Dest", "CRSDepTime",
              "CRSArrTime", "DepDelay", "ArrDelay", "Cancelled", "Diverted",
              "TaxiOut", "CRSElapsedTime", "Distance"]


def load_chain(path: Path, airlines: list[str]) -> pd.DataFrame:
    """ALL flights of our airlines (not just hub ones): the previous leg of an aircraft
    usually happened somewhere else, so chains can't be built from hub rows alone."""
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        df = pd.read_csv(z.open(name), usecols=CHAIN_COLS, low_memory=False)
    return df[df["Reporting_Airline"].isin(airlines)].copy()


TRAFFIC_COLS = ["FlightDate", "Origin", "Dest", "CRSDepTime", "CRSArrTime", "DepDelay", "ArrDelay",
                "Cancelled", "Diverted"]


def load_hub_traffic(path: Path, hubs: list[str]) -> pd.DataFrame:
    """Flights of EVERY airline that touch one of our hubs (for hub-wide congestion)."""
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        df = pd.read_csv(z.open(name), usecols=TRAFFIC_COLS, low_memory=False)
    return df[df["Origin"].isin(hubs) | df["Dest"].isin(hubs)].copy()
