"""
Fetches import price indexes and CPI components from FRED.
Data is monthly, pulled from Jan 2022 to present.
"""
import os
import pandas as pd
from datetime import date
from pathlib import Path
from fredapi import Fred
from dotenv import load_dotenv

load_dotenv()

try:
    CACHE_DIR = Path("/tmp/tariff_tracker_cache")
    CACHE_DIR.mkdir(exist_ok=True)
except Exception:
    CACHE_DIR = Path(__file__).parent / "cache"
    CACHE_DIR.mkdir(exist_ok=True)

START_DATE = "2022-01-01"

# Import price indexes by sector
IMPORT_PRICE_SERIES = {
    "All Imports":         "IR",
    "Ex-Petroleum":        "IREXPET",
    "Consumer Goods":      "IR4",
    "Automotive":          "IR3",
    "Industrial Supplies": "IR1",
    "Semiconductors":      "IR21320",
}

# CPI components — to measure pass-through to consumers
CPI_SERIES = {
    "CPI: All Items":     "CPIAUCSL",
    "CPI: Transportation": "CPITRNSL",
    "CPI: Apparel":       "CPIAPPSL",
    "CPI: Commodities":   "CUSR0000SAC",
}

# Key tariff announcement and implementation dates
TARIFF_EVENTS = {
    "2025-01-20": "Trump Inauguration / Tariff Threats Begin",
    "2025-02-04": "10% Tariffs on China Take Effect",
    "2025-03-04": "25% Tariffs on Canada & Mexico Take Effect",
    "2025-03-12": "25% Tariffs on Steel & Aluminum (All Countries)",
    "2025-04-02": "Liberation Day — Tariffs on 185+ Countries",
    "2025-04-09": "90-Day Pause on Most Tariffs (China Excluded)",
    "2025-05-14": "China Tariffs Reduced to 30% (90-Day Truce)",
}


def _get_fred():
    api_key = os.getenv("FRED_API_KEY")
    if not api_key:
        try:
            import streamlit as st
            api_key = st.secrets["fred"]["api_key"]
        except Exception:
            pass
    if not api_key:
        raise RuntimeError("FRED_API_KEY not set. Add it to .env")
    return Fred(api_key=api_key)


def fetch_data(force_refresh: bool = False) -> dict[str, pd.DataFrame]:
    cache_path = CACHE_DIR / f"tariff_{date.today()}.parquet"

    if cache_path.exists() and not force_refresh:
        try:
            df = pd.read_parquet(cache_path)
            return _split(df)
        except Exception:
            pass

    fred = _get_fred()
    all_series = {}

    for name, sid in {**IMPORT_PRICE_SERIES, **CPI_SERIES}.items():
        try:
            s = fred.get_series(sid, observation_start=START_DATE)
            s.name = name
            all_series[name] = s
        except Exception as e:
            print(f"  [FRED] failed to fetch {sid} ({name}): {e}")

    df = pd.DataFrame(all_series)
    df.index = pd.to_datetime(df.index)
    df = df.sort_index()

    try:
        df.to_parquet(cache_path)
        for old in CACHE_DIR.glob("tariff_*.parquet"):
            if old.name != cache_path.name:
                old.unlink()
    except Exception:
        pass

    return _split(df)


def _split(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    import_cols = [c for c in df.columns if c in IMPORT_PRICE_SERIES]
    cpi_cols    = [c for c in df.columns if c in CPI_SERIES]
    return {
        "imports": df[import_cols].dropna(how="all"),
        "cpi":     df[cpi_cols].dropna(how="all"),
        "all":     df.dropna(how="all"),
    }
