"""Project-parameterized OpenSeesPy link/brace devices (V115).

This library supplies mechanics and validation only. It does not infer a
device's properties from an ETABS section name, convert an ETABS brace object,
or claim that example parameters represent a tested device. All inputs must be
derived from a manufacturer datasheet, a published test/model, or a documented
calibration. Keep this file beside the model-builder that imports it.

Verified command forms: OpenSees Wiki, ViscousDamper Material and Two Node Link
Element; Steel02 and corotTruss command forms are documented by OpenSees.
"""
from __future__ import annotations

__release__ = '134'

import math

from components.sections import brb_literature as _brb_lit

DEVICE_ANALYSIS_ENABLED = False  # Explicit opt-in in the user's nonlinear model.


def define_fvd_material(ops, *, material_tag, K, Cd, alpha,
                        gap_length=0.0, unit_note="user-verified consistent units"):
    """Define Maxwell ViscousDamper material: spring K + dashpot Cd*v**alpha.

    [REF R05 Korkmaz & Kircil (2026), §3, DOI 10.3390/buildings16040711]
    K is force/length; Cd is force*(time/length)**alpha. OpenSees' ViscousDamper
    models these in series. K is not simply the damper coefficient divided by
    an arbitrary time; derive it from brace/device axial stiffness.
    """
    tag, K, Cd, alpha, gap_length = int(material_tag), float(K), float(Cd), float(alpha), float(gap_length)
    # IEEE NaN defeats ordinary <= and > comparisons; fail closed before OpenSees.
    # Units: K [force/length], Cd [force*(time/length)^alpha], alpha [-], gap [length].
    if not all(math.isfinite(v) for v in (K, Cd, alpha, gap_length)):
        raise ValueError("FVD K, Cd, alpha and gap_length must all be finite.")
    if tag <= 0 or K <= 0 or Cd <= 0 or not 0 < alpha <= 1 or gap_length < 0:
        raise ValueError("FVD needs positive tag/K/Cd, 0 < alpha <= 1 and gap_length >= 0.")
    ops.uniaxialMaterial("ViscousDamper", tag, K, Cd, alpha, gap_length)
    return {"material_tag": tag, "model": "ViscousDamper", "K": K, "Cd": Cd,
            "alpha": alpha, "LGap": gap_length, "units": unit_note,
            "calibration_status": "USER MUST RECORD SOURCE; NOT AUTO-CALIBRATED"}


def fvd_card_from_literature(source="saxena2022"):
    """Return one complete published link tuple for an isolated reference.

    [REF L058 Saxena 2022, methodology; L011 Ozkaya and Gurbuz 2026, Table 6]
    L011 K is the equivalent stiffness of the damper/extender assembly.
    """
    from components.sections.verified_source_values import value
    if source == 'saxena2022':
        k, cd, alpha = value('saxena2022.fvd.stiffness'), value('saxena2022.fvd.damping_alpha1'), 1.0
        ref, setup, locator = 'L058', 'Linear base-model ETABS link', 'Methodology, FVD paragraph'
    elif source == 'ozkaya2026':
        from components.sections.literature_parameter_sets import ozkaya2026_device
        card = ozkaya2026_device()
        k, cd, alpha = card['Keff'], card['C_si'], card['alpha']
        ref, setup, locator = 'L011', 'Taylor 17170 damper and extender', 'Section 2.2, Table 6'
    else:
        raise ValueError('Choose saxena2022 or ozkaya2026 for a complete reference link tuple.')
    group = dict(source=ref, setup=setup, locator=locator, use='Isolated reference link comparison',
                 parameters=['K', 'Cd', 'alpha'])
    return dict(K=k, Cd=cd, alpha=alpha, unit_note='kN-m-s with Cd in kN/(m/s)^alpha',
                source=ref, status='TRANSFERRED_NOT_CALIBRATED', reference_only=True,
                source_provenance={'groups': [group], 'reviewed_on': '2026-12-07'})


def add_fvd_link(ops, *, element_tag, i_node, j_node, material_tag,
                 do_rayleigh=False):
    """Add a 3D twoNodeLink along the nonzero i-j geometry's local x axis.

    The element axis must coincide with the damper line of action. The element
    does not receive Rayleigh damping by default; enable it only after checking
    the intended combination with explicit device damping to avoid double count.
    Use separate nodes at the device ends and connect them to the surrounding
    frame/brace geometry with an explicitly modeled and reviewed detail.

    [REF OpenSees 'twoNodeLink' element command (OpenSees wiki)]
    """
    ele, ni, nj, mat = map(int, (element_tag, i_node, j_node, material_tag))
    if min(ele, ni, nj, mat) <= 0 or ni == nj:
        raise ValueError("FVD link needs positive tags and distinct end nodes.")
    args = ["twoNodeLink", ele, ni, nj, "-mat", mat, "-dir", 1]
    if do_rayleigh:
        args.append("-doRayleigh")
    ops.element(*args)
    return {"element_tag": ele, "type": "twoNodeLink", "i_node": ni,
            "j_node": nj, "material_tag": mat, "local_axis": "x along i-j",
            "rayleigh_included": bool(do_rayleigh)}


