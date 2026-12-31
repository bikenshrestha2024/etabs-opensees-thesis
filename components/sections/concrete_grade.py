"""Single source of truth: concrete grade (M30, M35, M40, M45, ...) -> every grade-dependent concrete parameter.

[REF IS 456:2000 Table 2 (grade = characteristic 150 mm cube strength fck) and Cl. 6.2.3.1 (Ec = 5000 sqrt(fck))]
[REF LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md rows C01, C03, C09, C12]
[REF components/sections/column_confinement_option.py (Mander confinement follows f'co automatically)]

Cube or cylinder: the grade number (M45) and every name with ``fck`` is a CUBE strength (NBC 105, IS 456, IS 13920). Every name with ``fc``, ``fco`` or ``cylinder`` is a
CYLINDER strength (ACI 318, ASCE 7 and 41, PEER, Mander). ``cylinder_strength`` is the only conversion in the code. The guide lists the basis of each source.

Derived values and their basis:
- f'c (cylinder) = 0.8 fck : ASSUMED cube-to-cylinder conversion already used by this repo for M30 (24 MPa); not a measured value. The runs and checks of the building always use 0.8.
  The research material path alone reads OPENSEES_CYLINDER_FACTOR (0.6-1.0), e.g. 0.83 or a value from project tests, and records it.
- Ec = 5000 sqrt(fck) : IS 456 estimate on the CUBE strength (concrete modulus and section torsion).
- fctm uses fib Model Code 2010 Eqs. 5.1-3a,b on the adopted characteristic cylinder strength, with the logarithmic branch above 50 MPa.
  EN 1992-1-1:2023 Table 5.1 gives the same formula up to 50 MPa and 1.1 fck^(1/3) above, confirmed in the standard text (BS EN 1992-1-1:2023 Table 5.1, read by OCR) and as coded in structuralcodes v0.7.3. Used only for the
  ConcreteCM wall tension card (ft) and et = ft / Ec.
- eps_c0 = -0.002 : unchanged (register C01). The EN 1992-1-1 strength-dependent eps_c1 = 0.7 fcm^0.31 per mille is reported next to it (not applied); fib MC2010 Table 5.1-8 (printed in the final text, L066, and in the March 2010 draft) gives 2.1 / 2.3 / 2.4 per mille for C20 / C30 / C40, reported by mc2010_eps_c1 (interpolated, not applied); the final text prints 2.5 at C45 and 2.6 at C50 (the draft chapter printed 2.5 at C50), which matches the structuralcodes v0.7.3 values at every grade. EN 1992-1-1:2023 Eq. 5.9 (as coded there): eps_c1 = min(0.7 fcm^(1/3), 2.8) per mille; Eq. 5.1: Ecm = kE fcm^(1/3), kE default 9500.
- Cross-check of the 0.8 factor: EN 1992-1-1 classes C20/25 to C50/60 imply 0.78 to 0.83 (en1992_implied_cylinder_ratios); a test of 30 high-strength mixes averaged 0.80 (150x300 cylinder / 150 cube).
- Confinement, torsion Ec, Concrete01 tangent and the wall card all follow from these through the existing modules.
The grade does NOT change the ETABS-exported elastic model, hoop steel, or the PEER specimen shape parameters (rc, xcrn).
"""
from __future__ import annotations

from bisect import bisect_left
import math
import os
import re

from components.sections import verified_source_values as vsv
from components.sections.fib_mc2010_concrete import fctm as fib2010_fctm

# EN 1992-1-1 Table 3.1 strength classes (characteristic cylinder fck, cube fck,cube, mean tension fctm), as printed in secondary
# design tables (eurocodeapplied.com, calcforge, Walraven lecture slides). The EN 1992-1-1:2023 text was read separately (Table 5.1, Eqs. 5.1, 5.9, 5.10).
# [REF L079] Supplied 2004 secondary design-aid table (register keys ec2_applied.*, the canonical L079 keys after the 2026-12-06 merge);
# keep the existing public class range.
EN1992_CLASSES = {
    cls: tuple(vsv.value("ec2_applied." + cls.replace("/", "_") + "." + key)
               for key in ("fck", "fck_cube", "fctm"))
    for cls in ("C20/25", "C25/30", "C30/37", "C35/45", "C40/50", "C45/55", "C50/60")
}
# fib Model Code 2010 Table 5.1-8: strain at peak stress eps_c1 [per mille] by characteristic cylinder grade fck. Read from the register
# (fib2010.t518.*, printed table of the final Model Code text, L066, checked 2026-12-03). It agrees with the structuralcodes v0.7.3 values at
# every grade and settles the earlier draft discrepancy: the final text prints 2.6 at C50 (the 9 March 2010 draft chapter printed 2.5).
def _mc2010_table() -> dict:
    from components.sections import fib_mc2010_concrete as _fib
    return {row["fck"]: round(row["eps_c1"] * 1000.0, 9) for row in _fib.table_5_1_8().values()}


