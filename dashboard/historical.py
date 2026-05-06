"""MoorWatch — historical envelope.

Given multi-year monthly observations of a hydration variable, compute the
per-month percentile envelope (10th, 50th, 90th by default) that the
dashboard renders behind the current-year line. Used to answer the
dashboard question 'is this year inside or outside historical normal?'.

The envelope deliberately does NOT extrapolate beyond observed data and is
NOT a forecast: it is a backward-looking summary of where past values fell
in each calendar month, against which the current observation can be
compared. See report §7.12 for the methodological framing.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class EnvelopeBand:
    """Per-calendar-month envelope statistics across several years."""
    month: pd.PeriodIndex
    low: pd.Series       # e.g., 10th percentile
    median: pd.Series    # 50th percentile
    high: pd.Series      # e.g., 90th percentile
    n_years: pd.Series   # how many past years contributed to each month
    low_pct: int
    high_pct: int


def monthly_means(records: pd.DataFrame, value_col: str) -> pd.DataFrame:
    """Aggregate a daily/scene-level time-series CSV to monthly means.
    
    Returns a DataFrame with columns ['water_year', 'calendar_month', value_col].
    The 'water year' is the April-to-April year used by the pipeline (so
    January 2025 belongs to water-year 2024).
    """
    df = records.copy()
    if "date" not in df.columns:
        raise ValueError("records must have a 'date' column")
    df["date"] = pd.to_datetime(df["date"])
    df = df.dropna(subset=[value_col])
    if df.empty:
        return pd.DataFrame(columns=["water_year", "calendar_month", value_col])
    
    # April-to-April water year: months 4-12 belong to year Y, months 1-3 to year Y-1.
    df["calendar_month"] = df["date"].dt.month
    df["water_year"] = df["date"].dt.year.where(
        df["date"].dt.month >= 4, df["date"].dt.year - 1
    )
    
    monthly = df.groupby(["water_year", "calendar_month"])[value_col].mean().reset_index()
    return monthly


def compute_envelope(
    historical_monthly: pd.DataFrame,
    value_col: str,
    *,
    low_pct: int = 10,
    high_pct: int = 90,
) -> EnvelopeBand:
    """Compute per-calendar-month envelope across the supplied historical years.
    
    The input should be the monthly-means output for ONLY past (non-current) years.
    Months with fewer than 2 years of data are still included but with degraded
    confidence (the n_years column lets the dashboard surface this).
    """
    if historical_monthly.empty:
        empty_idx = pd.Series([], dtype=int, name="calendar_month")
        empty = pd.Series([], dtype=float, index=empty_idx)
        return EnvelopeBand(
            month=empty_idx, low=empty, median=empty, high=empty,
            n_years=empty.copy(), low_pct=low_pct, high_pct=high_pct,
        )
    
    grouped = historical_monthly.groupby("calendar_month")[value_col]
    return EnvelopeBand(
        month=grouped.size().index,
        low=grouped.quantile(low_pct / 100.0),
        median=grouped.quantile(0.5),
        high=grouped.quantile(high_pct / 100.0),
        n_years=grouped.size(),
        low_pct=low_pct,
        high_pct=high_pct,
    )


def classify_position(value: float, low: float, high: float) -> str:
    """Categorise a single observation against an envelope band.
    
    Returns: 'below' (drier than 10th pct), 'inside' (within envelope),
    'above' (wetter than 90th pct), or 'unknown' if any input is NaN.
    """
    if any(pd.isna([value, low, high])):
        return "unknown"
    if value < low:
        return "below"
    if value > high:
        return "above"
    return "inside"
