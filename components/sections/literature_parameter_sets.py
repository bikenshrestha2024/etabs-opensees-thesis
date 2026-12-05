"""Typed parameter sets for every literature family held in the verified register, so no read paper stays data-only.

Each accessor reads ``verified_source_values`` (the single source), returns canonical units (MPa, kN, kN/m, m, ratios) and
names the source. None of these sets is applied to the building model: the model defaults and cards are unchanged, and a
caller must opt in. The Steel02 and FVD sets feed the existing opt-in cards in ``devices``.
[REF L013 Cao 2024, L012 Guerrero 2025, L010 Korkmaz 2026, L056 Lin 2018, L001 Smith 2007, L058 Saxena 2022, register docs/source/components/sections/verified_source_values.py.md]
"""
from __future__ import annotations

import math

from . import verified_source_values as _v


def family(prefix: str) -> dict:
    """All register values under ``prefix`` as {suffix: value in canonical units}. [REF docs/source/components/sections/verified_source_values.py.md]"""
    p = prefix if prefix.endswith(".") else prefix + "."
    ks = _v.keys(p)
    if not ks:
        raise KeyError(f"no register keys under {prefix!r}")
    return {k[len(p):]: _v.value(k) for k in ks}


def cao2024_brb_calibration() -> dict:
    """Cao et al. (2024) BRB: steel coupon, ABAQUS combined-hardening constants, design values and the two tested specimens (BRB0, BRB30). [REF L013 Tables 1-3, Sec. 3]"""
    return {"source": "L013 Cao 2024", "steel": family("cao2024.steel"), "abaqus": family("cao2024.fe"),
            "design": family("cao2024.design"), "BRB0": family("cao2024.BRB0"), "BRB30": family("cao2024.BRB30"),
            "energy": family("cao2024.energy"), "eccentricity": _v.value("cao2024.eccentricity")}


def guerrero2025_brb_steel02() -> dict:
    """Guerrero et al. (2025) Steel02 constants calibrated to the tested BRB, with the tested core geometry. Opt-in; the building model keeps Steel01 corotTruss. [REF L012 Steel02 calibration]"""
    s = family("guerrero2025.steel02.brb")
    return {"source": "L012 Guerrero 2025", "steel02": {"Fy": s["fye"], "E0": s["Es"], "b": s["b"], "R0": s["R0"], "cR1": s["cR1"], "cR2": s["cR2"],
                                                     "a1": s["a1"], "a2": s["a2"], "a3": s["a3"], "a4": s["a4"]}, "brb": family("guerrero2025.brb"),
            "aisc_min_cumulative_ductility": _v.value("guerrero2025.aisc_min_cumulative_ductility")}


def korkmaz2026_fvd_catalog() -> dict:
    """Korkmaz (2026) Table 4 FVD sizes (rated force, stroke, damping constant, brace stiffness) with the alpha values and drift-ratio bands. [REF L010 Table 4]"""
    sizes = {n: family(f"korkmaz2026.table4.{n}") for n in ("F100", "F250", "F500", "F750")}
    return {"source": "L010 Korkmaz 2026", "alpha_linear": _v.value("korkmaz2026.fvd_alpha_linear"), "alpha_nonlinear": _v.value("korkmaz2026.fvd_alpha_nonlinear"),
            "inherent_damping": _v.value("korkmaz2026.inherent_damping"), "sizes": sizes,
            "sdr_economic": family("korkmaz2026.sdr_economic"), "sdr_limited_damage": family("korkmaz2026.sdr_limited_damage")}


def lin2018_example() -> dict:
    """Lin et al. (2018) worked example: structure inputs and the printed Table 4 UM periods and Table 6 results used as benchmark targets. [REF L056 Sec. 6, Tables 4 and 6]"""
    return {"source": "L056 Lin 2018", "inputs": family("lin2018.example"), "table4_UM_periods": family("lin2018.table4.UM"),
            "table6": family("lin2018.table6"), "design_ranges": {k: v for k, v in family("lin2018").items() if "." in k and not k.startswith(("example", "table"))}}


def smith2007_example() -> dict:
    """Smith and Willford (2007) tower example: peak force, strokes and added-damping range, with the 0.1-2.0 exponent guard. [REF L001 Sec. 5.9]"""
    return {"source": "L001 Smith and Willford 2007", **{k: v for k, v in family("smith2007").items()}}


def saxena2022_device_parameters() -> dict:
    """Saxena (2022) device and cost parameters: PFD, viscoelastic damper, inherent damping and the cost rates (2022 USD). [REF L058 Tables]"""
    return {"source": "L058 Saxena 2022", **family("saxena2022")}


