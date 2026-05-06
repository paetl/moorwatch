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
