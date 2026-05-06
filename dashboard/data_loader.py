"""MoorWatch dashboard — data discovery helpers.

The dashboard reads pre-generated CSVs and PNGs from the data/ directory
rather than calling Earth Engine live. This module provides the discovery
layer: given an AOI and optional date window, find what is already on disk
and report it back to the Streamlit app so it can render or fall back
gracefully.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"


@dataclass
class AOIData:
    """What is on disk for one AOI."""
    aoi_id: str
    aoi_name: str
    source: str             # 'bbox' or 'polygon'
    start: str
    end: str
    s2_csv: Path | None
    s1_csv: Path | None
    precip_csv: Path | None
    lst_csv: Path | None
    dashboard_png: Path | None
    static_map_png: Path | None
    change_map_png: Path | None

    @property
    def has_full_timeseries(self) -> bool:
        return all([self.s2_csv, self.s1_csv, self.dashboard_png])

    @property
    def has_spatial(self) -> bool:
        return self.static_map_png is not None and self.change_map_png is not None


# Display names for the AOIs (matches what the analysis pipeline uses internally).
AOI_DISPLAY = {
    "diepholz": "Diepholzer Moorniederung",
    "grosses_moor": "Großes Moor bei Gifhorn",
    "teufelsmoor": "Teufelsmoor",
    "muritz": "Müritz-Nationalpark",
    "rhinluch": "U. Rhinluch / Dreetzer See",
}

# Short summary tags for the cross-site comparison tab.
AOI_REGIME = {
    "diepholz": "Raised bog complex (active LIFE rewetting)",
    "grosses_moor": "Raised bog (partial rewetting, NABU restoration)",
    "teufelsmoor": "Fen-bog mosaic (protected core)",
    "muritz": "Near-natural reference (National Park)",
    "rhinluch": "Drained agricultural fen",
}


def _candidate_path(parts: list[str]) -> Path | None:
    p = DATA_DIR / "_".join(parts)
    return p if p.exists() else None


def _find_static_map(aoi_id: str, source: str, water_year: int | None = None) -> Path | None:
    """Find a static NDMI map for the AOI.

    If water_year is given, prefer a map whose scene date falls in YYYY+1
    (the late-winter window for that water year). If none matches the year,
    fall back to the most recent map on disk.
    """
    suffix = "polygon_" if source == "polygon" else ""
    pattern = re.compile(rf"^{re.escape(aoi_id)}_{suffix}ndmi_map_(\d{{4}}-\d{{2}}-\d{{2}})\.png$")
    candidates = []
    for p in DATA_DIR.glob(f"{aoi_id}_*ndmi_map_*.png"):
        m = pattern.match(p.name)
        if m:
            candidates.append((m.group(1), p))
    if not candidates:
        return None

    if water_year is not None:
        late_year = str(water_year + 1)
        in_year = [c for c in candidates if c[0].startswith(late_year)]
        if in_year:
            in_year.sort(key=lambda x: x[0], reverse=True)
            return in_year[0][1]
        return None  # explicit year requested but no match → don't substitute

    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


def _find_change_map(aoi_id: str, source: str, water_year: int | None = None) -> Path | None:
    """Find a change map for the AOI.

    If water_year is given, prefer a map whose late-date falls in YYYY+1.
    Filename pattern is `<aoi>_polygon_ndmi_change_<early>_to_<late>.png`.
    """
    suffix = "polygon_" if source == "polygon" else ""
    pattern = re.compile(
        rf"^{re.escape(aoi_id)}_{suffix}ndmi_change_(\d{{4}}-\d{{2}}-\d{{2}})_to_(\d{{4}}-\d{{2}}-\d{{2}})\.png$"
    )
    candidates = []
    for p in DATA_DIR.glob(f"{aoi_id}_{suffix}ndmi_change_*.png"):
        m = pattern.match(p.name)
        if m:
            candidates.append((m.group(1), m.group(2), p))
    if not candidates:
        return None

    if water_year is not None:
        late_year = str(water_year + 1)
        in_year = [c for c in candidates if c[1].startswith(late_year)]
        if in_year:
            in_year.sort(key=lambda x: x[1], reverse=True)
            return in_year[0][2]
        return None

    candidates.sort(key=lambda x: x[1], reverse=True)
    return candidates[0][2]


def discover_aoi_data(
    aoi_id: str,
    start: str = "2024-04-01",
    end: str = "2025-04-01",
    source: str = "polygon",
) -> AOIData:
    """Inspect data/ and return what is available for this AOI/window/source.

    Spatial-map discovery is water-year-aware: the start date's year is used
    to look up the matching late-winter static map (in YYYY+1) and the
    matching summer-to-winter change map (early in YYYY, late in YYYY+1).
    """
    suffix = "_polygon" if source == "polygon" else ""
    stem = f"{aoi_id}_{start}_{end}{suffix}"
    # The water year is the year of the `start` date.
    try:
        water_year = int(start.split("-")[0])
    except (ValueError, IndexError):
        water_year = None
    return AOIData(
        aoi_id=aoi_id,
        aoi_name=AOI_DISPLAY.get(aoi_id, aoi_id),
        source=source,
        start=start,
        end=end,
        s2_csv=_candidate_path([stem + "_s2.csv"]),
        s1_csv=_candidate_path([stem + "_s1.csv"]),
        precip_csv=_candidate_path([stem + "_precip.csv"]),
        lst_csv=_candidate_path([stem + "_lst.csv"]),
        dashboard_png=_candidate_path([stem + "_dashboard.png"]),
        static_map_png=_find_static_map(aoi_id, source, water_year=water_year),
        change_map_png=_find_change_map(aoi_id, source, water_year=water_year),
    )


def list_available_aois() -> list[str]:
    """Return the AOI IDs that have at least a dashboard figure on disk."""
    seen: set[str] = set()
    for p in DATA_DIR.glob("*_dashboard.png"):
        # Filename is <aoi>_<start>_<end>[_polygon|_SYNTHETIC]_dashboard.png
        parts = p.stem.split("_")
        # The aoi id is everything before the first part that looks like a YYYY-MM-DD
        for i, token in enumerate(parts):
            if re.match(r"^\d{4}-\d{2}-\d{2}$", token):
                aoi_id = "_".join(parts[:i])
                if aoi_id in AOI_DISPLAY:
                    seen.add(aoi_id)
                break
    return sorted(seen, key=list(AOI_DISPLAY.keys()).index)


def list_available_years(aoi_id: str, source: str = "polygon") -> list[int]:
    """Return the list of water-year start-years for which this AOI has data.

    A 'water year' starting in April YYYY runs from YYYY-04-01 to YYYY+1-04-01.
    The dashboard figure is the marker we look for, since it implies the
    underlying CSVs were produced.
    """
    suffix = "_polygon" if source == "polygon" else ""
    pattern = re.compile(
        rf"^{re.escape(aoi_id)}_(\d{{4}})-04-01_(\d{{4}})-04-01{suffix}_dashboard\.png$"
    )
    years: set[int] = set()
    for p in DATA_DIR.glob(f"{aoi_id}_*-04-01_*-04-01*_dashboard.png"):
        m = pattern.match(p.name)
        if m and int(m.group(2)) == int(m.group(1)) + 1:
            years.add(int(m.group(1)))
    return sorted(years)


def collect_multi_year_records(
    aoi_id: str,
    years: list[int],
    csv_kind: str,                    # 's2', 's1', 'precip', 'lst'
    source: str = "polygon",
):
    """Concatenate one CSV kind across several water years for the same AOI.

    Returns a single DataFrame with all records, plus an additional
    'water_year' column for grouping. Missing years are silently skipped;
    the caller can check the returned years via the unique values in the
    water_year column.
    """
    import pandas as pd

    suffix = "_polygon" if source == "polygon" else ""
    frames = []
    for year in years:
        start = f"{year}-04-01"
        end = f"{year + 1}-04-01"
        stem = f"{aoi_id}_{start}_{end}{suffix}"
        csv_path = DATA_DIR / f"{stem}_{csv_kind}.csv"
        if not csv_path.exists():
            continue
        df = pd.read_csv(csv_path, parse_dates=["date"])
        df["water_year"] = year
        frames.append(df)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True).sort_values("date").reset_index(drop=True)


def find_static_map_for_window(
    aoi_id: str, window_start: str, window_end: str, source: str = "polygon",
) -> Path | None:
    """Find a static map whose scene date falls within the given window.

    Used by the dashboard's custom-window picker to recognise an existing
    rendered map for the requested window before deciding to call GEE again.
    """
    import re
    suffix = "polygon_" if source == "polygon" else ""
    pattern = re.compile(
        rf"^{re.escape(aoi_id)}_{suffix}ndmi_map_(\d{{4}}-\d{{2}}-\d{{2}})\.png$"
    )
    for p in DATA_DIR.glob(f"{aoi_id}_*ndmi_map_*.png"):
        m = pattern.match(p.name)
        if m and window_start <= m.group(1) <= window_end:
            return p
    return None


def find_change_map_for_windows(
    aoi_id: str,
    early_start: str, early_end: str,
    late_start: str, late_end: str,
    source: str = "polygon",
) -> Path | None:
    """Find a change map whose early and late dates both fall in the given windows."""
    import re
    suffix = "polygon_" if source == "polygon" else ""
    pattern = re.compile(
        rf"^{re.escape(aoi_id)}_{suffix}ndmi_change_(\d{{4}}-\d{{2}}-\d{{2}})_to_(\d{{4}}-\d{{2}}-\d{{2}})\.png$"
    )
    for p in DATA_DIR.glob(f"{aoi_id}_{suffix}ndmi_change_*.png"):
        m = pattern.match(p.name)
        if m and early_start <= m.group(1) <= early_end and late_start <= m.group(2) <= late_end:
            return p
    return None


def render_spatial_maps(
    aoi_id: str,
    static_window: tuple[str, str],
    early_window: tuple[str, str],
    late_window: tuple[str, str],
    *,
    project: str = "moorwatch",
    source: str = "polygon",
    timeout: int = 240,
) -> tuple[bool, str]:
    """Shell out to scripts/run_spatial_maps.py to render maps for custom windows.

    Returns (success, message). On success, the new PNGs are on disk and can
    be retrieved by find_static_map_for_window / find_change_map_for_windows.
    On failure, message contains stderr/stdout for the user to act on.
    """
    import subprocess
    import sys

    cmd = [
        sys.executable, "scripts/run_spatial_maps.py",
        "--aoi", aoi_id,
        "--project", project,
        "--aoi-source", source,
        "--static-window", static_window[0], static_window[1],
        "--early-window", early_window[0], early_window[1],
        "--late-window", late_window[0], late_window[1],
    ]
    try:
        proc = subprocess.run(
            cmd, cwd=str(REPO_ROOT),
            capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, f"GEE render timed out after {timeout}s. Try a wider date window or fewer years of cloud cover."
    except FileNotFoundError as e:
        return False, f"Could not invoke render script: {e}"

    if proc.returncode != 0:
        # Surface a useful slice of the script's output rather than burying it.
        tail_stdout = "\n".join(proc.stdout.strip().splitlines()[-20:])
        tail_stderr = "\n".join(proc.stderr.strip().splitlines()[-20:])
        return False, f"Render script exited {proc.returncode}.\n\nSTDOUT (last 20 lines):\n{tail_stdout}\n\nSTDERR (last 20 lines):\n{tail_stderr}"
    return True, proc.stdout.strip()
