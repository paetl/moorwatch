# MoorWatch — Consolidated Code Listing

Patrick Reisacher (s253300) · DTU 38302 Start-up Incubation

This document contains every code file in the MoorWatch project, in a logical
reading order. The companion files `moorwatch_research_log.md` (the academic
report) and the `data/` directory (analysis outputs) are referenced in the report
but reproduced separately rather than included verbatim here.

**Reading guide.** The core analytical modules in `src/` define the building
blocks. The driver scripts in `scripts/` are how the pipeline is invoked from the
command line. The dashboard in `dashboard/` is the interactive Streamlit interface
over the data those scripts produce. The single test module in `tests/` covers the
analytical formulas.

---

## `README.md`

*Project README* — 243 lines

```markdown
# MoorWatch

Automated satellite-based hydration mapping for German peatlands.

This repository contains the technical foundation for the MoorWatch
pretotype, developed within DTU course **38302 — Start-up Incubation**.

## What it does

Given a peatland Area of Interest (AOI) and a date range, MoorWatch pulls
free Sentinel-1 (radar) and Sentinel-2 (optical) imagery from Google Earth
Engine, computes hydration indicators, and returns a time series suitable
for visualisation in the MoorWatch dashboard.

## Selected hydration parameters

| Parameter | Source | What it tells us |
|---|---|---|
| **NDWI** (McFeeters) | Sentinel-2 (Green, NIR) | Open-water presence / inundation extent |
| **NDMI** (Gao) | Sentinel-2 (NIR, SWIR1) | Surface and canopy moisture content |
| **NDVI** | Sentinel-2 (NIR, Red) | Vegetation vigour (degradation co-variate) |
| **VV / VH backscatter** | Sentinel-1 SAR | All-weather soil-moisture proxy; validated WTD proxy (Lees et al. 2021) |
| **Precipitation** | CHIRPS v3 daily reanalysis | Meteorological water input; disambiguates drought vs. drainage |
| **Land Surface Temperature** | Landsat 8/9 thermal (ST_B10) | Drought-stress co-variate; thermal sensor independent of optical/radar |
| **Spatial NDMI maps** | Sentinel-2 (per-pixel) | *Where* in the AOI moisture is concentrated; per-pixel change between dates |
| **AOI polygons** | WDPA / Natura 2000 | Authoritative protected-area boundaries; supersedes bounding-box prototype |
| **Surface motion** *(planned)* | EGMS / Sentinel-1 InSAR | "Bog breathing" oscillation and long-term subsidence |

Full scientific rationale, references, and methodology are documented in
[`moorwatch_research_log.md`](./moorwatch_research_log.md), which serves
as the running academic report for course submission.

## Project layout

```
moorwatch/
├── aois/
│   ├── german_peatlands.geojson           bounding-box prototype AOIs
│   └── german_peatlands_polygons.geojson  authoritative WDPA polygons (created on demand)
├── src/
│   ├── config.py                  Centralised parameters & GEE collection IDs
│   ├── parameters.py              NDWI, NDMI, NDVI, S1 dB, composite score
│   ├── pipeline.py                GEE Sentinel-1/2 fetch and time-series reduction
│   ├── climate.py                 CHIRPS precipitation pull
│   ├── thermal.py                 Landsat 8/9 LST pull and seasonal anomaly
│   ├── spatial.py                 Per-pixel NDMI maps and change maps
│   └── aoi.py                     AOI loading helpers (polygon-preferred)
├── scripts/
│   ├── run_diepholz.py            Live GEE runner (S1+S2+precip+LST)
│   ├── run_spatial_maps.py        Spatial / change-map renderer
│   ├── analyze_timeseries.py      Join, score, plot four/five-panel figure
│   ├── run_transferability.py     Batch runner for the four non-Diepholz sites
│   ├── fetch_wdpa_polygons.py     Pull authoritative AOI polygons from WDPA
│   ├── fetch_scene.py             Single-scene transparency demo
│   ├── discover_wdpa_candidates.py  WDPA candidate listing for new AOIs
│   └── generate_synthetic.py      Development utility (synthetic data)
├── dashboard/
│   ├── app.py                     Streamlit interactive dashboard
│   └── data_loader.py             Dashboard data discovery helpers
├── data/                          Generated time series, maps, and figures
├── tests/
│   └── test_parameters.py         Offline unit tests (no GEE auth needed)
├── moorwatch_research_log.md      Living academic report
├── requirements.txt
└── README.md
```

## Quick start

> **Important:** the commands below run in your **operating system shell**
> (Terminal on macOS/Linux, PowerShell or Command Prompt on Windows), not
> inside Python. If you are looking at a `>>>` prompt, you are in the
> Python interpreter — open a separate terminal window instead. In Jupyter,
> prefix each command below with an exclamation mark, e.g. `!pytest`.

```bash
cd path/to/moorwatch
pip install -r requirements.txt
pytest tests/ -v                          # verifies indices without GEE auth
```

### Closing the prototype gate (real Sentinel-1 / Sentinel-2 + precipitation)

Authenticate Earth Engine once on this machine, then run two scripts:

```bash
# One-time GEE auth (interactive; opens a browser window)
python -c "import ee; ee.Authenticate()"

# Pull a year of Sentinel-1, Sentinel-2 and CHIRPS precipitation for Diepholz
python scripts/run_diepholz.py --aoi diepholz --project moorwatch \
    --start 2024-04-01 --end 2025-04-01

# Build the four-panel dashboard figure and the monthly summary table
python scripts/analyze_timeseries.py --aoi diepholz \
    --start 2024-04-01 --end 2025-04-01
```

Outputs land in `data/`: the Sentinel-1/Sentinel-2/precipitation CSVs, the
combined JSON record, and a publication-quality four-panel PNG showing
optical indices, SAR backscatter, the composite hydration score with
traffic-light bands, and daily precipitation with a 30-day rolling total.

### Authoritative AOI polygons (WDPA)

Replace the bounding-box prototype AOI with the actual protected-area
polygon from the World Database on Protected Areas. For Diepholz, the
WDPA ID is `555537426` (EU Vogelschutzgebiet V40 "Diepholzer Moorniederung",
~12,648 ha):

```bash
# Fetch and store the polygon (one-time per AOI)
python scripts/fetch_wdpa_polygons.py --project moorwatch \
    --aoi diepholz --wdpa-id 555537426

# Re-run the time-series and spatial analyses against the polygon AOI
python scripts/run_diepholz.py --aoi diepholz --project moorwatch \
    --start 2024-04-01 --end 2025-04-01 --aoi-source polygon
python scripts/analyze_timeseries.py --aoi diepholz \
    --start 2024-04-01 --end 2025-04-01 --source polygon
python scripts/run_spatial_maps.py --aoi diepholz --project moorwatch \
    --aoi-source polygon \
    --static-window 2025-02-01 2025-04-01 \
    --early-window 2024-06-01 2024-08-31 \
    --late-window 2025-02-01 2025-04-01
```

Output filenames are tagged with `_polygon` so polygon-AOI results never
overwrite bounding-box-AOI results — both can coexist for direct
before/after comparison.

WDPA data is licensed for non-commercial use only; this is fine for the
academic project.

### Spatial hydration maps

Render where in the AOI moisture is concentrated, plus a per-pixel change
map between two windows:

```bash
python scripts/run_spatial_maps.py --aoi diepholz --project moorwatch \
    --static-window 2025-02-01 2025-04-01 \
    --early-window 2024-06-01 2024-08-31 \
    --late-window 2025-02-01 2025-04-01
```

Produces two PNG maps: `<aoi>_ndmi_map_<date>.png` (single-scene moisture
across the AOI, blue=wet/brown=dry) and `<aoi>_ndmi_change_<early>_to_<late>.png`
(per-pixel change, blue=wetter/red=drier). Useful for the dashboard "where"
view and for evidencing sub-AOI heterogeneity in the report.

### Single-scene transparency demo

Pull one Sentinel-2 image of Diepholz and export both the true-colour RGB
and the derived NDMI moisture map side-by-side, with a numerical
cross-check that the same NDMI formula gives the same result whether
computed by Earth Engine server-side or locally in NumPy:

```bash
python scripts/fetch_scene.py --aoi diepholz --project moorwatch \
    --start 2024-07-01 --end 2024-09-01
```

### Interactive dashboard

After the analysis pipeline has produced data and figures for one or
more AOIs, launch the Streamlit dashboard for an interactive view:

```bash
pip install streamlit
streamlit run dashboard/app.py
```

The dashboard opens in your browser at http://localhost:8501 and provides
four tabs: **Overview** (per-AOI headline metrics and the multi-panel
hydration figure), **Historical envelope** (multi-year comparison showing
where the selected year's monthly NDMI/NDVI/NDWI falls relative to the
10th–90th percentile band of past years — a backward-looking summary, not
a forecast), **Spatial** (static and change NDMI maps side by side), and
**Cross-site** (all five AOIs together for the protected-vs-drained
contrast that constitutes MoorWatch's value-proposition evidence). The
sidebar lets the user switch AOI, AOI source (polygon vs bbox), and
water year.

### Populating multiple historical years

The Historical envelope tab needs at least 2 past water years on disk for
the selected AOI/source combination. To populate the default range
(2020–2024), run the batch script:

```bash
python scripts/run_multi_year.py --project moorwatch
```

This drives `run_diepholz.py` and `analyze_timeseries.py` for every
(AOI, year) combination, skipping any that are already on disk. Runtime
is approximately 60–90 seconds per (AOI, year) pair, totalling 1–2 hours
for the full 5×5 matrix on a fresh install. CSVs and dashboard figures
are tagged with the year so they coexist on disk.

### Per-year spatial maps

To populate per-water-year static and change maps for the Spatial tab's
default view, run:

```bash
python scripts/run_multi_year_spatial.py --project moorwatch
```

This produces 5 AOIs × 5 years × 2 maps = 50 map renders (skipping any
already on disk). Runtime is about 25–35 minutes total. The dashboard's
Spatial tab automatically picks up year-tagged maps as they arrive, so
selecting a different water year in the sidebar swaps to the matching
map pair.

For arbitrary windows that the batch did not pre-render, the dashboard
exposes a **Custom window** expander on the Spatial tab. Pick any static
window and any early/late pair, click "Render maps for these windows",
and the dashboard shells out to `run_spatial_maps.py` against your live
Earth Engine project. Output is cached on disk so repeat clicks are
instant.

### Offline development (synthetic data)

For working on the analysis or dashboard layers without burning GEE quota.
Files are tagged `_SYNTHETIC` and the figure title is annotated to prevent
confusion with real data.

```bash
python scripts/generate_synthetic.py --aoi diepholz \
    --start 2024-04-01 --end 2025-04-01 --seed 42
python scripts/analyze_timeseries.py --aoi diepholz \
    --start 2024-04-01 --end 2025-04-01 --synthetic
```

## Project phases (from course template)

| Month | Phase | Status |
|---|---|---|
| Feb | Connectivity — environment, AOI, API connection, raw imagery | Foundation in place |
| Mar | Logic — analysis parameters, graphs, trends | In progress |
| Apr | Usability — clickable dashboard, transferability | Pending |
| May | Submission — documentation, report | Continuous (see research log) |
```

---

## `requirements.txt`

*Python dependencies* — 21 lines

```text
# MoorWatch — pretotype/prototype dependencies
# Core scientific computing
numpy>=1.24
pandas>=2.0

# Google Earth Engine (free for research / non-commercial)
earthengine-api>=0.1.380
geemap>=0.32

# Geospatial helpers
geopandas>=0.14
shapely>=2.0

# Visualisation & dashboard (April milestone)
matplotlib>=3.7
plotly>=5.18
streamlit>=1.30
altair>=5.0

# Testing
pytest>=8.0
```

---

## `src/__init__.py`

*Package marker* — 2 lines

```python
"""MoorWatch — automated satellite-based hydration mapping for peatlands."""
__version__ = "0.1.0-pretotype"
```

---

## `src/config.py`

*GEE collection IDs, band mapping, thresholds* — 88 lines

```python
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
```

---

## `src/parameters.py`

*NDWI, NDMI, NDVI, S1 dB, composite hydration score* — 163 lines

```python
"""MoorWatch — peatland hydration parameters.

This module implements the spectral indices and SAR-derived signals that form
the scientific core of MoorWatch. Each function is written to operate on
either a NumPy array (for offline development and unit testing) OR an
ee.Image (when Google Earth Engine is authenticated and imported elsewhere
in the pipeline). The dual-path design keeps the indices testable without
requiring GEE authentication during development.

Parameter rationale (summary; full discussion in moorwatch_research_log.md):

    NDWI (McFeeters 1996)   — open-water detection. Strong positive values
                              indicate standing water; useful for confirming
                              that rewetting has produced visible inundation.

    NDMI / NDWI (Gao 1996)  — vegetation / surface moisture content. The
                              NIR-SWIR contrast is the most direct optical
                              proxy for surface wetness available from
                              Sentinel-2; sensitive to peat saturation
                              through its effect on overlying vegetation.

    NDVI                    — vegetation vigour. Not a moisture index per
                              se, but a critical co-variate: drying peatland
                              often shows changing vegetation composition
                              (bare peat, ericaceous shrub encroachment).

    Sentinel-1 VV/VH        — all-weather soil-moisture proxy. Validated
                              against water-table depth in Lees et al.
                              (2021) at Pearson r ~ 0.77; works through the
                              cloud cover that frequently obscures northern
                              German peatlands in autumn and winter.

    Surface motion (InSAR)  — "bog breathing". Healthy peatlands show
                              annual oscillation of ~10-40 mm; persistent
                              subsidence indicates ongoing peat oxidation
                              and degradation. Available pre-processed and
                              free from the European Ground Motion Service.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Union

import numpy as np

ArrayLike = Union[np.ndarray, "ee.Image"]  # noqa: F821 (ee imported lazily)


# ---------------------------------------------------------------------------
# Pure-NumPy implementations (offline / testing path)
# ---------------------------------------------------------------------------

def _safe_normalised_diff(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Compute (a - b) / (a + b) with safe handling of zero denominators."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    denom = a + b
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(denom == 0, np.nan, (a - b) / denom)
    return out


def ndwi_mcfeeters(green: np.ndarray, nir: np.ndarray) -> np.ndarray:
    """Open-water NDWI (McFeeters 1996): (Green - NIR) / (Green + NIR).

    Range: [-1, 1]. Values >= ~0.2 typically indicate open water.
    Sentinel-2 mapping: Green = B3, NIR = B8.
    """
    return _safe_normalised_diff(green, nir)


def ndmi(nir: np.ndarray, swir1: np.ndarray) -> np.ndarray:
    """Vegetation/surface moisture NDMI (Gao 1996): (NIR - SWIR1) / (NIR + SWIR1).

    Sometimes published as NDWI(Gao). Higher values indicate higher canopy
    or surface water content. Sentinel-2 mapping: NIR = B8, SWIR1 = B11.
    """
    return _safe_normalised_diff(nir, swir1)


def ndvi(nir: np.ndarray, red: np.ndarray) -> np.ndarray:
    """Vegetation health: (NIR - Red) / (NIR + Red).

    Sentinel-2 mapping: NIR = B8, Red = B4.
    """
    return _safe_normalised_diff(nir, red)


def s1_to_db(linear_backscatter: np.ndarray) -> np.ndarray:
    """Convert Sentinel-1 GRD linear backscatter to decibels."""
    arr = np.asarray(linear_backscatter, dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(arr <= 0, np.nan, 10.0 * np.log10(arr))
    return out


def s1_vh_anomaly(vh_db: np.ndarray, baseline_db: float) -> np.ndarray:
    """Backscatter anomaly relative to a long-term baseline (in dB).

    A positive anomaly suggests wetter-than-average conditions; a negative
    anomaly suggests drying. The baseline should be computed per-AOI from a
    multi-year time series (e.g., 5-year monthly mean) before interpretation.
    """
    return np.asarray(vh_db, dtype=np.float64) - float(baseline_db)


# ---------------------------------------------------------------------------
# Composite hydration score
# ---------------------------------------------------------------------------

@dataclass
class HydrationStatus:
    """Container for a single AOI / time-step interpretation."""
    label: str           # one of: "wet", "stable", "drying", "unknown"
    score: float         # composite numeric score in [-1, 1]
    components: dict     # constituent values for transparency


def composite_hydration_score(
    ndmi_value: Optional[float],
    s1_vh_anomaly_db: Optional[float] = None,
    weights: tuple[float, float] = (0.6, 0.4),
) -> HydrationStatus:
    """Combine optical and radar signals into a single interpretable score.

    The optical NDMI and the radar VH anomaly are both rescaled to
    approximately [-1, 1] and combined via a weighted mean. Either input can
    be missing (e.g., NDMI unavailable due to clouds) — in that case the
    other signal carries full weight.

    Returns
    -------
    HydrationStatus
        Categorical label, numeric composite score, and the input components.
    """
    components: dict = {}
    parts: list[tuple[float, float]] = []  # (value, weight)

    if ndmi_value is not None and not np.isnan(ndmi_value):
        components["ndmi"] = float(ndmi_value)
        # NDMI is already on [-1, 1] for moisture interpretation.
        parts.append((float(ndmi_value), weights[0]))

    if s1_vh_anomaly_db is not None and not np.isnan(s1_vh_anomaly_db):
        components["s1_vh_anomaly_db"] = float(s1_vh_anomaly_db)
        # Squash a +/- 5 dB anomaly into roughly +/- 1 via tanh.
        squashed = float(np.tanh(s1_vh_anomaly_db / 3.0))
        parts.append((squashed, weights[1]))

    if not parts:
        return HydrationStatus(label="unknown", score=float("nan"), components=components)

    total_weight = sum(w for _, w in parts)
    score = sum(v * w for v, w in parts) / total_weight

    if score >= 0.2:
        label = "wet"
    elif score >= -0.05:
        label = "stable"
    else:
        label = "drying"

    return HydrationStatus(label=label, score=score, components=components)
```

