"""Generate synthetic Diepholz time series for offline pipeline development.

This script produces a CSV pair (Sentinel-1, Sentinel-2) with the same
schema as the real GEE pipeline output, but populated with plausible
synthetic values modelled on published characteristics of partially-
rewetted Niedersachsen raised bogs. It is intended to let the downstream
analysis and visualisation code be developed and tested before the real
GEE pull is available, and explicitly NOT to substitute for real data in
any analytical conclusion. All output files are tagged "_SYNTHETIC".

Modelling assumptions (documented for the research log):
    - Sentinel-2 revisit ~5 days at this latitude, but ~50% of acquisitions
      are dropped to clouds; winter months (Oct-Mar) are penalised more
      heavily. Yields ~30-45 usable scenes per year, matching empirical
      counts reported for Northern German peatland studies.
    - Sentinel-1 IW descending pass at 12-day cadence (post-S1B failure
      regime, current as of the prototype window); yields ~30 scenes/year.
    - NDMI follows a seasonal pattern with spring peak and late-summer
      trough, range ~0.15-0.40, plus stochastic noise.
    - NDWI(McFeeters) is mostly slightly negative (vegetated AOI mean)
      with occasional positive excursions following heavy rainfall.
    - NDVI tracks the Central European phenological cycle (winter low,
      summer high), range 0.4-0.8.
    - Sentinel-1 VH backscatter mean ~-17 dB with ~2-3 dB seasonal swing
      driven by soil moisture; VV tracks similarly ~-10 dB.
"""
from __future__ import annotations

import argparse
import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _date_range(start: date, end: date, step_days: int):
    d = start
    while d <= end:
        yield d
        d = d + timedelta(days=step_days)


def _seasonal(t_doy: int, *, spring_peak_doy: int = 90, amplitude: float, mean: float) -> float:
    """Return a sine-wave seasonal value peaking at `spring_peak_doy`."""
    angle = 2 * math.pi * (t_doy - spring_peak_doy) / 365.25
    return mean + amplitude * math.cos(angle)


def _phenology_ndvi(t_doy: int) -> float:
    """Phenological NDVI: low in winter, peaks ~July."""
    summer_peak_doy = 200
    angle = 2 * math.pi * (t_doy - summer_peak_doy) / 365.25
    return 0.60 + 0.18 * math.cos(angle)


def generate_sentinel2(start: date, end: date, rng: random.Random) -> list[dict]:
    """~5-day grid, weighted cloud loss, with seasonal indices + noise."""
    records: list[dict] = []
    for d in _date_range(start, end, step_days=5):
        # Cloud loss: 35% in summer, 60% in winter
        month = d.month
        cloud_loss_p = 0.60 if month in (10, 11, 12, 1, 2, 3) else 0.35
        if rng.random() < cloud_loss_p:
            continue
        doy = d.timetuple().tm_yday
        ndmi_mean = _seasonal(doy, spring_peak_doy=90, amplitude=0.10, mean=0.27)
        ndwi_mean = _seasonal(doy, spring_peak_doy=80, amplitude=0.07, mean=-0.18)
        ndvi_mean = _phenology_ndvi(doy)
        records.append({
            "date": d.isoformat(),
            "NDWI": round(ndwi_mean + rng.gauss(0, 0.04), 4),
            "NDMI": round(ndmi_mean + rng.gauss(0, 0.03), 4),
            "NDVI": round(ndvi_mean + rng.gauss(0, 0.04), 4),
        })
    # Inject two summer dry-down events (visible NDMI dips)
    for rec in records:
        m = int(rec["date"][5:7])
        if m in (7, 8) and rng.random() < 0.30:
            rec["NDMI"] = round(rec["NDMI"] - rng.uniform(0.05, 0.10), 4)
    return records


def generate_sentinel1(start: date, end: date, rng: random.Random) -> list[dict]:
    """12-day descending-pass cadence, no cloud sensitivity."""
    records: list[dict] = []
    # Random offset so the cadence doesn't align with S2 grid
    offset = timedelta(days=rng.randint(0, 11))
    for d in _date_range(start + offset, end, step_days=12):
        doy = d.timetuple().tm_yday
        # VH peaks in early spring (wettest), troughs late summer (driest)
        vh_mean = _seasonal(doy, spring_peak_doy=85, amplitude=1.5, mean=-17.0)
        vv_mean = _seasonal(doy, spring_peak_doy=85, amplitude=1.2, mean=-10.0)
        records.append({
            "date": d.isoformat(),
            "VV_dB": round(vv_mean + rng.gauss(0, 0.7), 3),
            "VH_dB": round(vh_mean + rng.gauss(0, 0.8), 3),
        })
    return records


def _write_csv(records: list[dict], path: Path) -> None:
    if not records:
        path.write_text("")
        return
    keys = ["date"] + [k for k in records[0].keys() if k != "date"]
    with open(path, "w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=keys)
        writer.writeheader()
        writer.writerows(records)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--aoi", default="diepholz")
    parser.add_argument("--start", default="2024-04-01")
    parser.add_argument("--end", default="2025-04-01")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", default=str(REPO_ROOT / "data"))
    args = parser.parse_args()

    rng = random.Random(args.seed)
    start = date.fromisoformat(args.start)
    end = date.fromisoformat(args.end)

    s2 = generate_sentinel2(start, end, rng)
    s1 = generate_sentinel1(start, end, rng)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{args.aoi}_{args.start}_{args.end}_SYNTHETIC"
    s2_path = out_dir / f"{stem}_s2.csv"
    s1_path = out_dir / f"{stem}_s1.csv"
    _write_csv(s2, s2_path)
    _write_csv(s1, s1_path)

    print(f"Sentinel-2 records: {len(s2):>3d} -> {s2_path.name}")
    print(f"Sentinel-1 records: {len(s1):>3d} -> {s1_path.name}")
    print("These files are SYNTHETIC. Use only for code development.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