MC2010_EPS_C1_PER_MILLE = _mc2010_table()
EN1992_EPS_C1_COEFFICIENTS = (0.7, 0.31, 2.8)  # eps_c1 [per mille] = 0.7 fcm^0.31, capped at 2.8; fcm = fck + 8 MPa

ENV_GRADE = "OPENSEES_CONCRETE_GRADE"
ENV_CYLINDER_FACTOR = "OPENSEES_CYLINDER_FACTOR"
MIN_CYL, MAX_CYL = 0.6, 1.0
CYLINDER_FACTOR = 0.8
EPS_C0 = -0.002
BASIS_NOTE = ("The cube strength fck belongs to NBC 105 and IS 456. The unconfined strength is the cylinder strength f'c = 0.8 fck of ACI 318 and Mander. "
              "The confined strength starts from it, so it is a cylinder strength too.")      # one sentence for all reports
MIN_FCK, MAX_FCK = 20.0, 60.0
STATUS = "GRADE_DERIVED_ASSUMED_CYLINDER_CONVERSION_NOT_PROJECT_TESTED"


def parse_grade(grade) -> float:
    """'M45' (or 'm45', 45) -> 45.0 MPa cube strength. [REF IS 456:2000 Table 2] Raises ValueError outside M20-M60."""
    text = str(grade).strip().upper()
    match = re.fullmatch(r"M?\s*(\d{2})(?:\.0)?", text)
    if not match:
        raise ValueError(f"Unknown concrete grade {grade!r}; use a name such as M30, M35, M40, M45")
    fck = float(match.group(1))
    if not MIN_FCK <= fck <= MAX_FCK:
        raise ValueError(f"Concrete grade {grade!r} is outside the supported M20-M60 range")
    return fck


def en1992_implied_cylinder_ratios() -> dict:
    """fck(cylinder)/fck(cube) implied by the EN 1992-1-1 strength classes C20/25 to C50/60. [REF EN 1992-1-1 Table 3.1 via secondary tables]"""
    return {name: cyl / cube for name, (cyl, cube, _) in EN1992_CLASSES.items()}


def en1992_eps_c1(fc_cylinder_mpa: float) -> float:
    """EN 1992-1-1 strain at peak stress, eps_c1 = 0.7 fcm^0.31 per mille (<= 2.8), fcm = f'c + 8. Returned as a positive strain, NOT applied by default. [REF register row C01]"""
    a, b, cap = EN1992_EPS_C1_COEFFICIENTS
    return min(a * (float(fc_cylinder_mpa) + 8.0) ** b, cap) / 1000.0


def en1992_2023_eps_c1(fc_cylinder_mpa: float) -> float:
    """EN 1992-1-1:2023 Eq. (5.9): eps_c1 = min(0.7 fcm^(1/3), 2.8) per mille, fcm = f'c + 8. Positive strain, NOT applied.
    Coefficients come from verified_source_values (text-verified). [REF EN 1992-1-1:2023 Eq. 5.9; register row C01]"""
    return vsv.en2023_eps_c1(fc_cylinder_mpa)


def en1992_2023_eps_cu1(fc_cylinder_mpa: float) -> float:
    """EN 1992-1-1:2023 Eq. (5.10): eps_cu1 = min(2.8 + 14 (1 - fcm/108)^4, 3.5) per mille. Positive strain, NOT applied. [REF register row C01]"""
    return vsv.en2023_eps_cu1(fc_cylinder_mpa)


def en1992_2023_fctm(fc_cylinder_mpa: float) -> float:
    """EN 1992-1-1:2023 Table 5.1 mean tensile strength in MPa (0.3 fck^(2/3) to C50, 1.1 fck^(1/3) above). [REF register row C16]"""
    return vsv.en2023_fctm(fc_cylinder_mpa)


def en1992_2023_ecm(fc_cylinder_mpa: float, kE: float = 9500.0) -> float:
    """EN 1992-1-1:2023 Eq. (5.1): Ecm = kE fcm^(1/3) in MPa, kE 5000-13000 by aggregate, default 9500, fcm = f'c + 8.
    Reported next to IS 456's 5000 sqrt(fck) for comparison only; NOT applied. [REF EN 1992-1-1:2023 Eq. 5.1 text-verified; register row C09]"""
    return vsv.en2023_ecm(fc_cylinder_mpa, kE)


