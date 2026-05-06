"""MoorWatch — peatland hydration parameters.

This module implements the spectral indices and SAR-derived signals that form
the scientific core of MoorWatch. Each function is written to operate on
either a NumPy array (for offline development and unit testing) OR an
ee.Image (when Google Earth Engine is authenticated and imported elsewhere
in the pipeline). The dual-path design keeps the indices testable without
requiring GEE authentication during development.

Parameter rationale (summary; full discussion in moorwatch_research_log.md):

    NDWI (McFeeters 1996)   — open-water detection. Strong positive values
                              indicate standing water; useful for confirming
                              that rewetting has produced visible inundation.

    NDMI / NDWI (Gao 1996)  — vegetation / surface moisture content. The
                              NIR-SWIR contrast is the most direct optical
                              proxy for surface wetness available from
                              Sentinel-2; sensitive to peat saturation
                              through its effect on overlying vegetation.

    NDVI                    — vegetation vigour. Not a moisture index per
                              se, but a critical co-variate: drying peatland
                              often shows changing vegetation composition
                              (bare peat, ericaceous shrub encroachment).

    Sentinel-1 VV/VH        — all-weather soil-moisture proxy. Validated
                              against water-table depth in Lees et al.
                              (2021) at Pearson r ~ 0.77; works through the
                              cloud cover that frequently obscures northern
                              German peatlands in autumn and winter.

    Surface motion (InSAR)  — "bog breathing". Healthy peatlands show
                              annual oscillation of ~10-40 mm; persistent
                              subsidence indicates ongoing peat oxidation
                              and degradation. Available pre-processed and
                              free from the European Ground Motion Service.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Union

import numpy as np

ArrayLike = Union[np.ndarray, "ee.Image"]  # noqa: F821 (ee imported lazily)


# ---------------------------------------------------------------------------
# Pure-NumPy implementations (offline / testing path)
# ---------------------------------------------------------------------------

def _safe_normalised_diff(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Compute (a - b) / (a + b) with safe handling of zero denominators."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    denom = a + b
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(denom == 0, np.nan, (a - b) / denom)
    return out


def ndwi_mcfeeters(green: np.ndarray, nir: np.ndarray) -> np.ndarray:
    """Open-water NDWI (McFeeters 1996): (Green - NIR) / (Green + NIR).

    Range: [-1, 1]. Values >= ~0.2 typically indicate open water.
    Sentinel-2 mapping: Green = B3, NIR = B8.
    """
    return _safe_normalised_diff(green, nir)


def ndmi(nir: np.ndarray, swir1: np.ndarray) -> np.ndarray:
    """Vegetation/surface moisture NDMI (Gao 1996): (NIR - SWIR1) / (NIR + SWIR1).

    Sometimes published as NDWI(Gao). Higher values indicate higher canopy
    or surface water content. Sentinel-2 mapping: NIR = B8, SWIR1 = B11.
    """
    return _safe_normalised_diff(nir, swir1)


def ndvi(nir: np.ndarray, red: np.ndarray) -> np.ndarray:
    """Vegetation health: (NIR - Red) / (NIR + Red).

    Sentinel-2 mapping: NIR = B8, Red = B4.
    """
    return _safe_normalised_diff(nir, red)


def s1_to_db(linear_backscatter: np.ndarray) -> np.ndarray:
    """Convert Sentinel-1 GRD linear backscatter to decibels."""
    arr = np.asarray(linear_backscatter, dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(arr <= 0, np.nan, 10.0 * np.log10(arr))
    return out


def s1_vh_anomaly(vh_db: np.ndarray, baseline_db: float) -> np.ndarray:
    """Backscatter anomaly relative to a long-term baseline (in dB).

    A positive anomaly suggests wetter-than-average conditions; a negative
    anomaly suggests drying. The baseline should be computed per-AOI from a
    multi-year time series (e.g., 5-year monthly mean) before interpretation.
    """
    return np.asarray(vh_db, dtype=np.float64) - float(baseline_db)


# ---------------------------------------------------------------------------
# Composite hydration score
# ---------------------------------------------------------------------------

@dataclass
class HydrationStatus:
    """Container for a single AOI / time-step interpretation."""
    label: str           # one of: "wet", "stable", "drying", "unknown"
    score: float         # composite numeric score in [-1, 1]
    components: dict     # constituent values for transparency


def composite_hydration_score(
    ndmi_value: Optional[float],
    s1_vh_anomaly_db: Optional[float] = None,
    weights: tuple[float, float] = (0.6, 0.4),
) -> HydrationStatus:
    """Combine optical and radar signals into a single interpretable score.

    The optical NDMI and the radar VH anomaly are both rescaled to
    approximately [-1, 1] and combined via a weighted mean. Either input can
    be missing (e.g., NDMI unavailable due to clouds) — in that case the
    other signal carries full weight.

    Returns
    -------
    HydrationStatus
        Categorical label, numeric composite score, and the input components.
    """
    components: dict = {}
    parts: list[tuple[float, float]] = []  # (value, weight)

    if ndmi_value is not None and not np.isnan(ndmi_value):
        components["ndmi"] = float(ndmi_value)
        # NDMI is already on [-1, 1] for moisture interpretation.
        parts.append((float(ndmi_value), weights[0]))

    if s1_vh_anomaly_db is not None and not np.isnan(s1_vh_anomaly_db):
        components["s1_vh_anomaly_db"] = float(s1_vh_anomaly_db)
        # Squash a +/- 5 dB anomaly into roughly +/- 1 via tanh.
        squashed = float(np.tanh(s1_vh_anomaly_db / 3.0))
        parts.append((squashed, weights[1]))

    if not parts:
        return HydrationStatus(label="unknown", score=float("nan"), components=components)

    total_weight = sum(w for _, w in parts)
    score = sum(v * w for v, w in parts) / total_weight

    if score >= 0.2:
        label = "wet"
    elif score >= -0.05:
        label = "stable"
    else:
        label = "drying"

    return HydrationStatus(label=label, score=score, components=components)
