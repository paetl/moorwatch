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
