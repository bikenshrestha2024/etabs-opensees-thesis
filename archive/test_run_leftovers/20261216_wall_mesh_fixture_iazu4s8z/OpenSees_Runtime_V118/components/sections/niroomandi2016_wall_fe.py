"""Niroomandi, Pampanin, Dhakal and Soleymani Ashtiani (2016): material inputs of a DIANA curved-shell RC wall model (L072).

[REF L072 Niroomandi et al., 2016 NZSEE Conference, paper O-48, eqs. 1-3, Tables 1-3, Secs. 2-3]
[REF components/sections/verified_source_values.py (register keys niroomandi2016.*)]
[REF docs/source/components/sections/niroomandi2016_wall_fe.py.md]

REFERENCE_ONLY. The paper models one-third-scale Japanese walls (Kabeyasawa et al. 2014) in DIANA with a total-strain rotating crack
concrete, Mander (1988) compression curves and Menegotto-Pinto steel; the OpenSees wall model of the thesis does not use these inputs.
The one value already consumed by the repository is eps_su = 0.06 (column_confinement_option.ASSUMPTIONS['hoop_ultimate_strain'],
checked in tools/build_verified_values_register.py). Eq. 2 is delegated to mander_confinement.ultimate_strain_energy_balance.
The paper multiplies eq. 2 by 1.5 for members in bending ('conservative by at least 50%', after Priestley et al. 1996); the text
refers to 'Eq. (1)' there, which is Ec (documented discrepancy niroomandi2016.discrepancy.ecu_factor_eq_ref).
"""
from __future__ import annotations

import math

from components.sections import verified_source_values as vsv
from components.sections.mander_confinement import ultimate_strain_energy_balance

__all__ = ["elastic_modulus", "volumetric_ratio", "ultimate_strain", "fracture_energy"]

_P = "niroomandi2016."


def _k(name: str) -> float:
    return vsv.value(_P + name)


def _pos(x: float, name: str) -> float:
    x = float(x)
    if not math.isfinite(x) or x <= 0.0:
        raise ValueError(f"{name} must be positive and finite")
    return x


def elastic_modulus(fc_mpa: float) -> float:
    """Eq. 1: Ec = 5000 sqrt(f'c), MPa. [REF L072 eq. 1, p. 3; docs/source/components/sections/niroomandi2016_wall_fe.py.md]"""
    return _k("Ec_coeff") * math.sqrt(_pos(fc_mpa, "fc"))


def volumetric_ratio(avx: float, avy: float, bc: float, dc: float, s: float) -> float:
    """rho_s = rho_x + rho_y, rho_x = Avx/(dc s), rho_y = Avy/(bc s) (definitions under eq. 2; consistent length units).
    [REF L072 p. 3; docs/source/components/sections/niroomandi2016_wall_fe.py.md]"""
    s = _pos(s, "s")
    return _pos(avx, "Avx") / (_pos(dc, "dc") * s) + _pos(avy, "Avy") / (_pos(bc, "bc") * s)


def ultimate_strain(rho_s: float, fyh_mpa: float, fcc_mpa: float, eps_su: float | None = None, *, flexure: bool = True) -> float:
    """Eq. 2, eps_cu = 0.004 + 1.4 rho_s fyh eps_su / f'cc (eps_su = 0.06 unless given), times 1.5 when ``flexure`` (the paper's choice).
    [REF L072 eq. 2 and following text, pp. 3, 5; docs/source/components/sections/niroomandi2016_wall_fe.py.md]"""
    esu = _k("eps_su_uls") if eps_su is None else eps_su
    eps = ultimate_strain_energy_balance(rho_s, fyh_mpa, esu, fcc_mpa,
                                         coefficient=_k("ecu.coeff"), base_strain=_k("ecu.base"))
    return eps * _k("ecu.flexure_factor") if flexure else eps


def fracture_energy(fc_mpa: float) -> float:
    """Eq. 3 (Remmel 1994): Gf = 0.065 ln(1 + f'c/10), f'c in MPa; the paper prints no unit (N/mm by Remmel's form).
    [REF L072 eq. 3, p. 3; docs/source/components/sections/niroomandi2016_wall_fe.py.md]"""
    return _k("Gf.coeff") * math.log(1.0 + _pos(fc_mpa, "fc") / _k("Gf.fc_ref"))
