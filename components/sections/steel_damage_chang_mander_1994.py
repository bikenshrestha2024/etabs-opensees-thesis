"""Reinforcing-steel damage, fracture and strain-rate relations of Chang and Mander (1994), for comparison only.

Covers the Manson-Coffin low-cycle fatigue basis (Eqs. 2-86 to 2-88), Palmgren-Miner damage (2-89 to 2-93), the equivalent strain amplitude from the strain
history (2-94 to 2-100), the energy-based damage index (2-101 to 2-105), the incipient-fracture stress factor Fr (2-106 to 2-110) and the strain-rate factors
(2-111, 2-112). The Menegotto-Pinto parameter rules and the ten cyclic steel rules of Sec. 2.3-2.5 are not transcribed here. Nothing is applied to the
building model. [REF L060 Chang and Mander 1994, NCEER-94-0006, Sec. 2.6-2.8]
"""
from __future__ import annotations

import math
from typing import Sequence

from . import verified_source_values as _v


def _k(name: str) -> float:
    return _v.value("chang_mander1994.steel." + name)


def cycles_to_failure(delta_eps: float, eps_f: float, c: float) -> float:
    """Nf = 0.5 (delta_eps / (2 eps_f'))^(1/c). [REF L060 Eq. 2-88]"""
    return 0.5 * (delta_eps / (2.0 * eps_f)) ** (1.0 / c)


def miner_cycle_damage(delta_eps: float, eps_f: float, c: float) -> float:
    """Di = 1/Nf for one cycle. [REF L060 Eq. 2-89]"""
    return 1.0 / cycles_to_failure(delta_eps, eps_f, c)


def equivalent_amplitude_miner(amplitudes: Sequence[float], c: float | None = None) -> float:
    """(de/2)_e = [ (1/n) sum (de/2)_i^(1/c) ]^c, with c = -0.5 by default. [REF L060 Eq. 2-92, 2-93]"""
    c = _k("damage.coffin_c_conservative") if c is None else c
    n = len(amplitudes)
    return (sum(a ** (1.0 / c) for a in amplitudes) / n) ** c


def strain_history_mean_std(strains: Sequence[float]) -> tuple[float, float]:
    """Mean and standard deviation of a strain history weighted by |d eps|. [REF L060 Eq. 2-95, 2-96]"""
    num = den = cube = 0.0
    for a, b in zip(strains[:-1], strains[1:]):
        d = abs(b - a)
        num += 0.5 * (b + a) * d
        cube += abs(b ** 3 - a ** 3) / 3.0
        den += d
    mean = num / den
    var = cube / den - mean ** 2
    return mean, math.sqrt(max(var, 0.0))


def equivalent_amplitude_strain_domain(strains: Sequence[float]) -> float:
    """eps_ae = sqrt(3) eps_STD, all points in the stress-strain domain. [REF L060 Eq. 2-94]"""
    return _k("damage.eps_ae_over_std_strain_domain") * strain_history_mean_std(strains)[1]


def equivalent_amplitude_time_domain(strains: Sequence[float]) -> float:
    """eps_ae = sqrt(2) eps_STD with the time-domain variance (equal time steps). [REF L060 Eq. 2-99, 2-100]"""
    n = len(strains)
    mean = sum(strains) / n
    var = sum(e * e for e in strains) / n - mean ** 2
    return _k("damage.eps_ae_over_std_time_domain") * math.sqrt(max(var, 0.0))


def damage_A(es_ksi: float, eps_y: float) -> float:
    """A = Es/13400 eps_y^0.15 (Es in ksi). [REF L060 Eq. 2-104]"""
    return es_ksi / _k("damage.A_eq_divisor") * eps_y ** _k("damage.A_eq_exponent")


def damage_B(eps_y: float) -> float:
    """B = -5.7 eps_y^0.25. [REF L060 Eq. 2-105]"""
    return _k("damage.B_eq_coeff") * eps_y ** _k("damage.B_eq_exponent")


def energy_capacity(eps_ae: float, a: float, b: float) -> float:
    """Wt(eps_ae) = A eps_ae^B. [REF L060 Eq. 2-103]"""
    return a * eps_ae ** b


