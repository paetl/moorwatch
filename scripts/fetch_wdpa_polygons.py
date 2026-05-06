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
