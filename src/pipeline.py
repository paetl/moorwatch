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
