"""Bosco, Ghersi and Leanza (2008): confined ultimate strain, tension shift, plastic hinge width and member stiffness relations (L071).

[REF L071 Bosco, Ghersi and Leanza, 14th WCEE, Beijing 2008, paper 14_08-02-0067, eqs. 3.1, 5.1, 6.1, 7.1, Secs. 3, 5-7]
[REF components/sections/verified_source_values.py (register keys bosco2008.*)]
[REF docs/source/components/sections/bosco2008_rc_member_stiffness.py.md]

REFERENCE_ONLY. The paper builds a fibre M-chi / cantilever F-delta model of Italian/Eurocode beams and columns (C20/25, B450C,
mean strengths) to show cracked secant stiffness; its numbers are not calibrated for the NBC 105:2025 building. Eq. 3.1 is the same
closed form as mander_confinement.ultimate_strain_energy_balance (delegated, not duplicated) with eps_shu = 0.10 for the hoops; the
longitudinal-bar strain limit in its examples is 0.04 (a separate quantity). L_SP = 0.022 fy db is the same coefficient as the NZ
Assessment Guideline value of Shegay et al. 2019 (register key shegay2019.nz.Lp.sp_coeff, read by wall_deformation_capacity.nz_lsp); this module reads its own L071 key.
"""
from __future__ import annotations

import math

from components.sections import verified_source_values as vsv
from components.sections.mander_confinement import ultimate_strain_energy_balance

__all__ = ["confined_ultimate_strain", "strain_penetration_length", "plastic_hinge_width", "tension_shift",
           "beam_moment_rotation", "column_drift", "conventional_beam_stiffness", "conventional_column_stiffness"]

_P = "bosco2008."


def _k(name: str) -> float:
    return vsv.value(_P + name)


def _pos(x: float, name: str) -> float:
    x = float(x)
    if not math.isfinite(x) or x <= 0.0:
        raise ValueError(f"{name} must be positive and finite")
    return x


def confined_ultimate_strain(rho_v: float, fyh_mpa: float, fcc_mpa: float, eps_shu: float | None = None) -> float:
    """Eq. 3.1: eps_cu = 0.004 + 1.4 rho_v fyh eps_shu / f'cc with eps_shu = 0.10 unless given.

    Delegates to mander_confinement.ultimate_strain_energy_balance with the registered L071 intercept and coefficient.
    [REF L071 eq. 3.1, p. 3; docs/source/components/sections/bosco2008_rc_member_stiffness.py.md]
    """
    esu = _k("hoop.eps_shu") if eps_shu is None else eps_shu
    return ultimate_strain_energy_balance(rho_v, fyh_mpa, esu, fcc_mpa,
                                          coefficient=_k("ecu.coeff"), base_strain=_k("ecu.base"))


def strain_penetration_length(fy_mpa: float, db: float) -> float:
    """L_SP = 0.022 fy db (fy in MPa; result in the unit of db). [REF L071 Sec. 5, p. 5; docs/source/components/sections/bosco2008_rc_member_stiffness.py.md]"""
    return _k("Lsp.coeff") * _pos(fy_mpa, "fy") * _pos(db, "db")


def plastic_hinge_width(l: float, fy_mpa: float, db: float) -> float:
    """Eq. 5.1: L_P = 0.05 l + L_SP, l = distance from the critical section to contraflexure (same unit as db).
    [REF L071 eq. 5.1, p. 6; docs/source/components/sections/bosco2008_rc_member_stiffness.py.md]"""
    return _k("Lp.l_coeff") * _pos(l, "l") + strain_penetration_length(fy_mpa, db)


def tension_shift(z: float, theta_rad: float) -> float:
    """dz = 0.5 z cot(theta), theta the strut slope in radians (0 < theta < pi/2). [REF L071 Sec. 5, p. 5; docs/source/components/sections/bosco2008_rc_member_stiffness.py.md]"""
    if not 0.0 < theta_rad < math.pi / 2.0:
        raise ValueError("theta must lie in (0, pi/2) radians")
    return _k("tension_shift.coeff") * _pos(z, "z") / math.tan(theta_rad)


def beam_moment_rotation(force: float, delta: float, span: float) -> tuple:
    """Eq. 6.1: beam of span L with equal end rotations from the cantilever of length L/2: M = (L/2) F, phi = 2 delta / L.
    [REF L071 eq. 6.1, p. 6; docs/source/components/sections/bosco2008_rc_member_stiffness.py.md]"""
    span = _pos(span, "span")
    return span / 2.0 * force, 2.0 * delta / span


def column_drift(delta: float) -> float:
    """Eq. 7.1: column of height h with fixed ends from the cantilever of length h/2: Delta = 2 delta. [REF L071 eq. 7.1, p. 7; docs/source/components/sections/bosco2008_rc_member_stiffness.py.md]"""
    return 2.0 * delta


def conventional_beam_stiffness(ec: float, ig: float, span: float) -> float:
    """Kg = 6 Ec Ig / L (moment per rotation). [REF L071 Sec. 6, p. 6; docs/source/components/sections/bosco2008_rc_member_stiffness.py.md]"""
    return _k("Kg.beam_coeff") * _pos(ec, "Ec") * _pos(ig, "Ig") / _pos(span, "span")


def conventional_column_stiffness(ec: float, ig: float, height: float) -> float:
    """Kg = 12 Ec Ig / h^3 (shear per drift). [REF L071 Sec. 7, p. 7; docs/source/components/sections/bosco2008_rc_member_stiffness.py.md]"""
    return _k("Kg.column_coeff") * _pos(ec, "Ec") * _pos(ig, "Ig") / _pos(height, "height") ** 3