def attard1996_peak_compressive_strain(fc_mpa: float, ec_mpa: float, aggregate: str) -> float:
    """Positive uniaxial peak strain magnitude; stresses in MPa. [REF L070 Eqs. 9-10]

    Reference-only alternative, not a project concrete card or confined response.
    The paper states a 20–130 MPa model range; its triaxial tests cover 60–130 MPa.
    """
    if not math.isfinite(fc_mpa) or not 20.0 <= fc_mpa <= 130.0:
        raise ValueError("fc_mpa must be finite and within 20–130 MPa")
    if not math.isfinite(ec_mpa) or ec_mpa <= 0.0:
        raise ValueError("ec_mpa must be finite and positive")
    if aggregate not in ("crushed", "gravel"):
        raise ValueError("aggregate must be 'crushed' or 'gravel'")
    coefficient = _v.value(f"attard1996.eps_c_coeff_{aggregate}")
    return (fc_mpa / ec_mpa) * coefficient / fc_mpa**0.25

def lin2023_friction_yield_force(normal_force_kn: float) -> float:
    """Positive slip force of the tested two-surface friction device, kN. [REF L025 Sec. 2.2 and Sec. 3.1]

    Normal force must be nonnegative and finite. Reference only; not an FVD law.
    """
    if not math.isfinite(normal_force_kn) or normal_force_kn < 0:
        raise ValueError("normal_force_kn must be finite and nonnegative")
    return (_v.value("lin2023_friction.surfaces") *
            _v.value("lin2023_friction.mu") * normal_force_kn)


def ozkaya2026_reference_comparison(configuration: str) -> dict:
    """Compare the paper's published CSS/ESS targets; outputs ratios, metres and kN. [REF L011 Tables 6, 7, 9]

    The building, spectrum, devices and solver differ from the thesis. Returns
    unrounded reductions derived from the printed absolute values; not acceptance.
    """
    if configuration not in ("CSS", *(f"ESS{i}" for i in range(1, 8))):
        raise ValueError("configuration must be CSS or ESS1 through ESS7")
    base = family("ozkaya2026.CSS")
    selected = family("ozkaya2026." + configuration)
    return {"source": "L011", "configuration": configuration, **selected,
            "reduction": {k: (base[k] - selected[k]) / base[k]
                          for k in ("roof_disp", "drift", "base_shear")}}


def rezapour2026_frequency_comparison(case: str) -> dict:
    """Compare macro and micro specimen frequencies by published mode index, Hz. [REF L015 Table 6]

    A mode-index comparison is not a verified mode-shape correspondence.
    """
    if case not in ("SSW", "ASW"):
        raise ValueError("case must be SSW or ASW")
    micro = family("rezapour2026." + case)
    macro = family("rezapour2026." + case + "3")
    return {"source": "L015", "micro_hz": micro, "macro_hz": macro,
            "relative_difference": {k: (macro[k] - micro[k]) / micro[k] for k in micro}}

def zhou2013_reference_comparison(case: str) -> dict:
    """Scaled steel-frame study comparison in kN and ratios. [REF L024 Tables 7-8]

    Valid labels are p035, p100, p220 and p400; no interpolation. The
    reference response is the mean over seven records, not project design data.
    Table 7 prints positive reductions despite its reversed sign heading.
    Table 8 does not report extra damping for the two smaller PGA levels.
    """
    if case not in ("p035", "p100", "p220", "p400"):
        raise ValueError("unknown Zhou 2013 PGA case")
    d = family("zhou2013." + case)
    return {**d, "source": "L024", "case": case,
            "base_shear_reduction": (d["base_without"] - d["base_with"]) / d["base_without"],
            "extra_damping": d.get("extra_damping")}


def zhou2013_reference_periods() -> dict:
    """Modal periods in seconds, matched by printed mode index. [REF L024 Table 1]

    Hinged and damped connections have different stiffness; periods do not
    isolate the effect of viscous damping and are not thesis-building targets.
    """
    return {k: family("zhou2013.period." + k) for k in ("mode1", "mode2", "mode3")}

def bilgin2024_confinement_case(frame: int, variant: int) -> dict:
    """Published low-rise pushover inputs, not project loading. [REF L063 Tables 7–8]

    Both buildings use the same four concrete-grade/stirrup combinations.
    The independent target displacement check uses the printed floor height.
    """
    if type(frame) is not int or frame not in (1, 2):
        raise ValueError("frame must be 1 or 2")
    if type(variant) is not int or variant not in (1, 2, 3, 4):
        raise ValueError("variant must be 1 through 4")
    data = {**family("bilgin2024.shared"), **family(f"bilgin2024.frame{frame}"),
            **family(f"bilgin2024.variant{variant}")}
    drift = _v.value("bilgin2024.target_drift")
    return {"source": "L063", "frame": frame, "variant": variant, **data,
            "target_drift": drift,
            "derived_target_displacement": data["stories"] * data["floor_height"] * drift,
            "project_transfer_approved": False}


