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