---

## `src/aoi.py`

*AOI loader (polygon-preferred)* — 103 lines

```python
"""MoorWatch — AOI loading utilities.

Loads peatland Areas of Interest from one or both of two GeoJSON files:

    aois/german_peatlands.geojson           bounding-box prototype AOIs
    aois/german_peatlands_polygons.geojson  authoritative polygon AOIs (WDPA)

By default, get_aoi_by_id prefers the polygon file when an AOI id exists in
both, so any existing script that calls get_aoi_by_id transparently picks
up the higher-quality polygon once it has been fetched. The bounding-box
file remains the fallback so that AOIs without polygon coverage still work.

Use prefer='bbox' or 'polygon' to override, e.g., for the report's
before/after comparison.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal, Optional

from . import config

POLYGON_AOI_PATH = config.AOI_DIR / "german_peatlands_polygons.geojson"


def _load_file(path: Path) -> Optional[dict]:
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as fp:
        return json.load(fp)


def load_aois(path: Optional[Path] = None) -> dict:
    """Load the bounding-box AOI FeatureCollection from disk."""
    path = Path(path) if path else config.DEFAULT_AOI_FILE
    data = _load_file(path)
    if data is None:
        raise FileNotFoundError(path)
    return data


def load_polygon_aois() -> Optional[dict]:
    """Load the polygon (WDPA) AOI FeatureCollection if it exists."""
    return _load_file(POLYGON_AOI_PATH)


def get_aoi_by_id(
    aoi_id: str,
    path: Optional[Path] = None,
    *,
    prefer: Literal["polygon", "bbox", "auto"] = "auto",
) -> dict:
    """Return a single AOI Feature dict matching `aoi_id`.

    Parameters
    ----------
    aoi_id : str
        AOI identifier (e.g., 'diepholz').
    path : Path, optional
        Override the bounding-box file path (mainly for testing).
    prefer : {'polygon', 'bbox', 'auto'}, default 'auto'
        Which AOI source to prefer when both contain the id.
        'auto' = prefer polygon, fall back to bbox.
        'polygon' = polygon only; raise if not present.
        'bbox' = bbox only; behaves like the original prototype.
    """
    if prefer in ("polygon", "auto"):
        polygons = load_polygon_aois()
        if polygons is not None and polygons.get("features"):
            for feature in polygons["features"]:
                if feature["properties"].get("id") == aoi_id:
                    return feature
        if prefer == "polygon":
            raise KeyError(f"AOI '{aoi_id}' not found in polygon file {POLYGON_AOI_PATH}")

    fc = load_aois(path)
    for feature in fc["features"]:
        if feature["properties"].get("id") == aoi_id:
            return feature

    available_bbox = [f["properties"].get("id") for f in fc["features"]]
    available_poly = []
    polygons = load_polygon_aois()
    if polygons is not None:
        available_poly = [f["properties"].get("id") for f in polygons["features"]]
    raise KeyError(
        f"AOI '{aoi_id}' not found. Available bbox: {available_bbox}. "
        f"Available polygon: {available_poly}."
    )


def list_aoi_ids(path: Optional[Path] = None) -> list[str]:
    """List all AOI IDs in the bounding-box file."""
    fc = load_aois(path)
    return [f["properties"].get("id") for f in fc["features"]]


def aoi_source_label(feature: dict) -> str:
    """Return 'polygon' or 'bbox' depending on the feature's provenance."""
    if feature.get("properties", {}).get("wdpa_id"):
        return "polygon"
    return "bbox"
```

---

## `src/pipeline.py`

*Sentinel-1/2 GEE fetch and analysis pipeline* — 197 lines

```python
"""MoorWatch — Google Earth Engine data pipeline.

The pipeline here is the connectivity layer described in the project plan:
it takes an AOI (a GeoJSON Feature or a bounding box), a time window, and
returns time series of hydration parameters that the dashboard can render.

The module imports `ee` lazily so that the rest of the codebase (indices,
config, AOI loading, tests) can be exercised without an authenticated
Google Earth Engine account. Authentication is the user's responsibility:

    >>> import ee
    >>> ee.Authenticate()              # one-time
    >>> ee.Initialize(project="my-gee-project")
    >>> from src.pipeline import build_hydration_timeseries
    >>> ts = build_hydration_timeseries(aoi_feature, "2024-04-01", "2025-04-01")

If GEE is not initialised, every public function raises a clear
RuntimeError instructing the user how to authenticate.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from . import config


def _require_ee():
    """Import and return the `ee` module; raise a helpful error if unavailable."""
    try:
        import ee  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "earthengine-api is not installed. Run: pip install earthengine-api"
        ) from exc
    try:
        ee.Number(1).getInfo()  # cheap call to detect uninitialised state
    except Exception as exc:
        raise RuntimeError(
            "Google Earth Engine is not initialised. Run:\n"
            "    import ee\n"
            "    ee.Authenticate()\n"
            "    ee.Initialize(project='YOUR_GEE_PROJECT_ID')"
        ) from exc
    return ee


# ---------------------------------------------------------------------------
# AOI helpers
# ---------------------------------------------------------------------------

def feature_to_ee_geometry(feature: dict) -> Any:
    """Convert a GeoJSON Feature dict to an ee.Geometry."""
    ee = _require_ee()
    return ee.Geometry(feature["geometry"])


# ---------------------------------------------------------------------------
# Sentinel-2 surface reflectance with cloud masking and indices
# ---------------------------------------------------------------------------

def _mask_s2_clouds(image):
    """Mask Sentinel-2 pixels using the SCL band."""
    ee = _require_ee()
    scl = image.select(config.S2_BANDS["scl"])
    valid = ee.Image.constant(0)
    for cls in config.S2_VALID_SCL_CLASSES:
        valid = valid.Or(scl.eq(cls))
    return image.updateMask(valid).divide(10000).copyProperties(
        image, ["system:time_start"]
    )


def _add_s2_indices(image):
    """Add NDWI, NDMI, NDVI bands to a Sentinel-2 image."""
    b = config.S2_BANDS
    ndwi = image.normalizedDifference([b["green"], b["nir"]]).rename("NDWI")
    ndmi_band = image.normalizedDifference([b["nir"], b["swir1"]]).rename("NDMI")
    ndvi_band = image.normalizedDifference([b["nir"], b["red"]]).rename("NDVI")
    return image.addBands([ndwi, ndmi_band, ndvi_band])


def get_sentinel2_collection(aoi_geometry, start_date: str, end_date: str):
    """Return a cloud-masked, index-augmented Sentinel-2 collection."""
    ee = _require_ee()
    collection = (
        ee.ImageCollection(config.GEE_COLLECTIONS["sentinel2_sr"])
        .filterBounds(aoi_geometry)
        .filterDate(start_date, end_date)
        .filter(
            ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", config.MAX_CLOUDY_PIXEL_PERCENTAGE)
        )
        .map(_mask_s2_clouds)
        .map(_add_s2_indices)
    )
    return collection


# ---------------------------------------------------------------------------
# Sentinel-1 GRD with backscatter in dB
# ---------------------------------------------------------------------------

def _add_s1_db(image):
    """Sentinel-1 GRD VV/VH bands.

    The Earth Engine COPERNICUS/S1_GRD collection is pre-processed and the
    VV and VH values are already provided in decibels (dB); no log10
    conversion is applied here. We rename to VV_dB / VH_dB for downstream
    clarity. (Historical note: the raw Copernicus product is in linear
    intensity, but Earth Engine performs the dB conversion during
    ingestion.)
    """
    ee = _require_ee()
    vv_db = image.select("VV").rename("VV_dB")
    vh_db = image.select("VH").rename("VH_dB")
    return image.addBands([vv_db, vh_db])


def get_sentinel1_collection(aoi_geometry, start_date: str, end_date: str):
    """Return a Sentinel-1 GRD collection filtered to standard IW VV+VH."""
    ee = _require_ee()
    s1 = config.S1_SETTINGS
    collection = (
        ee.ImageCollection(config.GEE_COLLECTIONS["sentinel1_grd"])
        .filterBounds(aoi_geometry)
        .filterDate(start_date, end_date)
        .filter(ee.Filter.eq("instrumentMode", s1["instrument_mode"]))
        .filter(ee.Filter.eq("orbitProperties_pass", s1["orbit_pass"]))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VV"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VH"))
        .map(_add_s1_db)
    )
    return collection


# ---------------------------------------------------------------------------
# Time-series extraction
# ---------------------------------------------------------------------------

def reduce_collection_to_timeseries(
    collection, aoi_geometry, band_names: list[str], scale_m: int = 20
) -> list[dict]:
    """Reduce each image in `collection` to AOI mean values; return list of dicts.

    Returned records have shape::

        {"date": "YYYY-MM-DD", "NDWI": float, "NDMI": float, ...}

    NaN/None values appear where the AOI was fully masked (e.g., total cloud
    cover). Use this output directly for plotting and dashboard rendering.
    """
    ee = _require_ee()

    def _reduce(image):
        stats = image.select(band_names).reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=aoi_geometry,
            scale=scale_m,
            maxPixels=1e9,
        )
        return ee.Feature(None, stats).set(
            "date", image.date().format("YYYY-MM-dd")
        )

    fc = collection.map(_reduce).filter(ee.Filter.notNull(band_names))
    records = fc.getInfo().get("features", [])
    return [feat["properties"] for feat in records]


def build_hydration_timeseries(
    feature: dict, start_date: str, end_date: str
) -> dict:
    """End-to-end: AOI -> Sentinel-1/2 time series of all hydration parameters.

    Returns a dict with keys 'sentinel2' and 'sentinel1', each a list of
    per-image records suitable for direct conversion to a pandas DataFrame.
    """
    geom = feature_to_ee_geometry(feature)

    s2 = get_sentinel2_collection(geom, start_date, end_date)
    s2_records = reduce_collection_to_timeseries(
        s2, geom, ["NDWI", "NDMI", "NDVI"], scale_m=20
    )

    s1 = get_sentinel1_collection(geom, start_date, end_date)
    s1_records = reduce_collection_to_timeseries(
        s1, geom, ["VV_dB", "VH_dB"], scale_m=20
    )

    return {
        "aoi_id": feature.get("properties", {}).get("id", "unknown"),
        "start_date": start_date,
        "end_date": end_date,
        "generated_at_utc": datetime.utcnow().isoformat() + "Z",
        "sentinel2": s2_records,
        "sentinel1": s1_records,
    }
```

---

## `src/climate.py`

*CHIRPS v3 daily precipitation* — 84 lines

```python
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
```

---

## `src/thermal.py`

*Landsat 8/9 LST with seasonal residual fit* — 205 lines

```python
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
```

---

## `src/spatial.py`

*Per-pixel NDMI maps and change maps* — 181 lines

