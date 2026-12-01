"""Mander confined-concrete parameters for rectangular RC fibre sections (pure Python).

[REF Mander, Priestley & Park (1988), J. Struct. Eng. 114(8):1804-1826,
DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804)] Confined peak strength, the
corresponding strain and the effective-confinement coefficient for a
rectangular hoop section.

The functions are input-driven calculators. They carry NO project reinforcement
and are NOT applied automatically to any ETABS/OpenSees section: the caller must
supply the real hoop, bar and cover data from the verified source model. A
returned value is a candidate fibre-material input, not a calibrated material and
not an NBC 105:2025 / Annex A detailing check.

Units: strengths in one consistent stress unit (MPa recommended); lengths in one
consistent length unit (m recommended); strains dimensionless.

Simplification (documented, conservative): Mander's five-parameter multiaxial
surface for unequal lateral pressures is NOT implemented. The equal-pressure
strength expression is evaluated with the SMALLER of the two effective lateral
confining pressures, which cannot over-estimate the confined strength.
"""
from __future__ import annotations

import math
from typing import Sequence

__all__ = [
    "confinement_effectiveness_rectangular", "effective_lateral_pressure",
    "confined_peak_strength", "confined_peak_strain", "ultimate_strain_energy_balance",
]


def _pos(value, name):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a positive finite number")
    try:
        x = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a positive finite number") from exc
    if not math.isfinite(x) or x <= 0.0:
        raise ValueError(f"{name} must be a positive finite number")
    return x


def _nonneg(value, name):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a non-negative finite number")
    try:
        x = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a non-negative finite number") from exc
    if not math.isfinite(x) or x < 0.0:
        raise ValueError(f"{name} must be a non-negative finite number")
    return x


def confinement_effectiveness_rectangular(core_width, core_depth, clear_hoop_spacing,
                                          clear_bar_spacings: Sequence[float],
                                          longitudinal_ratio_core):
    """Return ke for a rectangular hoop section.

    [REF Mander et al. (1988) Eq. 2.1-2.2 form]
    ke = (1 - sum(w'^2)/(6 bc dc)) (1 - s'/(2 bc)) (1 - s'/(2 dc)) / (1 - rho_cc)

    ``core_width``/``core_depth`` (bc, dc) are measured to hoop centrelines,
    ``clear_hoop_spacing`` is s' (clear between hoops), ``clear_bar_spacings`` are
    ALL clear distances w' between adjacent longitudinal bars around the perimeter
    (each restrained by a hoop or cross-tie corner), and ``longitudinal_ratio_core``
    is rho_cc = Ast / (bc dc) with 0 <= rho_cc < 1.
    """
    bc = _pos(core_width, "core_width")
    dc = _pos(core_depth, "core_depth")
    s = _nonneg(clear_hoop_spacing, "clear_hoop_spacing")
    rho = _nonneg(longitudinal_ratio_core, "longitudinal_ratio_core")
    gaps = [_nonneg(w, "clear_bar_spacing") for w in clear_bar_spacings]
    if not gaps:
        raise ValueError("clear_bar_spacings must list every perimeter gap")
    if rho >= 1.0 or s >= 2.0 * min(bc, dc):
        raise ValueError("rho_cc must be < 1 and s' < 2*min(bc, dc)")
    arch_plan = 1.0 - sum(w * w for w in gaps) / (6.0 * bc * dc)
    if arch_plan <= 0.0:
        raise ValueError("bar spacings too large: plan arching term is not positive")
    ke = arch_plan * (1.0 - s / (2.0 * bc)) * (1.0 - s / (2.0 * dc)) / (1.0 - rho)
    return ke


def effective_lateral_pressure(ke, transverse_area_ratio_x, transverse_area_ratio_y,
                               hoop_yield_strength):
    """Return the smaller effective lateral pressure min(ke*rho_x, ke*rho_y)*fyh.

    [REF Mander et al. (1988)] rho_x = Asx/(s dc), rho_y = Asy/(s bc) are the
    transverse steel ratios in the two directions. The smaller value is returned
    deliberately (conservative; see module docstring).
    """
    k = _pos(ke, "ke")
    rx = _nonneg(transverse_area_ratio_x, "transverse_area_ratio_x")
    ry = _nonneg(transverse_area_ratio_y, "transverse_area_ratio_y")
    fyh = _pos(hoop_yield_strength, "hoop_yield_strength")
    return k * min(rx, ry) * fyh


def confined_peak_strength(unconfined_strength, effective_pressure):
    """Return f'cc = f'co (-1.254 + 2.254 sqrt(1 + 7.94 f'l/f'co) - 2 f'l/f'co).

    [REF Mander et al. (1988) Eq. 17] ``effective_pressure`` >= 0, same units as f'co.
    """
    fco = _pos(unconfined_strength, "unconfined_strength")
    fl = _nonneg(effective_pressure, "effective_pressure")
    r = fl / fco
    return fco * (-1.254 + 2.254 * math.sqrt(1.0 + 7.94 * r) - 2.0 * r)


def confined_peak_strain(unconfined_peak_strain, unconfined_strength, confined_strength):
    """Return eps_cc = eps_co [1 + 5 (f'cc/f'co - 1)].

    [REF Mander et al. (1988) Eq. 5] Strains are positive magnitudes (compression).
    """
    eco = _pos(unconfined_peak_strain, "unconfined_peak_strain")
    fco = _pos(unconfined_strength, "unconfined_strength")
    fcc = _pos(confined_strength, "confined_strength")
    if fcc < fco:
        raise ValueError("confined strength cannot be below the unconfined strength")
    return eco * (1.0 + 5.0 * (fcc / fco - 1.0))


def ultimate_strain_energy_balance(volumetric_hoop_ratio, hoop_yield_strength,
                                   hoop_ultimate_strain, confined_strength, *, coefficient):
    """Return eps_cu = 0.004 + coefficient * rho_s * fyh * eps_su / f'cc.

    [REF Mander et al. (1988) energy-balance concept; Paulay & Priestley (1992)
    closed form] ``coefficient`` is deliberately REQUIRED (no default): commonly
    quoted values are 1.4 (energy-balance estimate) and 0.6 (conservative lower
    bound). The caller must record which value and which source was adopted.
    ``volumetric_hoop_ratio`` is rho_s = rho_x + rho_y for rectangular hoops.
    No upper cap is applied here; apply the project's documented cap separately.
    """
    rho_s = _pos(volumetric_hoop_ratio, "volumetric_hoop_ratio")
    fyh = _pos(hoop_yield_strength, "hoop_yield_strength")
    esu = _pos(hoop_ultimate_strain, "hoop_ultimate_strain")
    fcc = _pos(confined_strength, "confined_strength")
    c = _pos(coefficient, "coefficient")
    return 0.004 + c * rho_s * fyh * esu / fcc
