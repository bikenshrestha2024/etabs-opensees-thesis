"""fib Model Code 2010 (final text, L066) concrete properties: Table 5.1-8, Eqs. 5.1-3a/3b, 5.1-20/21/22 and 5.1-26.

[REF L066 fib Model Code for Concrete Structures 2010, Sections 5.1.5.1, 5.1.7.2, 5.1.8.1, Tables 5.1-6 and 5.1-8]
[REF components/sections/verified_source_values.py (register keys fib2010.*)]
[REF docs/source/components/sections/fib_mc2010_concrete.py.md]

Comparison-only module: it states what the printed Model Code gives. It does not replace the grade the building model uses
(``concrete_grade.grade_properties``). Every number is read from the register, none is typed here. Strains are returned positive
(magnitudes; the Model Code prints them negative). Stresses in MPa, moduli in MPa.

Limitations:
- Table 5.1-8 is for normal-weight concrete; lightweight concrete uses Eq. 5.1-22 (eta_E = (rho/2200)^2) on Eci only.
- Eq. 5.1-26 is the short-term compression relation up to eps_c,lim; the Model Code gives the descending branch beyond it separately
  (Eq. 5.1-27 for design), which this module does not implement.
- Interpolation between grades is linear and is NOT in the Model Code; it is provided only to match ``concrete_grade.mc2010_eps_c1``.
"""
from __future__ import annotations

import math
from functools import lru_cache

from components.sections import verified_source_values as vsv

AGGREGATES = ("basalt_dense_limestone", "quartzite", "limestone", "sandstone")
GRADES = ("C12", "C16", "C20", "C25", "C30", "C35", "C40", "C45", "C50", "C55", "C60", "C70", "C80", "C90", "C100", "C110", "C120")


@lru_cache(maxsize=1)
def table_5_1_8() -> dict:
    """Table 5.1-8 as ``{grade: {fck, Eci, Ec1, eps_c1, eps_c_lim, k}}`` (MPa, MPa, MPa, strain, strain, 1).

    The register stores Eci and Ec1 in GPa as printed; they are returned in MPa.
     [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    out = {}
    for g in GRADES:
        p = f"fib2010.t518.{g}."
        out[g] = {
            "fck": vsv.value(p + "fck"),
            "Eci": vsv.value(p + "Eci"),
            "Ec1": vsv.value(p + "Ec1"),
            "eps_c1": vsv.value(p + "eps_c1"),
            "eps_c_lim": vsv.value(p + "eps_c_lim"),
            "k": vsv.value(p + "k"),
        }
    return out


def grade_for_fck(fck_mpa: float) -> str:
    """Grade name whose fck equals ``fck_mpa`` exactly (the table is only defined at grades). [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    for g, row in table_5_1_8().items():
        if abs(row["fck"] - float(fck_mpa)) < 1e-9:
            return g
    raise ValueError(f"fck={fck_mpa} is not a Table 5.1-8 grade")


def plasticity_number(eci: float, ec1: float) -> float:
    """k = Eci / Ec1 (Eq. 5.1-26 definition). [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return float(eci) / float(ec1)


def fcm_from_fck(fck_mpa: float) -> float:
    """fcm = fck + Delta f, Delta f = 8 MPa. [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return float(fck_mpa) + vsv.value("fib2010.delta_f")


def fctm(fck_mpa: float) -> float:
    """Mean tensile strength: Eq. 5.1-3a (fck <= 50): 0.3 fck^(2/3); Eq. 5.1-3b (above): 2.12 ln(1 + 0.1 (fck + df)). [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    fck = float(fck_mpa)
    if fck <= vsv.value("fib2010.fctm.class_limit"):
        return vsv.value("fib2010.fctm.coeff_le_C50") * fck ** (2.0 / 3.0)
    return vsv.value("fib2010.fctm.coeff_gt_C50") * math.log(1.0 + vsv.value("fib2010.fctm.log_factor") * fcm_from_fck(fck))


def aggregate_factor(aggregate: str = "quartzite") -> float:
    """aE of Table 5.1-6 (quartzite = 1.0). [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    if aggregate not in AGGREGATES:
        raise ValueError(f"aggregate must be one of {AGGREGATES}")
    return vsv.value(f"fib2010.aE.{aggregate}")


def eci_from_fcm(fcm_mpa: float, aggregate: str = "quartzite") -> float:
    """Eq. 5.1-21: Eci = Ec0 aE (fcm/10)^(1/3), MPa. [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return vsv.value("fib2010.Ec0") * aggregate_factor(aggregate) * (float(fcm_mpa) / 10.0) ** (1.0 / 3.0)


def eci_from_fck(fck_mpa: float, aggregate: str = "quartzite") -> float:
    """Eq. 5.1-20: Eci = Ec0 aE ((fck + df)/10)^(1/3), MPa. [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return eci_from_fcm(fcm_from_fck(fck_mpa), aggregate)


def lightweight_modulus(eci_mpa: float, oven_dry_density_kg_m3: float) -> float:
    """Eq. 5.1-22: Elci = eta_E Eci with eta_E = (rho/2200)^2. [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    eta = (float(oven_dry_density_kg_m3) / vsv.value("fib2010.lightweight.rho_ref")) ** 2
    return eta * float(eci_mpa)


def compression_stress(eps: float, fcm_mpa: float, eps_c1: float, k: float, eps_c_lim: float) -> float:
    """Eq. 5.1-26, magnitudes: sigma_c/fcm = (k eta - eta^2) / (1 + (k - 2) eta), eta = eps/eps_c1, valid for eps < eps_c,lim.

    Returns the compressive stress magnitude (MPa). Raises beyond ``eps_c_lim`` because Eq. 5.1-26 is not defined there.
     [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    e = abs(float(eps))
    if e > abs(float(eps_c_lim)) + 1e-15:
        raise ValueError("Eq. 5.1-26 applies up to eps_c,lim only")
    eta = e / abs(float(eps_c1))
    return float(fcm_mpa) * (k * eta - eta * eta) / (1.0 + (k - 2.0) * eta)


def grade_stress_strain(grade: str, eps: float) -> float:
    """Eq. 5.1-26 for a tabulated grade, with fcm = fck + 8 and Table 5.1-8 eps_c1, k and eps_c,lim. [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    row = table_5_1_8()[grade]
    return compression_stress(eps, fcm_from_fck(row["fck"]), row["eps_c1"], row["k"], row["eps_c_lim"])


def interpolate(fck_mpa: float, field: str) -> float:
    """Linear interpolation of a Table 5.1-8 column between grades (not a Model Code rule). ``field`` is a key of ``table_5_1_8`` rows. [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    rows = sorted(table_5_1_8().values(), key=lambda r: r["fck"])
    fck = float(fck_mpa)
    if not rows[0]["fck"] <= fck <= rows[-1]["fck"]:
        raise ValueError("defined for the tabulated range C12 to C120 only")
    for lo, hi in zip(rows, rows[1:]):
        if lo["fck"] <= fck <= hi["fck"]:
            t = (fck - lo["fck"]) / (hi["fck"] - lo["fck"])
            return lo[field] * (1.0 - t) + hi[field] * t
    return rows[-1][field]
