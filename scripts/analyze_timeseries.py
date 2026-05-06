"""Analyse a MoorWatch hydration time series and produce summary outputs.

Reads the Sentinel-1 and Sentinel-2 CSVs produced by run_diepholz.py
(real data) or generate_synthetic.py (development data), aligns them,
computes the composite hydration score per Sentinel-2 acquisition,
prints monthly summary statistics, and writes a multi-panel figure.

Usage:
    python scripts/analyze_timeseries.py --aoi diepholz \\
        --start 2024-04-01 --end 2025-04-01

    # Use the synthetic dataset:
    python scripts/analyze_timeseries.py --aoi diepholz \\
        --start 2024-04-01 --end 2025-04-01 --synthetic
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.parameters import composite_hydration_score  # noqa: E402


def load_timeseries(aoi: str, start: str, end: str, *, synthetic: bool, source: str, data_dir: Path):
    if synthetic:
        suffix = "_SYNTHETIC"
    elif source == "polygon":
        suffix = "_polygon"
    else:
        suffix = ""
    s2_path = data_dir / f"{aoi}_{start}_{end}{suffix}_s2.csv"
    s1_path = data_dir / f"{aoi}_{start}_{end}{suffix}_s1.csv"
    precip_path = data_dir / f"{aoi}_{start}_{end}{suffix}_precip.csv"
    lst_path = data_dir / f"{aoi}_{start}_{end}{suffix}_lst.csv"
    for p in (s2_path, s1_path):
        if not p.exists():
            raise FileNotFoundError(f"Missing input file: {p}")
    s2 = pd.read_csv(s2_path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    s1 = pd.read_csv(s1_path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    precip = None
    if precip_path.exists():
        precip = pd.read_csv(precip_path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    lst = None
    if lst_path.exists():
        lst = pd.read_csv(lst_path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    return s2, s1, precip, lst


def compute_vh_anomaly(s1: pd.DataFrame) -> pd.DataFrame:
    """Add VH_anomaly_dB column = VH_dB minus the AOI long-term mean."""
    baseline = s1["VH_dB"].mean()
    s1 = s1.copy()
    s1["VH_anomaly_dB"] = s1["VH_dB"] - baseline
    s1.attrs["vh_baseline_db"] = baseline
    return s1


def join_s2_with_nearest_s1(s2: pd.DataFrame, s1: pd.DataFrame, max_days: int = 6) -> pd.DataFrame:
    """For each Sentinel-2 date, attach the nearest Sentinel-1 VH anomaly within max_days."""
    out = s2.copy()
    out["VH_anomaly_dB"] = np.nan
    s1_dates = s1["date"].values.astype("datetime64[D]")
    s1_anom = s1["VH_anomaly_dB"].values
    for i, d in enumerate(out["date"].values.astype("datetime64[D]")):
        deltas = np.abs((s1_dates - d).astype("timedelta64[D]").astype(int))
        if len(deltas) == 0:
            continue
        idx = int(np.argmin(deltas))
        if deltas[idx] <= max_days:
            out.at[i, "VH_anomaly_dB"] = s1_anom[idx]
    return out


def add_composite_score(df: pd.DataFrame) -> pd.DataFrame:
    """Compute composite hydration score and label per row."""
    scores, labels = [], []
    for _, row in df.iterrows():
        ndmi = row.get("NDMI", float("nan"))
        anom = row.get("VH_anomaly_dB", float("nan"))
        ndmi_arg = None if pd.isna(ndmi) else float(ndmi)
        anom_arg = None if pd.isna(anom) else float(anom)
        status = composite_hydration_score(ndmi_value=ndmi_arg, s1_vh_anomaly_db=anom_arg)
        scores.append(status.score)
        labels.append(status.label)
    df = df.copy()
    df["hydration_score"] = scores
    df["hydration_label"] = labels
    return df


def monthly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Monthly mean of NDMI, VH anomaly (where available), and composite score."""
    g = df.set_index("date").resample("ME")
    out = pd.DataFrame({
        "n_obs": g.size(),
        "NDMI_mean": g["NDMI"].mean().round(3),
        "VH_anom_mean_dB": g["VH_anomaly_dB"].mean().round(2),
        "score_mean": g["hydration_score"].mean().round(3),
    })
    return out


