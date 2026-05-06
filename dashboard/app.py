"""MoorWatch — interactive dashboard.

Run locally with:

    streamlit run dashboard/app.py

The dashboard reads pre-generated CSVs and PNGs from the data/ directory.
To populate or refresh data for an AOI, run the analysis pipeline first;
see scripts/run_diepholz.py for a single-year pull or scripts/run_multi_year.py
for the historical batch (2020-2024).

Dashboard structure:
    Sidebar          AOI selector, year selector, source toggle
    Tab 1 — Overview         Headline metrics + the year's hydration figure
    Tab 2 — Historical       Multi-year envelope and current-year comparison
    Tab 3 — Spatial          Static and change NDMI maps for the year
    Tab 4 — Cross-site       All five AOIs at once
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

# When running on a public host (Streamlit Community Cloud, Hugging Face Spaces, etc.)
# the live Earth Engine shell-out path is disabled to protect the host's GEE quota
# from anonymous abuse. Set MOORWATCH_DEMO_MODE=1 in the host's environment to
# activate this; locally the variable is unset and the full feature set is available.
IS_DEMO_MODE = os.environ.get("MOORWATCH_DEMO_MODE", "").lower() in ("1", "true", "yes")

from dashboard.data_loader import (  # noqa: E402
    AOI_DISPLAY,
    AOI_REGIME,
    collect_multi_year_records,
    discover_aoi_data,
    list_available_aois,
    list_available_years,
)
from dashboard.historical import (  # noqa: E402
    classify_position,
    compute_envelope,
    monthly_means,
)


# ---------------------------------------------------------------------------
# Page configuration & global styling
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="MoorWatch — Peatland Hydration Monitor",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1400px; }
    h1 { font-weight: 600; letter-spacing: -0.02em; margin-bottom: 0.25rem; }
    h2 { margin-top: 1.5rem; font-weight: 500; }
    h3 { font-weight: 500; color: #2c5530; }
    [data-testid="stMetricValue"] { font-size: 1.75rem; font-weight: 600; color: #2c5530; }
    [data-testid="stMetricLabel"] { font-size: 0.85rem; color: #666; }
    .stTabs [data-baseweb="tab-list"] { gap: 8px; }
    .stTabs [data-baseweb="tab"] { padding: 10px 18px; font-size: 0.95rem; }
    .stTabs [aria-selected="true"] { color: #2c5530; }
    .regime-badge {
        display: inline-block; padding: 4px 12px; border-radius: 12px;
        background: #e8f0e8; color: #2c5530; font-size: 0.85rem; font-weight: 500;
        margin-bottom: 0.5rem;
    }
    .stSidebar .stRadio label, .stSidebar .stSelectbox label { font-weight: 500; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

st.sidebar.markdown("# 🌿 MoorWatch")
st.sidebar.caption("Satellite-based peatland hydration monitoring")
st.sidebar.divider()

available_aois = list_available_aois()
if not available_aois:
    st.error(
        "No analysis data found in `data/`. Run the analysis pipeline first; "
        "see the dashboard module docstring or the project README for instructions."
    )
    st.stop()

aoi_id = st.sidebar.selectbox(
    "Area of Interest",
    options=available_aois,
    format_func=lambda k: AOI_DISPLAY.get(k, k),
)

source = st.sidebar.radio(
    "AOI source",
    options=["polygon", "bbox"],
    index=0,
    help="Polygon = WDPA-authoritative protected-area boundary (recommended). "
         "Bbox = prototype bounding-box approximation, kept for the §7.8 comparison.",
)

available_years = list_available_years(aoi_id, source=source)
if not available_years:
    st.sidebar.warning(f"No data on disk for {aoi_id} ({source}).")
    selected_year = None
else:
    selected_year = st.sidebar.selectbox(
        "Water year (April → April)",
        options=list(reversed(available_years)),
        index=0,
        format_func=lambda y: f"{y} → {y + 1}",
    )

st.sidebar.divider()
st.sidebar.caption(
    "Data is read from pre-generated outputs in `data/`. Use "
    "`scripts/run_multi_year.py` to populate historical years."
)


# ---------------------------------------------------------------------------
# Header — hero block
# ---------------------------------------------------------------------------

regime = AOI_REGIME.get(aoi_id, "")
header_left, header_right = st.columns([3, 1])
with header_left:
    st.markdown(f"# {AOI_DISPLAY.get(aoi_id, aoi_id)}")
    st.markdown(
        f'<div class="regime-badge">{regime}</div>',
        unsafe_allow_html=True,
    )
with header_right:
    if selected_year:
        st.markdown(f"### {selected_year} → {selected_year + 1}")
        st.caption(f"AOI source: **{source}**")


if selected_year is None:
    st.info("Select a year from the sidebar once data is available.")
    st.stop()

start_str = f"{selected_year}-04-01"
end_str = f"{selected_year + 1}-04-01"
data = discover_aoi_data(aoi_id, start=start_str, end=end_str, source=source)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

@st.cache_data
def load_csv(path_str: str) -> pd.DataFrame:
    return pd.read_csv(path_str, parse_dates=["date"]).sort_values("date").reset_index(drop=True)


def render_metrics(data) -> None:
    """Render the headline metrics row. Falls back to dashes only when CSV truly missing."""
    cols = st.columns(4)

    s1_n, s1_baseline = "—", "—"
    if data.s1_csv:
        try:
            s1 = load_csv(str(data.s1_csv))
            s1_n = f"{len(s1)}"
            if "VH_dB" in s1.columns and len(s1):
                s1_baseline = f"{s1['VH_dB'].mean():.2f} dB"
        except Exception:
            pass

    s2_n = "—"
    if data.s2_csv:
        try:
            s2 = load_csv(str(data.s2_csv))
            s2_n = f"{len(s2)}"
        except Exception:
            pass

    precip_total = "—"
    if data.precip_csv:
        try:
            precip = load_csv(str(data.precip_csv))
            if "precip_mm" in precip.columns:
                precip_total = f"{precip['precip_mm'].sum():.0f} mm"
        except Exception:
            pass

    cols[0].metric("Sentinel-1 acquisitions", s1_n)
    cols[1].metric("VH baseline", s1_baseline)
    cols[2].metric("Sentinel-2 acquisitions", s2_n)
    cols[3].metric("Annual precipitation", precip_total)


# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------

tab_overview, tab_history, tab_spatial, tab_crosssite = st.tabs(
    ["⏱ Overview", "📊 Historical envelope", "🗺 Spatial", "🔀 Cross-site"]
)


# === TAB 1: Overview =========================================================

with tab_overview:
    render_metrics(data)
    st.divider()

    if data.dashboard_png is None:
        st.warning(
            f"No figure on disk for **{AOI_DISPLAY[aoi_id]}** "
            f"({source}, water year {selected_year}). "
            "Run the analysis pipeline against this AOI/year first:\n\n"
            f"`python scripts/run_diepholz.py --aoi {aoi_id} "
            f"--start {start_str} --end {end_str} --aoi-source {source}`"
        )
    else:
        st.image(
            str(data.dashboard_png),
            caption=(
                f"Hydration time-series figure for water year {selected_year}/{selected_year + 1}. "
                "Top to bottom: Sentinel-2 indices, Sentinel-1 VH, composite hydration score "
                "(traffic-light bands), CHIRPS precipitation, Landsat LST."
            ),
            width="stretch",
        )

    if data.s2_csv:
        with st.expander("Show monthly NDMI / NDVI summary"):
            s2 = load_csv(str(data.s2_csv))
            s2["month"] = s2["date"].dt.to_period("M").astype(str)
            cols_to_summarise = [c for c in ["NDMI", "NDWI", "NDVI"] if c in s2.columns]
            if cols_to_summarise:
                monthly_s2 = s2.groupby("month")[cols_to_summarise].mean().round(3)
                st.dataframe(monthly_s2, width="stretch")


# === TAB 2: Historical envelope ==============================================

with tab_history:
    st.markdown("### Compare this water year against historical normal")
    st.caption(
        "The shaded band is the 10th–90th percentile range of past years' monthly values; "
        "the dark line is the median. Coloured dots show this year's monthly values, classified "
        "by where they fall relative to that envelope. **This is a backward-looking summary, "
        "not a forecast** — see report §7.12 for the methodological framing."
    )

    available_for_envelope = list_available_years(aoi_id, source=source)
    historical_years = [y for y in available_for_envelope if y != selected_year]

    if len(historical_years) < 2:
        st.warning(
            f"Historical envelope needs at least 2 past water years for this AOI. "
            f"Currently {len(historical_years)} on disk: {historical_years}. "
            "Run `scripts/run_multi_year.py` to populate 2020-2024."
        )
    else:
        s2_history = collect_multi_year_records(aoi_id, historical_years, "s2", source=source)
        s2_current = collect_multi_year_records(aoi_id, [selected_year], "s2", source=source)

        if s2_history.empty or s2_current.empty:
            st.warning("Underlying Sentinel-2 CSVs not available for some of the requested years.")
        else:
            metric_col = st.radio(
                "Metric",
                options=["NDMI", "NDVI", "NDWI"],
                horizontal=True,
                index=0,
                help="NDMI is the most direct moisture index for vegetated peatland.",
            )

            historical_monthly = monthly_means(s2_history, metric_col)
            current_monthly = monthly_means(s2_current, metric_col)
            envelope = compute_envelope(historical_monthly, metric_col)

            envelope_df = pd.DataFrame({
                "calendar_month": envelope.month,
                "low": envelope.low.values,
                "median": envelope.median.values,
                "high": envelope.high.values,
                "n_years": envelope.n_years.values,
            })

            current_points = current_monthly.rename(columns={metric_col: "value"}).copy()
            current_points = current_points.merge(
                envelope_df[["calendar_month", "low", "high"]],
                on="calendar_month",
                how="left",
            )
            current_points["status"] = current_points.apply(
                lambda r: classify_position(r["value"], r["low"], r["high"]),
                axis=1,
            )

            month_order = list(range(4, 13)) + list(range(1, 4))
            month_labels = {
                1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
                7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec",
            }
            envelope_df["month_label"] = envelope_df["calendar_month"].map(month_labels)
            current_points["month_label"] = current_points["calendar_month"].map(month_labels)

            sort_order = [month_labels[m] for m in month_order]

            base = alt.Chart(envelope_df).encode(
                x=alt.X("month_label:N", sort=sort_order, title="Calendar month"),
            )
            band = base.mark_area(opacity=0.25, color="#5b8a72").encode(
                y=alt.Y("low:Q", title=metric_col, scale=alt.Scale(zero=False)),
                y2="high:Q",
            )
            median_line = base.mark_line(color="#2c5530", strokeWidth=2).encode(
                y="median:Q",
            )
            status_color = alt.Scale(
                domain=["below", "inside", "above", "unknown"],
                range=["#c0392b", "#2c5530", "#2980b9", "#888888"],
            )
            current_chart = alt.Chart(current_points).mark_circle(
                size=180, stroke="white", strokeWidth=1.5,
            ).encode(
                x=alt.X("month_label:N", sort=sort_order),
                y=alt.Y("value:Q"),
                color=alt.Color(
                    "status:N",
                    scale=status_color,
                    legend=alt.Legend(title="Position vs. envelope"),
                ),
                tooltip=[
                    alt.Tooltip("month_label:N", title="Month"),
                    alt.Tooltip("value:Q", title=metric_col, format=".3f"),
                    alt.Tooltip("low:Q", title="10th pct", format=".3f"),
                    alt.Tooltip("high:Q", title="90th pct", format=".3f"),
                    alt.Tooltip("status:N", title="Status"),
                ],
            )

            chart = (band + median_line + current_chart).properties(
                height=380,
                title=alt.TitleParams(
                    text=f"{metric_col}: water year {selected_year}/{selected_year + 1} vs. envelope of {historical_years}",
                    fontSize=14, fontWeight="normal",
                ),
            )
            st.altair_chart(chart, width="stretch")

            col_left, col_right = st.columns(2)
            with col_left:
                st.markdown("**Envelope coverage**")
                coverage_df = envelope_df[["month_label", "n_years"]].rename(
                    columns={"month_label": "Month", "n_years": "Past years"}
                )
                st.dataframe(coverage_df, hide_index=True, width="stretch")
            with col_right:
                st.markdown("**This year, by status**")
                status_counts = current_points["status"].value_counts()
                friendly = {
                    "below": "Below 10th percentile (drier than normal)",
                    "above": "Above 90th percentile (wetter than normal)",
                    "inside": "Inside historical envelope",
                    "unknown": "No envelope data for that month",
                }
                rows = [
                    {"Status": friendly.get(k, k), "Months": int(v)}
                    for k, v in status_counts.items()
                ]
                if rows:
                    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


# === TAB 3: Spatial ==========================================================

with tab_spatial:
    st.markdown(
        "**Static map** (left): per-pixel NDMI for the cleanest scene in late winter. "
        "Brown = dry, blue = wet, deepest blues = open water. "
        "**Change map** (right): NDMI(late) − NDMI(early). "
        "Red = drier in late winter than in summer, blue = wetter."
    )

    st.markdown(f"#### Default view — water year {selected_year}/{selected_year + 1}")
    st.caption(
        "Static window: February–April of the following calendar year (late-winter peatland drying). "
        "Change pair: June–August of the water year vs. February–April of the following calendar year."
    )

    if not data.has_spatial:
        st.warning(
            f"No pre-rendered spatial maps for **{AOI_DISPLAY[aoi_id]}** "
            f"({source}, water year {selected_year}). "
            "Run `scripts/run_multi_year_spatial.py` to populate per-year maps for all AOIs."
        )
    else:
        col_static, col_change = st.columns(2)
        with col_static:
            st.markdown("##### Late-winter moisture (static)")
            st.image(str(data.static_map_png), width="stretch")
        with col_change:
            st.markdown("##### Summer → late-winter change")
            st.image(str(data.change_map_png), width="stretch")

    st.caption(
        "Maps are clipped to the AOI's bounding-box envelope; the time-series numbers in the "
        "Overview tab are correctly polygon-masked. See report §7.7."
    )

    st.divider()

    # ----- Custom-window picker with live GEE shell-out --------------------
    # Hidden in public-demo deployments (see IS_DEMO_MODE at top of file) to
    # protect the host's Earth Engine quota from anonymous abuse.

    if IS_DEMO_MODE:
        st.info(
            "ℹ️  **Custom-window rendering is disabled on this public demo** to protect "
            "the host's Earth Engine quota. To render maps for arbitrary date windows, "
            "install MoorWatch locally — the analytical pipeline is open and runs free of "
            "charge on your own Google Earth Engine project. See the project README on GitHub."
        )
    else:
        from datetime import date as _date  # local import to avoid top-of-file noise

        from dashboard.data_loader import (  # noqa: E402
            find_change_map_for_windows,
            find_static_map_for_window,
            render_spatial_maps,
        )

        with st.expander("🔧 Custom window: render maps for a specific period", expanded=False):
            st.caption(
                "Pick any static-map window (one cleanest scene in that range will be rendered) "
                "and an early-vs-late pair for the change map. Earth Engine renders on demand; "
                "expect 30–60 s. Already-rendered windows are loaded from disk instantly."
            )

            custom_left, custom_right = st.columns(2)
            with custom_left:
                st.markdown("**Static map window**")
                static_a = st.date_input(
                    "Static window start",
                    value=_date(selected_year + 1, 2, 1),
                    min_value=_date(2017, 1, 1),
                    max_value=_date.today(),
                    key="custom_static_start",
                )
                static_b = st.date_input(
                    "Static window end",
                    value=_date(selected_year + 1, 4, 1),
                    min_value=_date(2017, 1, 1),
                    max_value=_date.today(),
                    key="custom_static_end",
                )
            with custom_right:
                st.markdown("**Change map windows**")
                early_a = st.date_input(
                    "Early window start",
                    value=_date(selected_year, 6, 1),
                    min_value=_date(2017, 1, 1),
                    max_value=_date.today(),
                    key="custom_early_start",
                )
                early_b = st.date_input(
                    "Early window end",
                    value=_date(selected_year, 8, 31),
                    min_value=_date(2017, 1, 1),
                    max_value=_date.today(),
                    key="custom_early_end",
                )
                st.caption("Late window matches the static window above.")

            custom_button = st.button("Render maps for these windows", type="primary")

            if custom_button:
                # Validate windows
                if static_a >= static_b:
                    st.error("Static window end must be after start.")
                elif early_a >= early_b:
                    st.error("Early window end must be after start.")
                else:
                    static_w = (static_a.isoformat(), static_b.isoformat())
                    early_w = (early_a.isoformat(), early_b.isoformat())
                    late_w = static_w

                    # First check: are matching maps already on disk?
                    cached_static = find_static_map_for_window(aoi_id, *static_w, source=source)
                    cached_change = find_change_map_for_windows(
                        aoi_id, *early_w, *late_w, source=source,
                    )

                    if cached_static and cached_change:
                        st.success("Maps for these windows already exist on disk; loading.")
                        custom_static_path = cached_static
                        custom_change_path = cached_change
                    else:
                        with st.spinner("Rendering on Earth Engine (30–60 s)…"):
                            ok, msg = render_spatial_maps(
                                aoi_id, static_w, early_w, late_w, source=source,
                            )
                        if not ok:
                            st.error("Render failed.")
                            st.code(msg)
                            custom_static_path = None
                            custom_change_path = None
                        else:
                            st.success("Render complete.")
                            custom_static_path = find_static_map_for_window(
                                aoi_id, *static_w, source=source,
                            )
                            custom_change_path = find_change_map_for_windows(
                                aoi_id, *early_w, *late_w, source=source,
                            )

                    if custom_static_path and custom_change_path:
                        st.markdown("##### Custom-window result")
                        cc1, cc2 = st.columns(2)
                        with cc1:
                            st.markdown(
                                f"**Static** — window: "
                                f"{static_w[0]} to {static_w[1]}"
                            )
                            st.image(str(custom_static_path), width="stretch")
                        with cc2:
                            st.markdown(
                                f"**Change** — early: {early_w[0]}…{early_w[1]}, "
                                f"late: {late_w[0]}…{late_w[1]}"
                            )
                            st.image(str(custom_change_path), width="stretch")


# === TAB 4: Cross-site =======================================================

with tab_crosssite:
    st.markdown("### All five AOIs side-by-side")
    st.caption(
        "Compares the protected near-natural Müritz reference against the four sites under "
        "varying degrees of agricultural and rewetting stress. See report §7.10–§7.11 for the "
        "value-proposition argument: the protected reference site weathers regional drought "
        "fundamentally differently than drained or partially-rewetted sites."
    )
    st.divider()

    rows = []
    for aid in available_aois:
        d = discover_aoi_data(aid, start=start_str, end=end_str, source=source)
        s1 = load_csv(str(d.s1_csv)) if d.s1_csv else None
        s2 = load_csv(str(d.s2_csv)) if d.s2_csv else None
        precip = load_csv(str(d.precip_csv)) if d.precip_csv else None
        rows.append({
            "AOI": d.aoi_name,
            "Regime": AOI_REGIME.get(aid, ""),
            "S2 obs": len(s2) if s2 is not None else "—",
            "VH baseline (dB)": (
                round(s1["VH_dB"].mean(), 2) if s1 is not None and "VH_dB" in s1.columns else "—"
            ),
            "Annual precip (mm)": (
                int(precip["precip_mm"].sum())
                if precip is not None and "precip_mm" in precip.columns else "—"
            ),
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    st.markdown(f"##### Time-series figures, water year {selected_year}/{selected_year + 1}")
    cs_aois = available_aois
    for i in range(0, len(cs_aois), 2):
        cols = st.columns(2)
        for col, aid in zip(cols, cs_aois[i:i + 2]):
            d = discover_aoi_data(aid, start=start_str, end=end_str, source=source)
            with col:
                st.markdown(f"**{d.aoi_name}**  \n*{AOI_REGIME.get(aid, '')}*")
                if d.dashboard_png is not None:
                    st.image(str(d.dashboard_png), width="stretch")
                else:
                    st.info(f"No dashboard for {aid} on disk for this year.")

    st.markdown("##### Spatial change maps — visual contrast")
    st.caption(
        "Müritz's overwhelmingly blue-dominated change map versus the predominantly red maps of "
        "the other four sites is the project's strongest single visual argument."
    )
    for i in range(0, len(cs_aois), 2):
        cols = st.columns(2)
        for col, aid in zip(cols, cs_aois[i:i + 2]):
            d = discover_aoi_data(aid, start=start_str, end=end_str, source=source)
            with col:
                st.markdown(f"**{d.aoi_name}** — change map")
                if d.change_map_png is not None:
                    st.image(str(d.change_map_png), width="stretch")
                else:
                    st.info(f"No change map for {aid} on disk.")


# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------

st.divider()
st.caption(
    "MoorWatch · DTU 38302 · Patrick Reisacher (s253300) · "
    "Data: ESA Copernicus (Sentinel-1, Sentinel-2), USGS Landsat 8/9, "
    "UCSB CHIRPS v3 precipitation, UNEP-WCMC WDPA polygons. "
    "Pipeline runs free of charge on Google Earth Engine."
)