def mc2010_eps_c1(fc_cylinder_mpa: float) -> float:
    """Interpolate fib MC2010 Table 5.1-8 peak strain for comparison.

    Args:
        fc_cylinder_mpa: Cylinder compressive strength in MPa, C12 to C120.
    Returns:
        Positive, dimensionless strain; not applied by default.
    Raises:
        ValueError: Strength outside the tabulated range.
    References:
        [REF fib MC2010 Table 5.1-8, register row C01]
        [REF docs/source/components/sections/concrete_grade.py.md]
    Limitations:
        Linear interpolation is a comparison convention, not a Model Code
        prescription. Retain the first inclusive interval at exact knots
        and the original floating-point arithmetic and operation order.
    """
    fc = float(fc_cylinder_mpa)
    keys = sorted(MC2010_EPS_C1_PER_MILLE)
    if not keys[0] <= fc <= keys[-1]:
        raise ValueError("MC2010 Table 5.1-8 interpolation is defined for 12-120 MPa cylinder strength")
    if len(keys) < 2:
        return None
    upper = max(1, bisect_left(keys, fc))
    lo, hi = keys[upper - 1], keys[upper]
    t = (fc - lo) / (hi - lo)
    return (MC2010_EPS_C1_PER_MILLE[lo] * (1 - t) + MC2010_EPS_C1_PER_MILLE[hi] * t) / 1000.0


def resolve_cylinder_factor(value=None) -> float:
    """Cylinder/cube factor: explicit value, else OPENSEES_CYLINDER_FACTOR, else 0.8 (assumed). Must lie in 0.6-1.0. [REF register row C03]"""
    raw = value if value is not None else os.environ.get(ENV_CYLINDER_FACTOR, "").strip()
    if raw in (None, ""):
        return CYLINDER_FACTOR
    try:
        factor = float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{ENV_CYLINDER_FACTOR} must be a number between {MIN_CYL} and {MAX_CYL}") from None
    if not MIN_CYL <= factor <= MAX_CYL:
        raise ValueError(f"{ENV_CYLINDER_FACTOR}={factor} is outside {MIN_CYL}-{MAX_CYL}")
    return factor


def cylinder_strength(fck_cube_mpa: float, factor: float = CYLINDER_FACTOR) -> float:
    """Cylinder strength f'c in MPa for the cube strength fck in MPa. Use it before every formula of ACI, ASCE, PEER or Mander.

    [REF register row C15; docs/source/components/sections/concrete_grade.py.md]
    """
    return float(factor) * float(fck_cube_mpa)


def cube_strength(fc_cylinder_mpa: float, factor: float = CYLINDER_FACTOR) -> float:
    """Cube strength fck in MPa for the cylinder strength f'c in MPa. Use it before every formula of NBC 105, IS 456 or IS 13920.

    [REF register row C15; docs/source/components/sections/concrete_grade.py.md]
    """
    return float(fc_cylinder_mpa) / float(factor)


def grade_properties(grade, cylinder_factor: float = CYLINDER_FACTOR) -> dict:
    """All grade-derived concrete values. [REF IS 456:2000 Cl. 6.2.3.1; register rows C01, C03, C09]"""
    fck = parse_grade(grade)
    fc = cylinder_strength(fck, cylinder_factor)
    ec = vsv.value("is456_2000.cl6_2_3_1.Ec_coeff") * math.sqrt(fck)  # [REF L069 Cl. 6.2.3.1]
    fctm = fib2010_fctm(fc)
    return {
        "grade": f"M{int(fck)}", "fck_cube_mpa": fck, "fc_cylinder_mpa": fc, "cylinder_factor": float(cylinder_factor),
        "Ec_mpa": ec, "fctm_mpa": fctm, "eps_c0": EPS_C0, "eps_c1_en1992_not_applied": en1992_eps_c1(fc), "eps_c1_mc2010_not_applied": mc2010_eps_c1(fc) if 12.0 <= fc <= 120.0 else None,
        "eps_c1_en1992_2023_not_applied": en1992_2023_eps_c1(fc), "eps_cu1_en1992_2023_not_applied": en1992_2023_eps_cu1(fc), "fctm_en1992_2023_mpa_not_applied": en1992_2023_fctm(fc), "Ecm_en1992_2023_kE9500_not_applied": en1992_2023_ecm(fc), "et": fctm / ec,
        "wall_concrete_updates": {"fpcc": -fc, "epcc": EPS_C0, "Ec": ec, "ft": fctm, "et": fctm / ec},
        "status": STATUS,
    }


def selected_grade_properties():
    """Properties for OPENSEES_CONCRETE_GRADE, or None when unset. [REF IS 456:2000 Table 2; register row C03]"""
    value = os.environ.get(ENV_GRADE, "").strip()
    return grade_properties(value, resolve_cylinder_factor()) if value else None


def apply_to_wall_concrete(card: dict, props: dict) -> dict:
    """Overwrite strength, modulus and tension terms of a ConcreteCM card; shape terms are kept. [REF register row C12; PEER 2015/12 B.3 card shape]"""
    out = dict(card)
    out.update(props["wall_concrete_updates"])
    return out
