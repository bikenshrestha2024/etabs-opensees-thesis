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

