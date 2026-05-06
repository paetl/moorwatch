"""MoorWatch -- thermal variables (Land Surface Temperature).

Land Surface Temperature is a third sensor family beyond optical (Sentinel-2)
and radar (Sentinel-1) and provides an independent line of evidence for
peatland hydration stress: dry surfaces lose evaporative cooling and heat
faster than wet surfaces, so persistent positive LST anomalies relative to
a seasonal baseline are a strong drought-stress signal.

We use Landsat 8 and Landsat 9 Collection 2 Level-2 surface temperature,
which is delivered as the band ST_B10 in scaled integer form. The
calibration to Kelvin is::

    LST_K = ST_B10 * 0.00341802 + 149.0

Combined Landsat 8 + Landsat 9 cadence at this latitude is approximately
8 days, with cloud-induced losses similar to Sentinel-2.

Baseline approach for anomaly computation:
    The MVP implementation reports LST values directly along with a
    within-window day-of-year trend, then computes anomalies as residuals
    from a smoothed seasonal cycle fitted to the same year of observations.
    A production system would replace this with a multi-year per-day-of-year
    climatology computed from the full Landsat archive (2013-present), which
    gives a properly stable baseline; this is documented as a refinement.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from . import config
from .pipeline import _require_ee, feature_to_ee_geometry


LANDSAT_COLLECTIONS = {
    "l8_l2": "LANDSAT/LC08/C02/T1_L2",
    "l9_l2": "LANDSAT/LC09/C02/T1_L2",
}

# QA_PIXEL bit flags for Landsat Collection 2 cloud masking.
# Bit 3 = cloud, bit 4 = cloud shadow, bit 5 = snow, bit 1 = dilated cloud.
QA_CLOUD_BITS = (1 << 1) | (1 << 3) | (1 << 4) | (1 << 5)


def _mask_landsat_clouds(image):
    """Mask cloud / shadow / snow pixels using QA_PIXEL flags."""
    qa = image.select("QA_PIXEL")
    clean = qa.bitwiseAnd(QA_CLOUD_BITS).eq(0)
    return image.updateMask(clean).copyProperties(image, ["system:time_start"])


def _add_lst_kelvin(image):
    """Apply Landsat Collection 2 scaling to ST_B10 to get LST in Kelvin."""
    ee = _require_ee()
    lst_k = image.select("ST_B10").multiply(0.00341802).add(149.0).rename("LST_K")
    return image.addBands(lst_k)


def get_landsat_lst_collection(aoi_geometry, start_date: str, end_date: str):
    """Return a merged, cloud-masked, LST-augmented Landsat 8+9 collection.

    The two Landsat collections are merged because they have the same
    instrument design and identical scaling for ST_B10; combining them
    halves the effective revisit interval at this latitude.
    """
    ee = _require_ee()

    def _prepare(coll_id: str):
        return (
            ee.ImageCollection(coll_id)
            .filterBounds(aoi_geometry)
            .filterDate(start_date, end_date)
            .filter(ee.Filter.lt("CLOUD_COVER", 50))
            .map(_mask_landsat_clouds)
            .map(_add_lst_kelvin)
        )

    l8 = _prepare(LANDSAT_COLLECTIONS["l8_l2"])
    l9 = _prepare(LANDSAT_COLLECTIONS["l9_l2"])
    return l8.merge(l9).sort("system:time_start")


def get_lst_timeseries(feature: dict, start_date: str, end_date: str) -> dict:
    """Return AOI-mean LST in Kelvin per Landsat 8/9 acquisition.

    Each record has shape::

        {"date": "YYYY-MM-DD", "LST_K": float, "LST_C": float, "platform": "L8"|"L9"}
    """
    ee = _require_ee()
    geom = feature_to_ee_geometry(feature)
    coll = get_landsat_lst_collection(geom, start_date, end_date)

    def _reduce(image):
        mean = image.select("LST_K").reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=geom,
            scale=30,
            maxPixels=1e9,
        )
        # Detect platform from the system:index prefix
        sys_index = image.get("system:index")
        return ee.Feature(None, mean).set(
            "date", image.date().format("YYYY-MM-dd")
        ).set("system_index", sys_index)

    fc = coll.map(_reduce).filter(ee.Filter.notNull(["LST_K"]))
    raw = fc.getInfo().get("features", [])

    out: list[dict] = []
    for feat in raw:
        props = feat["properties"]
        lst_k = props.get("LST_K")
        platform = "L9" if str(props.get("system_index", "")).startswith("LC09") else "L8"
        out.append({
            "date": props["date"],
            "LST_K": round(lst_k, 3) if lst_k is not None else None,
            "LST_C": round(lst_k - 273.15, 3) if lst_k is not None else None,
            "platform": platform,
        })

    return {
        "aoi_id": feature.get("properties", {}).get("id", "unknown"),
        "start_date": start_date,
        "end_date": end_date,
        "generated_at_utc": datetime.utcnow().isoformat() + "Z",
        "records": out,
    }


def lst_anomaly_residuals(records: list[dict]) -> list[dict]:
    """Add an `LST_anom_C` field giving the residual from a smoothed seasonal trend.

    Uses a simple sinusoidal fit (one annual cycle: y = a + b*sin(d) + c*cos(d))
    rather than a full climatology, because we only have one year of data.
    Records are returned with the original fields plus `LST_anom_C` and
    `LST_seasonal_C` (the fitted value at that date).

    A production version would replace this with a per-day-of-year mean
    computed from the Landsat archive 2013-present.
    """
    if not records:
        return records

    import math
    from datetime import date

    # Build (day_of_year, LST_C) pairs, dropping nulls
    pairs = []
    for r in records:
        if r.get("LST_C") is None:
            continue
        d = date.fromisoformat(r["date"])
        doy = d.timetuple().tm_yday
        pairs.append((doy, r["LST_C"]))

    if len(pairs) < 4:
        # Too few points for a sinusoidal fit; return records unchanged.
        return [{**r, "LST_anom_C": None, "LST_seasonal_C": None} for r in records]

    # Fit y = a + b * sin(2pi*doy/365.25) + c * cos(2pi*doy/365.25) by least squares.
    # This is a 3-parameter linear regression so we solve it with the normal equations.
    n = len(pairs)
    sx0 = n
    sx1 = sum(math.sin(2 * math.pi * d / 365.25) for d, _ in pairs)
    sx2 = sum(math.cos(2 * math.pi * d / 365.25) for d, _ in pairs)
    sx11 = sum(math.sin(2 * math.pi * d / 365.25) ** 2 for d, _ in pairs)
    sx22 = sum(math.cos(2 * math.pi * d / 365.25) ** 2 for d, _ in pairs)
    sx12 = sum(math.sin(2 * math.pi * d / 365.25) * math.cos(2 * math.pi * d / 365.25)
               for d, _ in pairs)
    sy = sum(y for _, y in pairs)
    sx1y = sum(math.sin(2 * math.pi * d / 365.25) * y for d, y in pairs)
    sx2y = sum(math.cos(2 * math.pi * d / 365.25) * y for d, y in pairs)

    # Solve the 3x3 linear system [sx0, sx1, sx2; sx1, sx11, sx12; sx2, sx12, sx22] * [a,b,c] = [sy, sx1y, sx2y]
    A = [[sx0, sx1, sx2], [sx1, sx11, sx12], [sx2, sx12, sx22]]
    rhs = [sy, sx1y, sx2y]
    a, b, c = _solve_3x3(A, rhs)

    out = []
    for r in records:
        if r.get("LST_C") is None:
            out.append({**r, "LST_anom_C": None, "LST_seasonal_C": None})
            continue
        d = date.fromisoformat(r["date"])
        doy = d.timetuple().tm_yday
        seasonal = a + b * math.sin(2 * math.pi * doy / 365.25) + c * math.cos(2 * math.pi * doy / 365.25)
        anom = r["LST_C"] - seasonal
        out.append({**r, "LST_anom_C": round(anom, 3), "LST_seasonal_C": round(seasonal, 3)})
    return out


def _solve_3x3(A: list[list[float]], b: list[float]) -> tuple[float, float, float]:
    """Solve a 3x3 linear system by Cramer's rule. Pure-Python to avoid numpy dependency here."""
    def det(m):
        return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
                - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    D = det(A)
    if abs(D) < 1e-12:
        raise ValueError("Singular matrix in 3x3 solve")
    Ax = [[b[i] if j == 0 else A[i][j] for j in range(3)] for i in range(3)]
    Ay = [[b[i] if j == 1 else A[i][j] for j in range(3)] for i in range(3)]
    Az = [[b[i] if j == 2 else A[i][j] for j in range(3)] for i in range(3)]
    return det(Ax) / D, det(Ay) / D, det(Az) / D
