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
    "column_confinement_from_detailing",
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

    [REF Mander et al. (1988) Eq. 29, read in primary 2026-12-02] This closed form is the paper's
    equal-lateral-pressure (circular) case; for rectangular sections with unequal f'lx, f'ly the
    paper reads f'cc from the multiaxial chart of its Fig. 4, so applying this form to the smaller
    pressure is a documented conservative simplification, not the paper's rectangular procedure.
    ``effective_pressure`` >= 0, same units as f'co.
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

    [REF Mander et al. (1988) energy balance eqs. 59-64 (U_sf = 110 MJ/m3, U_co = 0.017 sqrt(f'co)
    MJ/m3; solved numerically, NOT this closed form); Paulay & Priestley (1992) closed form, which
    the 1988 paper does not print] ``coefficient`` is deliberately REQUIRED (no default): commonly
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


def column_confinement_from_detailing(*, width_mm, depth_mm, cover_mm, hoop_diameter_mm,
                                      hoop_spacing_mm, longitudinal_bar_diameter_mm,
                                      bars_per_side, legs_x, legs_y, fco_mpa, fyh_mpa,
                                      eps_co, hoop_ultimate_strain, ecu_coefficients):
    """Compose the Mander quantities for a rectangular column from a detailing description.

    [REF Mander et al. (1988); composition of the functions in this module] Units: mm
    and MPa. ``cover_mm`` is the CLEAR cover to the OUTER face of the hoop. Bars sit
    on a regular perimeter grid of ``bars_per_side`` per face; EVERY bar is assumed
    engaged by a hoop leg or cross-tie (so each clear bar gap counts as a restrained
    gap) and ``legs_x``/``legs_y`` are the numbers of hoop legs crossing a section
    plane in each direction. Strength and strain use the smaller directional
    pressure (see module docstring). ``ecu_coefficients`` is a required tuple of the
    explicit eps_cu coefficients to report; none is chosen here. Returns a dict of
    inputs and results; the values are CANDIDATE inputs, never a calibration.
    """
    b = _pos(width_mm, "width_mm")
    d = _pos(depth_mm, "depth_mm")
    cover = _nonneg(cover_mm, "cover_mm")
    dh = _pos(hoop_diameter_mm, "hoop_diameter_mm")
    s = _pos(hoop_spacing_mm, "hoop_spacing_mm")
    db = _pos(longitudinal_bar_diameter_mm, "longitudinal_bar_diameter_mm")
    if isinstance(bars_per_side, bool) or int(bars_per_side) != bars_per_side or bars_per_side < 2:
        raise ValueError("bars_per_side must be an integer >= 2")
    n_side = int(bars_per_side)
    lx = _pos(legs_x, "legs_x")
    ly = _pos(legs_y, "legs_y")
    fco = _pos(fco_mpa, "fco_mpa")
    fyh = _pos(fyh_mpa, "fyh_mpa")
    if not ecu_coefficients:
        raise ValueError("ecu_coefficients must list at least one explicit coefficient")
    bc = b - 2.0 * cover - dh          # hoop centreline width
    dc = d - 2.0 * cover - dh
    if bc <= 0.0 or dc <= 0.0 or s <= dh:
        raise ValueError("cover/hoop geometry leaves no core or no clear hoop spacing")
    inset = cover + dh + db / 2.0
    gap_x = (b - 2.0 * inset) / (n_side - 1) - db
    gap_y = (d - 2.0 * inset) / (n_side - 1) - db
    if gap_x < 0.0 or gap_y < 0.0:
        raise ValueError("longitudinal bars overlap")
    gaps = [gap_x] * (2 * (n_side - 1)) + [gap_y] * (2 * (n_side - 1))
    n_bars = 4 * (n_side - 1)
    rho_cc = n_bars * math.pi * db * db / 4.0 / (bc * dc)
    ke = confinement_effectiveness_rectangular(bc, dc, s - dh, gaps, rho_cc)
    ah = math.pi * dh * dh / 4.0
    rho_x = lx * ah / (s * dc)
    rho_y = ly * ah / (s * bc)
    fl = effective_lateral_pressure(ke, rho_x, rho_y, fyh)
    fcc = confined_peak_strength(fco, fl)
    ecc = confined_peak_strain(eps_co, fco, fcc)
    ecu = {str(c): ultimate_strain_energy_balance(rho_x + rho_y, fyh, hoop_ultimate_strain,
                                                  fcc, coefficient=c)
           for c in ecu_coefficients}
    return {"core_width_centreline_mm": bc, "core_depth_centreline_mm": dc,
            "clear_bar_gap_x_mm": gap_x, "clear_bar_gap_y_mm": gap_y,
            "bar_count": n_bars, "rho_cc": rho_cc, "ke": ke,
            "rho_x": rho_x, "rho_y": rho_y, "effective_lateral_pressure_mpa": fl,
            "fcc_mpa": fcc, "fcc_over_fco": fcc / fco, "eps_cc": ecc,
            "eps_cu_by_coefficient": ecu}
