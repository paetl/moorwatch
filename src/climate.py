"""MoorWatch -- climate forcing variables.

Precipitation is the missing context for every hydration signal we already
compute: it tells us whether a drying trend is meteorological (lack of
input water) or hydrological (loss of stored water despite normal input).
This module pulls precipitation as an AOI-mean daily time series from the
CHIRPS v3 daily reanalysis product hosted on Earth Engine.

CHIRPS choice rationale:
    * Daily, 0.05deg resolution (~5 km), free, public-domain.
    * Available in GEE as 'UCSB-CHC/CHIRPS/V3/DAILY_RNL'.
    * Used as the backbone hydrological precipitation product in many
      drought-monitoring systems globally.
    * The ERA5-based daily downscaling ('rnl' variant) is preferred over
      the IMERG-downscaled ('sat') variant for European mid-latitudes
      where ERA5 is independently well-validated.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from . import config
from .pipeline import _require_ee, feature_to_ee_geometry


CHIRPS_DAILY_RNL = "UCSB-CHC/CHIRPS/V3/DAILY_RNL"


def get_precipitation_timeseries(
    feature: dict, start_date: str, end_date: str
) -> list[dict]:
    """Return daily AOI-mean precipitation [mm] over the requested window.

    Each record has shape: {"date": "YYYY-MM-DD", "precip_mm": float}.
    """
    ee = _require_ee()
    geom = feature_to_ee_geometry(feature)

    coll = (
        ee.ImageCollection(CHIRPS_DAILY_RNL)
        .filterDate(start_date, end_date)
        .filterBounds(geom)
    )

    def _reduce(image):
        mean = image.reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=geom,
            scale=5000,
            maxPixels=1e9,
        )
        return ee.Feature(None, mean).set(
            "date", image.date().format("YYYY-MM-dd")
        )

    fc = coll.map(_reduce).filter(ee.Filter.notNull(["precipitation"]))
    raw = fc.getInfo().get("features", [])

    out: list[dict] = []
    for feat in raw:
        props = feat["properties"]
        out.append({
            "date": props["date"],
            "precip_mm": props.get("precipitation"),
        })
    return out


def precipitation_aggregate_summary(records: list[dict]) -> dict:
    """Convenience: total/mean/wet-day count over the supplied records."""
    if not records:
        return {"n_days": 0, "total_mm": 0.0, "mean_mm_per_day": 0.0, "wet_days": 0}
    vals = [r["precip_mm"] for r in records if r["precip_mm"] is not None]
    total = sum(vals)
    wet = sum(1 for v in vals if v >= 1.0)
    return {
        "n_days": len(vals),
        "total_mm": round(total, 1),
        "mean_mm_per_day": round(total / len(vals), 2) if vals else 0.0,
        "wet_days": wet,
        "max_daily_mm": round(max(vals), 1) if vals else 0.0,
        "generated_at_utc": datetime.utcnow().isoformat() + "Z",
    }