def is1786_reference_coupon_screen(grade: str, fy_mpa: float, fu_mpa: float,
                                   fracture_elongation: float) -> dict:
    """Three Table 3 checks for supplied base-edition Fe500/Fe500D. [REF L077]

    Elongation is a ratio measured at fracture on the specified gauge length,
    not uniform elongation, cyclic fracture strain or a constitutive input.
    This partial screen does not verify amendments, chemistry, bend/rebend,
    sampling, gauge length, seismic detailing or project material approval.
    """
    if grade not in ("Fe500", "Fe500D"):
        raise ValueError("grade must be Fe500 or Fe500D")
    if (not all(math.isfinite(x) for x in (fy_mpa, fu_mpa, fracture_elongation))
            or fy_mpa <= 0 or fu_mpa <= 0 or not 0 <= fracture_elongation <= 1):
        raise ValueError("finite positive stresses and fracture elongation ratio in [0, 1] required")
    p = family("is1786_2008." + grade)
    required_fu = max(p["fu_min"], fy_mpa * (1.0 + p["fu_over_actual_fy_excess"]))
    checks = {"yield": fy_mpa >= p["fy_min"],
              "tensile": fu_mpa >= required_fu,
              "fracture_elongation": fracture_elongation >= p["elongation_min"]}
    return {"source": "L077", "grade": grade, "required_fu_mpa": required_fu,
            "checks": checks, "three_checks_pass": all(checks.values()),
            "project_transfer_approved": False}


def is13920_2016_wall_stress_screen(fck_cube_mpa: float, edge_compression_mpa: float,
                                  thickness_m: float, factored_shear_stress_mpa: float) -> dict:
    """Selected 2016 edition wall-detailing screens, not NBC approval. [REF L104 Cls. 10.1.7, 10.4.1]

    Inputs are positive cube strength and nonnegative stress magnitudes.
    Edge compression must come from the specified factored elastic gross-section
    analysis; shear is factored nominal stress. Boundary history and the full-wall
    confinement exception require separate review. No material-region assignment.
    """
    values = (fck_cube_mpa, edge_compression_mpa, thickness_m, factored_shear_stress_mpa)
    if (not all(math.isfinite(x) for x in values) or fck_cube_mpa <= 0
            or thickness_m <= 0 or edge_compression_mpa < 0 or factored_shear_stress_mpa < 0):
        raise ValueError("finite positive cube strength and thickness; nonnegative stress magnitudes required")
    p = family("is13920_2016")
    high = p["boundary_trigger"] * fck_cube_mpa
    low = p["boundary_discontinue"] * fck_cube_mpa
    shear = p["two_curtain_shear_coeff"] * math.sqrt(fck_cube_mpa)
    return {"source": "L104", "boundary_trigger_mpa": high, "boundary_discontinue_mpa": low,
            "edge_trigger_exceeded": edge_compression_mpa > high,
            "below_discontinuation_threshold": edge_compression_mpa < low,
            "two_curtain_trigger": thickness_m >= p["two_curtain_thickness"] or factored_shear_stress_mpa > shear,
            "project_transfer_approved": False}

def is13920_2016_seismic_steel_screen(nominal_grade_mpa: float,
                                    proof_stress_mpa: float,
                                    ultimate_stress_mpa: float,
                                    elongation: float) -> dict:
    """Selected amended steel checks; no project approval. [REF L104 Amendment 2 Cl. 5.3.1]

    Nominal grade identifies the declared minimum 0.2% proof stress, not
    the measured proof stress. Elongation is a measured ratio for the
    specified test, not uniform strain or a cyclic constitutive input.
    IS 1786 conformity and other qualification evidence are separate.
    """
    values = (nominal_grade_mpa, proof_stress_mpa, ultimate_stress_mpa, elongation)
    if (not all(math.isfinite(x) for x in values) or min(values[:3]) <= 0
            or not 0 <= elongation <= 1):
        raise ValueError("positive finite stresses and elongation ratio in [0, 1] required")
    p = family("is13920_2016.amd2")
    allowed = tuple(p[k] for k in ("grade_415", "grade_500", "grade_550"))
    ratio = ultimate_stress_mpa / proof_stress_mpa
    if not math.isfinite(ratio):
        raise ValueError("nonfinite ultimate/proof stress ratio")
    checks = {"permitted_grade": nominal_grade_mpa in allowed,
              "minimum_elongation": elongation >= p["elongation_min"],
              "stress_ratio": p["fu_over_proof_min"] <= ratio <= p["fu_over_proof_max"]}
    grade_consistent = proof_stress_mpa >= nominal_grade_mpa
    return {"source": "L104", "locator": "Amendment 2, Cl. 5.3.1",
            "nominal_grade_mpa": nominal_grade_mpa, "ultimate_over_proof": ratio,
            "checks": checks, "measured_proof_meets_declared_grade": grade_consistent,
            "selected_checks_pass": all(checks.values()) and grade_consistent,
            "is1786_conformity": "NOT_ASSESSED", "project_transfer_approved": False}