```python
"""MoorWatch -- spatial hydration mapping.

The pipeline module reduces every Sentinel-2 / Sentinel-1 acquisition to a
single AOI-mean value, which is right for time-series rendering but discards
the spatial dimension that a land manager actually needs to see -- *which
part of the peatland is drying, and which part is staying wet?*

This module fills that gap. It exposes two server-side workflows that
return rendered PNGs (via Earth Engine's getThumbURL), so we don't have to
download any raw GeoTIFFs locally:

    static_ndmi_map(...)        one date -> one moisture map
    change_ndmi_map(...)        two dates -> a difference map (drier/wetter)

Both functions accept the same AOI feature dicts used elsewhere in the
codebase, pick the cleanest scene within the requested window, and write a
PNG into the data directory ready for the report and the dashboard.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.request import urlopen

from . import config
from .pipeline import _require_ee, feature_to_ee_geometry


# ---------------------------------------------------------------------------
# Scene selection
# ---------------------------------------------------------------------------

def _least_cloudy_scene_in_window(
    aoi_geometry, start_date: str, end_date: str, max_cloud_pct: float = 20.0
):
    """Return the single least-cloudy Sentinel-2 SR scene intersecting the AOI."""
    ee = _require_ee()
    coll = (
        ee.ImageCollection(config.GEE_COLLECTIONS["sentinel2_sr"])
        .filterBounds(aoi_geometry)
        .filterDate(start_date, end_date)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_cloud_pct))
        .sort("CLOUDY_PIXEL_PERCENTAGE")
    )
    n = coll.size().getInfo()
    if n == 0:
        return None
    return ee.Image(coll.first())


def _ndmi_image(scene):
    """Compute NDMI = (B8 - B11) / (B8 + B11) on a Sentinel-2 SR scene."""
    return scene.normalizedDifference([config.S2_BANDS["nir"], config.S2_BANDS["swir1"]]).rename("NDMI")


# Diverging palette for moisture: brown=dry, white=neutral, blue=wet.
NDMI_PALETTE = [
    "#7f3b08", "#b35806", "#e08214", "#fdb863", "#fee0b6",
    "#f7f7f7",
    "#d1e5f0", "#92c5de", "#4393c3", "#2166ac", "#053061",
]

# Diverging palette for change maps: red=drier, white=no change, blue=wetter.
CHANGE_PALETTE = [
    "#67001f", "#b2182b", "#d6604d", "#f4a582", "#fddbc7",
    "#f7f7f7",
    "#d1e5f0", "#92c5de", "#4393c3", "#2166ac", "#053061",
]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def static_ndmi_map(
    feature: dict,
    start_date: str,
    end_date: str,
    *,
    out_dir: Path,
    dimensions: int = 768,
    max_cloud_pct: float = 20.0,
) -> Optional[dict]:
    """Render an NDMI moisture map for the cleanest scene in the window.

    Returns a metadata dict with the scene id, scene date, and output path,
    or None if no scene below the cloud threshold was found.
    """
    ee = _require_ee()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    geom = feature_to_ee_geometry(feature)
    bbox = geom.bounds()
    aoi_id = feature.get("properties", {}).get("id", "aoi")

    scene = _least_cloudy_scene_in_window(geom, start_date, end_date, max_cloud_pct)
    if scene is None:
        return None
    scene_date = scene.date().format("YYYY-MM-dd").getInfo()
    scene_id = scene.get("system:index").getInfo()
    cloud_pct = scene.get("CLOUDY_PIXEL_PERCENTAGE").getInfo()

    ndmi_img = _ndmi_image(scene).clip(bbox)
    url = ndmi_img.getThumbURL({
        "min": -0.4, "max": 0.5,
        "palette": NDMI_PALETTE,
        "region": bbox, "dimensions": dimensions, "format": "png",
    })
    png_bytes = urlopen(url).read()
    png_path = out_dir / f"{aoi_id}_ndmi_map_{scene_date}.png"
    png_path.write_bytes(png_bytes)

    return {
        "kind": "static_ndmi",
        "aoi_id": aoi_id,
        "scene_id": scene_id,
        "scene_date": scene_date,
        "cloud_pct": cloud_pct,
        "png_path": str(png_path),
        "generated_at_utc": datetime.utcnow().isoformat() + "Z",
    }


def change_ndmi_map(
    feature: dict,
    early_window: tuple[str, str],
    late_window: tuple[str, str],
    *,
    out_dir: Path,
    dimensions: int = 768,
    max_cloud_pct: float = 20.0,
) -> Optional[dict]:
    """Render a per-pixel NDMI(late) - NDMI(early) change map.

    Picks the cleanest scene within each window, computes both NDMI grids,
    subtracts, and renders with the diverging red->blue palette where red
    indicates drying since the early scene and blue indicates wetting.
    """
    ee = _require_ee()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    geom = feature_to_ee_geometry(feature)
    bbox = geom.bounds()
    aoi_id = feature.get("properties", {}).get("id", "aoi")

    early = _least_cloudy_scene_in_window(geom, early_window[0], early_window[1], max_cloud_pct)
    late = _least_cloudy_scene_in_window(geom, late_window[0], late_window[1], max_cloud_pct)
    if early is None or late is None:
        return None

    early_date = early.date().format("YYYY-MM-dd").getInfo()
    late_date = late.date().format("YYYY-MM-dd").getInfo()

    delta = _ndmi_image(late).subtract(_ndmi_image(early)).rename("NDMI_change").clip(bbox)
    url = delta.getThumbURL({
        "min": -0.4, "max": 0.4,
        "palette": CHANGE_PALETTE,
        "region": bbox, "dimensions": dimensions, "format": "png",
    })
    png_bytes = urlopen(url).read()
    png_path = out_dir / f"{aoi_id}_ndmi_change_{early_date}_to_{late_date}.png"
    png_path.write_bytes(png_bytes)

    # Compute summary stats over the AOI for the report.
    stats = delta.reduceRegion(
        reducer=ee.Reducer.mean().combine(ee.Reducer.percentile([10, 50, 90]), sharedInputs=True),
        geometry=geom, scale=20, maxPixels=1e9,
    ).getInfo()

    return {
        "kind": "ndmi_change",
        "aoi_id": aoi_id,
        "early_date": early_date,
        "late_date": late_date,
        "delta_stats": stats,
        "png_path": str(png_path),
        "generated_at_utc": datetime.utcnow().isoformat() + "Z",
    }
```

---

## `scripts/run_diepholz.py`

*Live GEE runner — single AOI, single window* — 150 lines

```python
"""Fetch real Sentinel-1 and Sentinel-2 hydration parameters for Diepholz.

This is the script that closes the prototype gate: it talks to a live,
authenticated Google Earth Engine session, pulls a year of imagery for
the Diepholzer Moorniederung AOI, reduces each scene to AOI-mean values
of NDWI, NDMI, NDVI, VV_dB, and VH_dB, and writes the time series to
disk for the downstream analysis script to consume.

Prerequisites (one-time, on your machine):
    pip install -r requirements.txt
    python -c "import ee; ee.Authenticate()"

Usage:
    python scripts/run_diepholz.py
    python scripts/run_diepholz.py --start 2023-04-01 --end 2024-04-01
    python scripts/run_diepholz.py --aoi muritz --project moorwatch

Outputs (under data/):
    diepholz_<start>_<end>.json   full record (both sensors)
    diepholz_<start>_<end>_s2.csv Sentinel-2 time series
    diepholz_<start>_<end>_s1.csv Sentinel-1 time series
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.aoi import get_aoi_by_id  # noqa: E402
from src.pipeline import build_hydration_timeseries  # noqa: E402
from src.climate import get_precipitation_timeseries, precipitation_aggregate_summary  # noqa: E402
from src.thermal import get_lst_timeseries, lst_anomaly_residuals  # noqa: E402


def _default_window() -> tuple[str, str]:
    end = date.today()
    start = end - timedelta(days=365)
    return start.isoformat(), end.isoformat()


def _write_csv(records: list[dict], path: Path) -> None:
    if not records:
        path.write_text("")
        return
    keys = ["date"] + [k for k in records[0].keys() if k != "date"]
    with open(path, "w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=keys)
        writer.writeheader()
        for rec in sorted(records, key=lambda r: r.get("date", "")):
            writer.writerow({k: rec.get(k) for k in keys})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--aoi", default="diepholz", help="AOI id (default: diepholz)")
    parser.add_argument("--project", default="moorwatch", help="GEE project ID")
    parser.add_argument("--start", help="Start date YYYY-MM-DD (default: today - 365d)")
    parser.add_argument("--end", help="End date YYYY-MM-DD (default: today)")
    parser.add_argument("--aoi-source", choices=["auto", "polygon", "bbox"], default="auto",
                        help="Which AOI to use: 'polygon' (WDPA), 'bbox' (prototype), "
                             "or 'auto' (polygon if available, else bbox)")
    parser.add_argument(
        "--out-dir", default=str(REPO_ROOT / "data"), help="Output directory"
    )
    args = parser.parse_args()

    default_start, default_end = _default_window()
    start = args.start or default_start
    end = args.end or default_end

    # Initialise Earth Engine. Authentication must already be cached on disk
    # via `ee.Authenticate()` from a prior interactive session.
    import ee
    ee.Initialize(project=args.project)
    print(f"Initialised GEE project: {args.project}")

    feature = get_aoi_by_id(args.aoi, prefer=args.aoi_source)
    aoi_name = feature["properties"]["name"]
    source = "polygon" if feature["properties"].get("source_dataset") == "WCMC/WDPA/current/polygons" else "bbox"
    print(f"AOI: {aoi_name} ({args.aoi}) -- source: {source}")
    if args.aoi_source == "polygon" and source != "polygon":
        print(f"  WARNING: --aoi-source polygon was requested but no polygon AOI is "
              f"available for '{args.aoi}'. Run scripts/fetch_wdpa_polygons.py first.")
        return 1
    if source == "polygon":
        print(f"  WDPA designation: {feature['properties'].get('designation')}, "
              f"area: ~{feature['properties'].get('approx_area_ha')} ha")
    print(f"Window: {start} -> {end}")

    print("Building hydration time series (this may take 30-90 seconds)...")
    result = build_hydration_timeseries(feature, start, end)

    print("Fetching precipitation time series (CHIRPS daily, ~10-30s)...")
    precip_records = get_precipitation_timeseries(feature, start, end)
    precip_summary = precipitation_aggregate_summary(precip_records)

    print("Fetching Landsat 8/9 LST time series (~30-60s)...")
    lst_result = get_lst_timeseries(feature, start, end)
    lst_records = lst_anomaly_residuals(lst_result["records"])

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    source_tag = "" if source == "bbox" else "_polygon"
    stem = f"{args.aoi}_{start}_{end}{source_tag}"

    json_path = out_dir / f"{stem}.json"
    s2_path = out_dir / f"{stem}_s2.csv"
    s1_path = out_dir / f"{stem}_s1.csv"
    precip_path = out_dir / f"{stem}_precip.csv"
    lst_path = out_dir / f"{stem}_lst.csv"

    result["aoi_source"] = source
    result["precipitation"] = precip_records
    result["precipitation_summary"] = precip_summary
    result["lst"] = lst_records
    json_path.write_text(json.dumps(result, indent=2))
    _write_csv(result["sentinel2"], s2_path)
    _write_csv(result["sentinel1"], s1_path)
    _write_csv(precip_records, precip_path)
    _write_csv(lst_records, lst_path)

    print()
    print(f"Sentinel-2 records:  {len(result['sentinel2']):>3d} -> {s2_path.name}")
    print(f"Sentinel-1 records:  {len(result['sentinel1']):>3d} -> {s1_path.name}")
    print(f"Precipitation days:  {len(precip_records):>3d} -> {precip_path.name}")
    print(f"   total: {precip_summary['total_mm']:.0f} mm  | "
          f"wet days (>=1mm): {precip_summary['wet_days']:d}  | "
          f"max daily: {precip_summary['max_daily_mm']:.1f} mm")
    print(f"Landsat LST records: {len(lst_records):>3d} -> {lst_path.name}")
    valid_lst = [r for r in lst_records if r.get('LST_C') is not None]
    if valid_lst:
        lst_min = min(r['LST_C'] for r in valid_lst)
        lst_max = max(r['LST_C'] for r in valid_lst)
        print(f"   LST range: {lst_min:.1f} - {lst_max:.1f} degC")
    print(f"Combined JSON:                -> {json_path.name}")
    print()
    print(f"Next: python scripts/analyze_timeseries.py --aoi {args.aoi}",
          f"--start {start} --end {end}",
          f"--source {source}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

---

## `scripts/analyze_timeseries.py`

*Multi-panel hydration figure render* — 296 lines

```python
"""Analyse a MoorWatch hydration time series and produce summary outputs.

Reads the Sentinel-1 and Sentinel-2 CSVs produced by run_diepholz.py
(real data) or generate_synthetic.py (development data), aligns them,
computes the composite hydration score per Sentinel-2 acquisition,
prints monthly summary statistics, and writes a multi-panel figure.

Usage:
    python scripts/analyze_timeseries.py --aoi diepholz \\
        --start 2024-04-01 --end 2025-04-01

    # Use the synthetic dataset:
    python scripts/analyze_timeseries.py --aoi diepholz \\
        --start 2024-04-01 --end 2025-04-01 --synthetic
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.parameters import composite_hydration_score  # noqa: E402


def load_timeseries(aoi: str, start: str, end: str, *, synthetic: bool, source: str, data_dir: Path):
    if synthetic:
        suffix = "_SYNTHETIC"
    elif source == "polygon":
        suffix = "_polygon"
    else:
        suffix = ""
    s2_path = data_dir / f"{aoi}_{start}_{end}{suffix}_s2.csv"
    s1_path = data_dir / f"{aoi}_{start}_{end}{suffix}_s1.csv"
    precip_path = data_dir / f"{aoi}_{start}_{end}{suffix}_precip.csv"
    lst_path = data_dir / f"{aoi}_{start}_{end}{suffix}_lst.csv"
    for p in (s2_path, s1_path):
        if not p.exists():
            raise FileNotFoundError(f"Missing input file: {p}")
    s2 = pd.read_csv(s2_path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    s1 = pd.read_csv(s1_path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    precip = None
    if precip_path.exists():
        precip = pd.read_csv(precip_path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    lst = None
    if lst_path.exists():
        lst = pd.read_csv(lst_path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    return s2, s1, precip, lst


def compute_vh_anomaly(s1: pd.DataFrame) -> pd.DataFrame:
    """Add VH_anomaly_dB column = VH_dB minus the AOI long-term mean."""
    baseline = s1["VH_dB"].mean()
    s1 = s1.copy()
    s1["VH_anomaly_dB"] = s1["VH_dB"] - baseline
    s1.attrs["vh_baseline_db"] = baseline
    return s1


def join_s2_with_nearest_s1(s2: pd.DataFrame, s1: pd.DataFrame, max_days: int = 6) -> pd.DataFrame:
    """For each Sentinel-2 date, attach the nearest Sentinel-1 VH anomaly within max_days."""
    out = s2.copy()
    out["VH_anomaly_dB"] = np.nan
    s1_dates = s1["date"].values.astype("datetime64[D]")
    s1_anom = s1["VH_anomaly_dB"].values
    for i, d in enumerate(out["date"].values.astype("datetime64[D]")):
        deltas = np.abs((s1_dates - d).astype("timedelta64[D]").astype(int))
        if len(deltas) == 0:
            continue
        idx = int(np.argmin(deltas))
        if deltas[idx] <= max_days:
            out.at[i, "VH_anomaly_dB"] = s1_anom[idx]
    return out


def add_composite_score(df: pd.DataFrame) -> pd.DataFrame:
    """Compute composite hydration score and label per row."""
    scores, labels = [], []
    for _, row in df.iterrows():
        ndmi = row.get("NDMI", float("nan"))
        anom = row.get("VH_anomaly_dB", float("nan"))
        ndmi_arg = None if pd.isna(ndmi) else float(ndmi)
        anom_arg = None if pd.isna(anom) else float(anom)
        status = composite_hydration_score(ndmi_value=ndmi_arg, s1_vh_anomaly_db=anom_arg)
        scores.append(status.score)
        labels.append(status.label)
    df = df.copy()
    df["hydration_score"] = scores
    df["hydration_label"] = labels
    return df


def monthly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Monthly mean of NDMI, VH anomaly (where available), and composite score."""
    g = df.set_index("date").resample("ME")
    out = pd.DataFrame({
        "n_obs": g.size(),
        "NDMI_mean": g["NDMI"].mean().round(3),
        "VH_anom_mean_dB": g["VH_anomaly_dB"].mean().round(2),
        "score_mean": g["hydration_score"].mean().round(3),
    })
    return out


