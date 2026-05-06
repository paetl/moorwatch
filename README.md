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
