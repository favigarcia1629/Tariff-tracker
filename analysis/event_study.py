"""
Event study analysis around tariff announcement dates.
Measures price changes before and after each key tariff event.
Also computes pass-through rates: how much of the tariff
ended up in consumer prices.
"""
import pandas as pd
import numpy as np
from data.fetch import TARIFF_EVENTS


def pct_change_yoy(series: pd.Series) -> pd.Series:
    """Year-over-year % change."""
    return series.pct_change(12) * 100


def pct_change_mom(series: pd.Series) -> pd.Series:
    """Month-over-month % change."""
    return series.pct_change(1) * 100


def index_to_100(series: pd.Series, base_date: str = "2024-12-01") -> pd.Series:
    """Rebase a price index to 100 at the given date."""
    base = series.asof(pd.Timestamp(base_date))
    if pd.isna(base) or base == 0:
        base = series.dropna().iloc[0]
    return (series / base * 100).round(2)


def event_window_changes(series: pd.Series, months_before: int = 3,
                          months_after: int = 6) -> pd.DataFrame:
    """
    For each tariff event, compute the price index level and YoY change
    at the event date, and the cumulative change over the following window.
    """
    rows = []
    yoy = pct_change_yoy(series)

    for date_str, label in TARIFF_EVENTS.items():
        event_date = pd.Timestamp(date_str)

        # Find closest monthly observation at or before event
        pre  = series.asof(event_date)
        post_date = event_date + pd.DateOffset(months=months_after)
        post = series.asof(post_date)

        yoy_at_event = yoy.asof(event_date)
        yoy_post     = yoy.asof(post_date)

        cumulative_change = ((post / pre) - 1) * 100 if pre and not pd.isna(pre) else None

        rows.append({
            "event_date":         date_str,
            "event_label":        label,
            "index_at_event":     round(float(pre),  2) if not pd.isna(pre)  else None,
            "index_post":         round(float(post), 2) if not pd.isna(post) else None,
            "yoy_at_event":       round(float(yoy_at_event), 2) if not pd.isna(yoy_at_event) else None,
            "yoy_post":           round(float(yoy_post), 2)     if not pd.isna(yoy_post)     else None,
            "cumulative_change":  round(float(cumulative_change), 2) if cumulative_change is not None else None,
        })

    return pd.DataFrame(rows)


def compute_pass_through(imports: pd.DataFrame, cpi: pd.DataFrame,
                          tariff_start: str = "2025-02-01") -> pd.DataFrame:
    """
    Estimates the tariff pass-through rate:
    How much of the import price increase ended up in CPI?

    Pass-through = (CPI change post-tariff) / (Import price change post-tariff)

    A rate of 1.0 = full pass-through (all tariff costs hit consumers)
    A rate of 0.5 = half pass-through (companies absorbed the other half)
    """
    start = pd.Timestamp(tariff_start)
    pre   = pd.Timestamp("2024-10-01")  # 3 months before tariffs

    rows = []
    for imp_col in imports.columns:
        imp_series = imports[imp_col].dropna()
        imp_pre    = imp_series.asof(pre)
        imp_post   = imp_series.asof(imp_series.index[-1])
        imp_change = ((imp_post / imp_pre) - 1) * 100 if imp_pre else None

        for cpi_col in cpi.columns:
            cpi_series  = cpi[cpi_col].dropna()
            cpi_pre     = cpi_series.asof(pre)
            cpi_post    = cpi_series.asof(cpi_series.index[-1])
            cpi_change  = ((cpi_post / cpi_pre) - 1) * 100 if cpi_pre else None

            pass_rate = None
            if imp_change and cpi_change and imp_change != 0:
                pass_rate = round(cpi_change / imp_change, 3)

            rows.append({
                "import_sector":   imp_col,
                "cpi_component":   cpi_col,
                "import_change_pct": round(imp_change, 2) if imp_change else None,
                "cpi_change_pct":    round(cpi_change, 2) if cpi_change else None,
                "pass_through_rate": pass_rate,
            })

    return pd.DataFrame(rows)


def build_timeline(data: dict) -> pd.DataFrame:
    """
    Returns a long-format DataFrame with YoY % changes for all series
    from 2023 onwards, with event markers.
    """
    rows = []
    for name, series in {**data["imports"].items(), **data["cpi"].items()}.items() \
            if hasattr(data, "items") else []:
        pass

    df_all = data["all"]
    result = pd.DataFrame(index=df_all.index)

    for col in df_all.columns:
        result[col] = pct_change_yoy(df_all[col])

    result = result[result.index >= "2023-01-01"].copy()
    result.index.name = "date"

    # Add event markers
    result["event"] = None
    for date_str, label in TARIFF_EVENTS.items():
        ts = pd.Timestamp(date_str)
        # Find closest month
        closest = result.index[result.index.searchsorted(ts, side="left")]
        if closest < len(result.index):
            result.loc[result.index[closest], "event"] = label

    return result.reset_index()