def plot_dashboard(
    s2: pd.DataFrame, s1: pd.DataFrame, joined: pd.DataFrame,
    precip: pd.DataFrame | None,
    lst: pd.DataFrame | None,
    *, aoi: str, start: str, end: str, synthetic: bool, output_path: Path,
) -> None:
    title_suffix = "  [SYNTHETIC DATA -- for code development only]" if synthetic else ""
    panels = ["s2", "s1", "score"]
    if precip is not None:
        panels.append("precip")
    if lst is not None:
        panels.append("lst")
    n_panels = len(panels)

    # Height ratios: visual indices and SAR get standard, score panel slightly bigger.
    height_map = {"s2": 1.0, "s1": 1.0, "score": 1.2, "precip": 0.8, "lst": 0.95}
    height_ratios = [height_map[p] for p in panels]
    fig_height = 6.5 + 1.4 * (n_panels - 3)
    fig, axes = plt.subplots(n_panels, 1, figsize=(11, fig_height),
                             sharex=True, gridspec_kw={"height_ratios": height_ratios})
    if n_panels == 1:
        axes = [axes]
    panel_axes = dict(zip(panels, axes))

    # Panel 1: NDMI (optical moisture)
    ax = panel_axes["s2"]
    ax.plot(s2["date"], s2["NDMI"], "o-", color="#1f77b4", markersize=4, lw=1, label="NDMI")
    ax.plot(s2["date"], s2["NDWI"], "s-", color="#17becf", markersize=3, lw=0.6,
            alpha=0.6, label="NDWI (open water)")
    ax.axhline(0, color="grey", lw=0.5)
    ax.set_ylabel("Sentinel-2\nindex")
    ax.set_ylim(-0.5, 0.6)
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(alpha=0.25)

    # Panel 2: Sentinel-1 VH backscatter and anomaly
    ax = panel_axes["s1"]
    baseline = s1.attrs.get("vh_baseline_db", s1["VH_dB"].mean())
    ax.plot(s1["date"], s1["VH_dB"], "o-", color="#2ca02c", markersize=3.5, lw=0.9,
            label="VH backscatter")
    ax.axhline(baseline, color="grey", ls="--", lw=0.7,
               label=f"AOI baseline ({baseline:.2f} dB)")
    ax.set_ylabel("Sentinel-1\nVH (dB)")
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(alpha=0.25)

    # Panel 3: Composite hydration score with traffic-light bands
    ax = panel_axes["score"]
    ax.axhspan(0.2, 1.0, color="#a8d5a8", alpha=0.35, label="wet")
    ax.axhspan(-0.05, 0.2, color="#fff3a8", alpha=0.35, label="stable")
    ax.axhspan(-1.0, -0.05, color="#f4a8a8", alpha=0.35, label="drying")
    ax.plot(joined["date"], joined["hydration_score"], "o-",
            color="black", markersize=4.5, lw=1.2, label="composite score")
    ax.axhline(0, color="grey", lw=0.5)
    ax.set_ylim(-1, 1)
    ax.set_ylabel("Composite\nhydration score")
    ax.legend(loc="upper right", fontsize=8, ncol=2)
    ax.grid(alpha=0.25)

    # Panel 4 (optional): daily precipitation
    if precip is not None:
        ax = panel_axes["precip"]
        ax.bar(precip["date"], precip["precip_mm"], width=1.0,
               color="#3182bd", alpha=0.85, edgecolor="none", label="daily precipitation")
        rolling = precip["precip_mm"].rolling(30, min_periods=10).sum()
        ax2 = ax.twinx()
        ax2.plot(precip["date"], rolling, color="#08306b", lw=1.2,
                 label="30-day rolling total")
        ax2.set_ylabel("30-day rolling\ntotal (mm)", color="#08306b", fontsize=8)
        ax2.tick_params(axis="y", labelcolor="#08306b", labelsize=8)
        ax.set_ylabel("Daily precip\n(mm, CHIRPS)")
        ax.grid(alpha=0.25)
        lines1, labels1 = ax.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax.legend(lines1 + lines2, labels1 + labels2, loc="upper right", fontsize=8)

    # Panel 5 (optional): Land Surface Temperature with seasonal fit and anomaly
    if lst is not None:
        ax = panel_axes["lst"]
        valid = lst.dropna(subset=["LST_C"])
        ax.plot(valid["date"], valid["LST_C"], "o", color="#d95f02", markersize=4,
                label="Landsat 8/9 LST")
        if "LST_seasonal_C" in valid.columns:
            sorted_valid = valid.dropna(subset=["LST_seasonal_C"]).sort_values("date")
            ax.plot(sorted_valid["date"], sorted_valid["LST_seasonal_C"],
                    color="#7570b3", lw=1.2, alpha=0.8, label="seasonal fit")
        ax.set_ylabel("Land surface\ntemperature (°C)")
        ax.legend(loc="upper left", fontsize=8)
        ax.grid(alpha=0.25)

        # Inset/secondary axis: LST anomaly bars at the bottom
        if "LST_anom_C" in valid.columns and valid["LST_anom_C"].notna().any():
            ax2 = ax.twinx()
            anoms = valid.dropna(subset=["LST_anom_C"])
            colors = ["#d62728" if a > 0 else "#2c7fb8" for a in anoms["LST_anom_C"]]
            ax2.bar(anoms["date"], anoms["LST_anom_C"], width=4.0,
                    color=colors, alpha=0.6, edgecolor="none")
            ax2.axhline(0, color="grey", lw=0.5)
            ax2.set_ylabel("LST anomaly (°C)\n(red = warmer than expected)",
                           color="#7f7f7f", fontsize=8)
            ax2.tick_params(axis="y", labelcolor="#7f7f7f", labelsize=8)
            # Symmetric ylim for the anomaly axis
            max_abs = max(abs(anoms["LST_anom_C"].min()), abs(anoms["LST_anom_C"].max()))
            ax2.set_ylim(-max_abs * 1.3, max_abs * 1.3)

    axes[-1].xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    fig.autofmt_xdate(rotation=0, ha="center")

    fig.suptitle(
        f"MoorWatch -- hydration time series  |  {aoi}  |  {start} to {end}{title_suffix}",
        fontsize=12, y=0.995,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--aoi", default="diepholz")
    parser.add_argument("--start", default="2024-04-01")
    parser.add_argument("--end", default="2025-04-01")
    parser.add_argument("--synthetic", action="store_true",
                        help="Read the *_SYNTHETIC files instead of real GEE output")
    parser.add_argument("--source", choices=["bbox", "polygon"], default="bbox",
                        help="AOI source whose files to read (default: bbox)")
    parser.add_argument("--data-dir", default=str(REPO_ROOT / "data"))
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    s2, s1, precip, lst = load_timeseries(args.aoi, args.start, args.end,
                                          synthetic=args.synthetic, source=args.source,
                                          data_dir=data_dir)
    s1 = compute_vh_anomaly(s1)
    joined = join_s2_with_nearest_s1(s2, s1)
    joined = add_composite_score(joined)

    print(f"AOI:               {args.aoi}")
    print(f"Window:            {args.start} -> {args.end}")
    print(f"Source:            {args.source}{'  [SYNTHETIC]' if args.synthetic else ''}")
    print(f"S2 acquisitions:   {len(s2)}")
    print(f"S1 acquisitions:   {len(s1)}  (baseline VH = {s1.attrs['vh_baseline_db']:.2f} dB)")
    if precip is not None:
        total_precip = precip['precip_mm'].sum()
        wet_days = int((precip['precip_mm'] >= 1.0).sum())
        print(f"Precip days:       {len(precip)}  (total {total_precip:.0f} mm, {wet_days} wet days)")
    else:
        print("Precip days:       not available (run scripts/run_diepholz.py to fetch)")
    if lst is not None:
        valid_lst = lst.dropna(subset=["LST_C"]) if "LST_C" in lst.columns else lst
        print(f"LST observations:  {len(lst)} ({len(valid_lst)} valid)")
        if len(valid_lst) > 0 and "LST_anom_C" in lst.columns:
            mean_anom = valid_lst["LST_anom_C"].mean()
            print(f"   mean residual anomaly: {mean_anom:+.2f} degC")
    else:
        print("LST observations:  not available (rerun run_diepholz.py to include LST)")
    print(f"Joined records:    {joined['VH_anomaly_dB'].notna().sum()} of {len(joined)}")
    print()
    print("Monthly summary:")
    print(monthly_summary(joined).to_string())
    print()

    label_counts = joined["hydration_label"].value_counts()
    print("Hydration label distribution:")
    for lbl, n in label_counts.items():
        print(f"  {lbl:<10s} {n:>3d}  ({n / len(joined) * 100:.1f}%)")
    print()

    if args.synthetic:
        suffix = "_SYNTHETIC"
    elif args.source == "polygon":
        suffix = "_polygon"
    else:
        suffix = ""
    out_path = data_dir / f"{args.aoi}_{args.start}_{args.end}{suffix}_dashboard.png"
    plot_dashboard(s2, s1, joined, precip, lst,
                   aoi=args.aoi, start=args.start, end=args.end,
                   synthetic=args.synthetic, output_path=out_path)
    print(f"Figure written to: {out_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

---

## `scripts/run_spatial_maps.py`

*Spatial / change-map renderer* — 112 lines

```python
"""Render spatial NDMI maps for an AOI: a static map and a change map.

Pulls one cleanest-scene NDMI moisture map for the recent window, plus a
per-pixel change map between an early and a late window in the same year.
Both rendered server-side by Earth Engine and saved as PNGs.

Usage:
    python scripts/run_spatial_maps.py --aoi diepholz --project moorwatch \\
        --early-window 2024-06-01 2024-08-31 \\
        --late-window 2025-02-01 2025-04-01

Outputs (under data/):
    <aoi>_ndmi_map_<scene-date>.png             single-scene moisture map
    <aoi>_ndmi_change_<early>_to_<late>.png     pairwise change map
    <aoi>_spatial_metadata.json                 record of what was rendered
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.aoi import get_aoi_by_id  # noqa: E402
from src.spatial import static_ndmi_map, change_ndmi_map  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--aoi", default="diepholz")
    parser.add_argument("--project", default="moorwatch")
    parser.add_argument("--aoi-source", choices=["auto", "polygon", "bbox"], default="auto",
                        help="Which AOI to use: 'polygon' (WDPA), 'bbox' (prototype), "
                             "or 'auto' (polygon if available, else bbox)")
    parser.add_argument("--static-window", nargs=2, default=["2025-02-01", "2025-04-01"],
                        metavar=("START", "END"),
                        help="Window for the single-scene static map")
    parser.add_argument("--early-window", nargs=2, default=["2024-06-01", "2024-08-31"],
                        metavar=("START", "END"),
                        help="Early window for the change map")
    parser.add_argument("--late-window", nargs=2, default=["2025-02-01", "2025-04-01"],
                        metavar=("START", "END"),
                        help="Late window for the change map")
    parser.add_argument("--max-cloud", type=float, default=20.0)
    parser.add_argument("--out-dir", default=str(REPO_ROOT / "data"))
    args = parser.parse_args()

    out_dir = Path(args.out_dir)

    import ee
    ee.Initialize(project=args.project)
    print(f"Initialised GEE project: {args.project}")

    feature = get_aoi_by_id(args.aoi, prefer=args.aoi_source)
    source = "polygon" if feature["properties"].get("source_dataset") == "WCMC/WDPA/current/polygons" else "bbox"
    print(f"AOI: {feature['properties']['name']} ({args.aoi}) -- source: {source}")
    if args.aoi_source == "polygon" and source != "polygon":
        print(f"  WARNING: --aoi-source polygon was requested but no polygon AOI is "
              f"available for '{args.aoi}'. Run scripts/fetch_wdpa_polygons.py first.")
        return 1

    # Tag the AOI feature so spatial.py's filenames disambiguate by source
    if source == "polygon":
        feature = dict(feature)
        feature["properties"] = dict(feature["properties"])
        feature["properties"]["id"] = f"{args.aoi}_polygon"

    print(f"Rendering static NDMI map within {args.static_window[0]} -> {args.static_window[1]}...")
    static_meta = static_ndmi_map(
        feature, args.static_window[0], args.static_window[1],
        out_dir=out_dir, max_cloud_pct=args.max_cloud,
    )
    if static_meta:
        print(f"  -> {Path(static_meta['png_path']).name} (scene {static_meta['scene_date']}, "
              f"{static_meta['cloud_pct']:.1f}% cloud)")
    else:
        print("  No suitable scene found in window.")

    print(f"Rendering NDMI change map: {args.early_window[0]}-{args.early_window[1]} "
          f"vs {args.late_window[0]}-{args.late_window[1]}...")
    change_meta = change_ndmi_map(
        feature,
        early_window=tuple(args.early_window), late_window=tuple(args.late_window),
        out_dir=out_dir, max_cloud_pct=args.max_cloud,
    )
    if change_meta:
        stats = change_meta["delta_stats"]
        print(f"  -> {Path(change_meta['png_path']).name}")
        print(f"     early scene: {change_meta['early_date']}  late scene: {change_meta['late_date']}")
        print(f"     mean NDMI change across AOI: {stats.get('NDMI_change_mean', float('nan')):+.3f}")
        print(f"     10th / 50th / 90th percentile: "
              f"{stats.get('NDMI_change_p10', float('nan')):+.3f}  "
              f"{stats.get('NDMI_change_p50', float('nan')):+.3f}  "
              f"{stats.get('NDMI_change_p90', float('nan')):+.3f}")
    else:
        print("  Could not produce change map (one of the windows lacked a clean scene).")

    meta_path = out_dir / f"{args.aoi}_spatial_metadata{('_polygon' if source == 'polygon' else '')}.json"
    meta_path.write_text(json.dumps({
        "aoi_source": source,
        "static_map": static_meta,
        "change_map": change_meta,
    }, indent=2))
    print(f"Metadata: {meta_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

---

## `scripts/run_transferability.py`

*Cross-site batch runner (5 AOIs)* — 80 lines

```python
"""Run the full MoorWatch analysis pipeline for the four non-Diepholz AOIs.

Assumes WDPA polygons for grosses_moor, teufelsmoor, muritz, and rhinluch
have already been fetched into aois/german_peatlands_polygons.geojson.
For each AOI it runs the time-series pull (S2/S1/precip/LST), the analysis
script (joining and figure rendering), and the spatial maps. Output files
are tagged per-AOI and per-source so nothing collides.

Usage:
    python scripts/run_transferability.py --project moorwatch \\
        --start 2024-04-01 --end 2025-04-01
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

AOIS = ["grosses_moor", "teufelsmoor", "muritz", "rhinluch"]


def run(cmd: list[str]) -> int:
    print(f"\n>>> {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=str(REPO_ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", default="moorwatch")
    parser.add_argument("--start", default="2024-04-01")
    parser.add_argument("--end", default="2025-04-01")
    parser.add_argument("--aois", nargs="+", default=AOIS,
                        help="Subset of AOIs to run; default is all four")
    parser.add_argument("--skip-spatial", action="store_true",
                        help="Skip the spatial-map renders (faster)")
    parser.add_argument("--python", default=sys.executable,
                        help="Python interpreter to use for child processes")
    args = parser.parse_args()

    failures: list[str] = []
    for aoi in args.aois:
        print(f"\n========== {aoi} ==========")
        rc = run([args.python, "scripts/run_diepholz.py",
                  "--aoi", aoi, "--project", args.project,
                  "--start", args.start, "--end", args.end,
                  "--aoi-source", "polygon"])
        if rc != 0:
            failures.append(f"{aoi}: run_diepholz.py exit {rc}")
            continue
        rc = run([args.python, "scripts/analyze_timeseries.py",
                  "--aoi", aoi, "--start", args.start, "--end", args.end,
                  "--source", "polygon"])
        if rc != 0:
            failures.append(f"{aoi}: analyze_timeseries.py exit {rc}")
            continue
        if not args.skip_spatial:
            rc = run([args.python, "scripts/run_spatial_maps.py",
                      "--aoi", aoi, "--project", args.project,
                      "--aoi-source", "polygon",
                      "--static-window", "2025-02-01", "2025-04-01",
                      "--early-window", "2024-06-01", "2024-08-31",
                      "--late-window", "2025-02-01", "2025-04-01"])
            if rc != 0:
                failures.append(f"{aoi}: run_spatial_maps.py exit {rc}")

    print("\n" + "=" * 60)
    if failures:
        print("Transferability run completed WITH FAILURES:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("Transferability run completed successfully for all AOIs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

---

## `scripts/run_multi_year.py`

*Multi-year batch runner (5 AOIs × N years)* — 118 lines

```python
"""Run the full MoorWatch analysis pipeline across multiple historical years.

For each (AOI, year) pair, this script invokes run_diepholz.py to fetch
Sentinel-1, Sentinel-2, CHIRPS precipitation, and Landsat LST data, then
analyze_timeseries.py to produce the multi-panel figure. Skips combinations
already on disk so reruns are cheap.

Usage:
    python scripts/run_multi_year.py --project moorwatch \\
        --aois diepholz muritz \\
        --years 2020 2021 2022 2023 2024
    
    # All five AOIs, default years (2020-2024 — 2025 is current and runs separately):
    python scripts/run_multi_year.py --project moorwatch
    
    # Force re-run even if files exist:
    python scripts/run_multi_year.py --project moorwatch --force

Each year runs as April-to-April (matching the existing 2024-04-01 to
2025-04-01 convention), so calendar year 2020 means 2020-04-01 to 2021-04-01,
and so on. This 'water year' framing keeps each year's late-winter drying
period contained inside a single window.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"

DEFAULT_AOIS = ["diepholz", "grosses_moor", "teufelsmoor", "muritz", "rhinluch"]
DEFAULT_YEARS = [2020, 2021, 2022, 2023, 2024]


def window_for_year(year: int) -> tuple[str, str]:
    """Return the (start, end) date strings for a 'water year' starting in April."""
    return f"{year}-04-01", f"{year + 1}-04-01"


def already_complete(aoi: str, start: str, end: str) -> bool:
    """Check if the four core CSVs and the dashboard figure already exist."""
    stem = f"{aoi}_{start}_{end}_polygon"
    needed = [
        DATA_DIR / f"{stem}_s2.csv",
        DATA_DIR / f"{stem}_s1.csv",
        DATA_DIR / f"{stem}_precip.csv",
        DATA_DIR / f"{stem}_lst.csv",
        DATA_DIR / f"{stem}_dashboard.png",
    ]
    return all(p.exists() for p in needed)


def run(cmd: list[str]) -> int:
    print(f"\n>>> {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=str(REPO_ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", default="moorwatch")
    parser.add_argument("--aois", nargs="+", default=DEFAULT_AOIS)
    parser.add_argument("--years", nargs="+", type=int, default=DEFAULT_YEARS)
    parser.add_argument("--force", action="store_true",
                        help="Re-run even if outputs already exist")
    parser.add_argument("--python", default=sys.executable)
    args = parser.parse_args()

    failures: list[str] = []
    skipped: list[str] = []
    completed: list[str] = []

    print(f"AOIs:  {args.aois}")
    print(f"Years: {args.years}")
    print(f"Total combinations: {len(args.aois) * len(args.years)}")

    for aoi in args.aois:
        for year in args.years:
            start, end = window_for_year(year)
            tag = f"{aoi} {year}/{year + 1}"

            if not args.force and already_complete(aoi, start, end):
                print(f"\n--- {tag} already on disk, skipping ---")
                skipped.append(tag)
                continue

            print(f"\n========== {tag} ==========")
            rc = run([args.python, "scripts/run_diepholz.py",
                      "--aoi", aoi, "--project", args.project,
                      "--start", start, "--end", end,
                      "--aoi-source", "polygon"])
            if rc != 0:
                failures.append(f"{tag}: run_diepholz.py exit {rc}")
                continue
            rc = run([args.python, "scripts/analyze_timeseries.py",
                      "--aoi", aoi, "--start", start, "--end", end,
                      "--source", "polygon"])
            if rc != 0:
                failures.append(f"{tag}: analyze_timeseries.py exit {rc}")
                continue
            completed.append(tag)

    print("\n" + "=" * 60)
    print(f"Completed: {len(completed)}")
    print(f"Skipped (already on disk): {len(skipped)}")
    print(f"Failed: {len(failures)}")
    if failures:
        print("\nFailures:")
        for f in failures:
            print(f"  - {f}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

---

## `scripts/run_multi_year_spatial.py`

*Per-water-year spatial maps batch runner* — 112 lines

```python
"""Per-water-year spatial maps for all polygon AOIs.

For each (AOI, water year) combination, calls run_spatial_maps.py with the
canonical late-winter static window (Feb-Apr of the next calendar year) and
the canonical summer-to-late-winter change pair (Jun-Aug of the water year
vs. Feb-Apr of the next calendar year). Skips combinations whose output
PNGs are already on disk so reruns are cheap.

Usage:
    python scripts/run_multi_year_spatial.py --project moorwatch
    python scripts/run_multi_year_spatial.py --project moorwatch --years 2024
    python scripts/run_multi_year_spatial.py --project moorwatch --aois muritz rhinluch
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"

DEFAULT_AOIS = ["diepholz", "grosses_moor", "teufelsmoor", "muritz", "rhinluch"]
DEFAULT_YEARS = [2020, 2021, 2022, 2023, 2024]


def windows_for_year(year: int) -> tuple[tuple[str, str], tuple[str, str], tuple[str, str]]:
    """Return (static, early, late) windows for the given water year.

    Static: late winter (Feb-Apr of the year after April YYYY).
    Early: summer (Jun-Aug of YYYY).
    Late:  late winter (Feb-Apr of YYYY+1, identical to static).
    """
    static = (f"{year + 1}-02-01", f"{year + 1}-04-01")
    early = (f"{year}-06-01", f"{year}-08-31")
    late = static
    return static, early, late


def already_complete(aoi: str, year: int) -> bool:
    """Both the static and change PNGs for this (aoi, year) must already exist."""
    static_pat = list(DATA_DIR.glob(
        f"{aoi}_polygon_ndmi_map_{year + 1}-*-*.png"
    ))
    change_pat = list(DATA_DIR.glob(
        f"{aoi}_polygon_ndmi_change_{year}-*-*_to_{year + 1}-*-*.png"
    ))
    return bool(static_pat) and bool(change_pat)


def run(cmd: list[str]) -> int:
    print(f"\n>>> {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=str(REPO_ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", default="moorwatch")
    parser.add_argument("--aois", nargs="+", default=DEFAULT_AOIS)
    parser.add_argument("--years", nargs="+", type=int, default=DEFAULT_YEARS)
    parser.add_argument("--force", action="store_true",
                        help="Re-render even if PNGs already exist")
    parser.add_argument("--python", default=sys.executable)
    args = parser.parse_args()

    completed: list[str] = []
    skipped: list[str] = []
    failures: list[str] = []

    print(f"AOIs:  {args.aois}")
    print(f"Years: {args.years}")
    print(f"Total combinations: {len(args.aois) * len(args.years)}")

    for aoi in args.aois:
        for year in args.years:
            tag = f"{aoi} {year}/{year + 1}"

            if not args.force and already_complete(aoi, year):
                print(f"\n--- {tag} already on disk, skipping ---")
                skipped.append(tag)
                continue

            (s_a, s_b), (e_a, e_b), (l_a, l_b) = windows_for_year(year)
            print(f"\n========== {tag} ==========")
            rc = run([
                args.python, "scripts/run_spatial_maps.py",
                "--aoi", aoi, "--project", args.project,
                "--aoi-source", "polygon",
                "--static-window", s_a, s_b,
                "--early-window", e_a, e_b,
                "--late-window", l_a, l_b,
            ])
            if rc != 0:
                failures.append(f"{tag}: run_spatial_maps.py exit {rc}")
                continue
            completed.append(tag)

    print("\n" + "=" * 60)
    print(f"Completed: {len(completed)}")
    print(f"Skipped (already on disk): {len(skipped)}")
    print(f"Failed: {len(failures)}")
    if failures:
        print("\nFailures:")
        for f in failures:
            print(f"  - {f}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

---

## `scripts/fetch_wdpa_polygons.py`

*Pull authoritative AOI polygons from WDPA* — 262 lines

```python
"""Fetch authoritative protected-area polygons from WDPA via Google Earth Engine.

WDPA (the World Database on Protected Areas, managed by UNEP-WCMC) is hosted
as a public FeatureCollection in Earth Engine at WCMC/WDPA/current/polygons.
For German peatland sites that are Natura 2000-designated (which most are),
WDPA contains the official protected-area boundary as a polygon -- which is
exactly what we need to replace the bounding-box AOIs and remove the
peatland-vs-surrounding-agriculture mixing problem identified in §7.6 of
the report.

Important: WDPA is non-commercial-use only. This is fine for the academic
project; a future commercial version of MoorWatch would need either a WDPA
licence or a different polygon source (e.g., Thünen organic-soils map).

Usage:
    # Recommended: lookup by WDPA ID (most reliable).
    # Diepholzer Moorniederung EU Vogelschutzgebiet V40: WDPA ID 555537426.
    python scripts/fetch_wdpa_polygons.py --project moorwatch \\
        --aoi diepholz --wdpa-id 555537426

    # Multiple sites in one call:
    python scripts/fetch_wdpa_polygons.py --project moorwatch \\
        --aoi diepholz --wdpa-id 555537426 \\
        --aoi muritz   --wdpa-id 9265

    # Fallback: lookup by Natura 2000 site code or by name fragment.
    python scripts/fetch_wdpa_polygons.py --project moorwatch \\
        --aoi diepholz --site-code DE3418401
    python scripts/fetch_wdpa_polygons.py --project moorwatch \\
        --aoi muritz --name "Mueritz"

Output:
    aois/german_peatlands_polygons.geojson   FeatureCollection in same
                                             schema as the bounding-box file
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.aoi import get_aoi_by_id  # noqa: E402

POLYGON_AOI_PATH = REPO_ROOT / "aois" / "german_peatlands_polygons.geojson"


def _load_existing_polygons() -> dict:
    """Load the polygon-AOI file or return an empty FeatureCollection skeleton."""
    if POLYGON_AOI_PATH.exists():
        return json.loads(POLYGON_AOI_PATH.read_text())
    return {
        "type": "FeatureCollection",
        "name": "moorwatch_german_peatlands_polygons_v1",
        "description": (
            "Authoritative peatland AOI polygons sourced from the World Database "
            "on Protected Areas (WDPA, UNEP-WCMC) via Google Earth Engine. "
            "These replace the bounding-box AOIs used in the prototype phase "
            "of the project. Non-commercial use only per WDPA terms."
        ),
        "features": [],
    }


def _fetch_polygon_by_name_and_designation(name: str, designation: str, country: str = "DEU"):
    """Pull a WDPA feature by exact NAME and DESIG_ENG within a country.

    This is the most reliable lookup for the GEE-hosted WDPA dataset, where
    WDPAID and WDPA_PID are unfortunately often null even when the feature
    is otherwise complete. NAME + DESIG_ENG uniquely identifies the right
    polygon when multiple sites share a name (e.g., the same area can have
    a Naturschutzgebiet, an FFH Habitats Directive site, and a Birds
    Directive site, all with similar names but different boundaries).
    """
    import ee
    wdpa = ee.FeatureCollection("WCMC/WDPA/current/polygons")
    matches = wdpa.filter(ee.Filter.eq("ISO3", country)).filter(
        ee.Filter.eq("NAME", name)
    ).filter(
        ee.Filter.eq("DESIG_ENG", designation)
    )
    n = matches.size().getInfo()
    if n == 0:
        return None, n
    return matches.first(), n


def _fetch_polygon_by_wdpa_id(wdpa_id: int):
    """Pull a WDPA feature by its numeric WDPAID -- the most reliable identifier."""
    import ee
    wdpa = ee.FeatureCollection("WCMC/WDPA/current/polygons")
    matches = wdpa.filter(ee.Filter.eq("WDPAID", wdpa_id))
    n = matches.size().getInfo()
    if n == 0:
        return None, n
    return matches.first(), n


def _fetch_polygon_by_site_code(site_code: str):
    """Pull a WDPA feature by Natura 2000 site code (less reliable than WDPAID)."""
    import ee
    wdpa = ee.FeatureCollection("WCMC/WDPA/current/polygons")
    matches = wdpa.filter(
        ee.Filter.Or(
            ee.Filter.eq("ORIG_NAME", site_code),
            ee.Filter.stringContains("WDPA_PID", site_code),
            ee.Filter.eq("NAME", site_code),
        )
    )
    n = matches.size().getInfo()
    if n == 0:
        return None, n
    return matches.first(), n


def _fetch_polygon_by_name(name_fragment: str, country: str = "DEU"):
    """Pull a WDPA feature by NAME fragment within a country."""
    import ee
    wdpa = ee.FeatureCollection("WCMC/WDPA/current/polygons")
    matches = wdpa.filter(ee.Filter.eq("ISO3", country)).filter(
        ee.Filter.stringContains("NAME", name_fragment)
    )
    n = matches.size().getInfo()
    if n == 0:
        return None, 0
    return matches.first(), n


def _ee_feature_to_geojson_feature(ee_feature, aoi_id: str, source_label: str) -> dict:
    """Convert an ee.Feature to a GeoJSON-format dict with our schema."""
    info = ee_feature.getInfo()
    props = info.get("properties", {})
    geom = info.get("geometry", {})
    # Compute area in hectares from the GEE properties if available
    rep_area_km2 = props.get("REP_AREA")
    approx_area_ha = round(rep_area_km2 * 100) if rep_area_km2 else None
    return {
        "type": "Feature",
        "properties": {
            "id": aoi_id,
            "name": props.get("NAME") or props.get("ORIG_NAME"),
            "wdpa_id": props.get("WDPAID"),
            "wdpa_pid": props.get("WDPA_PID"),
            "iso3": props.get("ISO3"),
            "iucn_category": props.get("IUCN_CAT"),
            "designation": props.get("DESIG_ENG") or props.get("DESIG"),
            "approx_area_ha": approx_area_ha,
            "source": source_label,
            "source_dataset": "WCMC/WDPA/current/polygons",
            "license": "WDPA non-commercial use (UNEP-WCMC and IUCN)",
        },
        "geometry": geom,
    }


def _upsert_feature(fc: dict, new_feature: dict) -> None:
    """Replace an existing feature with the same id, or append if not present."""
    new_id = new_feature["properties"]["id"]
    fc["features"] = [f for f in fc["features"] if f["properties"].get("id") != new_id]
    fc["features"].append(new_feature)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", default="moorwatch")
    parser.add_argument("--aoi", action="append", required=True,
                        help="AOI id; can be passed multiple times")
    parser.add_argument("--wdpa-id", action="append", default=[], type=int,
                        help="WDPAID (numeric); only works if WDPA_PID/WDPAID are populated")
    parser.add_argument("--name-desig", action="append", default=[], nargs=2,
                        metavar=("NAME", "DESIGNATION"),
                        help="Exact NAME + exact DESIG_ENG; the most reliable lookup. "
                             "Pass once per --aoi, e.g.: --name-desig 'Diepholzer Moorniederung' "
                             "'Special Protection Area (Birds Directive)'")
    parser.add_argument("--site-code", action="append", default=[],
                        help="Natura 2000 site code (less reliable)")
    parser.add_argument("--name", action="append", default=[],
                        help="WDPA name fragment (least reliable, may match multiple)")
    args = parser.parse_args()

    total_lookups = (len(args.wdpa_id) + len(args.name_desig)
                     + len(args.site_code) + len(args.name))
    if total_lookups != len(args.aoi):
        print("ERROR: total of --wdpa-id, --name-desig, --site-code, --name entries "
              "must equal number of --aoi entries.")
        return 2

    import ee
    ee.Initialize(project=args.project)
    print(f"Initialised GEE project: {args.project}")
    print()

    fc = _load_existing_polygons()

    lookups: list[tuple[str, str, object]] = []
    aois_remaining = list(args.aoi)
    for wid in args.wdpa_id:
        lookups.append((aois_remaining.pop(0), "wdpa_id", wid))
    for nd in args.name_desig:
        lookups.append((aois_remaining.pop(0), "name_desig", tuple(nd)))
    for code in args.site_code:
        lookups.append((aois_remaining.pop(0), "site_code", code))
    for nm in args.name:
        lookups.append((aois_remaining.pop(0), "name", nm))

    written = 0
    for aoi_id, kind, value in lookups:
        print(f"AOI '{aoi_id}': searching WDPA by {kind}={value!r} ...")
        if kind == "wdpa_id":
            feat, n = _fetch_polygon_by_wdpa_id(value)
            source_label = f"WDPA lookup by WDPAID={value}"
        elif kind == "name_desig":
            name_val, desig_val = value
            feat, n = _fetch_polygon_by_name_and_designation(name_val, desig_val)
            source_label = f"WDPA lookup by NAME={name_val!r} + DESIG_ENG={desig_val!r}"
        elif kind == "site_code":
            feat, n = _fetch_polygon_by_site_code(value)
            source_label = f"WDPA lookup by site code {value}"
        else:
            feat, n = _fetch_polygon_by_name(value)
            source_label = f"WDPA lookup by name fragment {value!r}"

        if feat is None:
            print("  No match found in WDPA. Skipping.")
            continue
        if n > 1:
            print(f"  Warning: {n} matches found; using the first.")

        gj = _ee_feature_to_geojson_feature(feat, aoi_id, source_label)
        props = gj["properties"]
        print(f"  Match: {props['name']}  (WDPAID={props['wdpa_id']}, "
              f"~{props['approx_area_ha']} ha, designation={props['designation']!r})")

        try:
            bbox_feat = get_aoi_by_id(aoi_id, prefer="bbox")
            bbox_name = bbox_feat["properties"].get("name", "?")
            print(f"  Bounding-box AOI for sanity check: '{bbox_name}'")
        except KeyError:
            pass

        _upsert_feature(fc, gj)
        written += 1

    if written == 0:
        print()
        print("No features were written. Existing polygon file (if any) left untouched.")
        return 1

    POLYGON_AOI_PATH.parent.mkdir(parents=True, exist_ok=True)
    POLYGON_AOI_PATH.write_text(json.dumps(fc, indent=2))

    print()
    print(f"Wrote {written} feature(s) to {POLYGON_AOI_PATH.relative_to(REPO_ROOT)}")
    print(f"Total features in file: {len(fc['features'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

---

## `scripts/discover_wdpa_candidates.py`

*WDPA candidate listing for new AOIs* — 77 lines

```python
"""Discover WDPA polygon candidates for the four non-Diepholz AOIs.

For each of Großes Moor (Gifhorn), Teufelsmoor, Müritz, and Rhinluch, query
the GEE-hosted WDPA dataset by name fragment, list every candidate match
with its designation and approximate area, and recommend the entry that is
most likely to correspond to the peatland complex. The user can then pass
the chosen NAME + DESIG_ENG pair to fetch_wdpa_polygons.py for actual
ingestion.

Usage:
    python scripts/discover_wdpa_candidates.py --project moorwatch
"""
from __future__ import annotations

import argparse


SEARCHES = [
    ("grosses_moor", ["Grosses Moor", "Großes Moor", "Gifhorn"]),
    ("teufelsmoor", ["Teufelsmoor"]),
    ("muritz", ["Mueritz", "Müritz", "Muritz"]),
    ("rhinluch", ["Rhinluch", "Rhin"]),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", default="moorwatch")
    args = parser.parse_args()

    import ee
    ee.Initialize(project=args.project)
    print(f"Initialised GEE project: {args.project}")
    print()

    wdpa = ee.FeatureCollection("WCMC/WDPA/current/polygons")
    de = wdpa.filter(ee.Filter.eq("ISO3", "DEU"))

    for aoi_id, fragments in SEARCHES:
        print(f"=== AOI '{aoi_id}' ===")
        all_matches: list[dict] = []
        seen_names: set[tuple[str, str]] = set()
        for frag in fragments:
            hits = de.filter(ee.Filter.stringContains("NAME", frag))
            n = hits.size().getInfo()
            if n == 0:
                continue
            print(f"  Fragment {frag!r}: {n} match(es)")
            features = hits.limit(20).getInfo()["features"]
            for f in features:
                p = f["properties"]
                name = p.get("NAME") or "?"
                desig = p.get("DESIG_ENG") or "?"
                key = (name, desig)
                if key in seen_names:
                    continue
                seen_names.add(key)
                rep_area = p.get("REP_AREA")
                area_ha = round(rep_area * 100) if rep_area else None
                all_matches.append({"name": name, "designation": desig, "area_ha": area_ha})

        if not all_matches:
            print("  No matches found in WDPA for any fragment.")
            print()
            continue

        all_matches.sort(key=lambda m: -(m["area_ha"] or 0))
        print(f"  Unique candidates (sorted by area, largest first):")
        for m in all_matches:
            area_str = f"{m['area_ha']:>6d} ha" if m["area_ha"] else "    n/a"
            print(f"    {area_str}  | {m['designation']:50s} | {m['name']}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

---

## `scripts/fetch_scene.py`

*Single-scene transparency demo* — 156 lines

```python
"""Fetch one Sentinel-2 scene and export raw RGB alongside the NDMI map.

This is the transparency demo: it makes the satellite-image-to-analysis
transformation visible. From an authenticated Google Earth Engine session
it picks the least-cloudy Sentinel-2 image of the chosen AOI in the given
window, generates two thumbnails over the AOI bounding box -- a true-colour
RGB and an NDMI moisture map with a wet-to-dry colour ramp -- and writes
both as PNGs. It also prints the underlying acquisition metadata.

The same NDMI formula is computed two ways:
    1. By Earth Engine on its servers, baked into the rendered NDMI tile.
    2. Locally in NumPy after downloading the raw band arrays. Both are
       reported, and they should agree to within rounding -- proving that
       the analysis really is the formula in src/parameters.py applied to
       real Sentinel-2 surface-reflectance pixels.

Usage:
    python scripts/fetch_scene.py --aoi diepholz --project moorwatch \\
        --start 2024-07-01 --end 2024-09-01

Outputs (under data/):
    <aoi>_<scene-date>_RGB.png        true-colour Sentinel-2 thumbnail
    <aoi>_<scene-date>_NDMI.png       derived NDMI map for the same scene
    <aoi>_<scene-date>_metadata.json  acquisition metadata + numerical NDMI
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path
from urllib.request import urlopen

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src import config  # noqa: E402
from src.aoi import get_aoi_by_id  # noqa: E402
from src.parameters import ndmi as ndmi_numpy  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--aoi", default="diepholz")
    parser.add_argument("--project", default="moorwatch")
    parser.add_argument("--start", default="2024-07-01")
    parser.add_argument("--end", default="2024-09-01")
    parser.add_argument("--out-dir", default=str(REPO_ROOT / "data"))
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    import ee
    ee.Initialize(project=args.project)
    print(f"Initialised GEE project: {args.project}")

    feature = get_aoi_by_id(args.aoi)
    geom = ee.Geometry(feature["geometry"])
    bbox = geom.bounds()

    # Find the least-cloudy Sentinel-2 scene in the window.
    s2_collection = (
        ee.ImageCollection(config.GEE_COLLECTIONS["sentinel2_sr"])
        .filterBounds(geom)
        .filterDate(args.start, args.end)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
        .sort("CLOUDY_PIXEL_PERCENTAGE")
    )
    n_scenes = s2_collection.size().getInfo()
    if n_scenes == 0:
        print("No scenes found below 20% cloud cover. Widen the window or relax filter.")
        return 1
    scene = ee.Image(s2_collection.first())
    scene_date = scene.date().format("YYYY-MM-dd").getInfo()
    cloud_pct = scene.get("CLOUDY_PIXEL_PERCENTAGE").getInfo()
    scene_id = scene.get("system:index").getInfo()
    print(f"Selected scene: {scene_id}  ({scene_date}, {cloud_pct:.1f}% cloud)")

    # ---- RGB true-colour thumbnail (Earth Engine renders, we just download)
    rgb_url = scene.getThumbURL({
        "bands": ["B4", "B3", "B2"],
        "min": 0,
        "max": 3000,
        "region": bbox,
        "dimensions": 768,
        "format": "png",
    })
    rgb_bytes = urlopen(rgb_url).read()
    rgb_path = out_dir / f"{args.aoi}_{scene_date}_RGB.png"
    rgb_path.write_bytes(rgb_bytes)

    # ---- NDMI map computed server-side, rendered as a thumbnail
    ndmi_image = scene.normalizedDifference(["B8", "B11"]).rename("NDMI")
    ndmi_url = ndmi_image.getThumbURL({
        "min": -0.3,
        "max": 0.5,
        "palette": ["#7f3b08", "#e08214", "#fdb863", "#f7f7f7",
                    "#b2abd2", "#8073ac", "#542788"],
        "region": bbox,
        "dimensions": 768,
        "format": "png",
    })
    ndmi_bytes = urlopen(ndmi_url).read()
    ndmi_path = out_dir / f"{args.aoi}_{scene_date}_NDMI.png"
    ndmi_path.write_bytes(ndmi_bytes)

    # ---- Cross-check: download raw NIR & SWIR1 bands, compute NDMI in NumPy.
    sample = scene.select(["B8", "B11"]).reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=geom,
        scale=20,
        maxPixels=1e9,
    ).getInfo()
    nir = sample.get("B8")
    swir1 = sample.get("B11")
    ndmi_local = float(ndmi_numpy(np.array([nir]), np.array([swir1]))[0])

    ndmi_server = ndmi_image.reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=geom,
        scale=20,
        maxPixels=1e9,
    ).get("NDMI").getInfo()

    metadata = {
        "aoi": args.aoi,
        "scene_id": scene_id,
        "scene_date": scene_date,
        "cloud_pct_scene": cloud_pct,
        "ndmi_aoi_mean_server_side": round(ndmi_server, 4),
        "ndmi_aoi_mean_local_numpy": round(ndmi_local, 4),
        "raw_band_means": {"B8_NIR": nir, "B11_SWIR1": swir1},
        "rgb_png": rgb_path.name,
        "ndmi_png": ndmi_path.name,
    }
    meta_path = out_dir / f"{args.aoi}_{scene_date}_metadata.json"
    meta_path.write_text(json.dumps(metadata, indent=2))

    print()
    print(f"RGB image:    {rgb_path.name}")
    print(f"NDMI map:     {ndmi_path.name}")
    print(f"Metadata:     {meta_path.name}")
    print()
    print(f"NDMI (Earth Engine, server-side): {ndmi_server:+.4f}")
    print(f"NDMI (local NumPy from raw NIR/SWIR1): {ndmi_local:+.4f}")
    print("These should agree -- they prove the formula in src/parameters.py")
    print("is what is being applied to the real Sentinel-2 pixels.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

---

## `dashboard/__init__.py`

*Dashboard package marker* — 1 lines

```python
"""MoorWatch interactive dashboard (Streamlit)."""
```

---

## `dashboard/data_loader.py`

*Dashboard data discovery + live render helpers* — 311 lines

```python
"""MoorWatch dashboard — data discovery helpers.

The dashboard reads pre-generated CSVs and PNGs from the data/ directory
rather than calling Earth Engine live. This module provides the discovery
layer: given an AOI and optional date window, find what is already on disk
and report it back to the Streamlit app so it can render or fall back
gracefully.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"


@dataclass
class AOIData:
    """What is on disk for one AOI."""
    aoi_id: str
    aoi_name: str
    source: str             # 'bbox' or 'polygon'
    start: str
    end: str
    s2_csv: Path | None
    s1_csv: Path | None
    precip_csv: Path | None
    lst_csv: Path | None
    dashboard_png: Path | None
    static_map_png: Path | None
    change_map_png: Path | None

    @property
    def has_full_timeseries(self) -> bool:
        return all([self.s2_csv, self.s1_csv, self.dashboard_png])

    @property
    def has_spatial(self) -> bool:
        return self.static_map_png is not None and self.change_map_png is not None


# Display names for the AOIs (matches what the analysis pipeline uses internally).
AOI_DISPLAY = {
    "diepholz": "Diepholzer Moorniederung",
    "grosses_moor": "Großes Moor bei Gifhorn",
    "teufelsmoor": "Teufelsmoor",
    "muritz": "Müritz-Nationalpark",
    "rhinluch": "U. Rhinluch / Dreetzer See",
}

# Short summary tags for the cross-site comparison tab.
AOI_REGIME = {
    "diepholz": "Raised bog complex (active LIFE rewetting)",
    "grosses_moor": "Raised bog (partial rewetting, NABU restoration)",
    "teufelsmoor": "Fen-bog mosaic (protected core)",
    "muritz": "Near-natural reference (National Park)",
    "rhinluch": "Drained agricultural fen",
}


def _candidate_path(parts: list[str]) -> Path | None:
    p = DATA_DIR / "_".join(parts)
    return p if p.exists() else None


def _find_static_map(aoi_id: str, source: str, water_year: int | None = None) -> Path | None:
    """Find a static NDMI map for the AOI.

    If water_year is given, prefer a map whose scene date falls in YYYY+1
    (the late-winter window for that water year). If none matches the year,
    fall back to the most recent map on disk.
    """
    suffix = "polygon_" if source == "polygon" else ""
    pattern = re.compile(rf"^{re.escape(aoi_id)}_{suffix}ndmi_map_(\d{{4}}-\d{{2}}-\d{{2}})\.png$")
    candidates = []
    for p in DATA_DIR.glob(f"{aoi_id}_*ndmi_map_*.png"):
        m = pattern.match(p.name)
        if m:
            candidates.append((m.group(1), p))
    if not candidates:
        return None

    if water_year is not None:
        late_year = str(water_year + 1)
        in_year = [c for c in candidates if c[0].startswith(late_year)]
        if in_year:
            in_year.sort(key=lambda x: x[0], reverse=True)
            return in_year[0][1]
        return None  # explicit year requested but no match → don't substitute

    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


def _find_change_map(aoi_id: str, source: str, water_year: int | None = None) -> Path | None:
    """Find a change map for the AOI.

    If water_year is given, prefer a map whose late-date falls in YYYY+1.
    Filename pattern is `<aoi>_polygon_ndmi_change_<early>_to_<late>.png`.
    """
    suffix = "polygon_" if source == "polygon" else ""
    pattern = re.compile(
        rf"^{re.escape(aoi_id)}_{suffix}ndmi_change_(\d{{4}}-\d{{2}}-\d{{2}})_to_(\d{{4}}-\d{{2}}-\d{{2}})\.png$"
    )
    candidates = []
    for p in DATA_DIR.glob(f"{aoi_id}_{suffix}ndmi_change_*.png"):
        m = pattern.match(p.name)
        if m:
            candidates.append((m.group(1), m.group(2), p))
    if not candidates:
        return None

    if water_year is not None:
        late_year = str(water_year + 1)
        in_year = [c for c in candidates if c[1].startswith(late_year)]
        if in_year:
            in_year.sort(key=lambda x: x[1], reverse=True)
            return in_year[0][2]
        return None

    candidates.sort(key=lambda x: x[1], reverse=True)
    return candidates[0][2]


def discover_aoi_data(
    aoi_id: str,
    start: str = "2024-04-01",
    end: str = "2025-04-01",
    source: str = "polygon",
) -> AOIData:
    """Inspect data/ and return what is available for this AOI/window/source.

    Spatial-map discovery is water-year-aware: the start date's year is used
    to look up the matching late-winter static map (in YYYY+1) and the
    matching summer-to-winter change map (early in YYYY, late in YYYY+1).
    """
    suffix = "_polygon" if source == "polygon" else ""
    stem = f"{aoi_id}_{start}_{end}{suffix}"
    # The water year is the year of the `start` date.
    try:
        water_year = int(start.split("-")[0])
    except (ValueError, IndexError):
        water_year = None
    return AOIData(
        aoi_id=aoi_id,
        aoi_name=AOI_DISPLAY.get(aoi_id, aoi_id),
        source=source,
        start=start,
        end=end,
        s2_csv=_candidate_path([stem + "_s2.csv"]),
        s1_csv=_candidate_path([stem + "_s1.csv"]),
        precip_csv=_candidate_path([stem + "_precip.csv"]),
        lst_csv=_candidate_path([stem + "_lst.csv"]),
        dashboard_png=_candidate_path([stem + "_dashboard.png"]),
        static_map_png=_find_static_map(aoi_id, source, water_year=water_year),
        change_map_png=_find_change_map(aoi_id, source, water_year=water_year),
    )


def list_available_aois() -> list[str]:
    """Return the AOI IDs that have at least a dashboard figure on disk."""
    seen: set[str] = set()
    for p in DATA_DIR.glob("*_dashboard.png"):
        # Filename is <aoi>_<start>_<end>[_polygon|_SYNTHETIC]_dashboard.png
        parts = p.stem.split("_")
        # The aoi id is everything before the first part that looks like a YYYY-MM-DD
        for i, token in enumerate(parts):
            if re.match(r"^\d{4}-\d{2}-\d{2}$", token):
                aoi_id = "_".join(parts[:i])
                if aoi_id in AOI_DISPLAY:
                    seen.add(aoi_id)
                break
    return sorted(seen, key=list(AOI_DISPLAY.keys()).index)


def list_available_years(aoi_id: str, source: str = "polygon") -> list[int]:
    """Return the list of water-year start-years for which this AOI has data.

    A 'water year' starting in April YYYY runs from YYYY-04-01 to YYYY+1-04-01.
    The dashboard figure is the marker we look for, since it implies the
    underlying CSVs were produced.
    """
    suffix = "_polygon" if source == "polygon" else ""
    pattern = re.compile(
        rf"^{re.escape(aoi_id)}_(\d{{4}})-04-01_(\d{{4}})-04-01{suffix}_dashboard\.png$"
    )
    years: set[int] = set()
    for p in DATA_DIR.glob(f"{aoi_id}_*-04-01_*-04-01*_dashboard.png"):
        m = pattern.match(p.name)
        if m and int(m.group(2)) == int(m.group(1)) + 1:
            years.add(int(m.group(1)))
    return sorted(years)


def collect_multi_year_records(
    aoi_id: str,
    years: list[int],
    csv_kind: str,                    # 's2', 's1', 'precip', 'lst'
    source: str = "polygon",
):
    """Concatenate one CSV kind across several water years for the same AOI.

    Returns a single DataFrame with all records, plus an additional
    'water_year' column for grouping. Missing years are silently skipped;
    the caller can check the returned years via the unique values in the
    water_year column.
    """
    import pandas as pd

    suffix = "_polygon" if source == "polygon" else ""
    frames = []
    for year in years:
        start = f"{year}-04-01"
        end = f"{year + 1}-04-01"
        stem = f"{aoi_id}_{start}_{end}{suffix}"
        csv_path = DATA_DIR / f"{stem}_{csv_kind}.csv"
        if not csv_path.exists():
            continue
        df = pd.read_csv(csv_path, parse_dates=["date"])
        df["water_year"] = year
        frames.append(df)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True).sort_values("date").reset_index(drop=True)


def find_static_map_for_window(
    aoi_id: str, window_start: str, window_end: str, source: str = "polygon",
) -> Path | None:
    """Find a static map whose scene date falls within the given window.

    Used by the dashboard's custom-window picker to recognise an existing
    rendered map for the requested window before deciding to call GEE again.
    """
    import re
    suffix = "polygon_" if source == "polygon" else ""
    pattern = re.compile(
        rf"^{re.escape(aoi_id)}_{suffix}ndmi_map_(\d{{4}}-\d{{2}}-\d{{2}})\.png$"
    )
    for p in DATA_DIR.glob(f"{aoi_id}_*ndmi_map_*.png"):
        m = pattern.match(p.name)
        if m and window_start <= m.group(1) <= window_end:
            return p
    return None


def find_change_map_for_windows(
    aoi_id: str,
    early_start: str, early_end: str,
    late_start: str, late_end: str,
    source: str = "polygon",
) -> Path | None:
    """Find a change map whose early and late dates both fall in the given windows."""
    import re
    suffix = "polygon_" if source == "polygon" else ""
    pattern = re.compile(
        rf"^{re.escape(aoi_id)}_{suffix}ndmi_change_(\d{{4}}-\d{{2}}-\d{{2}})_to_(\d{{4}}-\d{{2}}-\d{{2}})\.png$"
    )
    for p in DATA_DIR.glob(f"{aoi_id}_{suffix}ndmi_change_*.png"):
        m = pattern.match(p.name)
        if m and early_start <= m.group(1) <= early_end and late_start <= m.group(2) <= late_end:
            return p
    return None


def render_spatial_maps(
    aoi_id: str,
    static_window: tuple[str, str],
    early_window: tuple[str, str],
    late_window: tuple[str, str],
    *,
    project: str = "moorwatch",
    source: str = "polygon",
    timeout: int = 240,
) -> tuple[bool, str]:
    """Shell out to scripts/run_spatial_maps.py to render maps for custom windows.

    Returns (success, message). On success, the new PNGs are on disk and can
    be retrieved by find_static_map_for_window / find_change_map_for_windows.
    On failure, message contains stderr/stdout for the user to act on.
    """
    import subprocess
    import sys

    cmd = [
        sys.executable, "scripts/run_spatial_maps.py",
        "--aoi", aoi_id,
        "--project", project,
        "--aoi-source", source,
        "--static-window", static_window[0], static_window[1],
        "--early-window", early_window[0], early_window[1],
        "--late-window", late_window[0], late_window[1],
    ]
    try:
        proc = subprocess.run(
            cmd, cwd=str(REPO_ROOT),
            capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, f"GEE render timed out after {timeout}s. Try a wider date window or fewer years of cloud cover."
    except FileNotFoundError as e:
        return False, f"Could not invoke render script: {e}"

    if proc.returncode != 0:
        # Surface a useful slice of the script's output rather than burying it.
        tail_stdout = "\n".join(proc.stdout.strip().splitlines()[-20:])
        tail_stderr = "\n".join(proc.stderr.strip().splitlines()[-20:])
        return False, f"Render script exited {proc.returncode}.\n\nSTDOUT (last 20 lines):\n{tail_stdout}\n\nSTDERR (last 20 lines):\n{tail_stderr}"
    return True, proc.stdout.strip()
```

---

## `dashboard/historical.py`

*Multi-year historical envelope computation* — 103 lines

```python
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
```

---

## `dashboard/app.py`

*Streamlit interactive dashboard (4 tabs)* — 601 lines

```python
"""MoorWatch — interactive dashboard.

Run locally with:

    streamlit run dashboard/app.py

The dashboard reads pre-generated CSVs and PNGs from the data/ directory.
To populate or refresh data for an AOI, run the analysis pipeline first;
see scripts/run_diepholz.py for a single-year pull or scripts/run_multi_year.py
for the historical batch (2020-2024).

Dashboard structure:
    Sidebar          AOI selector, year selector, source toggle
    Tab 1 — Overview         Headline metrics + the year's hydration figure
    Tab 2 — Historical       Multi-year envelope and current-year comparison
    Tab 3 — Spatial          Static and change NDMI maps for the year
    Tab 4 — Cross-site       All five AOIs at once
"""
from __future__ import annotations

import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from dashboard.data_loader import (  # noqa: E402
    AOI_DISPLAY,
    AOI_REGIME,
    collect_multi_year_records,
    discover_aoi_data,
    list_available_aois,
    list_available_years,
)
from dashboard.historical import (  # noqa: E402
    classify_position,
    compute_envelope,
    monthly_means,
)


# ---------------------------------------------------------------------------
# Page configuration & global styling
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="MoorWatch — Peatland Hydration Monitor",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1400px; }
    h1 { font-weight: 600; letter-spacing: -0.02em; margin-bottom: 0.25rem; }
    h2 { margin-top: 1.5rem; font-weight: 500; }
    h3 { font-weight: 500; color: #2c5530; }
    [data-testid="stMetricValue"] { font-size: 1.75rem; font-weight: 600; color: #2c5530; }
    [data-testid="stMetricLabel"] { font-size: 0.85rem; color: #666; }
    .stTabs [data-baseweb="tab-list"] { gap: 8px; }
    .stTabs [data-baseweb="tab"] { padding: 10px 18px; font-size: 0.95rem; }
    .stTabs [aria-selected="true"] { color: #2c5530; }
    .regime-badge {
        display: inline-block; padding: 4px 12px; border-radius: 12px;
        background: #e8f0e8; color: #2c5530; font-size: 0.85rem; font-weight: 500;
        margin-bottom: 0.5rem;
    }
    .stSidebar .stRadio label, .stSidebar .stSelectbox label { font-weight: 500; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

st.sidebar.markdown("# 🌿 MoorWatch")
st.sidebar.caption("Satellite-based peatland hydration monitoring")
st.sidebar.divider()

available_aois = list_available_aois()
if not available_aois:
    st.error(
        "No analysis data found in `data/`. Run the analysis pipeline first; "
        "see the dashboard module docstring or the project README for instructions."
    )
    st.stop()

aoi_id = st.sidebar.selectbox(
    "Area of Interest",
    options=available_aois,
    format_func=lambda k: AOI_DISPLAY.get(k, k),
)

source = st.sidebar.radio(
    "AOI source",
    options=["polygon", "bbox"],
    index=0,
    help="Polygon = WDPA-authoritative protected-area boundary (recommended). "
         "Bbox = prototype bounding-box approximation, kept for the §7.8 comparison.",
)

available_years = list_available_years(aoi_id, source=source)
if not available_years:
    st.sidebar.warning(f"No data on disk for {aoi_id} ({source}).")
    selected_year = None
else:
    selected_year = st.sidebar.selectbox(
        "Water year (April → April)",
        options=list(reversed(available_years)),
        index=0,
        format_func=lambda y: f"{y} → {y + 1}",
    )

st.sidebar.divider()
st.sidebar.caption(
    "Data is read from pre-generated outputs in `data/`. Use "
    "`scripts/run_multi_year.py` to populate historical years."
)


# ---------------------------------------------------------------------------
# Header — hero block
# ---------------------------------------------------------------------------

regime = AOI_REGIME.get(aoi_id, "")
header_left, header_right = st.columns([3, 1])
with header_left:
    st.markdown(f"# {AOI_DISPLAY.get(aoi_id, aoi_id)}")
    st.markdown(
        f'<div class="regime-badge">{regime}</div>',
        unsafe_allow_html=True,
    )
with header_right:
    if selected_year:
        st.markdown(f"### {selected_year} → {selected_year + 1}")
        st.caption(f"AOI source: **{source}**")


if selected_year is None:
    st.info("Select a year from the sidebar once data is available.")
    st.stop()

start_str = f"{selected_year}-04-01"
end_str = f"{selected_year + 1}-04-01"
data = discover_aoi_data(aoi_id, start=start_str, end=end_str, source=source)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

@st.cache_data
def load_csv(path_str: str) -> pd.DataFrame:
    return pd.read_csv(path_str, parse_dates=["date"]).sort_values("date").reset_index(drop=True)


def render_metrics(data) -> None:
    """Render the headline metrics row. Falls back to dashes only when CSV truly missing."""
    cols = st.columns(4)

    s1_n, s1_baseline = "—", "—"
    if data.s1_csv:
        try:
            s1 = load_csv(str(data.s1_csv))
            s1_n = f"{len(s1)}"
            if "VH_dB" in s1.columns and len(s1):
                s1_baseline = f"{s1['VH_dB'].mean():.2f} dB"
        except Exception:
            pass

    s2_n = "—"
    if data.s2_csv:
        try:
            s2 = load_csv(str(data.s2_csv))
            s2_n = f"{len(s2)}"
        except Exception:
            pass

    precip_total = "—"
    if data.precip_csv:
        try:
            precip = load_csv(str(data.precip_csv))
            if "precip_mm" in precip.columns:
                precip_total = f"{precip['precip_mm'].sum():.0f} mm"
        except Exception:
            pass

    cols[0].metric("Sentinel-1 acquisitions", s1_n)
    cols[1].metric("VH baseline", s1_baseline)
    cols[2].metric("Sentinel-2 acquisitions", s2_n)
    cols[3].metric("Annual precipitation", precip_total)


# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------

tab_overview, tab_history, tab_spatial, tab_crosssite = st.tabs(
    ["⏱ Overview", "📊 Historical envelope", "🗺 Spatial", "🔀 Cross-site"]
)


# === TAB 1: Overview =========================================================

with tab_overview:
    render_metrics(data)
    st.divider()

    if data.dashboard_png is None:
        st.warning(
            f"No figure on disk for **{AOI_DISPLAY[aoi_id]}** "
            f"({source}, water year {selected_year}). "
            "Run the analysis pipeline against this AOI/year first:\n\n"
            f"`python scripts/run_diepholz.py --aoi {aoi_id} "
            f"--start {start_str} --end {end_str} --aoi-source {source}`"
        )
    else:
        st.image(
            str(data.dashboard_png),
            caption=(
                f"Hydration time-series figure for water year {selected_year}/{selected_year + 1}. "
                "Top to bottom: Sentinel-2 indices, Sentinel-1 VH, composite hydration score "
                "(traffic-light bands), CHIRPS precipitation, Landsat LST."
            ),
            width="stretch",
        )

    if data.s2_csv:
        with st.expander("Show monthly NDMI / NDVI summary"):
            s2 = load_csv(str(data.s2_csv))
            s2["month"] = s2["date"].dt.to_period("M").astype(str)
            cols_to_summarise = [c for c in ["NDMI", "NDWI", "NDVI"] if c in s2.columns]
            if cols_to_summarise:
                monthly_s2 = s2.groupby("month")[cols_to_summarise].mean().round(3)
                st.dataframe(monthly_s2, width="stretch")


# === TAB 2: Historical envelope ==============================================

with tab_history:
    st.markdown("### Compare this water year against historical normal")
    st.caption(
        "The shaded band is the 10th–90th percentile range of past years' monthly values; "
        "the dark line is the median. Coloured dots show this year's monthly values, classified "
        "by where they fall relative to that envelope. **This is a backward-looking summary, "
        "not a forecast** — see report §7.12 for the methodological framing."
    )

    available_for_envelope = list_available_years(aoi_id, source=source)
    historical_years = [y for y in available_for_envelope if y != selected_year]

    if len(historical_years) < 2:
        st.warning(
            f"Historical envelope needs at least 2 past water years for this AOI. "
            f"Currently {len(historical_years)} on disk: {historical_years}. "
            "Run `scripts/run_multi_year.py` to populate 2020-2024."
        )
    else:
        s2_history = collect_multi_year_records(aoi_id, historical_years, "s2", source=source)
        s2_current = collect_multi_year_records(aoi_id, [selected_year], "s2", source=source)

        if s2_history.empty or s2_current.empty:
            st.warning("Underlying Sentinel-2 CSVs not available for some of the requested years.")
        else:
            metric_col = st.radio(
                "Metric",
                options=["NDMI", "NDVI", "NDWI"],
                horizontal=True,
                index=0,
                help="NDMI is the most direct moisture index for vegetated peatland.",
            )

            historical_monthly = monthly_means(s2_history, metric_col)
            current_monthly = monthly_means(s2_current, metric_col)
            envelope = compute_envelope(historical_monthly, metric_col)

            envelope_df = pd.DataFrame({
                "calendar_month": envelope.month,
                "low": envelope.low.values,
                "median": envelope.median.values,
                "high": envelope.high.values,
                "n_years": envelope.n_years.values,
            })

            current_points = current_monthly.rename(columns={metric_col: "value"}).copy()
            current_points = current_points.merge(
                envelope_df[["calendar_month", "low", "high"]],
                on="calendar_month",
                how="left",
            )
            current_points["status"] = current_points.apply(
                lambda r: classify_position(r["value"], r["low"], r["high"]),
                axis=1,
            )

            month_order = list(range(4, 13)) + list(range(1, 4))
            month_labels = {
                1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
                7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec",
            }
            envelope_df["month_label"] = envelope_df["calendar_month"].map(month_labels)
            current_points["month_label"] = current_points["calendar_month"].map(month_labels)

            sort_order = [month_labels[m] for m in month_order]

            base = alt.Chart(envelope_df).encode(
                x=alt.X("month_label:N", sort=sort_order, title="Calendar month"),
            )
            band = base.mark_area(opacity=0.25, color="#5b8a72").encode(
                y=alt.Y("low:Q", title=metric_col, scale=alt.Scale(zero=False)),
                y2="high:Q",
            )
            median_line = base.mark_line(color="#2c5530", strokeWidth=2).encode(
                y="median:Q",
            )
            status_color = alt.Scale(
                domain=["below", "inside", "above", "unknown"],
                range=["#c0392b", "#2c5530", "#2980b9", "#888888"],
            )
            current_chart = alt.Chart(current_points).mark_circle(
                size=180, stroke="white", strokeWidth=1.5,
            ).encode(
                x=alt.X("month_label:N", sort=sort_order),
                y=alt.Y("value:Q"),
                color=alt.Color(
                    "status:N",
                    scale=status_color,
                    legend=alt.Legend(title="Position vs. envelope"),
                ),
                tooltip=[
                    alt.Tooltip("month_label:N", title="Month"),
                    alt.Tooltip("value:Q", title=metric_col, format=".3f"),
                    alt.Tooltip("low:Q", title="10th pct", format=".3f"),
                    alt.Tooltip("high:Q", title="90th pct", format=".3f"),
                    alt.Tooltip("status:N", title="Status"),
                ],
            )

            chart = (band + median_line + current_chart).properties(
                height=380,
                title=alt.TitleParams(
                    text=f"{metric_col}: water year {selected_year}/{selected_year + 1} vs. envelope of {historical_years}",
                    fontSize=14, fontWeight="normal",
                ),
            )
            st.altair_chart(chart, width="stretch")

            col_left, col_right = st.columns(2)
            with col_left:
                st.markdown("**Envelope coverage**")
                coverage_df = envelope_df[["month_label", "n_years"]].rename(
                    columns={"month_label": "Month", "n_years": "Past years"}
                )
                st.dataframe(coverage_df, hide_index=True, width="stretch")
            with col_right:
                st.markdown("**This year, by status**")
                status_counts = current_points["status"].value_counts()
                friendly = {
                    "below": "Below 10th percentile (drier than normal)",
                    "above": "Above 90th percentile (wetter than normal)",
                    "inside": "Inside historical envelope",
                    "unknown": "No envelope data for that month",
                }
                rows = [
                    {"Status": friendly.get(k, k), "Months": int(v)}
                    for k, v in status_counts.items()
                ]
                if rows:
                    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


# === TAB 3: Spatial ==========================================================

with tab_spatial:
    st.markdown(
        "**Static map** (left): per-pixel NDMI for the cleanest scene in late winter. "
        "Brown = dry, blue = wet, deepest blues = open water. "
        "**Change map** (right): NDMI(late) − NDMI(early). "
        "Red = drier in late winter than in summer, blue = wetter."
    )

    st.markdown(f"#### Default view — water year {selected_year}/{selected_year + 1}")
    st.caption(
        "Static window: February–April of the following calendar year (late-winter peatland drying). "
        "Change pair: June–August of the water year vs. February–April of the following calendar year."
    )

    if not data.has_spatial:
        st.warning(
            f"No pre-rendered spatial maps for **{AOI_DISPLAY[aoi_id]}** "
            f"({source}, water year {selected_year}). "
            "Run `scripts/run_multi_year_spatial.py` to populate per-year maps for all AOIs."
        )
    else:
        col_static, col_change = st.columns(2)
        with col_static:
            st.markdown("##### Late-winter moisture (static)")
            st.image(str(data.static_map_png), width="stretch")
        with col_change:
            st.markdown("##### Summer → late-winter change")
            st.image(str(data.change_map_png), width="stretch")

    st.caption(
        "Maps are clipped to the AOI's bounding-box envelope; the time-series numbers in the "
        "Overview tab are correctly polygon-masked. See report §7.7."
    )

    st.divider()

    # ----- Custom-window picker with live GEE shell-out --------------------
    from datetime import date as _date  # local import to avoid top-of-file noise

    from dashboard.data_loader import (  # noqa: E402
        find_change_map_for_windows,
        find_static_map_for_window,
        render_spatial_maps,
    )

    with st.expander("🔧 Custom window: render maps for a specific period", expanded=False):
        st.caption(
            "Pick any static-map window (one cleanest scene in that range will be rendered) "
            "and an early-vs-late pair for the change map. Earth Engine renders on demand; "
            "expect 30–60 s. Already-rendered windows are loaded from disk instantly."
        )

        custom_left, custom_right = st.columns(2)
        with custom_left:
            st.markdown("**Static map window**")
            static_a = st.date_input(
                "Static window start",
                value=_date(selected_year + 1, 2, 1),
                min_value=_date(2017, 1, 1),
                max_value=_date.today(),
                key="custom_static_start",
            )
            static_b = st.date_input(
                "Static window end",
                value=_date(selected_year + 1, 4, 1),
                min_value=_date(2017, 1, 1),
                max_value=_date.today(),
                key="custom_static_end",
            )
        with custom_right:
            st.markdown("**Change map windows**")
            early_a = st.date_input(
                "Early window start",
                value=_date(selected_year, 6, 1),
                min_value=_date(2017, 1, 1),
                max_value=_date.today(),
                key="custom_early_start",
            )
            early_b = st.date_input(
                "Early window end",
                value=_date(selected_year, 8, 31),
                min_value=_date(2017, 1, 1),
                max_value=_date.today(),
                key="custom_early_end",
            )
            st.caption("Late window matches the static window above.")

        custom_button = st.button("Render maps for these windows", type="primary")

        if custom_button:
            # Validate windows
            if static_a >= static_b:
                st.error("Static window end must be after start.")
            elif early_a >= early_b:
                st.error("Early window end must be after start.")
            else:
                static_w = (static_a.isoformat(), static_b.isoformat())
                early_w = (early_a.isoformat(), early_b.isoformat())
                late_w = static_w

                # First check: are matching maps already on disk?
                cached_static = find_static_map_for_window(aoi_id, *static_w, source=source)
                cached_change = find_change_map_for_windows(
                    aoi_id, *early_w, *late_w, source=source,
                )

                if cached_static and cached_change:
                    st.success("Maps for these windows already exist on disk; loading.")
                    custom_static_path = cached_static
                    custom_change_path = cached_change
                else:
                    with st.spinner("Rendering on Earth Engine (30–60 s)…"):
                        ok, msg = render_spatial_maps(
                            aoi_id, static_w, early_w, late_w, source=source,
                        )
                    if not ok:
                        st.error("Render failed.")
                        st.code(msg)
                        custom_static_path = None
                        custom_change_path = None
                    else:
                        st.success("Render complete.")
                        custom_static_path = find_static_map_for_window(
                            aoi_id, *static_w, source=source,
                        )
                        custom_change_path = find_change_map_for_windows(
                            aoi_id, *early_w, *late_w, source=source,
                        )

                if custom_static_path and custom_change_path:
                    st.markdown("##### Custom-window result")
                    cc1, cc2 = st.columns(2)
                    with cc1:
                        st.markdown(
                            f"**Static** — window: "
                            f"{static_w[0]} to {static_w[1]}"
                        )
                        st.image(str(custom_static_path), width="stretch")
                    with cc2:
                        st.markdown(
                            f"**Change** — early: {early_w[0]}…{early_w[1]}, "
                            f"late: {late_w[0]}…{late_w[1]}"
                        )
                        st.image(str(custom_change_path), width="stretch")


# === TAB 4: Cross-site =======================================================

with tab_crosssite:
    st.markdown("### All five AOIs side-by-side")
    st.caption(
        "Compares the protected near-natural Müritz reference against the four sites under "
        "varying degrees of agricultural and rewetting stress. See report §7.10–§7.11 for the "
        "value-proposition argument: the protected reference site weathers regional drought "
        "fundamentally differently than drained or partially-rewetted sites."
    )
    st.divider()

    rows = []
    for aid in available_aois:
        d = discover_aoi_data(aid, start=start_str, end=end_str, source=source)
        s1 = load_csv(str(d.s1_csv)) if d.s1_csv else None
        s2 = load_csv(str(d.s2_csv)) if d.s2_csv else None
        precip = load_csv(str(d.precip_csv)) if d.precip_csv else None
        rows.append({
            "AOI": d.aoi_name,
            "Regime": AOI_REGIME.get(aid, ""),
            "S2 obs": len(s2) if s2 is not None else "—",
            "VH baseline (dB)": (
                round(s1["VH_dB"].mean(), 2) if s1 is not None and "VH_dB" in s1.columns else "—"
            ),
            "Annual precip (mm)": (
                int(precip["precip_mm"].sum())
                if precip is not None and "precip_mm" in precip.columns else "—"
            ),
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    st.markdown(f"##### Time-series figures, water year {selected_year}/{selected_year + 1}")
    cs_aois = available_aois
    for i in range(0, len(cs_aois), 2):
        cols = st.columns(2)
        for col, aid in zip(cols, cs_aois[i:i + 2]):
            d = discover_aoi_data(aid, start=start_str, end=end_str, source=source)
            with col:
                st.markdown(f"**{d.aoi_name}**  \n*{AOI_REGIME.get(aid, '')}*")
                if d.dashboard_png is not None:
                    st.image(str(d.dashboard_png), width="stretch")
                else:
                    st.info(f"No dashboard for {aid} on disk for this year.")

    st.markdown("##### Spatial change maps — visual contrast")
    st.caption(
        "Müritz's overwhelmingly blue-dominated change map versus the predominantly red maps of "
        "the other four sites is the project's strongest single visual argument."
    )
    for i in range(0, len(cs_aois), 2):
        cols = st.columns(2)
        for col, aid in zip(cols, cs_aois[i:i + 2]):
            d = discover_aoi_data(aid, start=start_str, end=end_str, source=source)
            with col:
                st.markdown(f"**{d.aoi_name}** — change map")
                if d.change_map_png is not None:
                    st.image(str(d.change_map_png), width="stretch")
                else:
                    st.info(f"No change map for {aid} on disk.")


# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------

st.divider()
st.caption(
    "MoorWatch · DTU 38302 · Patrick Reisacher (s253300) · "
    "Data: ESA Copernicus (Sentinel-1, Sentinel-2), USGS Landsat 8/9, "
    "UCSB CHIRPS v3 precipitation, UNEP-WCMC WDPA polygons. "
    "Pipeline runs free of charge on Google Earth Engine."
)
```

---

## `tests/test_parameters.py`

*Unit tests for analytical parameter functions* — 201 lines

```python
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
```

---