def plot_dashboard(
    s2: pd.DataFrame, s1: pd.DataFrame, joined: pd.DataFrame,
    precip: pd.DataFrame | None,
    lst: pd.DataFrame | None,
    *, aoi: str, start: str, end: str, synthetic: bool, output_path: Path,
) -> None:
    title_suffix = "  [SYNTHETIC DATA -- for code development only]" if synthetic else ""
    panels = ["s2", "s1", "score"]
    if precip is not None:
        panels.append("precip")
    if lst is not None:
        panels.append("lst")
    n_panels = len(panels)

    # Height ratios: visual indices and SAR get standard, score panel slightly bigger.
    height_map = {"s2": 1.0, "s1": 1.0, "score": 1.2, "precip": 0.8, "lst": 0.95}
    height_ratios = [height_map[p] for p in panels]
    fig_height = 6.5 + 1.4 * (n_panels - 3)
    fig, axes = plt.subplots(n_panels, 1, figsize=(11, fig_height),
                             sharex=True, gridspec_kw={"height_ratios": height_ratios})
    if n_panels == 1:
        axes = [axes]
    panel_axes = dict(zip(panels, axes))

    # Panel 1: NDMI (optical moisture)
    ax = panel_axes["s2"]
    ax.plot(s2["date"], s2["NDMI"], "o-", color="#1f77b4", markersize=4, lw=1, label="NDMI")
    ax.plot(s2["date"], s2["NDWI"], "s-", color="#17becf", markersize=3, lw=0.6,
            alpha=0.6, label="NDWI (open water)")
    ax.axhline(0, color="grey", lw=0.5)
    ax.set_ylabel("Sentinel-2\nindex")
    ax.set_ylim(-0.5, 0.6)
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(alpha=0.25)

    # Panel 2: Sentinel-1 VH backscatter and anomaly
    ax = panel_axes["s1"]
    baseline = s1.attrs.get("vh_baseline_db", s1["VH_dB"].mean())
    ax.plot(s1["date"], s1["VH_dB"], "o-", color="#2ca02c", markersize=3.5, lw=0.9,
            label="VH backscatter")
    ax.axhline(baseline, color="grey", ls="--", lw=0.7,
               label=f"AOI baseline ({baseline:.2f} dB)")
    ax.set_ylabel("Sentinel-1\nVH (dB)")
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(alpha=0.25)

    # Panel 3: Composite hydration score with traffic-light bands
    ax = panel_axes["score"]
    ax.axhspan(0.2, 1.0, color="#a8d5a8", alpha=0.35, label="wet")
    ax.axhspan(-0.05, 0.2, color="#fff3a8", alpha=0.35, label="stable")
    ax.axhspan(-1.0, -0.05, color="#f4a8a8", alpha=0.35, label="drying")
    ax.plot(joined["date"], joined["hydration_score"], "o-",
            color="black", markersize=4.5, lw=1.2, label="composite score")
    ax.axhline(0, color="grey", lw=0.5)
    ax.set_ylim(-1, 1)
    ax.set_ylabel("Composite\nhydration score")
    ax.legend(loc="upper right", fontsize=8, ncol=2)
    ax.grid(alpha=0.25)

    # Panel 4 (optional): daily precipitation
    if precip is not None:
        ax = panel_axes["precip"]
        ax.bar(precip["date"], precip["precip_mm"], width=1.0,
               color="#3182bd", alpha=0.85, edgecolor="none", label="daily precipitation")
        rolling = precip["precip_mm"].rolling(30, min_periods=10).sum()
        ax2 = ax.twinx()
        ax2.plot(precip["date"], rolling, color="#08306b", lw=1.2,
                 label="30-day rolling total")
        ax2.set_ylabel("30-day rolling\ntotal (mm)", color="#08306b", fontsize=8)
        ax2.tick_params(axis="y", labelcolor="#08306b", labelsize=8)
        ax.set_ylabel("Daily precip\n(mm, CHIRPS)")
        ax.grid(alpha=0.25)
        lines1, labels1 = ax.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax.legend(lines1 + lines2, labels1 + labels2, loc="upper right", fontsize=8)

    # Panel 5 (optional): Land Surface Temperature with seasonal fit and anomaly
    if lst is not None:
        ax = panel_axes["lst"]
        valid = lst.dropna(subset=["LST_C"])
        ax.plot(valid["date"], valid["LST_C"], "o", color="#d95f02", markersize=4,
                label="Landsat 8/9 LST")
        if "LST_seasonal_C" in valid.columns:
            sorted_valid = valid.dropna(subset=["LST_seasonal_C"]).sort_values("date")
            ax.plot(sorted_valid["date"], sorted_valid["LST_seasonal_C"],
                    color="#7570b3", lw=1.2, alpha=0.8, label="seasonal fit")
        ax.set_ylabel("Land surface\ntemperature (°C)")
        ax.legend(loc="upper left", fontsize=8)
        ax.grid(alpha=0.25)

        # Inset/secondary axis: LST anomaly bars at the bottom
        if "LST_anom_C" in valid.columns and valid["LST_anom_C"].notna().any():
            ax2 = ax.twinx()
            anoms = valid.dropna(subset=["LST_anom_C"])
            colors = ["#d62728" if a > 0 else "#2c7fb8" for a in anoms["LST_anom_C"]]
            ax2.bar(anoms["date"], anoms["LST_anom_C"], width=4.0,
                    color=colors, alpha=0.6, edgecolor="none")
            ax2.axhline(0, color="grey", lw=0.5)
            ax2.set_ylabel("LST anomaly (°C)\n(red = warmer than expected)",
                           color="#7f7f7f", fontsize=8)
            ax2.tick_params(axis="y", labelcolor="#7f7f7f", labelsize=8)
            # Symmetric ylim for the anomaly axis
            max_abs = max(abs(anoms["LST_anom_C"].min()), abs(anoms["LST_anom_C"].max()))
            ax2.set_ylim(-max_abs * 1.3, max_abs * 1.3)

    axes[-1].xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    fig.autofmt_xdate(rotation=0, ha="center")

    fig.suptitle(
        f"MoorWatch -- hydration time series  |  {aoi}  |  {start} to {end}{title_suffix}",
        fontsize=12, y=0.995,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--aoi", default="diepholz")
    parser.add_argument("--start", default="2024-04-01")
    parser.add_argument("--end", default="2025-04-01")
    parser.add_argument("--synthetic", action="store_true",
                        help="Read the *_SYNTHETIC files instead of real GEE output")
    parser.add_argument("--source", choices=["bbox", "polygon"], default="bbox",
                        help="AOI source whose files to read (default: bbox)")
    parser.add_argument("--data-dir", default=str(REPO_ROOT / "data"))
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    s2, s1, precip, lst = load_timeseries(args.aoi, args.start, args.end,
                                          synthetic=args.synthetic, source=args.source,
                                          data_dir=data_dir)
    s1 = compute_vh_anomaly(s1)
    joined = join_s2_with_nearest_s1(s2, s1)
    joined = add_composite_score(joined)

    print(f"AOI:               {args.aoi}")
    print(f"Window:            {args.start} -> {args.end}")
    print(f"Source:            {args.source}{'  [SYNTHETIC]' if args.synthetic else ''}")
    print(f"S2 acquisitions:   {len(s2)}")
    print(f"S1 acquisitions:   {len(s1)}  (baseline VH = {s1.attrs['vh_baseline_db']:.2f} dB)")
    if precip is not None:
        total_precip = precip['precip_mm'].sum()
        wet_days = int((precip['precip_mm'] >= 1.0).sum())
        print(f"Precip days:       {len(precip)}  (total {total_precip:.0f} mm, {wet_days} wet days)")
    else:
        print("Precip days:       not available (run scripts/run_diepholz.py to fetch)")
    if lst is not None:
        valid_lst = lst.dropna(subset=["LST_C"]) if "LST_C" in lst.columns else lst
        print(f"LST observations:  {len(lst)} ({len(valid_lst)} valid)")
        if len(valid_lst) > 0 and "LST_anom_C" in lst.columns:
            mean_anom = valid_lst["LST_anom_C"].mean()
            print(f"   mean residual anomaly: {mean_anom:+.2f} degC")
    else:
        print("LST observations:  not available (rerun run_diepholz.py to include LST)")
    print(f"Joined records:    {joined['VH_anomaly_dB'].notna().sum()} of {len(joined)}")
    print()
    print("Monthly summary:")
    print(monthly_summary(joined).to_string())
    print()

    label_counts = joined["hydration_label"].value_counts()
    print("Hydration label distribution:")
    for lbl, n in label_counts.items():
        print(f"  {lbl:<10s} {n:>3d}  ({n / len(joined) * 100:.1f}%)")
    print()

    if args.synthetic:
        suffix = "_SYNTHETIC"
    elif args.source == "polygon":
        suffix = "_polygon"
    else:
        suffix = ""
    out_path = data_dir / f"{args.aoi}_{args.start}_{args.end}{suffix}_dashboard.png"
    plot_dashboard(s2, s1, joined, precip, lst,
                   aoi=args.aoi, start=args.start, end=args.end,
                   synthetic=args.synthetic, output_path=out_path)
    print(f"Figure written to: {out_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