def energy_damage_increment(f_i: float, f_prev: float, eps_i: float, eps_prev: float, wt: float) -> float:
    """Di = dW_i / Wt, with dW_i = 0.5 (f_i + f_{i-1})(eps_i - eps_{i-1}) taken as printed. [REF L060 Eq. 2-101, 2-102]"""
    return 0.5 * (f_i + f_prev) * (eps_i - eps_prev) / wt


def fracture_factor(u: float) -> float:
    """Fr = 0.5 [1 - u / (1 + |u|^R)^(1/R)], R = 3.27. [REF L060 Eq. 2-106]"""
    r = _k("damage.Fr_R")
    return _k("damage.Fr_half") * (1.0 - u / (1.0 + abs(u) ** r) ** (1.0 / r))


def damage_scatter(multiple_bars: bool) -> float:
    """sigma = 0.2 for a single bar, 0.4 for several bars. [REF L060 Eq. 2-109, 2-110]"""
    return _k("damage.sigma_multiple_bars") if multiple_bars else _k("damage.sigma_single_bar")


def mean_damage(tension: bool, multiple_bars: bool = False) -> float:
    """Dm = 1 + sigma/2 (tension) or 1.2 + sigma/2 (compression). [REF L060 Eq. 2-107, 2-108]"""
    s = damage_scatter(multiple_bars)
    return (_k("damage.Dm_tension") if tension else _k("damage.Dm_compression")) + s / 2.0


def fracture_u(damage_index: float, tension: bool, multiple_bars: bool = False) -> float:
    """u = 2 (Di - Dm) / sigma. [REF L060 Eq. 2-106b]"""
    return _k("damage.u_factor") * (damage_index - mean_damage(tension, multiple_bars)) / damage_scatter(multiple_bars)


def fracture_stress_factor(damage_index: float, tension: bool, multiple_bars: bool = False) -> float:
    """Fr applied to the steel stress once the damage index approaches Dm. [REF L060 Sec. 2.7]"""
    return fracture_factor(fracture_u(damage_index, tension, multiple_bars))


def yield_strength_rate_ratio(fy: float, strain_rate: float) -> float:
    """f'y/fy = (1.46 - 0.451e-6 fy) + (0.0927 - 0.920e-6 fy) log10|rate|; fy unit as in the source (not confirmed on the page, psi assumed). [REF L060 Eq. 2-111]"""
    return (_k("strain_rate.fy_ratio_const") - _k("strain_rate.fy_ratio_fy_coeff") * fy) + (
        _k("strain_rate.log_coeff") - _k("strain_rate.log_fy_coeff") * fy) * math.log10(abs(strain_rate))


_PSI_PER_MPA = 145.0377


def yield_strength_rate_ratio_mpa(fy_mpa: float, strain_rate: float) -> float:
    """Eq. 2-111 for fy given in MPa (project unit); converts to psi first. The page prints 10^-6 coefficients and no unit for fy; only psi gives a meaningful fy term (MPa or ksi would make it negligible), so psi is inferred, not page-confirmed. [REF L060 Eq. 2-111]"""
    return yield_strength_rate_ratio(fy_mpa * _PSI_PER_MPA, strain_rate)


def strain_rate_ds(strain_rate: float) -> float:
    """Ds = 0.966 (1 + |rate/5000|^(1/6)). [REF L060 Eq. 2-112]"""
    return _k("strain_rate.Ds_coeff") * (1.0 + abs(strain_rate / _k("strain_rate.Ds_rate_ref")) ** _k("strain_rate.Ds_exponent"))


def panthaki_AB(bar: str = "reinforcing") -> tuple[float, float]:
    """(A in ksi, B) fitted to the Panthaki (1991) tests: 'reinforcing' (1.22, -1.06) or 'prestressing' (1.09, -1.4). [REF L060 table after Eq. 2-103]"""
    if bar not in ("reinforcing", "prestressing"):
        raise ValueError(bar)
    return _k(f"damage.A_{bar}_ksi"), _k(f"damage.B_{bar}")
