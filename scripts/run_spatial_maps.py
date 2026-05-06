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
