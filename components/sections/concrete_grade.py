"""Single source of truth: concrete grade (M30, M35, M40, M45, ...) -> every grade-dependent concrete parameter.

[REF IS 456:2000 Table 2 (grade = characteristic 150 mm cube strength fck) and Cl. 6.2.3.1 (Ec = 5000 sqrt(fck))]
[REF LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md rows C01, C03, C09, C12]
[REF components/sections/column_confinement_option.py (Mander confinement follows f'co automatically)]

Derived values and their basis:
- f'c (cylinder) = 0.8 fck : ASSUMED cube-to-cylinder conversion already used by this repo for M30 (24 MPa); not a measured value. Override with OPENSEES_CYLINDER_FACTOR (0.6-1.0), e.g. 0.83 or a value from project tests.
- Ec = 5000 sqrt(fck) : IS 456 estimate (the repo uses it for section torsion and the Concrete04 core).
- fctm = 0.3 f'c^(2/3) : mean tensile strength formula of EN 1992-1-1 Table 3.1 / fib Model Code 2010 for grades up to C50;
  the clause text was not read in this project, so the formula is a LITERATURE_FORMULA_NOT_CLAUSE_VERIFIED value. Used only for the
  ConcreteCM wall tension card (ft) and et = ft / Ec.
- eps_c0 = -0.002 : unchanged (register C01); fib MC2010's strength-dependent eps_c1 was not read, so it is NOT applied.
- Confinement, torsion Ec, Concrete01 tangent and the wall card all follow from these through the existing modules.
The grade does NOT change the ETABS-exported elastic model, hoop steel, or the PEER specimen shape parameters (rc, xcrn).
"""
from __future__ import annotations

import math
import os
import re

ENV_GRADE = "OPENSEES_CONCRETE_GRADE"
ENV_CYLINDER_FACTOR = "OPENSEES_CYLINDER_FACTOR"
MIN_CYL, MAX_CYL = 0.6, 1.0
CYLINDER_FACTOR = 0.8
EPS_C0 = -0.002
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


def grade_properties(grade, cylinder_factor: float = CYLINDER_FACTOR) -> dict:
    """All grade-derived concrete values. [REF IS 456:2000 Cl. 6.2.3.1; register rows C01, C03, C09]"""
    fck = parse_grade(grade)
    fc = float(cylinder_factor) * fck
    ec = 5000.0 * math.sqrt(fck)
    fctm = 0.3 * fc ** (2.0 / 3.0)
    return {
        "grade": f"M{int(fck)}", "fck_cube_mpa": fck, "fc_cylinder_mpa": fc, "cylinder_factor": float(cylinder_factor),
        "Ec_mpa": ec, "fctm_mpa": fctm, "eps_c0": EPS_C0, "et": fctm / ec,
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