def define_brb_core_material(ops, *, material_tag, Fy, E0, b,
                             R0, cR1, cR2, a1, a2, a3, a4,
                             initial_stress=0.0, unit_note="user-verified consistent units"):
    """Define a calibrated Steel02 idealization for a BRB yielding core.

    Fy and E0 use the model's force/area units; b and Steel02 transition and
    isotropic-hardening constants are dimensionless. Supply all parameters
    from the selected experimental calibration; this function has no defaults.

    [REF OpenSees 'Steel02' uniaxialMaterial command (OpenSees wiki)]
    """
    vals = [float(x) for x in (Fy, E0, b, R0, cR1, cR2, a1, a2, a3, a4, initial_stress)]
    Fy, E0, b, R0, cR1, cR2, a1, a2, a3, a4, initial_stress = vals
    tag = int(material_tag)
    if tag <= 0 or Fy <= 0 or E0 <= 0 or not 0 <= b < 1 or min(R0, cR1, cR2) <= 0:
        raise ValueError("Invalid BRB Steel02 tag, strengths, hardening ratio, or transition constants.")
    if any(not math.isfinite(x) for x in vals):
        raise ValueError("All BRB Steel02 inputs must be finite.")
    ops.uniaxialMaterial("Steel02", tag, Fy, E0, b, R0, cR1, cR2,
                         a1, a2, a3, a4, initial_stress)
    return {"material_tag": tag, "model": "Steel02", "Fy": Fy, "E0": E0,
            "b": b, "R0": R0, "cR1": cR1, "cR2": cR2,
            "a1": a1, "a2": a2, "a3": a3, "a4": a4,
            "initial_stress": initial_stress, "units": unit_note,
            "calibration_status": "USER MUST RECORD TEST/PUBLICATION AND CALIBRATION"}


def add_brb_corot_truss(ops, *, element_tag, i_node, j_node,
                        core_area, material_tag):
    """Add an axial corotTruss BRB idealization using core area (not casing area). [REF OpenSees 'corotTruss' element command (OpenSees wiki)]"""
    ele, ni, nj, mat = map(int, (element_tag, i_node, j_node, material_tag))
    area = float(core_area)
    # A NaN core area passes `area <= 0`; never send nonfinite geometry to the solver.
    if not math.isfinite(area):
        raise ValueError("BRB core_area must be finite.")
    if min(ele, ni, nj, mat) <= 0 or ni == nj or area <= 0:
        raise ValueError("BRB needs positive tags/area and distinct end nodes.")
    ops.element("corotTruss", ele, ni, nj, area, mat)
    return {"element_tag": ele, "type": "corotTruss", "i_node": ni,
            "j_node": nj, "core_area": area, "material_tag": mat}


def assert_nonlinear_execution_enabled():
    """Fail closed until the model author deliberately enables device NLTHA. [REF docs/source/components/sections/devices.py.md (software rule; no external source)]"""
    if not DEVICE_ANALYSIS_ENABLED:
        raise RuntimeError("FVD/BRB nonlinear execution is OFF. After model, parameters, calibration, damping and analysis controls are verified, deliberately set DEVICE_ANALYSIS_ENABLED=True in the model-builder.")


MODEL_BUILDER_EXAMPLE = r'''# Example pattern only. Replace all tags and parameters with verified project inputs.
from OpenSees_FVD_BRB_Devices_V115 import (
    define_fvd_material, add_fvd_link,
    define_brb_core_material, add_brb_corot_truss,
)

# FVD parameters K (force/length), Cd (force*(time/length)**alpha), alpha:
define_fvd_material(ops, material_tag=801, K=K_FVD, Cd=CD_FVD,
                    alpha=ALPHA_FVD, unit_note="kN-m-s; cite datasheet/test")
add_fvd_link(ops, element_tag=8801, i_node=901, j_node=902,
             material_tag=801, do_rayleigh=False)

# Steel02 parameters and BRB yielding core area must come from calibration:
define_brb_core_material(ops, material_tag=802, Fy=FY_CORE, E0=E_STEEL,
    b=B_HARDENING, R0=R0, cR1=CR1, cR2=CR2, a1=A1, a2=A2, a3=A3, a4=A4,
    unit_note="kN-m-s; cite brace test/calibration")
add_brb_corot_truss(ops, element_tag=8802, i_node=903, j_node=904,
                    core_area=A_CORE, material_tag=802)
'''


# -----------------------------------------------------------------------------
# THESIS DEVICE RESPONSE METRICS (independent of OpenSees executable)
# R05: Korkmaz & Kircil (2026), DOI 10.3390/buildings16040711 (FVD model).
# R07: Guerrero Bobadilla et al. (2025), DOI 10.1016/j.soildyn.2025.109700 (BRB fatigue benchmark).
# These expressions are bookkeeping diagnostics; they do NOT reproduce specimen
# failure, manufacturer stroke capacity or validate a nonlinear device model.
# -----------------------------------------------------------------------------

def convert_fvd_cd_mm_to_m(Cd_kN_per_mm_per_s_alpha, alpha):
    """Convert Cd in kN*(s/mm)^alpha to kN*(s/m)^alpha for kN-m-s models.

    For F=Cd*sign(v)*abs(v)**alpha, v_mm=1000*v_m and
    Cd_(kN,m,s)=Cd_(kN,mm,s)*1000**alpha.
    Convert exactly once, not repeatedly after loading a converted register.
    [REF R05 Korkmaz & Kircil (2026), Eq. (5) and Table 4, DOI 10.3390/buildings16040711]
    The conversion follows from the units in the signed force–velocity law.
    """
    Cd=float(Cd_kN_per_mm_per_s_alpha)
    alpha=float(alpha)
    if not all(math.isfinite(x) for x in (Cd, alpha)) or Cd<=0 or not 0<alpha<=1:
        raise ValueError("FVD Cd must be finite positive and 0 < alpha <= 1.")
    return Cd*(1000.0**alpha)


