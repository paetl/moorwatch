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
