"""Tests for the hydration parameter calculations.

These run without GEE; they validate the pure-NumPy index math and the
composite hydration scoring against known reference values.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.parameters import (  # noqa: E402
    composite_hydration_score,
    ndmi,
    ndvi,
    ndwi_mcfeeters,
    s1_to_db,
    s1_vh_anomaly,
)
from src.aoi import list_aoi_ids, get_aoi_by_id  # noqa: E402


# ---------------------------------------------------------------------------
# Spectral index sanity checks
# ---------------------------------------------------------------------------

def test_ndwi_open_water():
    """Open water: high green reflectance, low NIR -> strongly positive NDWI."""
    green = np.array([0.10])
    nir = np.array([0.02])
    out = ndwi_mcfeeters(green, nir)
    assert out[0] > 0.5, f"Expected NDWI > 0.5 over open water, got {out[0]:.3f}"


def test_ndwi_dense_vegetation():
    """Healthy vegetation: low green, very high NIR -> strongly negative NDWI."""
    green = np.array([0.05])
    nir = np.array([0.45])
    out = ndwi_mcfeeters(green, nir)
    assert out[0] < -0.5, f"Expected NDWI < -0.5 over vegetation, got {out[0]:.3f}"


def test_ndmi_wet_vs_dry_canopy():
    """Wet canopy: NIR high, SWIR1 low -> positive NDMI; reverse for dry canopy."""
    wet = ndmi(np.array([0.45]), np.array([0.15]))
    dry = ndmi(np.array([0.30]), np.array([0.30]))
    assert wet[0] > 0.4 and dry[0] == 0.0


def test_ndvi_bounds():
    """NDVI must always lie within [-1, 1]."""
    rng = np.random.default_rng(0)
    nir = rng.uniform(0, 1, size=1000)
    red = rng.uniform(0, 1, size=1000)
    out = ndvi(nir, red)
    assert np.all(np.abs(out[~np.isnan(out)]) <= 1.0 + 1e-9)


def test_safe_division_zero_handling():
    """Indices return NaN (not raise) when both bands are zero."""
    out = ndmi(np.array([0.0, 0.5]), np.array([0.0, 0.5]))
    assert math.isnan(out[0]) and out[1] == 0.0


# ---------------------------------------------------------------------------
# Sentinel-1 helpers
# ---------------------------------------------------------------------------

def test_s1_to_db_known_value():
    """10 * log10(0.1) = -10 dB."""
    assert math.isclose(s1_to_db(np.array([0.1]))[0], -10.0, abs_tol=1e-9)


def test_s1_anomaly_signs():
    vh = np.array([-12.0, -15.0])     # latest scenes, in dB
    baseline = -14.0                    # long-term mean
    out = s1_vh_anomaly(vh, baseline)
    assert out[0] == 2.0 and out[1] == -1.0


# ---------------------------------------------------------------------------
# Composite hydration score
# ---------------------------------------------------------------------------

def test_composite_wet_label():
    status = composite_hydration_score(ndmi_value=0.45, s1_vh_anomaly_db=2.0)
    assert status.label == "wet" and status.score > 0.2


def test_composite_drying_label():
    status = composite_hydration_score(ndmi_value=-0.2, s1_vh_anomaly_db=-3.0)
    assert status.label == "drying" and status.score < -0.05


def test_composite_handles_missing_optical():
    """If clouds wipe out NDMI, the radar value should still produce a label."""
    status = composite_hydration_score(ndmi_value=float("nan"), s1_vh_anomaly_db=1.5)
    assert status.label in {"wet", "stable"}
    assert "ndmi" not in status.components


def test_composite_returns_unknown_when_all_missing():
    status = composite_hydration_score(ndmi_value=None, s1_vh_anomaly_db=None)
    assert status.label == "unknown"


# ---------------------------------------------------------------------------
# AOI configuration
# ---------------------------------------------------------------------------

def test_aoi_file_loads_and_has_expected_sites():
    ids = list_aoi_ids()
    assert "diepholz" in ids and "muritz" in ids
    assert len(ids) >= 4


def test_aoi_geometries_are_valid_polygons():
    feature = get_aoi_by_id("diepholz")
    geom = feature["geometry"]
    assert geom["type"] == "Polygon"
    ring = geom["coordinates"][0]
    assert ring[0] == ring[-1], "Polygon ring must be closed"
    assert len(ring) >= 4


def test_get_aoi_by_id_with_explicit_bbox_preference():
    """Even if a polygon file existed, prefer='bbox' must return the bbox feature."""
    feature = get_aoi_by_id("diepholz", prefer="bbox")
    assert feature["properties"].get("wdpa_id") is None
    assert feature["geometry"]["type"] == "Polygon"


def test_get_aoi_by_id_polygon_only_raises_when_missing():
    """If no polygon file exists, prefer='polygon' must raise (not silently fall back)."""
    import pytest
    polygon_file = Path(__file__).resolve().parent.parent / "aois" / "german_peatlands_polygons.geojson"
    if polygon_file.exists():
        return  # cannot run this test if a polygon file is present
    with pytest.raises(KeyError):
        get_aoi_by_id("diepholz", prefer="polygon")


# ---------------------------------------------------------------------------
# Land Surface Temperature seasonal-residual fit
# ---------------------------------------------------------------------------

def test_lst_anomaly_residuals_recovers_seasonal_cycle():
    """If we feed a clean sinusoid, the fitted residuals should be near zero."""
    import math
    from src.thermal import lst_anomaly_residuals

    # Synthetic noiseless seasonal cycle: 10 + 12 * cos(2pi*(doy-200)/365.25)
    # peaks around July, troughs around January.
    records = []
    for doy in range(15, 365, 14):  # ~25 obs across the year
        lst_c = 10.0 + 12.0 * math.cos(2 * math.pi * (doy - 200) / 365.25)
        # Fake a date: just use 2024 + doy
        from datetime import date, timedelta
        d = date(2024, 1, 1) + timedelta(days=doy - 1)
        records.append({"date": d.isoformat(), "LST_C": round(lst_c, 3)})

    out = lst_anomaly_residuals(records)
    anomalies = [r["LST_anom_C"] for r in out]
    # All residuals should be very small (near zero) because the input is noiseless
    assert all(abs(a) < 0.1 for a in anomalies), f"max residual = {max(abs(a) for a in anomalies):.3f}"


def test_lst_anomaly_residuals_handles_too_few_records():
    """If there are fewer than 4 records, anomalies are None rather than crashing."""
    from src.thermal import lst_anomaly_residuals
    records = [
        {"date": "2024-06-15", "LST_C": 22.0},
        {"date": "2024-07-15", "LST_C": 25.0},
    ]
    out = lst_anomaly_residuals(records)
    assert all(r["LST_anom_C"] is None for r in out)


def test_lst_anomaly_residuals_skips_null_LST_C():
    """Records where LST_C is None should be passed through with None anomaly."""
    from src.thermal import lst_anomaly_residuals
    records = [
        {"date": "2024-01-15", "LST_C": 1.0},
        {"date": "2024-02-15", "LST_C": None},
        {"date": "2024-04-15", "LST_C": 8.0},
        {"date": "2024-07-15", "LST_C": 22.0},
        {"date": "2024-10-15", "LST_C": 11.0},
    ]
    out = lst_anomaly_residuals(records)
    assert out[1]["LST_anom_C"] is None
    # Other records must have numeric anomalies (signs may vary depending on fit)
    assert all(out[i]["LST_anom_C"] is not None for i in (0, 2, 3, 4))


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))
