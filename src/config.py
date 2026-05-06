"""MoorWatch — central configuration.

This module centralises tunable parameters so that data sources, indices,
and analysis settings can be adjusted without editing pipeline code.

References:
    Lees et al. (2021) — Sentinel-1 SAR as WTD proxy (r ~ 0.77).
    Rasanen et al. (2022) — multi-sensor (S1+S2) WTD regression for peatlands.
    Bechtold et al. (2018, 2020) — radar sensitivity to peatland soil moisture.
    Wilson et al. (2025) — EGMS ground motion service for peatland condition.
"""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
AOI_DIR = PROJECT_ROOT / "aois"
DEFAULT_AOI_FILE = AOI_DIR / "german_peatlands.geojson"

# ---------------------------------------------------------------------------
# Data source configuration
# ---------------------------------------------------------------------------

# Google Earth Engine collection IDs.
# S2_SR_HARMONIZED is the surface-reflectance, atmospherically-corrected, and
# back-fill-harmonised Sentinel-2 collection — the recommended default for
# multi-year time series after the 2022 processing baseline change.
GEE_COLLECTIONS = {
    "sentinel2_sr": "COPERNICUS/S2_SR_HARMONIZED",
    "sentinel1_grd": "COPERNICUS/S1_GRD",
    "esa_worldcover": "ESA/WorldCover/v200",
}

# Sentinel-2 band mapping (10 m unless noted).
S2_BANDS = {
    "blue": "B2",
    "green": "B3",
    "red": "B4",
    "nir": "B8",
    "swir1": "B11",   # 20 m
    "swir2": "B12",   # 20 m
    "scl": "SCL",     # Scene Classification Layer for cloud masking
}

# Sentinel-1 settings — descending pass tends to be more consistent for
# soil-moisture work in northern Germany; VH polarisation is generally more
# sensitive to volume scattering and surface moisture.
S1_SETTINGS = {
    "instrument_mode": "IW",
    "polarisation": ["VV", "VH"],
    "orbit_pass": "DESCENDING",
    "resolution_m": 10,
}

# ---------------------------------------------------------------------------
# Cloud masking thresholds for Sentinel-2
# ---------------------------------------------------------------------------
# SCL classes considered usable (vegetation, bare soil, water).
S2_VALID_SCL_CLASSES = [4, 5, 6, 7, 11]
# Maximum scene cloud cover percentage (filters at collection level).
MAX_CLOUDY_PIXEL_PERCENTAGE = 40

# ---------------------------------------------------------------------------
# Hydration interpretation thresholds
# ---------------------------------------------------------------------------
# Approximate, AOI-tunable bands for traffic-light status. These should be
# calibrated per site from in-situ data once available; the values here are
# defensible defaults for the prototype dashboard.
HYDRATION_THRESHOLDS = {
    "ndmi": {
        "dry": -0.1,        # below -> drying / drained
        "stable": 0.2,      # below -> intermediate, above -> well hydrated
    },
    "ndwi_mcfeeters": {
        "open_water": 0.2,  # >= -> standing water present
    },
    "s1_vh_db": {
        # Higher VH backscatter (less negative) generally indicates wetter
        # conditions over peatland vegetation, but absolute values are highly
        # site-dependent. Treat as relative-anomaly thresholds.
        "dry_anomaly_db": -2.0,
        "wet_anomaly_db": 2.0,
    },
}

# ---------------------------------------------------------------------------
# Default analysis window
# ---------------------------------------------------------------------------
DEFAULT_TIME_WINDOW_DAYS = 365
DEFAULT_AGGREGATION = "monthly"   # one of: weekly, monthly, seasonal
