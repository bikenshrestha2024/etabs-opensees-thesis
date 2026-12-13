"""Reference-only helpers for the L130-L148 upload set (2026-12-09): Nepal hazard and Gorkha ground motion, collapse risk, outrigger-soil interaction.

Every number comes from ``verified_source_values``; nothing here is an NBC 105:2025 value, a model default or an engineering acceptance.
Verdict gate: SOURCE_CHECKED only.
"""
from __future__ import annotations

import math

from . import verified_source_values as _v

_SOILS = ("hard", "medium", "soft")


def _soil(soil: str) -> str:
    if soil not in _SOILS:
        raise ValueError(f"soil must be one of {_SOILS}, got {soil!r}")
    return soil


def parajuli2021_pga_range_g(soil: str) -> tuple[float, float]:
    """[REF L131] Nepal-wide PGA range (g) printed in the abstract for hard, medium or soft soil."""
    s = _soil(soil)
    return _v.value(f"parajuli2021.pga.{s}_min"), _v.value(f"parajuli2021.pga.{s}_max")


def parajuli2021_sa_max_g(soil: str) -> float:
    """[REF L131] Maximum spectral acceleration (g) printed in the abstract for the soil class."""
    return _v.value(f"parajuli2021.sa.max_{_soil(soil)}")


def ram2013_bedrock_pga_range_g(prob_in_50_years_percent: int) -> tuple[float, float]:
    """[REF L133] Bedrock PGA range (g) for 63, 10 or 2 percent probability of exceedance in 50 years."""
    if prob_in_50_years_percent not in (63, 10, 2):
        raise ValueError("prob_in_50_years_percent must be 63, 10 or 2")
    k = f"ram2013.pga{prob_in_50_years_percent}"
    return _v.value(k + ".min"), _v.value(k + ".max")


def shen2022_basin_period_band_s() -> tuple[float, float]:
    """[REF L130] Kathmandu-basin horizontal amplification band converted from Hz to a period band (s): T = 1/f."""
    f_lo, f_hi = _v.value("shen2022.basin.amp_f_min"), _v.value("shen2022.basin.amp_f_max")
    return 1.0 / f_hi, 1.0 / f_lo


def kubo2016_observed_period_band_s() -> tuple[float, float]:
    """[REF L148] Predominant period band (s) of the strong motions observed in the Kathmandu basin."""
    return _v.value("kubo2016.observed_period_min"), _v.value("kubo2016.observed_period_max")


def moment_magnitude_from_m0_Nm(m0_newton_metre: float) -> float:
    """[REF L148] Hanks-Kanamori Mw = (2/3)(log10 M0 - 9.1) with M0 in N*m; used to cross-check the printed Gorkha Mw."""
    if m0_newton_metre <= 0:
        raise ValueError("seismic moment must be positive")
    return (2.0 / 3.0) * (math.log10(m0_newton_metre) - 9.1)


def varum2018_collapsed_share() -> float:
    """[REF L143] Collapsed share of (collapsed + partly damaged) residential buildings, Gorkha 2015."""
    c, p = _v.value("varum2018.loss.collapsed"), _v.value("varum2018.loss.partly_damaged")
    return c / (c + p)


def annual_rate_from_return_period(return_period_years: float) -> float:
    """[REF L139] Annual frequency = 1 / return period (years)."""
    if return_period_years <= 0:
        raise ValueError("return period must be positive")
    return 1.0 / return_period_years


def budak2022_margin_over_mce() -> float:
    """[REF L139] Ratio of the partial-collapse motion return period to the MCE return period (a hazard-level margin, not a capacity margin)."""
    return _v.value("budak2022.collapse.partial_rp") / _v.value("budak2022.rp.mce")


def odabasi2021_mean_below_tolerable() -> bool:
    """[REF L140] True when the average collapse rate printed by the paper is below its tolerable rate, even though many cases exceed it."""
    return _v.value("odabasi2021.mafc_mean") < _v.value("odabasi2021.mafc_tolerable")


def azzam2026_drift_reduction(outrigger_levels: int) -> float:
    """[REF L142] Top-drift reduction fraction for 1, 2 or 3 outrigger levels, recomputed from the printed drifts at cu = 40 kN/m2 (static analysis)."""
    if outrigger_levels not in (1, 2, 3):
        raise ValueError("outrigger_levels must be 1, 2 or 3")
    d0 = _v.value("azzam2026.drift.top_no_outrigger")
    d = _v.value(f"azzam2026.drift.top_{outrigger_levels}_level" + ("" if outrigger_levels == 1 else "s"))
    return (d0 - d) / d0


def azzam2026_single_level_reductions() -> dict[str, float]:
    """[REF L142] Single-level outrigger drift reduction by position (cu = 80 kN/m2): 1/3 H, 2/3 H and top."""
    return {"one_third": _v.value("azzam2026.drift.red_single_third"),
            "two_thirds": _v.value("azzam2026.drift.red_single_twothirds"),
            "top": _v.value("azzam2026.drift.red_single_top")}


def koketsu2024_m0_from_area_Nm(rupture_area_km2: float) -> float:
    """[REF L149] Seismic moment (N*m) from the crustal scaling S[km2] = c * M0[N*m]^(2/3), c = 1.035e-10 (Eq. 1)."""
    if rupture_area_km2 <= 0:
        raise ValueError("rupture area must be positive")
    return (rupture_area_km2 / _v.value("koketsu2024.scaling.coefficient")) ** 1.5