def summarize_fvd_history(time_s, relative_displacement_m,
                          relative_velocity_m_s, device_force_kN):
    """Report independent FVD response demand metrics from recorded histories.

    The work integral sum(F*v*dt) is SIGNED, not automatically positive
    dissipation. OpenSees recorder direction and force sign must be verified
    before labeling it physical dissipated energy. No capacity is assumed.
    All time samples must be strictly increasing, finite and equal-length.

    [REF docs/source/components/sections/devices.py.md (source not stated in repo; physics rule to be sourced)]
    """
    vectors=[time_s,relative_displacement_m,relative_velocity_m_s,device_force_kN]
    if any(len(v)<2 for v in vectors) or len(set(map(len,vectors)))!=1:
        raise ValueError("FVD histories must have equal lengths >=2.")
    t,u,v,f=([float(z) for z in values] for values in vectors)
    if any(not math.isfinite(x) for arr in (t,u,v,f) for x in arr):
        raise ValueError("FVD history contains nonfinite values.")
    if any(b<=a for a,b in zip(t,t[1:])):
        raise ValueError("FVD time values must be strictly increasing.")
    signed_work=sum(0.5*(f[i-1]*v[i-1]+f[i]*v[i])*(t[i]-t[i-1])
                    for i in range(1,len(t)))
    path_work=sum(0.5*(f[i-1]+f[i])*(u[i]-u[i-1])
                  for i in range(1,len(t)))
    return dict(samples=len(t),duration_s=t[-1]-t[0],
        peak_abs_force_kN=max(map(abs,f)),
        peak_abs_relative_velocity_m_s=max(map(abs,v)),
        peak_abs_relative_displacement_m=max(map(abs,u)),
        maximum_relative_stroke_range_m=max(u)-min(u),
        signed_force_velocity_work_kN_m=signed_work,
        signed_force_displacement_work_kN_m=path_work,
        energy_sign_convention='UNVERIFIED; check force and velocity directions and hysteresis loop',
        qualification_status='NOT_ESTABLISHED')


def brb_cumulative_ductility_from_hysteresis(axial_force, axial_displacement,
                                             yield_force, yield_displacement):
    """Cumulative ductility mu_cum = (1/(Py*uy)) * integral of P du over the history.

    Implements the definition of Guerrero Bobadilla et al. (2025), Eq. (5), which
    is hysteretic work normalised by yield force times yield displacement. The
    integral is evaluated by the trapezoid rule, which is exact when the force and
    displacement histories are piecewise linear between the supplied samples.
    Units must be consistent (for example kN and m with Py in kN and uy in m).
    This is a demand measure for comparison with a qualification threshold such as
    the 200 quoted for AISC 341 (cumulative inelastic deformation, 200*uy); it is
    NOT a fatigue-life prediction, and it differs from the normalised plastic
    travel computed by brb_cumulative_plastic_ductility.
    [REF R07 Guerrero Bobadilla et al. (2025), Eq. (5), DOI 10.1016/j.soildyn.2025.109700]
    [REF L054 Aguaguina, Zhou and Zhou (2019), DOI 10.1016/j.engstruct.2019.03.094]
    """
    force=[float(x) for x in axial_force]
    disp=[float(x) for x in axial_displacement]
    py, uy = float(yield_force), float(yield_displacement)
    if len(force)!=len(disp) or len(force)<2:
        raise ValueError("BRB force and displacement histories need equal length >= 2.")
    if not all(math.isfinite(x) for x in force+disp+[py, uy]):
        raise ValueError("BRB hysteresis inputs must be finite.")
    if py<=0 or uy<=0:
        raise ValueError("BRB yield force and yield displacement must be positive.")
    work=sum(0.5*(force[i]+force[i+1])*(disp[i+1]-disp[i]) for i in range(len(force)-1))
    return work/(py*uy)


def brb_cumulative_plastic_ductility(plastic_deformation_m, yield_displacement_m):
    """Compute total absolute *plastic* displacement travel divided by yield displacement.

    Input must be actual isolated plastic deformation of the BRB core.
    Total element extension is NOT a substitute without an elastic/plastic
    decomposition. The value is a demand measure, not a fatigue-life verdict.
    [REF R07 Guerrero Bobadilla et al. (2025), Eq. (5), DOI 10.1016/j.soildyn.2025.109700]
    The paper's benchmark measures hysteretic work normalized by yield force
    times yield displacement. This diagnostic measures normalized plastic travel.
    """
    uy=float(yield_displacement_m)
    values=[float(x) for x in plastic_deformation_m]
    if not math.isfinite(uy) or uy<=0 or len(values)<2:
        raise ValueError("BRB needs positive finite yield displacement and >=2 plastic samples.")
    if any(not math.isfinite(x) for x in values):
        raise ValueError("BRB plastic displacement history must be finite.")
    return sum(abs(b-a) for a,b in zip(values,values[1:]))/uy


