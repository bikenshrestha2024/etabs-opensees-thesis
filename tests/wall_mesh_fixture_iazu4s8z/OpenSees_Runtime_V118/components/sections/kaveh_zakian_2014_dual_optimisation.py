"""Kaveh and Zakian (2014): cost and constraint relations of the charged-system-search optimisation of RC shear wall-frame dual systems (L052).

[REF L052 Kaveh and Zakian, KSCE J. Civ. Eng. 18(7) 2181-2190 (2014), doi:10.1007/s12205-014-0640-x, eqs. 3, 7-9, 13, 16-17, 20, Tables 1, 4]
[REF components/sections/verified_source_values.py (register keys kaveh2014.*)]
[REF docs/source/components/sections/kaveh_zakian_2014_dual_optimisation.py.md]

CONTEXT ONLY (REFERENCE_ONLY). The paper sizes a 20-storey ACI 318-11 / ASCE 7-10 dual system for minimum cost under linear equivalent
static analysis in OpenSees; it holds no nonlinear material or element value and no NBC 105:2025 provision. The CSS algorithm itself
(Kaveh and Talatahari 2010) is not implemented. Eq. 8 prints the capacity point OA with demand symbols (phi Pu, phi Mu); read literally
g1 would be 1/phi - 1 for every load, so ``column_strength_constraint`` takes the interaction-curve point A as input (documented
discrepancy kaveh2014.discrepancy.eq8_capacity_point).
"""
from __future__ import annotations

import math
from typing import Iterable

from components.sections import verified_source_values as vsv

__all__ = ["penalty_factor", "column_strength_constraint", "flange_demands", "flange_tension_capacity", "flange_compression_capacity",
           "strong_column_constraint", "positive_moment_constraint", "wall_web_length", "shear_wall_cost"]

_P = "kaveh2014."


def _k(name: str) -> float:
    return vsv.value(_P + name)


def penalty_factor(constraint_values: Iterable[float], *, minimum_constraints: Iterable[float] = ()) -> float:
    """Eq. 7: f_penalty = (1 + kappa1 nu)^kappa2, with nu the sum of constraint violations.

    Pass g <= 0 checks such as column strength in ``constraint_values``.
    Pass g >= 0 checks such as strong-column and positive-moment margins in ``minimum_constraints``.
    [REF L052 eq. 7, p. 2185; docs/source/components/sections/kaveh_zakian_2014_dual_optimisation.py.md]"""
    nu = sum(max(0.0, float(g)) for g in constraint_values)
    nu += sum(max(0.0, -float(g)) for g in minimum_constraints)
    return (1.0 + _k("penalty.kappa1") * nu) ** _k("penalty.kappa2")


def column_strength_constraint(pu: float, mu: float, pa: float, ma: float) -> float:
    """Eqs. 8-9: g1 = Lu/La - 1 <= 0, Lu = |OB| of the demand (Pu, Mu), La = |OA| of the design-capacity point (phi Pn, phi Mn) on the
    same ray. The caller supplies A; see the module note on the printed eq. 8. [REF L052 eqs. 8-9, p. 2185; docs/source/components/sections/kaveh_zakian_2014_dual_optimisation.py.md]"""
    la = math.hypot(pa, ma)
    if la <= 0.0:
        raise ValueError("capacity point A must not be the origin")
    lu = math.hypot(pu, mu)
    if not math.isfinite(lu) or not math.isfinite(la):
        raise ValueError("demand and capacity points must be finite")
    if lu > 0.0:
        u_p, u_m = pu / lu, mu / lu
        a_p, a_m = pa / la, ma / la
        if abs(u_p * a_m - u_m * a_p) > 1e-9 or u_p * a_p + u_m * a_m <= 0.0:
            raise ValueError("A must lie on the same ray as OB")
    return lu / la - 1.0


