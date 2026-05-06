"""Per-water-year spatial maps for all polygon AOIs.

For each (AOI, water year) combination, calls run_spatial_maps.py with the
canonical late-winter static window (Feb-Apr of the next calendar year) and
the canonical summer-to-late-winter change pair (Jun-Aug of the water year
vs. Feb-Apr of the next calendar year). Skips combinations whose output
PNGs are already on disk so reruns are cheap.

Usage:
    python scripts/run_multi_year_spatial.py --project moorwatch
    python scripts/run_multi_year_spatial.py --project moorwatch --years 2024
    python scripts/run_multi_year_spatial.py --project moorwatch --aois muritz rhinluch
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


def windows_for_year(year: int) -> tuple[tuple[str, str], tuple[str, str], tuple[str, str]]:
    """Return (static, early, late) windows for the given water year.

    Static: late winter (Feb-Apr of the year after April YYYY).
    Early: summer (Jun-Aug of YYYY).
    Late:  late winter (Feb-Apr of YYYY+1, identical to static).
    """
    static = (f"{year + 1}-02-01", f"{year + 1}-04-01")
    early = (f"{year}-06-01", f"{year}-08-31")
    late = static
    return static, early, late


def already_complete(aoi: str, year: int) -> bool:
    """Both the static and change PNGs for this (aoi, year) must already exist."""
    static_pat = list(DATA_DIR.glob(
        f"{aoi}_polygon_ndmi_map_{year + 1}-*-*.png"
    ))
    change_pat = list(DATA_DIR.glob(
        f"{aoi}_polygon_ndmi_change_{year}-*-*_to_{year + 1}-*-*.png"
    ))
    return bool(static_pat) and bool(change_pat)


def run(cmd: list[str]) -> int:
    print(f"\n>>> {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=str(REPO_ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", default="moorwatch")
    parser.add_argument("--aois", nargs="+", default=DEFAULT_AOIS)
    parser.add_argument("--years", nargs="+", type=int, default=DEFAULT_YEARS)
    parser.add_argument("--force", action="store_true",
                        help="Re-render even if PNGs already exist")
    parser.add_argument("--python", default=sys.executable)
    args = parser.parse_args()

    completed: list[str] = []
    skipped: list[str] = []
    failures: list[str] = []

    print(f"AOIs:  {args.aois}")
    print(f"Years: {args.years}")
    print(f"Total combinations: {len(args.aois) * len(args.years)}")

    for aoi in args.aois:
        for year in args.years:
            tag = f"{aoi} {year}/{year + 1}"

            if not args.force and already_complete(aoi, year):
                print(f"\n--- {tag} already on disk, skipping ---")
                skipped.append(tag)
                continue

            (s_a, s_b), (e_a, e_b), (l_a, l_b) = windows_for_year(year)
            print(f"\n========== {tag} ==========")
            rc = run([
                args.python, "scripts/run_spatial_maps.py",
                "--aoi", aoi, "--project", args.project,
                "--aoi-source", "polygon",
                "--static-window", s_a, s_b,
                "--early-window", e_a, e_b,
                "--late-window", l_a, l_b,
            ])
            if rc != 0:
                failures.append(f"{tag}: run_spatial_maps.py exit {rc}")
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