def brb_glp_turning_points(protocol, *, yield_strain, yielding_length_m):
    """Return quasi-static displacement turning points (m), not a time history.

    [REF L054 Aguaguiña, Zhou & Zhou (2019), DOI 10.1016/j.engstruct.2019.03.094,
    Table 6, p. 453; companion data Table 4, DOI 10.1016/j.dib.2019.104803]
    GLP-1 and GLP-2 use YLR 0.50 and 0.60 respectively. Each has 14
    fully reversed cycles; strain amplitudes are fractions, not percent.
    Cycle counts, amplitudes, YLR and the total of 14 are read from the register
    keys ``aguaguina2019.table6.*`` (no behaviour change against the earlier literals).
    The first amplitude is the specimen's first-yield core strain.
    The caller controls interpolation/step size and must preserve cyclic state.
    """
    ey, ly = float(yield_strain), float(yielding_length_m)
    if protocol not in ("GLP-1", "GLP-2"):
        raise ValueError("Choose GLP-1 or GLP-2.")
    from components.sections.verified_source_values import value
    ylr = value("aguaguina2019.table6.glp1.ylr") if protocol == "GLP-1" else value("aguaguina2019.table6.glp2.ylr")
    # Table 4 of the data article is held once, in brb_literature (strain amplitudes in percent, cycle counts per step)
    if not (math.isfinite(ey) and math.isfinite(ly) and ly > 0 and 0 < ey):
        raise ValueError("Require positive finite yielding length and yield strain not exceeding the next amplitude.")
    steps = _brb_lit.aguaguina2020_protocol_strains(protocol, ylr, ey * 100.0)
    if steps[1][1] < ey:   # the next amplitude would be below the first-yield strain
        raise ValueError("Require positive finite yielding length and yield strain not exceeding the next amplitude.")
    points = [0.0]
    steps[0] = (steps[0][0], ey)   # first step is the specimen's own first-yield strain, exactly as supplied
    for cycles, strain in steps:
        amplitude = strain * ly
        if not math.isfinite(amplitude):
            raise ValueError("GLP displacement overflow.")
        for _ in range(cycles):
            points.extend((amplitude, -amplitude, 0.0))
    return {"protocol": protocol, "reference_ylr": ylr, "cycles": int(value("aguaguina2019.table6." + protocol.lower().replace("-", "") + ".total_cycles")),
            "yielding_length_m": ly, "turning_points_m": points,
            "status": "PUBLISHED RESEARCH PROTOCOL; NOT PROJECT QUALIFICATION"}


def maxwell_fvd_energy_balance(time_s, displacement_m, velocity_m_s, force_kN,
                               *, K_kN_m, Cd_kN_s_m_alpha, alpha):
    """Maxwell device energy diagnostics, with verified work-conjugate force sign.

    [REF R05 Korkmaz & Kircil (2026), DOI 10.3390/buildings16040711, sec. 3]
    For spring/dashpot in series, E_s=F^2/(2K), v_d=sign(F)(abs(F)/Cd)^(1/alpha).
    Dashpot energy integrates F*v_d. Total end work includes stored spring energy.
    Valid for a gap-free Maxwell model; no automatic energy sign correction.
    Sample quadrature error and recorder direction must be checked independently.
    """
    K, Cd, a = map(float, (K_kN_m, Cd_kN_s_m_alpha, alpha))
    if not (all(map(math.isfinite, (K, Cd, a))) and K > 0 and Cd > 0 and 0 < a <= 1):
        raise ValueError("Invalid Maxwell parameters.")
    t, u, v, f = tuple(tuple(map(float, x)) for x in
                       (time_s, displacement_m, velocity_m_s, force_kN))
    result = summarize_fvd_history(t, u, v, f)
    power = [abs(x) * (abs(x) / Cd) ** (1 / a) for x in f]
    dissipated = math.fsum(0.5 * (p + q) * (b - a0)
                           for p, q, a0, b in zip(power, power[1:], t, t[1:]))
    stored_change = (f[-1] ** 2 - f[0] ** 2) / (2 * K)
    residual = result["signed_force_velocity_work_kN_m"] - dissipated - stored_change
    if not all(map(math.isfinite, (dissipated, stored_change, residual))):
        raise ValueError("Nonfinite Maxwell energy result.")
    return dict(result, dashpot_dissipation_kN_m=dissipated,
                spring_energy_change_kN_m=stored_change,
                maxwell_energy_balance_residual_kN_m=residual,
                maxwell_energy_status="DIAGNOSTIC; GAP-FREE MODEL; VERIFY RECORDER SIGN AND TIME STEP")


def brb_normalized_work(displacement_m, force_kN, *, yield_force_kN, yield_displacement_m):
    """Signed axial work / (Py*uy), distinct from plastic-travel CPD.

    [REF R07 Guerrero Bobadilla et al. (2025), Eq. (5),
    DOI 10.1016/j.soildyn.2025.109700]
    End work equals dissipated hysteretic energy only when recoverable energy
    change is negligible or separately accounted for. Do not abs() the work.
    """
    u, f = tuple(map(float, displacement_m)), tuple(map(float, force_kN))
    py, uy = map(float, (yield_force_kN, yield_displacement_m))
    if len(u) < 2 or len(u) != len(f) or not all(map(math.isfinite, u + f + (py, uy))) or min(py, uy) <= 0:
        raise ValueError("Require finite equal histories and positive yield force/displacement.")
    scale = py * uy
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("Invalid yield work scale.")
    work = math.fsum(0.5 * (p + q) * (b - a) for p, q, a, b in zip(f, f[1:], u, u[1:]))
    return {"signed_axial_work_kN_m": work, "normalized_axial_work": work / scale,
            "peak_absolute_total_ductility": max(map(abs, u)) / uy,
            "status": "DEMAND ONLY; VERIFY SIGN AND RECOVERABLE ENERGY; NOT FATIGUE LIFE"}