def flange_demands(mu: float, pu: float, z: float) -> tuple:
    """Eq. 16: Tu = Mu/z, Cu = Pu + Mu/z (wall moment converted to a flange couple, z = distance between flange centres; Pu as printed).
    [REF L052 eq. 16, p. 2185; docs/source/components/sections/kaveh_zakian_2014_dual_optimisation.py.md]"""
    if z <= 0:
        raise ValueError("z must be positive")
    return mu / z, pu + mu / z


def flange_tension_capacity(as_mm2: float, fy_mpa: float) -> float:
    """Eq. 17: Tua = phi_t As fy (phi_t = 0.90), N for mm2 and MPa. [REF L052 eq. 17, p. 2185; docs/source/components/sections/kaveh_zakian_2014_dual_optimisation.py.md]"""
    return _k("phi.tension") * as_mm2 * fy_mpa


def flange_compression_capacity(ag_mm2: float, as_mm2: float, fc_mpa: float, fy_mpa: float) -> float:
    """Eq. 17: Cua = phi_c [0.85 f'c (Ag - As) + As fy] (phi_c = 0.65), N for mm2 and MPa. The same form gives the column database
    phiP0 of Table 1. [REF L052 eq. 17, p. 2185, Table 1; docs/source/components/sections/kaveh_zakian_2014_dual_optimisation.py.md]"""
    if as_mm2 < 0 or ag_mm2 <= as_mm2:
        raise ValueError("need 0 <= As < Ag")
    return _k("phi.compression") * (_k("eq17.concrete_factor") * fc_mpa * (ag_mm2 - as_mm2) + as_mm2 * fy_mpa)


def strong_column_constraint(sum_mnc: float, sum_mnb: float) -> float:
    """Eq. 20: g14 = sum Mnc / (1.2 sum Mnb) - 1 >= 0. [REF L052 eq. 20, p. 2186; docs/source/components/sections/kaveh_zakian_2014_dual_optimisation.py.md]"""
    if sum_mnb <= 0:
        raise ValueError("sum_mnb must be positive")
    return sum_mnc / (_k("scwb.factor") * sum_mnb) - 1.0


def positive_moment_constraint(rho_compression: float, rho_tension: float) -> float:
    """Eq. 13: g8 = rho' / (0.5 rho) - 1 >= 0. [REF L052 eq. 13, p. 2185; docs/source/components/sections/kaveh_zakian_2014_dual_optimisation.py.md]"""
    if rho_tension <= 0:
        raise ValueError("rho_tension must be positive")
    return rho_compression / (_k("beam.positive_over_negative") * rho_tension) - 1.0


def wall_web_length(tf: float, lw: float | None = None) -> float:
    """hw = lw - 2 tf from lw = hw + 2 tf (lw = 6.0 m in the paper). [REF L052 Sec. 3.3, p. 2183; docs/source/components/sections/kaveh_zakian_2014_dual_optimisation.py.md]"""
    lw = _k("wall.length") if lw is None else lw
    hw = lw - 2.0 * tf
    if hw <= 0:
        raise ValueError("flanges longer than the wall")
    return hw


def shear_wall_cost(*, m1: int, m2: int, asf: float, asw: float, hw: float, tw: float, bf: float, tf: float, height: float,
                    lw: float | None = None, ssh: float) -> float:
    """Eq. 3 as printed (m, m2, USD): [(2 m1 Asf + m2 Asw) Hw + 2 lw m3 Asw] gamma_s UCs + [2 bf tf + hw tw - 2 m1 Asf - m2 Asw] Hw UCc,
    m3 = Int(Hw/Ssh). Formwork is eq. 4, not included. [REF L052 eqs. 3-4, p. 2184; docs/source/components/sections/kaveh_zakian_2014_dual_optimisation.py.md]"""
    lw = _k("wall.length") if lw is None else lw
    m3 = int(math.floor(height / ssh + 1e-9))
    steel_volume = (2 * m1 * asf + m2 * asw) * height + 2.0 * lw * m3 * asw
    concrete_volume = (2.0 * bf * tf + hw * tw - 2 * m1 * asf - m2 * asw) * height
    return steel_volume * _k("steel.density") * _k("cost.steel") + concrete_volume * _k("cost.concrete")
