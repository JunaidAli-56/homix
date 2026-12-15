"""Download the real datasets this project is built on.

1. Ames Housing (De Cock, 2011) - 2,930 real home sales, Ames, Iowa, 2006-2010.
   Source: OpenML dataset 43926  https://www.openml.org/d/43926
2. FHFA House Price Index (all-transactions, quarterly) for the Ames, IA metro
   area (CBSA 11180). Used to move a 2006-2010 price to any year.
   Source: https://www.fhfa.gov/data/hpi/datasets

Run:  python scripts/fetch_data.py
"""
from pathlib import Path
import io
import urllib.request

import pandas as pd
from sklearn.datasets import fetch_openml

DATA = Path(__file__).resolve().parent.parent / "data"
DATA.mkdir(exist_ok=True)

FHFA_URL = "https://www.fhfa.gov/hpi/download/quarterly_datasets/hpi_at_metro.csv"
AMES_CBSA = 11180


def fetch_ames() -> None:
    print("Downloading Ames Housing from OpenML ...")
    df = fetch_openml(data_id=43926, as_frame=True, data_home=str(DATA / "openml_cache")).frame
    df.to_csv(DATA / "ames_housing.csv", index=False)
    print(f"  saved {len(df):,} rows -> data/ames_housing.csv")


def fetch_hpi() -> None:
    print("Downloading FHFA metro house price index ...")
    req = urllib.request.Request(FHFA_URL, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=120).read().decode("utf-8", "replace")
    hpi = pd.read_csv(io.StringIO(raw), header=None,
                      names=["metro", "cbsa", "year", "quarter", "index", "std_err"])
    hpi = hpi[hpi["cbsa"] == AMES_CBSA].copy()
    hpi["index"] = pd.to_numeric(hpi["index"], errors="coerce")
    hpi = hpi.dropna(subset=["index"])
    annual = hpi.groupby("year", as_index=False)["index"].mean().round(2)
    annual.to_csv(DATA / "hpi_ames_annual.csv", index=False)
    print(f"  saved {len(annual)} years ({annual.year.min()}-{annual.year.max()}) -> data/hpi_ames_annual.csv")


if __name__ == "__main__":
    fetch_ames()
    fetch_hpi()