def park_ang_component_index(*, maximum_deformation, ultimate_deformation,
                             yield_strength, hysteretic_energy, beta):
    """Compute component research DI using consistent conjugate units.

    [REF Inam & Dindar (2025), sec. 5.2 Eq. (2),
    DOI 10.3390/buildings15193563]
    Explicit beta and ultimate deformation are required; no failure threshold
    or specimen-specific parameters are silently transferred to the project.
    Use dissipated hysteretic energy, not total or FVD viscous work.
    """
    dm, du, qy, eh, b = map(float, (maximum_deformation, ultimate_deformation,
                                   yield_strength, hysteretic_energy, beta))
    if not all(map(math.isfinite, (dm, du, qy, eh, b))) or min(du, qy) <= 0 or min(dm, eh, b) < 0:
        raise ValueError("Invalid Park-Ang deformation, strength, energy or beta.")
    return dm / du + b * eh / (qy * du)


def define_brb_fatigue_material(ops, *, material_tag, core_material_tag,
                               fatigue_E0, fatigue_m, strain_min, strain_max,
                               citation, yielding_segment_verified):
    """Wrap an existing Steel02 core with explicitly sourced low-cycle fatigue.

    [REF L053 Uriz & Mahin (2008), PEER 2008/08]
    [REF L054 Aguaguiña et al. (2019), DOI 10.1016/j.engstruct.2019.03.094, p. 448]
    [REF https://opensees.berkeley.edu/wiki/index.php/Fatigue_Material]
    E0 here is the Coffin-Manson strain parameter, NOT steel modulus.
    The wrapper must receive yielding-core strain, not whole-brace strain.
    Asymmetric isotropic hardening remains in the underlying Steel02 a1-a4.
    Explicit unique tags are supplied by the domain owner. No default fatigue
    parameters, automatic tag allocation, or project acceptance are implied.
    """
    tag, core = material_tag, core_material_tag
    if (type(tag) is not int or type(core) is not int
            or min(tag, core) <= 0 or tag == core):
        raise ValueError("Fatigue requires distinct positive integer material tags.")
    if yielding_segment_verified is not True or not isinstance(citation, str) or not citation.strip():
        raise ValueError("Require documented core-strain mapping and fatigue parameter source.")
    e0, m, lo, hi = map(float, (fatigue_E0, fatigue_m, strain_min, strain_max))
    if not all(map(math.isfinite, (e0, m, lo, hi))) or not (e0 > 0 and m < 0 and lo < 0 < hi):
        raise ValueError("Require positive fatigue E0, negative m, and finite signed strain bounds.")
    ops.uniaxialMaterial("Fatigue", tag, core, "-E0", e0, "-m", m,
                         "-min", lo, "-max", hi)
    return dict(material_tag=tag, core_material_tag=core, model="Fatigue",
                fatigue_E0=e0, fatigue_m=m, strain_min=lo, strain_max=hi,
                citation=citation, status="SOURCE DECLARED; NATIVE AND PROJECT VALIDATION REQUIRED")


def fvd_harmonic_energy_coefficient(*, amplitude_m, period_s, alpha):
    """Return dashpot energy per unit Cd for sinusoidal DASHPOT displacement.

    [REF R05/L010 Korkmaz & Kircil (2026), DOI 10.3390/buildings16040711, Eq. 5]
    Derived by integrating Cd*abs(v)**(alpha+1) over one harmonic cycle.
    This is a pure-dashpot analytical screening relation, not the paper's
    complete performance-based procedure or a finite-K Maxwell prediction.
    """
    amp, period, a = map(float, (amplitude_m, period_s, alpha))
    if not all(map(math.isfinite, (amp, period, a))) or not (amp > 0 and period > 0 and 0 < a <= 1):
        raise ValueError("Require positive dashpot amplitude/period and 0 < alpha <= 1.")
    omega = 2 * math.pi / period
    integral = 2 * math.sqrt(math.pi) * math.gamma((a + 2) / 2) / math.gamma((a + 3) / 2)
    result = amp ** (a + 1) * omega ** a * integral
    if not math.isfinite(result) or result <= 0:
        raise ValueError("Invalid harmonic energy coefficient.")
    return result


def size_fvd_harmonic_coefficient(*, target_supplemental_ratio, peak_modal_energy_kNm,
                                 dashpot_amplitudes_m, period_s, alpha):
    """Screen identical Cd across prescribed device amplitudes for a target SDR.

    Target cycle energy = 4*pi*xi*peak modal strain energy.
    This inverse energy relation assumes known harmonic dashpot motion, not
    floor displacement, identical Cd and no spring compliance effect on motion.
    Recompute amplitudes from native structural response in an outer iteration.
    No capacity, stroke, code compliance or building optimization is inferred.
    [REF L010 DOI 10.3390/buildings16040711, supplemental damping design concept]
    """
    xi, es = map(float, (target_supplemental_ratio, peak_modal_energy_kNm))
    if not all(map(math.isfinite, (xi, es))) or xi < 0 or es <= 0:
        raise ValueError("Require nonnegative supplemental ratio and positive peak modal energy.")
    amplitudes = tuple(map(float, dashpot_amplitudes_m))
    if not amplitudes or not all(math.isfinite(x) and x >= 0 for x in amplitudes):
        raise ValueError("Require finite nonnegative device amplitudes.")
    terms = [fvd_harmonic_energy_coefficient(amplitude_m=x, period_s=period_s, alpha=alpha)
             for x in amplitudes if x > 0]
    if not terms:
        raise ValueError("No effective device movement for supplemental damping.")
    target = 4 * math.pi * xi * es
    cd = target / math.fsum(terms)
    if not math.isfinite(cd):
        raise ValueError("Nonfinite candidate damping coefficient.")
    return dict(Cd_kN_s_m_alpha=cd, target_cycle_energy_kNm=target,
                active_moving_devices=len(terms),
                status="HARMONIC SCREEN ONLY; FINITE-K NLTHA AND CAPACITY CHECK REQUIRED")


