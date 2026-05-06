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
