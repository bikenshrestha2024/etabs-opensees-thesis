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

from . import verified_source_values as _v

__all__ = [
    "confinement_effectiveness_rectangular", "effective_lateral_pressure",
    "confined_peak_strength", "confined_peak_strain", "ultimate_strain_energy_balance",
    "column_confinement_from_detailing", "rectangular_confinement_from_detailing",
    "confinement_effectiveness_circular", "effective_lateral_pressure_circular",
    "popovics_confined_stress", "ultimate_strain_numerical_energy_balance",
    "karthik_mander_core_parameters", "popovics1973_stress", "popovics1973_initial_modulus_ratio",
    "saatcioglu_razvi_envelope",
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

    [REF L031 Mander et al. (1988) Eq. (22), printed p. 1811]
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
    # Coefficients are read from the register (mander1988.fcc_c1..c3, Eq. 29), not retyped.
    return fco * (-_v.value("mander1988.fcc_c1") + _v.value("mander1988.fcc_c2") * math.sqrt(1.0 + _v.value("mander1988.fcc_c3") * r) - 2.0 * r)


def confined_peak_strain(unconfined_peak_strain, unconfined_strength, confined_strength):
    """Return eps_cc = eps_co [1 + 5 (f'cc/f'co - 1)].

    [REF Mander et al. (1988) Eq. 5] Strains are positive magnitudes (compression).
    """
    eco = _pos(unconfined_peak_strain, "unconfined_peak_strain")
    fco = _pos(unconfined_strength, "unconfined_strength")
    fcc = _pos(confined_strength, "confined_strength")
    if fcc < fco:
        raise ValueError("confined strength cannot be below the unconfined strength")
    return eco * (1.0 + _v.value("mander1988.peak_strain_factor") * (fcc / fco - 1.0))  # Eq. 5 factor from the register


def ultimate_strain_energy_balance(volumetric_hoop_ratio, hoop_yield_strength,
                                   hoop_ultimate_strain, confined_strength, *, coefficient, base_strain=0.004):
    """Return eps_cu = base_strain + coefficient * rho_s * fyh * eps_su / f'cc.

    [REF Mander et al. (1988) energy balance eqs. 59-64 (U_sf = 110 MJ/m3, U_co = 0.017 sqrt(f'co)
    MJ/m3; solved numerically, NOT this closed form); Paulay & Priestley (1992) closed form, which
    the 1988 paper does not print] ``coefficient`` is deliberately REQUIRED (no default): commonly
    quoted values are 1.4 (energy-balance estimate) and 0.6 (conservative lower
    bound). The caller must record which value and which source was adopted.
    ``volumetric_hoop_ratio`` is rho_s = rho_x + rho_y for rectangular hoops.
    The default base strain preserves the closed-form convention for existing callers.
    Reference adapters can supply the intercept from their own equation.
    No upper cap is applied here; apply the project's documented cap separately.
    """
    rho_s = _pos(volumetric_hoop_ratio, "volumetric_hoop_ratio")
    fyh = _pos(hoop_yield_strength, "hoop_yield_strength")
    esu = _pos(hoop_ultimate_strain, "hoop_ultimate_strain")
    fcc = _pos(confined_strength, "confined_strength")
    c = _pos(coefficient, "coefficient")
    return _pos(base_strain, "base_strain") + c * rho_s * fyh * esu / fcc


def column_confinement_from_detailing(*, width_mm, depth_mm, cover_mm, hoop_diameter_mm,
                                      hoop_spacing_mm, longitudinal_bar_diameter_mm,
                                      bars_per_side, legs_x, legs_y, fco_mpa, fyh_mpa,
                                      eps_co, hoop_ultimate_strain, ecu_coefficients):
    """Compose Mander quantities for the symmetric column template (mm and MPa).

    [REF Mander et al. (1988), rectangular confinement Eqs. 22–24]
    """
    return rectangular_confinement_from_detailing(
        width_mm=width_mm, depth_mm=depth_mm, cover_mm=cover_mm,
        hoop_diameter_mm=hoop_diameter_mm, hoop_spacing_mm=hoop_spacing_mm,
        longitudinal_bar_diameter_mm=longitudinal_bar_diameter_mm,
        bars_along_width=bars_per_side, bars_along_depth=bars_per_side,
        legs_x=legs_x, legs_y=legs_y, fco_mpa=fco_mpa, fyh_mpa=fyh_mpa,
        eps_co=eps_co, hoop_ultimate_strain=hoop_ultimate_strain,
        ecu_coefficients=ecu_coefficients,
    )


def rectangular_confinement_from_detailing(*, width_mm, depth_mm, cover_mm, hoop_diameter_mm,
                                           hoop_spacing_mm, longitudinal_bar_diameter_mm,
                                           bars_along_width, bars_along_depth, legs_x, legs_y,
                                           fco_mpa, fyh_mpa, eps_co, hoop_ultimate_strain, ecu_coefficients):
    """Compose Mander quantities for a rectangular section (mm and MPa).

    [REF Mander et al. (1988); composition of the functions in this module]
    ``cover_mm`` is the CLEAR cover to the OUTER face of the hoop. Bars sit
    at regular spacing along each face. Every bar is assumed
    engaged by a hoop leg or cross-tie (so each clear bar gap counts as a restrained
    gap). ``legs_x`` runs along x and is distributed across the hoop-centreline depth.
    ``legs_y`` runs along y and is distributed across the hoop-centreline width.
    Strength and strain use the smaller directional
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
    counts = [_pos(value, "perimeter bar count") for value in (bars_along_width, bars_along_depth)]
    if any(value < 2 or not value.is_integer() for value in counts):
        raise ValueError("Perimeter bar counts must be integers >= 2")
    n_width, n_depth = (int(value) for value in counts)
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
    gap_x = (b - 2.0 * inset) / (n_width - 1) - db
    gap_y = (d - 2.0 * inset) / (n_depth - 1) - db
    if gap_x < 0.0 or gap_y < 0.0:
        raise ValueError("longitudinal bars overlap")
    gaps = [gap_x] * (2 * (n_width - 1)) + [gap_y] * (2 * (n_depth - 1))
    n_bars = 2 * (n_width + n_depth) - 4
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


def confinement_effectiveness_circular(core_diameter, clear_spacing, longitudinal_ratio_core, *, spiral=True):
    """Return ke of a circular section, ke = (1 - s'/(2 ds)) / (1 - rho_cc) for spirals (Eq. 15) or its square for circular hoops (Eq. 14).

    [REF L031 Eqs. 14-15; reproduced for all 15 spiral columns of L032 Table 1 to the printed three digits, see
    tests/test_mander1988_observed_complete_20261204.py] ``core_diameter`` ds is measured between spiral bar centres, ``clear_spacing`` s' is the clear
    distance between spiral turns (pitch minus bar diameter), ``longitudinal_ratio_core`` is rho_cc = Ast / Acc. The result may exceed 1.0 when rho_cc
    is high (L032 Table 1 note e, unit 11: 1.002). Same units for ds and s'.
    """
    ds = _pos(core_diameter, "core_diameter")
    s = _nonneg(clear_spacing, "clear_spacing")
    rho = _nonneg(longitudinal_ratio_core, "longitudinal_ratio_core")
    if rho >= 1.0 or s >= 2.0 * ds:
        raise ValueError("rho_cc must be < 1 and s' < 2 ds")
    first = 1.0 - s / (2.0 * ds)
    return (first if spiral else first * first) / (1.0 - rho)


def effective_lateral_pressure_circular(ke, volumetric_hoop_ratio, hoop_yield_strength):
    """Return f'l = 0.5 ke rho_s fyh (Eq. 19) for a circular spiral or hoop (uniform pressure, Eqs. 16-18 give fl = 0.5 rho_s fyh before ke).

    [REF L031 Eqs. 16-19; reproduces the f'l column of L032 Table 1 within 1 percent] rho_s = 4 Asp / (ds s) is the volume ratio of transverse steel to
    confined core.
    """
    return 0.5 * _pos(ke, "ke") * _pos(volumetric_hoop_ratio, "volumetric_hoop_ratio") * _pos(hoop_yield_strength, "hoop_yield_strength")


def _popovics_stress_from_shape(e, fcc, ecc, r):
    """Evaluate the shared stress expression for previously validated inputs.

    Args:
        e, ecc: Positive-compression strains (dimensionless).
        fcc: Confined peak stress, in the caller's consistent stress unit.
        r: Shape parameter Ec / (Ec - Esec), dimensionless.

    Returns:
        Stress in the same unit as fcc.

    References:
        [REF L031 Eqs. 3, 4, 6, 8]
        [REF docs/source/components/sections/mander_confinement.py.md]

    Limitations:
        Private calculation only; callers validate inputs and retain the
        original floating-point expression and operation order.
    """
    x = e / ecc
    return fcc * x * r / (r - 1.0 + x ** r)


def popovics_confined_stress(strain, confined_strength, confined_peak_strain_value, elastic_modulus):
    """Return fc = f'cc x r / (r - 1 + x^r), x = eps/eps_cc, r = Ec / (Ec - Esec), Esec = f'cc / eps_cc (Eqs. 3, 4, 6, 8, monotonic quasi-static).

    [REF L031 Eqs. 3-8] Stress and modulus in one unit (MPa); strain positive in compression. The tangent modulus Ec is an input (the paper's Eq. 7
    value is 5000 sqrt(f'co) MPa, key mander1988.Ec_coeff); Ec must exceed Esec.
    """
    e = _nonneg(strain, "strain")
    fcc = _pos(confined_strength, "confined_strength")
    ecc = _pos(confined_peak_strain_value, "confined_peak_strain_value")
    ec = _pos(elastic_modulus, "elastic_modulus")
    esec = fcc / ecc
    if ec <= esec:
        raise ValueError("Ec must exceed Esec = f'cc / eps_cc")
    r = ec / (ec - esec)
    return _popovics_stress_from_shape(e, fcc, ecc, r)


def ultimate_strain_numerical_energy_balance(volumetric_hoop_ratio, unconfined_strength, confined_strength, confined_peak_strain_value, elastic_modulus,
                                             longitudinal_ratio_core=0.0, longitudinal_yield=0.0, longitudinal_modulus=200000.0, *,
                                             hoop_fracture_energy=None, unconfined_energy_coefficient=None, strain_limit=0.5):
    """Solve Eq. 64 for the strain eps_cu of first hoop fracture: Usf rho_s = int fc de + rho_cc int fsl de - Uco (MJ/m3 = MPa x strain).

    [REF L031 Eqs. 59-64; compared with the theoretical eps_cu columns of L032 Tables 2 and 4 in tests/test_mander1988_observed_complete_20261204.py]
    fc is the Popovics curve (``popovics_confined_stress``), fsl the longitudinal steel as elastic-perfectly-plastic (the paper does not print its
    steel curve), Uco = 0.017 sqrt(f'co) and Usf = 110 MJ/m3 (registry keys mander1988.Uco_coeff_MJ_per_m3 and mander1988.Usf_MJ_per_m3, both
    overridable). Bisection on the monotone left-minus-right balance; returns None if no root below ``strain_limit``.
    The validated material shape is reused within each quadrature sweep;
    every strain is still checked, with unchanged trapezoids, summation order,
    60 bisection iterations, source coefficients and no-root behavior.
    [REF docs/source/components/sections/mander_confinement.py.md]
    Documented deviations: for the 15 spiral columns the result is 1.01 to 1.15 times the printed theoretical value (mean 1.08, inputs rounded as printed);
    for the rectangular walls the printed rho_s = rho_x + rho_y gives about 2 times the printed value, while rho_s / 2 reproduces it (9 of 12 walls).
    The paper does not print how its rectangular values were obtained, so this function is not used for walls without that caveat.
    """
    if hoop_fracture_energy is None or unconfined_energy_coefficient is None:
        if hoop_fracture_energy is None:
            hoop_fracture_energy = _v.value("mander1988.Usf_MJ_per_m3")
        if unconfined_energy_coefficient is None:
            unconfined_energy_coefficient = _v.value("mander1988.Uco_coeff_MJ_per_m3")
    rho_s = _pos(volumetric_hoop_ratio, "volumetric_hoop_ratio")
    fco = _pos(unconfined_strength, "unconfined_strength")
    fcc = _pos(confined_strength, "confined_strength")
    ecc = _pos(confined_peak_strain_value, "confined_peak_strain_value")
    ec = _pos(elastic_modulus, "elastic_modulus")
    rho_cc = _nonneg(longitudinal_ratio_core, "longitudinal_ratio_core")
    fyl = _nonneg(longitudinal_yield, "longitudinal_yield")
    es = _pos(longitudinal_modulus, "longitudinal_modulus")
    target = _pos(hoop_fracture_energy, "hoop_fracture_energy") * rho_s + _pos(unconfined_energy_coefficient, "unconfined_energy_coefficient") * math.sqrt(fco)
    ey = fyl / es

    def work(eps):
        n = max(200, int(eps / 2.0e-5))
        h = eps / n
        total = 0.0
        prev = 0.0
        r = None
        for i in range(1, n + 1):  # trapezoid; fc(0) = 0
            e = _nonneg(i * h, "strain")
            if r is None:
                # These three material scalars were validated on entry.
                # Preserve first-point strain validation before the Ec check.
                esec = fcc / ecc
                if ec <= esec:
                    raise ValueError("Ec must exceed Esec = f'cc / eps_cc")
                r = ec / (ec - esec)
            cur = _popovics_stress_from_shape(e, fcc, ecc, r)
            total += 0.5 * (prev + cur) * h
            prev = cur
        steel = 0.5 * es * min(eps, ey) ** 2 + fyl * max(eps - ey, 0.0)
        return total + rho_cc * steel

    lo, hi = 1.0e-4, float(strain_limit)
    if work(hi) < target:
        return None
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if work(mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def karthik_mander_core_parameters(fc_mpa, confinement_ratio=1.0):
    """Return the Karthik and Mander (2011) Table 1 default control parameters for normal-weight concrete, as a comparison set (MPa, strain).

    [REF L061 Karthik and Mander 2011 doi:10.1061/(ASCE)ST.1943-541X.0000294 Table 1, p. 271] [REF docs/source/components/sections/mander_confinement.py.md]
    eps_co = 0.0015 + f'c/70000; eps_cc = eps_co [1 + 5 (K - 1)]; confined eps_cu = 5 eps_cc and f_cu = 12 + f'c (K - 1); unconfined (K = 1)
    eps_c1 = 0.0036 and f_c1 = 12 MPa; f't = 0.625 sqrt(f'c). Every coefficient comes from the register (karthik2011.*).
    ``confinement_ratio`` K = f'cc/f'c must be >= 1. The rule eps_cu = 5 eps_cc is a different rule from the Mander energy balance
    (``ultimate_strain_numerical_energy_balance``): this function is a comparison set, it is not applied to any section and no
    default of the project model reads it.
    """
    fc = _pos(fc_mpa, "fc_mpa")
    k = float(confinement_ratio)
    if k < 1.0:
        raise ValueError("confinement_ratio K must be >= 1")
    eps_co = _v.value("karthik2011.eps_co_base") + fc / _v.value("karthik2011.eps_co_fc_divisor")
    eps_cc = eps_co * (1.0 + _v.value("karthik2011.eps_cc_factor") * (k - 1.0))
    if k == 1.0:
        eps_cu, f_cu = _v.value("karthik2011.eps_c1"), _v.value("karthik2011.fc1", "MPa")
    else:
        eps_cu, f_cu = _v.value("karthik2011.eps_cu_over_eps_cc") * eps_cc, _v.value("karthik2011.fc1", "MPa") + fc * (k - 1.0)
    return {"eps_co": eps_co, "eps_cc": eps_cc, "eps_cu": eps_cu, "f_cc_mpa": k * fc, "f_cu_mpa": f_cu,
            "f_t_mpa": _v.value("karthik2011.ft_coeff") * fc ** 0.5}


def popovics1973_stress(strain, fc_mpa):
    """Return f = f0 (e/e0) n / (n - 1 + (e/e0)^n) for normal-weight concrete from f0 alone (Popovics 1973 Eqs. 2, 3 and 6; stress in MPa).

    [REF L065 Popovics 1973 Cement and Concrete Research 3(5) 583-599, doi:10.1016/0008-8846(73)90096-3, Eqs. 2, 3, 6] [REF docs/source/components/sections/mander_confinement.py.md]
    n = 0.4e-3 f0 + 1 and e0 = 2.7e-4 f0^(1/4) with f0 in psi (the paper's units; converted once in the register accessors popovics1973_n and
    popovics1973_eps0). A strength-only estimate for unconfined normal-weight concrete; a comparison curve, not applied to any section.
    """
    e = _nonneg(strain, "strain")
    fc = _pos(fc_mpa, "fc_mpa")
    n = _v.popovics1973_n(fc)
    x = e / _v.popovics1973_eps0(fc)
    return fc * x * n / (n - 1.0 + x ** n)


def popovics1973_initial_modulus_ratio(fc_mpa):
    """Return E/Eo = 1 + 2500/f0 (f0 in psi), the initial-slope ratio n/(n - 1) of Popovics 1973 Eq. 9.

    [REF L065 Popovics 1973 Eq. 9] [REF docs/source/components/sections/mander_confinement.py.md]
    Eo = f0/e0 is the secant modulus at the peak; with this ratio ``popovics_confined_stress`` reproduces ``popovics1973_stress``.
    """
    f0_psi = _pos(fc_mpa, "fc_mpa") * 145.0377377
    return 1.0 + _v.value("popovics1973.E_over_Eo_numerator_psi") / f0_psi


def saatcioglu_razvi_envelope(unconfined_strength, effective_pressure, unconfined_peak_strain=0.002, volumetric_ratio=None):
    """Return the Saatcioglu and Razvi (1992) confined-concrete envelope points for a given equivalent uniform pressure f_le (MPa, strain).

    [REF L075 Saatcioglu and Razvi 1992 J. Struct. Eng. 118(6) 1590-1607, doi:10.1061/(ASCE)0733-9445(1992)118:6(1590), Eqs. 4, 5, 12, 13, 14, Fig. 7]
    [REF docs/source/components/sections/mander_confinement.py.md]
    f'cc = f'co + k1 f_le with k1 = 6.7 f_le^-0.17 (Eqs. 4, 5); K = k1 f_le / f'co; eps1 = eps01 (1 + 5 K) (Eqs. 12, 13); residual stress
    0.2 f'cc (Fig. 7). If ``volumetric_ratio`` (the paper's Eq. 15 reinforcement ratio, caller-supplied) is given, eps85 = 260 rho eps1 + 0.0038
    (Eq. 14, slow loading). ``effective_pressure`` is the paper's f_le (its own k2-reduced equivalent pressure), NOT Mander's f'l, so the two
    strengths are comparable only for the same stated pressure. All coefficients come from the register (saatcioglu1992.*). Comparison tool: not
    applied to any section, and the project's column core residual still uses the Scott value.
    """
    fco = _pos(unconfined_strength, "unconfined_strength")
    fle = _pos(effective_pressure, "effective_pressure")
    eps01 = _pos(unconfined_peak_strain, "unconfined_peak_strain")
    fcc = _v.saatcioglu1992_fcc(fco, fle)
    k = (fcc - fco) / fco
    eps1 = eps01 * (1.0 + _v.value("saatcioglu1992.peak_strain_factor") * k)
    out = {"fcc": fcc, "K": k, "eps1": eps1, "residual_stress": _v.value("saatcioglu1992.residual_over_fcc") * fcc, "eps85": None}
    if volumetric_ratio is not None:
        out["eps85"] = (_v.value("saatcioglu1992.eps85_rho_coeff") * _nonneg(volumetric_ratio, "volumetric_ratio") * eps1
                        + _v.value("saatcioglu1992.eps085_slow"))
    return out