def maxwell_harmonic_cycle(*, amplitude_m, period_s, K_kN_m, Cd_kN_s_m_alpha,
                           alpha, samples=720, rtol=1e-9, atol=1e-11):
    """Finite-K periodic Maxwell screening for prescribed total axial motion.

    [REF L010 Korkmaz & Kircil (2026), DOI 10.3390/buildings16040711,
    Eq. (5), Sec. 3.1 (Maxwell model), Eq. (6)]
    Solve the signed series spring/dashpot equation with periodic force
    boundary condition and integrate work and heat as additional ODE states.
    This is a derived component screening tool, not the paper's calibrated
    planar-frame regressions or a coupled 3D building analysis. Peak values
    are sampled; refine samples/tolerances before interpreting capacity.
    """
    from scipy.integrate import solve_ivp
    from scipy.optimize import brentq
    amp,T,K,Cd,a=map(float,(amplitude_m,period_s,K_kN_m,Cd_kN_s_m_alpha,alpha))
    if not all(map(math.isfinite,(amp,T,K,Cd,a,rtol,atol))) or not (
            min(amp,T,K,Cd,rtol,atol)>0 and 0<a<=1 and rtol<1 and atol<1):
        raise ValueError("Invalid finite-K Maxwell inputs or tolerances.")
    if type(samples) is not int or samples<72:
        raise ValueError("Require at least 72 integer cycle samples.")
    omega=2*math.pi/T
    Fmax=Cd*(omega*amp)**a
    if not math.isfinite(Fmax) or Fmax<=0:
        raise ValueError("Invalid harmonic force scale.")
    # Dimensionless force x = F/Fmax and phase phi = omega*t.
    # Its periodic solution lies in [-1,1] by the sign of the ODE at the bounds.
    gain=K*amp/Fmax
    if not math.isfinite(gain) or gain<=0:
        raise ValueError("Invalid dimensionless Maxwell stiffness.")
    tau=2*math.pi
    def dashpot_rate(x):
        return math.copysign(abs(x)**(1/a),x)
    def rhs(phi,y):
        x=float(y[0])
        vd=dashpot_rate(x)
        return [gain*(math.cos(phi)-vd),x*math.cos(phi),x*vd]
    def jac(phi,y):
        # Only force drives the ODE. Accumulated work and heat are passive states.
        # [REF docs/source/components/sections/devices.py.md]
        x=float(y[0])
        slope=1.0 if a==1.0 else abs(x)**(1/a-1)/a
        return [[-gain*slope,0.,0.],[math.cos(phi),0.,0.],[dashpot_rate(x)+x*slope,0.,0.]]
    def solve(x0, dense=False):
        sol=solve_ivp(rhs,(0,tau),[x0,0.,0.],method="Radau",jac=jac,
            rtol=rtol,atol=atol,dense_output=dense)
        if not sol.success or not all(math.isfinite(float(x)) for x in sol.y[:,-1]):
            raise RuntimeError("Finite-K Maxwell integration failed: "+str(sol.message))
        return sol
    x0=brentq(lambda x: float(solve(x).y[0,-1])-x,-1.,1.,
              xtol=max(5e-15,min(atol,1e-10)),rtol=max(1e-14,min(rtol,1e-9)))
    sol=solve(x0,True)
    xend,work_n,heat_n=map(float,sol.y[:,-1])
    work=work_n*Fmax*amp
    heat=heat_n*Fmax*amp
    change=Fmax**2*(xend*xend-x0*x0)/(2*K)
    forces=[];strokes=[];velocities=[]
    for j in range(samples+1):
        phase=tau*j/samples
        x=float(sol.sol(phase)[0])
        force=Fmax*x
        forces.append(abs(force))
        strokes.append(abs(amp*math.sin(phase)-force/K))
        velocities.append(omega*amp*abs(dashpot_rate(x)))
    residual=work-heat-change
    if not all(math.isfinite(x) for x in (heat,work,change,residual,*forces,*strokes,*velocities)) or heat<=0:
        raise ValueError("Invalid finite-K cycle outputs.")
    return dict(cycle_heat_kNm=heat,cycle_end_work_kNm=work,
        spring_energy_change_kNm=change,energy_residual_kNm=residual,
        relative_energy_residual=abs(residual)/max(abs(work),heat),
        periodic_force_residual_kN=abs(xend-x0)*Fmax,
        peak_sampled_force_kN=max(forces),peak_sampled_dashpot_stroke_m=max(strokes),
        peak_sampled_dashpot_velocity_m_s=max(velocities),samples=samples,
        status="PRESCRIBED HARMONIC COMPONENT SCREEN; NOT BUILDING VALIDATION")


