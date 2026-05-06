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