def select_fvd_response_candidates(candidates, *, required_case_fingerprints,
                                   maximum_drift_ratio, maximum_torsion_ratio,
                                   maximum_acceleration_m_s2):
    """Rank a finite set of completed 3D FVD candidate responses by stated cost.

    [REF L010 Korkmaz & Kircil (2026), DOI 10.3390/buildings16040711,
    Sec. 4.1 steps 5-9; L057 Yang et al. (2021), DOI 10.1155/2021/6673682]
    This is a post-analysis candidate selector: it never creates or certifies
    NLTHA responses. Each candidate must have exactly the same required case
    IDs, accepted full-duration histories, explicit force/stroke/velocity
    utilization ratios and independent source record fingerprints. All cases
    must pass the caller's stated screening limits; no NBC acceptance inferred.
    """
    if not isinstance(required_case_fingerprints,dict) or not required_case_fingerprints:
        raise ValueError("Require the independently reviewed case-ID-to-motion-fingerprint map.")
    def valid_hash(value):
        return isinstance(value,str) and len(value)==64 and all(c in "0123456789abcdef" for c in value)
    if any(not isinstance(case,str) or not case.strip() or not valid_hash(fingerprint)
           for case,fingerprint in required_case_fingerprints.items()):
        raise ValueError("Invalid required case ID or motion fingerprint.")
    ids=tuple(required_case_fingerprints)
    limits=(maximum_drift_ratio,maximum_torsion_ratio,maximum_acceleration_m_s2)
    if any(type(x) not in (int,float) or not math.isfinite(x) or x<=0 for x in limits):
        raise ValueError("Require finite positive screening limits.")
    metrics=("drift_ratio","torsion_ratio","acceleration_m_s2",
             "force_utilization","stroke_utilization","velocity_utilization")
    bounds=(*limits,1.,1.,1.)
    accepted=[];rejected=[];seen=set()
    for candidate in candidates:
        cid=candidate["candidate_id"]
        if not isinstance(cid,str) or not cid.strip() or cid in seen:
            raise ValueError("Require unique nonempty candidate IDs.")
        seen.add(cid)
        reasons=[]
        cost=candidate.get("cost")
        if type(cost) not in (int,float) or not math.isfinite(cost) or cost<0:
            reasons.append("INVALID COST")
        rows=candidate.get("cases",[])
        row_ids=[row.get("case_id") for row in rows]
        if len(row_ids)!=len(ids) or set(row_ids)!=set(ids):
            reasons.append("INCOMPLETE OR DUPLICATE CASE MATRIX")
        for row in rows:
            case=row.get("case_id")
            fingerprint=row.get("ground_motion_sha256")
            if not valid_hash(fingerprint) or required_case_fingerprints.get(case)!=fingerprint:
                reasons.append(str(case)+": GROUND MOTION FINGERPRINT MISMATCH OR INVALID")
            if row.get("full_duration_accepted") is not True:
                reasons.append(str(case)+": FULL DURATION UNVERIFIED")
            for metric,bound in zip(metrics,bounds):
                value=row.get(metric)
                if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=bound:
                    reasons.append(str(case)+": "+metric+" LIMIT OR INVALID DATA")
        if reasons:
            rejected.append(dict(candidate_id=cid,reasons=reasons))
        else:
            accepted.append(dict(candidate_id=cid,cost=cost,
                worst_drift_ratio=max(row["drift_ratio"] for row in rows)))
    accepted.sort(key=lambda r:(r["cost"],r["worst_drift_ratio"],r["candidate_id"]))
    return dict(selected=accepted[0] if accepted else None,accepted=accepted,
                rejected=rejected,status="CANDIDATE SCREEN ONLY; NATIVE EVIDENCE AND NBC ACCEPTANCE SEPARATE")

def compare_independent_history(data, predicted, *, force_sign, initial_force,
                                maximum_nrmse, maximum_peak_error, maximum_work_error):
    """Compare fixed predictions on a separate prescribed history, in kN-m-s.

    [REF docs/programs/29_NATIVE_FVD_BRB_RECORDER_VALIDATION.md]
    [REF docs/programs/30_FVD_EXPERIMENTAL_CALIBRATION.md]
    Acceptance bounds are caller-supplied fractions, not code limits.
    Force normalization uses measured maximum absolute force; signed work
    is integral F du, not necessarily dissipated heat. Work error uses
    measured absolute incremental work to avoid cancellation near zero.
    The declared sign is never inferred from validation.
    """
    if type(force_sign) is not int or force_sign not in (-1,1):
        raise ValueError("Explicit load-cell sign +1 or -1 required")
    limits=(maximum_nrmse,maximum_peak_error,maximum_work_error)
    if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in limits):
        raise ValueError("Explicit finite nonnegative comparison bounds required")
    u=tuple(map(float,data["displacement_m"]))
    raw=tuple(map(float,data["force_kN"]))
    p=tuple(map(float,predicted))
    if len(u)<2 or len(u)!=len(raw) or len(u)!=len(p) or not all(map(math.isfinite,u+raw+p)):
        raise ValueError("Comparison requires equal finite histories")
    f=tuple(force_sign*x for x in raw)
    scale=max(map(abs,f))
    if scale<=0 or max(u)-min(u)<1e-8:
        raise ValueError("Independent test lacks usable excitation")
    def work(force):
        return [0.5*(a+b)*(v-w) for a,b,w,v in zip(force,force[1:],u,u[1:])]
    measured=work(f); modeled=work(p)
    work_scale=math.fsum(map(abs,measured))
    if work_scale<=0:
        raise ValueError("Independent test has no measurable axial work")
    signed_measured=math.fsum(measured);signed_modeled=math.fsum(modeled)
    values=(math.sqrt(math.fsum(((a-b)/scale)**2 for a,b in zip(p,f))/len(f)),
            abs(max(map(abs,p))-scale)/scale,
            abs(signed_modeled-signed_measured)/work_scale)
    if not all(map(math.isfinite,values+(signed_measured,signed_modeled,work_scale))):
        raise ValueError("Nonfinite comparison metric")
    return dict(n_samples=len(f),force_sign=force_sign,initial_force_kN=initial_force,
                normalized_force_rmse=values[0],relative_peak_force_error=values[1],
                normalized_signed_work_error=values[2],measured_signed_work_kNm=signed_measured,
                predicted_signed_work_kNm=signed_modeled,
                measured_absolute_incremental_work_kNm=work_scale,
                comparison_bounds=dict(maximum_nrmse=limits[0],
                    maximum_peak_error=limits[1],maximum_work_error=limits[2]),
                comparison_within_declared_bounds=all(a<=b for a,b in zip(values,limits)),
                status="INDEPENDENT_TEST_COMPARISON_ONLY",
                experiment_validated=False,valid_for_building=False)


def brb_cpd_from_cycle_peaks(cycles, yield_displacement):
    """CPD = sum [2 (|dt| + |dc|) / dy - 4] over cycles given as (max tension, max compression) deformations (Eq. 8 of Cao et al. 2024).

    Same length unit for the peaks and ``yield_displacement``. Differs from ``brb_cumulative_plastic_ductility`` (plastic travel) and from
    ``brb_cumulative_ductility_from_hysteresis`` (work). [REF L013 Cao et al. (2024), Eq. 8, DOI 10.1007/s11803-024-2282-4]
    """
    return _brb_lit.cao2024_cpd([(float(t), float(c)) for t, c in cycles], float(yield_displacement))


def brb_cpd_threshold_status(cpd):
    """Compare a CPD with the 200 that ANSI/AISC 341-10 and T/CECS 817-2021 require (value from the register); a comparison only.

    Returns a dict whose status never says qualified: qualification needs the project's own device tests.
    [REF L013 Cao et al. (2024), Section 3.2; L054 Aguaguina et al. (2019)]
    """
    from components.sections.verified_source_values import value
    limit = value("cao2024.CPD_min_code")
    x = float(cpd)
    if not math.isfinite(x):
        raise ValueError("CPD must be finite.")
    return {"cpd": x, "threshold": limit, "meets_published_threshold": x >= limit, "status": "COMPARISON ONLY; NOT PROJECT QUALIFICATION"}


def brb_ylr_in_published_range(ylr):
    """True when the yield length ratio lies inside the 0.40-0.70 span printed in Table 1 of the data article (typical 0.50-0.70).

    [REF L055 Aguaguina et al. (2020), Table 1, DOI 10.1016/j.dib.2019.104803]
    """
    from components.sections.verified_source_values import value
    y = float(ylr)
    return value("aguaguina2020.ylr.table1_min") <= y <= value("aguaguina2020.ylr.table1_max")


def fvd_coefficient_vs_yang2021(Cd_kN_per_mm_per_s_alpha, alpha):
    """Compare a damping coefficient with the 700 kN/(mm/s)^0.3 limit of Yang et al. (2021) and its two optimised values (635, 665); comparison only.

    Cd in kN/(mm/s)^alpha, the unit the paper prints. The limit is a product-availability constraint of a wind-comfort optimisation of a different
    mega-frame core-wall building and holds for the exponent 0.3 only; for another exponent ``comparable`` is False and no verdict is given.
    [REF L057 Yang et al. (2021), DOI 10.1155/2021/6673682, constraint (7) and the optimisation results; docs/source/components/sections/devices.py.md]
    """
    from components.sections.verified_source_values import value
    cd, a = float(Cd_kN_per_mm_per_s_alpha), float(alpha)
    if not all(math.isfinite(x) for x in (cd, a)) or cd <= 0 or not 0 < a <= 1:
        raise ValueError("FVD Cd must be finite positive and 0 < alpha <= 1.")
    comparable = math.isclose(a, value("yang.alpha"))
    return {"comparable": comparable, "limit": value("yang.damping_coeff_limit"),
            "below_limit": (cd < value("yang.damping_coeff_limit")) if comparable else None,
            "optimised_values": (value("yang.damping_coeff_optimised_a"), value("yang.damping_coeff_optimised_b")),
            "status": "COMPARISON ONLY; WIND-COMFORT STUDY OF ANOTHER BUILDING, NOT A SEISMIC OR PROJECT LIMIT"}


def fvd_stiffness_vs_akcelyan2018(Kd_kN_m, Ks_kN_m=None, alpha=None):
    """Compare damper-portion stiffness Kd, optional damper-with-support (series) stiffness Ks and exponent alpha with the tested range of Akcelyan et al. (2018).

    Stiffness in kN/m (register canonical unit): tested Kd 119-438 kN/mm (the lower end is marked estimated in the paper), Ks 60-179 kN/mm, alpha 0.38.
    The range is the envelope of eight tested damper sets of one shake-table frame: it says what was tested, not what is permissible.
    [REF L092 Akcelyan et al. (2018), DOI 10.1016/j.soildyn.2018.06.021, Table 1; docs/source/components/sections/devices.py.md]
    """
    from components.sections.verified_source_values import value
    kd = float(Kd_kN_m)
    if not math.isfinite(kd) or kd <= 0:
        raise ValueError("Kd must be finite and positive.")
    out = {"kd_in_tested_range": value("akcelyan.tested.Kd_min") <= kd <= value("akcelyan.tested.Kd_max"),
           "ks_in_tested_range": None, "alpha_matches_tested": None,
           "status": "TESTED ENVELOPE ONLY; NOT A PERMISSIBLE RANGE OR PROJECT QUALIFICATION"}
    if Ks_kN_m is not None:
        ks = float(Ks_kN_m)
        if not math.isfinite(ks) or ks <= 0:
            raise ValueError("Ks must be finite and positive.")
        out["ks_in_tested_range"] = value("akcelyan.tested.Ks_min") <= ks <= value("akcelyan.tested.Ks_max")
    if alpha is not None:
        out["alpha_matches_tested"] = math.isclose(float(alpha), value("akcelyan.tested.alpha"))
    return out
