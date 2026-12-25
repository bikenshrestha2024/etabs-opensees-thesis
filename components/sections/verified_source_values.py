"""Single call point for every nonlinear-model value that was checked against the printed source (2026-12-02).

[REF docs/source/components/sections/verified_source_values.py.md]
[REF LITERATURE/Components/VERIFIED_SOURCE_VALUES.md (generated register of every value, source, locator and consumer)]
[REF L068 BS EN 1992-1-1:2023 Table 5.1, Eqs. 5.1, 5.9, 5.10 (OCR of the supplied copy)]
[REF L091 Carreno et al. 2020 doi:10.1061/(ASCE)ST.1943-541X.0002505 Table 12]
[REF L006 PEER 2015/12 Appendix B.3 (specimen RW-A15-P10-S78 SFI_MVLEM input listing)]
[REF L069 IS 456:2000 (Amd 1-5), L077 IS 1786:2008, L078 IS 13920:2016 (Amd 1-2): SUPPLEMENTARY_NOT_NBC code values; L079 eurocodeapplied.com EC2 table (secondary)]
[REF L046 PEER TBI 2017 Tables 4-2, 4-3, 6-1, Eqs. 4-1 to 4-3, Sections 3.6, 4, 5, 6 (strain limits are in the 6.8.2 commentary)]
[REF L047 Kolozvari et al. 2021 doi:10.1016/j.jobe.2021.102946 (element defaults)]
[REF L094 Kolozvari et al. 2019 doi:10.1007/s10518-019-00658-5 Sections 5.2.1-5.2.3 (wall calibration)]
[REF L057 Yang et al. 2021 (damping coefficient constraint); L092 Akcelyan et al. 2018 Table 1 doi:10.1016/j.soildyn.2018.06.021]

Rules for every module that needs one of these numbers: import it from here, never retype it.

Units (uniform across the project):
- stress and modulus: MPa canonical (catalog cards use *_MPa; the model layer uses kN/m2 = MPa x 1000, see ``value(key, "kN/m2")``).
- strain, ratios, exponents: dimensionless (``"1"``); per-mille only for printing (``"per_mille"``).
- stiffness: kN/m canonical (``"kN/mm"`` accepted); damping coefficient: kN/(m/s)^alpha via ``damping_coefficient``.
Source units printed in ksi or psi are converted once, here, with 1 ksi = 6.894757293168361 MPa; the printed number is kept in ``printed_value``.

Status of every entry is TEXT_VERIFIED: the number was read in the source document, not taken from a secondary summary. That does NOT make it a
property of this building: Carreno and TBI values are for US bars, PEER values are for a specimen, Yang's is a limit for another building.
Documented exception (2026-12-05, task 7 fix round): the ``alhaddad2020.*`` keys (L042) were read in the L042 review paper itself, but that
paper only summarises OTHER studies; they carry the provenance class SECONDARY_REVIEW_SUMMARY (not DIRECT_PUBLISHED) and were not re-read in
the cited studies. Filter on the meaning prefix to exclude them from any primary-source use.
"""
from __future__ import annotations

import math
from bisect import bisect_left
from dataclasses import dataclass

from ..nbc105.constants import GRAVITY_M_S2

KSI_TO_MPA = 6.894757293168361
PSI_TO_MPA = KSI_TO_MPA / 1000.0
VERIFIED_DATE = "2026-12-02"

# unit -> (dimension, factor to the dimension's canonical unit: MPa, kN/m, 1)
_UNITS = {
    "MPa": ("stress", 1.0), "kN/m2": ("stress", 1e-3), "Pa": ("stress", 1e-6), "ksi": ("stress", KSI_TO_MPA), "psi": ("stress", PSI_TO_MPA),
    "kN/m": ("stiffness", 1.0), "kN/mm": ("stiffness", 1000.0),
    "1": ("ratio", 1.0), "per_mille": ("ratio", 1e-3),
    "kN/(mm/s)^a": ("damping", 1.0), "kN/(m/s)^a": ("damping_si", 1.0), "N/(m/s)^a": ("damping_si", 0.001), "%": ("ratio", 0.01),
    "kN*s2/mm2": ("damping_slope", 1.0),
    "MJ/m3": ("energy_density", 1.0), "kN*m/m3": ("energy_density", 1e-3),
    "kN": ("force", 1.0), "MN": ("force", 1000.0), "m": ("length", 1.0), "mm": ("length", 1e-3), "cm": ("length", 1e-2), "km": ("length", 1000.0),
    "kN*s2/mm": ("mass", 1.0), "s": ("time", 1.0), "rad/s": ("frequency", 1.0), "g": ("acceleration", 1.0),
    "m/s": ("velocity", 1.0), "mm/s": ("velocity", 1e-3),
    "N": ("force", 1e-3), "kN*m": ("moment", 1.0), "N*m": ("moment", 1e-3), "N/m": ("stiffness", 1e-3), "N*s/m": ("damping_linear", 1e-3), "kN*s/m": ("damping_linear", 1.0),
    "in": ("length", 0.0254), "in2": ("area", 0.0254 ** 2), "kip": ("force", 4.4482216152605),
    "kg/m": ("linear_mass", 1.0), "kg/m3": ("density", 1.0), "m2": ("area", 1.0), "m4": ("inertia", 1.0), "Hz": ("frequency_hz", 1.0),
    # 2026-12-05 (L052, L071): areas printed in cm2/mm2, moments in kN.mm, distributed line loads, and unit costs in US dollars
    "cm2": ("area", 1e-4), "mm2": ("area", 1e-6), "kN*mm": ("moment", 1e-3), "kN/m_line": ("line_load", 1.0),
    "USD": ("cost", 1.0), "USD/m3": ("cost_per_volume", 1.0), "USD/kg": ("cost_per_mass", 1.0), "USD/m2": ("cost_per_area", 1.0),
    # 2026-12-05 (L050, L051): curvature (beam hinge), unit weight
    "1/m": ("curvature", 1.0), "kN/m3": ("unit_weight", 1.0), "kg": ("mass_kg", 1.0),
    # 2026-12-05 (task 9: L062 feet, L015 CPU minutes)
    "ft": ("length", 0.3048), "min": ("time", 60.0),
    # 2026-12-06 (task 10: IS 1786 / IS 13920 elongations and EC2 table ratios printed in percent)
    "percent": ("ratio", 0.01),
    # 2026-12-09 (task 12: L122-L129 damper, outrigger and MR-damper papers)
    "Pa*s": ("viscosity", 1.0), "kN*s/mm": ("damping_linear", 1000.0), "MN*s/m": ("damping_linear", 1000.0), "kg*m2": ("mass_moment_inertia", 1.0),
    "degC": ("temperature_change", 1.0), "m/s2": ("acceleration", 1.0 / GRAVITY_M_S2),
}
CANONICAL = {"stress": "MPa", "stiffness": "kN/m", "ratio": "1", "damping": "kN/(mm/s)^a", "damping_si": "kN/(m/s)^a", "energy_density": "MJ/m3", "force": "kN", "length": "m", "mass": "kN*s2/mm", "time": "s", "frequency": "rad/s", "acceleration": "g", "velocity": "m/s",
             "damping_linear": "kN*s/m", "moment": "kN*m", "linear_mass": "kg/m", "density": "kg/m3", "area": "m2", "inertia": "m4", "frequency_hz": "Hz",
             "line_load": "kN/m_line", "cost": "USD", "cost_per_volume": "USD/m3", "cost_per_mass": "USD/kg", "cost_per_area": "USD/m2", "curvature": "1/m", "unit_weight": "kN/m3", "mass_kg": "kg",
             "viscosity": "Pa*s", "mass_moment_inertia": "kg*m2", "temperature_change": "degC",
             "damping_slope": "kN*s2/mm2"}


@dataclass(frozen=True)
class VerifiedValue:
    """[REF docs/source/components/sections/verified_source_values.py.md]"""
    key: str
    value: float            # in the canonical unit of its dimension
    unit: str               # canonical unit
    printed_value: float    # number as printed in the source
    printed_unit: str       # unit as printed ("ksi", "psi", "MPa", "GPa->MPa" is stored as MPa with printed_unit "GPa")
    source: str             # L-number in LITERATURE/MASTER_LITERATURE_INDEX.csv
    locator: str
    meaning: str
    rows: str = ""          # register rows that cite it


def _canonical(printed, unit):
    if unit == "GPa":
        return printed * 1000.0, "MPa"
    dim, f = _UNITS[unit]
    return printed * f, CANONICAL[dim]


_TABLE = {}
_SORTED_KEYS = ()


def _add(key, printed, unit, source, locator, meaning, rows=""):
    global _SORTED_KEYS
    v, cu = _canonical(float(printed), unit)
    assert key not in _TABLE, key
    _TABLE[key] = VerifiedValue(key, v, cu, float(printed), unit, source, locator, meaning, rows)
    _SORTED_KEYS = ()  # invalidate only on successful registration


# NIST GCR 17-917-46v3 Appendix B example, available via DOI 10.6028/NIST.GCR.17-917-46v3.
_add("nist_rc_frame_example.rayleigh_ratio", 2.5, "%", "L204", "§B.4.7, p. B-18",
     "Example building Rayleigh damping ratio at both anchors")
_add("nist_rc_frame_example.rayleigh_period_long", 1.5, "1", "L204", "§B.4.7, p. B-18",
     "Long Rayleigh anchor period divided by first modal period")
_add("nist_rc_frame_example.rayleigh_period_short", 0.25, "1", "L204", "§B.4.7, p. B-18",
     "Short Rayleigh anchor period divided by first modal period")


# ------------------------------------------------------------------ EN 1992-1-1:2023 (L068)
_EN = "L068"
_add("en2023.fcm_offset", 8.0, "MPa", _EN, "Table 5.1: fcm = fck + 8", "mean minus characteristic cylinder strength", "C01 C09 C16")
_add("en2023.fctm_coeff_le_C50", 0.3, "1", _EN, "Table 5.1", "fctm = 0.3 fck^(2/3) for fck <= 50 MPa", "C16")
_add("en2023.fctm_coeff_gt_C50", 1.1, "1", _EN, "Table 5.1", "fctm = 1.1 fck^(1/3) for fck > 50 MPa", "C16")
_add("en2023.fctm_class_limit", 50.0, "MPa", _EN, "Table 5.1", "fck at which the fctm branch changes", "C16")
_add("en2023.kE_default", 9500.0, "1", _EN, "Eq. 5.1 text (quartzite aggregate)", "kE in Ecm = kE fcm^(1/3), result in MPa for fcm in MPa", "C09")
_add("en2023.kE_min", 5000.0, "1", _EN, "Eq. 5.1 text", "lower kE for other aggregates", "C09")
_add("en2023.kE_max", 13000.0, "1", _EN, "Eq. 5.1 text", "upper kE for other aggregates", "C09")
_add("en2023.eps_c1_coeff", 0.7, "1", _EN, "Eq. 5.9", "eps_c1 [per mille] = 0.7 fcm^(1/3)", "C01")
_add("en2023.eps_c1_cap", 2.8, "per_mille", _EN, "Eq. 5.9", "upper limit of eps_c1", "C01")
_add("en2023.eps_cu1_base", 2.8, "per_mille", _EN, "Eq. 5.10", "eps_cu1 = 2.8 + 14 (1 - fcm/108)^4", "C01")
_add("en2023.eps_cu1_coeff", 14.0, "per_mille", _EN, "Eq. 5.10", "coefficient of the fcm term", "C01")
_add("en2023.eps_cu1_fcm_ref", 108.0, "MPa", _EN, "Eq. 5.10", "fcm in the denominator", "C01")
_add("en2023.eps_cu1_cap", 3.5, "per_mille", _EN, "Eq. 5.10", "upper limit of eps_cu1", "C01")

# ------------------------------------------------------------------ Carreno 2020 Table 12, unmachined A615 / A706 (L091)
_CA = "L091"
_t12 = "Table 12 (unmachined reinforcing bars), printed p. 04019205-16 (PDF p. 16)"
_add("carreno.E", 202.0, "GPa", _CA, _t12, "elastic modulus, A615 and A706", "F02")
_add("carreno.fy_A615", 480.0, "MPa", _CA, _t12, "recommended yield strength, A615", "F01")
_add("carreno.fy_A706", 476.0, "MPa", _CA, _t12, "recommended yield strength, A706", "F01")
_add("carreno.b_A615", 0.02, "1", _CA, _t12, "post-yield ratio, A615", "F03")
_add("carreno.b_A706", 0.012, "1", _CA, _t12, "post-yield ratio, A706", "F03")
_add("carreno.R0", 20.0, "1", _CA, _t12, "Steel02 R0", "F04")
_add("carreno.cR1", 0.9, "1", _CA, _t12, "Steel02 cR1 (Eq. 8)", "F04")
_add("carreno.cR2", 0.08, "1", _CA, _t12, "Steel02 cR2 (Eq. 8)", "F04")
_add("carreno.a1", 0.039, "1", _CA, _t12, "isotropic hardening a1", "F05")
_add("carreno.a2", 1.0, "1", _CA, _t12, "isotropic hardening a2", "F05")
_add("carreno.a3", 0.029, "1", _CA, _t12, "isotropic hardening a3", "F05")
_add("carreno.a4", 1.0, "1", _CA, _t12, "isotropic hardening a4", "F05")

# ------------------------------------------------------------------ PEER 2015/12 Appendix B.3 (L006), printed in ksi
_P = "L006"
_b3 = "Appendix B.3 material input listing, printed p. 90 (PDF p. 103)"
_b3_steel = "Appendix B.3 SteelMPF input listing, printed pp. 89-90 (PDF pp. 102-103)"
_b3_fsam = "Appendix B.3 FSAM input listing, printed p. 91 (PDF p. 104)"
_b3_element = "Appendix B.3 SFI_MVLEM element lines, printed p. 91 (PDF p. 104)"
for k, v, m in (("fpc", 8.09, "unconfined (web) peak stress"), ("fpcc", 10.479723, "confined (boundary) peak stress"),
                ("Ec", 5403.2172, "unconfined Young's modulus"), ("Ecc", 5953.9187, "confined Young's modulus"),
                ("ft", 0.335798, "peak tensile stress")):
    _add(f"peer_b3.concrete.{k}", v, "ksi", _P, _b3, m, "W02 W08")
for k, v, m in (("ec0", -0.002371, "strain at peak, unconfined"), ("ec0c", -0.005873, "strain at peak, confined"), ("et", 0.00008, "strain at peak tension"),
                ("xcrnu", 1.022, "cracking strain compression, unconfined"), ("xcrnc", 1.023, "cracking strain compression, confined"),
                ("xcrp", 10000.0, "cracking strain tension"), ("ru", 15.0, "compression shape, unconfined"), ("rc", 12.072964, "compression shape, confined"),
                ("rt", 1.2, "tension shape")):
    _add(f"peer_b3.concrete.{k}", v, "1", _P, _b3, m, "W02 W08")
for k, v, m in (("fyX", 58.4103, "X-bar and Y web yield"), ("fyYb", 69.0, "Y boundary yield"), ("Es", 29000.0, "Young's modulus")):
    _add(f"peer_b3.steel.{k}", v, "ksi", _P, _b3_steel, m, "W04")
for k, v, m in (("bx", 0.02, "hardening X"), ("byw", 0.02, "hardening Y web"), ("byb", 0.005, "hardening Y boundary"), ("R0", 20.0, "SteelMPF R0"),
                ("A1", 18.5, "SteelMPF a1 as printed (absolute); Steel02-style cR1 = A1 / R0"), ("A2", 0.0015, "SteelMPF a2 as printed")):
    _add(f"peer_b3.steel.{k}", v, "1", _P, _b3_steel, m, "W04")
for k, v, m in (("rouXw", 0.0074, "X web"), ("rouXb", 0.0082, "X boundary"), ("rouYw", 0.0074, "Y web"), ("rouYb", 0.0587, "Y boundary")):
    _add(f"peer_b3.rho.{k}", v, "1", _P, _b3_fsam, f"reinforcing ratio, {m}", "W07")
_add("peer_b3.fsam.nu", 0.8, "1", _P, _b3_fsam, "shear-friction coefficient", "W05")
_add("peer_b3.fsam.alfadow", 0.01, "1", _P, _b3_fsam, "dowel-action stiffness parameter", "W05")
_add("peer_b3.element.c", 0.4, "1", _P, _b3_element, "centre-of-rotation factor (CoR)", "W06")
_add("peer_b3.element.m", 5.0, "1", _P, _b3_element, "fibres (macro-fibres) per element", "W01")

# ------------------------------------------------------------------ PEER TBI 2017 (L046), printed in psi and as factors
_T = "L046"
for spec, fy, fu in (("A615_Gr60", 70000, 106000), ("A615_Gr75", 82000, 114000), ("A706_Gr60", 69000, 95000), ("A706_Gr80", 85000, 112000)):
    _add(f"tbi.rebar.fye.{spec}", fy, "psi", _T, "Table 4-2", f"expected yield strength, {spec}", "F01")
    _add(f"tbi.rebar.fue.{spec}", fu, "psi", _T, "Table 4-2", f"expected ultimate strength, {spec}", "F01")
for spec, fy, fu in (("A36", 1.5, 1.2), ("A572_Gr50", 1.1, 1.1), ("A913", 1.1, 1.1), ("A992", 1.1, 1.1)):
    _add(f"tbi.steel.fye_factor.{spec}", fy, "1", _T, "Table 4-2 (hot-rolled shapes)", f"Fye / Fy, {spec}", "")
    _add(f"tbi.steel.fue_factor.{spec}", fu, "1", _T, "Table 4-2 (hot-rolled shapes)", f"Fue / Fu, {spec}", "")
_add("tbi.concrete.fce_factor", 1.3, "1", _T, "Table 4-2", "f'ce = 1.3 f'c (about one year or later)", "C03")
_add("tbi.steel.Es", 29000.0, "ksi", _T, "Section 4.6 text", "elastic modulus of steel (200,000 MPa also printed)", "F02")
# Table 4-3 effective stiffness factors: key tbi.stiff.<component>.<level>.<axial|flexural|shear>; level service | nonlinear (MCE_R)
_STIFF = {
    "wall": ((1.0, 0.75, 0.4), (1.0, 0.35, 0.2)),
    "basement_wall": ((1.0, 1.0, 0.4), (1.0, 0.8, 0.2)),
    "beam": ((1.0, 0.5, 0.4), (1.0, 0.3, 0.4)),
    "column": ((1.0, 0.7, 0.4), (1.0, 0.7, 0.4)),
}
for comp, (svc, nl) in _STIFF.items():
    for level, vals in (("service", svc), ("nonlinear", nl)):
        for mode, v in zip(("axial", "flexural", "shear"), vals):
            _add(f"tbi.stiff.{comp}.{level}.{mode}", v, "1", _T, "Table 4-3", f"{comp} {mode} stiffness factor, {level} model (x EcAg or EcIg)", "F07 W09")
_add("tbi.limit.unconfined.eps_peak", 0.002, "1", _T, "Section 6.8.2 commentary, p. 6-8 (2026-12-05: was misattributed to 6.9)", "unconfined concrete strain at peak stress", "W09")
_add("tbi.limit.unconfined.eps_u", 0.003, "1", _T, "Section 6.8.2 commentary, p. 6-8 (2026-12-05: was misattributed to 6.9)", "strain at 50 percent of peak", "W09")
_add("tbi.limit.unconfined.residual_ratio", 0.5, "1", _T, "Section 6.8.2 commentary, p. 6-8 (2026-12-05: was misattributed to 6.9)", "stress ratio at eps_u", "W09")
_add("tbi.limit.confined.eps_peak", 0.008, "1", _T, "Section 6.8.2 commentary, p. 6-8 (2026-12-05: was misattributed to 6.9)", "ACI special boundary concrete strain at peak", "W09")
_add("tbi.limit.confined.eps_u", 0.015, "1", _T, "Section 6.8.2 commentary, p. 6-8 (2026-12-05: was misattributed to 6.9)", "strain at 80 percent of peak", "W09")
_add("tbi.limit.confined.residual_ratio", 0.8, "1", _T, "Section 6.8.2 commentary, p. 6-8 (2026-12-05: was misattributed to 6.9)", "stress ratio at eps_u", "W09")
_add("tbi.limit.rebar.eps_rupture", 0.05, "1", _T, "Section 6.8.2 commentary, p. 6-8 (2026-12-05: was misattributed to 6.9)", "rebar tensile rupture strain (low-cycle fatigue)", "W09")
_add("tbi.limit.drift.transient", 0.045, "1", _T, "Section 6.7.1 item 5", "peak transient story drift ratio, unacceptable above", "W09")
_add("tbi.limit.drift.residual", 0.015, "1", _T, "Section 6.7.1 item 6", "residual story drift ratio, unacceptable above", "W09")

# SFI_MVLEM_3D / E_SFI_MVLEM_3D element defaults for OUT-OF-PLANE bending (Kirchhoff plate part, Kolozvari 2023 Fig. 2c); not the FSAM friction nu
_O = "L047"  # primary: Kolozvari et al. 2021 text and input table; L093 (OpenSees documentation) prints the same defaults
_add("element3d.CoR_default", 0.4, "1", _O, "Kolozvari 2021 element description: c default 0.4, citing Vulcano, Bertero & Colotti 1988; input table: default 0.4 (recommended)", "centre-of-rotation location from the base", "W06")
_add("element3d.ThickMod_default", 0.63, "1", _O, "Kolozvari 2021 element description: tMod default 0.63 to account for out-of-plane stiffness reduction by cracking; input table: equivalent to 25 percent of uncracked stiffness",
     "thickness multiplier for out-of-plane bending; 0.63^3 = 0.25", "W06")
_add("element3d.Poisson_default", 0.25, "1", _O, "Kolozvari 2021 element description: Nu default 0.25, Poisson ratio of the out-of-plane (Kirchhoff plate) stiffness",
     "Poisson ratio of the out-of-plane plate part (NOT the FSAM shear-friction nu 0.8)", "W06")
_add("tbi.stiff.wall_out_of_plane.nonlinear.flexural", 0.25, "1", "L046", "Table 4-3 (structural walls, out-of-plane, MCE_R)", "out-of-plane flexural stiffness factor x EcIg; matches ThickMod^3", "W06 W09")
_add("tbi.stiff.basement_wall_out_of_plane.nonlinear.flexural", 0.25, "1", "L046", "Table 4-3 (basement walls, out-of-plane, MCE_R)", "out-of-plane flexural stiffness factor x EcIg", "W09")

# Kolozvari et al. 2019 (L094), Sections 5.2.1 to 5.2.3: calibrated SFI-MVLEM / SFI-MVLEM-3D wall inputs
_K = "L094"
_add("kolozvari2019.fsam.eta_slender", 1.0, "1", _K, "Section 5.2.3", "shear-friction coefficient (FSAM nu) used for slender and medium-rise walls, SFI-MVLEM and SFI-MVLEM-3D", "W05")
_add("kolozvari2019.fsam.alpha_slender", 0.01, "1", _K, "Section 5.2.3", "dowel-action stiffness coefficient (FSAM alpha) for slender and medium-rise walls", "W05")
_add("kolozvari2019.fsam.eta_squat", 0.35, "1", _K, "Section 5.2.3", "shear-friction coefficient for squat walls (SFI-MVLEM-SQ only)", "W05")
_add("kolozvari2019.fsam.alpha_squat", 0.001, "1", _K, "Section 5.2.3", "dowel-action coefficient for squat walls (SFI-MVLEM-SQ only)", "W05")
_add("kolozvari2019.steel.a2_default", 0.15, "1", _K, "Section 5.2.1", "SteelMPF a2 for all specimens except RW2 and TW2 (this includes RW-A15-P10-S78)", "W04")
_add("kolozvari2019.steel.a2_RW2_TW2", 0.0015, "1", _K, "Section 5.2.1", "SteelMPF a2 used only for specimens RW2 and TW2 (after Orakcal and Wallace 2006)", "W04")
_add("kolozvari2019.concrete.ft_coeff", 0.31, "1", _K, "Section 5.2.2", "tensile strength ft = 0.31 sqrt(f'c) with f'c in MPa (coefficient has unit MPa^0.5)", "W03 C16")
_add("kolozvari2019.concrete.et", 0.00008, "1", _K, "Section 5.2.2", "strain at peak tensile stress (after Belarbi and Hsu 1994)", "W02")
_add("kolozvari2019.concrete.post_peak_tension_slope", 0.05, "1", _K, "Section 5.2.2", "post-peak tension slope of Concrete02 as a fraction of Ec (Yassin 1994); the paper models concrete with Concrete02, not ConcreteCM", "W02")
_add("kolozvari2019.solver.tolerance", 1e-5, "1", _K, "Section 5.3", "Newton displacement-norm tolerance; switch to initial stiffness after 100 iterations without convergence", "W01")
_add("kolozvari2019.min_aspect_ratio_baseline", 1.0, "1", _K, "Section 3.1", "baseline SFI-MVLEM zero horizontal stress assumption holds for cantilever walls with aspect ratio above 1.0; squat walls underpredict strength and stiffness", "W01")

# Kolozvari, Tran, Orakcal and Wallace, Part II (L107). Journal benchmark only.
_add("kolozvari2015ii.fsam.eta", 1.0, "1", "L107", "PDF p. 6, Calibration of Model Parameters",
     "Aggregate interlock friction coefficient used for all five planar wall tests", "W05")
_add("kolozvari2015ii.fsam.RW_A15_P10_S78.alpha", 0.005, "1", "L107", "PDF p. 6, Table 4, Test 4",
     "Dowel-action stiffness coefficient calibrated for specimen RW-A15-P10-S78 in the journal study", "W05")
_add("kolozvari2015ii.steel.a2", 0.15, "1", "L107", "PDF p. 5, Calibration of Model Parameters",
     "Menegotto-Pinto reinforcement transition parameter used in the journal study", "W04")

# Nonlinear concrete stress-strain models, read in their primary papers (2026-12-02)
_S = "L074"   # Scott, Park, Priestley 1982, ACI Journal 79(1), modified Kent-Park, eqs. 1-4
_add("scott1982.peak_strain_coeff", 0.002, "1", _S, "eq. 1-2", "strain at peak stress is 0.002 K (unconfined K = 1)", "C01")
_add("scott1982.residual_over_Kfc", 0.2, "1", _S, "eq. 2", "descending branch not less than 0.2 K f'c, K f'c = confined strength", "C04")
_add("scott1982.Z_coeff", 0.5, "1", _S, "eq. 4", "numerator of the softening slope Zm", "C04")
_add("scott1982.Z_hoop_coeff", 0.75, "1", _S, "eq. 4", "coefficient of rho_s sqrt(h''/s_h) in Zm", "C04")
_L = "L075"   # Saatcioglu and Razvi 1992, J. Struct. Eng. 118(6), eqs. 4-5, 12-16
_add("saatcioglu1992.k1_coeff", 6.7, "1", _L, "eq. 5", "k1 = 6.7 f_le^-0.17 with f_le in MPa", "C05")
_add("saatcioglu1992.k1_exponent", -0.17, "1", _L, "eq. 5", "exponent of the lateral pressure in k1", "C05")
_add("saatcioglu1992.peak_strain_factor", 5.0, "1", _L, "eq. 12-13", "eps1 = eps01 (1 + 5 K), K = k1 f_le / f'co", "C06")
_add("saatcioglu1992.residual_over_fcc", 0.2, "1", _L, "eq. 16, Fig. 7", "constant residual strength at 20 percent of the confined strength", "C04")
_add("saatcioglu1992.eps085_slow", 0.0038, "1", _L, "eq. 14-15", "strain at 85 percent of unconfined peak, slow loading, when no test value exists", "C07")
_add("saatcioglu1992.eps85_rho_coeff", 260.0, "1", _L, "eq. 14", "eps85 = 260 rho eps1 + eps085", "C07")
_P = "L065"   # Popovics 1973, Cem. Concr. Res. 3(5), eqs. 2, 3, 6, 9; printed in psi
_add("popovics1973.n_slope_per_psi", 0.4e-3, "1", _P, "eq. 3", "n = 0.4e-3 f0 + 1.0 with f0 in psi (normal-weight concrete)", "Concrete04 curve form")
_add("popovics1973.eps0_coeff_psi", 2.7e-4, "1", _P, "eq. 6", "eps0 = 2.7e-4 f0^(1/4) with f0 in psi", "Concrete04 curve form")
_add("popovics1973.E_over_Eo_numerator_psi", 2500.0, "1", _P, "eq. 9", "E/Eo = 1 + 2500/f0 with f0 in psi", "Concrete04 curve form")
_K2 = "L061"  # Karthik and Mander 2011, J. Struct. Eng. 137(2), Table 1
_add("karthik2011.eps_co_base", 0.0015, "1", _K2, "Table 1", "unconfined peak strain eps_co = 0.0015 + f'c / 70000 (f'c in MPa)", "C01")
_add("karthik2011.eps_co_fc_divisor", 70000.0, "1", _K2, "Table 1", "divisor of f'c in eps_co", "C01")
_add("karthik2011.eps_cc_factor", 5.0, "1", _K2, "Table 1", "eps_cc = eps_co [1 + 5 (K - 1)] after Mander 1988", "C06")
_add("karthik2011.eps_cu_over_eps_cc", 5.0, "1", _K2, "Table 1", "confined ultimate strain eps_cu = 5 eps_cc (a different rule from the Mander energy balance)", "C07")
_add("karthik2011.ft_coeff", 0.625, "1", _K2, "Table 1", "tensile strength f't = 0.625 sqrt(f'c), f'c in MPa", "C10 C16")
_add("karthik2011.eps_c1", 0.0036, "1", _K2, "Table 1", "end of the unconfined post-peak branch", "C02")
_add("karthik2011.fc1", 12.0, "MPa", _K2, "Table 1", "stress at the end of the unconfined post-peak branch", "C02")
_A = "L070"   # Attard and Setunge 1996, ACI Mater. J. 93(5), eqs. 9-10 (60 to 130 MPa triaxial tests)
_add("attard1996.eps_c_coeff_crushed", 4.26, "1", _A, "eq. 9, p. 437", "eps_c = (f'c/Ec) 4.26 / f'c^(1/4), crushed aggregate, f'c in MPa", "C01")
_add("attard1996.eps_c_coeff_gravel", 3.78, "1", _A, "eq. 10, p. 437", "same form for gravel aggregate", "C01")
# L070 read in full 2026-12-05 (all 10 pages, pp. 432-441; equation pages 436-439 viewed as images). Ledger:
# engineering/agent_edits/20261205_L070_attard_setunge_1996.md. REFERENCE_ONLY: no consumer in the building model.
for _n, _v, _u, _loc, _m in (
    ("ascending.Eti_over_Ec_at_fc_lo", 1.17, "1", "text before eq. 2, p. 436", "initial tangent Eti = 1.17 Ec at f'c = 20 MPa, varying linearly to Ec at 100 MPa"),
    ("ascending.Eti_fc_lo", 20.0, "MPa", "text before eq. 2, p. 436", "f'c at which Eti = 1.17 Ec"),
    ("ascending.Eti_fc_hi", 100.0, "MPa", "text before eq. 2, p. 436", "f'c at which Eti = Ec"),
    ("ascending.fpl_over_fc", 0.45, "1", "boundary condition d, p. 436", "Ec is the secant modulus at f_pl, 'usually 0.45 fc'"),
    ("Ec_aci318.coeff", 0.043, "1", "eq. 7, p. 437", "Ec = 0.043 rho^1.5 sqrt(f'c) MPa (ACI 318, rho surface-dry unit weight in kg/m3)"),
    ("Ec_aci318.rho_exponent", 1.5, "1", "eq. 7, p. 437", "exponent of the unit weight"),
    ("Ec_aci318.accuracy", 0.20, "1", "text after eq. 7, p. 437", "eq. 7 accurate to about +-20 percent for normal-strength concrete"),
    ("Ec_aci363.coeff", 3320.0, "1", "eq. 8, p. 437", "Ec = (3320 sqrt(f'c) + 6900) (rho/2320)^1.5 MPa (ACI 363R, Carrasquillo et al.)"),
    ("Ec_aci363.const", 6900.0, "MPa", "eq. 8, p. 437", "constant term of eq. 8"),
    ("Ec_aci363.rho_ref", 2320.0, "kg/m3", "eq. 8, p. 437", "reference unit weight of eq. 8"),
    ("eps_c.nsc_value", 0.002, "1", "text before eq. 9, p. 437", "strain at peak stress assumed for normal-strength concrete (Ec/secant at peak close to 2)"),
    ("uniaxial.eic_over_ec_const", 2.5, "1", "eq. 11, p. 437", "eps_ic/eps_c = 2.5 - 0.3 ln(f_c), f_c in MPa (from Mander, Collins and Dahl)"),
    ("uniaxial.eic_over_ec_slope", 0.3, "1", "eq. 11, p. 437", "coefficient of ln(f_c)"),
    ("uniaxial.fic_over_fc_const", 1.41, "1", "eq. 12, p. 437", "f_ic/f_c = 1.41 - 0.17 ln(f_c), f_c in MPa"),
    ("uniaxial.fic_over_fc_slope", 0.17, "1", "eq. 12, p. 437", "coefficient of ln(f_c)"),
    ("fo.k_coeff", 1.25, "1", "eq. 18, p. 438", "k = 1.25 [1 + 0.062 fr/fc] fc^-0.21 in fo/fc = (fr/ft + 1)^k (eq. 17)"),
    ("fo.k_fr_coeff", 0.062, "1", "eq. 18, p. 438", "coefficient of fr/fc in k"),
    ("fo.k_fc_exponent", -0.21, "1", "eq. 18, p. 438", "exponent of fc (MPa) in k"),
    ("ft.over_fsp", 0.9, "1", "text before eq. 19, p. 438", "tensile strength about 0.9 times the split-cylinder strength"),
    ("fsp.no_sf_coeff", 0.32, "1", "eq. 19, p. 438", "fsp = 0.32 fc^0.67 MPa, no silica fume"),
    ("fsp.no_sf_exponent", 0.67, "1", "eq. 19, p. 438", "exponent of fc, no silica fume"),
    ("fsp.sf_coeff", 0.62, "1", "eq. 19, p. 438", "fsp = 0.62 sqrt(fc) MPa, silica fume"),
    ("eo.const", 17.0, "1", "eq. 20, p. 438", "eps_o/eps_c = 1 + (17 - 0.06 fc)(fr/fc), fc in MPa"),
    ("eo.fc_coeff", 0.06, "1", "eq. 20, p. 438", "coefficient of fc in eq. 20"),
    ("fi.a", 5.06, "1", "eq. 22, p. 439", "fi/fo = (fic/fc - 1)/(5.06 (fr/fc)^0.57 + 1) + 1"),
    ("fi.b", 0.57, "1", "eq. 22, p. 439", "exponent b of eq. 21 for the inflection stress"),
    ("ei.a", 1.12, "1", "eq. 23, p. 439", "eps_i/eps_o = (eps_ic/eps_c - 2)/(1.12 (fr/fc)^0.26 + 1) + 2"),
    ("ei.b", 0.26, "1", "eq. 23, p. 439", "exponent of eq. 23"),
    ("ei.limit", 2.0, "1", "eq. 23, p. 439", "limit of eps_i/eps_o as fr/fc goes to infinity"),
    ("f2i.a", 6.35, "1", "eq. 24, p. 439", "f2i/fo = (f2ic/fc - 1)/(6.35 (fr/fc)^0.62 + 1) + 1, at eps_2i = 2 eps_i - eps_o"),
    ("f2i.b", 0.62, "1", "eq. 24, p. 439", "exponent of eq. 24"),
    ("f2ic.const", 1.45, "1", "eq. 25, p. 439", "f2ic/fc = 1.45 - 0.25 ln(fc), fc in MPa"),
    ("f2ic.slope", 0.25, "1", "eq. 25, p. 439", "coefficient of ln(fc)"),
    ("extrapolated.fi_const", 0.9772, "1", "eq. 26, p. 439", "fi/fo = 0.9772 - 0.0014 fc + 0.0586 fr/fc (R2 0.997), fit excluding fr/fc below 0.05"),
    ("extrapolated.fi_fc_coeff", 0.0014, "1", "eq. 26, p. 439", "coefficient of fc (MPa)"),
    ("extrapolated.fi_fr_coeff", 0.0586, "1", "eq. 26, p. 439", "coefficient of fr/fc"),
    ("extrapolated.ei_const", 1.923, "1", "eq. 27, p. 439", "eps_i/eps_o = 1.923 - 0.0046 fc + 0.1964 fr/fc (R2 0.997)"),
    ("extrapolated.ei_fc_coeff", 0.0046, "1", "eq. 27, p. 439", "coefficient of fc (MPa)"),
    ("extrapolated.ei_fr_coeff", 0.1964, "1", "eq. 27, p. 439", "coefficient of fr/fc"),
    ("extrapolated.R2", 0.997, "1", "eqs. 26-27, p. 439", "printed R2 of both regressions"),
    ("extrapolated.fr_over_fc_excluded_below", 0.05, "1", "text before eq. 26, p. 439", "data below fr/fc = 0.05 excluded from the regression"),
    ("scope.fc_model_min", 20.0, "MPa", "abstract and conclusions, pp. 432, 441", "model stated applicable from 20 MPa"),
    ("scope.fc_model_max", 130.0, "MPa", "abstract and conclusions", "model stated applicable up to 130 MPa"),
    ("scope.fc_tests_min", 60.0, "MPa", "abstract, p. 432", "lowest uniaxial strength tested"),
    ("scope.fr_min", 1.0, "MPa", "abstract, p. 432", "lowest confining pressure stated (Table 3 also lists 0.5 MPa, see discrepancy)"),
    ("scope.fr_max", 20.0, "MPa", "abstract, p. 432", "highest confining pressure"),
    ("scope.fr_over_fmax_normal_equals_proportional", 0.15, "1", "introduction, p. 432", "below about 0.15 confining over axial stress, normal and proportional triaxial loading give similar strength"),
    ("specimen.diameter", 100.0, "mm", "Specimen preparation, p. 433", "cylinder diameter"),
    ("specimen.height", 200.0, "mm", "Specimen preparation, p. 433", "cylinder height"),
    ("test.seating_load", 100.0, "kN", "Testing procedure, p. 434", "seating load before confinement and unloading end load"),
    ("test.age_days", 90.0, "1", "Testing procedure, p. 433", "most specimens tested at 90 days"),
    ("table2.rhyodacite_fc", 140.0, "MPa", "Table 2, p. 434", "aggregate compressive strength, Rhyodacite"),
    ("table2.hornfels_fc", 390.0, "MPa", "Table 2", "aggregate compressive strength, Hornfels"),
    ("table2.basalt_fc", 100.0, "MPa", "Table 2", "aggregate compressive strength, Vesicular Basalt"),
    ("table2.rhyodacite_E", 74000.0, "MPa", "Table 2", "aggregate elastic modulus, Rhyodacite"),
    ("table2.hornfels_E", 94000.0, "MPa", "Table 2", "aggregate elastic modulus, Hornfels"),
    ("table2.basalt_E", 56000.0, "MPa", "Table 2", "aggregate elastic modulus, Vesicular Basalt"),
):
    _add("attard1996." + _n, _v, _u, _A, _loc, "DIRECT_PUBLISHED: " + _m, "C01 C05 C07")
# Table 3 (p. 435): mix -> (fc, eps_c, Ec, silica fume, [(fr, fo, eps_o), ...]); silica fume in mixes a, b, c (p. 433)
ATTARD1996_TABLE3 = {
    "aR": (120.0, 0.0030, 55700.0, True, ((0.5, 125.0, 0.0026), (1.0, 128.0, 0.0029), (5.0, 165.0, 0.0038), (10.0, 192.0, 0.0053), (15.0, 220.0, 0.0060), (20.0, 234.0, 0.0080))),
    "bR": (120.0, 0.0028, 52800.0, True, ((5.0, 168.0, 0.0042), (10.0, 187.0, 0.0048), (15.0, 211.0, 0.0057))),
    "cR": (110.0, 0.0028, 55400.0, True, ((5.0, 150.0, 0.0035), (10.0, 175.0, 0.0044), (15.0, 192.0, 0.0060))),
    "dR": (100.0, 0.0027, 52900.0, False, ((1.0, 106.0, 0.0031), (5.0, 121.0, 0.0036), (10.0, 144.0, 0.0047), (15.0, 165.0, 0.0058))),
    "aB": (132.0, 0.0034, 49300.0, True, ((5.0, 180.0, 0.0050), (10.0, 200.0, 0.0058), (15.0, 222.0, 0.0078))),
    "dB": (126.0, 0.0034, 49400.0, False, ((5.0, 162.0, 0.0050), (10.0, 186.0, 0.0071), (15.0, 211.0, 0.0089))),
    "aH": (118.0, 0.0028, 57800.0, True, ((5.0, 154.0, 0.0038), (10.0, 173.0, 0.0049), (15.0, 201.0, 0.0062))),
    "bH": (110.0, 0.0028, 58700.0, True, ((5.0, 153.0, 0.0041), (10.0, 164.0, 0.0055), (15.0, 185.0, 0.0059))),
    "cH": (100.0, 0.0026, 54600.0, True, ((5.0, 127.0, 0.0039), (10.0, 153.0, 0.0052), (15.0, 169.0, 0.0075))),
    "dH": (96.0, 0.0028, 55800.0, False, ((5.0, 119.0, 0.0037), (10.0, 147.0, 0.0052), (15.0, 157.0, 0.0053))),
    "eH": (60.0, 0.0021, 45100.0, False, ((1.0, 67.0, 0.0027), (5.0, 98.0, 0.0048), (10.0, 122.0, 0.0076), (15.0, 145.0, 0.0099))),
}
for _mix, (_fc, _ec, _Ec, _sf, _rows) in ATTARD1996_TABLE3.items():
    _t3 = "Table 3, p. 435"
    _add(f"attard1996.table3.{_mix}.fc", _fc, "MPa", _A, _t3, f"DIRECT_PUBLISHED: uniaxial strength of mix {_mix}", "C01")
    _add(f"attard1996.table3.{_mix}.eps_c", _ec, "1", _A, _t3, f"DIRECT_PUBLISHED: uniaxial strain at peak, mix {_mix}", "C01")
    _add(f"attard1996.table3.{_mix}.Ec", _Ec, "MPa", _A, _t3, f"DIRECT_PUBLISHED: elastic modulus, mix {_mix}", "C01")
    for _fr, _fo, _eo in _rows:
        _tag = f"{_fr:g}".replace(".", "p")
        _add(f"attard1996.table3.{_mix}.fr{_tag}.fo", _fo, "MPa", _A, _t3, f"DIRECT_PUBLISHED: confined peak stress, mix {_mix}, fr {_fr:g} MPa", "C05")
        _add(f"attard1996.table3.{_mix}.fr{_tag}.eps_o", _eo, "1", _A, _t3, f"DIRECT_PUBLISHED: strain at confined peak, mix {_mix}, fr {_fr:g} MPa", "C06")
for _n, _v, _u, _loc, _m in (
    ("table3_fr_0p5_and_1_rows", 0.5, "MPa", "Table 3 (p. 435) vs abstract and Testing procedure (pp. 432-433)",
     "Table 3 lists aR at fr 0.5 and 1.0 MPa, dR and eH at 1 MPa; the text states pressures of 1 to 20 MPa and says only Mix aR was also tested at 1 and 20 MPa"),
    ("specimen_height_in", 7.78, "in", "Testing procedure, p. 433 vs Specimen preparation",
     "the cell description converts 200 mm to 7.78 in.; the specimen section prints 7.87 in. (200 mm = 7.874 in.)"),
    ("eq2_B_fpl_point", 1.0, "1", "eq. 2 vs boundary condition d, p. 436",
     "LOCATOR ONLY (flag): printed B differs from the root of conditions a-d by (signed, printed minus exact) (1 - alpha)/(alpha (1 - fpl/fo)); exact only for alpha = 1. "
     "Example fc 80 MPa, Ec 40,000 MPa (alpha 1.0425): printed curve gives 0.4452 fo at eps = fpl/Ec instead of 0.45 fo. Printed form kept as default"),
):
    _add("attard1996.discrepancy." + _n, _v, _u, _A, _loc, "DOCUMENTED_DISCREPANCY: " + _m, "C01")

# L071 Bosco, Ghersi and Leanza, 14WCEE 2008, paper 14_08-02-0067, read in full 2026-12-05 (all 8 pages; pp. 3 and 6 viewed as images).
# Ledger: engineering/agent_edits/20261205_L071_bosco_ghersi_leanza_2008.md. REFERENCE_ONLY except where a consumer is named in the register.
_BG = "L071"
for _n, _v, _u, _loc, _m in (
    ("ecu.base", 0.004, "1", "eq. 3.1, p. 3", "eps_cu = 0.004 + 1.4 rho_v fyh eps_shu / f'cc (cited to Priestley et al. 2007), confined concrete"),
    ("ecu.coeff", 1.4, "1", "eq. 3.1, p. 3", "coefficient of rho_v fyh eps_shu / f'cc"),
    ("hoop.eps_shu", 0.10, "1", "text after eq. 3.1, p. 3", "ultimate strain of the hoops used in eq. 3.1"),
    ("steel.eps_su_limit", 0.04, "1", "Sec. 3, p. 3", "conventional longitudinal steel strain limit used in the examples, 'according to Eurocode suggestions' (bar slip and buckling)"),
    ("steel.eps_ult_typical", 0.10, "1", "Sec. 3, p. 3", "actual ultimate steel strain 'usually about 0.10 or more'"),
    ("concrete.eps_cu_unconfined", 0.0035, "1", "Sec. 3, p. 3", "ultimate compressive strain of unconfined (cover) concrete"),
    ("Lsp.coeff", 0.022, "1", "Sec. 5, p. 5", "strain penetration length L_SP = 0.022 fy db (Priestley et al. 2007; fy in MPa)"),
    ("Lp.l_coeff", 0.05, "1", "eq. 5.1, p. 6", "plastic hinge width L_P = 0.05 l + L_SP, l = cantilever length (critical section to contraflexure)"),
    ("tension_shift.coeff", 0.5, "1", "Sec. 5, p. 5", "moment diagram shifted by dz = 0.5 z cot(theta)"),
    ("Kg.beam_coeff", 6.0, "1", "Sec. 6, p. 6", "conventional beam stiffness Kg = 6 Ec Ig / L (equal end rotations)"),
    ("Kg.column_coeff", 12.0, "1", "Sec. 7, p. 7", "conventional column stiffness Kg = 12 Ec Ig / h^3 (fixed-fixed sway)"),
    ("n_conventional", 15.0, "1", "Sec. 2, p. 2", "conventional homogenisation factor n = Es/Ec (includes creep; not for seismic response)"),
    ("ec8.cracked_fraction", 0.5, "1", "Sec. 1, p. 1", "Eurocode 8 quotation: stiffness one-half of the uncracked stiffness"),
    ("fema356.beam_fraction", 0.5, "1", "Sec. 1, p. 1", "FEMA 356 as quoted: one-half for beams and low-compression columns"),
    ("fema356.column_high_fraction", 0.7, "1", "Sec. 1, p. 1", "FEMA 356 as quoted: 70 percent for compression above 50 percent of the concrete resistance"),
    ("fema356.low_axial_ratio", 0.30, "1", "Sec. 1, p. 1", "upper axial ratio of the one-half rule"),
    ("fema356.high_axial_ratio", 0.50, "1", "Sec. 1, p. 1", "lower axial ratio of the 70 percent rule"),
    ("model.elements", 100.0, "1", "Sec. 5, p. 5", "number of member subdivisions given as an example ('e.g., one hundred')"),
    ("mphi_example.b", 300.0, "mm", "Sec. 4, p. 4", "30 x 60 cm section of Fig. 4: width"),
    ("mphi_example.h", 600.0, "mm", "Sec. 4, p. 4", "depth"),
    ("mphi_example.rho_l", 0.0105, "1", "Sec. 4, p. 4", "longitudinal reinforcement ratio"),
    ("mphi_example.hoop_d", 8.0, "mm", "Sec. 4, p. 4", "hoop diameter"),
    ("mphi_example.hoop_s", 100.0, "mm", "Sec. 4, p. 4", "hoop spacing (10 cm)"),
    ("mphi_example.N", -2000.0, "kN", "Sec. 5 text on Fig. 4a, p. 5", "axial force of Fig. 4a (compression negative); Fig. 4b uses -1000 to -4000 kN"),
    ("beam_example.L", 5.50, "m", "Sec. 6, p. 6", "beam span"),
    ("beam_example.b", 300.0, "mm", "Sec. 6, p. 6", "beam width (30 x 50 cm)"),
    ("beam_example.h", 500.0, "mm", "Sec. 6, p. 6", "beam depth"),
    ("beam_example.As", 6.0, "cm2", "Sec. 6, p. 6", "As = As' = 6 cm2, constant along the beam"),
    ("beam_example.hoop_d", 8.0, "mm", "Sec. 6, p. 6", "hoop diameter"),
    ("beam_example.hoop_s", 250.0, "mm", "Sec. 6, p. 6", "hoop spacing"),
    ("beam_example.K_over_Kg", 0.20, "1", "Sec. 6, p. 6 (Fig. 6b)", "secant stiffness 'about 0.20' of Kg = 6 Ec Ig / L (C20/25, B450C)"),
    ("column_example.h", 3.00, "m", "Sec. 7, p. 7", "inter-storey height of the non-seismically designed column"),
    ("column_example.b", 300.0, "mm", "Sec. 7, p. 7", "column width (30 x 40 cm)"),
    ("column_example.d", 400.0, "mm", "Sec. 7, p. 7", "column depth"),
    ("column_example.As", 8.0, "cm2", "Sec. 7, p. 7", "As = As' = 8 cm2"),
    ("column_example.hoop_s", 250.0, "mm", "Sec. 7, p. 7", "hoop spacing (8 mm hoops)"),
    ("column_example.N", -560.0, "kN", "Sec. 7, p. 7", "axial force (compression negative)"),
    ("column_example.F_over_FRd_drop", 0.4, "1", "Sec. 7, p. 7 (Fig. 7b)", "secant stiffness decreases rapidly above F/FRd = 0.4"),
):
    _add("bosco2008." + _n, _v, _u, _BG, _loc, "DIRECT_PUBLISHED: " + _m, "C07 C08")
_add("bosco2008.discrepancy.barnard_bernard", 1965.0, "1", _BG, "Sec. 5 (p. 5) vs reference list (p. 8)",
     "DOCUMENTED_DISCREPANCY: LOCATOR ONLY (year, not a parameter): the plastic-hinge source is cited 'Barnard and Johnson, 1965' in the text and listed as 'Bernard, P.R.' in the references", "C07")

# L072 Niroomandi, Pampanin, Dhakal and Soleymani Ashtiani, 2016 NZSEE Conference (O-48), read in full 2026-12-05 (all 12 pages; pp. 3 and 5 viewed).
# Two uploads compared (NZSEE16 final 2016-04-03 and O-48 draft 2016-03-25): same equations, tables and numbers; only reference years and
# heading layout differ. Ledger: engineering/agent_edits/20261205_L072_niroomandi_2016_nzsee.md.
_NI = "L072"
for _n, _v, _u, _loc, _m in (
    ("Ec_coeff", 5000.0, "1", "eq. 1, p. 3", "Ec = 5000 sqrt(f'c) MPa (cited to Priestley et al. 2007)"),
    ("ecu.base", 0.004, "1", "eq. 2, p. 3", "eps_cu = 0.004 + 1.4 rho_s fyh eps_su / f'cc (Priestley et al. 1996, conservative estimate of Mander et al. 1988)"),
    ("ecu.coeff", 1.4, "1", "eq. 2, p. 3", "coefficient of rho_s fyh eps_su / f'cc"),
    ("ecu.flexure_factor", 1.5, "1", "text after eq. 2, p. 3", "eps_cu taken as 1.5 times the eq. 2 value (eq. 2 'conservative by at least 50%' in bending, after Priestley et al. 1996)"),
    ("eps_su_uls", 0.06, "1", "Sec. 3, p. 5", "hoop/bar strain at maximum stress taken as the ultimate-limit-state value 0.06 (Kowalsky 2000; NZSEE 2006) in the absence of test data"),
    ("Gf.coeff", 0.065, "1", "eq. 3, p. 3", "Gf = 0.065 ln(1 + f'c/10) (Remmel 1994); unit of Gf not printed (N/mm if f'c in MPa, by Remmel's form)"),
    ("Gf.fc_ref", 10.0, "MPa", "eq. 3, p. 3", "f'c divisor in eq. 3"),
    ("wall_aspect_threshold", 4.0, "1", "Sec. 1, p. 1", "section length/width above which a 'column' is treated as a wall ('e.g. four')"),
    ("kabeyasawa.deformation_ratio_lo", 1.2, "1", "Sec. 1, p. 2", "Kabeyasawa et al. 2014: uni-/bi-directional ultimate deformation ratio, lower"),
    ("kabeyasawa.deformation_ratio_hi", 1.33, "1", "Sec. 1, p. 2", "same, upper"),
    ("shell.dof_per_node", 5.0, "1", "Sec. 2.2, p. 4", "DIANA Q20SH curved shell: three translations and two rotations per node"),
    ("loading.oop_over_ip_lo", 0.33, "1", "Sec. 3, p. 5", "out-of-plane peak drift 33 percent larger than in-plane (lower option)"),
    ("loading.oop_over_ip_hi", 0.50, "1", "Sec. 3, p. 5", "out-of-plane peak drift 50 percent larger (upper option)"),
    ("result.strength_drop_WC", 0.036, "1", "Sec. 3.1, p. 8", "flexural strength decrease under bi-directional loading, WC (3.6 percent)"),
    ("result.strength_drop_WD", 0.021, "1", "Sec. 3.1, p. 8", "same, WD (2.1 percent)"),
    ("result.disp_capacity_drop_WC", 0.472, "1", "Sec. 3.1, p. 8", "displacement capacity decrease, WC (47.2 percent)"),
    ("result.disp_capacity_drop_WD", 0.320, "1", "Sec. 3.1, p. 8", "displacement capacity decrease, WD (32.0 percent)"),
    ("result.ultimate_strength_loss", 0.20, "1", "Sec. 3.1, p. 8", "ultimate displacement defined at 20 percent strength loss"),
    ("WC.be_width", 150.0, "mm", "Table 1, p. 5", "WC boundary element 150 x 300 mm: thickness"),
    ("WC.be_length", 300.0, "mm", "Table 1", "WC boundary element length"),
    ("WC.be_bars", 8.0, "1", "Table 1", "WC boundary longitudinal bars, 8 D13"),
    ("WC.be_hoop_s", 33.0, "mm", "Table 1", "WC boundary hoops D4 at 33 mm"),
    ("WC.web_length", 1150.0, "mm", "Table 1 and Fig. 4", "WC web length"),
    ("WC.web_t", 150.0, "mm", "Table 1", "WC web thickness"),
    ("WC.web_s", 50.0, "mm", "Table 1", "WC web 2 D4 at 50 mm, both directions"),
    ("WD.be_width", 100.0, "mm", "Table 1", "WD boundary element 100 x 450 mm: thickness"),
    ("WD.be_length", 450.0, "mm", "Table 1", "WD boundary element length"),
    ("WD.be_bars", 12.0, "1", "Table 1", "WD boundary longitudinal bars, 12 D10"),
    ("WD.be_hoop_s", 33.0, "mm", "Table 1", "WD boundary hoops D4 at 33 mm"),
    ("WD.web_length", 850.0, "mm", "Table 1 and Fig. 4", "WD web length"),
    ("WD.web_t", 100.0, "mm", "Table 1", "WD web thickness"),
    ("WD.web_s", 75.0, "mm", "Table 1", "WD web 2 D4 at 75 mm"),
    ("specimen.axial", 675.0, "kN", "Table 1", "axial force, WC and WD"),
    ("specimen.shear_span", 1925.0, "mm", "Table 1", "wall height / in-plane shear span M/V"),
    ("table2.WC1D.fc", 29.1, "MPa", "Table 2, p. 5", "concrete compressive strength"),
    ("table2.WC2D.fc", 30.6, "MPa", "Table 2", "concrete compressive strength"),
    ("table2.WD1D.fc", 31.2, "MPa", "Table 2", "concrete compressive strength"),
    ("table2.WD2D.fc", 32.1, "MPa", "Table 2", "concrete compressive strength"),
    ("table2.WC1D.ft", 1.4, "MPa", "Table 2", "concrete tensile strength"),
    ("table2.WC2D.ft", 2.1, "MPa", "Table 2", "concrete tensile strength"),
    ("table2.WD1D.ft", 2.1, "MPa", "Table 2", "concrete tensile strength"),
    ("table2.WD2D.ft", 1.78, "MPa", "Table 2", "concrete tensile strength"),
    ("table3.D13.fy", 345.0, "MPa", "Table 3, p. 5", "yield strength"), ("table3.D10.fy", 365.0, "MPa", "Table 3", "yield strength"),
    ("table3.D4.fy", 380.0, "MPa", "Table 3", "yield strength"),
    ("table3.D13.Es", 186000.0, "MPa", "Table 3", "Young's modulus"), ("table3.D10.Es", 185000.0, "MPa", "Table 3", "Young's modulus"),
    ("table3.D4.Es", 167000.0, "MPa", "Table 3", "Young's modulus"),
    ("table3.D13.fu", 480.0, "MPa", "Table 3", "ultimate strength"), ("table3.D10.fu", 505.0, "MPa", "Table 3", "ultimate strength"),
    ("table3.D4.fu", 494.0, "MPa", "Table 3", "ultimate strength"),
):
    _add("niroomandi2016." + _n, _v, _u, _NI, _loc, "DIRECT_PUBLISHED: " + _m, "C07 C08 W07")
for _i, _d in enumerate((400.0, 300.0, 200.0, 150.0, 100.0, 75.0, 50.0, 37.5)):
    _add(f"niroomandi2016.drift_ip_{_i + 1}", 1.0 / _d, "1", _NI, "Sec. 3, p. 5", f"DIRECT_PUBLISHED: in-plane target drift 1/{_d:g}", "W07")
for _i, _d in enumerate((300.0, 200.0, 150.0, 100.0, 75.0, 50.0, 37.5, 25.0)):
    _add(f"niroomandi2016.drift_oop_{_i + 1}", 1.0 / _d, "1", _NI, "Sec. 3, p. 5", f"DIRECT_PUBLISHED: out-of-plane target drift 1/{_d:g}", "W07")
for _n, _v, _u, _loc, _m in (
    ("ecu_factor_eq_ref", 1.0, "1", "text after eq. 2, p. 3",
     "LOCATOR ONLY (equation number, not a parameter): '1.5 times of that resulting from Eq. (1)'; Eq. (1) is Ec, the strain is Eq. (2)"),
    ("figure9_caption_twice", 9.0, "1", "pp. 7-8", "LOCATOR ONLY (figure number): two captions read 'Figure 9' (WD-1D model and the bi-directional deformation); the text cites Figs. 7 and 8 for WD-1D and WD-2D"),
    ("table1_shear_span_label", 1925.0, "mm", "Table 1, p. 5", "row labelled 'Wall height / In-plane shear span ratio, M/V (mm)': a ratio label with a length value; read as M/V = 1925 mm"),
    ("kabeyasawa_ratio_direction", 1.2, "1", "Sec. 1, p. 2", "sentence says smaller deformations 'under bi-directional loading were observed in those tested under uni-directional loading by 1.2 to 1.33 times'; read as uni/bi = 1.2-1.33"),
    ("draft_reference_years", 2011.0, "1", "Fig. 1 caption and references, O-48 draft vs NZSEE16 final",
     "LOCATOR ONLY (year): draft O-48 cites Elwood et al. 2011 (caption) / 2014 (references) and Mander 1988b; the final cites 2012 and 1988. No numerical value differs between the two uploads"),
):
    _add("niroomandi2016.discrepancy." + _n, _v, _u, _NI, _loc, "DOCUMENTED_DISCREPANCY: " + _m, "W07")
_C = "L095"   # Chen and Moehle 2024, ACI Struct. J. 121(2), eqs. 2-3, Table A1
_add("chen_moehle2024.be_c1_coeff", 2.0, "1", _C, "eq. 2", "effective slab width be = 2 c1 + l1/3 at interior slab-column connections (Hwang and Moehle 2000)", "slab outrigger")
_add("chen_moehle2024.be_span_fraction", 1.0 / 3.0, "1", _C, "eq. 2", "span fraction l1/3 in be", "slab outrigger")
_add("chen_moehle2024.beta_min_nonprestressed", 1.0 / 3.0, "1", _C, "eq. 3", "cracking factor beta = 4 c1/l1 not below 1/3 (Hwang and Moehle; Vanderbilt and Corley)", "slab outrigger")
_add("chen_moehle2024.beta_min_posttensioned", 0.5, "1", _C, "text after eq. 3", "lower limit 1/2 for post-tensioned slabs (Kang and Wallace 2005)", "slab outrigger")
_add("chen_moehle2024.be_over_l2_wall", 0.88, "1", _C, "Table A1", "effective width ratio b/l2 at a flanged-wall connection, lower story", "slab outrigger")
_add("chen_moehle2024.be_over_l2_column", 0.40, "1", _C, "Table A1", "effective width ratio b/l2 at the column side, lower story", "slab outrigger")

# Mander, Priestley & Park 1988, J. Struct. Eng. 114(8):1804-1826 (L031), read in full 2026-12-02.
_M = "L031"
_add("mander1988.Ec_coeff", 5000.0, "1", _M, "eq. 7", "tangent modulus Ec = 5000 sqrt(f'co) MPa (the paper's own value; not EN or ACI)", "C01 C05")
_add("mander1988.peak_strain_factor", 5.0, "1", _M, "eq. 5", "eps_cc = eps_co [1 + 5 (f'cc/f'co - 1)]; eps_co = 0.002 generally assumed", "C06")
_add("mander1988.fcc_c1", 1.254, "1", _M, "eq. 29", "f'cc = f'co (-1.254 + 2.254 sqrt(1 + 7.94 f'l/f'co) - 2 f'l/f'co), circular equal-pressure closed form", "C05")
_add("mander1988.fcc_c2", 2.254, "1", _M, "eq. 29", "second coefficient of the closed form", "C05")
_add("mander1988.fcc_c3", 7.94, "1", _M, "eq. 29", "third coefficient of the closed form", "C05")
_add("mander1988.ineffective_parabola_over_6", 1.0 / 6.0, "1", _M, "text before eq. 21", "ineffective plan area per clear bar spacing is (w'i)^2 / 6 (45 degree parabola)", "C05")
_add("mander1988.Usf_MJ_per_m3", 110.0, "MJ/m3", _M, "eq. 62", "hoop-steel fracture energy per unit volume, independent of bar size and grade within +/-10 percent", "C07")
_add("mander1988.Uco_coeff_MJ_per_m3", 0.017, "MJ/m3", _M, "eq. 63", "area under the unconfined curve is 0.017 sqrt(f'co) MJ/m3, f'co in MPa", "C07")

# ------------------------------------------------------------------ dampers
_add("yang.damping_coeff_limit", 700.0, "kN/(mm/s)^a", "L057", "design constraint: below 700 kN/(mm/s)^0.3 (commonly available products)",
     "design-constraint upper limit on the damping coefficient (commonly available products); also the value of the initial trial rows, unit kN/(mm/s)^alpha; not an optimum", "D02b")
_add("yang.damping_coeff_optimised_a", 635.0, "kN/(mm/s)^a", "L057", "optimisation result tables", "optimised damping coefficient, kN/(mm/s)^0.3", "D02b")
_add("yang.damping_coeff_optimised_b", 665.0, "kN/(mm/s)^a", "L057", "optimisation result tables", "optimised damping coefficient, kN/(mm/s)^0.3", "D02b")
_add("yang.alpha", 0.3, "1", "L057", "design constraint (2)", "damping exponent", "D01")
_add("akcelyan.tested.alpha", 0.38, "1", "L092", "Table 1", "exponent of the tested nonlinear viscous dampers (not 0.3)", "D01")
_add("akcelyan.tested.Kd_min", 119.0, "kN/mm", "L092", "Table 1 (value marked estimated)", "smallest tested damper-portion stiffness", "D03")
_add("akcelyan.tested.Kd_max", 438.0, "kN/mm", "L092", "Table 1", "largest tested damper-portion stiffness", "D03")
_add("akcelyan.tested.Ks_min", 60.0, "kN/mm", "L092", "Table 1", "smallest tested damper-with-support (series) stiffness", "D03")
_add("akcelyan.tested.Ks_max", 179.0, "kN/mm", "L092", "Table 1", "largest tested damper-with-support (series) stiffness", "D03")


# ------------------------------------------------------------------ steel braces
# Option 1: Uriz and Mahin 2008, PEER 2008/08 (L053) -- brace discretisation
_U = "L053"
_uc = "Sec. 4.6 modelling recommendations 1-3 (report p. 94, PDF p. 118; locator corrected 2026-12-05 from p. 93)"
_add("uriz2008.brace.n_elements", 2.0, "1", _U, _uc, "inelastic beam-column elements per brace (symmetric buckling)", "S02")
_add("uriz2008.brace.n_elements_asymmetric", 4.0, "1", _U, _uc, "upper count (three or four) if asymmetric buckling is likely", "S02")
_add("uriz2008.brace.camber_min", 0.0005, "1", _U, _uc, "initial midspan camber, 0.05 percent of brace length (lower end)", "S02")
_add("uriz2008.brace.camber_max", 0.0010, "1", _U, _uc, "initial midspan camber, 0.1 percent of brace length (upper end)", "S02")
_add("uriz2008.brace.layers_min", 10.0, "1", _U, _uc, "fibre layers across the section depth, lower end", "S02")
_add("uriz2008.brace.layers_max", 15.0, "1", _U, _uc, "fibre layers across the section depth, upper end", "S02")
_add("uriz2008.brace.flange_layers", 5.0, "1", _U, _uc, "layers used near each most-stressed (flange) edge", "S02")
_add("uriz2008.brace.integration_points", 3.0, "1", _U, "Section 4.4.3 (three recommended; two under-integrates)", "integration points per inelastic element", "S02")
_add("uriz2008.steel02.b", 0.003, "1", _U, "Chapter 4 OpenSees listing, Steel02 card of the 4 in. pipe specimen", "post-yield ratio of the specimen example (specimen value, not a building value)", "S02")
_add("uriz2008.steel02.R0", 20.0, "1", _U, "Chapter 4 OpenSees listing, Steel02 card", "Steel02 R0 of the specimen example", "S02")
_add("uriz2008.steel02.cR1", 0.925, "1", _U, "Chapter 4 OpenSees listing, Steel02 card", "Steel02 cR1 of the specimen example", "S02")
_add("uriz2008.steel02.cR2", 0.15, "1", _U, "Chapter 4 OpenSees listing, Steel02 card", "Steel02 cR2 of the specimen example", "S02")
_add("uriz2008.steel02.a1", 0.0005, "1", _U, "Chapter 4 OpenSees listing, Steel02 card", "isotropic hardening a1 of the specimen example", "S02")
_add("uriz2008.steel02.a2", 0.01, "1", _U, "Chapter 4 OpenSees listing, Steel02 card", "isotropic hardening a2 of the specimen example", "S02")
_add("uriz2008.steel02.a3", 0.0005, "1", _U, "Chapter 4 OpenSees listing, Steel02 card", "isotropic hardening a3 of the specimen example", "S02")
_add("uriz2008.steel02.a4", 0.01, "1", _U, "Chapter 4 OpenSees listing, Steel02 card", "isotropic hardening a4 of the specimen example", "S02")

# L053 full read (2026-12-05, all pages with content opened, PDF 1-394; PEER series list PDF 395-401 not read; ledger in engineering/agent_edits/20261205_L053_uriz_mahin_peer2008_08.md).
# Report page = PDF page - 25 (Ch. 1-3), - 24 (Ch. 4-5), - 23 (Ch. 6), - 22 (Ch. 7), - 21 (Ch. 8-9). Specimen, test and example-building values of
# US conventional braces and BRBs: REFERENCE_ONLY, nothing reads them for the RC core-outrigger building.
_UD, _UX = "DIRECT_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: "
for _k, _p, _u, _loc, _m in (
    # Ch. 4 parameter study and validation (pp. 77-93)
    ("ch4.study.kl_over_r", 80.0, "1", "Sec. 4.4 (p. 77)", "slenderness of the 4 in. extra-strong pipe strut (Black et al. 1980) used in the parameter study"),
    ("ch4.study.length", 118.4, "in", "Sec. 4.4 (p. 77)", "clevis-to-clevis length of the study strut"),
    ("ch4.study.d_over_t", 13.4, "1", "Sec. 4.4 (p. 77)", "D/t of the study strut (compact)"),
    ("ch4.study.fy", 24.0, "ksi", "Sec. 4.4 (pp. 77, 79)", "reported yield strength used in the parameter study material"),
    ("ch4.study.E", 29000.0, "ksi", "Sec. 4.4 (p. 79)", "elastic modulus of the parameter-study Menegotto-Pinto material"),
    ("ch4.study.b", 0.003, "1", "Sec. 4.4 (p. 79)", "kinematic hardening ratio 0.3 percent (equal to the listing value uriz2008.steel02.b)"),
    ("ch4.study.camber_ratio_mesh_studies", 0.0005, "1", "Secs. 4.4.2, 4.4.3 (pp. 82, 85)", "midspan camber 0.05 percent of length in the element and integration-point studies"),
    ("ch4.validation.fibres.hss_flange", 6.0, "1", "Sec. 4.5 (p. 88)", "fibres across each flange depth, hollow tubes"),
    ("ch4.validation.fibres.hss_web", 6.0, "1", "Sec. 4.5 (p. 88)", "fibres along the web, hollow tubes"),
    ("ch4.validation.fibres.wf_flange", 5.0, "1", "Sec. 4.5 (p. 88)", "fibres per flange, wide flange"),
    ("ch4.validation.fibres.pipe_thickness", 2.0, "1", "Sec. 4.5 (p. 88)", "fibres through the pipe wall"),
    ("ch4.validation.fibres.pipe_perimeter", 30.0, "1", "Sec. 4.5 (p. 88)", "fibres around the pipe perimeter"),
    # Ch. 5 fatigue (pp. 95-127) and Appendix A
    ("fatigue.wf.m", -0.458, "1", "Fig. 5.6, Sec. 5.3.4 (p. 112), Sec. 5.4 (p. 123), Table 6.16", "Coffin-Manson m, wide-flange members in flexure (Ballio-Castiglioni data via OpenSees strains)"),
    ("fatigue.wf.eps0", 0.191, "1", "Fig. 5.6, Sec. 5.4 (p. 123), Table 6.16 (p. 224)", "eps0, wide-flange members (text of Sec. 5.3.4 prints 0.190, see discrepancy key)"),
    ("fatigue.hss_reinforced.m", -0.5, "1", "Sec. 5.3.5.2 (p. 117), Fig. 5.9, Table 6.16", "m, HSS 6x6x3/8 braces with reinforced net section (midspan fracture)"),
    ("fatigue.hss_reinforced.eps0", 0.095, "1", "Sec. 5.3.5.2 (p. 117), Fig. 5.9, Table 6.16", "eps0, same braces; calibrated with 20 elements per brace"),
    ("fatigue.hss_net_unreinforced.m", -0.458, "1", "Sec. 5.3.5.3 (p. 122), Sec. 5.4", "m assumed equal to the WF value for the unreinforced net section"),
    ("fatigue.hss_net_unreinforced.eps0", 0.091, "1", "Sec. 5.3.5.3 (p. 122), Fig. 5.13", "eps0 of the unreinforced net-section fibres"),
    ("fatigue.brb_single_test.m", -0.458, "1", "Sec. 5.4 (p. 124)", "m assumed for the BRB core (sign printed positive in the text, see discrepancy key)"),
    ("fatigue.brb_single_test.eps0", 0.12, "1", "Sec. 5.4 (p. 124), Sec. 8.3.2", "eps0 fitted to ONE constant-amplitude BRB test to failure (Black et al. 2002); used for the 3VB, 6VB frames"),
    ("fatigue.rebar_brown_kunnath.m", -0.43, "1", "Sec. 5.4 (p. 125)", "m for grade 60 bars without buckling as quoted from Brown and Kunnath (2000)"),
    ("fatigue.rebar_brown_kunnath.eps0", 0.081, "1", "Sec. 5.4 (p. 125)", "eps0, same quotation"),
    ("fatigue.min_elements_for_strain", 20.0, "1", "Sec. 5.3.5.1 (p. 115), Sec. 5.4 (p. 126)", "minimum elements per buckling brace to compute local strain histories for fatigue (2 suffice only for global response)"),
    ("fatigue.net_section_length_over_gusset_t", 4.0, "1", "Sec. 5.3.5.3 (p. 118), Fig. 5.12", "modelled net-section length = 4 x gusset plate thickness"),
    ("fatigue.lee_goel.weight_delta1", 0.1, "1", "Eq. 5.1 (p. 100)", "weight of the early (straightening) part of a tension excursion, Lee and Goel (1987); C_S of Eqs. 5.2-5.4 is NOT printed"),
    ("fatigue.lee_goel.point_B_over_Py", 1.0 / 3.0, "1", "Fig. 5.2 (p. 100)", "point B where the tension load reaches Py/3"),
    ("fatigue.appendix_a.failed_stress_modifier", 1.0e-3, "1", "Appendix A (pp. A-4, A-5)", "a failed fibre returns 1e-3 times the wrapped stress and tangent (text says zero, see discrepancy key)"),
    ("brb.cumulative_capacity_over_dby", 300.0, "1", "Sec. 5.4 (p. 124)", "typical cumulative plastic deformation capacity 300 x nominal yield displacement (conventional BRB method)"),
    ("brb.example_mu", 4.0, "1", "Sec. 5.4 (p. 124)", "worked example amplitude"),
    ("brb.example_nf", 25.0, "1", "Sec. 5.4 (p. 124)", "worked example result 300/(4(4-1)) = 25 cycles"),
    # Ch. 6 BRBF tests (Nippon Steel unbonded braces) and SCBF-1
    ("brbf.core_fy", 40.9, "ksi", "Table 6.3 (p. 142)", "core yield strength JIS SN400B (mill certificate)"),
    ("brbf.core_fu", 62.2, "ksi", "Table 6.3 (p. 142)", "core ultimate strength"),
    ("brbf.cp1.area", 6.33, "in2", "Table 6.3 (p. 142)", "core area CP-1A, CP-1B, CP-2"),
    ("brbf.cp3.area", 11.69, "in2", "Table 6.3 (p. 142)", "core area CP-3 (cruciform)"),
    ("brbf.cp1.yield_length", 93.1, "in", "Table 6.3", "yield length CP-1A/B (overall 118 in)"),
    ("brbf.cp2.yield_length", 157.8, "in", "Table 6.3", "yield length CP-2 (overall 185.9 in)"),
    ("brbf.cp3.yield_length", 134.2, "in", "Table 6.3", "yield length CP-3 (overall 185.9 in)"),
    ("brbf.frame_fy", 55.0, "ksi", "Table 6.2 (p. 141)", "A572 Gr 50 frame members, mill certificate average"),
    ("brbf1.dby", 0.37, "in", "Table 6.7 (p. 150)", "BRBF-1 first-yield storey control displacement"),
    ("brbf1.dbm", 1.75, "in", "Table 6.7", "BRBF-1 design-drift displacement"),
    ("brbf1.sum_mu_p", 256.9, "1", "Table 6.9 (p. 158)", "BRBF-1 cumulative inelastic axial deformation / brace yield displacement"),
    ("brbf2.sum_mu_p", 262.2, "1", "Table 6.11 (p. 167)", "BRBF-2 cumulative inelastic deformation"),
    ("brbf3.sum_mu_p", 218.9, "1", "Table 6.13 (p. 178)", "BRBF-3 up to beam fracture"),
    ("brb.aisc_seaoc_min_cumulative", 140.0, "1", "Sec. 6.2.3.2 (p. 157)", "AISC/SEAOC (2001) brace-test requirement 140 x dby, as quoted"),
    ("brb.aisc2005_min_cumulative", 200.0, "1", "Sec. 6.4.3 (p. 201)", "AISC 2005 individual-brace requirement 200 x dby, as quoted"),
    ("brbf.gusset_share_min", 0.10, "1", "Sec. 6.3.2.1 (p. 188)", "share of measured 'brace' displacement taking place in the gusset plates, lower"),
    ("brbf.gusset_share_max", 0.15, "1", "Sec. 6.3.2.1 (p. 188)", "same, upper"),
    ("brbf.column_shear_kip", 362.88, "kip", "Eq. 6.4 (p. 186)", "column plastic-mechanism shear 2 Zx fy / L = 2(320)(55)/97"),
    ("brbf.web_shear_yield", 31.75, "ksi", "Eq. 6.3 (p. 185)", "von Mises web shear yield 55/sqrt(3)"),
    ("scbf1.hss.area", 8.08, "in2", "Table 6.14 (p. 197)", "HSS 6x6x3/8 brace area"),
    ("scbf1.hss.r", 2.27, "in", "Table 6.14", "HSS 6x6x3/8 radius of gyration"),
    ("scbf1.hss.fy", 60.6, "ksi", "Table 6.15 (p. 197)", "brace mill-certificate Fy (nominal A500 Gr B 46 ksi)"),
    ("scbf1.hss.fu", 65.9, "ksi", "Table 6.15", "brace mill-certificate Fu"),
    ("scbf1.kl_over_r", 54.0, "1", "Sec. 6.4.6 (p. 220)", "slenderness of the SCBF-1 braces"),
    ("scbf1.peak_load", 635.0, "kip", "Sec. 6.4.4 (p. 202)", "peak lateral load before brace buckling (135 percent of nominal design capacity)"),
    # Ch. 7 SDOF (pp. 247-273)
    ("sdof.fy", 60.0, "ksi", "Sec. 7.2.1 (p. 248)", "Menegotto-Pinto yield strength of the SDOF brace fibres"),
    ("sdof.E", 29800.0, "ksi", "Sec. 7.2.1 (p. 248)", "initial tangent"),
    ("sdof.b", 0.003, "1", "Sec. 7.2.1 (p. 248)", "post-elastic hardening"),
    ("sdof.imperfection_ratio", 0.005, "1", "Sec. 7.2.1 (p. 248)", "initial lateral displacement 0.5 percent of length (then straightened by the corotational formulation)"),
    ("sdof.lateral_load_over_My", 0.05, "1", "Sec. 7.2.1 (p. 248)", "out-of-plane trigger load developing 5 percent of the yield moment"),
    ("sdof.klr60.fcr", 44.1, "ksi", "Table 7.2 (p. 264)", "Fcr of the kl/r 60 model"),
    ("sdof.klr120.fcr", 15.7, "ksi", "Table 7.2 (p. 264)", "Fcr of the kl/r 120 model as printed (Eq. 7.1b gives 17.9, see discrepancy key)"),
    ("sdof.sd_design", 2.94, "in", "Fig. 7.15 (p. 265)", "median Sd(0.5 s), 10 percent in 50 years, LA records"),
    ("sdof.reg.klr60.m", 1.39, "1", "Table 7.4 (p. 267)", "ln(mu) = m ln(Sd) + b, buckling kl/r 60"),
    ("sdof.reg.klr60.b", 0.94, "1", "Table 7.4", "intercept"),
    ("sdof.reg.klr60.sigma", 0.65, "1", "Table 7.4", "log standard deviation"),
    ("sdof.reg.klr120.m", 1.33, "1", "Table 7.4", "buckling kl/r 120"),
    ("sdof.reg.klr120.b", 0.79, "1", "Table 7.4", "intercept"),
    ("sdof.reg.klr120.sigma", 0.47, "1", "Table 7.4", "log standard deviation"),
    ("sdof.reg.bilinear.m", 0.98, "1", "Table 7.4", "bilinear model"),
    ("sdof.reg.bilinear.b", -1.19, "1", "Table 7.4", "intercept"),
    ("sdof.reg.bilinear.sigma", 0.31, "1", "Table 7.4", "log standard deviation"),
    # Ch. 8 multi-storey models (pp. 275-316)
    ("frame.brace_elements", 20.0, "1", "Sec. 8.3 (p. 280)", "force-based elements per conventional brace in the 3- and 6-storey models"),
    ("frame.brace_fibres", 64.0, "1", "Sec. 8.3 (p. 280)", "fibres per HSS brace section (4 per wall face across, 4 through thickness)"),
    ("frame.brace_fy", 60.0, "ksi", "Sec. 8.3 (p. 280)", "expected brace yield strength (nominal 46 ksi)"),
    ("frame.member_fy", 55.0, "ksi", "Sec. 8.3 (p. 279)", "beam and column RyFy"),
    ("frame.gusset_fibres_each_dir", 8.0, "1", "Sec. 8.3 (p. 280)", "8 x 8 fibres at the gusset fold line, Fy 55 ksi"),
    ("frame.rayleigh_ratio", 0.04, "1", "Sec. 8.3 (p. 281)", "mass and initial-stiffness Rayleigh damping, 4 percent at modes 1 and 3"),
    ("frame.brb_yield_length_ratio", 0.70, "1", "Sec. 8.3.2 (p. 286)", "BRB yield length 70 percent of centreline-to-centreline length"),
    ("frame.collapse_storey_shortening", 100.0, "in", "Sec. 8.5.2.1 (p. 295)", "collapse taken when a storey height shortens by more than 100 in."),
    ("frame.collapses.3VF", 3.0, "1", "Table 8.4 (p. 296)", "2 percent in 50 year records causing collapse, of 20"),
    ("frame.collapses.3VNET", 6.0, "1", "Table 8.4 (p. 296)", "same, unreinforced net section"),
    ("frame.collapses.6VF", 6.0, "1", "Table 8.9 (p. 307)", "same, 6-storey SCBF"),
    ("frame.collapses.6VRCK", 3.0, "1", "Table 8.9, Table 8.12, Sec. 8.7", "same, 6-storey rocking SCBF (Sec. 8.6.2 says two, see discrepancy key)"),
    ("frame.fracture_only_2pct.6VF", 8.0, "1", "Table 8.10 (p. 308), Sec. 8.7", "non-collapse 2 percent records with complete brace fracture, 6VF"),
    # Ch. 3 FEMA/SAC settings (pp. 47-61)
    ("fema_sac.k", 3.0, "1", "Table 3.3, Sec. 3.2.4 (pp. 51, 59)", "log slope of the hazard curve"),
    ("fema_sac.b", 1.0, "1", "Sec. 3.2.4 (p. 59)", "demand-hazard coefficient used"),
    ("fema_sac.beta_U_3storey", 0.15, "1", "Sec. 3.2.3 (p. 58)", "capacity epistemic uncertainty, 3 storeys (FEMA/SAC MRF value)"),
    ("fema_sac.beta_U_6storey", 0.20, "1", "Sec. 3.2.3 (p. 58)", "same, 6 storeys"),
):
    _add("uriz2008." + _k, _p, _u, _U, _loc, _UD + _m, "S02")  # Eqs. 6.3 and 6.4 print 31.75 ksi and 362.88 kip: DIRECT_PUBLISHED
for _k, _p, _u, _loc, _m in (
    ("wf_eps0_text_sec5_3_4", 0.190, "1", "Sec. 5.3.4 text (p. 112) vs Fig. 5.6, Sec. 5.4, Table 6.16", "text prints eps0 0.190, the figure and later sections 0.191; 0.191 used"),
    ("brb_m_sign_text", 0.458, "1", "Sec. 5.4 (p. 124)", "text says 'a value of m equal to 0.458' then prints m = -0.458; negative sign used"),
    ("listing_fy", 40.0, "ksi", "Fig. 4.11 listing (p. 81) vs Sec. 4.4 (p. 79)", "listing Steel02 Fy 40 ksi and E 29800 ksi; the study text uses Fy 24 ksi and E 29000 ksi"),
    ("listing_camber_ratio", 0.005, "1", "Fig. 4.11 listing (p. 81)", "node 4 offset 0.5 on a 100 in. model = 0.5 percent, ten times the recommended 0.05 percent"),
    ("camber_0_01pct_offset_in", 0.015, "in", "Sec. 4.4.1 (p. 79)", "0.01 percent of 118.4 in. is 0.012 in., printed 0.015 in."),
    ("figure_refs_ch4", 1.0, "1", "Secs. 4.4.5, 4.5.2 (pp. 87, 92)", "LOCATOR ONLY (value 1.0 is a flag, not a parameter): material study cites Fig. 4.20 (is Fig. 4.18); non-compact study cites Fig. 4.18c (is Fig. 4.24c)"),
    ("appendix_a_failed_fibre", 1.0e-3, "1", "Appendix A vs Sec. 5.3.3 (p. 104)", "text: stress and stiffness reduced to zero; code: multiplied by 1e-3"),
    ("eps0_average_table6_16", 0.095, "1", "Sec. 6.5 (p. 224) vs Sec. 5.3.5.2 (p. 117)", "Ch. 6 calls 0.095 the average of four tests; Ch. 5 calls it the value predicting failure within one cycle"),
    ("brb_cycle_rule_ambiguous", 12.0, "1", "Sec. 5.4 (p. 124)", "4*(4-1) = 12 can be read 4(mu-1) or mu(mu-1); Tables 6.9 to 6.13 (sum = 4 x cycles x mu_p) support 4(mu-1)"),
    ("brbf3_yield_force_kip", 477.8, "kip", "Table 6.12 (p. 178)", "CP-3 yield force printed 477.8 kip; 11.69 in2 x 40.9 ksi = 478.1 kip"),
    ("eq_ref_sec6_3_1", 1.0, "1", "Sec. 6.3.1 (p. 186)", "LOCATOR ONLY (value 1.0 is a flag, not a parameter): text compares Equations (1.3) and (6.5); meant (6.3)"),
    ("table3_9_lambda_phi", 0.85, "1", "Table 3.9 vs Table 3.7, Sec. 3.2.3 (pp. 58-60)", "lambda of Table 3.9 is reproduced with the FEMA 351 phi (0.85, 0.70), not the derived phi (0.34, 0.34, 0.26, 0.07)"),
    ("table3_9_6V_KX", -1.92, "1", "Table 3.9 (p. 60)", "printed KX for 6V; Eq. 3.6 with beta_UT 0.35 gives -1.50 (6VB: printed 2.41, Eq. 3.6 gives 1.98)"),
    ("sec3_2_4_6V_confidence_text", 0.40, "1", "Sec. 3.2.4 (p. 59) vs Table 3.9", "text says 6V confidence 40 percent; Table 3.9 prints 2.7 percent"),
    ("table7_2_fcr_klr120_eq7_1b", 17.9, "ksi", "Table 7.2 (p. 264) vs Eq. 7.1b", "Eq. 7.1b with Fy 60, E 29800 gives 17.9 ksi; table prints 15.7 ksi (L and A of Table 7.2 are consistent with 15.7)"),
    ("table7_3_period", 0.288, "s", "Table 7.3 (p. 264)", "K 475 kip/in with m 1 kip s2/in gives T = 0.29 s, not the stated 1.0 s"),
    ("table7_5_upper_columns", 0.89, "1", "Table 7.5 (p. 268)", "10 and 2 percent columns (89, 92, 99; 96, 98, 99.9 percent) are not reproduced by Eq. 7.7 with Tables 7.1, 7.4 (95, 97, 99.5; 99, 99.8, 100); the 50 percent column is"),
    ("fig8_6_label_swap", 0.033, "1", "Fig. 8.6 (p. 291) vs Table 8.3; Fig. 8.14 vs Table 8.8", "value = 3.3 percent drift that Fig. 8.6 labels 3VRCK (Table 8.3: 3VB); max storey drift labels of 3VB/3VRCK (3.7/3.3) and 6VB/6VRCK (3.4/3.0) are swapped relative to the tables"),
    ("6VRCK_collapses_sec8_6_2", 2.0, "1", "Sec. 8.6.2 (p. 305) vs Table 8.9, Table 8.12, Sec. 8.7", "text says two of 20 records collapsed 6VRCK; tables list three"),
    ("table8_3_ratio_rounding", 1.05, "1", "Table 8.3 (p. 290)", "3VRCK ratio printed 1.05 for 3.7/3.5 = 1.06; 3VNF 2.44 for 2.45"),
    ("chapter_cross_refs", 1.0, "1", "Ch. 9 (p. 323), Sec. 8.7 (p. 316), Sec. 7.2.2 (p. 255)", "LOCATOR ONLY (value 1.0 is a flag, not a parameter): 'Chapter 9' for the 100 in. collapse rule (Ch. 8), 'Chapter 5' for the frame tests (Ch. 6), 'Equation (1.6)' and 'Figure 1.15' for Ch. 7 items"),
):
    _add("uriz2008.discrepancy." + _k, _p, _u, _U, _loc, _UX + _m, "S02")

# Option 2: Karamanci and Lignos 2014 (L090) -- material and fatigue for rectangular HSS braces
_K = "L090"
_kt = "Table 1 average, rectangular HSS (as recorded in the index note 2026-12-02)"
_ke = "fatigue model as recorded in the index note 2026-12-02 (equation number not recorded)"
_add("karamanci2014.mp.b", 0.001, "1", _K, _kt, "Menegotto-Pinto post-yield ratio", "S04")
_add("karamanci2014.mp.R0", 22.0, "1", _K, _kt, "Menegotto-Pinto R0", "S04")
_add("karamanci2014.mp.cR1", 0.925, "1", _K, _kt, "Menegotto-Pinto cR1", "S04")
_add("karamanci2014.mp.cR2", 0.25, "1", _K, _kt, "Menegotto-Pinto cR2", "S04")
_add("karamanci2014.fatigue.coeff", 0.291, "1", _K, _ke, "eps0 = 0.291 (KL/r)^-0.484 (w/t)^-0.613 (E/Fy)^0.303", "S03")
_add("karamanci2014.fatigue.exp_klr", -0.484, "1", _K, _ke, "exponent of KL/r", "S03")
_add("karamanci2014.fatigue.exp_wt", -0.613, "1", _K, _ke, "exponent of w/t", "S03")
_add("karamanci2014.fatigue.exp_efy", 0.303, "1", _K, _ke, "exponent of E/Fy", "S03")
_add("karamanci2014.fatigue.m", -0.300, "1", _K, _ke, "Coffin-Manson exponent m", "S03")
_add("karamanci2014.domain.klr_min", 27.0, "1", _K, _ke, "calibration range of KL/r, lower", "S03")
_add("karamanci2014.domain.klr_max", 85.0, "1", _K, _ke, "calibration range of KL/r, upper", "S03")
_add("karamanci2014.domain.wt_min", 4.2, "1", _K, _ke, "calibration range of w/t, lower", "S03")
_add("karamanci2014.domain.wt_max", 30.4, "1", _K, _ke, "calibration range of w/t, upper", "S03")
_add("karamanci2014.domain.fy_min", 223.0, "MPa", _K, _ke, "calibration range of Fy, lower", "S03")
_add("karamanci2014.domain.fy_max", 532.0, "MPa", _K, _ke, "calibration range of Fy, upper", "S03")


# ------------------------------------------------------------------ damped-outrigger and damper literature (2026-12-03; every value read in the supplied PDF)
# Printed ranges are DESIGN GUIDANCE from each paper's own building or model, not properties of this building.
_CH = "L033"
_ce = "Eq. 50 (fit of exact Eq. 18 optimum)"
_add("chen2010.xi_max.c0", -0.01233, "1", _CH, "Eq. 50", "xi_max(alpha) = c0 + c1 alpha/(1 + c2 alpha^2 + c3 alpha^3)", "O01")
_add("chen2010.xi_max.c1", 1.266, "1", _CH, "Eq. 50", "numerator coefficient of Eq. 50", "O01")
_add("chen2010.xi_max.c2", -5.942, "1", _CH, "Eq. 50", "alpha^2 coefficient in the denominator", "O01")
_add("chen2010.xi_max.c3", 9.292, "1", _CH, "Eq. 50", "alpha^3 coefficient in the denominator", "O01")
_add("chen2010.c_opt.k1", 0.1352, "1", _CH, "Eq. 51", "c_opt(alpha) = k1/alpha + k2 alpha + k3", "O01")
_add("chen2010.c_opt.k2", -0.2272, "1", _CH, "Eq. 51", "alpha coefficient of Eq. 51", "O01")
_add("chen2010.c_opt.k3", 0.2787, "1", _CH, "Eq. 51", "constant of Eq. 51", "O01")

_SW = "L001"
_add("smith2007.alpha_min", 0.4, "1", _SW, "Section 2 text, F = C v^alpha", "lower end of the quoted velocity-exponent range", "O02")
_add("smith2007.alpha_max", 2.0, "1", _SW, "Section 2 text, F = C v^alpha", "upper end of the quoted velocity-exponent range", "O02")
_add("smith2007.damper_failure_reduction.min", 0.5, "1", _SW, "Section 5 mitigation list", "r in M_damped > r M_undamped, lower end of 'likely value'", "O02")
_add("smith2007.damper_failure_reduction.max", 0.7, "1", _SW, "Section 5 mitigation list", "r in M_damped > r M_undamped, upper end of 'likely value'", "O02")

_add("smith2007.alpha_min_sec5_9", 0.1, "1", _SW, "Section 5.9 text, F = C v^alpha", "lower end of the exponent range printed in Section 5.9 (Section 2 prints 0.4; both are in the paper)", "O02")
_add("smith2007.alpha_max_sec5_9", 2.0, "1", _SW, "Section 5.9 text, F = C v^alpha", "upper end of the exponent range printed in Section 5.9", "O02")
_add("smith2007.two_regime.exp_low", 2.0, "1", _SW, "Section 6 'Behaviour of damper'", "F = C1 v^2 below the threshold velocity", "O02")
_add("smith2007.two_regime.exp_high", 0.1, "1", _SW, "Section 6 'Behaviour of damper'", "F = F1 + C2 v^0.1 above the threshold velocity (pressure release valve)", "O02")
_add("smith2007.example.added_damping.min", 0.052, "1", _SW, "Section 6.2 'Damping achieved'", "added damping, 100-year wind, lowest of two buildings and two directions", "O02")
_add("smith2007.example.added_damping.max", 0.112, "1", _SW, "Section 6.2 'Damping achieved'", "added damping, 100-year wind, highest", "O02")
_add("smith2007.example.stroke_wind", 50.0, "mm", _SW, "Section 6.2 'Damper strokes and forces'", "peak stroke in the design wind storm", "O02")
_add("smith2007.example.stroke_2475yr_eq", 200.0, "mm", _SW, "Section 6.2 'Damper strokes and forces'", "peak stroke in the 2475-year earthquake", "O02")
_add("smith2007.example.peak_force", 2200.0, "kN", _SW, "Section 6.2 'Damper strokes and forces'", "peak force per damper (2.2 MN), two dampers per outrigger", "O02")

_MK = "L017"
_add("malik2023.Kd_over_Kc", 10.0, "1", _MK, "Sections 2.2–3, pp. 5–7 (PDF pp. 5–7)", "damper spring stiffness Kd = 10 Kc (gives delta = 0.91)", "O03")
_add("malik2023.delta_for_Kd_10Kc", 0.91, "1", _MK, "Sections 2.2–3, pp. 5–7 (PDF pp. 5–7)", "delta = Kd/(Kd+Kc) at Kd = 10 Kc (printed 0.91; 10/11 = 0.909)", "O03")
_add("malik2023.eta_opt.min", 0.6, "1", _MK, "Section 6 and conclusion 3", "optimum outrigger location eta = z/H, damped outrigger, lower", "O03")
_add("malik2023.eta_opt.max", 0.9, "1", _MK, "Section 6 and conclusion 3", "optimum outrigger location eta, damped outrigger, upper", "O03")
_add("malik2023.chi1_opt.min", 0.2, "1", _MK, "Section 6 combined range, conclusion 3", "optimum non-dimensional damping chi1, lower (seismic-only 0.1-0.3, wind-only 0.2-0.5)", "O03")
_add("malik2023.chi1_opt.max", 0.5, "1", _MK, "Section 6 combined range, conclusion 3", "optimum non-dimensional damping chi1, upper", "O03")
_add("malik2023.p_opt.min", 0.1, "1", _MK, "Section 6 and conclusion 3", "core-to-column stiffness ratio p, lower", "O03")
_add("malik2023.p_opt.max", 0.4, "1", _MK, "Section 6 and conclusion 3", "core-to-column stiffness ratio p, upper (p below 0.1 and above 1 'not useful')", "O03")
_add("malik2023.eta_opt_conventional.min", 0.65, "1", _MK, "Section 6 and conclusion 3", "optimum location of a conventional outrigger, lower", "O03")
_add("malik2023.eta_opt_conventional.max", 1.0, "1", _MK, "Section 6 and conclusion 3", "optimum location of a conventional outrigger, upper", "O03")
_add("malik2023.inherent_damping", 0.02, "1", _MK, "Section 2.1", "inherent damping ratio of the first ten modes", "O03")

_LN = "L056"
_add("lin2018.h0", 0.02, "1", _LN, "Eq. 18 text", "inherent damping ratio h0", "O04")
_add("lin2018.gamma_artificial_waves", 75.0, "1", _LN, "Eq. 19", "gamma in D_h = sqrt((1+gamma h0)/(1+gamma heq)) for artificial waves", "O04")
_add("lin2018.alpha_opt.min", 0.6, "1", _LN, "Section 4.4 step (1)", "outrigger elevation alpha = height ratio, lower", "O04")
_add("lin2018.alpha_opt.max", 0.8, "1", _LN, "Section 4.4 step (1)", "outrigger elevation alpha, upper", "O04")
_add("lin2018.Sbc_target.min", 2.0, "1", _LN, "Section 4.4 step (2)", "outrigger stiffness parameter Sbc, lower", "O04")
_add("lin2018.Sbc_target.max", 5.0, "1", _LN, "Section 4.4 step (2)", "outrigger stiffness parameter Sbc, upper", "O04")
_add("lin2018.Rdb_Rdc_range.min", 1.0, "1", _LN, "Section 4.2", "BRB stiffness ratio Rdb or Rdc, 'greater than 1', lower", "O04")
_add("lin2018.Rdb_Rdc_range.max", 5.0, "1", _LN, "Section 4.2", "BRB stiffness ratio Rdb or Rdc, 'smaller than 5', upper", "O04")
_add("lin2018.Rdb_opt.Sbc_2_to_5", 1.0, "1", _LN, "Conclusion 6", "optimum Rdb or Rdc for Sbc between 2 and 5", "O04")
_add("lin2018.Rdb_opt.Sbc_1_to_2", 3.0, "1", _LN, "Conclusion 6", "optimum Rdb or Rdc for Sbc between 1 and 2", "O04")
_add("lin2018.Rdb_opt.Sbc_lt_1", 4.0, "1", _LN, "Conclusion 6", "optimum Rdb or Rdc for Sbc below 1", "O04")
_add("lin2018.Rdt", 0.1, "1", _LN, "Section 4.1", "outrigger-truss to BRB stiffness ratio used afterwards", "O04")
_add("lin2018.theta_r.min", 1 / 750.0, "1", _LN, "Section 4.4 step (6)", "yield roof drift ratio theta_r, lower (1/750)", "O04")
_add("lin2018.theta_r.max", 1 / 350.0, "1", _LN, "Section 4.4 step (6)", "yield roof drift ratio theta_r, upper (1/350)", "O04")
_add("lin2018.brb_post_yield_ratio", 0.01, "1", _LN, "Table 3", "bilinear BRB post-yield stiffness ratio p (SN490)", "O04")
_add("lin2018.brb_yield_stress", 345.0, "MPa", _LN, "Table 3", "BRB core yield stress (SN490)", "O04")
_add("lin2018.example.kc", 0.486e6, "kN/m", _LN, "Section 2.5", "perimeter-column axial stiffness of the 32-storey example", "O04")
_add("lin2018.example.kd", 2.43e6, "kN/m", _LN, "Section 2.5", "BRB axial stiffness of the 32-storey example", "O04")
_add("lin2018.example.kt", 24.3e6, "kN/m", _LN, "Section 2.5", "outrigger-truss flexural stiffness of the 32-storey example", "O04")
_add("lin2018.example.ud_y", 5.2, "mm", _LN, "Section 2.5", "BRB yield deformation of the 32-storey example", "O04")
_add("lin2018.example.Ny", 12368.0, "kN", _LN, "Section 2.5", "BRB core yield force of the 32-storey example as printed; kd x ud_y = 12636 kN and 345 MPa x 48576 mm2 = 16759 kN do not reproduce it (paper-internal inconsistency)", "O04")
_add("lin2018.overstrength", 1.1, "1", _LN, "Section 2.5 text", "overstrength factor in the column design force", "O04")
_add("lin2018.strain_hardening", 1.3, "1", _LN, "Section 2.5 text", "strain-hardening factor in the column design force", "O04")

_add("lin2018.table4.UM.T1", 2.498, "1", _LN, "Table 4", "UM model first-mode period, s (32-storey example; numeric value in s)", "O04")
_add("lin2018.table4.UM.T2", 0.512, "1", _LN, "Table 4", "UM second-mode period, s", "O04")
_add("lin2018.table4.UM.T3", 0.198, "1", _LN, "Table 4", "UM third-mode period, s", "O04")
_add("lin2018.table4.UM.T4", 0.100, "1", _LN, "Table 4", "UM fourth-mode period, s", "O04")
_add("lin2018.example.EI", 1.6e10, "1", _LN, "Table 2", "core flexural rigidity of the 32-storey model, kN m2 (numeric value in kN m2)", "O04")
_add("lin2018.example.h", 128.0, "m", _LN, "Table 2", "height of the 32-storey model", "O04")
_add("lin2018.example.lt", 16.0, "m", _LN, "Section 2.4", "outrigger truss span", "O04")
_add("lin2018.example.mass_per_height", 225.0, "1", _LN, "Section 2.4", "UM model mass, ton/m (numeric value in t/m)", "O04")
_add("lin2018.table6.mass_participation.m1", 0.726, "1", _LN, "Table 6", "mode-1 mass participation ratio (normalised over the four modes)", "O04")
_add("lin2018.table6.mass_participation.m2", 0.165, "1", _LN, "Table 6", "mode-2 mass participation ratio", "O04")
_add("lin2018.table6.mass_participation.m3", 0.072, "1", _LN, "Table 6", "mode-3 mass participation ratio", "O04")
_add("lin2018.table6.mass_participation.m4", 0.037, "1", _LN, "Table 6", "mode-4 mass participation ratio", "O04")
_add("lin2018.table6.ytop_drift.m1", 0.00133, "1", _LN, "Table 6", "mode-1 yield roof drift ratio (0.133 % rad)", "O04")
_add("lin2018.table6.ytop_drift.m2", 0.00052, "1", _LN, "Table 6", "mode-2 yield roof drift ratio (0.052 % rad)", "O04")
_add("lin2018.table6.theta_max", 0.00588, "1", _LN, "Section 3.2 text", "SRSS maximum roof drift ratio of the example (0.588 % rad)", "O04")
_add("lin2018.table6.mu1", 4.41, "1", _LN, "Table 6", "mode-1 ductility ratio of the example", "O04")
_add("lin2018.table6.heq1", 0.085, "1", _LN, "Table 6", "mode-1 equivalent damping ratio of the example", "O04")

_SX = "L058"
_add("saxena2022.fvd.stiffness", 50000.0, "kN/m", _SX, "Methodology, FVD paragraph", "effective stiffness of the base-model FVD link", "O05")
_add("saxena2022.fvd.damping_alpha1", 8000000.0, "kN*s/m", _SX, "Methodology, FVD paragraph", "printed damping coefficient of the linear base model", "O05")
_add("saxena2022.viscoelastic.stiffness", 62750.13, "kN/m", _SX, "Viscoelastic paragraph", "initial stiffness of the viscoelastic damper", "O05")
_add("saxena2022.viscoelastic.damping", 69676.63, "1", _SX, "Viscoelastic paragraph", "printed damping coefficient kN-s/m, unit exponent", "O05")
_add("saxena2022.pfd.slip_load_best", 350.0, "kN", _SX, "Results, PFD paragraph", "PFD slip load that gave the best response (M_PFD)", "O05")
_add("saxena2022.pfd.slip_load_alt", 600.0, "kN", _SX, "Results, PFD paragraph", "PFD slip load of M_PFD_1 (worse response)", "O05")
_add("saxena2022.pfd.yield_exponent", 10.0, "1", _SX, "PFD paragraph", "Wen plasticity yielding exponent", "O05")
_add("saxena2022.pfd.stiffness_ratio", 0.0001, "1", _SX, "PFD paragraph", "Wen plasticity post-yield stiffness ratio", "O05")
_add("saxena2022.cost.steel_box_usd_per_tonne", 650.0, "1", _SX, "Methodology, cost paragraph", "2022 market rate USD/tonne, box-section core walls, connecting beams, perimeter columns (a price, not a physical property)", "O05")
_add("saxena2022.cost.steel_angle_usd_per_tonne", 850.0, "1", _SX, "Methodology, cost paragraph", "2022 market rate USD/tonne, Q355 hot-rolled angle truss chords and braces", "O05")
_add("saxena2022.cost.fvd_usd_each", 430.0, "1", _SX, "Methodology, cost paragraph", "2022 USD per FVD (1000 mm dia, 5 m long); viscoelastic damper taken equal", "O05")
_add("saxena2022.cost.pfd_usd_each", 250.0, "1", _SX, "Methodology, cost paragraph", "2022 USD per PFD", "O05")
_add("saxena2022.cost.brb_usd_each", 200.0, "1", _SX, "Methodology, cost paragraph", "2022 USD per BRB", "O05")
_add("saxena2022.cost.base_model_total_usd", 211389755.7, "1", _SX, "Methodology, cost paragraph", "printed total of the Base Model; excludes foundation, labour, transport", "O05")
_add("saxena2022.inherent_damping", 0.05, "1", _SX, "Methodology", "damping ratio of the building", "O05")

_KK = "L010"
_add("korkmaz2026.fvd_alpha_linear", 1.0, "1", _KK, "Eq. 5 text", "velocity exponent of a linear FVD", "O06")
_add("korkmaz2026.fvd_alpha_nonlinear", 0.3, "1", _KK, "Eq. 5 text", "velocity exponent of a nonlinear FVD", "O06")
_add("korkmaz2026.sdr_economic.min", 0.10, "1", _KK, "Section 4.1 step 1", "supplemental damping ratio, economic range, lower", "O06")
_add("korkmaz2026.sdr_economic.max", 0.25, "1", _KK, "Section 4.1 step 1", "supplemental damping ratio, economic range, upper", "O06")
_add("korkmaz2026.sdr_limited_damage.min", 0.25, "1", _KK, "Section 4.1 step 1", "supplemental damping ratio for Limited Damage, lower", "O06")
_add("korkmaz2026.sdr_limited_damage.max", 0.40, "1", _KK, "Section 4.1 step 1", "supplemental damping ratio for Limited Damage, upper", "O06")
_add("korkmaz2026.inherent_damping", 0.05, "1", _KK, "Section 3.2", "inherent damping ratio subtracted to get the supplemental ratio", "O06")
for _fid, _f, _c, _s, _k in ((100, 100.0, 150.0, 7.6, 33095.0), (250, 250.0, 369.0, 7.6, 58300.0), (500, 500.0, 738.0, 10.2, 83320.0), (750, 750.0, 981.0, 10.2, 126455.0)):
    _add(f"korkmaz2026.table4.F{_fid}.rated_force", _f, "kN", _KK, "Table 4", f"rated force of the {_fid} kN FVD", "O06")
    _add(f"korkmaz2026.table4.F{_fid}.C", _c, "kN/(m/s)^a", _KK, "Table 4", f"damping coefficient of the {_fid} kN FVD (a = 0.3)", "O06")
    _add(f"korkmaz2026.table4.F{_fid}.stroke", _s, "cm", _KK, "Table 4", f"stroke limit of the {_fid} kN FVD", "O06")
    _add(f"korkmaz2026.table4.F{_fid}.brace_k", _k, "kN/m", _KK, "Table 4, printed p. 12 (PDF p. 12); §3", f"stiffness k_db,NL of the combined brace and {_fid} kN nonlinear FVD", "O06")

_GB = "L012"
_add("guerrero2025.brb.Ac", 635.0, "1", _GB, "Table 2", "core area, mm2 (printed number; no area unit in this module)", "O07")
_add("guerrero2025.brb.Lc", 1550.0, "mm", _GB, "Table 2", "core length", "O07")
_add("guerrero2025.brb.Le", 710.0, "mm", _GB, "Table 2", "end length", "O07")
_add("guerrero2025.brb.Py", 200.0, "kN", _GB, "Table 2", "theoretical yield load", "O07")
_add("guerrero2025.brb.uy", 2.9, "mm", _GB, "Table 2", "theoretical yield displacement", "O07")
_add("guerrero2025.brb.K_theory", 69.0, "kN/mm", _GB, "Section 3.2", "theoretical axial stiffness", "O07")
_add("guerrero2025.brb.K_test_compression", 67.0, "kN/mm", _GB, "Section 3.2", "average tested compressive stiffness", "O07")
_add("guerrero2025.brb.K_test_tension", 66.0, "kN/mm", _GB, "Section 3.2", "average tested tensile stiffness", "O07")
_add("guerrero2025.brb.Py_test_compression", 224.0, "kN", _GB, "Section 3.2", "average tested yield load in compression", "O07")
_add("guerrero2025.brb.Py_test_tension", 183.0, "kN", _GB, "Section 3.2", "average tested yield load in tension", "O07")
_add("guerrero2025.brb.post_yield_tension", 0.05, "1", _GB, "Section 3.2", "tested post-yield stiffness ratio, tension", "O07")
_add("guerrero2025.brb.post_yield_compression", 0.06, "1", _GB, "Section 3.2", "tested post-yield stiffness ratio, compression", "O07")
_add("guerrero2025.brb.beta_test", 1.2, "1", _GB, "Section 3.3", "tested compressive overstrength factor (almost constant)", "O07")
for _stories, _area in (("stories_1_5", 88.6), ("stories_6_10", 70.9), ("stories_11_15", 44.3)):
    _add(f"guerrero2025.numerical_brb_area.{_stories}", _area, "cm2", _GB,
         "Table 4, PDF p. 4", "15-storey numerical BRB cross-section area", "O07")
_add("guerrero2025.steel02.brb.fye", 300.0, "MPa", _GB, "Table 5", "BRB Steel02 expected yield strength", "O07")
_add("guerrero2025.steel02.brb.Es", 200.0, "GPa", _GB, "Table 5", "BRB Steel02 elastic modulus", "O07")
_add("guerrero2025.steel02.brb.b", 0.02, "1", _GB, "Table 5", "BRB Steel02 post-yield ratio (2.0 % of Es)", "O07")
_add("guerrero2025.steel02.brb.R0", 25.0, "1", _GB, "Table 5", "BRB Steel02 R0", "O07")
_add("guerrero2025.steel02.brb.cR1", 0.925, "1", _GB, "Table 5", "BRB Steel02 cR1", "O07")
_add("guerrero2025.steel02.brb.cR2", 0.15, "1", _GB, "Table 5", "BRB Steel02 cR2", "O07")
_add("guerrero2025.steel02.brb.a1", 0.05, "1", _GB, "Table 5", "BRB Steel02 a1", "O07")
_add("guerrero2025.steel02.brb.a2", 1.0, "1", _GB, "Table 5", "BRB Steel02 a2", "O07")
_add("guerrero2025.steel02.brb.a3", 0.05, "1", _GB, "Table 5", "BRB Steel02 a3", "O07")
_add("guerrero2025.steel02.brb.a4", 1.0, "1", _GB, "Table 5", "BRB Steel02 a4", "O07")
_add("guerrero2025.aisc_min_cumulative_ductility", 200.0, "1", _GB, "Section 2.2 text", "minimum cumulative ductility capacity required by the AISC code", "O07")
_add("guerrero2025.omega.slope", 20.63, "1", _GB, "Eq. 8 (Saxey and Daniels)", "omega = slope eps + intercept (lower bound uses 1.04, upper 1.15)", "O07")
_add("guerrero2025.omega.intercept_min", 1.04, "1", _GB, "Eq. 8", "omega intercept, lower bound", "O07")
_add("guerrero2025.omega.intercept_max", 1.15, "1", _GB, "Eq. 8", "omega intercept, upper bound", "O07")
_add("guerrero2025.beta.slope_min", 4.96, "1", _GB, "Eq. 9", "beta slope, lower bound", "O07")
_add("guerrero2025.beta.slope_max", 4.97, "1", _GB, "Eq. 9", "beta slope, upper bound", "O07")
_add("guerrero2025.beta.intercept_min", 1.02, "1", _GB, "Eq. 9", "beta intercept, lower bound", "O07")
_add("guerrero2025.beta.intercept_max", 1.10, "1", _GB, "Eq. 9", "beta intercept, upper bound", "O07")
for _m, _a, _b, _c, _d in (("M1", 0.0066, -0.1279, 0.1965, -0.5463), ("M3", 0.0061, -0.1279, 0.1430, -0.5463)):
    _add(f"guerrero2025.fatigue.{_m}.elastic_coeff", _a, "1", _GB, "Eq. 13 / Eq. 15", f"{_m}: elastic term coefficient of d_eps = a Nf^b + c Nf^d", "O07")
    _add(f"guerrero2025.fatigue.{_m}.elastic_exp", _b, "1", _GB, "Eq. 13 / Eq. 15", f"{_m}: elastic exponent b", "O07")
    _add(f"guerrero2025.fatigue.{_m}.plastic_coeff", _c, "1", _GB, "Eq. 13 / Eq. 15", f"{_m}: plastic term coefficient c", "O07")
    _add(f"guerrero2025.fatigue.{_m}.plastic_exp", _d, "1", _GB, "Eq. 13 / Eq. 15", f"{_m}: plastic exponent d", "O07")
for _m, _a, _b in (("M2", 0.0151, -2.2695), ("M4", 0.0098, -2.2695)):
    _add(f"guerrero2025.fatigue.{_m}.coeff", _a, "1", _GB, "Eq. 14 / Eq. 16", f"{_m}: Nf = a (d_eps_t)^b", "O07")
    _add(f"guerrero2025.fatigue.{_m}.exp", _b, "1", _GB, "Eq. 14 / Eq. 16", f"{_m}: exponent b", "O07")

# ------------------------------------------------------------------ Cao et al. 2024 (L013), steel-plate BRB with out-of-plane eccentricity
_CAO = "L013"
_add("cao2024.steel.E", 205000.0, "MPa", _CAO, "Table 1", "Q235B Young's modulus (coupon tests)", "O06")
_add("cao2024.steel.fy", 279.1, "MPa", _CAO, "Table 1", "Q235B yield stress", "O06")
_add("cao2024.steel.fu", 401.0, "MPa", _CAO, "Table 1", "Q235B ultimate strength", "O06")
_add("cao2024.steel.elongation", 0.28, "1", _CAO, "Table 1", "Q235B elongation (28 percent)", "O06")
_add("cao2024.design.K", 76.2, "kN/mm", _CAO, "Table 2", "design initial stiffness of the SBRB", "O06")
_add("cao2024.design.Fy", 167.4, "kN", _CAO, "Table 2", "design yield force", "O06")
_add("cao2024.design.dy", 2.2, "mm", _CAO, "Table 2", "design yield displacement", "O06")
_add("cao2024.design.restraining_ratio", 6.16, "1", _CAO, "Table 2", "restraining ratio PE/Fy", "O06")
_add("cao2024.eccentricity", 30.0, "mm", _CAO, "Section 2.3", "out-of-plane eccentricity of BRB30 (about L/75)", "O06")
_add("cao2024.BRB0.K", 74.50, "kN/mm", _CAO, "Table 3", "measured initial stiffness, concentric specimen", "O06")
_add("cao2024.BRB0.Fy", 157.0, "kN", _CAO, "Table 3", "measured yield force, concentric specimen", "O06")
_add("cao2024.BRB0.dy", 2.10, "mm", _CAO, "Table 3", "measured yield displacement, concentric specimen", "O06")
_add("cao2024.BRB0.alpha", 0.0275, "1", _CAO, "Table 3", "post-yield stiffness ratio, concentric specimen", "O06")
_add("cao2024.BRB0.CPD", 371.0, "1", _CAO, "Table 3", "cumulated plastic ductility, concentric specimen", "O06")
_add("cao2024.BRB30.K", 60.06, "kN/mm", _CAO, "Table 3", "measured initial stiffness, 30 mm eccentric specimen", "O06")
_add("cao2024.BRB30.Fy", 146.0, "kN", _CAO, "Table 3", "measured yield force, eccentric specimen", "O06")
_add("cao2024.BRB30.dy", 2.39, "mm", _CAO, "Table 3", "measured yield displacement, eccentric specimen (146/60.06 = 2.43 mm, as printed 2.39)", "O06")
_add("cao2024.BRB30.alpha", 0.0410, "1", _CAO, "Table 3", "post-yield stiffness ratio, eccentric specimen", "O06")
_add("cao2024.BRB30.CPD", 326.0, "1", _CAO, "Table 3", "cumulated plastic ductility, eccentric specimen", "O06")
_add("cao2024.CPD_min_code", 200.0, "1", _CAO, "Section 3.2", "CPD required by ANSI/AISC 341-10 and T/CECS 817-2021", "O06")
_add("cao2024.energy.BRB0", 263411.0, "1", _CAO, "Fig. 12", "total dissipated energy of BRB0 in J (not converted; figure label)", "O06")
_add("cao2024.energy.BRB30", 255611.0, "1", _CAO, "Fig. 12", "total dissipated energy of BRB30 in J (2.97 percent less)", "O06")
_add("cao2024.fe.friction", 0.1, "1", _CAO, "Section 4.1", "core-restrainer tangential friction coefficient in the ABAQUS model", "O06")
_add("cao2024.fe.imperfection", 1.0, "mm", _CAO, "Section 4.1", "first-mode initial imperfection magnitude", "O06")
_add("cao2024.fe.sigma0", 231.6, "MPa", _CAO, "Table 5", "combined-hardening initial yield stress (ABAQUS)", "O06")
_add("cao2024.fe.C1", 10000.0, "MPa", _CAO, "Table 5", "kinematic hardening modulus C1", "O06")
_add("cao2024.fe.C2", 12000.0, "MPa", _CAO, "Table 5", "kinematic hardening modulus C2", "O06")
_add("cao2024.fe.C3", 4000.0, "MPa", _CAO, "Table 5", "kinematic hardening modulus C3", "O06")
_add("cao2024.fe.gamma1", 100.0, "1", _CAO, "Table 5", "kinematic hardening rate factor gamma1", "O06")
_add("cao2024.fe.gamma2", 320.0, "1", _CAO, "Table 5", "kinematic hardening rate factor gamma2", "O06")
_add("cao2024.fe.gamma3", 1000.0, "1", _CAO, "Table 5", "kinematic hardening rate factor gamma3", "O06")
_add("cao2024.fe.b", 2.4, "1", _CAO, "Table 5", "isotropic hardening: maximum change of rate factor", "O06")
_add("cao2024.fe.Qinf", 150.0, "MPa", _CAO, "Table 5", "isotropic hardening: maximum change of yield stress", "O06")

# ------------------------------------------------------------------ Aguaguina et al. 2020 data article (L055)
_AG = "L055"
_add("aguaguina2020.ylr.typical_min", 0.50, "1", _AG, "Section 2.1", "typical yield length ratio of real BRBFs, lower end", "O06")
_add("aguaguina2020.ylr.typical_max", 0.70, "1", _AG, "Section 2.1", "typical yield length ratio of real BRBFs, upper end", "O06")
_add("aguaguina2020.ylr.table1_min", 0.40, "1", _AG, "Table 1", "smallest YLR in the 12 BRBF campaigns", "O06")
_add("aguaguina2020.ylr.table1_max", 0.70, "1", _AG, "Table 1", "largest YLR in the 12 BRBF campaigns (Weng et al., welded)", "O06")
_add("aguaguina2020.CPD_min_code", 200.0, "1", _AG, "Table 5 context", "CPD benchmark used for qualification (AISC 341); the paper's own statement is in L054", "O06")

# ------------------------------------------------------------------ PEER Report 2015/12 (L006), Kolozvari, Orakcal, Wallace
_PR = "L006"
_add("peer2015_12.mvlem.c", 0.4, "1", _PR, "Appendix A.1", "height ratio of the MVLEM shear-spring/rotation point (Vulcano et al. 1988)", "W05")
_add("peer2015_12.fsam.nu_range_max", 1.5, "1", _PR, "Appendix A.3", "upper limit of the FSAM friction coefficient nu printed in the command (0 < nu < 1.5)", "W05")
_add("peer2015_12.fsam.alfadow_range_max", 0.05, "1", _PR, "Appendix A.3", "upper limit of the dowel coefficient alfadow printed in the command (0 < alfadow < 0.05)", "W05")
_add("peer2015_12.fsam.nu_text_min", 0.45, "1", _PR, "Section 2.2.2", "lower end of shear-friction coefficient values from shear-friction research", "W05")
_add("peer2015_12.fsam.nu_text_max", 1.4, "1", _PR, "Section 2.2.2", "upper end of those values", "W05")
_add("peer2015_12.fsam.nu_panel", 0.2, "1", _PR, "Section 2.2.2", "lower value found more accurate for individual panel specimens (Orakcal et al. 2012)", "W05")
_add("peer2015_12.fsam.shear_modulus_ratio", 0.4, "1", _PR, "Section 2.2.2", "linear interlock slope as a fraction of Ec", "W05")
_add("peer2015_12.fsam.example_column.nu", 0.2, "1", _PR, "Appendix B.1", "FSAM nu for circular column H/D(3)-T/M(0)/1.32 percent", "W05")
_add("peer2015_12.fsam.example_column.alfadow", 0.002, "1", _PR, "Appendix B.1", "FSAM alfadow for that column", "W05")
_add("peer2015_12.fsam.example_RW_A15_P10_S78.nu", 0.8, "1", _PR, "Appendix B.3", "FSAM nu for wall RW-A15-P10-S78", "W05")
_add("peer2015_12.fsam.example_RW_A15_P10_S78.alfadow", 0.01, "1", _PR, "Appendix B.3", "FSAM alfadow for that wall", "W05")
_add("peer2015_12.fsam.example_wall_frame.nu", 1.0, "1", _PR, "Appendix C.1", "FSAM nu for the wall-frame example", "W05")
_add("peer2015_12.fsam.example_wall_frame.alfadow", 0.01, "1", _PR, "Appendix C.1", "FSAM alfadow for the wall-frame example", "W05")
_add("peer2015_12.steelmpf.a1_recommended", 0.01, "1", _PR, "Appendix A.5", "recommended isotropic-hardening a1 (and a3) when hardening is wanted", "W04")
_add("peer2015_12.steelmpf.a2_recommended", 7.0, "1", _PR, "Appendix A.5", "recommended isotropic-hardening a2 (and a4)", "W04")
_add("peer2015_12.steelmpf.a2_default", 1.0, "1", _PR, "Appendix A.5", "default a2 = a4 (no isotropic hardening); defaults a1 = a3 = 0", "W04")
_add("peer2015_12.steel02.R0", 20.0, "1", _PR, "Section 2.4 and 3.3.3.2", "Menegotto-Pinto R0", "W04")
_add("peer2015_12.steel02.a1", 18.5, "1", _PR, "Section 2.4 and 3.3.3.2", "Menegotto-Pinto a1", "W04")
_add("peer2015_12.steel02.a2_menegotto", 0.15, "1", _PR, "Section 2.4 and 3.3.3.2", "Menegotto and Pinto (1973) a2", "W04")
_add("peer2015_12.steel02.a2_elmorsi", 0.0015, "1", _PR, "Section 2.4", "Elmorsi et al. (1998) a2", "W04")

# ------------------------------------------------------------------ Kolozvari, Orakcal, Wallace 2018, specimens [REF L043 Tables 1 and 2]
_K18 = "L043"
_add("kolozvari2018.col1.L", 635.0, "mm", _K18, "Table 1", "circular column 1 (H/D 3.0): vertical 12 D25.4, hoops D12.7 at 70 mm; section length or diameter", "W05")
_add("kolozvari2018.col1.H", 1829.0, "mm", _K18, "Table 1", "circular column 1 (H/D 3.0): vertical 12 D25.4, hoops D12.7 at 70 mm; height", "W05")
_add("kolozvari2018.col1.rho_v", 0.021, "1", _K18, "Table 1", "circular column 1 (H/D 3.0): vertical 12 D25.4, hoops D12.7 at 70 mm; vertical or boundary reinforcement ratio (printed in percent, stored as fraction)", "W05")
_add("kolozvari2018.col1.rho_h", 0.0132, "1", _K18, "Table 1", "circular column 1 (H/D 3.0): vertical 12 D25.4, hoops D12.7 at 70 mm; horizontal or web reinforcement ratio (printed in percent, stored as fraction)", "W05")
_add("kolozvari2018.col1.fy", 450.9, "MPa", _K18, "Table 1", "circular column 1 (H/D 3.0): vertical 12 D25.4, hoops D12.7 at 70 mm; reinforcement yield strength", "W05")
_add("kolozvari2018.col1.fc", 25.78, "MPa", _K18, "Table 1", "circular column 1 (H/D 3.0): vertical 12 D25.4, hoops D12.7 at 70 mm; concrete compressive strength", "W05")
_add("kolozvari2018.col1.N", 592.0, "kN", _K18, "Table 1", "circular column 1 (H/D 3.0): vertical 12 D25.4, hoops D12.7 at 70 mm; axial load", "W05")
_add("kolozvari2018.col1.axial_ratio", 0.07, "1", _K18, "Table 1", "circular column 1 (H/D 3.0): vertical 12 D25.4, hoops D12.7 at 70 mm; printed N/(Ag f'c)", "W05")
_add("kolozvari2018.col2.L", 457.0, "mm", _K18, "Table 1", "column 2 (457 x 457, span/depth 3.2): vertical 8 D25.4, ties D9.5 at 457 mm; section length or diameter", "W05")
_add("kolozvari2018.col2.H", 2946.0, "mm", _K18, "Table 1", "column 2 (457 x 457, span/depth 3.2): vertical 8 D25.4, ties D9.5 at 457 mm; height", "W05")
_add("kolozvari2018.col2.rho_v", 0.0194, "1", _K18, "Table 1", "column 2 (457 x 457, span/depth 3.2): vertical 8 D25.4, ties D9.5 at 457 mm; vertical or boundary reinforcement ratio (printed in percent, stored as fraction)", "W05")
_add("kolozvari2018.col2.rho_h", 0.0007, "1", _K18, "Table 1", "column 2 (457 x 457, span/depth 3.2): vertical 8 D25.4, ties D9.5 at 457 mm; horizontal or web reinforcement ratio (printed in percent, stored as fraction)", "W05")
_add("kolozvari2018.col2.fy", 330.9, "MPa", _K18, "Table 1", "column 2 (457 x 457, span/depth 3.2): vertical 8 D25.4, ties D9.5 at 457 mm; reinforcement yield strength", "W05")
_add("kolozvari2018.col2.fc", 33.09, "MPa", _K18, "Table 1", "column 2 (457 x 457, span/depth 3.2): vertical 8 D25.4, ties D9.5 at 457 mm; concrete compressive strength", "W05")
_add("kolozvari2018.col2.N", 503.0, "kN", _K18, "Table 1", "column 2 (457 x 457, span/depth 3.2): vertical 8 D25.4, ties D9.5 at 457 mm; axial load", "W05")
_add("kolozvari2018.col2.axial_ratio", 0.073, "1", _K18, "Table 1", "column 2 (457 x 457, span/depth 3.2): vertical 8 D25.4, ties D9.5 at 457 mm; printed N/(Ag f'c)", "W05")
_add("kolozvari2018.RW2.L", 1219.0, "mm", _K18, "Table 2", "wall RW2 (Thomsen and Wallace 1995), H/L 3.00, failure CB; section length or diameter", "W05")
_add("kolozvari2018.RW2.H", 3658.0, "mm", _K18, "Table 2", "wall RW2 (Thomsen and Wallace 1995), H/L 3.00, failure CB; height", "W05")
_add("kolozvari2018.RW2.t", 102.0, "mm", _K18, "Table 2", "wall RW2 (Thomsen and Wallace 1995), H/L 3.00, failure CB; wall thickness (web thickness for B8)", "W05")
_add("kolozvari2018.RW2.rho_v", 0.0293, "1", _K18, "Table 2", "wall RW2 (Thomsen and Wallace 1995), H/L 3.00, failure CB; vertical or boundary reinforcement ratio (printed in percent, stored as fraction)", "W05")
_add("kolozvari2018.RW2.rho_h", 0.0033, "1", _K18, "Table 2", "wall RW2 (Thomsen and Wallace 1995), H/L 3.00, failure CB; horizontal or web reinforcement ratio (printed in percent, stored as fraction)", "W05")
_add("kolozvari2018.RW2.fy", 430.0, "MPa", _K18, "Table 2", "wall RW2 (Thomsen and Wallace 1995), H/L 3.00, failure CB; reinforcement yield strength", "W05")
_add("kolozvari2018.RW2.fc", 42.81, "MPa", _K18, "Table 2", "wall RW2 (Thomsen and Wallace 1995), H/L 3.00, failure CB; concrete compressive strength", "W05")
_add("kolozvari2018.RW2.N", 381.6, "kN", _K18, "Table 2", "wall RW2 (Thomsen and Wallace 1995), H/L 3.00, failure CB; axial load", "W05")
_add("kolozvari2018.RW2.axial_ratio", 0.072, "1", _K18, "Table 2", "wall RW2 (Thomsen and Wallace 1995), H/L 3.00, failure CB; printed N/(Ag f'c)", "W05")
_add("kolozvari2018.B8.L", 1905.0, "mm", _K18, "Table 2", "wall B8, web 102 mm and boundary 305 mm thick, H/L 2.34, web horizontal 1.38 and vertical 0.29 percent, failure WC; section length or diameter", "W05")
_add("kolozvari2018.B8.H", 4470.0, "mm", _K18, "Table 2", "wall B8, web 102 mm and boundary 305 mm thick, H/L 2.34, web horizontal 1.38 and vertical 0.29 percent, failure WC; height", "W05")
_add("kolozvari2018.B8.t", 102.0, "mm", _K18, "Table 2", "wall B8, web 102 mm and boundary 305 mm thick, H/L 2.34, web horizontal 1.38 and vertical 0.29 percent, failure WC; wall thickness (web thickness for B8)", "W05")
_add("kolozvari2018.B8.rho_v", 0.0367, "1", _K18, "Table 2", "wall B8, web 102 mm and boundary 305 mm thick, H/L 2.34, web horizontal 1.38 and vertical 0.29 percent, failure WC; vertical or boundary reinforcement ratio (printed in percent, stored as fraction)", "W05")
_add("kolozvari2018.B8.rho_h", 0.0138, "1", _K18, "Table 2", "wall B8, web 102 mm and boundary 305 mm thick, H/L 2.34, web horizontal 1.38 and vertical 0.29 percent, failure WC; horizontal or web reinforcement ratio (printed in percent, stored as fraction)", "W05")
_add("kolozvari2018.B8.fy", 447.5, "MPa", _K18, "Table 2", "wall B8, web 102 mm and boundary 305 mm thick, H/L 2.34, web horizontal 1.38 and vertical 0.29 percent, failure WC; reinforcement yield strength", "W05")
_add("kolozvari2018.B8.fc", 47.23, "MPa", _K18, "Table 2", "wall B8, web 102 mm and boundary 305 mm thick, H/L 2.34, web horizontal 1.38 and vertical 0.29 percent, failure WC; concrete compressive strength", "W05")
_add("kolozvari2018.B8.N", 1192.6, "kN", _K18, "Table 2", "wall B8, web 102 mm and boundary 305 mm thick, H/L 2.34, web horizontal 1.38 and vertical 0.29 percent, failure WC; axial load", "W05")
_add("kolozvari2018.B8.axial_ratio", 0.089, "1", _K18, "Table 2", "wall B8, web 102 mm and boundary 305 mm thick, H/L 2.34, web horizontal 1.38 and vertical 0.29 percent, failure WC; printed N/(Ag f'c)", "W05")
_add("kolozvari2018.RW_A20_P10_S63.L", 1219.0, "mm", _K18, "Table 2", "wall RW-A20-P10-S63, H/L 2.00, failure CB; section length or diameter", "W05")
_add("kolozvari2018.RW_A20_P10_S63.H", 2438.0, "mm", _K18, "Table 2", "wall RW-A20-P10-S63, H/L 2.00, failure CB; height", "W05")
_add("kolozvari2018.RW_A20_P10_S63.t", 152.0, "mm", _K18, "Table 2", "wall RW-A20-P10-S63, H/L 2.00, failure CB; wall thickness (web thickness for B8)", "W05")
_add("kolozvari2018.RW_A20_P10_S63.rho_v", 0.0606, "1", _K18, "Table 2", "wall RW-A20-P10-S63, H/L 2.00, failure CB; vertical or boundary reinforcement ratio (printed in percent, stored as fraction)", "W05")
_add("kolozvari2018.RW_A20_P10_S63.rho_h", 0.0061, "1", _K18, "Table 2", "wall RW-A20-P10-S63, H/L 2.00, failure CB; horizontal or web reinforcement ratio (printed in percent, stored as fraction)", "W05")
_add("kolozvari2018.RW_A20_P10_S63.fy", 474.6, "MPa", _K18, "Table 2", "wall RW-A20-P10-S63, H/L 2.00, failure CB; reinforcement yield strength", "W05")
_add("kolozvari2018.RW_A20_P10_S63.fc", 48.61, "MPa", _K18, "Table 2", "wall RW-A20-P10-S63, H/L 2.00, failure CB; concrete compressive strength", "W05")
_add("kolozvari2018.RW_A20_P10_S63.N", 659.7, "kN", _K18, "Table 2", "wall RW-A20-P10-S63, H/L 2.00, failure CB; axial load", "W05")
_add("kolozvari2018.RW_A20_P10_S63.axial_ratio", 0.073, "1", _K18, "Table 2", "wall RW-A20-P10-S63, H/L 2.00, failure CB; printed N/(Ag f'c)", "W05")
_add("kolozvari2018.RW_A15_P10_S78.L", 1219.0, "mm", _K18, "Table 2", "wall RW-A15-P10-S78, H/L 1.50, failure DC; section length or diameter", "W05")
_add("kolozvari2018.RW_A15_P10_S78.H", 1829.0, "mm", _K18, "Table 2", "wall RW-A15-P10-S78, H/L 1.50, failure DC; height", "W05")
_add("kolozvari2018.RW_A15_P10_S78.t", 152.0, "mm", _K18, "Table 2", "wall RW-A15-P10-S78, H/L 1.50, failure DC; wall thickness (web thickness for B8)", "W05")
_add("kolozvari2018.RW_A15_P10_S78.rho_v", 0.0711, "1", _K18, "Table 2", "wall RW-A15-P10-S78, H/L 1.50, failure DC; vertical or boundary reinforcement ratio (printed in percent, stored as fraction)", "W05")
_add("kolozvari2018.RW_A15_P10_S78.rho_h", 0.0073, "1", _K18, "Table 2", "wall RW-A15-P10-S78, H/L 1.50, failure DC; horizontal or web reinforcement ratio (printed in percent, stored as fraction)", "W05")
_add("kolozvari2018.RW_A15_P10_S78.fy", 474.6, "MPa", _K18, "Table 2", "wall RW-A15-P10-S78, H/L 1.50, failure DC; reinforcement yield strength", "W05")
_add("kolozvari2018.RW_A15_P10_S78.fc", 55.78, "MPa", _K18, "Table 2", "wall RW-A15-P10-S78, H/L 1.50, failure DC; concrete compressive strength", "W05")
_add("kolozvari2018.RW_A15_P10_S78.N", 663.2, "kN", _K18, "Table 2", "wall RW-A15-P10-S78, H/L 1.50, failure DC; axial load", "W05")
_add("kolozvari2018.RW_A15_P10_S78.axial_ratio", 0.064, "1", _K18, "Table 2", "wall RW-A15-P10-S78, H/L 1.50, failure DC; printed N/(Ag f'c)", "W05")


# ------------------------------------------------------------------ Ji, Cheng and Xu 2018, coupled axial tension-shear RC walls (L014)
_JI = "L014"
_add("ji2018.spec.thickness", 180, "mm", _JI, "Sec. 2.1, Fig. 2", "wall thickness, SW1-SW6", "W06")
_add("ji2018.spec.length", 1500, "mm", _JI, "Sec. 2.1, Fig. 2", "wall sectional depth", "W06")
_add("ji2018.spec.height", 1350, "mm", _JI, "Sec. 2.1", "clear height above the foundation", "W06")
_add("ji2018.spec.load_height", 1650, "mm", _JI, "Sec. 2.3", "horizontal actuator centroid above the wall base", "W06")
_add("ji2018.spec.shear_span_ratio", 1.1, "1", _JI, "Sec. 2.1, 2.3", "shear-to-span ratio of the six walls", "W06")
_add("ji2018.spec.boundary_rho", 0.056, "1", _JI, "Sec. 2.1", "boundary longitudinal reinforcement ratio (8 D22 per boundary element)", "W06")
_add("ji2018.spec.web_rho_v", 0.0058, "1", _JI, "Sec. 2.1", "vertical web reinforcement ratio D10@150", "W06")
_add("ji2018.spec.web_rho_h", 0.0037, "1", _JI, "Sec. 2.1", "horizontal web reinforcement ratio D8@150", "W06")
_add("ji2018.spec.transverse_rho_vol", 0.015, "1", _JI, "Sec. 2.1", "boundary volumetric transverse ratio D8@100", "W06")
_add("ji2018.spec.predicted_yield_drift", 0.0035, "1", _JI, "Sec. 2.3", "predicted yield drift ratio from preliminary Diana FE analysis", "W06")
_add("ji2018.concrete.fc_over_fcu", 0.76, "1", _JI, "Sec. 2.1 (GB 50010-2010)", "fc taken as 0.76 fcu", "W06")
_add("ji2018.concrete.ft_coeff", 0.395, "1", _JI, "Sec. 2.1 (GB 50010-2010)", "ft = 0.395 fcu^0.55, MPa", "W06")
_add("ji2018.concrete.ft_exponent", 0.55, "1", _JI, "Sec. 2.1", "exponent of fcu in ft", "W06")
_add("ji2018.concrete.fcu.SW1", 62.9, "MPa", _JI, "Sec. 2.1", "measured cube strength on the test day, 150 mm cubes", "W06")
_add("ji2018.concrete.fcu.SW2", 63.4, "MPa", _JI, "Sec. 2.1", "measured cube strength on the test day, 150 mm cubes", "W06")
_add("ji2018.concrete.fcu.SW3", 63.6, "MPa", _JI, "Sec. 2.1", "measured cube strength on the test day, 150 mm cubes", "W06")
_add("ji2018.concrete.fcu.SW4", 56.7, "MPa", _JI, "Sec. 2.1", "measured cube strength on the test day, 150 mm cubes", "W06")
_add("ji2018.concrete.fcu.SW5", 58.1, "MPa", _JI, "Sec. 2.1", "measured cube strength on the test day, 150 mm cubes", "W06")
_add("ji2018.concrete.fcu.SW6", 55.4, "MPa", _JI, "Sec. 2.1", "measured cube strength on the test day, 150 mm cubes", "W06")
_add("ji2018.steel.fy.D8.SW1_3", 397.9, "MPa", _JI, "Table 1", "D8 yield strength, SW1-SW3", "W06")
_add("ji2018.steel.fy.D10.SW1_3", 396.3, "MPa", _JI, "Table 1", "D10 yield strength, SW1-SW3", "W06")
_add("ji2018.steel.fy.D22.SW1_3", 349.0, "MPa", _JI, "Table 1", "D22 yield strength, SW1-SW3", "W06")
_add("ji2018.steel.fy.D8.SW4_6", 480.0, "MPa", _JI, "Table 1", "D8 yield strength, SW4-SW6", "W06")
_add("ji2018.steel.fy.D10.SW4_6", 465.0, "MPa", _JI, "Table 1", "D10 yield strength, SW4-SW6", "W06")
_add("ji2018.steel.fy.D22.SW4_6", 478.3, "MPa", _JI, "Table 1", "D22 yield strength, SW4-SW6", "W06")
_add("ji2018.tension.Tn.SW1", 617.0, "kN", _JI, "Table 2", "target axial tensile force", "W06")
_add("ji2018.tension.nc.SW1", 0.51, "1", _JI, "Table 2", "normalized concrete tensile stress", "W06")
_add("ji2018.tension.ns.SW1", 0.23, "1", _JI, "Table 2", "normalized reinforcement tensile stress", "W06")
_add("ji2018.tension.Tn.SW2", 1030.0, "kN", _JI, "Table 2", "target axial tensile force", "W06")
_add("ji2018.tension.nc.SW2", 0.86, "1", _JI, "Table 2", "normalized concrete tensile stress", "W06")
_add("ji2018.tension.ns.SW2", 0.38, "1", _JI, "Table 2", "normalized reinforcement tensile stress", "W06")
_add("ji2018.tension.Tn.SW3", 1716.0, "kN", _JI, "Table 2", "target axial tensile force", "W06")
_add("ji2018.tension.nc.SW3", 1.43, "1", _JI, "Table 2", "normalized concrete tensile stress", "W06")
_add("ji2018.tension.ns.SW3", 0.63, "1", _JI, "Table 2", "normalized reinforcement tensile stress", "W06")
_add("ji2018.tension.Tn.SW4", 2553.0, "kN", _JI, "Table 2", "target axial tensile force", "W06")
_add("ji2018.tension.nc.SW4", 2.26, "1", _JI, "Table 2", "normalized concrete tensile stress", "W06")
_add("ji2018.tension.ns.SW4", 0.8, "1", _JI, "Table 2", "normalized reinforcement tensile stress", "W06")
_add("ji2018.tension.Tn.SW5", 3192.0, "kN", _JI, "Table 2", "target axial tensile force", "W06")
_add("ji2018.tension.nc.SW5", 2.79, "1", _JI, "Table 2", "normalized concrete tensile stress", "W06")
_add("ji2018.tension.ns.SW5", 1.0, "1", _JI, "Table 2", "normalized reinforcement tensile stress", "W06")
_add("ji2018.tension.Tn.SW6", 0.0, "kN", _JI, "Table 2", "target axial tensile force", "W06")
_add("ji2018.tension.nc.SW6", 0, "1", _JI, "Table 2", "normalized concrete tensile stress", "W06")
_add("ji2018.tension.ns.SW6", 0, "1", _JI, "Table 2", "normalized reinforcement tensile stress", "W06")
_add("ji2018.tension.nc_low_max", 1.0, "1", _JI, "Sec. 2.2", "nc at or below which tension is low (SW1, SW2)", "W06")
_add("ji2018.tension.nc_moderate_max", 2.0, "1", _JI, "Sec. 2.2", "nc at or below which tension is moderate (SW3); above is high (SW4, SW5)", "W06")
_add("ji2018.table3.dy.SW1", 10.3, "mm", _JI, "Table 3, positive loading", "yield displacement", "W06")
_add("ji2018.table3.Vy.SW1", 889.0, "kN", _JI, "Table 3, positive loading", "yield load", "W06")
_add("ji2018.table3.Vp.SW1", 960.2, "kN", _JI, "Table 3, positive loading", "peak lateral load", "W06")
_add("ji2018.table3.theta_u.SW1", 0.019, "1", _JI, "Table 3", "ultimate drift ratio, mean of both directions", "W06")
_add("ji2018.table3.dy.SW2", 6.2, "mm", _JI, "Table 3, positive loading", "yield displacement", "W06")
_add("ji2018.table3.Vy.SW2", 507.0, "kN", _JI, "Table 3, positive loading", "yield load", "W06")
_add("ji2018.table3.Vp.SW2", 822.8, "kN", _JI, "Table 3, positive loading", "peak lateral load", "W06")
_add("ji2018.table3.theta_u.SW2", 0.017, "1", _JI, "Table 3", "ultimate drift ratio, mean of both directions", "W06")
_add("ji2018.table3.dy.SW3", 5.2, "mm", _JI, "Table 3, positive loading", "yield displacement", "W06")
_add("ji2018.table3.Vy.SW3", 426.5, "kN", _JI, "Table 3, positive loading", "yield load", "W06")
_add("ji2018.table3.Vp.SW3", 567.5, "kN", _JI, "Table 3, positive loading", "peak lateral load", "W06")
_add("ji2018.table3.theta_u.SW3", 0.018, "1", _JI, "Table 3", "ultimate drift ratio, mean of both directions", "W06")
_add("ji2018.table3.dy.SW4", 5.5, "mm", _JI, "Table 3, positive loading", "yield displacement", "W06")
_add("ji2018.table3.Vy.SW4", 237.0, "kN", _JI, "Table 3, positive loading", "yield load", "W06")
_add("ji2018.table3.Vp.SW4", 337.0, "kN", _JI, "Table 3, positive loading", "peak lateral load", "W06")
_add("ji2018.table3.theta_u.SW4", 0.034, "1", _JI, "Table 3", "ultimate drift ratio, mean of both directions", "W06")
_add("ji2018.table3.dy.SW5", 7.8, "mm", _JI, "Table 3, positive loading", "yield displacement", "W06")
_add("ji2018.table3.Vy.SW5", 181.0, "kN", _JI, "Table 3, positive loading", "yield load", "W06")
_add("ji2018.table3.Vp.SW5", 281.5, "kN", _JI, "Table 3, positive loading", "peak lateral load", "W06")
_add("ji2018.table3.theta_u.SW5", 0.023, "1", _JI, "Table 3", "ultimate drift ratio, mean of both directions", "W06")
_add("ji2018.table3.dy.SW6", 7.1, "mm", _JI, "Table 3, positive loading", "yield displacement", "W06")
_add("ji2018.table3.Vy.SW6", 863.9, "kN", _JI, "Table 3, positive loading", "yield load", "W06")
_add("ji2018.table3.Vp.SW6", 1173.2, "kN", _JI, "Table 3, positive loading", "peak lateral load", "W06")
_add("ji2018.table3.theta_u.SW6", 0.015, "1", _JI, "Table 3", "ultimate drift ratio, mean of both directions", "W06")
_add("ji2018.result.shear_strength_slope", 0.35, "1", _JI, "Abstract, Sec. 5.3, Fig. 13", "concrete shear strength falls linearly with normalized tensile stress, factor approx. 0.35", "W06")
_add("ji2018.result.sliding_strength_ratio_min", 0.24, "1", _JI, "Abstract, Conclusions (3)", "sliding shear strength relative to the no-tension specimen, lower", "W06")
_add("ji2018.result.sliding_strength_ratio_max", 0.33, "1", _JI, "Abstract", "sliding shear strength relative to the no-tension specimen, upper", "W06")
_add("ji2018.result.stiffness_ratio_SW5_SW6", 0.2, "1", _JI, "Sec. 5.1, Conclusions (3)", "measured lateral stiffness of SW5 (nc 2.79) relative to SW6", "W06")
_add("ji2018.result.keff_over_k0", 0.1, "1", _JI, "Sec. 5.1 (1)", "calculated cracked lateral stiffness approx. 10 percent of K0 for these low-aspect-ratio walls", "W06")
_add("ji2018.model.eps_sh", -0.0004, "1", _JI, "Sec. 4 (after Eq. 5)", "unrestrained shrinkage strain selected", "W06")
_add("ji2018.model.eps_sh_min", -0.0008, "1", _JI, "Sec. 4", "typical shrinkage strain range, more negative end", "W06")
_add("ji2018.model.eps_sh_max", -0.0002, "1", _JI, "Sec. 4", "typical range, less negative end", "W06")
_add("ji2018.model.stramandinoli.a0", 0.17, "1", _JI, "Table 4, Eq. 9", "alpha = 0.17 + 0.255 (n rho) - 0.106 (n rho)^2 + 0.016 (n rho)^3: constant", "W06")
_add("ji2018.model.stramandinoli.a1", 0.255, "1", _JI, "Table 4", "linear coefficient", "W06")
_add("ji2018.model.stramandinoli.a2", -0.106, "1", _JI, "Table 4", "quadratic coefficient", "W06")
_add("ji2018.model.stramandinoli.a3", 0.016, "1", _JI, "Table 4", "cubic coefficient", "W06")
_add("ji2018.model.collins_mitchell.alpha1_deformed", 1.0, "1", _JI, "Sec. 4 after Table 4", "bond factor alpha1 for deformed bars", "W06")
_add("ji2018.model.collins_mitchell.alpha2_monotonic", 1.0, "1", _JI, "Sec. 4", "alpha2 for short-term monotonic loading", "W06")
_add("ji2018.model.collins_mitchell.strain_factor", 500.0, "1", _JI, "Table 4, Eq. 10", "sigma_ct = a1 a2 fcr / (1 + 500 eps_sm)", "W06")
_add("ji2018.model.cebfip.beta_t_pure_tension", 0.6, "1", _JI, "Sec. 4", "CEB-FIP MC90 beta_t for pure tension", "W06")
_add("ji2018.model.cebfip.delta_ductile", 0.8, "1", _JI, "Sec. 4", "CEB-FIP MC90 delta for ductile reinforcement", "W06")
_add("ji2018.model.cebfip.sigma_srn_over_sigma_sr1", 1.3, "1", _JI, "Sec. 4", "stabilized crack pattern steel stress 1.3 sigma_sr1", "W06")
_add("ji2018.model.shear_form_factor", 1.2, "1", _JI, "Sec. 5.1 after Eq. 12", "k for a rectangular section (Moehle)", "W06")
_add("ji2018.model.crack_angle_deg", 45.0, "1", _JI, "Sec. 5.1 after Eq. 13", "inclination of inclined cracks, degrees (ratio unit holds the printed degrees)", "W06")
_add("ji2018.model.EI_cracked_ratio", 0.35, "1", _JI, "Sec. 5.1", "ACI 318-14 cracked flexural stiffness (EI)cr = 0.35 EI", "W06")
_add("ji2018.model.GA_cracked_denominator", 0.4, "1", _JI, "Eq. 13", "0.4 in the denominator of the cracked shear stiffness", "W06")
_add("ji2018.design.jgj.axial_tension_factor", 0.13, "1", _JI, "Table 5, Eq. 14", "JGJ 3-2010 coefficient of T", "W06")
_add("ji2018.design.aci.axial_tension_factor", 0.2, "1", _JI, "Table 5, Eq. 16", "ACI 318-14 coefficient of T in V2", "W06")
_add("ji2018.design.jgj.lambda_min", 1.5, "1", _JI, "Table 5", "if lambda < 1.5, lambda = 1.5 (JGJ)", "W06")
_add("ji2018.design.aci.V1_coeff", 0.27, "1", _JI, "Table 5, Eq. 15", "0.27 sqrt(fc') bw hw0", "W06")
_add("ji2018.design.aci.V2_coeff_c", 0.05, "1", _JI, "Table 5, Eq. 16", "0.05 sqrt(fc')", "W06")
_add("ji2018.design.aci.V2_coeff_t", 0.1, "1", _JI, "Table 5, Eq. 16", "0.1 sqrt(fc') inside the lambda term", "W06")
_add("ji2018.design.jgj.concrete_coeff", 0.5, "1", _JI, "Table 5, Eq. 14", "0.5 ft bw hw0", "W06")
_add("ji2018.table6.jgj_mean", 1.1, "1", _JI, "Table 6, Sec. 5.3", "mean Vtest/VJGJ, all specimens", "W06")
_add("ji2018.table6.jgj_sd", 0.16, "1", _JI, "Table 6, Sec. 5.3", "standard deviation of Vtest/VJGJ", "W06")
_add("ji2018.table6.aci_mean", 1.68, "1", _JI, "Table 6, Sec. 5.3", "mean Vtest/VACI", "W06")
_add("ji2018.table6.aci_sd", 0.26, "1", _JI, "Table 6, Sec. 5.3", "standard deviation of Vtest/VACI", "W06")
_add("ji2018.table6.jgj_moderate_mean", 0.93, "1", _JI, "Table 6, Sec. 5.3", "mean Vtest/VJGJ for 1 < nc < 2", "W06")
_add("ji2018.table6.aci_this_study_mean", 1.9, "1", _JI, "Table 6, Sec. 5.3", "mean Vtest/VACI, this study (lambda 1.1)", "W06")
_add("ji2018.table6.aci_wang_mean", 1.45, "1", _JI, "Table 6, Sec. 5.3", "mean Vtest/VACI, Wang et al. (lambda 1.45)", "W06")
_add("ji2018.table6.VTest.SW1", 934.0, "kN", _JI, "Table 6", "maximum measured shear strength", "W06")
_add("ji2018.table6.VJGJ.SW1", 749.4, "kN", _JI, "Table 6", "JGJ 3-2010 estimate", "W06")
_add("ji2018.table6.VACI.SW1", 488.0, "kN", _JI, "Table 6", "ACI 318-14 estimate", "W06")
_add("ji2018.table6.VTest.SW2", 817.4, "kN", _JI, "Table 6", "maximum measured shear strength", "W06")
_add("ji2018.table6.VJGJ.SW2", 695.2, "kN", _JI, "Table 6", "JGJ 3-2010 estimate", "W06")
_add("ji2018.table6.VACI.SW2", 378.2, "kN", _JI, "Table 6", "ACI 318-14 estimate", "W06")
_add("ji2018.table6.VTest.SW3", 567.3, "kN", _JI, "Table 6", "maximum measured shear strength", "W06")
_add("ji2018.table6.VJGJ.SW3", 606.6, "kN", _JI, "Table 6", "JGJ 3-2010 estimate", "W06")
_add("ji2018.table6.VACI.SW3", 319.5, "kN", _JI, "Table 6", "ACI 318-14 estimate", "W06")
_add("ji2018.table6.VTest.SW6", 1224.6, "kN", _JI, "Table 6", "maximum measured shear strength", "W06")
_add("ji2018.table6.VJGJ.SW6", 871.2, "kN", _JI, "Table 6", "JGJ 3-2010 estimate", "W06")
_add("ji2018.table6.VACI.SW6", 697.9, "kN", _JI, "Table 6", "ACI 318-14 estimate", "W06")


# ------------------------------------------------------------------ Ji 2023 T-walls (L008), Shegay 2019 deformation limits (L073), Mander 1988 observed behaviour (L032)
_S_JI2023 = "L008"
_add("ji2023.spec.thickness", 200, "mm", _S_JI2023, "Sec. 2.1", "T-wall thickness TSW1-TSW4", "W07")
_add("ji2023.spec.height", 4000, "mm", _S_JI2023, "Sec. 2.1", "wall height", "W07")
_add("ji2023.spec.web_length", 1700, "mm", _S_JI2023, "Sec. 2.1", "web length", "W07")
_add("ji2023.spec.flange_width", 1400, "mm", _S_JI2023, "Sec. 2.1", "flange width", "W07")
_add("ji2023.spec.effective_flange_width", 2600, "mm", _S_JI2023, "Sec. 3.6", "effective flange width per GB 50010 (6 t each side)", "W07")
_add("ji2023.spec.axial_force", 4431.0, "kN", _S_JI2023, "Sec. 2.2", "constant axial force, about 0.19 A fc", "W07")
_add("ji2023.spec.axial_ratio", 0.19, "1", _S_JI2023, "Abstract, Sec. 2.2", "axial force ratio N/(A fc)", "W07")
_add("ji2023.spec.load_height", 4250, "mm", _S_JI2023, "Sec. 2.2", "horizontal actuator height above base", "W07")
_add("ji2023.spec.shear_span_ratio", 2.5, "1", _S_JI2023, "Sec. 2.2", "shear-to-span ratio", "W07")
_add("ji2023.spec.rho_v", 0.0039, "1", _S_JI2023, "Sec. 2.1", "vertically distributed reinforcement ratio", "W07")
_add("ji2023.spec.rho_h_flange", 0.0039, "1", _S_JI2023, "Sec. 2.1", "horizontal ratio, flange", "W07")
_add("ji2023.spec.rho_h_web", 0.0113, "1", _S_JI2023, "Sec. 2.1", "horizontal ratio, web", "W07")
_add("ji2023.spec.shear_capacity_over_flexure_demand", 1.45, "1", _S_JI2023, "Sec. 2.1", "GB 50010 shear capacity over shear at flexural strength", "W07")
_add("ji2023.concrete.fcu.TSW1_3", 53.2, "MPa", _S_JI2023, "Sec. 2.1", "cube strength TSW1-TSW3", "W07")
_add("ji2023.concrete.fcu.TSW4", 56.8, "MPa", _S_JI2023, "Sec. 2.1", "cube strength TSW4", "W07")
_add("ji2023.concrete.fc_over_fcu", 0.76, "1", _S_JI2023, "Sec. 2.1", "fc = 0.76 fcu (GB 50010)", "W07")
_add("ji2023.steel.D10.fy", 487.0, "MPa", _S_JI2023, "Table 1", "yield strength", "W07")
_add("ji2023.steel.D10.fu", 599.0, "MPa", _S_JI2023, "Table 1", "ultimate strength", "W07")
_add("ji2023.steel.D10.uniform_elongation", 0.136, "1", _S_JI2023, "Table 1", "uniform elongation", "W07")
_add("ji2023.steel.D12.fy", 450.0, "MPa", _S_JI2023, "Table 1", "yield strength", "W07")
_add("ji2023.steel.D12.fu", 586.0, "MPa", _S_JI2023, "Table 1", "ultimate strength", "W07")
_add("ji2023.steel.D12.uniform_elongation", 0.128, "1", _S_JI2023, "Table 1", "uniform elongation", "W07")
_add("ji2023.steel.D16.fy", 413.0, "MPa", _S_JI2023, "Table 1", "yield strength", "W07")
_add("ji2023.steel.D16.fu", 534.0, "MPa", _S_JI2023, "Table 1", "ultimate strength", "W07")
_add("ji2023.steel.D16.uniform_elongation", 0.141, "1", _S_JI2023, "Table 1", "uniform elongation", "W07")
_add("ji2023.steel.D20.fy", 531.0, "MPa", _S_JI2023, "Table 1", "yield strength", "W07")
_add("ji2023.steel.D20.fu", 621.0, "MPa", _S_JI2023, "Table 1", "ultimate strength", "W07")
_add("ji2023.steel.D20.uniform_elongation", 0.12300000000000001, "1", _S_JI2023, "Table 1", "uniform elongation", "W07")
_add("ji2023.table4.TSW1.comp.Vy", 606.0, "kN", _S_JI2023, "Table 4", "yield load; flange-in-compression", "W07")
_add("ji2023.table4.TSW1.comp.theta_y", 0.0016, "1", _S_JI2023, "Table 4", "yield drift", "W07")
_add("ji2023.table4.TSW1.comp.Vp", 907.0, "kN", _S_JI2023, "Table 4", "peak load", "W07")
_add("ji2023.table4.TSW1.comp.theta_p", 0.0096, "1", _S_JI2023, "Table 4", "drift at peak", "W07")
_add("ji2023.table4.TSW1.tens.Vy", -1170.0, "kN", _S_JI2023, "Table 4", "yield load; flange-in-tension", "W07")
_add("ji2023.table4.TSW1.tens.theta_y", -0.0023, "1", _S_JI2023, "Table 4", "yield drift", "W07")
_add("ji2023.table4.TSW1.tens.Vp", -1396.0, "kN", _S_JI2023, "Table 4", "peak load", "W07")
_add("ji2023.table4.TSW1.tens.theta_p", -0.0097, "1", _S_JI2023, "Table 4", "drift at peak", "W07")
_add("ji2023.table4.TSW1.tens.theta_u", -0.01, "1", _S_JI2023, "Table 4", "ultimate drift (85 percent of peak)", "W07")
_add("ji2023.table4.TSW2.comp.Vy", 702.0, "kN", _S_JI2023, "Table 4", "yield load; flange-in-compression", "W07")
_add("ji2023.table4.TSW2.comp.theta_y", 0.0013, "1", _S_JI2023, "Table 4", "yield drift", "W07")
_add("ji2023.table4.TSW2.comp.Vp", 913.0, "kN", _S_JI2023, "Table 4", "peak load", "W07")
_add("ji2023.table4.TSW2.comp.theta_p", 0.0097, "1", _S_JI2023, "Table 4", "drift at peak", "W07")
_add("ji2023.table4.TSW2.comp.theta_u", 0.0242, "1", _S_JI2023, "Table 4", "ultimate drift (85 percent of peak)", "W07")
_add("ji2023.table4.TSW2.tens.Vy", -1099.0, "kN", _S_JI2023, "Table 4", "yield load; flange-in-tension", "W07")
_add("ji2023.table4.TSW2.tens.theta_y", -0.0022, "1", _S_JI2023, "Table 4", "yield drift", "W07")
_add("ji2023.table4.TSW2.tens.Vp", -1312.0, "kN", _S_JI2023, "Table 4", "peak load", "W07")
_add("ji2023.table4.TSW2.tens.theta_p", -0.0103, "1", _S_JI2023, "Table 4", "drift at peak", "W07")
_add("ji2023.table4.TSW2.tens.theta_u", -0.0205, "1", _S_JI2023, "Table 4", "ultimate drift (85 percent of peak)", "W07")
_add("ji2023.table4.TSW3.comp.Vy", 709.0, "kN", _S_JI2023, "Table 4", "yield load; flange-in-compression", "W07")
_add("ji2023.table4.TSW3.comp.theta_y", 0.0016, "1", _S_JI2023, "Table 4", "yield drift", "W07")
_add("ji2023.table4.TSW3.comp.Vp", 927.0, "kN", _S_JI2023, "Table 4", "peak load", "W07")
_add("ji2023.table4.TSW3.comp.theta_p", 0.0096, "1", _S_JI2023, "Table 4", "drift at peak", "W07")
_add("ji2023.table4.TSW3.tens.Vy", -1095.0, "kN", _S_JI2023, "Table 4", "yield load; flange-in-tension", "W07")
_add("ji2023.table4.TSW3.tens.theta_y", -0.0022, "1", _S_JI2023, "Table 4", "yield drift", "W07")
_add("ji2023.table4.TSW3.tens.Vp", -1332.0, "kN", _S_JI2023, "Table 4", "peak load", "W07")
_add("ji2023.table4.TSW3.tens.theta_p", -0.0093, "1", _S_JI2023, "Table 4", "drift at peak", "W07")
_add("ji2023.table4.TSW3.tens.theta_u", -0.01, "1", _S_JI2023, "Table 4", "ultimate drift (85 percent of peak)", "W07")
_add("ji2023.table4.TSW4.comp.Vy", 742.0, "kN", _S_JI2023, "Table 4", "yield load; flange-in-compression", "W07")
_add("ji2023.table4.TSW4.comp.theta_y", 0.0023, "1", _S_JI2023, "Table 4", "yield drift", "W07")
_add("ji2023.table4.TSW4.comp.Vp", 1023.0, "kN", _S_JI2023, "Table 4", "peak load", "W07")
_add("ji2023.table4.TSW4.comp.theta_p", 0.01, "1", _S_JI2023, "Table 4", "drift at peak", "W07")
_add("ji2023.table4.TSW4.comp.theta_u", 0.0252, "1", _S_JI2023, "Table 4", "ultimate drift (85 percent of peak)", "W07")
_add("ji2023.table4.TSW4.tens.Vy", -1122.0, "kN", _S_JI2023, "Table 4", "yield load; flange-in-tension", "W07")
_add("ji2023.table4.TSW4.tens.theta_y", -0.0035, "1", _S_JI2023, "Table 4", "yield drift", "W07")
_add("ji2023.table4.TSW4.tens.Vp", -1392.0, "kN", _S_JI2023, "Table 4", "peak load", "W07")
_add("ji2023.table4.TSW4.tens.theta_p", -0.0098, "1", _S_JI2023, "Table 4", "drift at peak", "W07")
_add("ji2023.table4.TSW4.tens.theta_u", -0.0252, "1", _S_JI2023, "Table 4", "ultimate drift (85 percent of peak)", "W07")
_add("ji2023.table3.TSW1.web_toe.lc", 400.0, "mm", _S_JI2023, "Table 3", "special boundary element extent at web toe", "W07")
_add("ji2023.table3.TSW1.web_toe.lambda_v_I", 0.22, "1", _S_JI2023, "Table 3", "mechanical volumetric ratio, Region I", "W07")
_add("ji2023.table3.TSW1.web_toe.lambda_v_II", 0.13, "1", _S_JI2023, "Table 3", "mechanical volumetric ratio, Region II", "W07")
_add("ji2023.table3.TSW1.flange_web.lc", 500.0, "mm", _S_JI2023, "Table 3", "extent at flange-to-web intersection", "W07")
_add("ji2023.table3.TSW1.flange_web.lambda_v_I", 0.18, "1", _S_JI2023, "Table 3", "Region I", "W07")
_add("ji2023.table3.TSW1.flange_web.lambda_v_II", 0.1, "1", _S_JI2023, "Table 3", "Region II", "W07")
_add("ji2023.table3.TSW2.web_toe.lc", 800.0, "mm", _S_JI2023, "Table 3", "special boundary element extent at web toe", "W07")
_add("ji2023.table3.TSW2.web_toe.lambda_v_I", 0.37, "1", _S_JI2023, "Table 3", "mechanical volumetric ratio, Region I", "W07")
_add("ji2023.table3.TSW3.web_toe.lc", 600.0, "mm", _S_JI2023, "Table 3", "special boundary element extent at web toe", "W07")
_add("ji2023.table3.TSW3.web_toe.lambda_v_I", 0.21, "1", _S_JI2023, "Table 3", "mechanical volumetric ratio, Region I", "W07")
_add("ji2023.table3.TSW3.web_toe.lambda_v_II", 0.1, "1", _S_JI2023, "Table 3", "mechanical volumetric ratio, Region II", "W07")
_add("ji2023.table3.TSW3.flange_web.lc", 500.0, "mm", _S_JI2023, "Table 3", "extent at flange-to-web intersection", "W07")
_add("ji2023.table3.TSW3.flange_web.lambda_v_I", 0.19, "1", _S_JI2023, "Table 3", "Region I", "W07")
_add("ji2023.table3.TSW3.flange_web.lambda_v_II", 0.19, "1", _S_JI2023, "Table 3", "Region II", "W07")
_add("ji2023.table3.TSW4.web_toe.lc", 600.0, "mm", _S_JI2023, "Table 3", "special boundary element extent at web toe", "W07")
_add("ji2023.table3.TSW4.web_toe.lambda_v_I", 0.26, "1", _S_JI2023, "Table 3", "mechanical volumetric ratio, Region I", "W07")
_add("ji2023.table3.TSW4.web_toe.lambda_v_II", 0.13, "1", _S_JI2023, "Table 3", "mechanical volumetric ratio, Region II", "W07")
_add("ji2023.table3.TSW4.flange_web.lc", 500.0, "mm", _S_JI2023, "Table 3", "extent at flange-to-web intersection", "W07")
_add("ji2023.table3.TSW4.flange_web.lambda_v_I", 0.17, "1", _S_JI2023, "Table 3", "Region I", "W07")
_add("ji2023.table3.TSW4.flange_web.lambda_v_II", 0.09, "1", _S_JI2023, "Table 3", "Region II", "W07")
_add("ji2023.spec.s_over_db.TSW1_3", 5.0, "1", _S_JI2023, "Sec. 2.1", "longitudinal bar slenderness s/db at web toe TSW1 and TSW3", "W07")
_add("ji2023.spec.s_over_db.TSW2", 2.5, "1", _S_JI2023, "Sec. 2.1", "s/db TSW2", "W07")
_add("ji2023.spec.s_over_db.TSW4", 3.75, "1", _S_JI2023, "Sec. 2.1", "s/db TSW4", "W07")
_add("ji2023.spec.s_over_db.aci_limit", 6.0, "1", _S_JI2023, "Sec. 2.1", "ACI 318-19 upper limit on s/db", "W07")
_add("ji2023.spec.s_over_db.stable_buckling", 5.0, "1", _S_JI2023, "Sec. 2.1", "bar buckling tests: stable response for s/db not above 5", "W07")
_add("ji2023.stiffness.ratio_n19_min", 0.5, "1", _S_JI2023, "Abstract, Sec. 3.3", "Eeff/(Ec Ig) at n = 0.19, lower", "W07")
_add("ji2023.stiffness.ratio_n19_max", 0.7, "1", _S_JI2023, "Abstract, Sec. 3.3", "Eeff/(Ec Ig) at n = 0.19, upper", "W07")
_add("ji2023.stiffness.asce41_cracked", 0.35, "1", _S_JI2023, "Sec. 3.3", "ASCE 41-17 cracked wall", "W07")
_add("ji2023.stiffness.asce41_uncracked", 0.7, "1", _S_JI2023, "Sec. 3.3", "ASCE 41-17 uncracked wall", "W07")
_add("ji2023.stiffness.adebar_upper_a", 0.6, "1", _S_JI2023, "Fig. 9", "Adebar upper bound 0.6 + n, capped at 1", "W07")
_add("ji2023.stiffness.adebar_lower_a", 0.2, "1", _S_JI2023, "Fig. 9", "Adebar lower bound 0.2 + 2.5 n", "W07")
_add("ji2023.stiffness.adebar_lower_b", 2.5, "1", _S_JI2023, "Fig. 9", "slope of the lower bound", "W07")
_add("ji2023.stiffness.adebar_lower_cap", 0.7, "1", _S_JI2023, "Fig. 9", "cap of the lower bound", "W07")
_add("ji2023.drift.alpha_eps_cu_aci", 0.05, "1", _S_JI2023, "Sec. 3.4 (Segura and Wallace)", "alpha eps_cu for ACI-compliant walls", "W07")
_add("ji2023.drift.tension_strain_limit", 0.05, "1", _S_JI2023, "Sec. 3.4", "tensile strain limit of 0.05 adopted for boundary longitudinal bars when Eq. 5 was developed (Segura and Wallace)", "W07")
_add("ji2023.drift.eq5_numerator", 0.025, "1", _S_JI2023, "Eq. 5", "0.025 in theta_max <= theta_y + 0.025/(1 - c/lw)", "W07")
_add("ji2023.drift.yield_curvature_coeff", 0.0025, "1", _S_JI2023, "Sec. 3.4", "phi_y = 0.0025/lw (Wallace and Moehle)", "W07")
_add("ji2023.drift.yield_drift_factor", 0.275, "1", _S_JI2023, "Sec. 3.4", "theta_y = (11/40) phi_y Hw", "W07")
_add("ji2023.drift.alpha_used", 2.5, "1", _S_JI2023, "Sec. 3.4", "lp/b used for the T-walls", "W07")
_add("ji2023.drift.alpha_range_min", 1.0, "1", _S_JI2023, "Sec. 3.4", "lp/b range, lower", "W07")
_add("ji2023.drift.alpha_range_max", 3.0, "1", _S_JI2023, "Sec. 3.4", "lp/b range, upper", "W07")
_add("ji2023.drift.pred_TSW1", 0.0124, "1", _S_JI2023, "Sec. 3.4", "predicted drift capacity TSW1 flange-in-tension (test 1.5 percent)", "W07")
_add("ji2023.drift.pred_TSW3", 0.0182, "1", _S_JI2023, "Sec. 3.4", "predicted TSW3 (test 1.5 percent)", "W07")
_add("ji2023.drift.pred_TSW2_comp", 0.0289, "1", _S_JI2023, "Sec. 3.4", "predicted TSW2 flange-in-compression (test 2.42 percent)", "W07")
_add("ji2023.strain.web_toe_TSW1", -0.0154, "1", _S_JI2023, "Sec. 3.4, 3.6", "web toe compressive strain at 1.5 percent drift", "W07")
_add("ji2023.strain.web_toe_TSW3", -0.024, "1", _S_JI2023, "Sec. 3.4, 3.6", "web toe compressive strain TSW3", "W07")
_add("ji2023.strain.max_tension_TSW2", 0.0368, "1", _S_JI2023, "Sec. 3.4", "maximum tensile strain at web toe TSW2", "W07")
_add("ji2023.strain.unconfined_cu", -0.0033, "1", _S_JI2023, "Sec. 3.6", "unconfined ultimate strain used", "W07")
_add("ji2023.model.Ec_coeff", 4700.0, "1", _S_JI2023, "Sec. 4.1", "Ec = 4700 sqrt(f'c), MPa (ACI 318-19)", "W07")
_add("ji2023.model.eps_85", -0.0038, "1", _S_JI2023, "Sec. 4.1", "strain at 85 percent of peak, unconfined (Saatcioglu and Razvi)", "W07")
_add("ji2023.model.residual_confined", 0.2, "1", _S_JI2023, "Sec. 4.1", "residual strength ratio, confined (unconfined 0)", "W07")
_add("ji2023.model.ft_coeff", 0.31, "1", _S_JI2023, "Sec. 4.1", "ft = 0.31 sqrt(f'c), MPa (Belarbi and Hsu)", "W07")
_add("ji2023.model.tension_softening_slope", 0.05, "1", _S_JI2023, "Sec. 4.1", "post-cracking slope as fraction of Ec", "W07")
_add("ji2023.model.concretecm.eps_t_peak", 8e-05, "1", _S_JI2023, "Sec. 4.1", "ConcreteCM tensile strain at peak (Belarbi and Hsu)", "W07")
_add("ji2023.model.concretecm.tension_transition_factor", 10000.0, "1", _S_JI2023, "Sec. 4.1", "strain at which the descending tension curve becomes linear, times the peak tensile strain", "W07")
_add("ji2023.model.steelmpf.b", 0.0057, "1", _S_JI2023, "Sec. 4.1", "strain hardening ratio from coupon tests", "W07")
_add("ji2023.model.steelmpf.R0", 20.0, "1", _S_JI2023, "Sec. 4.1", "SteelMPF R0", "W07")
_add("ji2023.model.steelmpf.cR1", 0.925, "1", _S_JI2023, "Sec. 4.1", "SteelMPF cR1", "W07")
_add("ji2023.model.steelmpf.cR2", 0.15, "1", _S_JI2023, "Sec. 4.1", "SteelMPF cR2", "W07")
_add("ji2023.model.mvlem.c", 0.4, "1", _S_JI2023, "Sec. 4.2", "MVLEM-3D shear spring location c h", "W07")
_add("ji2023.model.mvlem.shear_modulus_factor", 0.025, "1", _S_JI2023, "Sec. 4.2", "effective shear modulus 0.025 G (Gogus)", "W07")
_add("ji2023.model.fsam.eta", 0.8, "1", _S_JI2023, "Sec. 4.2", "FSAM aggregate interlock eta", "W07")
_add("ji2023.model.fsam.alpha", 0.01, "1", _S_JI2023, "Sec. 4.2", "FSAM dowel alpha", "W07")
_add("ji2023.model.shell.shear_retention", 0.1, "1", _S_JI2023, "Sec. 4.1", "shear retention eta, multilayer shell", "W07")
_add("ji2023.model.shell.layers", 12.0, "1", _S_JI2023, "Sec. 4.2", "concrete layers through the thickness", "W07")
_add("ji2023.model.mesh.flange", 8.0, "1", _S_JI2023, "Sec. 4.3", "flange elements across", "W07")
_add("ji2023.model.mesh.web", 10.0, "1", _S_JI2023, "Sec. 4.3", "web elements across", "W07")
_add("ji2023.model.mesh.height", 11.0, "1", _S_JI2023, "Sec. 4.3", "elements over the height", "W07")
_add("ji2023.model.rigid_beam_E", 3000000.0, "MPa", _S_JI2023, "Sec. 4.3", "Young's modulus of the rigid loading beams", "W07")
_add("ji2023.table5.error.MVLEM3D.strength_comp", 0.11, "1", _S_JI2023, "Table 5", "average strength error, flange-in-compression", "W07")
_add("ji2023.table5.error.MVLEM3D.strength_tens", 0.049, "1", _S_JI2023, "Table 5", "average strength error, flange-in-tension", "W07")
_add("ji2023.table5.error.MVLEM3D.stiffness_comp", 0.18600000000000003, "1", _S_JI2023, "Table 5", "average effective stiffness error, comp", "W07")
_add("ji2023.table5.error.MVLEM3D.stiffness_tens", 0.18100000000000002, "1", _S_JI2023, "Table 5", "average effective stiffness error, tension", "W07")
_add("ji2023.table5.error.SFI_MVLEM3D.strength_comp", 0.092, "1", _S_JI2023, "Table 5", "average strength error, flange-in-compression", "W07")
_add("ji2023.table5.error.SFI_MVLEM3D.strength_tens", 0.07, "1", _S_JI2023, "Table 5", "average strength error, flange-in-tension", "W07")
_add("ji2023.table5.error.SFI_MVLEM3D.stiffness_comp", 0.14800000000000002, "1", _S_JI2023, "Table 5", "average effective stiffness error, comp", "W07")
_add("ji2023.table5.error.SFI_MVLEM3D.stiffness_tens", 0.295, "1", _S_JI2023, "Table 5", "average effective stiffness error, tension", "W07")
_add("ji2023.table5.error.shell.strength_comp", 0.217, "1", _S_JI2023, "Table 5", "average strength error, flange-in-compression", "W07")
_add("ji2023.table5.error.shell.strength_tens", 0.146, "1", _S_JI2023, "Table 5", "average strength error, flange-in-tension", "W07")
_add("ji2023.table5.error.shell.stiffness_comp", 0.134, "1", _S_JI2023, "Table 5", "average effective stiffness error, comp", "W07")
_add("ji2023.table5.error.shell.stiffness_tens", 0.42200000000000004, "1", _S_JI2023, "Table 5", "average effective stiffness error, tension", "W07")
_add("ji2023.table5.test.TSW1.strength_comp", 907.0, "kN", _S_JI2023, "Table 5", "test peak lateral load, flange-in-compression", "W07")
_add("ji2023.table5.test.TSW1.strength_tens", 1396.0, "kN", _S_JI2023, "Table 5", "test peak lateral load, flange-in-tension", "W07")
_add("ji2023.table5.test.TSW2.strength_comp", 913.0, "kN", _S_JI2023, "Table 5", "test peak lateral load, flange-in-compression", "W07")
_add("ji2023.table5.test.TSW2.strength_tens", 1312.0, "kN", _S_JI2023, "Table 5", "test peak lateral load, flange-in-tension", "W07")
_add("ji2023.table5.test.TSW3.strength_comp", 927.0, "kN", _S_JI2023, "Table 5", "test peak lateral load, flange-in-compression", "W07")
_add("ji2023.table5.test.TSW3.strength_tens", 1332.0, "kN", _S_JI2023, "Table 5", "test peak lateral load, flange-in-tension", "W07")
_add("ji2023.table5.test.TSW4.strength_comp", 1023.0, "kN", _S_JI2023, "Table 5", "test peak lateral load, flange-in-compression", "W07")
_add("ji2023.table5.test.TSW4.strength_tens", 1392.0, "kN", _S_JI2023, "Table 5", "test peak lateral load, flange-in-tension", "W07")
_add("ji2023.table5.test.TSW1.stiffness_comp", 89000.0, "kN/m", _S_JI2023, "Table 5", "test effective stiffness, flange-in-compression", "W07")
_add("ji2023.table5.test.TSW1.stiffness_tens", 120000.0, "kN/m", _S_JI2023, "Table 5", "test effective stiffness, flange-in-tension", "W07")
_add("ji2023.table5.test.TSW2.stiffness_comp", 127000.0, "kN/m", _S_JI2023, "Table 5", "test effective stiffness, flange-in-compression", "W07")
_add("ji2023.table5.test.TSW2.stiffness_tens", 118000.0, "kN/m", _S_JI2023, "Table 5", "test effective stiffness, flange-in-tension", "W07")
_add("ji2023.table5.test.TSW3.stiffness_comp", 104000.0, "kN/m", _S_JI2023, "Table 5", "test effective stiffness, flange-in-compression", "W07")
_add("ji2023.table5.test.TSW3.stiffness_tens", 117000.0, "kN/m", _S_JI2023, "Table 5", "test effective stiffness, flange-in-tension", "W07")
_add("ji2023.table5.test.TSW4.stiffness_comp", 76000.0, "kN/m", _S_JI2023, "Table 5", "test effective stiffness, flange-in-compression", "W07")
_add("ji2023.table5.test.TSW4.stiffness_tens", 75000.0, "kN/m", _S_JI2023, "Table 5", "test effective stiffness, flange-in-tension", "W07")
_add("ji2023.design.aci.drift_limit", 0.02, "1", _S_JI2023, "Sec. 2.1", "ACI 318-19 drift limit under DBE", "W07")
_add("ji2023.design.aci.c_denominator", 600.0, "1", _S_JI2023, "Eq. 1", "c >= hw / (600 (1.5 du/Hw))", "W07")
_add("ji2023.design.aci.Ash_coeff", 0.3, "1", _S_JI2023, "Eq. 3", "Ash/(s bc) >= 0.3 (Ag/Ach - 1) f'c/fyv", "W07")
_add("ji2023.design.aci.Ash_coeff_min", 0.09, "1", _S_JI2023, "Eq. 3", "Ash/(s bc) >= 0.09 f'c/fyv", "W07")

_S_SHEGAY2019 = "L073"
_add("shegay2019.eps_cm.ductile_probable", 0.018, "1", _S_SHEGAY2019, "Table 4", "DIRECT_PUBLISHED: concrete strain limit for assessment (probable), Ductile walls", "W07")
_add("shegay2019.eps_cm.ductile_lower", 0.014, "1", _S_SHEGAY2019, "Table 4", "DIRECT_PUBLISHED: concrete strain limit for design (lower bound), Ductile walls", "W07")
_add("shegay2019.eps_cm.limited_probable", 0.012, "1", _S_SHEGAY2019, "Table 4", "DIRECT_PUBLISHED: probable, Nominally and Limited Ductile walls", "W07")
_add("shegay2019.eps_cm.limited_lower", 0.008, "1", _S_SHEGAY2019, "Table 4", "DIRECT_PUBLISHED: lower bound, Nominally and Limited Ductile walls", "W07")
_add("shegay2019.Kd_max.ductile_sdb_le4", 22.0, "1", _S_SHEGAY2019, "Table 4", "DIRECT_PUBLISHED: Kd_max for s/db at or below 4, Ductile", "W07")
_add("shegay2019.Kd_max.ductile_sdb_ge5", 12.0, "1", _S_SHEGAY2019, "Table 4", "DIRECT_PUBLISHED: Kd_max for s/db at or above 5, Ductile (linear between 4 and 5)", "W07")
_add("shegay2019.Kd_max.limited", 12.0, "1", _S_SHEGAY2019, "Table 4", "DIRECT_PUBLISHED: Kd_max, Nominally and Limited Ductile", "W07")
_add("shegay2019.sdb.lower", 4.0, "1", _S_SHEGAY2019, "Table 4", "DIRECT_PUBLISHED: s/db at which Kd_max = 22 applies up to", "W07")
_add("shegay2019.sdb.upper", 5.0, "1", _S_SHEGAY2019, "Table 4, Conclusions 6", "DIRECT_PUBLISHED: s/db at which Kd_max = 12 applies from; s/db = 6 found overly restrictive", "W07")
_add("shegay2019.buckling.coeff", 3.0, "1", _S_SHEGAY2019, "Eq. 7 (Moyer and Kowalsky 2003)", "DIRECT_PUBLISHED: eps_sc = 3 (s/db)^-2.5", "W07")
_add("shegay2019.buckling.exponent", -2.5, "1", _S_SHEGAY2019, "Eq. 7", "DIRECT_PUBLISHED: exponent of s/db", "W07")
_add("shegay2019.eps_y.cap", 0.0021, "1", _S_SHEGAY2019, "Table 1 notes, Sec. Concrete strain limit", "DIRECT_PUBLISHED: yield strain of longitudinal bars not to exceed 0.0021 (76 percent of database walls above 425 MPa)", "W07")
_add("shegay2019.nz.eps_cm.base", 0.004, "1", _S_SHEGAY2019, "Table 1 (NZ Assessment Guideline)", "DIRECT_PUBLISHED: eps_cm = 0.004 + 0.6 rho_st fyh eps_su / f'cc, not above 0.05: constant", "W07")
_add("shegay2019.nz.eps_cm.coeff", 0.6, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: coefficient of the confinement term", "W07")
_add("shegay2019.nz.eps_cm.cap", 0.05, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: upper limit of eps_cm", "W07")
_add("shegay2019.nz.eps_sm.cap", 0.06, "1", _S_SHEGAY2019, "Table 1, Reinforcement strain limit", "DIRECT_PUBLISHED: eps_sm = min(0.06, 0.6 eps_su)", "W07")
_add("shegay2019.nz.eps_sm.fraction_of_su", 0.6, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: fraction of eps_su", "W07")
_add("shegay2019.nz.Lp.sp_coeff", 0.022, "1", _S_SHEGAY2019, "Table 1 notes", "DIRECT_PUBLISHED: Lsp = 0.022 db fy (fy in MPa), strain penetration", "W07")
_add("shegay2019.nz.Lp.k_coeff", 0.2, "1", _S_SHEGAY2019, "Table 1 notes", "DIRECT_PUBLISHED: k = 0.2 (fu/fy - 1)", "W07")
_add("shegay2019.nz.Lp.k_cap", 0.08, "1", _S_SHEGAY2019, "Table 1 notes", "DIRECT_PUBLISHED: k not above 0.08", "W07")
_add("shegay2019.nz.Lp.wall_fraction", 0.1, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: Lp = k heff + 0.1 Lw + Lsp", "W07")
_add("shegay2019.aci.eps_c_trigger", 0.003, "1", _S_SHEGAY2019, "Sec. Comparison", "DIRECT_PUBLISHED: extreme fibre strain at which the ACI 318-14 neutral axis trigger is evaluated", "W07")
_add("shegay2019.database.walls", 71.0, "1", _S_SHEGAY2019, "Database", "DIRECT_PUBLISHED: wall tests in the database", "W07")
_add("shegay2019.database.studies", 17.0, "1", _S_SHEGAY2019, "Database", "DIRECT_PUBLISHED: studies", "W07")
_add("shegay2019.database.c_strain", 0.004, "1", _S_SHEGAY2019, "Database", "DIRECT_PUBLISHED: neutral axis depth determined at eps_c = 0.004", "W07")
_add("shegay2019.welt.eps_cm", 0.02, "1", _S_SHEGAY2019, "Concrete strain limit (Welt 2015)", "DIRECT_PUBLISHED: prisms with ACI 318-14 SBE detailing, s/db up to 4", "W07")
_add("shegay2019.priestley_kowalsky.eps_cm", 0.018, "1", _S_SHEGAY2019, "Concrete strain limit (1998)", "DIRECT_PUBLISHED: limit for NZS 3101:1995 detailing", "W07")
_add("shegay2019.chile_ds60.eps_cm", 0.008, "1", _S_SHEGAY2019, "Concrete strain limit (DS 60)", "DIRECT_PUBLISHED: minimum curvature capacity at any detailing level", "W07")
_add("shegay2019.accuracy.nz_asce_mean_exp_over_pred_min", 1.7, "1", _S_SHEGAY2019, "Conclusions 1", "DIRECT_PUBLISHED: mean experimental over predicted curvature ductility, existing assessment limits, lower", "W07")
_add("shegay2019.accuracy.nz_asce_mean_exp_over_pred_max", 2.5, "1", _S_SHEGAY2019, "Conclusions 1", "DIRECT_PUBLISHED: upper", "W07")
_add("shegay2019.shear.demand_threshold_over_sqrt_fc", 0.5, "1", _S_SHEGAY2019, "Conclusion 4", "DIRECT_PUBLISHED: walls above 0.5 sqrt(f'c) shear stress demand are sparsely represented", "W07")
_add("shegay2019.asce41.confined.c_le_018", 0.02, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: ASCE 41-17 plastic rotation, confined end region, c/Lw at or below 0.18 (Collapse Prevention, Vu/(Ag sqrt(f'c)) at or below 4 psi)", "W07")
_add("shegay2019.asce41.confined.c_ge_045", 0.012, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: confined end region, c/Lw at or above 0.45; linear between", "W07")
_add("shegay2019.asce41.unconfined.c_le_018", 0.015, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: unconfined end region, c/Lw at or below 0.18", "W07")
_add("shegay2019.asce41.unconfined.c_ge_045", 0.005, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: unconfined end region, c/Lw at or above 0.45", "W07")
_add("shegay2019.asce41.c_over_lw_low", 0.18, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: c/Lw below which the upper plastic rotation applies", "W07")
_add("shegay2019.asce41.c_over_lw_high", 0.45, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: c/Lw above which the lower plastic rotation applies", "W07")
_add("shegay2019.asce41.lp_over_lw", 0.5, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: ASCE 41-17 plastic hinge length Lp = 0.5 Lw", "W07")
_add("shegay2019.asce41.whitney_beta", 0.65, "1", _S_SHEGAY2019, "Table 1 note", "DIRECT_PUBLISHED: stress block factor used to convert ASCE 41-17 limits to c/Lw", "W07")
_add("shegay2019.nzs3101.Kd.limited_confined", 9.0, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: NZS 3101:2006-A3 curvature ductility, Limited Ductile, confined end region", "W07")
_add("shegay2019.nzs3101.Kd.ductile_confined", 16.0, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: Ductile, confined end region", "W07")
_add("shegay2019.nzs3101.Kd.nominal_unconfined", 4.0, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: Nominally Ductile, unconfined end region (confined: not applicable)", "W07")
_add("shegay2019.nzs3101.phi_y_coeff", 2.0, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: phi_y = 2 eps_y / Lw", "W07")
_add("shegay2019.nzs3101.Lp.m_over_v_coeff", 0.15, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: Lp = min(0.15 M/V, 0.5 Lw)", "W07")
_add("shegay2019.nzs3101.Lp.lw_fraction", 0.5, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: upper bound on Lp as a fraction of Lw", "W07")
_add("shegay2019.crowe2018.Kd_coeff_a", 15.0, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: Crowe (2018) unconfined walls: Kd = 15 - 20 c/Lw", "W07")
_add("shegay2019.crowe2018.Kd_coeff_b", 20.0, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: slope", "W07")
_add("shegay2019.crowe2018.database_walls", 16.0, "1", _S_SHEGAY2019, "Sec. Introduction", "DIRECT_PUBLISHED: unconfined walls in Crowe's database", "W07")
_add("shegay2019.aci318.drift_trigger_coeff", 600.0, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: ACI 318-14 trigger c >= Lw / (600 (1.5 du/hw)); drift form theta <= 1 / (600 (1.5 c/Lw))", "W07")
_add("shegay2019.aci318.drift_trigger_factor", 1.5, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: factor 1.5 in the trigger", "W07")
_add("shegay2019.aci318.rho_trigger_numerator", 400.0, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: or rho_t > 400/fy", "W07")
_add("shegay2019.aci318.lp_over_lw", 0.5, "1", _S_SHEGAY2019, "Table 1", "DIRECT_PUBLISHED: Lp = 0.5 Lw", "W07")
_add("shegay2019.table3.rho_min.nominal", 0.25, "1", _S_SHEGAY2019, "Table 3", "DIRECT_PUBLISHED: rho_l,min >= sqrt(f'c)/(4 fy): coefficient 1/4 for Nominally Ductile", "W07")
_add("shegay2019.table3.rho_min.limited_ductile", 0.5, "1", _S_SHEGAY2019, "Table 3", "DIRECT_PUBLISHED: coefficient 1/2 (sqrt(f'c)/(2 fy)) for Limited Ductile and Ductile", "W07")
_add("shegay2019.table3.sdb_max.ductile", 6.0, "1", _S_SHEGAY2019, "Table 3", "DIRECT_PUBLISHED: s/db at or below 6, Ductile (the paper argues for 5)", "W07")
_add("shegay2019.table3.sdb_max.limited", 10.0, "1", _S_SHEGAY2019, "Table 3", "DIRECT_PUBLISHED: s/db at or below 10, Limited Ductile (final wording: the clean copy and the accepted tracked edit give Limited Ductile at or below 10 and Nominally Ductile no limit; the struck text said 6 to 10 and at or above 10)", "W07")
_add("shegay2019.table3.tw_over_tmin.nominal", 1.0, "1", _S_SHEGAY2019, "Table 3", "DIRECT_PUBLISHED: tw >= tmin", "W07")
_add("shegay2019.table3.tw_over_tmin.limited", 5.0, "1", _S_SHEGAY2019, "Table 3", "DIRECT_PUBLISHED: tw >= 5 tmin", "W07")
_add("shegay2019.table3.tw_over_tmin.ductile", 7.0, "1", _S_SHEGAY2019, "Table 3", "DIRECT_PUBLISHED: tw >= 7 tmin", "W07")
_add("shegay2019.buckling.Kd_max_printed_sdb4", 22.0, "1", _S_SHEGAY2019, "Sec. Reinforcement strain limit", "DIRECT_PUBLISHED: Kd_max printed for s/db = 4 (eps_y = 0.0021)", "W07")
_add("shegay2019.buckling.Kd_max_printed_sdb5", 12.6, "1", _S_SHEGAY2019, "same", "DIRECT_PUBLISHED: printed for s/db = 5", "W07")
_add("shegay2019.buckling.Kd_max_printed_sdb6", 8.0, "1", _S_SHEGAY2019, "same", "DIRECT_PUBLISHED: printed for s/db = 6", "W07")
_add("shegay2019.buckling.eps_y_for_Kd_max", 0.0021, "1", _S_SHEGAY2019, "Eq. 6", "DIRECT_PUBLISHED: yield strain used in Kd_max = eps_sc / (2 eps_y)", "W07")
_add("shegay2019.buckling.sdb_stable_uniaxial", 5.0, "1", _S_SHEGAY2019, "Sec. Database", "DIRECT_PUBLISHED: bar-only buckling tests: most stable response at s/db of 5 or less (Monti and Nuti 1992; Bae et al. 2005)", "W07")
_add("shegay2019.buckling.sdb_monotonic_eliminated", 4.0, "1", _S_SHEGAY2019, "Sec. Database", "DIRECT_PUBLISHED: buckling at plastic strain eliminated at s/db of 4 or less, monotonic (Bayrak and Sheikh 2001)", "W07")
_add("shegay2019.buckling.sdb_cyclic_eliminated", 2.5, "1", _S_SHEGAY2019, "Sec. Database", "DIRECT_PUBLISHED: eliminated at s/db of 2.5 or less, cyclic (Rodriguez 1999)", "W07")
_add("shegay2019.buckling.kd_max_conservative_c_over_lw", 0.25, "1", _S_SHEGAY2019, "Sec. Proposed model summary (clean copy lines 445-447)", "DIRECT_PUBLISHED: for Nominally/Limited Ductile walls only, Kd_max = 12 (s/db about 5) is a suitably conservative estimate of curvature ductility capacity for walls with s/db at or above 5 and c/Lw at or below 0.25 (value 0.25 is the c/Lw upper bound; the key name says c_over_lw without direction)", "W07")
_add("shegay2019.db.walls_total", 71.0, "1", _S_SHEGAY2019, "Database", "DIRECT_PUBLISHED: wall tests", "W07")
_add("shegay2019.db.overestimated_nzs3101", 20.0, "1", _S_SHEGAY2019, "Sec. Existing limits", "DIRECT_PUBLISHED: walls (28 percent) whose curvature ductility NZS 3101:2006-A3 over-predicts", "W07")
_add("shegay2019.db.overestimated_nz_assessment", 4.0, "1", _S_SHEGAY2019, "Sec. Existing limits", "DIRECT_PUBLISHED: walls (6 percent) over-predicted by the NZ Assessment Guideline", "W07")
_add("shegay2019.db.overestimated_asce41", 5.0, "1", _S_SHEGAY2019, "Sec. Existing limits", "DIRECT_PUBLISHED: walls (7 percent) over-predicted by ASCE 41-17", "W07")
_add("shegay2019.db.criteria.min_shear_span", 1.5, "1", _S_SHEGAY2019, "Database", "DIRECT_PUBLISHED: walls with M/(V Lw) below 1.5 excluded", "W07")
_add("shegay2019.db.drift_capacity_load_drop", 0.8, "1", _S_SHEGAY2019, "Database", "DIRECT_PUBLISHED: du taken where lateral resistance first fell below 80 percent of peak", "W07")
_add("shegay2019.db.drift_correction.EI_ratio", 0.35, "1", _S_SHEGAY2019, "Database", "DIRECT_PUBLISHED: cracked bending stiffness 0.35 Ec Ig used to extrapolate displacement to heff", "W07")
_add("shegay2019.db.drift_correction.GA_ratio", 0.4, "1", _S_SHEGAY2019, "Database", "DIRECT_PUBLISHED: shear stiffness 0.4 Ec Ag", "W07")
_add("shegay2019.db.neutral_axis_eps_c", 0.004, "1", _S_SHEGAY2019, "Database", "DIRECT_PUBLISHED: neutral axis determined at eps_c = 0.004 (Hognestad and Menegotto-Pinto models)", "W07")
_add("shegay2019.table2.P.min", 0.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database minimum", "W07")
_add("shegay2019.table2.P.mean", 0.1, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database mean", "W07")
_add("shegay2019.table2.P.max", 0.5, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database maximum", "W07")
_add("shegay2019.table2.P.cov_percent", 96.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: coefficient of variation, percent", "W07")
_add("shegay2019.table2.M_over_VLw.min", 1.5, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database minimum", "W07")
_add("shegay2019.table2.M_over_VLw.mean", 2.9, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database mean", "W07")
_add("shegay2019.table2.M_over_VLw.max", 6.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database maximum", "W07")
_add("shegay2019.table2.M_over_VLw.cov_percent", 35.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: coefficient of variation, percent", "W07")
_add("shegay2019.table2.Vu_MPa.min", 0.045, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database minimum", "W07")
_add("shegay2019.table2.Vu_MPa.mean", 0.3, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database mean", "W07")
_add("shegay2019.table2.Vu_MPa.max", 0.7, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database maximum", "W07")
_add("shegay2019.table2.Vu_MPa.cov_percent", 56.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: coefficient of variation, percent", "W07")
_add("shegay2019.table2.Lw_over_tw.min", 5.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database minimum", "W07")
_add("shegay2019.table2.Lw_over_tw.mean", 10.8, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database mean", "W07")
_add("shegay2019.table2.Lw_over_tw.max", 18.8, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database maximum", "W07")
_add("shegay2019.table2.Lw_over_tw.cov_percent", 33.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: coefficient of variation, percent", "W07")
_add("shegay2019.table2.rho_l.min", 0.008, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database minimum", "W07")
_add("shegay2019.table2.rho_l.mean", 0.034, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database mean", "W07")
_add("shegay2019.table2.rho_l.max", 0.12, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database maximum", "W07")
_add("shegay2019.table2.rho_l.cov_percent", 83.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: coefficient of variation, percent", "W07")
_add("shegay2019.table2.s_over_db.min", 1.8, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database minimum", "W07")
_add("shegay2019.table2.s_over_db.mean", 6.4, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database mean", "W07")
_add("shegay2019.table2.s_over_db.max", 17.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database maximum", "W07")
_add("shegay2019.table2.s_over_db.cov_percent", 59.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: coefficient of variation, percent", "W07")
_add("shegay2019.table2.fu_over_fy.min", 1.2, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database minimum", "W07")
_add("shegay2019.table2.fu_over_fy.mean", 1.4, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database mean", "W07")
_add("shegay2019.table2.fu_over_fy.max", 1.6, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database maximum", "W07")
_add("shegay2019.table2.fu_over_fy.cov_percent", 8.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: coefficient of variation, percent", "W07")
_add("shegay2019.table2.c_over_Lw.min", 0.02, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database minimum", "W07")
_add("shegay2019.table2.c_over_Lw.mean", 0.2, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database mean", "W07")
_add("shegay2019.table2.c_over_Lw.max", 0.7, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database maximum", "W07")
_add("shegay2019.table2.c_over_Lw.cov_percent", 57.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: coefficient of variation, percent", "W07")
_add("shegay2019.table2.drift_percent.min", 1.1, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database minimum", "W07")
_add("shegay2019.table2.drift_percent.mean", 2.6, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database mean", "W07")
_add("shegay2019.table2.drift_percent.max", 4.4, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: database maximum", "W07")
_add("shegay2019.table2.drift_percent.cov_percent", 30.0, "1", _S_SHEGAY2019, "Table 2", "DIRECT_PUBLISHED: coefficient of variation, percent", "W07")
_add("shegay2019.table5.nz_assessment.duct.cov_percent", 22.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: COV of experimental over predicted curvature ductility", "W07")
_add("shegay2019.table5.nz_assessment.duct.mean_accuracy", 1.7, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: mean accuracy", "W07")
_add("shegay2019.table5.nz_assessment.duct.under_predicted_percent", 0.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: walls under-predicted, percent", "W07")
_add("shegay2019.table5.nz_assessment.nom_lim.cov_percent", 44.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: COV of experimental over predicted curvature ductility", "W07")
_add("shegay2019.table5.nz_assessment.nom_lim.mean_accuracy", 2.5, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: mean accuracy", "W07")
_add("shegay2019.table5.nz_assessment.nom_lim.under_predicted_percent", 12.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: walls under-predicted, percent", "W07")
_add("shegay2019.table5.asce41.duct.cov_percent", 23.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: COV of experimental over predicted curvature ductility", "W07")
_add("shegay2019.table5.asce41.duct.mean_accuracy", 2.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: mean accuracy", "W07")
_add("shegay2019.table5.asce41.duct.under_predicted_percent", 0.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: walls under-predicted, percent", "W07")
_add("shegay2019.table5.asce41.nom_lim.cov_percent", 39.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: COV of experimental over predicted curvature ductility", "W07")
_add("shegay2019.table5.asce41.nom_lim.mean_accuracy", 1.7, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: mean accuracy", "W07")
_add("shegay2019.table5.asce41.nom_lim.under_predicted_percent", 16.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: walls under-predicted, percent", "W07")
_add("shegay2019.table5.proposed_assessment.duct.cov_percent", 27.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: COV of experimental over predicted curvature ductility", "W07")
_add("shegay2019.table5.proposed_assessment.duct.mean_accuracy", 1.1, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: mean accuracy", "W07")
_add("shegay2019.table5.proposed_assessment.duct.under_predicted_percent", 41.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: walls under-predicted, percent", "W07")
_add("shegay2019.table5.proposed_assessment.nom_lim.cov_percent", 34.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: COV of experimental over predicted curvature ductility", "W07")
_add("shegay2019.table5.proposed_assessment.nom_lim.mean_accuracy", 1.3, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: mean accuracy", "W07")
_add("shegay2019.table5.proposed_assessment.nom_lim.under_predicted_percent", 38.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: walls under-predicted, percent", "W07")
_add("shegay2019.table5.nzs3101.duct.cov_percent", 33.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: COV of experimental over predicted curvature ductility", "W07")
_add("shegay2019.table5.nzs3101.duct.mean_accuracy", 1.2, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: mean accuracy", "W07")
_add("shegay2019.table5.nzs3101.duct.under_predicted_percent", 31.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: walls under-predicted, percent", "W07")
_add("shegay2019.table5.nzs3101.nom_lim.cov_percent", 44.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: COV of experimental over predicted curvature ductility", "W07")
_add("shegay2019.table5.nzs3101.nom_lim.mean_accuracy", 1.6, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: mean accuracy", "W07")
_add("shegay2019.table5.nzs3101.nom_lim.under_predicted_percent", 18.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: walls under-predicted, percent", "W07")
_add("shegay2019.table5.proposed_design.duct.cov_percent", 20.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: COV of experimental over predicted curvature ductility", "W07")
_add("shegay2019.table5.proposed_design.duct.mean_accuracy", 1.4, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: mean accuracy", "W07")
_add("shegay2019.table5.proposed_design.duct.under_predicted_percent", 3.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: walls under-predicted, percent", "W07")
_add("shegay2019.table5.proposed_design.nom_lim.cov_percent", 34.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: COV of experimental over predicted curvature ductility", "W07")
_add("shegay2019.table5.proposed_design.nom_lim.mean_accuracy", 1.7, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: mean accuracy", "W07")
_add("shegay2019.table5.proposed_design.nom_lim.under_predicted_percent", 5.0, "1", _S_SHEGAY2019, "Table 5", "DIRECT_PUBLISHED: walls under-predicted, percent", "W07")
_add("shegay2019.table5.proposed_assessment.duct.gradient_sdb", 0.17, "1", _S_SHEGAY2019, "Table 5 and text", "DIRECT_PUBLISHED: trendline gradient against s/db, Ductile walls (the text prints 0.1917 because the tracked-change copy shows the struck 0.19 beside the inserted 0.17; Table 5 and Fig. 11b print 0.17, R2 0.31)", "W07")
_add("shegay2019.eq9.plastic_rotation_offset", 1.0, "1", _S_SHEGAY2019, "Eq. 9", "DIRECT_PUBLISHED: theta_p = Lp phi_y (Kd - 1)", "W07")

# Second, complete read of L073 (2026-12-04): all 101 PDF pages (clean copy p. 36-65 and the tracked-change copy p. 2-35, appendix Table A1, every figure page; Tables 1-5 and Eqs. 1-9 checked on
# page images). Crossref 2026-12-04: title, four authors, 2019-08, Earthquake Spectra 35(3) 1189-1212 match. Provenance class is the first token of each meaning:
# DIRECT_PUBLISHED = printed number, equation constant or number printed inside a figure; DERIVED_FROM_PUBLISHED = arithmetic on printed numbers (not printed);
# DOCUMENTED_DISCREPANCY = a number that disagrees with another number of the same paper (both kept; see tests/test_shegay_2019_full_l073_20261204.py).
# The supplied PDF is the accepted manuscript ("PREPRINT", not copy-edited), so printed page and equation numbers differ from the journal pages 1189-1212.
_D = "DIRECT_PUBLISHED: "
_DD = "DERIVED_FROM_PUBLISHED: "
_X = "DOCUMENTED_DISCREPANCY: "
_add("shegay2019.eq1.dy_denominator", 3.0, "1", _S_SHEGAY2019, "Eq. 1", _D + "delta_y = phi_y heff^2 / 3 (lumped plasticity model of Fig. 3, Priestley et al. 2007)", "W07")
_add("shegay2019.eq1.lp_half_factor", 0.5, "1", _S_SHEGAY2019, "Eq. 1", _D + "theta_p = (delta_u - delta_y) / (heff - (0.5 Lp - Lsp)): factor on Lp", "W07")
_add("shegay2019.eq2.kd_offset", 1.0, "1", _S_SHEGAY2019, "Eq. 2", _D + "Kd = theta_p / eps_y + 1 for the ASCE 41-17 limits (Lp = 0.5 Lw and phi_y = 2 eps_y / Lw, so Lp phi_y = eps_y)", "W07")
_add("shegay2019.eq4.phi_y_factor", 2.0, "1", _S_SHEGAY2019, "Eqs. 4, 6, 8; Table 1", _D + "yield curvature phi_y = 2 eps_y / Lw in the denominator of Kd = eps_cm / (2 eps_y c/Lw)", "W07")
_add("shegay2019.db.criteria.fu_over_fy_exclusion", 1.15, "1", _S_SHEGAY2019, "Database, exclusion criterion (vii)", _D + "walls excluded for non-compliant bar ductility, hardening ratio fu/fy at or below 1.15 (the tracked edit changes 1.2 to 1.15; Table 2 minimum fu/fy is 1.2)", "W07")
_add("shegay2019.nzs3101.dataset.ductile_walls", 7.0, "1", _S_SHEGAY2019, "Comparison of existing limits", _D + "Ductile walls in the Dhakal and Fenwick (2008) dataset behind the NZS 3101 Kd limits", "W07")
_add("shegay2019.nzs3101.dataset.ductile_coupled_or_dual", 4.0, "1", _S_SHEGAY2019, "Comparison of existing limits", _D + "of those seven, coupled or in a dual system", "W07")
_add("shegay2019.nzs3101.dataset.nominal_walls", 20.0, "1", _S_SHEGAY2019, "Comparison of existing limits", _D + "singly reinforced walls classified Nominally Ductile in that dataset", "W07")
_add("shegay2019.shear.aci318_max_over_sqrt_fc", 0.8, "1", _S_SHEGAY2019, "Accuracy of proposed model", _D + "ACI 318-14 maximum shear stress limit 0.8 sqrt(f'c) (MPa)", "W07")
_add("shegay2019.shear.nzs3101_max_over_sqrt_fc_low", 0.7, "1", _S_SHEGAY2019, "Accuracy of proposed model", _D + "NZS 3101:2006-A3 maximum shear stress limits 0.7 to 1.0 sqrt(f'c) (MPa): lower", "W07")
_add("shegay2019.shear.nzs3101_max_over_sqrt_fc_high", 1.0, "1", _S_SHEGAY2019, "Accuracy of proposed model", _D + "upper", "W07")
_add("shegay2019.fig1.confined.shear_span_ratio", 4.6, "1", _S_SHEGAY2019, "Fig. 1a inset", _D + "shear span ratio of the confined (Shegay et al. 2018) example wall", "W07")
_add("shegay2019.fig1.confined.section_label_long", 2250.0, "mm", _S_SHEGAY2019, "Fig. 1a inset", _D + "section label 2250 (unit not printed; mm is the only reading consistent with Lw/tw 11.3 of Table A1 walls A10 to A20)", "W07")
_add("shegay2019.fig1.confined.section_label_short", 200.0, "mm", _S_SHEGAY2019, "Fig. 1a inset", _D + "section label 200 (unit not printed)", "W07")
_add("shegay2019.fig1.unconfined.shear_span_ratio", 2.5, "1", _S_SHEGAY2019, "Fig. 1b inset", _D + "shear span ratio of the unconfined (Alarcon, Hube) example wall", "W07")
_add("shegay2019.fig1.unconfined.section_label_long", 700.0, "mm", _S_SHEGAY2019, "Fig. 1b inset", _D + "section label 700 (unit not printed; consistent with Lw/tw 7 of Table A1 walls W1 to W3)", "W07")
_add("shegay2019.fig1.unconfined.section_label_short", 100.0, "mm", _S_SHEGAY2019, "Fig. 1b inset", _D + "section label 100 (unit not printed)", "W07")
# Fig. 4: ordinary least-squares trend of experimental Kd (71 walls) against c/Lw, s/db and Vu/(Ag sqrt(f'c)); the annotation prints integers for panels a, b
_FIG4 = {"a": ("NZS 3101 Lp vs c/Lw", 24.0, -29.0, 0.33, -3.93), "b": ("NZ Assessment Guideline Lp vs c/Lw", 23.0, -31.0, 0.45, -4.12),
         "c": ("NZS 3101 Lp vs s/db", 18.0, -0.24, 0.02, -0.96), "d": ("NZ Assessment Guideline Lp vs s/db", 17.0, -0.23, 0.02, -0.90),
         "e": ("NZS 3101 Lp vs Vu/(Ag sqrt(f'c))", 17.0, 0.38, 0.00, 0.06), "f": ("NZ Assessment Guideline Lp vs Vu/(Ag sqrt(f'c))", 19.0, -13.49, 0.11, -2.09)}
for _k, (_what, _a, _b, _r2, _m) in _FIG4.items():
    _add(f"shegay2019.fig4{_k}.intercept", _a, "1", _S_SHEGAY2019, f"Fig. 4{_k} annotation", _D + f"Kd = a + b x trend line, intercept a: {_what}", "W07")
    _add(f"shegay2019.fig4{_k}.slope", _b, "1", _S_SHEGAY2019, f"Fig. 4{_k} annotation", _D + f"slope b: {_what}", "W07")
    _add(f"shegay2019.fig4{_k}.R2", _r2, "1", _S_SHEGAY2019, f"Fig. 4{_k} annotation", _D + f"R2 of the trend: {_what}", "W07")
    _add(f"shegay2019.fig4{_k}.m_standardized", _m, "1", _S_SHEGAY2019, f"Fig. 4{_k} annotation", _D + f"standardized gradient m: {_what}", "W07")
_add("shegay2019.fig5a.intercept", 29.0, "1", _S_SHEGAY2019, "Fig. 5a annotation", _D + "Ductile walls with s/db below 5 only (text line 266 prints s/db<5; the annotation symbol is ambiguous between < and <=): Kd = 29 - 44 c/Lw, intercept", "W07")
_add("shegay2019.fig5a.slope", -44.0, "1", _S_SHEGAY2019, "Fig. 5a annotation", _D + "slope", "W07")
_add("shegay2019.fig5a.R2", 0.69, "1", _S_SHEGAY2019, "Fig. 5a annotation and text", _D + "R2 of that fit (0.45 for all walls in Fig. 4b)", "W07")
_add("shegay2019.fig5b.intercept", 20.0, "1", _S_SHEGAY2019, "Fig. 5b annotation", _D + "Nominally and Limited Ductile walls: Kd = 20 - 26 c/Lw, intercept", "W07")
_add("shegay2019.fig5b.slope", -26.0, "1", _S_SHEGAY2019, "Fig. 5b annotation", _D + "slope", "W07")
_add("shegay2019.fig5b.R2", 0.48, "1", _S_SHEGAY2019, "Fig. 5b annotation and text", _D + "R2 of that fit", "W07")
# Fig. 7: strain-limit envelopes Kd = eps_cm / (2 eps_y c/Lw) drawn for these concrete strains (eps_y = 0.0021)
for _i, _e in enumerate((0.022, 0.018, 0.014, 0.010)):
    _add(f"shegay2019.fig7a.eps_cm_curve{_i + 1}", _e, "1", _S_SHEGAY2019, "Fig. 7a legend", _D + "concrete strain of a plotted envelope, Ductile walls", "W07")
for _i, _e in enumerate((0.016, 0.012, 0.008)):
    _add(f"shegay2019.fig7b.eps_cm_curve{_i + 1}", _e, "1", _S_SHEGAY2019, "Fig. 7b legend", _D + "concrete strain of a plotted envelope, Nominally and Limited Ductile walls", "W07")
# Table 5: R2 and trendline gradient m of the accuracy ratio (experimental over predicted Kd) against c/Lw, s/db and shear stress demand (top, middle, bottom row of each cell)
_T5 = {
    "nz_assessment": {"duct": ((0.17, 0.04, 0.03), (0.15, 0.07, 0.07)), "nom_lim": ((0.10, 0.36, 0.24), (0.12, 0.66, 0.54))},
    "asce41": {"duct": ((0.11, 0.17, 0.00), (-0.15, -0.19, 0.01)), "nom_lim": ((0.08, 0.04, 0.01), (-0.19, 0.13, 0.05))},
    "proposed_assessment": {"duct": ((0.07, 0.31, 0.22), (-0.08, 0.17, -0.16)), "nom_lim": ((0.07, 0.08, 0.01), (-0.11, 0.12, -0.04))},
    "nzs3101": {"duct": ((0.27, 0.18, 0.06), (-0.21, -0.17, 0.10)), "nom_lim": ((0.39, 0.05, 0.09), (-0.43, 0.16, -0.21))},
    "proposed_design": {"duct": ((0.04, 0.02, 0.34), (0.06, -0.04, 0.16)), "nom_lim": ((0.06, 0.09, 0.23), (0.14, 0.17, 0.28))},
}
for _meth, _d in _T5.items():
    for _det, (_r2s, _ms) in _d.items():
        for _par, _r2, _m in zip(("c_over_Lw", "s_over_db", "shear"), _r2s, _ms):
            _add(f"shegay2019.table5.{_meth}.{_det}.R2_{_par}", _r2, "1", _S_SHEGAY2019, "Table 5", _D + "R2 of accuracy ratio against " + _par.replace("_over_", "/").replace("shear", "Vu/(Ag sqrt(f'c))"), "W07")
            _add(f"shegay2019.table5.{_meth}.{_det}.m_{_par}", _m, "1", _S_SHEGAY2019, "Table 5", _D + "standardized trendline gradient m against " + _par.replace("_over_", "/").replace("shear", "Vu/(Ag sqrt(f'c))"), "W07")
# Documented discrepancies inside the paper (both numbers kept; the table value is the one used by the accessors)
_add("shegay2019.disc.cov_nz_assessment_duct_text", 20.0, "1", _S_SHEGAY2019, "Accuracy of proposed model, text", _X + "text says the COV of the NZ Assessment Guideline for Ductile walls is 20 percent; Table 5, Fig. 6a and the Fig. 6 discussion print 22 percent (key shegay2019.table5.nz_assessment.duct.cov_percent)", "W07")
_add("shegay2019.disc.fig6a_duct_R2_figure", 0.16, "1", _S_SHEGAY2019, "Fig. 6, NZ Assessment c/Lw data panel (printed first in row 2, captioned (e); mean 1.7, COV 22)", _X + "that panel prints R2 0.16 for Ductile walls against c/Lw; Table 5 prints 0.17. The panels captioned (a) and (e) of row 1/2 appear swapped: the panel captioned (a) NZ Assessment shows NZS 3101 data (mean 1.2, COV 33, R2 0.27/0.39), and row 2 carries two captions (e)", "W07")
_add("shegay2019.disc.fig6a_nomlim_R2_figure", 0.01, "1", _S_SHEGAY2019, "Fig. 6, NZ Assessment c/Lw data panel (printed first in row 2, captioned (e))", _X + "that panel prints R2 0.01 for Nominally/Limited Ductile walls against c/Lw; Table 5 prints 0.1 (m 0.12 agrees); see the swapped-panel note on shegay2019.disc.fig6a_duct_R2_figure", "W07")
_add("shegay2019.disc.fig11c_duct_m_figure", -0.14, "1", _S_SHEGAY2019, "Fig. 11c annotation", _X + "Fig. 11c prints m -0.14 for Ductile walls against shear stress demand; Table 5 prints -0.16 (R2 0.22 agrees)", "W07")
_add("shegay2019.disc.table4_kdmax_vs_eq67_sdb5", 12.0, "1", _S_SHEGAY2019, "Table 4 versus Eqs. 6-7", _X + "Table 4 gives Kd_max 12 at s/db 5 while the text prints 12.6 and Eqs. 6-7 give 12.8; the text calls 12 'approximately'. The printed 22.0 (s/db 4) and 8.0 (s/db 6) likewise differ slightly from Eqs. 6-7 (22.3 and 8.1); see existing keys shegay2019.buckling.Kd_max_printed_sdb4/5/6", "W07")
# Derived consistency check on the printed overestimate counts: 4 walls = 12 percent of the Nominally/Limited group and 5 = 16 percent give about 33 walls there (so 38 Ductile),
# and the NZS 3101 percentages 31 and 18 then give about 18 overestimated walls against the 20 printed. Group sizes are not printed, so this is a plausibility check only.
_add("shegay2019.derived.nomlim_group_size", 33.0, "1", _S_SHEGAY2019, "Table 5 and Accuracy of existing models", _DD + "4 walls / 12 percent (NZ Assessment Guideline) and 5 walls / 16 percent (ASCE 41-17) both imply about 32 to 33 Nominally/Limited Ductile walls (32 gives 12.5 and 15.6 percent, 33 gives 12.1 and 15.2 percent; 33 kept). ASSUMPTION: Table 5 '% walls under-predicted' is read as the text's 'walls that overestimate curvature ductility' (4, 5 and 20 walls), which the paper does not state", "W07")
_add("shegay2019.derived.ductile_group_size", 38.0, "1", _S_SHEGAY2019, "database 71 walls minus 33", _DD + "implied Ductile group size", "W07")
_add("shegay2019.derived.nzs3101_overestimated_implied", 17.7, "1", _S_SHEGAY2019, "Table 5 (31 and 18 percent)", _DD + "0.31 x 38 + 0.18 x 33; the text prints 20 walls (28 percent): unresolved, group sizes not printed; with 32/39 the figure is about 17.9; same Table 5 reading assumption as nomlim_group_size", "W07")

_S_MANDER1988B = "L032"
_add("mander1988b.tests.columns", 31.0, "1", _S_MANDER1988B, "Abstract", "DIRECT_PUBLISHED: nearly full-size columns tested", "W07")
_add("mander1988b.tests.max_strain_rate", 0.0167, "1", _S_MANDER1988B, "Abstract", "DIRECT_PUBLISHED: highest axial strain rate, per second", "W07")
_add("mander1988b.tests.circular_diameter", 500, "mm", _S_MANDER1988B, "Circular columns", "DIRECT_PUBLISHED: cylinder diameter", "W07")
_add("mander1988b.tests.circular_height", 1500, "mm", _S_MANDER1988B, "Circular columns", "DIRECT_PUBLISHED: height", "W07")
_add("mander1988b.tests.gauge_length", 450, "mm", _S_MANDER1988B, "Instrumentation", "DIRECT_PUBLISHED: central strain gauge length, circular columns", "W07")
_add("mander1988b.tests.fast_rate_circular", 0.013, "1", _S_MANDER1988B, "Details of the Columns", "DIRECT_PUBLISHED: fast strain rate per second used to simulate seismic loading", "W07")
_add("mander1988b.tests.concrete_fc", 28.0, "MPa", _S_MANDER1988B, "Fig. 1 notes", "DIRECT_PUBLISHED: specified concrete strength, circular series", "W07")
_add("mander1988b.tests.rho_s_min", 0.006, "1", _S_MANDER1988B, "Details of the Columns", "DIRECT_PUBLISHED: lowest spiral volumetric ratio", "W07")
_add("mander1988b.tests.rho_s_max", 0.025, "1", _S_MANDER1988B, "Details of the Columns", "DIRECT_PUBLISHED: highest spiral volumetric ratio in series 1", "W07")
_add("mander1988b.ke.rect_wall_min", 0.4, "1", _S_MANDER1988B, "Conclusions 2", "DIRECT_PUBLISHED: confinement effectiveness range, rectangular walls, lower", "W07")
_add("mander1988b.ke.rect_wall_max", 0.7, "1", _S_MANDER1988B, "Conclusions 2", "DIRECT_PUBLISHED: upper", "W07")
_add("mander1988b.ke.circular_min", 0.89, "1", _S_MANDER1988B, "Conclusions 2", "DIRECT_PUBLISHED: circular, lower", "W07")
_add("mander1988b.ke.circular_max", 1.0, "1", _S_MANDER1988B, "Conclusions 2", "DIRECT_PUBLISHED: circular, upper", "W07")
_add("mander1988b.ke.wall12", 0.63, "1", _S_MANDER1988B, "Rectangular wall tests", "DIRECT_PUBLISHED: ke of wall 12 (16 bars, rho_cc 0.0306)", "W07")
_add("mander1988b.ke.wall13", 0.4, "1", _S_MANDER1988B, "Rectangular wall tests", "DIRECT_PUBLISHED: ke of wall 13 (12 bars, rho_cc 0.0108)", "W07")
_add("mander1988b.agreement.fcc_exp_over_theory", 1.017, "1", _S_MANDER1988B, "Comparison of Theory and Experiment", "DIRECT_PUBLISHED: mean experimental over predicted f'cc, spirals (1.7 percent higher)", "W07")
_add("mander1988b.agreement.ecc_exp_over_theory", 0.987, "1", _S_MANDER1988B, "same", "DIRECT_PUBLISHED: mean experimental over predicted strain at peak (1.3 percent lower)", "W07")
_add("mander1988b.agreement.ecu_exp_over_theory", 1.095, "1", _S_MANDER1988B, "same", "DIRECT_PUBLISHED: mean experimental over predicted strain at first hoop fracture (9.5 percent higher)", "W07")
_add("mander1988b.column4.rho_s", 0.006, "1", _S_MANDER1988B, "Figs. 2, 4", "DIRECT_PUBLISHED: low-confinement spiral column", "W07")
_add("mander1988b.column4.eps_peak", 0.004, "1", _S_MANDER1988B, "Fig. 2a", "DIRECT_PUBLISHED: axial strain just after peak load", "W07")
_add("mander1988b.column4.eps_hoop_fracture", 0.036, "1", _S_MANDER1988B, "Fig. 2b", "DIRECT_PUBLISHED: axial strain at first hoop fracture", "W07")
_add("mander1988b.column7.rho_s", 0.02, "1", _S_MANDER1988B, "Figs. 3, 4", "DIRECT_PUBLISHED: moderate-high confinement spiral column", "W07")
_add("mander1988b.column7.eps_hoop_fracture", 0.061, "1", _S_MANDER1988B, "Fig. 3b", "DIRECT_PUBLISHED: axial strain at first hoop fracture", "W07")
_add("mander1988b.column7.core_stress_over_fcc_at_fracture", 0.85, "1", _S_MANDER1988B, "Measured Stress-Strain Curves", "DIRECT_PUBLISHED: core still carried more than 0.85 f'cc at axial strain 0.06", "W07")
_add("mander1988b.steel.grade380_fracture_strain_reduction", 0.4, "1", _S_MANDER1988B, "Effect of Grade of Transverse Reinforcement", "DIRECT_PUBLISHED: fracture strain of grade 380 about 40 percent lower than grade 275", "W07")
_add("mander1988b.age.long_age_days", 940.0, "1", _S_MANDER1988B, "Effect of Age at Testing", "DIRECT_PUBLISHED: five columns tested at more than 940 days", "W07")

# Second, complete read of L032 (2026-12-04), all 23 pages incl. Tables 1-4 and Figs. 1-12 checked on page images. Provenance class is the first token of each
# meaning: DIRECT_PUBLISHED = printed number or counted printed item; DERIVED_FROM_PUBLISHED = arithmetic on printed numbers (not printed in the paper);
# DOCUMENTED_DISCREPANCY = a printed number that disagrees with another printed number of the same paper (both kept, see tests/test_mander1988_observed_complete_20261204.py).
# L032 is the EXPERIMENTAL companion (J. Struct. Eng. 114(8):1827-1849). The equations f'cc, eps_cc, Ec, ke and the energy balance are L031 (keys mander1988.*).
_D = "DIRECT_PUBLISHED: "
_DD = "DERIVED_FROM_PUBLISHED: "
_X = "DOCUMENTED_DISCREPANCY: "
_add("mander1988b.circ.machine_capacity", 10.0, "MN", _S_MANDER1988B, "Tests on circular columns, General", _D + "DARTEC servohydraulic testing machine capacity", "W07")
_add("mander1988b.circ.machine_max_strain_rate", 0.015, "1", _S_MANDER1988B, "Tests on circular columns, General", _D + "strain rate the machine could apply, per second (text); Table 1 columns were tested at 0.013/s", "W07")
_add("mander1988b.circ.peak_load_time", 0.2, "s", _S_MANDER1988B, "Tests on circular columns, General", _D + "shortest time to peak load at the high strain rate", "W07")
_add("mander1988b.circ.cover_to_spiral", 25.0, "mm", _S_MANDER1988B, "Fig. 1", _D + "cover to the spiral, circular columns", "W07")
_add("mander1988b.circ.end_zone_length", 250.0, "mm", _S_MANDER1988B, "Fig. 1 elevation", _D + "length of each end region with reduced spiral pitch (force failure into the central instrumented region)", "W07")
_add("mander1988b.circ.end_zone_pitch_factor", 0.7, "1", _S_MANDER1988B, "Fig. 1 elevation", _D + "end-region spiral pitch is 0.7 x s", "W07")
_add("mander1988b.circ.n_pilot", 3.0, "1", _S_MANDER1988B, "Details of the Columns", _D + "pilot series columns a, b, c", "W07")
_add("mander1988b.circ.n_series1", 6.0, "1", _S_MANDER1988B, "Details of the Columns", _D + "series 1 columns 1-6 (varying spiral) plus companion CYL. 1", "W07")
_add("mander1988b.circ.n_series2", 6.0, "1", _S_MANDER1988B, "Details of the Columns", _D + "series 2 columns 7-12 (varying longitudinal steel) plus companion CYL. 2", "W07")
_add("mander1988b.circ.n_potentiometers", 4.0, "1", _S_MANDER1988B, "Instrumentation", _D + "linear potentiometers at 90 degrees around the circumference (also used for squares and walls)", "W07")
_add("mander1988b.circ.n_spiral_gauges", 9.0, "1", _S_MANDER1988B, "Instrumentation", _D + "spiral strain gauge locations over the central gauge length", "W07")
_add("mander1988b.circ.unit_a.strain_rate", 0.000003, "1", _S_MANDER1988B, "Table 1", _D + "quasi-static rate of pilot unit a, per second (other units 0.013; unit c dynamic cyclic)", "W07")
_add("mander1988b.circ.spiral_pitch_over_diameter", 0.19, "1", _S_MANDER1988B, "Comparison of Theory and Experiment", _D + "93 mm pitch printed as 19 percent of the column diameter ('close enough to effectively confine')", "W07")
_add("mander1988b.circ.cyl1.ecu", 0.008, "1", _S_MANDER1988B, "Fig. 4a inset", _D + "ultimate strain of the plain companion cylinder 1", "W07")
_add("mander1988b.circ.cyl2.ecu", 0.0045, "1", _S_MANDER1988B, "Fig. 4b inset", _D + "ultimate strain of the plain companion cylinder 2", "W07")
_add("mander1988b.column7.eps_falling_branch_photo", 0.012, "1", _S_MANDER1988B, "General Observations, Fig. 3(a)", _D + "axial strain of column 7 when photographed on the falling branch", "W07")
_add("mander1988b.column4.ecu_fig2b_over_table2", 0.036 / 0.035, "1", _S_MANDER1988B, "Fig. 2(b) caption vs Table 2 unit 4", _X + "hoop fracture strain printed 0.036 in the Fig. 2(b) caption and 0.035 in Table 2 and Fig. 4(a); ratio of the two", "W07")
_add("mander1988b.column7.ecu_fig3b_over_table2", 0.061 / 0.060, "1", _S_MANDER1988B, "Fig. 3(b) caption vs Table 2 unit 7", _X + "hoop fracture strain printed 0.061 in the Fig. 3(b) caption and 0.060 in Table 2 and Fig. 4(b); ratio of the two", "W07")
_add("mander1988b.fig4.column4.fy_printed", 310.0, "MPa", _S_MANDER1988B, "Fig. 4(a) inset", _X + "longitudinal yield printed 310 MPa; Table 1 prints 295 MPa for unit 4", "W07")
_add("mander1988b.fig4.column7.fy_printed", 300.0, "MPa", _S_MANDER1988B, "Fig. 4(b) inset", _X + "longitudinal yield printed 300 MPa; Table 1 prints 296 MPa for unit 7", "W07")
_add("mander1988b.fig5.column3.pitch_printed", 109.0, "mm", _S_MANDER1988B, "Fig. 5(a) legend", _X + "spiral R12-109 printed for column 3; Fig. 1 prints R12-103 and Table 1 rho_s = 0.010 and ke = 0.911 reproduce 103 mm", "W07")
_add("mander1988b.steel.grade275_nominal", 275.0, "MPa", _S_MANDER1988B, "Fig. 1 note 2, Fig. 6", _D + "New Zealand grade 275 reinforcement (printed fyh >= 40 ksi)", "W07")
_add("mander1988b.steel.grade380_nominal", 380.0, "MPa", _S_MANDER1988B, "Fig. 1 note 2, Fig. 6", _D + "New Zealand grade 380 reinforcement (printed fyh >= 55 ksi); longitudinal bars of column 12 only", "W07")
_add("mander1988b.steel.ecu_ratio_grade380_over_275", 0.72, "1", _S_MANDER1988B, "Effect of Grade of Transverse Reinforcement", _D + "eps_cu with grade 380 hoops is about 275/380 = 0.72 of that with grade 275 hoops (rho_s reduced inversely to fyh)", "W07")
_add("mander1988b.steel.ecu_ratio_grade_check", 275.0 / 380.0, "1", _S_MANDER1988B, "Effect of Grade of Transverse Reinforcement", _DD + "275/380 unrounded", "W07")
_add("mander1988b.wall.width", 700.0, "mm", _S_MANDER1988B, "Details of the Units", _D + "rectangular wall unit long side", "W07")
_add("mander1988b.wall.thickness", 150.0, "mm", _S_MANDER1988B, "Details of the Units", _D + "rectangular wall unit short side", "W07")
_add("mander1988b.wall.height", 1200.0, "mm", _S_MANDER1988B, "Details of the Units", _D + "overall wall unit height", "W07")
_add("mander1988b.wall.aspect_ratio", 8.0, "1", _S_MANDER1988B, "Testing Procedure", _D + "1,200/150 = 8, cause of the lateral instability of wall 1", "W07")
_add("mander1988b.wall.prototype_box_side", 1900.0, "mm", _S_MANDER1988B, "Details of the Units", _D + "square hollow prototype column side", "W07")
_add("mander1988b.wall.prototype_wall_thickness", 300.0, "mm", _S_MANDER1988B, "Details of the Units", _D + "prototype wall thickness; units model one-half of full size", "W07")
_add("mander1988b.wall.cover_to_hoop", 25.0, "mm", _S_MANDER1988B, "Details of the Units, Fig. 9 note 3", _D + "cover to the outside hoop steel", "W07")
_add("mander1988b.wall.gauge_length", 400.0, "mm", _S_MANDER1988B, "Instrumentation", _D + "central gauge length of the four potentiometers", "W07")
_add("mander1988b.wall.rod_offset_from_end", 175.0, "mm", _S_MANDER1988B, "Instrumentation", _D + "potentiometer rods located in from each end face", "W07")
_add("mander1988b.wall.end_zone_length", 300.0, "mm", _S_MANDER1988B, "Fig. 9", _D + "length of each end region with reduced hoop spacing", "W07")
_add("mander1988b.wall.end_zone_spacing_factor", 0.8, "1", _S_MANDER1988B, "Fig. 9", _D + "end-region hoop spacing is 0.8 x s", "W07")
_add("mander1988b.wall.central_zone_length", 600.0, "mm", _S_MANDER1988B, "Fig. 9", _D + "central region with hoop spacing s", "W07")
_add("mander1988b.wall.n_units", 16.0, "1", _S_MANDER1988B, "Details of the Units", _D + "rectangular wall units", "W07")
_add("mander1988b.wall.n_unreinforced", 4.0, "1", _S_MANDER1988B, "Fig. 9, Table 3 (walls 7, 8, 15, 16)", _D + "plain concrete walls: two per batch, one slow and one fast", "W07")
_add("mander1988b.wall.n_batches", 2.0, "1", _S_MANDER1988B, "Details of the Units", _D + "casting batches of eight units each", "W07")
_add("mander1988b.wall.n_cyclic", 3.0, "1", _S_MANDER1988B, "Testing Procedure", _D + "wall units unloaded and reloaded once or more", "W07")
_add("mander1988b.wall.aggregate_size", 13.0, "mm", _S_MANDER1988B, "Fig. 9 note 2", _D + "aggregate size, walls (single Fig. 9 note)", "W07")
_add("mander1988b.wall.slump", 150.0, "mm", _S_MANDER1988B, "Fig. 9 note 2", _D + "slump, walls", "W07")
_add("mander1988b.wall.slow_rate", 0.00001, "1", _S_MANDER1988B, "Table 3, Testing Procedure", _D + "quasi-static strain rate, per second", "W07")
_add("mander1988b.wall.fast_rate", 0.0133, "1", _S_MANDER1988B, "Table 3, Testing Procedure", _D + "high strain rate, per second", "W07")
_add("mander1988b.wall.average_age", 240.0, "1", _S_MANDER1988B, "Table 3 note a", _D + "approximate average age at testing, days", "W07")
_add("mander1988b.wall.cover_spall_strain", 0.003, "1", _S_MANDER1988B, "Results (Fig. 11 discussion)", _D + "approximate axial strain of the pronounced load drop from cover spalling", "W07")
_add("mander1988b.wall.fig11.wall12.flat_printed", 8.08, "MPa", _S_MANDER1988B, "Fig. 11 inset", _D + "f'l of wall 12 as printed; equals the mean of Table 3 fly (6.66) and flx (9.49)", "W07")
_add("mander1988b.wall.fig11.wall12.fy_printed", 320.0, "MPa", _S_MANDER1988B, "Fig. 11 legend", _X + "longitudinal yield printed 320 MPa; Table 3 prints 290 MPa for wall 12", "W07")
_add("mander1988b.wall.table4.wall14.ecc_ratio_printed", 1.70, "1", _S_MANDER1988B, "Table 4 wall 14", _X + "experimental/theoretical eps_cc printed 1.70; the printed 0.0046 and 0.0043 give 1.07", "W07")
_add("mander1988b.wall.text.wall13.rho_s_printed", 0.0786, "1", _S_MANDER1988B, "Results text and Fig. 12(d)", _X + "rho_s of wall 13 printed 0.0786; Table 3 prints 0.0787 (= 0.0205 + 0.0582)", "W07")
_add("mander1988b.wall.mean_fcc_ratio", 1.0233333333, "1", _S_MANDER1988B, "Table 4 col. 7 (12 walls)", _DD + "mean of the printed experimental/theoretical f'cc ratios of the 12 reinforced walls (the paper prints averages only for the circular columns)", "W07")
_add("mander1988b.wall.mean_ecc_ratio", 1.295, "1", _S_MANDER1988B, "Table 4 col. 10 (12 walls)", _DD + "mean of the printed eps_cc ratios, including the wall 14 value 1.70", "W07")
_add("mander1988b.wall.mean_ecc_ratio_wall14_recomputed", 1.2424806202, "1", _S_MANDER1988B, "Table 4 col. 8, 9, 10", _DD + "same mean with the wall 14 ratio recomputed as 0.0046/0.0043", "W07")
_add("mander1988b.wall.mean_ecu_ratio", 0.9225, "1", _S_MANDER1988B, "Table 4 col. 13 (12 walls)", _DD + "mean of the printed eps_cu ratios, including walls 1 (buckled, no hoop fracture) and 3 (overlapping hoops)", "W07")
_add("mander1988b.nzs3101.hoop_spacing_fraction", 0.2, "1", _S_MANDER1988B, "Details of the Units (quoting NZS 3101:1982)", _D + "maximum hoop-set spacing as a fraction of the least lateral dimension, as quoted by the paper (not checked against NZS 3101)", "W07")
_add("mander1988b.nzs3101.model_max_hoop_spacing", 30.0, "mm", _S_MANDER1988B, "Details of the Units", _D + "150/5 = 30 mm in the model walls (60 mm in prototype dimension)", "W07")
_add("mander1988b.nzs3101.prototype_max_hoop_spacing", 60.0, "mm", _S_MANDER1988B, "Details of the Units", _D + "prototype dimension of the same limit", "W07")
_add("mander1988b.nzs3101.max_bar_spacing", 200.0, "mm", _S_MANDER1988B, "Details of the Units", _D + "maximum longitudinal bar spacing as quoted by the paper", "W07")
_add("mander1988b.nzs3101.walls13_14.prototype_bar_spacing", 320.0, "mm", _S_MANDER1988B, "Details of the Units", _D + "centre-to-centre longitudinal bar spacing of walls 13 and 14 in prototype terms (exceeds the quoted 200 mm)", "W07")
_add("mander1988b.square.n_units_scott1982", 30.0, "1", _S_MANDER1988B, "Tests on square columns", _D + "square column units of Scott et al. (1982)", "W07")
_add("mander1988b.square.side", 450.0, "mm", _S_MANDER1988B, "Tests on square columns", _D + "square column cross-section side", "W07")
_add("mander1988b.square.height", 1200.0, "mm", _S_MANDER1988B, "Tests on square columns", _D + "square column height", "W07")
_add("mander1988b.square.gauge_length", 400.0, "mm", _S_MANDER1988B, "Effect of Age at Testing", _D + "central gauge length of the potentiometers", "W07")
_add("mander1988b.square.slow_rate", 0.0000033, "1", _S_MANDER1988B, "Effect of Age at Testing, Fig. 8(b)", _D + "quasi-static strain rate of column 6, per second", "W07")
_add("mander1988b.square.fast_rate", 0.0167, "1", _S_MANDER1988B, "Effect of Age at Testing, Fig. 8(b)", _D + "strain rate of the other age-study columns, per second", "W07")
_add("mander1988b.square.cover_to_hoop", 20.0, "mm", _S_MANDER1988B, "Figs. 7(a), 8(a)", _D + "cover to the hoops", "W07")
_add("mander1988b.square.hoop_pitch", 72.0, "mm", _S_MANDER1988B, "Figs. 7(a), 8(a)", _D + "R10-72 hoops, central region", "W07")
for _k, _v, _u, _loc, _m in (
        ("fig7.n_bars", 12.0, "1", "Fig. 7(a)", "12-DH20 longitudinal bars, columns 13 and 16"),
        ("fig7.rho_l", 0.0186, "1", "Fig. 7(a)", "longitudinal steel ratio, columns 13 and 16"),
        ("fig7.fy", 434.0, "MPa", "Fig. 7(a)", "longitudinal yield stress, columns 13 and 16"),
        ("fig7.rho_s", 0.0197, "1", "Fig. 7(a)", "lateral steel ratio, columns 13 and 16"),
        ("fig7.fyh", 309.0, "MPa", "Fig. 7(a)", "lateral steel yield stress, columns 13 and 16"),
        ("fig7.fc_28d", 23.0, "MPa", "Fig. 7(a)", "concrete strength at 28 days"),
        ("fig7.fc_67d", 24.8, "MPa", "Fig. 7(a)", "concrete strength at 67 days (column 13 test age)"),
        ("fig7.age_col13", 67.0, "1", "Fig. 7, text", "test age of column 13, days"),
        ("fig7.age_col16", 942.0, "1", "Fig. 7, text", "test age of column 16, days"),
        ("fig8.n_bars", 8.0, "1", "Fig. 8(a)", "8-DH24 longitudinal bars, columns 6, 7, 10"),
        ("fig8.rho_l", 0.0179, "1", "Fig. 8(a)", "longitudinal steel ratio, columns 6, 7, 10"),
        ("fig8.fy", 394.0, "MPa", "Fig. 8(a)", "longitudinal yield stress, columns 6, 7, 10"),
        ("fig8.rho_s", 0.0186, "1", "Fig. 8(a)", "lateral steel ratio, columns 6, 7, 10"),
        ("fig8.fyh", 309.0, "MPa", "Fig. 8(a)", "lateral steel yield stress, columns 6, 7, 10"),
        ("fig8.fc_28d", 22.0, "MPa", "Fig. 8(a) (image; OCR of the PDF text reads 26 days)", "concrete strength at 28 days"),
        ("fig8.fc_75d", 25.3, "MPa", "Fig. 8(a)", "concrete strength at 75 days (column 6 test age)"),
        ("fig8.age_col6", 75.0, "1", "Fig. 8(b), text", "test age of column 6, days"),
        ("fig8.age_col7", 76.0, "1", "Fig. 8(b), text", "test age of column 7, days"),
        ("fig8.age_col10", 983.0, "1", "Fig. 8(b), text", "test age of column 10, days")):
    _add("mander1988b.square." + _k, _v, _u, _S_MANDER1988B, _loc, _D + _m, "W07")
# Fig. 10 plain-concrete walls (the f'co, eps_co, Ec used as theory input in Table 4 and the unconfined reference of Fig. 12)
for _w, _fco, _eco, _ecu, _Ec in ((7, 29.0, 0.0018, 0.0082, 24.0), (8, 26.0, 0.0022, 0.010, 22.0), (15, 43.0, 0.0018, 0.0045, 32.0), (16, 38.0, 0.0019, 0.0046, 30.0)):
    _add(f"mander1988b.plainwall{_w}.fco", _fco, "MPa", _S_MANDER1988B, "Fig. 10 inset", _D + f"unconfined strength f'co of plain wall {_w}", "W07")
    _add(f"mander1988b.plainwall{_w}.eco", _eco, "1", _S_MANDER1988B, "Fig. 10 inset", _D + f"strain at f'co of plain wall {_w}", "W07")
    _add(f"mander1988b.plainwall{_w}.ecu", _ecu, "1", _S_MANDER1988B, "Fig. 10 inset", _D + f"ultimate (falling-branch end) strain of plain wall {_w}", "W07")
    _add(f"mander1988b.plainwall{_w}.Ec", _Ec, "GPa", _S_MANDER1988B, "Fig. 10 inset", _D + f"modulus of plain wall {_w}", "W07")
# Fig. 1 (circular columns): longitudinal bars (count, diameter) and spiral (bar diameter, pitch) per unit; the same table feeds the ke/rho_s reproduction in the tests.
for _u, _n, _d, _sd, _sp in (("a", 12, 16, 12, 52), ("b", 12, 16, 12, 52), ("c", 12, 16, 12, 52), ("1", 12, 16, 12, 41), ("2", 12, 16, 12, 69), ("3", 12, 16, 12, 103),
                             ("4", 12, 16, 10, 119), ("5", 12, 16, 10, 36), ("6", 12, 16, 16, 93), ("7", 8, 28, 12, 52), ("8", 11, 24, 12, 52), ("9", 16, 20, 12, 52),
                             ("10", 24, 16, 12, 52), ("11", 36, 16, 12, 52), ("12", 24, 16, 12, 52)):
    _add(f"mander1988b.fig1.unit{_u}.n_long_bars", _n, "1", _S_MANDER1988B, "Fig. 1 table", _D + f"number of longitudinal bars, unit {_u}", "W07")
    _add(f"mander1988b.fig1.unit{_u}.long_bar_diameter", _d, "mm", _S_MANDER1988B, "Fig. 1 table", _D + f"longitudinal bar diameter, unit {_u} (D and DH deformed)", "W07")
    _add(f"mander1988b.fig1.unit{_u}.spiral_bar_diameter", _sd, "mm", _S_MANDER1988B, "Fig. 1 table", _D + f"round spiral bar diameter, unit {_u}", "W07")
    _add(f"mander1988b.fig1.unit{_u}.spiral_pitch", _sp, "mm", _S_MANDER1988B, "Fig. 1 table", _D + f"spiral pitch s (central region), unit {_u}", "W07")
# Fig. 9 (walls): 16 longitudinal bars D12 (or D16) or 10-D12, hoop bar and pitch per wall (reinforced walls only)
for _w, _n, _d, _hd, _hp in ((1, 16, 12, 6, 25), (2, 16, 12, 6, 25), (3, 16, 12, 6, 50), (4, 16, 12, 6, 25), (5, 16, 12, 6, 72), (6, 16, 12, 10, 42),
                             (9, 16, 12, 6, 25), (10, 16, 16, 6, 25), (11, 16, 16, 6, 50), (12, 16, 16, 10, 42), (13, 10, 12, 10, 30), (14, 10, 12, 6, 30)):
    _add(f"mander1988b.fig9.wall{_w}.n_long_bars", _n, "1", _S_MANDER1988B, "Fig. 9 table", _D + f"number of longitudinal bars, wall {_w}", "W07")
    _add(f"mander1988b.fig9.wall{_w}.long_bar_diameter", _d, "mm", _S_MANDER1988B, "Fig. 9 table", _D + f"longitudinal bar diameter, wall {_w}", "W07")
    _add(f"mander1988b.fig9.wall{_w}.hoop_bar_diameter", _hd, "mm", _S_MANDER1988B, "Fig. 9 table", _D + f"round hoop bar diameter (R6 or R10), wall {_w}", "W07")
    _add(f"mander1988b.fig9.wall{_w}.hoop_pitch", _hp, "mm", _S_MANDER1988B, "Fig. 9 table", _D + f"hoop-set spacing s (central region), wall {_w}", "W07")


# ------------------------------------------------------------------ Chang and Mander 1994 NCEER-94-0006 (L060; OCR of the scanned report)
_S_CHANG1994 = "L060"
_add("chang_mander1994.unconfined.Ec_coeff_mpa", 8200.0, "1", _S_CHANG1994, "Eq. 3-43", "initial modulus Ec = 8200 f'c^0.375 (MPa)", "W07")
_add("chang_mander1994.unconfined.Ec_exponent", 0.375, "1", _S_CHANG1994, "Eq. 3-42, 3-43", "exponent of f'c in the modulus equations", "W07")
_add("chang_mander1994.unconfined.E045_coeff_mpa", 7200.0, "1", _S_CHANG1994, "Eq. 3-42", "secant modulus to 0.45 f'c: E045 = 7200 f'c^0.375 (MPa)", "W07")
_add("chang_mander1994.unconfined.initial_over_secant", 1.15, "1", _S_CHANG1994, "Sec. 3.3", "initial modulus found 10 to 18 percent (mean 15 percent) above the 0.45 f'c secant modulus", "W07")
_add("chang_mander1994.unconfined.eps_c.psi_divisor", 4000.0, "1", _S_CHANG1994, "Eq. 3-44", "eps_c = (f'c in psi)^(1/4) / 4000", "W07")
_add("chang_mander1994.unconfined.r.psi_divisor", 750.0, "1", _S_CHANG1994, "Eq. 3-45", "r = f'c/750 - 1.9 (psi)", "W07")
_add("chang_mander1994.unconfined.r.offset", 1.9, "1", _S_CHANG1994, "Eq. 3-45", "offset in r", "W07")
_add("chang_mander1994.unconfined.r.mpa_divisor", 5.2, "1", _S_CHANG1994, "Eq. 3-45", "r = f'c/5.2 - 1.9 (MPa)", "W07")
_add("chang_mander1994.tension.ft_carreira_chu_mpa", 0.5, "1", _S_CHANG1994, "Eq. 3-84", "ft = 0.5 sqrt(f'c) MPa (6 sqrt(f'c) psi)", "W07")
_add("chang_mander1994.tension.ft_collins_mitchell_mpa", 0.33, "1", _S_CHANG1994, "Eq. 3-85", "ft = 0.33 sqrt(f'c) MPa, softened-truss analysis", "W07")
_add("chang_mander1994.tension.ft_aci209_g1", 0.3333333333333333, "1", _S_CHANG1994, "Eq. 3-83", "ACI 209R-82 factor g1 (conservative)", "W07")
_add("chang_mander1994.tension.tamai_exponent", 0.4, "1", _S_CHANG1994, "Eq. 3-87", "descending tension branch exponent (Hsu 1993, Tamai et al. 1988)", "W07")
_add("chang_mander1994.softening.model_B.k_coeff", 0.27, "1", _S_CHANG1994, "Eq. 3-89, Sec. 3.6", "Kc = 0.27 (eps1/eps0 - 0.37), Vecchio and Collins 1993 Model B, adopted", "W07")
_add("chang_mander1994.softening.model_B.k_offset", 0.37, "1", _S_CHANG1994, "Eq. 3-89", "offset in Kc", "W07")
_add("chang_mander1994.confinement.richart_k1", 4.1, "1", _S_CHANG1994, "Eq. 3-75", "Richart et al. 1929 average k1", "W07")
_add("chang_mander1994.confinement.balmer_coeff", 9.175, "1", _S_CHANG1994, "Eq. 3-47", "Balmer: f'cc = f'c (1 + 9.175 fl/f'c)^0.73", "W07")
_add("chang_mander1994.confinement.balmer_exponent", 0.73, "1", _S_CHANG1994, "Eq. 3-47", "Balmer exponent", "W07")
_add("chang_mander1994.confinement.hobbs_pomeroy_coeff", 3.7, "1", _S_CHANG1994, "Eq. 3-78", "k1 = 3.7 x^-0.14", "W07")
_add("chang_mander1994.confinement.hobbs_pomeroy_exponent", -0.14, "1", _S_CHANG1994, "Eq. 3-78", "exponent", "W07")
_add("chang_mander1994.confinement.saatcioglu_razvi_coeff", 6.7, "1", _S_CHANG1994, "Eq. 3-79", "k1 = 6.7 fl^-0.17 (fl in MPa)", "W07")
_add("chang_mander1994.confinement.saatcioglu_razvi_exponent", -0.17, "1", _S_CHANG1994, "Eq. 3-79", "exponent", "W07")
_add("chang_mander1994.confinement.mander_K_const", -1.254, "1", _S_CHANG1994, "Eq. 3-73", "symmetric triaxial K = -1.254 + 2.254 sqrt(1 + 7.94 x) - 2 x", "W07")
_add("chang_mander1994.confinement.mander_K_a", 2.254, "1", _S_CHANG1994, "Eq. 3-73", "coefficient of the root", "W07")
_add("chang_mander1994.confinement.mander_K_b", 7.94, "1", _S_CHANG1994, "Eq. 3-73", "coefficient inside the root", "W07")
_add("chang_mander1994.confinement.mander_K_c", 2.0, "1", _S_CHANG1994, "Eq. 3-73", "linear coefficient", "W07")
_add("chang_mander1994.confinement.k2_over_k1", 5.0, "1", _S_CHANG1994, "Eq. 3-81b", "eps_cc = eps_co (1 + k2 x), k2 = 5 k1 (Richart et al.)", "W07")
_add("chang_mander1994.confinement.zahn_k2_over_k1_min", 1.7, "1", _S_CHANG1994, "Sec. 3.4.4", "k2/k1 range for high-strength transverse steel (Zahn et al. 1990), lower", "W07")
_add("chang_mander1994.confinement.zahn_k2_over_k1_max", 5.0, "1", _S_CHANG1994, "Sec. 3.4.4", "upper", "W07")
_add("chang_mander1994.confinement.zahn_k2_over_k1_used", 3.0, "1", _S_CHANG1994, "Sec. 3.4.4", "average value used", "W07")
_add("chang_mander1994.confinement.descending_strain_factor", 3.0, "1", _S_CHANG1994, "Eq. 3-82a", "eps_f = 3 eps'_co, strain at which the unconfined stress drop is taken", "W07")
_add("chang_mander1994.failure_modes.low_axial_ratio", 0.15, "1", _S_CHANG1994, "Sec. 5.2", "P/(f'c Ag) below which low-cycle fatigue of longitudinal bars governs", "W07")
_add("chang_mander1994.failure_modes.high_axial_ratio", 0.2, "1", _S_CHANG1994, "Sec. 5.2", "P/(f'c Ag) above which hoop fracture governs in confined columns", "W07")
_add("chang_mander1994.failure_modes.buckling_s_over_db", 6.0, "1", _S_CHANG1994, "Sec. 5.2", "hoop spacing above which bar buckling and crushing govern", "W07")
_add("chang_mander1994.steel.damage.coffin_c_conservative", -0.5, "1", _S_CHANG1994, "Eq. 2-93 text (Mander et al. 1992)", "fatigue ductility exponent c taken as -0.5 for bars and threadbars", "W07")
_add("chang_mander1994.steel.damage.eps_ae_over_std_strain_domain", 1.7320508075688772, "1", _S_CHANG1994, "Eq. 2-94", "eps_ae = sqrt(3) eps_STD in the stress-strain domain (all points); printed as sqrt(3)", "W07")
_add("chang_mander1994.steel.damage.eps_ae_over_std_time_domain", 1.4142135623730951, "1", _S_CHANG1994, "Eq. 2-100", "eps_ae = sqrt(2) eps_STD in the strain-time domain (harmonic history); printed as sqrt(2)", "W07")
_add("chang_mander1994.steel.damage.A_reinforcing_ksi", 1.22, "1", _S_CHANG1994, "Table after Eq. 2-103", "A of Wt = A eps_ae^B for reinforcing bars; printed in ksi, kept as printed number", "W07")
_add("chang_mander1994.steel.damage.B_reinforcing", -1.06, "1", _S_CHANG1994, "Table after Eq. 2-103", "B for reinforcing bars", "W07")
_add("chang_mander1994.steel.damage.A_prestressing_ksi", 1.09, "1", _S_CHANG1994, "Table after Eq. 2-103", "A for high-strength prestressing bars; printed in ksi, kept as printed number", "W07")
_add("chang_mander1994.steel.damage.B_prestressing", -1.4, "1", _S_CHANG1994, "Table after Eq. 2-103", "B for high-strength prestressing bars", "W07")
_add("chang_mander1994.steel.damage.A_eq_divisor", 13400.0, "1", _S_CHANG1994, "Eq. 2-104", "A = Es/13400 eps_y^0.15 (Es in ksi)", "W07")
_add("chang_mander1994.steel.damage.A_eq_exponent", 0.15, "1", _S_CHANG1994, "Eq. 2-104", "exponent of eps_y in A", "W07")
_add("chang_mander1994.steel.damage.B_eq_coeff", -5.7, "1", _S_CHANG1994, "Eq. 2-105", "B = -5.7 eps_y^0.25", "W07")
_add("chang_mander1994.steel.damage.B_eq_exponent", 0.25, "1", _S_CHANG1994, "Eq. 2-105", "exponent of eps_y in B", "W07")
_add("chang_mander1994.steel.damage.Fr_R", 3.27, "1", _S_CHANG1994, "Sec. 2.7 text", "R of Fr = 0.5[1 - u/(1+|u|^R)^(1/R)], fitted between u = 0 and 3", "W07")
_add("chang_mander1994.steel.damage.Fr_half", 0.5, "1", _S_CHANG1994, "Eq. 2-106", "leading factor of Fr", "W07")
_add("chang_mander1994.steel.damage.u_factor", 2.0, "1", _S_CHANG1994, "Eq. 2-106b", "u = 2 (Di - Dm)/sigma", "W07")
_add("chang_mander1994.steel.damage.Dm_tension", 1.0, "1", _S_CHANG1994, "Eq. 2-107", "Dm = 1 + sigma/2 in tension", "W07")
_add("chang_mander1994.steel.damage.Dm_compression", 1.2, "1", _S_CHANG1994, "Eq. 2-108", "Dm = 1.2 + sigma/2 in compression", "W07")
_add("chang_mander1994.steel.damage.sigma_single_bar", 0.2, "1", _S_CHANG1994, "Eq. 2-109", "scatter sigma for a single bar", "W07")
_add("chang_mander1994.steel.damage.sigma_multiple_bars", 0.4, "1", _S_CHANG1994, "Eq. 2-110", "scatter sigma for multiple bars", "W07")
_add("chang_mander1994.steel.strain_rate.fy_ratio_const", 1.46, "1", _S_CHANG1994, "Eq. 2-111", "f'y/fy = (1.46 - 0.451e-6 fy) + (0.0927 - 0.920e-6 fy) log10|rate| (Soroushian-Choi)", "W07")
_add("chang_mander1994.steel.strain_rate.fy_ratio_fy_coeff", 4.51e-07, "1", _S_CHANG1994, "Eq. 2-111", "fy coefficient of the constant term; fy unit not confirmed on the page", "W07")
_add("chang_mander1994.steel.strain_rate.log_coeff", 0.0927, "1", _S_CHANG1994, "Eq. 2-111", "constant of the log10 term", "W07")
_add("chang_mander1994.steel.strain_rate.log_fy_coeff", 9.2e-07, "1", _S_CHANG1994, "Eq. 2-111", "fy coefficient of the log10 term; fy unit not confirmed on the page", "W07")
_add("chang_mander1994.steel.strain_rate.Ds_coeff", 0.966, "1", _S_CHANG1994, "Eq. 2-112", "Ds = 0.966 (1 + |rate/5000|^(1/6))", "W07")
_add("chang_mander1994.steel.strain_rate.Ds_rate_ref", 5000.0, "1", _S_CHANG1994, "Eq. 2-112", "reference strain rate (1/s) of Ds", "W07")
_add("chang_mander1994.steel.strain_rate.Ds_exponent", 0.16666666666666666, "1", _S_CHANG1994, "Eq. 2-112", "exponent of Ds; printed 1/6", "W07")
_add("chang_mander1994.concrete.dynamic.rate_scale_coeff", 0.035, "1", _S_CHANG1994, "Eq. 3-90", "rate scale 0.035 f'c^2 (f'c in MPa)", "W07")
_add("chang_mander1994.concrete.dynamic.rate_quasistatic", 1e-05, "1", _S_CHANG1994, "Eq. 3-90", "quasi-static strain rate 0.00001 per second", "W07")
_add("chang_mander1994.concrete.dynamic.exponent", 0.16666666666666666, "1", _S_CHANG1994, "Eq. 3-90", "exponent 1/6 of the strength magnification factor", "W07")
_add("chang_mander1994.concrete.cyclic.comp.sec_offset", 0.57, "1", _S_CHANG1994, "Eq. 3-150", "Esec = Ec (|fun/(Ec ecc)|+0.57)/(|eun/ecc|+0.57)", "W07")
_add("chang_mander1994.concrete.cyclic.comp.Epl_coeff", 0.1, "1", _S_CHANG1994, "Eq. 3-151", "Epl = 0.1 Ec exp(-2|eun/ecc|)", "W07")
_add("chang_mander1994.concrete.cyclic.comp.Epl_exp", -2.0, "1", _S_CHANG1994, "Eq. 3-151", "exponent coefficient of Epl", "W07")
_add("chang_mander1994.concrete.cyclic.comp.df_coeff", 0.09, "1", _S_CHANG1994, "Eq. 3-152", "df = 0.09 fun sqrt|eun/ecc|", "W07")
_add("chang_mander1994.concrete.cyclic.comp.de_den_const", 1.15, "1", _S_CHANG1994, "Eq. 3-153", "de = eun/(1.15 + 2.75|eun/ecc|)", "W07")
_add("chang_mander1994.concrete.cyclic.comp.de_den_slope", 2.75, "1", _S_CHANG1994, "Eq. 3-153", "slope term of the de denominator", "W07")
_add("chang_mander1994.concrete.cyclic.tens.sec_offset", 0.67, "1", _S_CHANG1994, "Eq. 3-160", "tension Esec offset", "W07")
_add("chang_mander1994.concrete.cyclic.tens.Epl_exponent", 1.1, "1", _S_CHANG1994, "Eq. 3-161", "Epl = Ec/(|(eun-eo)/et|^1.1 + 1)", "W07")
_add("chang_mander1994.concrete.cyclic.tens.df_coeff", 0.15, "1", _S_CHANG1994, "Eq. 3-162", "df+ = 0.15 fun+", "W07")
_add("chang_mander1994.concrete.cyclic.tens.de_coeff", 0.22, "1", _S_CHANG1994, "Eq. 3-163", "de+ = 0.22 eun+", "W07")
_add("chang_mander1994.shear.G_over_Ec", 0.4, "1", _S_CHANG1994, "Eq. 4-116 text", "G = 0.4 Ec (Poisson 0.25)", "W07")
_add("chang_mander1994.shear.form_factor_rectangular", 1.2, "1", _S_CHANG1994, "Eq. 4-116 text", "form factor f for rectangular sections", "W07")
_add("chang_mander1994.shear.form_factor_T_I_hollow", 1.0, "1", _S_CHANG1994, "Eq. 4-116 text", "form factor f for T, I and hollow sections", "W07")
_add("chang_mander1994.shear.yield_penetration_coeff_in", 6.35, "1", _S_CHANG1994, "Eq. 4-112", "Lpy = 6.35 sqrt(db) with db in inches", "W07")
_add("chang_mander1994.shear.yield_penetration_coeff_mm", 32.0, "1", _S_CHANG1994, "Eq. 4-112", "Lpy = 32 sqrt(db) with db in mm", "W07")
_add("chang_mander1994.steel.mp.R_cap", 25.0, "1", _S_CHANG1994, "Sec. 2.3 text", "R limited to about 25 for computational tractability", "W07")
_add("chang_mander1994.steel.mp.R_margin", 0.01, "1", _S_CHANG1994, "Sec. 2.3.1 step 4", "R = Rmin + 0.01 when R <= Rmin", "W07")
_add("chang_mander1994.steel.env.sharp_exponent", 10.0, "1", _S_CHANG1994, "Eq. 2-45a", "elastic-plateau blend exponent 10 in the envelope", "W07")
_add("chang_mander1994.steel.env.sharp_power", 0.1, "1", _S_CHANG1994, "Eq. 2-45a", "outer power 0.1 of the elastic-plateau blend in the stress", "W07")
_add("chang_mander1994.steel.env.sharp_power_tangent", 1.1, "1", _S_CHANG1994, "Eq. 2-45b", "outer power 1.1 of the elastic-plateau blend in the tangent", "W07")
_add("chang_mander1994.steel.rev.E0_unload_coeff", 3.0, "1", _S_CHANG1994, "Eq. 2-63", "E0- = (1 - 3 de_a) Es", "W07")
_add("chang_mander1994.steel.rev.E0_load_coeff", 1.0, "1", _S_CHANG1994, "Eq. 2-64", "E0+ = (1 - de_a) Es", "W07")
_add("chang_mander1994.steel.rev.R_unload_coeff", 16.0, "1", _S_CHANG1994, "Eq. 2-65", "R- = 16 (fy/Es)^(1/3) (1 - 10 de_a)", "W07")
_add("chang_mander1994.steel.rev.R_unload_slope", 10.0, "1", _S_CHANG1994, "Eq. 2-65", "slope term of R-", "W07")
_add("chang_mander1994.steel.rev.R_load_coeff", 20.0, "1", _S_CHANG1994, "Eq. 2-66", "R+ = 20 (fy/Es)^(1/3) (1 - 20 de_a)", "W07")
_add("chang_mander1994.steel.rev.R_load_slope", 20.0, "1", _S_CHANG1994, "Eq. 2-66", "slope term of R+", "W07")
_add("chang_mander1994.steel.rev.R_exponent", 0.3333333333333333, "1", _S_CHANG1994, "Eq. 2-65, 2-66", "exponent of fy/Es in R", "W07")
_add("chang_mander1994.steel.rev.krev_divisor", 5000.0, "1", _S_CHANG1994, "Eq. 2-57, 2-61", "k_rev = exp(-emax/(5000 ey^2))", "W07")
_add("chang_mander1994.steel.rev.return_yield_divisor", 1.2, "1", _S_CHANG1994, "Eq. 2-72a, 2-75a", "de_re = e_a3 - e_a5 - fy/(1.2 Es)", "W07")
_add("chang_mander1994.steel.rev.return_yield_upper", 3.0, "1", _S_CHANG1994, "Eq. 2-72b, 2-75b", "de_re limited to fy/(3 Es)", "W07")
_add("chang_mander1994.steel.deg.m_coeff", 20.0, "1", _S_CHANG1994, "Eq. 2-85", "m_i = 1 + exp[-20 (1 - s_i)]", "W07")
_add("chang_mander1994.steel.deg.eps_p_factor", 19.5, "1", _S_CHANG1994, "Eq. 2-81", "k_i = 1 - m_i (fy/Es)^(1/3) |19.5 ep|^2.5", "W07")
_add("chang_mander1994.steel.deg.eps_p_exponent", 2.5, "1", _S_CHANG1994, "Eq. 2-81", "exponent of |19.5 ep|", "W07")
_add("chang_mander1994.steel.deg.fy_exponent", 0.3333333333333333, "1", _S_CHANG1994, "Eq. 2-81", "exponent of fy/Es in k_i", "W07")

# ---- L060 partial re-read additions (2026-12-04; not a page-by-page read, see MASTER_LITERATURE_INDEX L060): Sec. 3.2 review, Sec. 3.4 confinement, Sec. 3.5-3.6, Sec. 3.8.2, Sec. 3.11, Sec. 4.5 -------------
# Provenance classes: DP = DIRECT_PUBLISHED (number printed in L060, for equations of other authors reproduced there), DD = DERIVED_FROM_PUBLISHED,
# X = DOCUMENTED_DISCREPANCY (paper-internal inconsistency recorded, not resolved). Comparison data only; nothing is applied to the building model.
_DP = "DIRECT_PUBLISHED: "
_L060_ROWS = (
    # key, printed, unit, locator, meaning
    ("review.Ec.aci1956_slope", 1000.0, "1", "Eq. 3-18", "Ec = 1000 f'c (psi, ACI before 1963; same coefficient in MPa)"),
    ("review.Ec.aci_asce323_const", 12400.0, "MPa", "Eq. 3-19", "Ec = 12400 + 500 f'c MPa (ACI-ASCE 323)"),
    ("review.Ec.aci_asce323_slope", 500.0, "1", "Eq. 3-19", "slope of the ACI-ASCE 323 form"),
    ("review.Ec.jensen_num", 41000.0, "MPa", "Eq. 3-20", "Ec = 41000/(1 + 14/f'c) MPa (Jensen 1943)"),
    ("review.Ec.jensen_fc_ref", 14.0, "MPa", "Eq. 3-20", "f'c reference in the Jensen denominator"),
    ("review.Ec.lyse_const", 12400.0, "MPa", "Eq. 3-21", "Ec = 12400 + 460 f'c MPa (Lyse)"),
    ("review.Ec.lyse_slope", 460.0, "1", "Eq. 3-21", "slope of the Lyse form"),
    ("review.Ec.pauw_w_coeff", 33.0, "1", "Eq. 3-22", "Ec = 33 w^1.5 sqrt(f'c), psi and pcf (Pauw 1960, ACI since 1963)"),
    ("review.Ec.pauw_w_exp", 1.5, "1", "Eq. 3-22", "unit-weight exponent"),
    ("review.Ec.aci_sqrt", 4700.0, "1", "Eq. 3-23", "Ec = 4700 sqrt(f'c) MPa (ACI, w = 145 pcf)"),
    ("review.Ec.reference_unit_weight_pcf", 145.0, "1", "Eq. 3-23 text", "unit weight 145 lb/ft3 assumed by the ACI for normal weight concrete"),
    ("review.Ec.pauw2_coeff", 13.82, "1", "Eq. 3-24", "Ec = 13.82 w^1.79 f'c^0.44 (psi, pcf)"),
    ("review.Ec.pauw2_w_exp", 1.79, "1", "Eq. 3-24", "unit-weight exponent"),
    ("review.Ec.pauw2_f_exp", 0.44, "1", "Eq. 3-24", "strength exponent"),
    ("review.Ec.pauw3_coeff", 158.1, "1", "Eq. 3-25", "Ec = 158.1 w^1.51 f'c^0.30 (psi, pcf; f'c above 2000 psi)"),
    ("review.Ec.pauw3_w_exp", 1.51, "1", "Eq. 3-25", "unit-weight exponent"),
    ("review.Ec.pauw3_f_exp", 0.30, "1", "Eq. 3-25", "strength exponent"),
    ("review.Ec.saenz_num", 8300.0, "1", "Eq. 3-26", "Ec = 8300 sqrt(f'c)/(1 + 0.072 sqrt(f'c)) MPa (Saenz 1964)"),
    ("review.Ec.saenz_den", 0.072, "1", "Eq. 3-26", "denominator coefficient"),
    ("review.Ec.carrasquillo_sqrt", 3300.0, "1", "Eq. 3-27", "Ec = 3300 sqrt(f'c) + 6900 MPa (Carrasquillo et al. 1981)"),
    ("review.Ec.carrasquillo_const", 6900.0, "MPa", "Eq. 3-27", "constant term"),
    ("review.Ec.klink_coeff", 14.6, "1", "Eq. 3-28", "Ec = 14.6 w^1.75 sqrt(f'c) (psi, pcf; Klink 1985)"),
    ("review.Ec.klink_w_exp", 1.75, "1", "Eq. 3-28", "unit-weight exponent"),
    ("review.Ec.klink_w_coeff", 98.55, "1", "Eq. 3-41", "w = 98.55 f'c^0.0489 (pcf, f'c psi) from Klink data"),
    ("review.Ec.klink_w_f_exp", 0.0489, "1", "Eq. 3-41", "exponent of f'c in w"),
    ("review.eps.park_paulay_constant", 0.002, "1", "Sec. 3.2.3", "constant strain at peak stress often taken for unconfined concrete"),
    ("review.eps.saenz_a_psi", 31.5, "1", "Eq. 3-29 psi", "eps'c = (31.5 - f'c^0.25) f'c^0.25 1e-5, f'c in psi (Saenz); the MPa form printed beside it is inconsistent (see discrepancy key)"),
    ("review.eps.saenz_scale", 1e-5, "1", "Eq. 3-29", "scale factor"),
    ("review.eps.ros_const", 0.000546, "1", "Eq. 3-30", "eps'c = 0.000546 + 3.71e-5 f'c (MPa) (Ros)"),
    ("review.eps.ros_slope_mpa", 3.71e-5, "1", "Eq. 3-30", "slope in MPa form (2.56e-7 per psi)"),
    ("review.eps.brandtzaeg_const", 4690.0, "MPa", "Eq. 3-31", "eps'c = f'c/(4690 + 260 f'c) MPa (Brandtzaeg)"),
    ("review.eps.brandtzaeg_slope", 260.0, "1", "Eq. 3-31", "slope"),
    ("review.eps.jager_mpa", 4.5e-4, "1", "Eq. 3-32", "eps'c = 4.5e-4 sqrt(f'c) MPa (Jager)"),
    ("review.eps.hungarian_const", 5450.0, "MPa", "Eq. 3-33", "eps'c = f'c/(5450 + 395 f'c) MPa (Hungarian Code)"),
    ("review.eps.hungarian_slope", 395.0, "1", "Eq. 3-33", "slope"),
    ("review.eps.carreira_chu_const", 1.68e-3, "1", "Eq. 3-34", "eps'c = (168 + 0.708 f'c) 1e-5 MPa (Carreira and Chu); printed 168e-5"),
    ("review.eps.carreira_chu_slope", 7.08e-6, "1", "Eq. 3-34", "printed 0.708e-5 per MPa"),
    ("review.eps.sulayfani_coeff", 8.5e-4, "1", "Eq. 3-35", "eps'c = 8.5e-4 f'c^0.246 MPa (Sulayfani and Lamirault)"),
    ("review.eps.sulayfani_exp", 0.246, "1", "Eq. 3-35", "exponent"),
    ("review.descending.kent_park_const", 0.02, "1", "Eq. 3-36a MPa", "eps_f = (0.02 + 0.002 f'c)/(f'c - 6.9) MPa (Kent and Park 1971)"),
    ("review.descending.kent_park_slope", 0.002, "1", "Eq. 3-36a", "slope"),
    ("review.descending.kent_park_den", 6.9, "MPa", "Eq. 3-36a", "subtracted strength"),
    ("review.descending.kent_park_stress_ratio", 0.5, "1", "Eq. 3-36b", "f_f = 0.5 f'c"),
    ("review.descending.sulayfani_eps_const", 1.68, "1", "Eq. 3-37a", "eps_f = (1.68 - f'c/125) eps'c, f'c in MPa (18100 in psi)"),
    ("review.descending.sulayfani_den", 125.0, "MPa", "Eq. 3-37a", "strength divisor"),
    ("review.descending.sulayfani_stress_ratio", 0.85, "1", "Eq. 3-37b", "f_f = 0.85 f'c"),
    ("review.descending.muguruma_eps", 0.004, "1", "Eq. 3-38a", "linear descending branch ends at eps = 0.004 (Muguruma et al. 1991)"),
    ("review.descending.sakai_eps", 0.005, "1", "Eq. 3-39a", "linear descending branch through eps = 0.005 (Sakai et al. 1991)"),
    ("review.descending.sakai_coeff", 1.4, "1", "Eq. 3-39b MPa", "f_f = 1.4 f'c^0.83 MPa (3.3 in psi)"),
    ("review.descending.sakai_exp", 0.83, "1", "Eq. 3-39b", "exponent"),
    ("review.descending.collins_mitchell_r_const", 0.8, "1", "Eq. 3-40b", "r = 0.8 + f'c/17 MPa (2500 in psi)"),
    ("review.descending.collins_mitchell_r_den", 17.0, "MPa", "Eq. 3-40b", "strength divisor of r"),
    ("review.descending.collins_mitchell_k_const", 0.67, "1", "Eq. 3-40c", "k = 0.67 + f'c/62 MPa (9000 in psi), applied after the peak, k = 1 before"),
    ("review.descending.collins_mitchell_k_den", 62.0, "MPa", "Eq. 3-40c", "strength divisor of k"),
    ("review.forms.kabaila_a1", 2.0, "1", "Eq. 3-6", "y = 2.0 x - 1.189 x^2 + 0.1763 x^3 + 0.0027 x^4 (Kabaila 1964)"),
    ("review.forms.kabaila_a2", 1.189, "1", "Eq. 3-6", "x^2 coefficient (magnitude)"),
    ("review.forms.kabaila_a3", 0.1763, "1", "Eq. 3-6", "x^3 coefficient"),
    ("review.forms.kabaila_a4", 0.0027, "1", "Eq. 3-6", "x^4 coefficient"),
    ("review.forms.kabaila_peak_x", 1.1333, "1", "Sec. 3.2.1 text", "printed abscissa of the Kabaila peak (not 1)"),
    ("review.forms.young_n_limit", 2.4, "1", "Sec. 3.2.1 text", "Eq. 3-2 unusable above about n = 2.4 (local minimum)"),
    ("review.forms.mirza_hsu_a", 0.2, "1", "Eq. 3-13a", "y = sin(pi x/2) + 0.2 x (x - 1)(e^(1-x) - 1), 0 <= x <= 1"),
    ("review.forms.mirza_hsu_b0", 0.226, "1", "Eq. 3-13b", "1 < x <= 3.4: y = 0.226 + 2.157 x - 1.91 x^2 + 0.596 x^3 - 0.064 x^4"),
    ("review.forms.mirza_hsu_b1", 2.157, "1", "Eq. 3-13b", "x coefficient"),
    ("review.forms.mirza_hsu_b2", 1.91, "1", "Eq. 3-13b", "x^2 coefficient (magnitude)"),
    ("review.forms.mirza_hsu_b3", 0.596, "1", "Eq. 3-13b", "x^3 coefficient"),
    ("review.forms.mirza_hsu_b4", 0.064, "1", "Eq. 3-13b", "x^4 coefficient (magnitude)"),
    ("review.forms.mirza_hsu_x_end", 3.4, "1", "Eq. 3-13b", "upper end of the descending polynomial"),
    ("review.forms.fafitis_shah_exp", 1.15, "1", "Eq. 3-15b", "y = exp(-a (x - 1)^1.15), x > 1 (Fafitis and Shah 1985)"),
    ("confinement.review.iyengar_k1", 4.6, "1", "Sec. 3.4.1 after Eq. 3-51", "k1 found by Iyengar, Desayi and Reddy (1970)"),
    ("confinement.review.iyengar_k2_over_k1_spiral", 10.0, "1", "Sec. 3.4.1 after Eq. 3-51", "k2 = 10 k1 for spiral hoops"),
    ("confinement.review.iyengar_k2_over_k1_ties", 8.8, "1", "Sec. 3.4.1 after Eq. 3-51", "k2 = 8.8 k1 for rectilinear ties"),
    ("confinement.review.iyengar_stirrup_factor", 0.174, "1", "Eq. 3-51", "fl = 0.174 (2 Ash fyh / a)(1/s - 1/s')"),
    ("confinement.review.balmer_k1_min", 4.5, "1", "Sec. 3.4.1", "Balmer (1949) lower bound of k1"),
    ("confinement.review.balmer_k1_max", 7.0, "1", "Sec. 3.4.1", "Balmer (1949) upper bound of k1"),
    ("confinement.review.blume_factor", 0.5, "1", "Eq. 3-48", "fl = 0.5 (2 Ash fsh / (a s)) (Blume, Newmark and Corning 1961)"),
    ("confinement.review.soliman_yu_a", 0.05, "1", "Eq. 3-49a", "f'cc = f'c (1 + 0.05 q'')"),
    ("confinement.review.soliman_yu_b", 1.4, "1", "Eq. 3-49b", "q'' = (1.4 Acore/Agross - 0.45) Ash (s - s')/(Ash s + 0.0028 B s)"),
    ("confinement.review.soliman_yu_c", 0.45, "1", "Eq. 3-49b", "offset"),
    ("confinement.review.soliman_yu_d", 0.0028, "1", "Eq. 3-49b", "coefficient of B s"),
    ("confinement.review.park_k1", 1.0, "1", "Sec. 3.4.1 after Eq. 3-51", "Park, Priestley and Gill k1 = k2 = 1 with fl = rho_s fyh (Eq. 3-52)"),
    ("confinement.review.leslie_park_N", 107.0, "1", "Eq. 3-53", "Z = (N/f'cc)(f'c/(rho_s fy))^1.13, N = 107 for MPa (15500 psi)"),
    ("confinement.review.leslie_park_exp", 1.13, "1", "Eq. 3-53", "exponent"),
    ("confinement.review.leslie_park_floor", 0.2, "1", "Sec. 3.4.1 text", "residual stress ratio 0.2 f'c sustained"),
    ("confinement.review.vallenas_e0", 0.0024, "1", "Eq. 3-54a", "eps'cc = 0.0024 + 0.0005 (1 - 0.734 s/h'') rho'' fyh/sqrt(f'c)"),
    ("confinement.review.vallenas_e1", 0.0005, "1", "Eq. 3-54a", "coefficient"),
    ("confinement.review.vallenas_e2", 0.734, "1", "Eq. 3-54a", "s/h'' coefficient"),
    ("confinement.review.vallenas_f0", 0.0091, "1", "Eq. 3-54b", "f'cc/f'c - 1 = 0.0091 (1 - 0.245 s/h'')(rho'' + (d''/D) rho) fyh/sqrt(f'c)"),
    ("confinement.review.vallenas_f1", 0.245, "1", "Eq. 3-54b", "s/h'' coefficient"),
    ("confinement.review.sheikh_uzumeri_a", 2.73, "1", "Eq. 3-56", "f'cc/f'c = 1 + (2.73 B^2/Pocc)[(1 - n C^2/(5.5 B^2))(1 - s/(2B))^2] sqrt(rho_s f's)"),
    ("confinement.review.sheikh_uzumeri_b", 5.5, "1", "Eq. 3-56", "divisor of the bar-spacing term"),
    ("confinement.review.pocc_factor", 0.85, "1", "Eq. 3-56 text", "Pocc = 0.85 f'c (B^2 - As)"),
    ("confinement.review.ahmad_shah_dcc_factor", 1.25, "1", "Eq. 3-57a", "fl = (rho_s fyh/2)(1 - sqrt(s/(1.25 dcc)))"),
    ("confinement.review.ahmad_shah_k1_coeff", 6.61, "1", "Eq. 3-57c", "k1 = 6.61 fl^0.04/sqrt(f'c)"),
    ("confinement.review.ahmad_shah_k1_exp", 0.04, "1", "Eq. 3-57c", "fl exponent of k1"),
    ("confinement.review.ahmad_shah_k2_coeff", 0.047, "1", "Eq. 3-57d", "k2 = 0.047 fl^0.19/(f'c)^1.2"),
    ("confinement.review.ahmad_shah_k2_exp", 0.19, "1", "Eq. 3-57d", "fl exponent of k2"),
    ("confinement.review.ahmad_shah_k2_fc_exp", 1.2, "1", "Eq. 3-57d", "f'c exponent of k2"),
    ("confinement.review.shah_fafitis_a", 1.15, "1", "Eq. 3-58a", "f'cc = f'c + (1.15 + 3048/f'c) fr"),
    ("confinement.review.shah_fafitis_b", 3048.0, "psi", "Eq. 3-58a", "numerator 3048 has the unit of f'c; psi assumed because the printed value only gives a dimensionless ratio in psi (not stated on the page)"),
    ("confinement.review.shah_fafitis_d", 1.25, "1", "Eq. 3-58b", "fr = (2 Ash fyh/d)(1/s - 1/(1.25 d))"),
    ("confinement.review.shah_fafitis_spacing_limit", 0.25, "1", "Sec. 3.4.1 text", "confinement said to vanish at s > 0.25 d (L060 notes full-size tests contradict this)"),
    ("confinement.effective_area.arching_exponent_hoops", 2.0, "1", "Eq. 3-61 text", "k = 2 for circular hoops"),
    ("confinement.effective_area.arching_exponent_spiral", 1.0, "1", "Eq. 3-61 text", "k = 1 for spirals (helix)"),
    ("confinement.effective_area.clear_spacing_factor", 0.5, "1", "Eqs. 3-61, 3-65, 3-66", "factor of s'/ds in (1 - 0.5 s'/ds)"),
    ("confinement.effective_area.rect_divisor", 6.0, "1", "Eq. 3-66", "Ae = (bc dc - sum (w'i)^2/6)(1 - 0.5 s'/bc)(1 - 0.5 s'/dc)"),
    ("confinement.surface.A0", 6.8886, "1", "Eq. 3-70d", "A = 6.8886 - (0.6069 + 17.275 r) exp(-4.989 r)"),
    ("confinement.surface.A1", 0.6069, "1", "Eq. 3-70d", "constant inside A"),
    ("confinement.surface.A2", 17.275, "1", "Eq. 3-70d", "r coefficient inside A"),
    ("confinement.surface.A3", 4.989, "1", "Eq. 3-70d", "exponent coefficient of A"),
    ("confinement.surface.B0", 4.5, "1", "Eq. 3-70e", "B = 4.5/((5/A)(0.9849 - 0.6306 exp(-3.8939 r)) - 0.1) - 5"),
    ("confinement.surface.B1", 5.0, "1", "Eq. 3-70e", "5 in 5/A and in the final subtraction"),
    ("confinement.surface.B2", 0.9849, "1", "Eq. 3-70e", "constant"),
    ("confinement.surface.B3", 0.6306, "1", "Eq. 3-70e", "exponential coefficient"),
    ("confinement.surface.B4", 3.8939, "1", "Eq. 3-70e", "exponent coefficient"),
    ("confinement.surface.B5", 0.1, "1", "Eq. 3-70e", "subtracted constant"),
    ("confinement.surface.K0", 0.1, "1", "Eq. 3-70a", "K = 1 + A x (0.1 + 0.9/(1 + B x))"),
    ("confinement.surface.K1", 0.9, "1", "Eq. 3-70a", "coefficient of the hyperbolic term"),
    ("confinement.saatcioglu_razvi_fit_coeff", 3.8, "1", "Eq. 3-80", "k1 = 3.8 x^-0.17 (fl in MPa, f'c about 30 MPa assumed)"),
    ("confinement.descending.drop_coeff", 0.8, "1", "Eq. 3-82c", "Dfcc = K Dfc (0.8/K^5 + 0.2)"),
    ("confinement.descending.drop_power", 5.0, "1", "Eq. 3-82c", "power of K"),
    ("confinement.descending.drop_const", 0.2, "1", "Eq. 3-82c", "constant"),
    ("tension.vecchio_collins.sqrt_coeff", 500.0, "1", "Eq. 3-86", "f = a1 a2 ft/(1 + sqrt(500 eps_t)) beyond cracking"),
    ("softening.model_1982.a", 0.87, "1", "Eq. 3-89a", "beta = 1/(0.87 - 0.27 eps1/eps2)"),
    ("softening.model_1982.b", 0.27, "1", "Eq. 3-89a", "coefficient"),
    ("softening.model_1986.a", 0.80, "1", "Eq. 3-89b", "beta = 1/(0.80 + 0.34 eps1/eps0)"),
    ("softening.model_1986.b", 0.34, "1", "Eq. 3-89b", "coefficient"),
    ("softening.model_A.kc_coeff", 0.35, "1", "Eq. 3-89c", "Kc = 0.35 (-eps1/eps2 - 0.28)^0.80 >= 1.0"),
    ("softening.model_A.kc_offset", 0.28, "1", "Eq. 3-89c", "offset"),
    ("softening.model_A.kc_power", 0.80, "1", "Eq. 3-89c", "power"),
    ("softening.model_A.kf_coeff", 0.1825, "1", "Eq. 3-89c", "Kf = 0.1825 sqrt(f'c) >= 1.0 (f'c in MPa)"),
    ("softening.mikame.a", 0.27, "1", "Eq. 3-89e", "beta = 1/(0.27 + 0.96 (eps1/eps0)^0.167)"),
    ("softening.mikame.b", 0.96, "1", "Eq. 3-89e", "coefficient"),
    ("softening.mikame.p", 0.167, "1", "Eq. 3-89e", "power"),
    ("softening.ueda.a", 0.8, "1", "Eq. 3-89f", "beta = 1/(0.8 + 0.6 (1000 eps1 + 0.2)^0.39)"),
    ("softening.ueda.b", 0.6, "1", "Eq. 3-89f", "coefficient"),
    ("softening.ueda.scale", 1000.0, "1", "Eq. 3-89f", "strain scale"),
    ("softening.ueda.offset", 0.2, "1", "Eq. 3-89f", "offset"),
    ("softening.ueda.p", 0.39, "1", "Eq. 3-89f", "power"),
    ("softening.belarbi_hsu.beta_sigma_num", 0.9, "1", "Eq. 3-89g", "beta_sigma = 0.9/sqrt(1 + K_sigma eps1)"),
    ("softening.belarbi_hsu.Ks_prop_45_90", 400.0, "1", "p. 3-39 list", "K_sigma, proportional loading, theta = 45 and 90 deg"),
    ("softening.belarbi_hsu.Ke_prop_90", 550.0, "1", "p. 3-39 list", "K_eps, proportional loading, theta = 90 deg"),
    ("softening.belarbi_hsu.Ke_prop_45", 160.0, "1", "p. 3-39 list", "K_eps, proportional loading, theta = 45 deg"),
    ("softening.belarbi_hsu.Ks_seq_90", 250.0, "1", "p. 3-39 list", "K_sigma, sequential loading, theta = 90 deg"),
    ("softening.belarbi_hsu.Ks_seq_45", 400.0, "1", "p. 3-39 list", "K_sigma, sequential loading, theta = 45 deg"),
    ("softening.belarbi_hsu.Ke_seq_90", 0.0, "1", "p. 3-39 list", "K_eps, sequential loading, theta = 90 deg"),
    ("softening.belarbi_hsu.Ke_seq_45", 160.0, "1", "p. 3-39 list", "K_eps, sequential loading, theta = 45 deg"),
    ("energy.Uco_coeff", 0.017, "1", "Eq. 3-203", "volumetric strain energy of plain unconfined concrete up to spalling, 0.017 sqrt(f'c) MJ/m3 (f'c MPa); psi form 0.205 sqrt(f'c)"),
    ("energy.Uco_coeff_psi", 0.205, "1", "Eq. 3-203", "psi form of the same coefficient"),
    ("energy.Usf_hoop", 110.0, "MJ/m3", "Eq. 3-205", "fracture strain energy of hoop steel, 110 MPa = 16 ksi, +-10 percent, independent of bar size (Mander et al. 1984)"),
    ("energy.Usf_hoop_ksi", 16.0, "1", "Eq. 3-205", "same energy printed in ksi"),
    ("energy.Usf_tolerance", 0.10, "1", "Eq. 3-205", "scatter of the hoop fracture energy"),
)
_AS = "ASSUMED: "
for _k, _p, _u, _loc, _m in _L060_ROWS:
    _cls = _AS if _k == "confinement.review.shah_fafitis_b" else _DP  # the unit of this numerator is not printed on the page
    _add("chang_mander1994." + _k, _p, _u, _S_CHANG1994, _loc, _cls + _m, "W07")
# Documented paper-internal discrepancies. Keys whose value is an equation number are LOCATORS (printed label), not model parameters; nothing reads them.
_add("chang_mander1994.discrepancy.eps_c_mpa_divisor_printed", 28.0, "1", _S_CHANG1994, "Eq. 3-44 and p. 3-19", _X + "printed MPa form eps'c = f'c^(1/4)/28 gives 0.084 at 30 MPa; the psi form (/4000) gives 0.0020 and Eq. 3-46b (n = 7.2/f'c^(3/8) MPa) only matches the psi-equivalent divisor 1153; the psi form is used in code", "W07")
_add("chang_mander1994.discrepancy.eps_saenz_mpa_printed_a", 14.3, "1", _S_CHANG1994, "Eq. 3-29 MPa line", _X + "printed MPa form (14.3 - 29.4 f'c^0.25) f'c^0.25 is negative at 30 MPa and cannot be the conversion of the psi form; code converts the psi form", "W07")
_add("chang_mander1994.discrepancy.tulin_gerstle_printed_tsai_n", 1.5, "1", _S_CHANG1994, "Eq. 3-10 text", _X + "printed n = 1.5 (value is the printed number). The text calls Eq. 3-10 a case of Saenz Eq. 3-8 with n = 1.5, but 3x/(2 + x^3) is Popovics Eq. 3-12 with r = 3, i.e. Tsai n = r/(r-1) = 1.5; Eq. 3-8 with n = 1.5 gives 0.75 at x = 2 against 0.60", "W07")
_add("chang_mander1994.discrepancy.label.eq_3_204_integrand", 204.0, "1", _S_CHANG1994, "Eq. 3-204 vs 3-205 (p. 3-68)", _X + "LOCATOR (equation number, not a parameter): Eq. 3-204 prints the integrand eps_s d eps_s while the text and Eq. 3-205 use the stress f_s; f_s d eps_s is used. Eq. 3-204 also names the energy U_sh while Eqs. 3-205 and 3-206 use U_sf (same quantity)", "W07")
_add("chang_mander1994.discrepancy.label.eq_3_46_used_twice", 46.0, "1", _S_CHANG1994, "pp. 3-18/3-19 and p. 3-23", _X + "LOCATOR (equation number, not a parameter): numbers 3-46a/b label both the Tsai unconfined curve (pp. 3-18/19) and the Richart relations (p. 3-23); no Eq. 3-77 is printed", "W07")
_add("chang_mander1994.discrepancy.label.eq_2_106_used_twice", 106.0, "1", _S_CHANG1994, "p. 2-41", _X + "LOCATOR (equation number, not a parameter): number 2-106 labels both u = 2 (Di - Dm)/sigma and the factor Fr (the equation numbers 2-106 to 2-110 follow); no model uses the label", "W07")
_add("chang_mander1994.discrepancy.label.eq_3_86_eps_t", 86.0, "1", _S_CHANG1994, "Eq. 3-86 (p. 3-36)", _X + "LOCATOR (equation number, not a parameter): the denominator is printed 1 + sqrt(500 eps_t) with eps_t defined as the strain at peak tension stress, which would make the post-peak stress constant; the current tensile strain is the only usable reading (Vecchio and Collins form) and is what the code uses", "W07")
_add("chang_mander1994.discrepancy.aycardi_31_cycles_failure_mode", 31.0, "1", _S_CHANG1994, "p. 4-34 vs p. 4-36", _X + "printed 31 cycles in both places, but p. 4-34 (Fig. 4-14) says the model predicts fracture of the LONGITUDINAL bars after 31 cycles while the conclusions on p. 4-36 say failure by HOOP fracture after 31 cycles; tested value is 40 cycles to longitudinal bar fracture (p. 4-34)", "W07")
# Sec. 4.5 validation specimens (Aycardi et al. 1992, Specimens 2 and 4) and the other columns described there; benchmark data, not the thesis building.
_AY = "Table 4-1/4-2 and p. 4-32 text"
for _k, _p, _u, _loc, _m in (
    ("aycardi.steel.D4.fy", 65.0, "ksi", "Table 4-1", "D4 longitudinal bar yield stress"),
    ("aycardi.steel.D4.Es", 31050.0, "ksi", "Table 4-1", "modulus"),
    ("aycardi.steel.D4.eps_sh", 0.026, "1", "Table 4-1", "strain at start of hardening"),
    ("aycardi.steel.D4.Esh", 750.0, "ksi", "Table 4-1", "hardening modulus"),
    ("aycardi.steel.D4.fsu", 73.0, "ksi", "Table 4-1", "ultimate stress"),
    ("aycardi.steel.D4.eps_su", 0.107, "1", "Table 4-1", "strain at ultimate stress"),
    ("aycardi.steel.D4.eps_sf", 0.15, "1", "Table 4-1", "fracture strain"),
    ("aycardi.steel.gage11.fy", 56.0, "ksi", "Table 4-1", "#11 gage hoop wire yield stress"),
    ("aycardi.steel.gage11.Es", 29800.0, "ksi", "Table 4-1", "modulus"),
    ("aycardi.steel.gage11.eps_sh", 0.014, "1", "Table 4-1", "strain at start of hardening"),
    ("aycardi.steel.gage11.Esh", 450.0, "ksi", "Table 4-1", "hardening modulus"),
    ("aycardi.steel.gage11.fsu", 70.0, "ksi", "Table 4-1", "ultimate stress"),
    ("aycardi.steel.gage11.eps_su", 0.14, "1", "Table 4-1", "strain at ultimate stress (fracture strain not printed)"),
    ("aycardi.concrete.fco", 4.35, "ksi", "Table 4-2", "unconfined strength"),
    ("aycardi.concrete.Ec", 4280.0, "ksi", "Table 4-2", "initial modulus"),
    ("aycardi.concrete.eps_co", 0.0023, "1", "Table 4-2", "strain at peak (experimental)"),
    ("aycardi.concrete.eps_spall", 0.02, "1", "Table 4-2", "spalling strain"),
    ("aycardi.concrete.r", 2.44, "1", "Table 4-2", "Tsai r fitted to the test"),
    ("aycardi.column.section_width", 0.1016, "m", "p. 4-32", "square section 4 in"),
    ("aycardi.column.shear_span", 0.5334, "m", "p. 4-32", "load height above base, 21 in"),
    ("aycardi.column.long_bar_diameter", 5.715, "mm", "p. 4-32", "D4 bar, 0.225 in"),
    ("aycardi.column.n_long_bars", 4.0, "1", "p. 4-32", "four D4 bars"),
    ("aycardi.column.hoop_diameter", 3.048, "mm", "p. 4-32", "smooth wire, 0.12 in"),
    ("aycardi.column.hoop_spacing", 0.1016, "m", "p. 4-32", "4 in"),
    ("aycardi.column.cover_to_hoop_centre", 12.7, "mm", "p. 4-32", "0.5 in measured to the hoop centreline"),
    ("aycardi.specimen2.axial_load", 94.3, "kN", "p. 4-34", "constant axial load, printed 21.2 kips"),
    ("aycardi.specimen2.axial_ratio", 0.30, "1", "p. 4-34", "printed P/(f'c Ag)"),
    ("aycardi.specimen4.axial_const", 30.9, "kN", "p. 4-34", "variable axial load P = 6.95 + 2V kips: constant term 6.95 kips"),
    ("aycardi.specimen4.axial_shear_coeff", 2.0, "1", "p. 4-34", "coefficient of V in P = 6.95 + 2V"),
    ("aycardi.specimen4.axial_ratio", 0.10, "1", "p. 4-34", "printed P/(f'c Ag)"),
    ("aycardi.hollow_columns.height", 3.2, "m", "p. 4-34", "Mander et al. (1984) hollow columns A, C and D"),
    ("aycardi.hollow_columns.section", 0.750, "m", "p. 4-34", "square outer dimension"),
    ("aycardi.hollow_columns.wall", 0.120, "m", "p. 4-34", "wall thickness"),
    ("aycardi.hollow_columns.n_bars", 60.0, "1", "p. 4-34", "D10 Grade 275 longitudinal bars"),
    ("aycardi.hollow_columns.bar_diameter", 10.0, "mm", "p. 4-34", "D10"),
    ("aycardi.hollow_columns.rho_long", 0.0155, "1", "p. 4-34", "printed volumetric ratio (recomputed 0.0156)"),
    ("aycardi.hollow_columns.cover", 20.0, "mm", "p. 4-34", "cover"),
    ("aycardi.hollow_columns.axial_ratio_A", 0.1, "1", "p. 4-34", "Column A, P = 0.1 f'c Ag"),
    ("aycardi.hollow_columns.axial_ratio_CD", 0.3, "1", "p. 4-34", "Columns C and D, P = 0.3 f'c Ag"),
    ("aycardi.hollow_columns.fatigue_cycles_predicted", 31.0, "1", "p. 4-34 and 4-36", "Column A: cycles predicted by the model (31); p. 4-34 says longitudinal bar fracture, p. 4-36 says hoop fracture (see discrepancy key aycardi_31_cycles_failure_mode)"),
    ("aycardi.hollow_columns.fatigue_cycles_tested", 40.0, "1", "p. 4-36", "Column A: dynamic cycles to fracture in the test"),
    ("aycardi.shear_pier.section", 0.910, "m", "p. 4-35", "average square section of the cap-to-column pier (Mander et al. 1993)"),
    ("aycardi.shear_pier.n_bars", 16.0, "1", "p. 4-35", "#7 longitudinal bars"),
    ("aycardi.shear_pier.hoop_spacing", 0.305, "m", "p. 4-35", "single perimeter hoops at 305 mm"),
    ("aycardi.shear_pier.fc", 51.0, "MPa", "p. 4-35", "concrete strength printed 7.4 ksi (51 MPa)"),
):
    _conv = _k.startswith("aycardi.column.") or _k in ("aycardi.specimen2.axial_load", "aycardi.specimen4.axial_const")
    _add("chang_mander1994." + _k, _p, _u, _S_CHANG1994, _loc, (_DD + "converted from the printed inches or kips: " if _conv else _DP) + _m, "W07")

# L060 fix round 1 (2026-12-04): equations of Secs. 3.2, 3.4, 3.5 not registered in the first pass (read on the rendered pages 85, 87, 90, 93, 99, 106, 108, 118, 119, 150).
for _k, _p, _u, _loc, _m in (
    ("review.forms.bach_m_min", 0.45, "1", "Eq. 3-1 text", "Smith and Young (1955) lower m of y = k x^m (higher m for higher strength)"),
    ("review.forms.bach_m_max", 0.70, "1", "Eq. 3-1 text", "Smith and Young (1955) upper m"),
    ("review.forms.young_exp_fixed_n", math.e, "1", "Eq. 3-3 text", "Young Eq. 3-3, y = x exp(1 - x), has the fixed initial-slope ratio n = e"),
    ("review.forms.young_sin_fixed_n", math.pi / 2.0, "1", "Eq. 3-4 text", "Young Eq. 3-4, y = sin(pi x/2), has the fixed initial-slope ratio n = pi/2"),
    ("review.forms.desayi_krishnan_n", 2.0, "1", "Eq. 3-5 text", "Desayi and Krishnan: fixed n = 2, y = 2x/(1 + x^2) (Saenz Eq. 3-8 with n = 2)"),
    ("review.forms.saenz_parabola_n", 2.0, "1", "Eq. 3-7 text", "Saenz Eq. 3-7, y = x(2 - x), is the cubic Eq. 3-2 with n = 2"),
    ("review.forms.tulin_gerstle_a", 2.0, "1", "Eq. 3-10, 3-11", "a of Eq. 3-11 y = (a+1)x/(a + x^r) that gives Eq. 3-10 (r = a + 1 = 3)"),
    ("review.descending.kent_park_psi_const", 3.0, "1", "Eq. 3-36a psi", "eps_f = (3 + 0.002 f'c)/(f'c - 1000), f'c in psi"),
    ("review.descending.kent_park_psi_den", 1000.0, "psi", "Eq. 3-36a psi", "subtracted strength in psi (6.9 MPa)"),
    ("review.descending.sulayfani_psi_den", 18100.0, "psi", "Eq. 3-37a psi", "eps_f = (1.68 - f'c/18100) eps'c, f'c in psi (125 MPa)"),
    ("review.descending.muguruma_stress", 0.0, "1", "Eq. 3-38b", "f_f = 0 at eps_f = 0.004 (linear descent to zero stress)"),
    ("review.descending.sakai_psi_coeff", 3.3, "1", "Eq. 3-39b psi", "f_f = 3.3 f'c^0.83, f'c in psi"),
    ("review.descending.collins_mitchell_r_psi_den", 2500.0, "psi", "Eq. 3-40b psi", "r = 0.8 + f'c/2500, f'c in psi"),
    ("review.descending.collins_mitchell_k_psi_den", 9000.0, "psi", "Eq. 3-40c psi", "k = 0.67 + f'c/9000, f'c in psi"),
    ("tension.ft_carreira_chu_psi", 6.0, "1", "Eq. 3-84 psi", "ft = 6 sqrt(f'c) psi (0.5 sqrt(f'c) MPa)"),
    ("tension.ft_collins_mitchell_psi", 4.0, "1", "Eq. 3-85 psi", "ft = 4 sqrt(f'c) psi (0.33 sqrt(f'c) MPa)"),
    ("confinement.review.iyengar_spiral_factor", 2.0, "1", "Eq. 3-50", "fl = (2 Ash fyh/d)(1/s - 1/s') for circular spirals (Iyengar, Desayi and Reddy 1970)"),
    ("confinement.review.priestley_spiral_factor", 2.0, "1", "Eq. 3-55", "fl = 2 Asp fyh/(ds sh) for spirally confined concrete (Priestley, Park and Potangaroa 1981)"),
):
    _add("chang_mander1994." + _k, _p, _u, _S_CHANG1994, _loc, _DP + _m, "W07")

# L060 remaining-read pass (2026-12-05): Sec. 2.7 and Sec. 3.10 figure annotations (rendered pp. 2-50, 2-54, 3-71 to 3-73) and paper-internal discrepancies
# found in Ch. 2 to 4. Figure curves were viewed, not digitized. Test inputs of the cited experiments, not model parameters; nothing reads them for the building.
for _k, _p, _u, _loc, _m in (
    ("verification.sec2_7.P6.strain_amplitude", 0.015, "1", "Fig. 2-44a (p. 2-50)", "high-strength bar P6 fatigue test, strain amplitude printed 1.5%; the figure names no source, the Sec. 2.7 text (p. 2-41) attributes the tests to Panthaki (1991)"),
    ("verification.sec2_7.P11.strain_amplitude", 0.0125, "1", "Fig. 2-44b (p. 2-50)", "high-strength bar P11, strain amplitude printed 1.25%"),
    ("verification.sec2_7.P2.strain_amplitude", 0.01, "1", "Fig. 2-44c (p. 2-50)", "high-strength bar P2, strain amplitude printed 1%"),
    ("verification.sec2_7.R11.strain_amplitude", 0.0175, "1", "Fig. 2-48a (p. 2-54)", "reinforcing bar R11, strain amplitude printed 1.75%"),
    ("verification.sec2_7.R7_a.strain_amplitude", 0.015, "1", "Fig. 2-48b (p. 2-54)", "reinforcing bar panel labelled R7, strain amplitude printed 1.5%"),
    ("verification.sec2_7.R7_b.strain_amplitude", 0.0125, "1", "Fig. 2-48c (p. 2-54)", "second panel also labelled R7 (caption names R10), strain amplitude printed 1.25%"),
    ("verification.sec3_10.sinha1964.fc", 4060.0, "psi", "Fig. 3-34 (p. 3-71)", "f'c of the Sinha, Gerstle and Tulin (1964) cyclic compression test"),
    ("verification.sec3_10.sinha1964.eps_c", 0.0026, "1", "Fig. 3-34 (p. 3-71)", "e'c of the same test (measured; Eq. 3-44 would give 0.0020)"),
    ("verification.sec3_10.karsan_jirsa1969.fc", 2870.0, "psi", "Fig. 3-35 (p. 3-71)", "f'c of the Karsan and Jirsa cyclic compression test"),
    ("verification.sec3_10.karsan_jirsa1969.eps_c", 0.0020, "1", "Fig. 3-35 (p. 3-71)", "e'c of the same test"),
    ("verification.sec3_10.okamoto1976_a.fc", 4350.0, "psi", "Fig. 3-36 (p. 3-72)", "f'c of the first Okamoto (1976) cyclic compression test"),
    ("verification.sec3_10.okamoto1976_a.eps_c", 0.0020, "1", "Fig. 3-36 (p. 3-72)", "e'c of the same test"),
    ("verification.sec3_10.okamoto1976_b.fc", 5800.0, "psi", "Fig. 3-37 (p. 3-72)", "f'c of the second Okamoto (1976) cyclic compression test"),
    ("verification.sec3_10.okamoto1976_b.eps_c", 0.00186, "1", "Fig. 3-37 (p. 3-72)", "e'c of the same test"),
    ("verification.sec3_10.yankelevsky1987.ft", 500.0, "psi", "Fig. 3-39 (p. 3-73)", "ft of the Yankelevsky and Reinhardt cyclic tension test; caption prints (1987), the Sec. 3.10 text (p. 3-67) and the reference list (p. 6-19, PDF p. 225) give 1987b; figure plots tension as negative y"),
    ("verification.sec2_4.fy_reinforcing", 53.0, "ksi", "Figs. 2-7, 2-8, 2-11, 2-12 (pp. 2-17 to 2-21)", "yield stress of the reinforcing bars used to fit Eqs. 2-63 to 2-66 (Panthaki 1991 tests)"),
    ("verification.sec2_4.fy_threadbar", 123.0, "ksi", "Figs. 2-9, 2-10, 2-13, 2-14 (pp. 2-19 to 2-22)", "yield stress of the high-strength threadbars used for the same fit"),
    ("steel.applicability.fy_min", 50.0, "ksi", "Sec. 2.1 (p. 2-1)", "lowest yield stress of the steels whose degradation was studied"),
    ("steel.applicability.fy_max", 120.0, "ksi", "Sec. 2.1 (p. 2-1)", "highest yield stress of the steels whose degradation was studied (figures print 123 ksi, see discrepancy fy_range_p2_1)"),
    ("unconfined.initial_over_secant_min", 1.10, "1", "Sec. 3.3 (p. 3-18)", "initial modulus found 10 percent (lowest) above the 0.45 f'c secant modulus; Mander et al. (1984) recommend Ec = 1.1 E045"),
    ("unconfined.initial_over_secant_max", 1.18, "1", "Sec. 3.3 (p. 3-18)", "initial modulus found up to 18 percent above the 0.45 f'c secant modulus"),
    ("verification.sec3_10.yankelevsky1987.eps_t", 0.00014, "1", "Fig. 3-39 (p. 3-73)", "strain at peak tension of the same test; the only printed e_t in the report"),
):
    _add("chang_mander1994." + _k, _p, _u, _S_CHANG1994, _loc, _DP + _m, "W07")
for _k, _p, _loc, _m in (
    ("eq_4_38_missing_b0", 38.0, "Eq. 4-38 (p. 4-8)", "the first term is printed 2/15(-f0 + 12 f1 + 9 f2) without the factor b0 that Eqs. 4-41 and 4-46 carry (upper limit also printed h_h); the exact integral needs b0 and the code uses it"),
    ("eq_4_142_denominator", 142.0, "Eq. 4-142 (p. 4-28)", "M*_cr = M (L - L_cr)/L_cr as printed; with Eq. 4-122 the moment at the end of the cracked length is M (L - L_cr)/L = M_cr, which would make Eq. 4-141 trivial; printed form kept in code"),
    ("eq_4_52_not_printed", 52.0, "p. 4-9", "equation numbers jump from 4-51 to 4-53 (no Eq. 4-52) and the heading is printed '4-3' for Sec. 4.3"),
    ("karsan_jirsa_year_p3_67", 1960.0, "p. 3-67 vs pp. 3-52, 3-71, 6-11", "citation year: text of Sec. 3.10 prints Karsan and Jirsa (1960); Fig. 3-35, p. 3-52 and the reference list give 1969"),
    ("fig_2_44_caption", 44.0, "Fig. 2-44 (p. 2-50)", "caption names specimens P11, P2 and P3 but the panels are P6, P11 and P2"),
    ("fig_2_48_caption", 48.0, "Fig. 2-48 (p. 2-54)", "caption names R11, R7 and R10 but panels b and c are both labelled R7; x axes are labelled Strain although they count cycles"),
    ("sec_3_6_3_cross_reference", 42.0, "p. 2-9", "text says Eq. 2-42 is treated in Sec. 3.6.3, which does not exist; the same curve is Eqs. 3-120 to 3-123 of Sec. 3.8.3"),
    ("program_name_p4_1", 1.0, "p. 4-1 vs Abstract and p. 4-32", "column program called RC-COLA on p. 4-1 and UB-COLA elsewhere (same program)"),
    ("eq_3_13_cited_for_sargin", 13.0, "p. 3-27", "Ahmad and Shah are said to use Sargin's equation, Eq. (3-13); Sargin's equation is Eq. 3-14 (Eq. 3-13 is Mirza and Hsu)"),
    ("eq_3_11_cited_for_popovics", 11.0, "p. 3-27", "Mander et al. (1988a) are said to use 'the equation used by Popovics, Eq. (3-11)'; Popovics' equation is Eq. 3-12 (Eq. 3-11 is the general Tulin-Gerstle form)"),
    ("section_2_cited_for_concrete", 2.0, "p. 1-5", "Sec. 1.4 says the concrete model is in Section 2; it is Section 3 (Section 2 is the steel model)"),
    ("fig_2_7_R_floor", 66.0, "Figs. 2-7b, 2-8b, 2-9b (pp. 2-17 to 2-19) vs Eqs. 2-65, 2-66", "fitted R lines stop falling at R = 1 (Fig. 2-7b beyond 2.5 percent, Fig. 2-9b beyond about 3.4 percent); Eqs. 2-65 and 2-66 print no floor and fall to zero at 10 and 5 percent; code follows the equations"),
    ("fy_range_p2_1", 120.0, "p. 2-1 vs Figs. 2-9, 2-10, 2-13, 2-14", "Sec. 2.1 says yield stresses from 50 to 120 ksi were studied, while the high-strength threadbar figures print fy = 123 ksi"),
):
    _add("chang_mander1994.discrepancy.label." + _k, _p, "1", _S_CHANG1994, _loc, _X + "LOCATOR (equation, figure, page or year label, not a parameter): " + _m, "W07")

# ------------------------------------------------------------------ fib Model Code 2010 final text (L066, supplied 2026-12-03)
_FIB = "L066"
_add("fib2010.Ec0", 21500.0, "MPa", _FIB, "Sec. 5.1.7.2 text under Eq. 5.1-20 (Ec0 = 21.5e3 MPa)", "Eci = Ec0 aE ((fck + df)/10)^(1/3), MPa", "C09")
_add("fib2010.delta_f", 8.0, "MPa", _FIB, "Eq. 5.1-1 (p. 77; PDF p. 111), repeated in the text under Eq. 5.1-20", "df = 8 MPa, fcm = fck + df", "C09")
_add("fib2010.aE.basalt_dense_limestone", 1.2, "1", _FIB, "Table 5.1-6", "aggregate factor on Ec0 (basalt dense limestone)", "C09")
_add("fib2010.aE.quartzite", 1.0, "1", _FIB, "Table 5.1-6", "aggregate factor on Ec0 (quartzite)", "C09")
_add("fib2010.aE.limestone", 0.9, "1", _FIB, "Table 5.1-6", "aggregate factor on Ec0 (limestone)", "C09")
_add("fib2010.aE.sandstone", 0.7, "1", _FIB, "Table 5.1-6", "aggregate factor on Ec0 (sandstone)", "C09")
_add("fib2010.fctm.coeff_le_C50", 0.3, "1", _FIB, "Eq. 5.1-3a", "fctm = 0.3 fck^(2/3), grades up to C50", "C16")
_add("fib2010.fctm.coeff_gt_C50", 2.12, "1", _FIB, "Eq. 5.1-3b", "fctm = 2.12 ln(1 + 0.1 (fck + df)), grades above C50", "C16")
_add("fib2010.fctm.log_factor", 0.1, "1", _FIB, "Eq. 5.1-3b", "factor on (fck + df) inside the logarithm", "C16")
_add("fib2010.fctm.class_limit", 50.0, "MPa", _FIB, "Eq. 5.1-3a/3b", "fck at which the fctm branch changes", "C16")
_add("fib2010.lightweight.rho_ref", 2200.0, "kg/m3", _FIB, "Eq. 5.1-22", "reference density in kg/m3 of eta_E = (rho/2200)^2 (unit corrected from '1' to kg/m3 2026-12-06; value unchanged)", "C09")
_add("fib2010.t518.C12.fck", 12.0, "MPa", _FIB, "Table 5.1-8 grade C12", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C12.Eci", 27.1, "GPa", _FIB, "Table 5.1-8 grade C12", "tangent modulus Eci", "C09")
_add("fib2010.t518.C12.Ec1", 11.1, "GPa", _FIB, "Table 5.1-8 grade C12", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C12.eps_c1", 1.9, "per_mille", _FIB, "Table 5.1-8 grade C12", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C12.eps_c_lim", 3.5, "per_mille", _FIB, "Table 5.1-8 grade C12", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C12.k", 2.44, "1", _FIB, "Table 5.1-8 grade C12", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C16.fck", 16.0, "MPa", _FIB, "Table 5.1-8 grade C16", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C16.Eci", 28.8, "GPa", _FIB, "Table 5.1-8 grade C16", "tangent modulus Eci", "C09")
_add("fib2010.t518.C16.Ec1", 12.2, "GPa", _FIB, "Table 5.1-8 grade C16", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C16.eps_c1", 2.0, "per_mille", _FIB, "Table 5.1-8 grade C16", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C16.eps_c_lim", 3.5, "per_mille", _FIB, "Table 5.1-8 grade C16", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C16.k", 2.36, "1", _FIB, "Table 5.1-8 grade C16", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C20.fck", 20.0, "MPa", _FIB, "Table 5.1-8 grade C20", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C20.Eci", 30.3, "GPa", _FIB, "Table 5.1-8 grade C20", "tangent modulus Eci", "C09")
_add("fib2010.t518.C20.Ec1", 13.3, "GPa", _FIB, "Table 5.1-8 grade C20", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C20.eps_c1", 2.1, "per_mille", _FIB, "Table 5.1-8 grade C20", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C20.eps_c_lim", 3.5, "per_mille", _FIB, "Table 5.1-8 grade C20", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C20.k", 2.28, "1", _FIB, "Table 5.1-8 grade C20", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C25.fck", 25.0, "MPa", _FIB, "Table 5.1-8 grade C25", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C25.Eci", 32.0, "GPa", _FIB, "Table 5.1-8 grade C25", "tangent modulus Eci", "C09")
_add("fib2010.t518.C25.Ec1", 14.9, "GPa", _FIB, "Table 5.1-8 grade C25", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C25.eps_c1", 2.2, "per_mille", _FIB, "Table 5.1-8 grade C25", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C25.eps_c_lim", 3.5, "per_mille", _FIB, "Table 5.1-8 grade C25", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C25.k", 2.15, "1", _FIB, "Table 5.1-8 grade C25", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C30.fck", 30.0, "MPa", _FIB, "Table 5.1-8 grade C30", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C30.Eci", 33.6, "GPa", _FIB, "Table 5.1-8 grade C30", "tangent modulus Eci", "C09")
_add("fib2010.t518.C30.Ec1", 16.5, "GPa", _FIB, "Table 5.1-8 grade C30", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C30.eps_c1", 2.3, "per_mille", _FIB, "Table 5.1-8 grade C30", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C30.eps_c_lim", 3.5, "per_mille", _FIB, "Table 5.1-8 grade C30", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C30.k", 2.04, "1", _FIB, "Table 5.1-8 grade C30", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C35.fck", 35.0, "MPa", _FIB, "Table 5.1-8 grade C35", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C35.Eci", 35.0, "GPa", _FIB, "Table 5.1-8 grade C35", "tangent modulus Eci", "C09")
_add("fib2010.t518.C35.Ec1", 18.2, "GPa", _FIB, "Table 5.1-8 grade C35", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C35.eps_c1", 2.3, "per_mille", _FIB, "Table 5.1-8 grade C35", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C35.eps_c_lim", 3.5, "per_mille", _FIB, "Table 5.1-8 grade C35", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C35.k", 1.92, "1", _FIB, "Table 5.1-8 grade C35", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C40.fck", 40.0, "MPa", _FIB, "Table 5.1-8 grade C40", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C40.Eci", 36.3, "GPa", _FIB, "Table 5.1-8 grade C40", "tangent modulus Eci", "C09")
_add("fib2010.t518.C40.Ec1", 20.0, "GPa", _FIB, "Table 5.1-8 grade C40", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C40.eps_c1", 2.4, "per_mille", _FIB, "Table 5.1-8 grade C40", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C40.eps_c_lim", 3.5, "per_mille", _FIB, "Table 5.1-8 grade C40", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C40.k", 1.82, "1", _FIB, "Table 5.1-8 grade C40", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C45.fck", 45.0, "MPa", _FIB, "Table 5.1-8 grade C45", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C45.Eci", 37.5, "GPa", _FIB, "Table 5.1-8 grade C45", "tangent modulus Eci", "C09")
_add("fib2010.t518.C45.Ec1", 21.6, "GPa", _FIB, "Table 5.1-8 grade C45", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C45.eps_c1", 2.5, "per_mille", _FIB, "Table 5.1-8 grade C45", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C45.eps_c_lim", 3.5, "per_mille", _FIB, "Table 5.1-8 grade C45", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C45.k", 1.74, "1", _FIB, "Table 5.1-8 grade C45", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C50.fck", 50.0, "MPa", _FIB, "Table 5.1-8 grade C50", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C50.Eci", 38.6, "GPa", _FIB, "Table 5.1-8 grade C50", "tangent modulus Eci", "C09")
_add("fib2010.t518.C50.Ec1", 23.2, "GPa", _FIB, "Table 5.1-8 grade C50", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C50.eps_c1", 2.6, "per_mille", _FIB, "Table 5.1-8 grade C50", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C50.eps_c_lim", 3.4, "per_mille", _FIB, "Table 5.1-8 grade C50", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C50.k", 1.66, "1", _FIB, "Table 5.1-8 grade C50", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C55.fck", 55.0, "MPa", _FIB, "Table 5.1-8 grade C55", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C55.Eci", 39.7, "GPa", _FIB, "Table 5.1-8 grade C55", "tangent modulus Eci", "C09")
_add("fib2010.t518.C55.Ec1", 24.7, "GPa", _FIB, "Table 5.1-8 grade C55", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C55.eps_c1", 2.6, "per_mille", _FIB, "Table 5.1-8 grade C55", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C55.eps_c_lim", 3.4, "per_mille", _FIB, "Table 5.1-8 grade C55", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C55.k", 1.61, "1", _FIB, "Table 5.1-8 grade C55", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C60.fck", 60.0, "MPa", _FIB, "Table 5.1-8 grade C60", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C60.Eci", 40.7, "GPa", _FIB, "Table 5.1-8 grade C60", "tangent modulus Eci", "C09")
_add("fib2010.t518.C60.Ec1", 26.2, "GPa", _FIB, "Table 5.1-8 grade C60", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C60.eps_c1", 2.7, "per_mille", _FIB, "Table 5.1-8 grade C60", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C60.eps_c_lim", 3.3, "per_mille", _FIB, "Table 5.1-8 grade C60", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C60.k", 1.55, "1", _FIB, "Table 5.1-8 grade C60", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C70.fck", 70.0, "MPa", _FIB, "Table 5.1-8 grade C70", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C70.Eci", 42.6, "GPa", _FIB, "Table 5.1-8 grade C70", "tangent modulus Eci", "C09")
_add("fib2010.t518.C70.Ec1", 28.9, "GPa", _FIB, "Table 5.1-8 grade C70", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C70.eps_c1", 2.7, "per_mille", _FIB, "Table 5.1-8 grade C70", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C70.eps_c_lim", 3.2, "per_mille", _FIB, "Table 5.1-8 grade C70", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C70.k", 1.47, "1", _FIB, "Table 5.1-8 grade C70", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C80.fck", 80.0, "MPa", _FIB, "Table 5.1-8 grade C80", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C80.Eci", 44.4, "GPa", _FIB, "Table 5.1-8 grade C80", "tangent modulus Eci", "C09")
_add("fib2010.t518.C80.Ec1", 31.4, "GPa", _FIB, "Table 5.1-8 grade C80", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C80.eps_c1", 2.8, "per_mille", _FIB, "Table 5.1-8 grade C80", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C80.eps_c_lim", 3.1, "per_mille", _FIB, "Table 5.1-8 grade C80", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C80.k", 1.41, "1", _FIB, "Table 5.1-8 grade C80", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C90.fck", 90.0, "MPa", _FIB, "Table 5.1-8 grade C90", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C90.Eci", 46.0, "GPa", _FIB, "Table 5.1-8 grade C90", "tangent modulus Eci", "C09")
_add("fib2010.t518.C90.Ec1", 33.8, "GPa", _FIB, "Table 5.1-8 grade C90", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C90.eps_c1", 2.9, "per_mille", _FIB, "Table 5.1-8 grade C90", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C90.eps_c_lim", 3.0, "per_mille", _FIB, "Table 5.1-8 grade C90", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C90.k", 1.36, "1", _FIB, "Table 5.1-8 grade C90", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C100.fck", 100.0, "MPa", _FIB, "Table 5.1-8 grade C100", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C100.Eci", 47.5, "GPa", _FIB, "Table 5.1-8 grade C100", "tangent modulus Eci", "C09")
_add("fib2010.t518.C100.Ec1", 36.0, "GPa", _FIB, "Table 5.1-8 grade C100", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C100.eps_c1", 3.0, "per_mille", _FIB, "Table 5.1-8 grade C100", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C100.eps_c_lim", 3.0, "per_mille", _FIB, "Table 5.1-8 grade C100", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C100.k", 1.32, "1", _FIB, "Table 5.1-8 grade C100", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C110.fck", 110.0, "MPa", _FIB, "Table 5.1-8 grade C110", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C110.Eci", 48.9, "GPa", _FIB, "Table 5.1-8 grade C110", "tangent modulus Eci", "C09")
_add("fib2010.t518.C110.Ec1", 39.3, "GPa", _FIB, "Table 5.1-8 grade C110", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C110.eps_c1", 3.0, "per_mille", _FIB, "Table 5.1-8 grade C110", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C110.eps_c_lim", 3.0, "per_mille", _FIB, "Table 5.1-8 grade C110", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C110.k", 1.24, "1", _FIB, "Table 5.1-8 grade C110", "plasticity number k = Eci/Ec1", "C01")
_add("fib2010.t518.C120.fck", 120.0, "MPa", _FIB, "Table 5.1-8 grade C120", "characteristic cylinder strength of the grade", "C01")
_add("fib2010.t518.C120.Eci", 50.3, "GPa", _FIB, "Table 5.1-8 grade C120", "tangent modulus Eci", "C09")
_add("fib2010.t518.C120.Ec1", 42.7, "GPa", _FIB, "Table 5.1-8 grade C120", "secant modulus to the peak Ec1", "C01")
_add("fib2010.t518.C120.eps_c1", 3.0, "per_mille", _FIB, "Table 5.1-8 grade C120", "strain at peak stress (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C120.eps_c_lim", 3.0, "per_mille", _FIB, "Table 5.1-8 grade C120", "limit strain of Eq. 5.1-26 (printed negative, magnitude stored)", "C01")
_add("fib2010.t518.C120.k", 1.18, "1", _FIB, "Table 5.1-8 grade C120", "plasticity number k = Eci/Ec1", "C01")
# L066 chapter 5.1 read in full and Secs. 7.2.3.1 and 7.4.3.3-7.4.3.4 read 2026-12-05 (book pp. 75-110, 199-204, 260-262; PDF pp. 109-144,
# 233-238, 294-296). Ledger: engineering/agent_edits/20261205_L066_fib_model_code_2010.md. The rest of the volume was NOT read (index PARTIAL).
# REFERENCE_ONLY: no consumer in the building model. Book page numbers are given as "p.".
_T513_CUBE = {"C12": 15, "C16": 20, "C20": 25, "C25": 30, "C30": 37, "C35": 45, "C40": 50, "C45": 55, "C50": 60,
              "C55": 67, "C60": 75, "C70": 85, "C80": 95, "C90": 105, "C100": 115, "C110": 130, "C120": 140}
for _g, _v in _T513_CUBE.items():
    _add(f"fib2010.t513.{_g}.fck_cube", float(_v), "MPa", _FIB, f"Table 5.1-3 grade {_g} (p. 77)", "characteristic 150 mm cube strength of the grade (fck in the grade name)", "C03")
_T515 = {  # grade: (fctm, fctk,min, fctk,max) in MPa as printed
    "C12": (1.6, 1.1, 2.0), "C16": (1.9, 1.3, 2.5), "C20": (2.2, 1.5, 2.9), "C25": (2.6, 1.8, 3.3), "C30": (2.9, 2.0, 3.8),
    "C35": (3.2, 2.2, 4.2), "C40": (3.5, 2.5, 4.6), "C45": (3.8, 2.7, 4.8), "C50": (4.1, 2.9, 5.3), "C55": (4.2, 3.0, 5.5),
    "C60": (4.4, 3.1, 5.7), "C70": (4.6, 3.2, 6.0), "C80": (4.8, 3.4, 6.3), "C90": (5.0, 3.5, 6.6), "C100": (5.2, 3.7, 6.8),
    "C110": (5.4, 3.8, 7.0), "C120": (5.6, 3.9, 7.2)}
for _g, (_m, _lo, _hi) in _T515.items():
    _add(f"fib2010.t515.{_g}.fctm", _m, "MPa", _FIB, f"Table 5.1-5 grade {_g} (p. 77)", "mean tensile strength as printed (Eq. 5.1-3 rounded)", "C16")
    _add(f"fib2010.t515.{_g}.fctk_min", _lo, "MPa", _FIB, f"Table 5.1-5 grade {_g} (p. 77)", "lower characteristic tensile strength as printed (Eq. 5.1-4)", "C16")
    _add(f"fib2010.t515.{_g}.fctk_max", _hi, "MPa", _FIB, f"Table 5.1-5 grade {_g} (p. 77)", "upper characteristic tensile strength as printed (Eq. 5.1-5)", "C16")
_T517 = {  # grade: (Ec GPa, alpha_i) as printed; Eci of the same table equals Table 5.1-8 (checked, not re-registered)
    "C12": (22.9, 0.845), "C16": (24.6, 0.855), "C20": (26.2, 0.864), "C25": (28.0, 0.875), "C30": (29.7, 0.886), "C35": (31.4, 0.898),
    "C40": (33.0, 0.909), "C45": (34.5, 0.920), "C50": (36.0, 0.932), "C55": (37.5, 0.943), "C60": (38.9, 0.955), "C70": (41.7, 0.977),
    "C80": (44.4, 1.0), "C90": (46.0, 1.0), "C100": (47.5, 1.0), "C110": (48.9, 1.0), "C120": (50.3, 1.0)}
for _g, (_ec, _ai) in _T517.items():
    _add(f"fib2010.t517.{_g}.Ec", _ec, "GPa", _FIB, f"Table 5.1-7 grade {_g} (p. 82)", "reduced (secant) modulus Ec = alpha_i Eci, for elastic analysis only", "C09")
    _add(f"fib2010.t517.{_g}.alpha_i", _ai, "1", _FIB, f"Table 5.1-7 grade {_g} (p. 82)", "reduction factor alpha_i = Ec/Eci (Eq. 5.1-24)", "C09")
for _n, _v, _u, _loc, _m in (
    ("fctk_min.coeff", 0.7, "1", "Eq. 5.1-4 (p. 77)", "fctk,min = 0.7 fctm"),
    ("fctk_max.coeff", 1.3, "1", "Eq. 5.1-5 (p. 77)", "fctk,max = 1.3 fctm"),
    ("GF.coeff", 73.0, "1", "Eq. 5.1-9 (p. 78)", "GF [N/m] = 73 fcm^0.18, fcm in MPa (ordinary normal weight concrete)"),
    ("GF.exponent", 0.18, "1", "Eq. 5.1-9 (p. 78)", "exponent of fcm in GF"),
    ("alpha_i.base", 0.8, "1", "Eq. 5.1-24 (p. 81)", "alpha_i = 0.8 + 0.2 fcm/88 <= 1.0"),
    ("alpha_i.slope", 0.2, "1", "Eq. 5.1-24 (p. 81)", "coefficient of fcm/88"),
    ("alpha_i.fcm_ref", 88.0, "MPa", "Eq. 5.1-24 (p. 81)", "fcm divisor (alpha_i reaches 1.0 at fcm = 88 MPa, grade C80)"),
    ("alpha_i.cap", 1.0, "1", "Eq. 5.1-24 (p. 81)", "upper limit of alpha_i"),
    ("poisson", 0.20, "1", "Sec. 5.1.7.3 (p. 82)", "Poisson's ratio for -0.6 fck < sigma_c < 0.8 fctk (range 0.14 to 0.26 stated)"),
    ("tension.linear_limit", 0.9, "1", "Eqs. 5.1-29, 5.1-30 (p. 83)", "uncracked tension: sigma_ct = Eci eps_ct up to 0.9 fctm"),
    ("tension.eps_peak", 0.00015, "1", "Eq. 5.1-30 (p. 83), Fig. 5.1-4", "tensile strain at fctm (0.15 per mille)"),
    ("tension.prepeak_drop", 0.1, "1", "Eq. 5.1-30 (p. 83)", "sigma_ct = fctm (1 - 0.1 (0.00015 - eps_ct)/(0.00015 - 0.9 fctm/Eci))"),
    ("tension.w1_slope", 0.8, "1", "Eq. 5.1-31 (p. 84)", "sigma_ct = fctm (1.0 - 0.8 w/w1) for w <= w1"),
    ("tension.tail_base", 0.25, "1", "Eq. 5.1-32 (p. 84)", "sigma_ct = fctm (0.25 - 0.05 w/w1) for w1 < w <= wc"),
    ("tension.tail_slope", 0.05, "1", "Eq. 5.1-32 (p. 84)", "slope of the second branch"),
    ("tension.w1_stress", 0.20, "1", "Eq. 5.1-31/32 (p. 84)", "sigma_ct = 0.20 fctm at w1 = GF/fctm"),
    ("tension.wc_factor", 5.0, "1", "Eq. 5.1-32 (p. 84)", "wc = 5 GF/fctm (sigma_ct = 0)"),
    # Sec. 7.2.3.1 (design chapter): Table 7.2-1 analytical relations (p. 200), Eq. 7.2-10 (p. 201), confinement Eqs. 7.2-19 to 7.2-21 (p. 203)
    ("t721.eps_c2_le_C50", 2.0, "per_mille", "Table 7.2-1 (p. 200)", "parabola-rectangle eps_c2 for grades up to C50"),
    ("t721.eps_cu2_le_C50", 3.5, "per_mille", "Table 7.2-1 (p. 200)", "parabola-rectangle eps_cu2 for grades up to C50"),
    ("t721.n_le_C50", 2.0, "1", "Table 7.2-1 (p. 200)", "parabola exponent n for grades up to C50"),
    ("t721.eps_c3_le_C50", 1.75, "per_mille", "Table 7.2-1 (p. 200)", "bilinear eps_c3 for grades up to C50"),
    ("t721.eps_c2.base", 2.0, "per_mille", "Table 7.2-1 relations (p. 200)", "eps_c2 = 2.0 + 0.085 (fck - 50)^0.53 per mille, > C50"),
    ("t721.eps_c2.coeff", 0.085, "1", "Table 7.2-1 relations (p. 200)", "coefficient of (fck - 50)^0.53; PER-MILLE coefficient stored dimensionless: 0.085 (fck - 50)^0.53 is in per mille, multiply by 1e-3 before adding to a strain (fib_mc2010_concrete divides by 1000)"),
    ("t721.eps_c2.exponent", 0.53, "1", "Table 7.2-1 relations (p. 200)", "exponent of (fck - 50)"),
    ("t721.eps_cu2.base", 2.6, "per_mille", "Table 7.2-1 relations (p. 200)", "eps_cu2 = eps_cu3 = 2.6 + 35 ((90 - fck)/100)^4 per mille, > C50"),
    ("t721.eps_cu2.coeff", 35.0, "1", "Table 7.2-1 relations (p. 200)", "coefficient of ((90 - fck)/100)^4; PER-MILLE coefficient stored dimensionless: 35 ((90 - fck)/100)^4 is in per mille, multiply by 1e-3 before adding to a strain"),
    ("t721.n.base", 1.4, "1", "Table 7.2-1 relations (p. 200)", "n = 1.4 + 23.4 ((90 - fck)/100)^4, > C50"),
    ("t721.n.coeff", 23.4, "1", "Table 7.2-1 relations (p. 200)", "coefficient of ((90 - fck)/100)^4"),
    ("t721.fck_ref", 90.0, "MPa", "Table 7.2-1 relations (p. 200)", "fck in (90 - fck)/100"),
    ("t721.eps_c3.slope", 0.55, "per_mille", "Table 7.2-1 relations (p. 200)", "eps_c3 = 1.75 + 0.55 (fck - 50)/40 per mille, > C50"),
    ("t721.eps_c3.divisor", 40.0, "MPa", "Table 7.2-1 relations (p. 200)", "divisor of (fck - 50)"),
    ("eq7210.k_factor", 1.05, "1", "Eq. 7.2-10 (p. 201)", "design-chapter plasticity number k = 1.05 Ecm eps_c1/fcm (Sec. 5.1 uses k = Eci/Ec1, see discrepancy key)"),
    ("poisson_cracked", 0.0, "1", "Sec. 7.2.3.1.2 (p. 201)", "Poisson's ratio for cracked concrete (0.2 uncracked)"),
    ("confined.strength_coeff", 3.5, "1", "Eq. 7.2-19 (p. 203)", "fck,c/fck = 1 + 3.5 (sigma2/fck)^(3/4)"),
    ("confined.strength_exponent", 0.75, "1", "Eq. 7.2-19 (p. 203)", "exponent 3/4 on sigma2/fck"),
    ("confined.eps_c2_factor", 5.0, "1", "Eq. 7.2-20 (p. 203)", "eps_c2,c = eps_c2 (1 + 5 (fck,c/fck - 1))"),
    ("confined.eps_cu2_coeff", 0.2, "1", "Eq. 7.2-21 (p. 203)", "eps_cu2,c = eps_cu2 + 0.2 sigma2/fck"),
    # Sec. 7.4.3.3-7.4.3.4 (seismic ULS, plastic chord rotation), pp. 260-262
    ("seismic.gamma_R_life_safety", 1.35, "1", "Sec. 7.4.3.3 (p. 260)", "global safety factor gamma_R* for the life safety limit state"),
    ("seismic.gamma_R_near_collapse", 1.0, "1", "Sec. 7.4.3.3 (p. 260)", "global safety factor gamma_R* for the near collapse limit state"),
    ("seismic.eps_su_cyc_factor", 0.375, "1", "Eq. 7.4-29 (p. 261)", "eps_su,cyc = (3/8) eps_u,k for ribbed tension bars under cyclic loading"),
    ("seismic.eps_cu2c.base", 0.0035, "1", "Eqs. 7.4-31 to 7.4-33 (p. 261)", "eps_cu2,c = 0.0035 (+ size term) + 0.4 alpha rho_w fyw/fcc"),
    ("seismic.eps_cu2c.conf_coeff", 0.4, "1", "Eqs. 7.4-31 to 7.4-33 (p. 261)", "coefficient of alpha rho_w fyw/fcc"),
    ("seismic.eps_cu2c.xo_exponent", 1.5, "1", "Eq. 7.4-32 (p. 261)", "size term (1/xo[mm])^(3/2), xo = neutral axis depth of the confined core"),
    ("seismic.eps_cu2c.ho_numerator", 10.0, "1", "Eq. 7.4-33 (p. 261)", "size term (10/ho[mm])^2, ho = depth of the confined core"),
    ("seismic.eps_cu2c.ho_exponent", 2.0, "1", "Eq. 7.4-33 (p. 261)", "exponent of 10/ho"),
    ("seismic.slip_coeff", 5.5, "1", "Eq. 7.4-37 (p. 261)", "post-yield fixed-end rotation 5.5 dbL phi_u"),
    ("seismic.Lpl.rect_coeff", 0.2, "1", "Eq. 7.4-38 (p. 262)", "Lpl = 0.2 h (1 + (1/3) min(9, Ls/h)), beams, rectangular columns, walls"),
    ("seismic.Lpl.rect_shear_span", 1.0 / 3.0, "1", "Eq. 7.4-38 (p. 262)", "factor 1/3 on min(9, Ls/h)"),
    ("seismic.Lpl.circ_coeff", 0.6, "1", "Eq. 7.4-39 (p. 262)", "Lpl = 0.6 D (1 + (1/6) min(9, Ls/D)), circular columns"),
    ("seismic.Lpl.circ_shear_span", 1.0 / 6.0, "1", "Eq. 7.4-39 (p. 262)", "factor 1/6 on min(9, Ls/D)"),
    ("seismic.Lpl.shear_span_cap", 9.0, "1", "Eqs. 7.4-38, 7.4-39 (p. 262)", "upper limit of Ls/h in the plastic hinge length"),
    ("seismic.gamma_Rd_mechanics", 2.0, "1", "text after Eq. 7.4-39 (p. 262)", "gamma_Rd for theta_pl,u,m from Eqs. 7.4-28 to 7.4-39"),
    ("seismic.gamma_Rd_empirical", 1.75, "1", "text after Eq. 7.4-41 (p. 262)", "gamma_Rd for the empirical Eqs. 7.4-40, 7.4-41 (not registered)"),
):
    _add("fib2010." + _n, _v, _u, _FIB, _loc, _m, "C01")
# Table 7.2-1 (p. 200) prints its own eps_c1 row; it differs from Table 5.1-8 at C12, C16, C45, C50, C55, C60 although its note says "see Table 5.1-8"
_T721_EPS_C1 = {"C12": 1.8, "C16": 1.9, "C20": 2.1, "C25": 2.2, "C30": 2.3, "C35": 2.3, "C40": 2.4, "C45": 2.4, "C50": 2.5, "C55": 2.5,
                "C60": 2.6, "C70": 2.7, "C80": 2.8, "C90": 2.9, "C100": 3.0}
for _g, _v in _T721_EPS_C1.items():
    _add(f"fib2010.t721.{_g}.eps_c1", _v, "per_mille", _FIB, f"Table 7.2-1 grade {_g} (p. 200)", "eps_c1 as printed in the design-chapter table (see discrepancy key)", "C01")
_T721_HSC = {  # grade: (eps_c2, eps_cu2, n, eps_c3, eps_cu3) as printed; eps_cu3 at C60 is printed ".9"; "2,7", "1,3" printed with commas
    "C55": (2.2, 3.1, 1.75, 1.8, 3.1), "C60": (2.3, 2.9, 1.6, 1.9, 2.9), "C70": (2.4, 2.7, 1.45, 2.0, 2.7),
    "C80": (2.5, 2.6, 1.4, 2.2, 2.6), "C90": (2.6, 2.6, 1.4, 2.3, 2.6), "C100": (2.7, 2.7, 1.3, 2.4, 2.4)}
for _g, (_c2, _cu2, _nn, _c3, _cu3) in _T721_HSC.items():
    _loc = f"Table 7.2-1 grade {_g} (p. 200)"
    _add(f"fib2010.t721.{_g}.eps_c2", _c2, "per_mille", _FIB, _loc, "parabola-rectangle strain at peak (design)", "C01")
    _add(f"fib2010.t721.{_g}.eps_cu2", _cu2, "per_mille", _FIB, _loc, "parabola-rectangle ultimate strain (design)", "C01")
    _add(f"fib2010.t721.{_g}.n", _nn, "1", _FIB, _loc, "parabola exponent (design)", "C01")
    _add(f"fib2010.t721.{_g}.eps_c3", _c3, "per_mille", _FIB, _loc, "bilinear strain at peak (design)", "C01")
    _add(f"fib2010.t721.{_g}.eps_cu3", _cu3, "per_mille", _FIB, _loc, "bilinear ultimate strain (design; C60 printed '.9', read as 2.9)", "C01")
for _n, _v, _u, _loc, _m in (
    ("t721_vs_t518_eps_c1_C50", 2.5, "per_mille", "Table 7.2-1 (p. 200) vs Table 5.1-8 (p. 83)",
     "Table 7.2-1 prints eps_c1 = 1.8/1.9/2.4/2.5/2.5/2.6 per mille at C12/C16/C45/C50/C55/C60; Table 5.1-8 prints 1.9/2.0/2.5/2.6/2.6/2.7. "
     "Table 7.2-1 refers to Table 5.1-8 for eps_c1. Value stored: Table 7.2-1 at C50. Bulletin 65 (L101) Table 5.1-8 equals L066 Table 5.1-8"),
    ("t515_C45_fctk_max", 4.8, "MPa", "Table 5.1-5 (p. 77) vs Eq. 5.1-5 and Table 7.2-1 (p. 200)",
     "Table 5.1-5 prints fctk,max 4.8 at C45; 1.3 x 0.3 x 45^(2/3) = 4.93 (4.9), and Table 7.2-1 prints fctk,0.95 = 4.9. Same 4.8 in L101"),
    ("GF_unit_in_w1", 1000.0, "1", "Eq. 5.1-9 (p. 78) vs Eqs. 5.1-31/32 (p. 84)",
     "Eq. 5.1-9 gives GF in N/m; the w1 definition says 'GF in N/mm from Eq. (5.1-9)'. w1 = GF/fctm in mm needs GF in N/mm (divide N/m by 1000). Same wording in L101"),
    ("confinement_alpha_forms", 2.0, "1", "Sec. 7.2.3.1.6 (p. 203) vs Eq. 7.4-34 (p. 261)",
     "design confinement uses (1 - sc/ac)(1 - sc/bc)(1 - sum bi^2/6/(ac bc)); the seismic Eq. 7.4-34 uses (1 - sh/2bo)(1 - sh/2ho)(1 - sum bi^2/6/(bo ho)): factor 2 on the spacing terms differs"),
    ("k_definition", 1.05, "1", "Eq. 7.2-10 (p. 201) vs Eq. 5.1-26 (p. 82)",
     "Eq. 7.2-10 defines k = 1.05 Ecm eps_c1/fcm; Eq. 5.1-26 defines k = Eci/Ec1 (Table 5.1-8). C30: 1.05 x 33600 x 0.0023/38 = 2.14 against the printed 2.04"),
    ("t721_C100_hsc_row", 1.3, "1", "Table 7.2-1 grade C100 (p. 200) vs its analytical relations (p. 200)",
     "at C100 the printed eps_cu2 2.7, n 1.3 and eps_cu3 2.4 do not follow the printed relations (2.6, 1.40, 2.6 with (90 - fck)^4); C55 to C90 follow them. Value stored: printed n"),
    ("grade_series_omits_C55", 55.0, "MPa", "Sec. 5.1.2 (p. 76) vs Tables 5.1-3, 5.1-5, 5.1-7, 5.1-8",
     "the grade series in Sec. 5.1.2 lists C50, C60 (no C55) while every Sec. 5.1 table includes C55"),
):
    _add("fib2010.discrepancy." + _n, _v, _u, _FIB, _loc, "DOCUMENTED_DISCREPANCY: " + _m, "C01")

# ------------------------------------------------------------------ Murugesan Reddiar 2009 (Texas A&M MSc thesis, supervisor J. B. Mander)
_MUR = "L099"
_add("murugesan2009.eps_co.base", 0.0015, "1", _MUR, "Eq. 91 (p. 32)", "eps_co = 0.0015 + f'c/70000 (f'c in MPa)", "W07")
_add("murugesan2009.eps_co.divisor", 70000.0, "1", _MUR, "Eq. 91", "divisor of f'c in eps_co, MPa", "W07")
_add("murugesan2009.Ec.coeff", 5000.0, "1", _MUR, "Eq. 92", "Ec = 5000 sqrt(f'c), MPa", "W07")
_add("murugesan2009.eps_cc.slope", 5.0, "1", _MUR, "Eq. 90 (p. 31)", "eps_cc = eps_co (1 + 5 (K - 1))", "W07")
_add("murugesan2009.eps_c1", 0.0036, "1", _MUR, "Sec. 2.1 text after Eq. 99 (p. 32)", "unconfined strain at the end of the first post-peak segment", "W07")
_add("murugesan2009.fcu.intercept", 12.0, "MPa", _MUR, "Eq. 96 (p. 32); also Eq. 88 and 98", "fcu = 12 + f'c (K - 1) in MPa; the 12 MPa intercept", "W07")
_add("murugesan2009.eps_sp.base", 0.012, "1", _MUR, "Eq. 95", "eps_sp = 0.012 - 0.0001 f'c", "W07")
_add("murugesan2009.eps_sp.slope", 0.0001, "1", _MUR, "Eq. 95", "slope of eps_sp on f'c (per MPa)", "W07")
_add("murugesan2009.xu_confined", 5.0, "1", _MUR, "Sec. 2.1 text after Eq. 89 (p. 31)", "x_u = eps_cu/eps_cc = 5 for confined concrete (hoop fracture strain)", "W07")
_add("murugesan2009.ef_offset", 0.004, "1", _MUR, "Appendix MATLAB listing concretestresses.m: ef = ecu + 0.004", "confined failure strain eps_f = eps_cu + 0.004 (code listing only; not stated in the text)", "W07")
_add("murugesan2009.timber.alpha", 0.8, "1", _MUR, "Sec. 3.3 and conclusion vii", "stress-block alpha suggested for nominal timber strength", "W07")
_add("murugesan2009.timber.beta", 0.67, "1", _MUR, "Sec. 3.3 and conclusion vii", "stress-block beta suggested for nominal timber strength", "W07")
_add("murugesan2009.example.b", 500.0, "mm", _MUR, "Sec. 3.4", "worked-example column breadth = depth", "W07")
_add("murugesan2009.example.cover", 25.0, "mm", _MUR, "Sec. 3.4", "clear cover", "W07")
_add("murugesan2009.example.fc", 30.0, "MPa", _MUR, "Sec. 3.4", "concrete f'c", "W07")
_add("murugesan2009.example.eps_co", 0.002, "1", _MUR, "Sec. 3.4", "strain at peak", "W07")
_add("murugesan2009.example.eps_c1", 0.0036, "1", _MUR, "Sec. 3.4", "eps_c1", "W07")
_add("murugesan2009.example.fc1", 12.0, "MPa", _MUR, "Sec. 3.4", "f_c1", "W07")
_add("murugesan2009.example.eps_sp", 0.007, "1", _MUR, "Sec. 3.4", "spalling strain used in the example (Eq. 95 would give 0.009)", "W07")
_add("murugesan2009.example.Ec", 27000.0, "MPa", _MUR, "Sec. 3.4", "modulus used in the example (Eq. 92 would give 27386)", "W07")
_add("murugesan2009.example.timber.fcw", 50.0, "MPa", _MUR, "Sec. 3.4", "timber compression peak strength", "W07")
_add("murugesan2009.example.timber.ecow", 0.005, "1", _MUR, "Sec. 3.4", "timber compression peak strain", "W07")
_add("murugesan2009.example.timber.fc1w", 30.0, "MPa", _MUR, "Sec. 3.4", "timber compression post-peak stress", "W07")
_add("murugesan2009.example.timber.ec1w", 0.012, "1", _MUR, "Sec. 3.4", "timber compression post-peak strain", "W07")
_add("murugesan2009.example.timber.espcw", 0.15, "1", _MUR, "Sec. 3.4", "timber compression failure strain", "W07")
_add("murugesan2009.example.timber.Ecw", 10700.0, "MPa", _MUR, "Sec. 3.4", "timber modulus in compression", "W07")
_add("murugesan2009.example.timber.ftw", 40.0, "MPa", _MUR, "Sec. 3.4", "timber tension peak strength", "W07")
_add("murugesan2009.example.timber.etow", 0.005, "1", _MUR, "Sec. 3.4", "timber tension peak strain", "W07")
_add("murugesan2009.example.timber.ft1w", 20.0, "MPa", _MUR, "Sec. 3.4", "timber tension post-peak stress", "W07")
_add("murugesan2009.example.timber.et1w", 0.0075, "1", _MUR, "Sec. 3.4", "timber tension post-peak strain", "W07")
_add("murugesan2009.example.timber.esptw", 0.01, "1", _MUR, "Sec. 3.4", "timber tension failure strain", "W07")
_add("murugesan2009.example.timber.Etw", 9000.0, "MPa", _MUR, "Sec. 3.4", "timber modulus in tension", "W07")
_add("murugesan2009.example.steel.fy", 430.0, "MPa", _MUR, "Sec. 3.4", "longitudinal steel yield", "W07")
_add("murugesan2009.example.steel.Es", 200000.0, "MPa", _MUR, "Sec. 3.4", "longitudinal steel modulus", "W07")
_add("murugesan2009.example.steel.fu", 650.0, "MPa", _MUR, "Sec. 3.4", "longitudinal steel ultimate", "W07")
_add("murugesan2009.example.steel.eu", 0.12, "1", _MUR, "Sec. 3.4", "ultimate strain", "W07")
_add("murugesan2009.example.steel.esh", 0.012, "1", _MUR, "Sec. 3.4", "strain at hardening start", "W07")
_add("murugesan2009.example.steel.Esh", 8000.0, "MPa", _MUR, "Sec. 3.4", "hardening modulus", "W07")
_add("murugesan2009.example.steel.db", 25.0, "mm", _MUR, "Sec. 3.4", "longitudinal bar diameter", "W07")
_add("murugesan2009.example.steel.fyh", 430.0, "MPa", _MUR, "Sec. 3.4", "stirrup yield", "W07")
_add("murugesan2009.example.steel.ds", 12.0, "mm", _MUR, "Sec. 3.4", "stirrup diameter", "W07")
_add("murugesan2009.example.steel.s", 100.0, "mm", _MUR, "Sec. 3.4", "stirrup spacing", "W07")
# Added 2026-12-05 after the page-by-page read (ledger: engineering/agent_edits/20261205_L099_murugesan_full_read.md)
_add("murugesan2009.tension.fraction_of_compression", 0.1, "1", _MUR, "Sec. 2.2 (p. 34)", "tension parameters of unconfined concrete taken as one tenth of the compression values when not measured", "W07")
_add("murugesan2009.steel.eq130.r", 20.0, "1", _MUR, "Eq. 130 (p. 40)", "exponent 20 in both terms of the single-equation steel model", "W07")
_add("murugesan2009.steel.eq130.q", 0.05, "1", _MUR, "Eq. 130 (p. 40)", "outer exponent 0.05 of the single-equation steel model", "W07")
for _n, _v, _u, _m in (
    ("b", 600.0, "mm", "breadth"), ("h", 600.0, "mm", "height"), ("cover", 50.0, "mm", "clear cover"), ("length", 1500.0, "mm", "column length"),
    ("P", 2000.0, "kN", "axial load"), ("fc", 30.0, "MPa", "f'c"), ("fcc", 45.0, "MPa", "f'cc (K = 1.5)"),
    ("eps_co", 0.0019, "1", "eps_co as printed (Eq. 91 gives 0.001929)"), ("eps_sp", 0.009, "1", "spalling strain (Eq. 95)"),
    ("eps_cc", 0.00675, "1", "eps_cc (Eq. 90)"), ("Ec", 27387.0, "MPa", "Ec as printed (Eq. 92 gives 27386.1)"),
    ("steel.fy", 430.0, "MPa", "fy"), ("steel.Es", 200000.0, "MPa", "Es"), ("steel.fu", 650.0, "MPa", "fsu"), ("steel.eu", 0.12, "1", "esu"),
    ("steel.esh", 0.008, "1", "esh (the Sec. 3.4 study uses 0.012)"), ("steel.Esh", 8000.0, "MPa", "Esh"), ("steel.fyh", 430.0, "MPa", "fyh"),
    ("steel.db", 25.0, "mm", "longitudinal bar diameter"), ("steel.ds", 12.0, "mm", "stirrup diameter"), ("steel.s", 100.0, "mm", "stirrup spacing"),
):
    _add("murugesan2009.example24." + _n, _v, _u, _MUR, "Sec. 2.4 numerical example (p. 41)", "Sec. 2.4 moment-curvature example: " + _m, "W07")
for _n, _v, _u, _loc, _m in (
    ("listing_confined_poststress_terms", 0.9475, "1", "Appendix III stress-block listing (printed pp. 96-99, PDF 106-109) vs Eqs. 107-112 and Table 8 (printed p. 46)",
     "the listing writes the confined post-peak stress-block terms with (12 - fc)/(2 fc) and (12 + fc)/(2 fc), without K; the printed Eqs. 107-114 "
     "carry 2Kf'c and 12 + f'c(2K - 1); Table 8 (confined alpha 0.9475, beta 0.9257 at 2 eps_cc) agrees with the printed equations, not with the listing"),
    ("tables7_8_cover_alpha_beta", 0.2898, "1", "Tables 7 and 8 (p. 46)",
     "cover and core rows list strain -0.0090 and alpha 0.2898, beta 1.3341 (values at eps_sp) while the printed forces (-1007.4, -693.2 kN) "
     "correspond to the actual extreme-fibre strain beyond eps_sp; equilibrium totals are consistent with the forces"),
    ("eq100_vs_eq105_reference_strength", 45.0, "MPa", "Eqs. 100, 103 (pp. 34-35) vs Eqs. 105-118 and 128 (pp. 35-40)",
     "Eqs. 100 and 103 normalise by f'c; the closed forms (via Kf'c in Eqs. 107-118), Eq. 128 and Tables 3-8 normalise confined concrete by f'cc = K f'c "
     "(45 MPa in the example)"),
):
    _add("murugesan2009.discrepancy." + _n, _v, _u, _MUR, _loc, "DOCUMENTED_DISCREPANCY: " + _m, "W07")

# ------------------------------------------------------------------ Dehghani and Tobber 2026 (L020), Structures 83, 110897, damped-outrigger R factors
_DT = "L020"
_add("dehghani2026.a.near_top", 0.7, "1", _DT, "Table 1", "outrigger location a = H_outrigger/H, lower value studied", "W05")
_add("dehghani2026.a.roof", 1.0, "1", _DT, "Table 1", "outrigger at the roof", "W05")
_add("dehghani2026.rw_eff.low", 3.0, "1", _DT, "Table 1", "effective wall reduction factor, lowest studied", "W05")
_add("dehghani2026.rw_eff.mid", 4.5, "1", _DT, "Table 1", "effective wall reduction factor, middle value", "W05")
_add("dehghani2026.rw_eff.high", 6.0, "1", _DT, "Table 1", "effective wall reduction factor, highest studied", "W05")
_add("dehghani2026.alpha_f.s0", 0.0, "1", _DT, "Table 1", "alpha_f = 0: no outrigger (cantilever wall)", "W05")
_add("dehghani2026.alpha_f.s1", 0.3, "1", _DT, "Table 1", "alpha_f, stories 30/50/70 only", "W05")
_add("dehghani2026.alpha_f.s2", 0.5, "1", _DT, "Table 1", "alpha_f, all heights", "W05")
_add("dehghani2026.alpha_f.s3", 0.7, "1", _DT, "Table 1", "alpha_f, stories 30/50/70 only", "W05")
_add("dehghani2026.alpha_f.s4", 0.9, "1", _DT, "Table 1", "alpha_f, all heights", "W05")
_add("dehghani2026.rotg.min", 1.0, "1", _DT, "Table 1", "R_OTG integer set 1..7 (30, 50, 70 stories): first value", "W05")
_add("dehghani2026.rotg.max", 7.0, "1", _DT, "Table 1", "R_OTG integer set 1..7: last value", "W05")
_add("dehghani2026.rotg.scaled.0", 0.2, "1", _DT, "Table 1", "R_OTG = 0.2 R_w (40 and 60 stories)", "W05")
_add("dehghani2026.rotg.scaled.1", 0.6, "1", _DT, "Table 1", "R_OTG = 0.6 R_w", "W05")
_add("dehghani2026.rotg.scaled.2", 1.0, "1", _DT, "Table 1", "R_OTG = 1.0 R_w", "W05")
_add("dehghani2026.rotg.scaled.3", 1.4, "1", _DT, "Table 1", "R_OTG = 1.4 R_w", "W05")
_add("dehghani2026.rotg.scaled.4", 1.8, "1", _DT, "Table 1", "R_OTG = 1.8 R_w", "W05")
_add("dehghani2026.rotg.recommended.low", 2.0, "1", _DT, "Abstract", "generally optimal R_OTG range, lower end (depends on alpha_f and R_w)", "W05")
_add("dehghani2026.rotg.recommended.high", 4.0, "1", _DT, "Abstract", "generally optimal R_OTG range, upper end", "W05")
_add("dehghani2026.code_r.nbc2020", 5.6, "1", _DT, "Sec. 2.3", "R = Rd Ro of NBC 2020 for the wall", "W05")
_add("dehghani2026.code_r.asce7_22", 6.0, "1", _DT, "Sec. 2.3", "R of ASCE 7-22 for the wall", "W05")
_add("dehghani2026.n_ground_motions", 23.0, "1", _DT, "Sec. 3.1 and 3.2", "ground motions per prototype (PEER NGA-West2, M 5.0 to 8.0)", "W05")
_add("dehghani2026.n_prototypes_reported", 990.0, "1", _DT, "Abstract and Sec. 3.1", "prototype archetypes reported", "W05")
_add("dehghani2026.n_time_histories_reported", 45540.0, "1", _DT, "Sec. 3.1", "total time-history analyses reported (twice 990 x 23)", "W05")
_add("dehghani2026.stories.min", 30.0, "1", _DT, "Table 1", "shortest prototype", "W05")
_add("dehghani2026.stories.max", 70.0, "1", _DT, "Table 1", "tallest prototype", "W05")
_add("dehghani2026.tmin_factor", 0.2, "1", _DT, "Sec. 3.2", "Tmin = 0.2 T1 of the shortest prototype in the spectral matching range", "W05")
_add("dehghani2026.tmax_factor", 1.5, "1", _DT, "Sec. 3.2", "Tmax = 1.5 T1 of the tallest prototype", "W05")

# ------------------------------------------------------------------ Naseri, Amini and Haji Kazemi 2024 (L029), Innov. Infrastruct. Solut., PNVD outriggers, far fault
_NA = "L029"
_add("naseri2024.pnvd.alpha", 0.5, "1", _NA, "Table 7", "damper velocity exponent alpha (50-60-70 stories)", "W05")
_add("naseri2024.pnvd.inherent_damping", 0.05, "1", _NA, "Table 7", "inherent structural damping ratio (5-5-5 percent)", "W05")
_add("naseri2024.pnvd.total_damping", 0.2, "1", _NA, "Table 7", "damping of the structure with viscous dampers (20-20-20 percent)", "W05")
_add("naseri2024.pnvd.K.s50", 73355250.0, "1", _NA, "Table 7 (header: N/mm)", "non-linear damper stiffness K, 50 stories, as printed; the unit N/mm is the table header, not independently checked", "W05")
_add("naseri2024.pnvd.K.s60", 57858600.0, "1", _NA, "Table 7 (header: N/mm)", "K, 60 stories, as printed", "W05")
_add("naseri2024.pnvd.K.s70", 65376757.0, "1", _NA, "Table 7 (header: N/mm)", "K, 70 stories, as printed", "W05")
_add("naseri2024.pnvd.Cd.s50", 115984834.0, "1", _NA, "Table 7 (header: N (s/m)^alpha)", "damper damping coefficient Cd, 50 stories, as printed", "W05")
_add("naseri2024.pnvd.Cd.s60", 91482479.0, "1", _NA, "Table 7", "Cd, 60 stories, as printed", "W05")
_add("naseri2024.pnvd.Cd.s70", 103369729.0, "1", _NA, "Table 7", "Cd, 70 stories, as printed", "W05")
_add("naseri2024.site.Sds", 0.13, "1", _NA, "Table 8", "design spectral acceleration SDS (g), site class D, Chicago", "W05")
_add("naseri2024.site.Sd1", 0.1, "1", _NA, "Table 8", "design spectral acceleration SD1 (g)", "W05")
_add("naseri2024.site.T0", 0.15, "1", _NA, "Table 8", "T0 (s)", "W05")
_add("naseri2024.site.Ts", 0.77, "1", _NA, "Table 8", "TS (s)", "W05")
_add("naseri2024.site.TL", 12.0, "1", _NA, "Table 8", "TL (s)", "W05")
_add("naseri2024.records.n", 3.0, "1", _NA, "Table 9", "number of far-fault records", "W05")
_add("naseri2024.records.distance_min_km", 15.0, "km", _NA, "Table 9 (PDF p. 6)", "distance to the seismic source, lower limit", "W05")
_add("naseri2024.records.distance_max_km", 40.0, "km", _NA, "Table 9 (PDF p. 6)", "distance to the seismic source, upper limit", "W05")
_add("naseri2024.records.vs30_min", 183.0, "1", _NA, "Table 9", "Vs30 lower limit (m/s)", "W05")
_add("naseri2024.records.vs30_max", 366.0, "1", _NA, "Table 9", "Vs30 upper limit (m/s)", "W05")
_add("naseri2024.records.mw_min", 5.0, "1", _NA, "Table 9", "magnitude lower limit", "W05")
_add("naseri2024.records.mw_max", 8.0, "1", _NA, "Table 9", "magnitude upper limit", "W05")
_add("naseri2024.text.drift.s50.diagonal", 25.37, "1", _NA, "Sec. 4 text on Table 13", "maximum drift reduction percent, 50 stories, PNVDs diagonal in the outrigger (THF 3, 4 m)", "W05")
_add("naseri2024.text.drift.s50.vertical", 18.02, "1", _NA, "Sec. 4 text on Table 13", "50 stories, PNVDs vertical between columns and outrigger (THF 1, 92 m)", "W05")
_add("naseri2024.text.drift.s60.vertical", 76.31, "1", _NA, "Sec. 4 text on Table 14", "60 stories vertical (THF 2, 208 m)", "W05")
_add("naseri2024.text.drift.s60.diagonal", 21.03, "1", _NA, "Sec. 4 text on Table 14", "60 stories diagonal (THF 3, 56 m)", "W05")
_add("naseri2024.text.drift.s70.vertical", 44.55, "1", _NA, "Sec. 4 text on Table 15", "70 stories vertical (THF 3, 260 m)", "W05")
_add("naseri2024.text.drift.s70.diagonal", 24.86, "1", _NA, "Sec. 4 text on Table 15", "70 stories diagonal (THF 3, 244 m)", "W05")
_add("naseri2024.text.acc.s50.diagonal", 27.39, "1", _NA, "Sec. 4 text on Table 16", "maximum acceleration reduction percent, 50 stories diagonal (THF 3, 200 m)", "W05")
_add("naseri2024.text.acc.s50.vertical", 8.6, "1", _NA, "Sec. 4 text on Table 16", "50 stories vertical (THF 1, 196 m)", "W05")
_add("naseri2024.text.acc.s60.vertical", 64.99, "1", _NA, "Sec. 4 text on Table 17", "60 stories vertical (THF 2, 164 m)", "W05")
_add("naseri2024.text.acc.s60.diagonal", 26.02, "1", _NA, "Sec. 4 text on Table 17", "60 stories diagonal (THF 1, 172 m)", "W05")
_add("naseri2024.text.acc.s70.vertical", 51.01, "1", _NA, "Sec. 4 text on Table 18", "70 stories vertical (THF 2, 136 m)", "W05")
_add("naseri2024.text.acc.s70.diagonal", 36.78, "1", _NA, "Sec. 4 text on Table 18", "70 stories diagonal (THF 2, 140 m)", "W05")
_add("naseri2024.abstract.r1", 25.56, "1", _NA, "Abstract", "first of six percentages listed 'respectively' for drift and acceleration of 50, 60, 70 stories", "W05")
_add("naseri2024.abstract.r2", 27.4, "1", _NA, "Abstract", "second of six", "W05")
_add("naseri2024.abstract.r3", 74.05, "1", _NA, "Abstract", "third of six", "W05")
_add("naseri2024.abstract.r4", 64.98, "1", _NA, "Abstract", "fourth of six", "W05")
_add("naseri2024.abstract.r5", 36.88, "1", _NA, "Abstract", "fifth of six", "W05")
_add("naseri2024.abstract.r6", 40.63, "1", _NA, "Abstract", "sixth of six", "W05")

# ------------------------------------------------------------------ NIST TN 2254 (2023) sensitivity-analysis review
_NIST = "L100"
_add("nist2254.oat.pct", 0.2, "1", _NIST, "Sec. 2.1.1", "one-at-a-time variation of 20 percent of the mean or base value", "W05")
_add("nist2254.oat.std_multiple", 1.0, "1", _NIST, "Sec. 2.1.1", "one-at-a-time variation of one standard deviation", "W05")
_add("nist2254.importance.uncertainty_std", 2.0, "1", _NIST, "Sec. 2.1.1 (importance factors)", "parameter uncertainty is two standard deviations of the input", "W05")
_add("nist2254.importance.five_point_std_inner", 2.0, "1", _NIST, "Sec. 2.1.1", "five-point OAT: model at the mean, +-2 STD ...", "W05")
_add("nist2254.importance.five_point_std_outer", 4.0, "1", _NIST, "Sec. 2.1.1", "... and +-4 STD", "W05")
_add("nist2254.uniform.halfwidth_in_sigma", 1.7320508075688772, "1", _NIST, "Sec. 3.10 (printed p. 28, PDF p. 38): Haselton et al. bounds mu +- sqrt(3) sigma (corrected 2026-12-05; the print does not say 'uniform')", "bound offset sqrt(3) in sigmas used by Haselton et al. as summarised by NIST; it equals the half-width of a uniform distribution with standard deviation sigma (interpretation, not printed)", "W05")
# Added 2026-12-05 after the page-by-page read (ledger: engineering/agent_edits/20261205_L100_nist_tn2254_full_read.md)
_add("nist2254.oat.runs_per_variable", 2.0, "1", _NIST, "Sec. 3.21 (2N + 1) and Sec. 3.10 (2 x 10 + 1)", "model runs per random variable in an OAT Tornado study (lower and upper bound)", "W05")
_add("nist2254.oat.reference_runs", 1.0, "1", _NIST, "Sec. 3.21 (2N + 1) and Sec. 3.10 (2 x 10 + 1)", "reference run with all variables at their mean", "W05")
_add("nist2254.factorial.levels", 2.0, "1", _NIST, "Sec. 2.1.1 (factorial design: 2^N runs)", "levels of a two-level factorial design", "W05")
_add("nist2254.porter.p10_factor_cov0p1", 0.872, "1", _NIST, "Sec. 3.1 (p. 11)", "10th percentile of a normal variable with COV 0.1, in units of the nominal value", "W05")
_add("nist2254.porter.p90_factor_cov0p1", 1.128, "1", _NIST, "Sec. 3.1 (p. 11)", "90th percentile of a normal variable with COV 0.1, in units of the nominal value", "W05")
for _n, _v, _loc, _m in (
    ("eq13_denominator_typography", 13.0, "Eq. 13 (p. 8)", "value is the equation number (a locator code, not a quantity); the printed denominator reads (x_ij - xbar_i^2 sum (y_j - ybar^2)); the standard Pearson form is implemented"),
    ("sc_label", 2.0, "Sec. 2.1.1, Eq. 2 (p. 4)", "value is the equation number (a locator code, not a quantity); the bullet names SC 'Sentime-consuming'; the measure is the nominal-range sensitivity coefficient (y_max - y_min)/y_max"),
    ("algorithm1_line7_centering", 7.0, "Algorithm 1 line 7 (p. 75)", "value is the algorithm line number (a locator code, not a quantity); AMBIGUITY rather than error: line 7 sums |T_max/T_ref| + |T_min/T_ref|, which is 2 for an insensitive input, while the comment says 'centered at one' (possibly meaning each normalised bar end); implemented as printed"),
    ("eq19_pooled_ranks", 19.0, "Eq. 19 (p. 10)", "value is the equation number (a locator code, not a quantity); the set the ranks of U1 are taken in is not stated; pooled U of both samples used (MODEL_ASSUMPTION_NOT_IN_SOURCE)"),
    ("eq17_summation_points", 17.0, "Eq. 17 (p. 10)", "value is the equation number (a locator code, not a quantity); the points of the sum are not stated; the pooled sample values are used (MODEL_ASSUMPTION_NOT_IN_SOURCE)"),
):
    _add("nist2254.discrepancy." + _n, _v, "1", _NIST, _loc, "DOCUMENTED_DISCREPANCY: " + _m, "W05")

# ------------------------------------------------------------------ Kolozvari et al. validation specimens (L047 Table 2, L007 Tables 1-3)
_KV = "L047"
_add("kolozvari2021.TUA.tw", 150.0, "mm", _KV, "Table 2 TUA", "wall thickness of U-shaped specimen", "W06")
_add("kolozvari2021.TUA.fc", 77.9, "MPa", _KV, "Table 2 TUA", "concrete compressive strength", "W06")
_add("kolozvari2021.TUA.axial_ratio", 0.02, "1", _KV, "Table 2 TUA", "N/(Ag f'c)", "W06")
_add("kolozvari2021.TUA.rho_h_web", 0.0030, "1", _KV, "Table 2 TUA", "horizontal web reinforcement ratio (printed in percent)", "W06")
_add("kolozvari2021.TUB.tw", 100.0, "mm", _KV, "Table 2 TUB", "wall thickness of U-shaped specimen", "W06")
_add("kolozvari2021.TUB.fc", 54.7, "MPa", _KV, "Table 2 TUB", "concrete compressive strength", "W06")
_add("kolozvari2021.TUB.axial_ratio", 0.04, "1", _KV, "Table 2 TUB", "N/(Ag f'c)", "W06")
_add("kolozvari2021.TUB.rho_h_web", 0.0045, "1", _KV, "Table 2 TUB", "horizontal web reinforcement ratio (printed in percent)", "W06")
_add("kolozvari2021.TUC.tw", 100.0, "mm", _KV, "Table 2 TUC", "wall thickness of U-shaped specimen", "W06")
_add("kolozvari2021.TUC.fc", 42.0, "MPa", _KV, "Table 2 TUC", "concrete compressive strength", "W06")
_add("kolozvari2021.TUC.axial_ratio", 0.06, "1", _KV, "Table 2 TUC", "N/(Ag f'c)", "W06")
_add("kolozvari2021.TUC.rho_h_web", 0.0045, "1", _KV, "Table 2 TUC", "horizontal web reinforcement ratio (printed in percent)", "W06")
_add("kolozvari2021.TUD.tw", 100.0, "mm", _KV, "Table 2 TUD", "wall thickness of U-shaped specimen", "W06")
_add("kolozvari2021.TUD.fc", 41.5, "MPa", _KV, "Table 2 TUD", "concrete compressive strength", "W06")
_add("kolozvari2021.TUD.axial_ratio", 0.15, "1", _KV, "Table 2 TUD", "N/(Ag f'c)", "W06")
_add("kolozvari2021.TUD.rho_h_web", 0.0057, "1", _KV, "Table 2 TUD", "horizontal web reinforcement ratio (printed in percent)", "W06")
_add("kolozvari2021.shear_span.ns", 2.81, "1", _KV, "Table 2", "M/(V lw) in the N-S direction, all four specimens", "W06")
_add("kolozvari2021.shear_span.ew", 2.58, "1", _KV, "Table 2", "M/(V lw) in the E-W direction, all four specimens", "W06")
_add("kolozvari2021.flange_width", 1050.0, "mm", _KV, "Sec. 5.1 text", "flange outside width of the four U-shaped specimens", "W06")
_add("kolozvari2021.web_width", 1300.0, "mm", _KV, "Sec. 5.1 text", "web outside width", "W06")
_KB = "L007"
_add("kolozvari2023.tuc.tw", 100.0, "mm", _KB, "Table 2", "TUC wall thickness", "W06")
_add("kolozvari2023.tuc.fc", 42.0, "MPa", _KB, "Table 2", "TUC f'c", "W06")
_add("kolozvari2023.tuc.axial_ratio", 0.06, "1", _KB, "Table 2", "TUC N/(Ag f'c)", "W06")
_add("kolozvari2023.tuc.rho_h_web", 0.0045, "1", _KB, "Table 2", "TUC horizontal web ratio (0.45 percent)", "W06")
_add("kolozvari2023.box.hw", 700.0, "mm", _KB, "Table 3", "box-wall specimens SD-06-00 and SD-06-45: height", "W06")
_add("kolozvari2023.box.lw", 1500.0, "mm", _KB, "Table 3", "length", "W06")
_add("kolozvari2023.box.shear_span", 0.6, "1", _KB, "Table 3", "M/(V lw)", "W06")
_add("kolozvari2023.box.rho_v", 0.012, "1", _KB, "Table 3", "vertical ratio 1.2 percent", "W06")
_add("kolozvari2023.box.rho_h", 0.012, "1", _KB, "Table 3", "horizontal ratio 1.2 percent", "W06")
_add("kolozvari2023.box.fc.sd0600", 30.7, "MPa", _KB, "Table 3", "f'c of SD-06-00", "W06")
_add("kolozvari2023.box.fc.sd0645", 33.2, "MPa", _KB, "Table 3", "f'c of SD-06-45", "W06")
_add("kolozvari2023.box.eps_c", 0.003, "1", _KB, "Table 3", "strain at peak stress used", "W06")
_add("kolozvari2023.box.fy", 357.0, "MPa", _KB, "Table 3", "steel yield strength", "W06")
_add("kolozvari2023.conv.increment_in", 0.01, "in", _KB, "Table 1, printed p. 5 (PDF p. 5)", "analysis displacement increment", "W06")
_add("kolozvari2023.conv.steps", 2636.0, "1", _KB, "Table 1", "analysis steps", "W06")
_add("kolozvari2023.conv.rate.sfi_mvlem", 0.402, "1", _KB, "Table 1", "current-tangent convergence rate, SFI-MVLEM", "W06")
_add("kolozvari2023.conv.rate.sfi_mvlem3d", 0.453, "1", _KB, "Table 1", "SFI-MVLEM-3D", "W06")
_add("kolozvari2023.conv.rate.e_sfi_mvlem3d", 0.874, "1", _KB, "Table 1", "E-SFI-MVLEM-3D (proposed)", "W06")

# ------------------------------------------------------------------ Charney 2008 (L045), J. Struct. Eng. 134(4), 581-592, Rayleigh damping example
_CH = "L045"
_add("charney2008.example.xi", 0.02, "1", _CH, "Sec. Rayleigh Damping for Elastic System as Depicted in Fig. 1", "damping ratio specified in modes 1 and 3", "W10")
_add("charney2008.example.a0", 0.183, "1", _CH, "same section, text", "mass-proportional coefficient a0 (1/s) from the two-mode fit", "W10")
_add("charney2008.example.a1", 0.00128, "1", _CH, "same section, text", "stiffness-proportional coefficient a1 (s)", "W10")
_add("charney2008.example.mass", 228.0, "1", _CH, "same section, text", "storey mass of the Fig. 1 structure in kN s^2/m (0.183 x 228 = 41.7 kN s/m dashpot)", "W10")
_add("charney2008.example.k_dashpot_stiffness", 86980.0, "1", _CH, "same section, text", "stiffness (kN/m) multiplying a1 to give the 111 kN s/m stiffness-proportional dashpot", "W10")
_add("charney2008.example.c_mass_dashpot", 41.7, "1", _CH, "same section, text", "mass-proportional dashpot constant, kN s/m", "W10")
_add("charney2008.example.c_stiff_dashpot", 111.0, "1", _CH, "same section, text", "stiffness-proportional dashpot constant, kN s/m", "W10")
# Added 2026-12-05 after the page-by-page read (ledger: engineering/agent_edits/20261205_L045_charney2008_full_read.md)
# Unit convention of this block (as for charney2008.example.*): quantities in 1/s, s, 1/s^3 or kN m are stored with unit "1" and the
# physical unit stated in the meaning, because the unit vocabulary has no 1/s or kN m; frequencies use "rad/s".
# Discrepancy keys whose value is an equation or line number (nist2254.discrepancy.*) say so in the meaning.
for _col, _vals in (("o", (5.6, 16.2, 25.6, 32.9, 37.5)), ("c1", (3.95, 11.5, 18.1, 23.3, 26.5)), ("c2", (2.4, 9.8, 16.4, 23.2, 31.0))):
    for _i, _v in enumerate(_vals, 1):
        _add(f"charney2008.table1.{_col}.mode{_i}", _v, "rad/s", _CH, "Table 1 (p. 583)", f"circular frequency, mode {_i}, column {_col} (o original, c1 uniform damage, c2 varied damage)", "W10")
_add("charney2008.case1.stiffness_factor", 0.5, "1", _CH, "Sec. Effect of Global Stiffness Changes (p. 585)", "Case 1: whole stiffness matrix reduced to 50 percent", "W10")
for _i, _v in enumerate((0.9, 0.7, 0.5, 0.3, 0.1), 1):
    _add(f"charney2008.case2.storey_factor.{_i}", _v, "1", _CH, "Sec. Effect of Global Stiffness Changes (p. 585)", f"Case 2 storey stiffness factor, storey {_i} from the top", "W10")
_add("charney2008.case1.approachA_ratio", 1.414, "1", _CH, "p. 585 and Fig. 4", "approach A damping ratio / original ratio, every mode, Case 1", "W10")
_add("charney2008.case1.approachA.a1", 0.00257, "1", _CH, "p. 585", "approach A curve stiffness coefficient (two times a1), Case 1, in s", "W10")
_add("charney2008.case1.approachC.a0", 0.129, "1", _CH, "p. 585", "approach C mass coefficient (1/s), Case 1", "W10")
_add("charney2008.case1.approachC.a1", 0.00181, "1", _CH, "p. 585", "approach C stiffness coefficient, Case 1, in s", "W10")
_add("charney2008.case2.approachA_lower_mode_factor", 2.5, "1", _CH, "p. 586 and Fig. 6", "approach A increase of the lower-mode damping ratio, Case 2", "W10")
_add("charney2008.case2.approachC.a0", 0.084, "1", _CH, "p. 586", "approach C mass coefficient (1/s), Case 2", "W10")
_add("charney2008.case2.approachC.a1", 0.00213, "1", _CH, "p. 586", "approach C stiffness coefficient, Case 2, in s", "W10")
_add("charney2008.eq12.a_minus1", -7.52, "1", _CH, "p. 587 (Eq. 12 curve, 2 percent in modes 1-3)", "coefficient of w^-3 inside 0.5(...), in 1/s^3", "W10")
_add("charney2008.eq12.a0", 0.437, "1", _CH, "p. 587", "coefficient of w^-1 inside 0.5(...), in 1/s", "W10")
_add("charney2008.eq13.a_minus1", -26.04, "1", _CH, "p. 590 (Eq. 13 curve, 2 percent in modes 1 and 3)", "coefficient of w^-3 inside 0.5(...), in 1/s^3", "W10")
_add("charney2008.eq13.a0", 1.064, "1", _CH, "p. 590", "coefficient of w^-1 inside 0.5(...), in 1/s", "W10")
_add("charney2008.hinge_yield_moment", 1271.0, "1", _CH, "p. 588", "yield moment of the bilinear rotational springs, kN m (example input; not used by the thesis)", "W10")
for _n, _v, _u, _loc, _m in (
    ("eq12_a1_printed", 0.00913, "1", "p. 587", "coefficient in s; the Eq. 12 curve prints 0.00913 w; with 2 percent in modes 1-3 the coefficient is 0.000913 (Fig. 7 stays at 0.02 at high frequency); factor-10 misprint"),
    ("local_section_a1", 0.00183, "1", "p. 588", "constant in s; the local-stiffness section calls the stiffness-proportional constant 0.00183 'in the present case', but the same section states the curve 0.5(0.183/w + 0.00128 w)"),
    ("fig1_stiff_dashpot_label", 111.4, "1", "Fig. 1 (p. 582) vs text (p. 583)", "Fig. 1 labels the dashpots 'c = 41.7 kN-sec2/m' and 'c = 111.4 kN-sec2/m' (unit kN s/m in the text; 111 in the text)"),
    ("table1_case1_mode1", 3.95, "rad/s", "Table 1 (p. 583)", "0.707 x the exact first frequency 5.56 is 3.93; 3.95 follows from the rounded 5.6"),
):
    _add("charney2008.discrepancy." + _n, _v, _u, _CH, _loc, "DOCUMENTED_DISCREPANCY: " + _m, "W10")


# ------------------------------------------------------------------ Chalarca, Filiatrault, Perrone 2022, Maxwell FVD on SDoF systems (L004)
_CHL = "L004"
_RW = "FVD_MAXWELL_SENSITIVITY"
_T1 = {"M1": (0.2, 31.4, 0.202, 1.99), "M2": (0.5, 12.6, 1.27, 12.4), "M3": (1.0, 6.28, 5.07, 49.7), "M4": (1.5, 4.19, 11.4, 112.0), "M5": (2.0, 3.14, 20.3, 199.0),
       "M6": (0.8, 7.85, 3.24, 31.8), "M7": (1.7, 3.70, 14.6, 144.0)}
for _n, (_T, _w, _m, _W) in _T1.items():
    _tb = "Table 1" if _n in ("M1", "M2", "M3", "M4", "M5") else "Table 4"
    _add(f"chalarca2022.sdof.{_n}.T", _T, "s", _CHL, _tb, f"elastic period of SDoF system {_n}", _RW)
    _add(f"chalarca2022.sdof.{_n}.omega", _w, "rad/s", _CHL, _tb, f"circular frequency of {_n}", _RW)
    _add(f"chalarca2022.sdof.{_n}.mass", _m, "kN*s2/mm", _CHL, _tb, f"mass of {_n}, kN s2/mm", _RW)
    _add(f"chalarca2022.sdof.{_n}.weight", _W, "MN", _CHL, _tb, f"seismic weight of {_n}", _RW)
_add("chalarca2022.sdof.Kmod", 200.0, "kN/mm", _CHL, "Sec. 2.1", "main spring stiffness of every SDoF system, kept constant while the mass changes", _RW)
_add("chalarca2022.sdof.inherent_damping", 0.02, "1", _CHL, "Sec. 2.1", "inherent damping of the SDoF systems, 2 percent of critical", _RW)
_add("chalarca2022.kd_over_kmod.min", 0.25, "1", _CHL, "Sec. 2.1 and 2.2", "smallest Maxwell spring stiffness ratio Kd/Kmod", _RW)
_add("chalarca2022.kd_over_kmod.max", 5.0, "1", _CHL, "Sec. 2.1 and 2.2", "largest Maxwell spring stiffness ratio Kd/Kmod", _RW)
_add("chalarca2022.n_configurations", 735.0, "1", _CHL, "Sec. 2.2.1", "FVD configurations as printed: 720 Maxwell cases plus 15 dashpot cases", _RW)
_KD = (0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0)
_BP = (0.89, 0.82, 0.71, 0.63, 0.58, 0.50, 0.45, 0.41)
for _r, _b in zip(_KD, _BP):
    _add(f"chalarca2022.braced_period.Kd{_r:g}", _b, "1", _CHL, "Table 3", f"normalized braced period for Kd/Kmod = {_r:g}", _RW)
for _tag, _g in (("0.6DE", 0.36), ("DE", 0.6), ("MCE", 0.9), ("1.33MCE", 1.2)):
    _add(f"chalarca2022.intensity.Sa1s_5pct.{_tag}", _g, "g", _CHL, "Sec. 2.3", f"1.0 s spectral acceleration at 5 percent damping, {_tag}", _RW)
for _tag, _g in (("0.6DE", 0.44), ("DE", 0.73), ("MCE", 1.09), ("1.33MCE", 1.45)):
    _add(f"chalarca2022.intensity.Sa1s_2pct.{_tag}", _g, "g", _CHL, "Sec. 2.3", f"equivalent 1.0 s spectral acceleration at 2 percent damping, {_tag}", _RW)
_X0 = {10: (22.3, 125.2, 226.9, 369.6, 420.1), 20: (17.6, 86.8, 182.9, 276.4, 336.7), 35: (13.8, 66.3, 140.4, 205.2, 259.5)}
_AL = ("1.0", "0.9", "0.7", "0.5", "0.3", "0.1")
_CT = {10: ((1.3, 2.4, 8.6, 30.3, 107, 375.5), (3.2, 6.5, 27.2, 113.5, 470.5, 1941.1), (6.4, 12.9, 52.9, 216, 878.2, 3552), (9.5, 19.5, 81.3, 337.7, 1395.8, 5739.7), (12.7, 25.6, 103.4, 415.7, 1664.3, 6628.8)),
       20: ((2.5, 4.7, 15.9, 53.8, 180.9, 605.2), (6.4, 12.6, 48.8, 188.9, 728.2, 2792), (12.7, 25.3, 99.2, 387.8, 1510.4, 5851.5), (19.1, 37.9, 149.1, 583.9, 2277.3, 8835.7), (25.5, 50.1, 193.4, 744.2, 2850.8, 10863)),
       35: ((4.5, 8, 25.9, 83.5, 267.7, 853.7), (11.1, 21.4, 78.8, 288.9, 1054.9, 3831.9), (22.3, 43, 160.3, 594.6, 2196.2, 8069.6), (33.4, 64.4, 238.6, 880.6, 3236.1, 11830), (44.6, 85.4, 313.1, 1143.4, 4157.6, 15038.4))}
for _xi in (10, 20, 35):
    for _i, _n in enumerate(("M1", "M2", "M3", "M4", "M5")):
        _add(f"chalarca2022.table2.xi{_xi}.{_n}.x0", _X0[_xi][_i], "mm", _CHL, "Table 2", f"(median + 1 sigma) LVD damper elongation at MCE, {_n}, supplemental damping {_xi} percent", _RW)
        for _j, _a in enumerate(_AL):
            _add(f"chalarca2022.table2.xi{_xi}.{_n}.C.a{_a}", _CT[_xi][_i][_j], "kN/(mm/s)^a", _CHL, "Table 2", f"C_L or C_NL, {_n}, {_xi} percent, alpha {_a}, kN s^alpha / mm^alpha", _RW)
_add("chalarca2022.gpr.mean_error.MPFAA", 15.62, "1", _CHL, "Sec. 4.3", "average error percent of the peak floor absolute acceleration model", _RW)
_add("chalarca2022.gpr.mean_error.MPRV", 17.72, "1", _CHL, "Sec. 4.3", "average error percent of the peak relative velocity model", _RW)
_add("chalarca2022.gpr.mean_error.MPFASA", 31.14, "1", _CHL, "Sec. 4.3", "average error percent of the peak floor spectral acceleration model", _RW)
_add("chalarca2022.gpr.mean_error.MPRD", 20.12, "1", _CHL, "Sec. 4.3", "average error percent of the peak relative displacement model", _RW)
_add("chalarca2022.braced_period.mean_diff_pct", 2.2, "1", _CHL, "Sec. 5", "average difference percent between the peak spectral period and the braced period", _RW)
_add("chalarca2022.braced_period.max_diff_pct", 4.9, "1", _CHL, "Sec. 5", "largest difference percent between the peak spectral period and the braced period", _RW)
_add("chalarca2022.efficiency.kd_min_ratio", 2.0, "1", _CHL, "Sec. 5", "Maxwell stiffness below twice the SDoF stiffness leads to inefficient damper implementation", _RW)

_T5 = {"M6": (0.15, 125.0, (7.6, 29.1, 110.4, 417.2, 1569.5)), "M7": (0.30, 189.0, (32.5, 115.6, 410.2, 1450.0, 5100.6))}
for _n, (_xi, _x0, _cs) in _T5.items():
    _add(f"chalarca2022.table5.{_n}.xi", _xi, "1", _CHL, "Table 5", f"supplemental damping ratio of example system {_n}", _RW)
    _add(f"chalarca2022.table5.{_n}.x0", _x0, "mm", _CHL, "Table 5", f"(median + 1 sigma) LVD damper elongation at MCE, example system {_n}", _RW)
    for _a, _c in zip(("1.0", "0.8", "0.6", "0.4", "0.2"), _cs):
        _add(f"chalarca2022.table5.{_n}.C.a{_a}", _c, "kN/(mm/s)^a", _CHL, "Table 5", f"C_L or C_NL of example system {_n}, alpha {_a}, kN s^alpha / mm^alpha", _RW)
_F21 = {"M6": (1.18, 7.75, 1473.32, 188.07), "M7": (0.44, 2.45, 1194.33, 316.47)}
for _n, (_aa, _asa, _rv, _rd) in _F21.items():
    _add(f"chalarca2022.fig21.{_n}.MPFAA", _aa, "g", _CHL, "Fig. 21 panel title", f"control-system maximum peak floor absolute acceleration, {_n}", _RW)
    _add(f"chalarca2022.fig21.{_n}.MPFASA", _asa, "g", _CHL, "Fig. 21 panel title", f"control-system maximum peak floor absolute spectral acceleration, {_n}", _RW)
    _add(f"chalarca2022.fig21.{_n}.MPRV", _rv, "mm/s", _CHL, "Fig. 21 panel title", f"control-system maximum peak response velocity, {_n}", _RW)
    _add(f"chalarca2022.fig21.{_n}.MPRD", _rd, "mm", _CHL, "Fig. 21 panel title", f"control-system maximum peak response displacement, {_n}", _RW)

_add("chalarca2022.gpr.n_training", 2880.0, "1", _CHL, "Sec. 4.2", "training data points: median responses over the FVD configurations and four intensity levels", _RW)
_add("chalarca2022.gpr.R2", 0.99, "1", _CHL, "Sec. 4.2", "coefficient of determination of all four prediction models", _RW)
for _k, _r in (("MPFAA", 0.137), ("MPFASA", 0.150), ("MPRV", 0.081), ("MPRD", 0.072)):
    _add(f"chalarca2022.gpr.max_residual.{_k}", _r, "1", _CHL, "Sec. 4.2", f"maximum absolute residual of the {_k} prediction model (normalized response)", _RW)

# Second, complete read of L004 (2026-12-04). Provenance class is the first token of each meaning: DIRECT_PUBLISHED = printed number or counted printed item;
# DERIVED_FROM_PUBLISHED = arithmetic on printed numbers. Qualitative text thresholds are the authors' statements about their SDoF study (not design limits).
_add("chalarca2022.gm.p695.n_pairs", 22.0, "1", _CHL, "Sec. 2.3", "DIRECT_PUBLISHED: FEMA P-695 far-field set, horizontal record pairs", _RW)
_add("chalarca2022.gm.p695.n_records", 44.0, "1", _CHL, "Sec. 2.3", "DIRECT_PUBLISHED: records whose 5 percent median spectrum is matched to the ASCE 7-16 spectrum", _RW)
_add("chalarca2022.gm.scaling_period", 1.0, "s", _CHL, "Sec. 2.3", "DIRECT_PUBLISHED: period at which the median spectrum is matched to the design spectrum (seismic design category Dmax)", _RW)
_add("chalarca2022.gm.fema355f.n_pairs", 10.0, "1", _CHL, "Sec. 4.3", "DIRECT_PUBLISHED: FEMA-355F record pairs of the application example (Los Angeles, 10 percent in 50 years)", _RW)
_add("chalarca2022.gm.fema355f.n_records", 20.0, "1", _CHL, "Sec. 4.3", "DIRECT_PUBLISHED: FEMA-355F ground motions in total", _RW)
_add("chalarca2022.gm.fema355f.magnitude_min", 6.0, "1", _CHL, "Sec. 4.3", "DIRECT_PUBLISHED: smallest magnitude of the FEMA-355F set", _RW)
_add("chalarca2022.gm.fema355f.magnitude_max", 7.3, "1", _CHL, "Sec. 4.3", "DIRECT_PUBLISHED: largest magnitude of the FEMA-355F set", _RW)
# Sec. 4.3 gives 'Kd/Kmod values of 1.2 and 2.5' for 'M6 and M7'; the pairing M6=1.2, M7=2.5 follows the order of listing (not tied to a system by an explicit label).
_add("chalarca2022.examples.M6.kd_over_kmod", 1.2, "1", _CHL, "Sec. 4.3 text (order of listing)", "DIRECT_PUBLISHED: Maxwell stiffness ratio of example system M6 (pairing by listing order)", _RW)
_add("chalarca2022.examples.M7.kd_over_kmod", 2.5, "1", _CHL, "Sec. 4.3 text (order of listing)", "DIRECT_PUBLISHED: Maxwell stiffness ratio of example system M7 (pairing by listing order)", _RW)
_add("chalarca2022.freq_response.input_amplitude", 0.1, "g", _CHL, "Sec. 3.4.3, Eq. 6 and Fig. 18 discussion", "DIRECT_PUBLISHED: sinusoidal input acceleration amplitude of the frequency-response analysis (SDoF system M2)", _RW)
_add("chalarca2022.freq_response.control_peak_daf", 25.0, "1", _CHL, "Fig. 18 caption", "DIRECT_PUBLISHED: peak dynamic amplification factor of the control system (equals 1/(2 x 0.02))", _RW)
_add("chalarca2022.fig11.M3_peak_period_extreme", 0.41, "s", _CHL, "Sec. 3.4 text (Fig. 11 discussion)", "DIRECT_PUBLISHED: median period of the peak floor spectral acceleration, M3, Kd/Kmod = 5.0, alpha = 0.1 (equals Table 3 value x T1)", _RW)
_add("chalarca2022.conclusion.max_accel_amplification", 1.5, "1", _CHL, "Sec. 5 conclusions", "DIRECT_PUBLISHED: up to 1.5 times the median peak floor absolute or spectral acceleration in the extreme case (high xi, low alpha)", _RW)
_add("chalarca2022.conclusion.high_damping_threshold", 0.20, "1", _CHL, "Sec. 5 conclusions", "DIRECT_PUBLISHED: supplemental damping above which low alpha raises acceleration demand", _RW)
_add("chalarca2022.conclusion.low_alpha_threshold", 0.5, "1", _CHL, "Sec. 5 conclusions", "DIRECT_PUBLISHED: velocity exponent below which high supplemental damping raises acceleration demand", _RW)
_add("chalarca2022.mprd.negligible_kd.xi10_low_intensity", 1.5, "1", _CHL, "Sec. 3.1", "DIRECT_PUBLISHED: Kd/Kmod above which the normalized MPRD no longer depends on Kd (xi = 10 percent, 0.6DE and DE)", _RW)
_add("chalarca2022.mprd.negligible_kd.xi35_low_intensity", 3.0, "1", _CHL, "Sec. 3.1", "DIRECT_PUBLISHED: same, xi = 35 percent", _RW)
_add("chalarca2022.mprd.negligible_kd.high_intensity", 1.5, "1", _CHL, "Sec. 3.1", "DIRECT_PUBLISHED: same, MCE and 1.33MCE", _RW)
_add("chalarca2022.mprd.negligible_kd.pure_viscous_vs_maxwell_lvd", 2.0, "1", _CHL, "Sec. 3.1", "DIRECT_PUBLISHED: Kd/Kmod above which linear dampers modelled as pure viscous and as Maxwell give similar MPRD", _RW)

# ------------------------------------------------------------------ Stokley and Lowes 2024, PEER report (L009; OCR of the scanned report)
# Provenance class PUBLISHED_CALIBRATED: calibrated by the authors on 16 planar-wall tests (OpenSees 3.3.0 layered DKGQ shell); not recalibrated here.
_S_SL2024 = "L009"
_add("stokley_lowes2024.shear_retention", 0.056, "1", _S_SL2024, "Table 5.1 average; Sec. 5.3.1; Eq. 3.13", "cracked-concrete shear retention factor stc, average of 16 walls (calibrated range 0.01 to 0.15)", "W07")
_add("stokley_lowes2024.steel_rupture_strain_ratio", 0.29, "1", _S_SL2024, "Table 5.2 average; Sec. 5.4; Eq. 3.16", "srs = eps_fracture_cyclic / eps_fracture_monotonic, average of 7 buckling-rupture walls", "W07")
_add("stokley_lowes2024.confined_crushing_energy_ratio", 2.64, "1", _S_SL2024, "Table 5.2 average; Sec. 5.4; Eq. 3.12", "rev = Gf_cc / Gf_c used in the report's simulations (Sec. 5.4)", "W07")
_add("stokley_lowes2024.confined_crushing_energy_ratio_ch6", 2.56, "1", _S_SL2024, "Sec. 6.1.1", "rev printed as 2.56 in the Chapter 6 summary; differs from the 2.64 of Table 5.2 and Sec. 5.4 (recorded, not reconciled)", "W07")
_add("stokley_lowes2024.unconfined_crushing_energy_coeff", 2.0, "mm", _S_SL2024, "Eq. 3.9b", "Gfc = 2 f'c N/mm with f'c in MPa (coefficient 2 mm); US form 0.0134 f'c k/in with f'c in psi (Eq. 3.9a)", "W07")
_add("stokley_lowes2024.confined_residual_ratio", 0.2, "1", _S_SL2024, "Eq. 3.6; Sec. 3.3.1", "residual-to-peak strength ratio of confined concrete (Marafi et al. 2019)", "W07")
_add("stokley_lowes2024.unconfined_residual_ratio", 0.01, "1", _S_SL2024, "Eq. 3.7; Sec. 3.3.1", "residual-to-peak strength ratio of unconfined concrete (Marafi et al. 2019)", "W07")
_add("stokley_lowes2024.poisson_ratio", 0.2, "1", _S_SL2024, "Eq. 3.14", "v used for G = Ec / (2 (1 + v)) per ACI 318-25", "W07")
_add("stokley_lowes2024.steel02_R0.min", 10.0, "1", _S_SL2024, "Sec. 3.3.2", "recommended lower bound of Steel02 R0; default CR1 and CR2 kept", "W07")
_add("stokley_lowes2024.steel02_R0.max", 20.0, "1", _S_SL2024, "Sec. 3.3.2", "recommended upper bound of Steel02 R0", "W07")
_add("stokley_lowes2024.mesh.dkgq.hl_min", 1.0, "1", _S_SL2024, "Sec. 3.5.1.1", "DKGQ element height-to-length ratio lower limit used (h/l below 1 failed to converge in the RW1 study)", "W07")
_add("stokley_lowes2024.mesh.dkgq.hl_max", 3.0, "1", _S_SL2024, "Sec. 3.5.1.1", "DKGQ element height-to-length ratio upper limit used", "W07")
_add("stokley_lowes2024.mesh.mitc4.hl_min", 1.0, "1", _S_SL2024, "Sec. 3.5.1.1", "MITC4 requires h/l between 1 and 2; larger ratios gave overstrength (shear locking)", "W07")
_add("stokley_lowes2024.mesh.mitc4.hl_max", 2.0, "1", _S_SL2024, "Sec. 3.5.1.1", "MITC4 upper h/l limit", "W07")


# ------------------------------------------------------------------ Xing, Gardoni, Zhou and Aguaguina 2021 (L034), Eng. Struct. 245, 112868
# Complete read 2026-12-04 (17 PDF pages; garbled text layer, so OCR plus rendered-page inspection of every page). Provenance class is the first word of each meaning.
_X21 = "L034"
_XD = "DIRECT_PUBLISHED: "
_XC = "DIRECT_PUBLISHED (authors' Bayesian posterior fit): "
_add("xing2021.zeta0", 0.02, "1", _X21, "Eq. 8 text, p. 3", _XD + "inherent damping ratio zeta0 in Ceq = 2 zeta0 w' (OR1) and Ceq = 2 zeta0 w (OBRB1 before yield)", "O08")
_add("xing2021.excitation.omega_g", 16.664, "Hz", _X21, "Sec. 3 first paragraph, p. 5", _XD + "Clough-Penzien soil-layer frequency, printed in Hz (Eq. 14 uses w in rad/s elsewhere: unit ambiguity documented)", "O08")
_add("xing2021.excitation.xi_g", 0.8, "1", _X21, "Sec. 3, p. 5", _XD + "soil-layer damping ratio of Eq. 14", "O08")
_add("xing2021.excitation.omega_f", 0.26, "Hz", _X21, "Sec. 3, p. 5", _XD + "second-filter frequency of Eq. 14, printed in Hz", "O08")
_add("xing2021.excitation.xi_f", 0.742, "1", _X21, "Sec. 3, p. 5", _XD + "second-filter damping ratio of Eq. 14 (OCR first read 0.742 as an epsilon-glyph; checked on the rendered page)", "O08")
_add("xing2021.excitation.t1", 1.2, "s", _X21, "Sec. 3, p. 5", _XD + "t1 printed with omega_g, xi_g, omega_f, xi_f, c; not used by Eq. 14 as printed (role not stated)", "O08")
_add("xing2021.excitation.t2", 9.0, "s", _X21, "Sec. 3, p. 5", _XD + "t2 printed with t1; not used by Eq. 14 as printed (role not stated)", "O08")
_add("xing2021.excitation.c", 0.25, "1", _X21, "Sec. 3, p. 5", _XD + "c = 0.25 printed with the soil parameters for medium-soft soil; not defined in Eq. 14 (role not stated)", "O08")
_add("xing2021.wind.rho_air", 1.293, "kg/m3", _X21, "Sec. 3, p. 5", _XD + "air density in Eq. 31", "O08")
_add("xing2021.wind.v10", 24.9, "m/s", _X21, "Sec. 3, p. 5", _XD + "mean wind speed at 10 m height in Eq. 31", "O08")
_add("xing2021.wind.alpha", 0.3, "1", _X21, "Sec. 3, p. 5", _XD + "wind velocity profile exponent in Eq. 31", "O08")
_add("xing2021.integration.omega_max", 20.0, "rad/s", _X21, "Sec. 3, p. 5", _XD + "upper limit of the frequency integration range of Eq. 29", "O08")
_add("xing2021.integration.d_omega", 0.05, "rad/s", _X21, "Sec. 3, p. 5", _XD + "frequency integration interval of Eq. 29", "O08")
_add("xing2021.table1.E", 200.0, "GPa", _X21, "Table 1, p. 5", _XD + "Young's modulus of the baseline structure", "O08")
_add("xing2021.table1.nu", 0.3, "1", _X21, "Table 1, p. 5", _XD + "Poisson's ratio of the baseline structure", "O08")
_add("xing2021.table1.m", 2.0e5, "kg/m", _X21, "Table 1, p. 5", _XD + "linear mass of the core (uniform building mass per height)", "O08")
_add("xing2021.table1.r", 25.0, "m", _X21, "Table 1, p. 5", _XD + "distance between column and core (outrigger span)", "O08")
_add("xing2021.table1.I_core", 512.4, "m4", _X21, "Table 1, p. 5", _XD + "moment of inertia of the core", "O08")
_add("xing2021.table1.I_out", 0.2, "m4", _X21, "Table 1, p. 5", _XD + "moment of inertia of the outrigger", "O08")
_add("xing2021.table1.A_c", 8.0, "m2", _X21, "Table 1, p. 5", _XD + "area of the perimeter column", "O08")
_add("xing2021.table1.H", 300.0, "m", _X21, "Table 1, p. 5", _XD + "total height of the baseline structure", "O08")
_add("xing2021.table1.C_d", 8.0e9, "N*s/m", _X21, "Table 1, p. 5", _XD + "linear viscous damping coefficient (printed N/(m s^-1)); velocity exponent is 1.0 (Sec. 2)", "O08")
_add("xing2021.table1.F_y", 7.2e6, "N", _X21, "Table 1, p. 5", _XD + "BRB yield force", "O08")
_add("xing2021.table1.k_B", 1.6e9, "N/m", _X21, "Table 1, p. 5", _XD + "BRB initial stiffness", "O08")
_add("xing2021.table1.eta", 0.04, "1", _X21, "Table 1, p. 5", _XD + "BRB post-yield stiffness ratio", "O08")
_add("xing2021.table1.T1_OBRB1", 7.098, "s", _X21, "Sec. 3, p. 5", _XD + "first period of the baseline OBRB1 structure, quoted from ref. [30]", "O08")
_add("xing2021.table1.T2_OBRB1", 1.133, "s", _X21, "Sec. 3, p. 5", _XD + "second period of the baseline OBRB1 structure", "O08")
_add("xing2021.table1.T3_OBRB1", 0.405, "s", _X21, "Sec. 3, p. 5", _XD + "third period of the baseline OBRB1 structure (OCR first read 0.4055; rendered page prints 0.405)", "O08")
for _h in (200.0, 250.0, 300.0, 350.0):
    _add(f"xing2021.height_case.{int(_h)}", _h, "m", _X21, "Sec. 3.1, p. 5", _XD + "structure height used in every single-parameter analysis (Figs. 3, 6, 9)", "O08")
_add("xing2021.omega_range.min", 0.0, "1", _X21, "Sec. 3.1, p. 6 (above Eq. 38)", _XD + "lower end of the omega parameter range used to fit Eq. 39 (Figs. 4, 5, 7, 8, 10, 11)", "O08")
_add("xing2021.omega_range.max", 2.0, "1", _X21, "Sec. 3.1, p. 6 (above Eq. 38)", _XD + "upper end of the omega parameter range used to fit Eq. 39", "O08")
_add("xing2021.omega_d.Omega_beta0", 0.2, "Hz", _X21, "Eq. 40 text, p. 9", _XD + "excitation frequency in the beta0 of Eq. 40, printed 0.2 Hz (rad/s versus Hz conversion not stated: documented)", "O08")
_add("xing2021.omega_d.a_beta0", 0.7, "1", _X21, "Eq. 40 text, p. 9", _XD + "outrigger location a = 0.7 used to evaluate beta0 in Eq. 40; EAc fixed at its base value", "O08")
_add("xing2021.nu1", 4.0e-3, "1", _X21, "Sec. 4.1, p. 11", _XD + "arbitrary constant nu1 in gamma_cd = Cdopt Omega/(nu1 E h0)", "O08")
_add("xing2021.nu2", 9.0e-4, "1", _X21, "Sec. 4.2, p. 13", _XD + "arbitrary constant nu2 in gamma_Fy = Fyopt/(nu2 kB h0)", "O08")
for _n, _v, _u in (("OR1", 0.278, "omega_0"), ("OVD1", 0.198, "omega_d"), ("OBRB1", 0.291, "omega_B")):
    _add(f"xing2021.ool.{_n}.wind_top.breakpoint", _v, "1", _X21, "Sec. 3.4 p. 11; Figs. 5a, 8a, 11a", _XD + f"{_u} at which the wind top-displacement OOL switches from the lower to the upper segment", "O08")
for _n, _lo, _hi in (("OR1", 0.385, 0.740), ("OVD1", 0.388, 0.797), ("OBRB1", 0.374, 0.737)):
    _add(f"xing2021.ool.{_n}.wind_top.annot_lower", _lo, "1", _X21, "Figs. 5a, 8a, 11a annotation", _XD + "printed OOL at the breakpoint, lower segment end", "O08")
    _add(f"xing2021.ool.{_n}.wind_top.annot_upper", _hi, "1", _X21, "Figs. 5a, 8a, 11a annotation", _XD + "printed OOL at the breakpoint, upper segment start", "O08")

# Posterior statistics. Rows: (table, tag) -> {response: ((mean, sd) for each theta, then (mean, sd) of sigma)}. Correlation matrices are NOT registered.
_XOOL = {
 ("OR1", "eq", 2): {"top": ((.239, 2.71e-3), (.492, 9.79e-3), (.576, 2.13e-3), (9.44e-3, 4.04e-4)),
                    "drift": ((.200, 5.58e-3), (.617, 2.66e-2), (.623, 4.13e-3), (1.74e-2, 7.71e-4)),
                    "base": ((-.334, 1.33e-1), (-.149, 4.26e-2), (.803, 1.33e-1), (3.54e-2, 1.69e-3))},
 ("OR1", "wind", 3): {"top_lower": ((-1.732, 4.87e-1), (-.019, 4.82e-3), (2.140, 4.87e-1), (8.61e-3, 4.76e-4)),
                      "top_upper": ((-.112, 9.66e-3), (-.726, 4.89e-2), (1.024, 9.00e-3), (7.03e-3, 4.00e-4)),
                      "drift": ((.405, 4.98e-2), (.331, 4.96e-2), (.484, 4.78e-2), (3.57e-2, 1.74e-3)),
                      "base": ((-.415, 1.16e-1), (-.049, 1.10e-2), (.675, 1.16e-1), (6.49e-3, 3.01e-4))},
 ("OVD1", "eq", 4): {"top": ((.150, 3.14e-3), (.780, 2.02e-2), (.619, 2.29e-3), (8.64e-3, 4.14e-4)),
                     "drift": ((.175, 9.38e-3), (.695, 4.33e-2), (.676, 7.61e-3), (1.87e-2, 9.37e-4)),
                     "base": ((.083, 1.25e-2), (.324, 6.29e-2), (.387, 1.19e-2), (1.45e-2, 6.63e-4))},
 ("OVD1", "wind", 5): {"top_lower": ((-2.016, 7.90e-1), (-.012, 4.99e-3), (2.407, 7.92e-1), (1.10e-2, 6.35e-4)),
                       "top_upper": ((-.074, 8.95e-3), (-.667, 5.80e-2), (1.011, 8.67e-3), (7.15e-3, 3.90e-4)),
                       "drift": ((.219, 2.05e-2), (.266, 3.45e-2), (.722, 1.98e-2), (1.86e-2, 8.51e-4)),
                       "base": ((2.731, 6.95e-1), (.009, 2.12e-3), (-2.464, 6.95e-1), (5.91e-3, 2.70e-4))},
 ("OBRB1", "eq", 6): {"top": ((.244, 3.50e-3), (.472, 8.92e-3), (.566, 2.90e-3), (7.10e-3, 3.13e-4)),
                      "drift": ((.194, 6.03e-3), (.588, 2.30e-2), (.622, 4.55e-3), (1.72e-2, 7.90e-4)),
                      "base": ((-.234, 6.79e-2), (-.192, 4.08e-2), (.698, 6.82e-2), (3.51e-2, 1.60e-3))},
 ("OBRB1", "wind", 7): {"top_lower": ((.331, 4.00e-2), (1.129, 1.00e-1), (.292, 2.34e-3), (5.38e-3, 2.97e-4)),
                        "top_upper": ((-.142, 1.34e-2), (-.634, 4.86e-2), (1.046, 1.26e-2), (7.62e-3, 4.22e-4)),
                        "drift": ((.333, 3.12e-2), (.317, 3.52e-2), (.548, 2.95e-2), (2.20e-2, 1.09e-3)),
                        "base": ((-.532, 1.52e-1), (-.037, 9.89e-3), (.825, 1.52e-1), (6.05e-3, 2.81e-4))},
}
for (_sys, _exc, _tab), _resp in _XOOL.items():
    for _r, _rows in _resp.items():
        for _i, (_m, _sd) in enumerate(_rows):
            _nm = f"theta{_i + 1}" if _i < 3 else "sigma"
            _loc = f"Table {_tab} ({_sys}, {'earthquake' if _exc == 'eq' else 'wind'}, {_r}), p. {7 if _tab < 4 else 9 if _tab < 6 else 11}"
            _add(f"xing2021.ool.{_sys}.{_exc}.{_r}.{_nm}.mean", _m, "1", _X21, _loc, _XC + "mean of " + _nm + " in a(w) = theta1 w^theta2 + theta3 (Eq. 39)", "O08")
            _add(f"xing2021.ool.{_sys}.{_exc}.{_r}.{_nm}.sd", _sd, "1", _X21, _loc, _XC + "posterior standard deviation of " + _nm, "O08")

_XODP = {
 ("OVD1", "eq", 8): {"top": ((-1.678, 7.26e-2), (1.451, 1.26e-1), (-.912, 1.99e-1), (-.150, 9.49e-3), (-2.317, 2.05e-1), (5.837, 2.38e-1), (8.59e-3, 3.68e-4)),
                    "drift": ((1.737, 9.20e-2), (1.931, 1.40e-1), (-8.586, 1.85e-1), (-.028, 2.52e-3), (-2.756, 2.07e-1), (8.871, 1.99e-1), (1.14e-2, 4.76e-4)),
                    "base": ((90.259, 1.23), (-8.169, 6.01e-1), (-442.163, 6.18), (.106, 1.15e-2), (19.789, 1.49), (541.605, 7.93), (3.16e-2, 1.30e-3))},
 ("OVD1", "wind", 9): {"top": ((2.302, 6.02e-1), (5.302, 6.16e-1), (-3.638, 3.03), (.128, 5.68e-2), (-17.637, 1.75), (-10.815, 3.72), (2.74e-1, 1.14e-2)),
                       "drift": ((66.813, 1.60), (-5.464, 5.39e-1), (-167.982, 3.99), (.111, 2.02e-2), (6.776, 6.77e-1), (105.522, 2.52), (7.30e-2, 2.93e-3)),
                       "base": ((15.502, 8.75e-1), (-.893, 3.56e-1), (-160.647, 7.55), (-.118, 6.17e-2), (6.215, 1.34), (411.011, 1.63e1), (1.76e-1, 7.26e-3))},
 ("OBRB1", "eq", 10): {"top": ((5.308, 4.58e-3), (.060, 9.21e-4), (-19.154, 1.03e-2), (-.001, 3.48e-5), (-.083, 1.26e-3), (17.163, 5.75e-3), (3.16e-4, 1.30e-5)),
                       "drift": ((.270, 3.86e-2), (.501, 1.34e-2), (-5.978, 8.09e-2), (-.008, 2.66e-4), (-.683, 2.08e-2), (8.384, 4.26e-2), (3.15e-3, 1.31e-4)),
                       "base": ((-32.885, 1.07), (9.019, 3.02e-1), (71.597, 3.19), (-.490, 2.02e-2), (-14.160, 4.73e-1), (-2.508, 2.59), (1.42e-1, 6.03e-3))},
 ("OBRB1", "wind", 11): {"top": ((19.962, 1.85), (-4.601, 6.29e-1), (-64.160, 4.03), (.306, 5.29e-2), (6.955, 6.57e-1), (47.416, 2.27), (1.96e-1, 8.32e-3)),
                         "drift": ((16.465, 1.79e-1), (-1.210, 4.37e-2), (-45.108, 3.82e-1), (.035, 2.14e-3), (1.517, 4.79e-2), (31.184, 2.04e-1), (1.52e-2, 6.47e-4)),
                         "base": ((-27.810, 1.65), (6.697, 2.41e-1), (89.161, 1.01e1), (-.181, 1.03e-2), (-20.140, 7.05e-1), (29.134, 1.58e1), (1.12e-1, 4.70e-3))},
}
for (_sys, _exc, _tab), _resp in _XODP.items():
    for _r, _rows in _resp.items():
        for _i, (_m, _sd) in enumerate(_rows):
            _nm = f"theta{_i + 1}" if _i < 6 else "sigma"
            _loc = f"Table {_tab} ({_sys}, {'earthquake' if _exc == 'eq' else 'wind'}, {_r}), p. {13 if _tab < 10 else 15}"
            _eq = "Eq. 42" if _sys == "OVD1" else "Eq. 43"
            _add(f"xing2021.odp.{_sys}.{_exc}.{_r}.{_nm}.mean", _m, "1", _X21, _loc, _XC + "mean of " + _nm + " in " + _eq + " (omega_0 as a quadratic surface of the damper variable and a)", "O08")
            _add(f"xing2021.odp.{_sys}.{_exc}.{_r}.{_nm}.sd", _sd, "1", _X21, _loc, _XC + "posterior standard deviation of " + _nm, "O08")
_add("xing2021.odp.OVD1.log10_gamma_range.min", -2.0, "1", _X21, "Figs. 12-13 axes", _XD + "lower end of the log10(gamma_cd) axis of the fitted surfaces (figure axis, not a stated validity limit)", "O08")
_add("xing2021.odp.OVD1.log10_gamma_range.max", 2.0, "1", _X21, "Figs. 12-13 axes", _XD + "upper end of the log10(gamma_cd) axis of the fitted surfaces (figure axis, not a stated validity limit)", "O08")
_add("xing2021.odp.OBRB1.gamma_Fy_range.min", 0.0, "1", _X21, "Figs. 14-15 axes", _XD + "lower end of the gamma_Fy axis of the fitted surfaces (figure axis, not a stated validity limit)", "O08")
_add("xing2021.odp.OBRB1.gamma_Fy_range.max", 5.0, "1", _X21, "Figs. 14-15 axes", _XD + "upper end of the gamma_Fy axis of the fitted surfaces (figure axis, not a stated validity limit)", "O08")
# documented paper-internal discrepancies (value = the number the paper prints; computation is in the test and the guide)
_XX = "DOCUMENTED_DISCREPANCY: "
_add("xing2021.discrepancy.or1_lower_segment_at_break", 0.385, "1", _X21, "Fig. 5a annotation vs Table 3 top-displacement lower segment", _XX + "Eq. 39 with the printed Table 3 lower-segment means gives 0.365 at w0 = 0.278; the figure prints 0.385 (upper segment reproduces 0.740 within 0.001)", "O08")
_add("xing2021.discrepancy.ovd1_lower_segment_at_break", 0.388, "1", _X21, "Fig. 8a annotation vs Table 5 top-displacement lower segment", _XX + "Eq. 39 with the printed Table 5 lower-segment means gives 0.352 at wd = 0.198; the figure prints 0.388 (upper gives 0.793 against 0.797)", "O08")
_add("xing2021.discrepancy.ceq_length_exponent_mismatch", 2.0, "1", _X21, "Eqs. 7, 8, 10, 11a, 12 (p. 3)", _XX + "keq (Eqs. 7, 9, 11a) is in m^2/s^2 and Eq. 10 and the post-yield Eq. 12 Ceq are in m^2/s (factor r^2, per unit core mass), but Eq. 8 (Ceq = 2 zeta0 w') and the elastic branch of Eq. 12 (2 zeta0 w) are in 1/s: the value is the power of length that differs; the printed forms are kept and not combined silently", "O08")


# ------------------------------------------------------------------ Dehghani and Tobber 2026 (L022), Soil Dyn. Earthq. Eng. 210, 110576, damped outriggers on controlled rocking walls
# Read in full 2026-12-04 (16 of 16 pages, see MASTER_LITERATURE_INDEX L022). Sibling paper of L020 (keys dehghani2026.*); this block uses the prefix dehghanisde2026.
# Provenance classes: DIRECT_PUBLISHED (number or figure annotation printed in L022), DERIVED_FROM_PUBLISHED (arithmetic on printed numbers), DIGITIZED (read off a plot),
# DOCUMENTED_DISCREPANCY (paper-internal inconsistency recorded, not resolved). Comparison data only; nothing here is applied to the building model.
_L22 = "L022"
_L22P = "DIRECT_PUBLISHED: "
_L22D = "DERIVED_FROM_PUBLISHED: "
_L22G = "DIGITIZED: "
_L22X = "DOCUMENTED_DISCREPANCY: "
_k = "dehghanisde2026."
for _n, _v, _u, _loc, _m in (
    ("eq2.av_fraction", 5.0 / 6.0, "1", "Sec. 2 text after Eq. 2", "Av = (5/6) Ao,g for a rectangular section (shear area of the outrigger beam in Eq. 2)"),
    ("wall.eff_stiffness_factor", 0.7, "1", "Sec. 2 text after Eq. 6", "effective elastic flexural stiffness 0.7 Ec Ig of the core wall, kept over the full height"),
    ("floor.superimposed_dead_kg_m2", 100.0, "1", "Sec. 2 text after Eq. 6", "superimposed dead load added to the structural self-weight for floor masses, kg/m2"),
    ("spec.stories_prototype", 24.0, "1", "Sec. 2.2", "stories of the Vancouver prototype (Van24) that the shake-table specimen represents"),
    ("spec.geometric_scale_inverse", 6.5, "1", "Sec. 2.2", "geometric scale factor 1/6.5; material properties not scaled"),
    ("spec.force_scale_inverse", 43.0, "1", "Sec. 2.2", "approximate force scale factor 1/43"),
    ("spec.moment_scale_inverse", 275.0, "1", "Sec. 2.2", "moment scale factor 1/275"),
    ("spec.mass_scale_inverse", 184.0, "1", "Sec. 2.2", "mass scale approximately 1/184"),
    ("spec.acceleration_scale", 4.36, "1", "Sec. 2.2", "approximate acceleration scale factor"),
    ("spec.time_scale", 0.19, "1", "Sec. 2.2", "approximate time scale factor"),
    ("spec.mass_tonne", 97.0, "1", "Sec. 2.2", "specimen mass, tonne"),
    ("spec.prototype_mass_tonne", 17812.0, "1", "Sec. 2.2", "prototype mass, tonne"),
    ("spec.lumped_mass_levels", 8.0, "1", "Sec. 2.2", "the 24 prototype floors idealised as eight lumped mass levels"),
    ("spec.strand.count", 8.0, "1", "Sec. 2.2", "unbonded post-tensioning strands, 0.5 in ASTM A416 Grade 270"),
    ("spec.strand.force_kN", 125.0, "kN", "Sec. 2.2", "approximate axial force per strand"),
    ("spec.damper.post_yield_stiffness", 15.0, "kN/mm", "Sec. 2.2", "targeted post-yield stiffness of the friction dampers in the scaled configuration"),
    ("spec.daq.channels", 272.0, "1", "Sec. 2.2", "data-acquisition channels"),
    ("spec.daq.sampling", 256.0, "Hz", "Sec. 2.2", "sampling rate"),
    ("spec.record.rsn", 832.0, "1", "Sec. 2.2", "PEER RSN of the 1992 Landers record used for every intensity of the test (the suite of Table 6 does not contain RSN 832)"),
    ("spec.height", 15.4, "m", "Sec. 2.2, Fig. 4a", "specimen height (roof level)"),
    ("spec.core.plan_side", 1.42, "m", "Sec. 2.2, Fig. 4c", "core footprint 1.42 m x 1.42 m"),
    ("spec.core.flange_thickness_text", 0.152, "m", "Sec. 2.2", "flange thickness printed as 152 mm in the text (Fig. 4c prints 150 mm)"),
    ("spec.core.flange_thickness_fig", 0.150, "m", "Fig. 4c", "flange thickness annotation 150 mm"),
    ("spec.core.flange_length", 0.520, "m", "Sec. 2.2, Fig. 4c", "flange length 520 mm"),
    ("spec.core.web_thickness", 0.090, "m", "Sec. 2.2, Fig. 4c", "web thickness 90 mm"),
    ("spec.core.web_length", 1.420, "m", "Sec. 2.2, Fig. 4c", "web length 1420 mm"),
    ("spec.outrigger.length_overall", 4.318, "m", "Fig. 4d", "outrigger beam overall length 4318 mm"),
    ("spec.outrigger.support_spacing", 3.960, "m", "Fig. 4d", "outrigger length between the column supports 3960 mm (also 1270 + 1420 + 1270 mm in Fig. 4e)"),
    ("spec.outrigger.plan_arm", 1.270, "m", "Fig. 4e", "outrigger plan dimension from the core face to the column line, 1270 mm each side"),
    ("spec.outrigger.plan_width", 0.900, "m", "Fig. 4e", "outrigger plan width 900 mm"),
):
    _add(_k + _n, _v, _u, _L22, _loc, _L22P + _m, "W05")
# Fig. 4a level elevations (m): Ground 0, Level 1..8 and Roof
for _i, _z in enumerate((1.875, 3.750, 5.625, 7.500, 9.375, 11.250, 13.125, 15.000), start=1):
    _add(_k + f"spec.level.{_i}.elevation", _z, "m", _L22, "Fig. 4a", _L22P + f"elevation of lumped-mass level {_i} (annotation)", "W05")
# Table 1: validation inputs (as printed; Ko printed unit is inconsistent with alpha_f, see the discrepancy block)
for _n, _v, _u, _m in (
    ("table1.Ec", 35734.7, "MPa", "concrete elastic modulus from CSA A23.3-19"),
    ("table1.Io", 0.00057, "m4", "outrigger beam moment of inertia"),
    ("table1.Iw", 0.0737, "m4", "core-wall moment of inertia"),
    ("table1.Ko_as_printed", 2.84e8, "1", "equivalent outrigger rotational stiffness as printed, header unit kN.m/rad (see discrepancy.table1_ko_unit_reading)"),
    ("table1.alpha_f", 0.61, "1", "relative outrigger stiffness of the validation specimen"),
    ("table1.Mo_y", 257.6, "1", "outrigger yield moment, kN m"),
    ("table1.Fb_y", 120.0, "kN", "base damper yield force"),
    ("table1.beta", 1.2, "1", "ratio of forward to reverse activation force of the SelfCentering base spring (outside the 0.25 and 1.0 of Table 3)"),
    ("table1.Mb_y", 422.517, "1", "base yield moment, kN m"),
):
    _add(_k + _n, _v, _u, _L22, "Table 1", _L22P + _m, "W05")
# Table 2: experiment against simulation
for _n, _v, _u, _m in (
    ("table2.exp.Tn", 0.53, "s", "natural period, experiment"), ("table2.num.Tn", 0.53, "s", "natural period, numerical"),
    ("table2.exp.M_DBE60", 1449.0, "1", "peak moment demand DBE-60 percent, experiment, kN m"), ("table2.num.M_DBE60", 1460.0, "1", "same, numerical, kN m"),
    ("table2.exp.M_DBE100", 1762.0, "1", "DBE-100 percent, experiment, kN m"), ("table2.num.M_DBE100", 1741.0, "1", "same, numerical, kN m"),
    ("table2.exp.M_MCE200", 2208.0, "1", "MCE-200 percent, experiment, kN m"), ("table2.num.M_MCE200", 2257.0, "1", "same, numerical, kN m"),
    ("table2.exp.drift", 0.51, "1", "peak roof story drift, experiment, percent"), ("table2.num.drift", 0.48, "1", "same, numerical, percent"),
    ("table2.diff.Tn", 0.0, "1", "printed difference of the period, percent"), ("table2.diff.M_DBE60", 0.8, "1", "printed difference, percent"),
    ("table2.diff.M_DBE100", 1.2, "1", "printed difference, percent"), ("table2.diff.M_MCE200", 2.2, "1", "printed difference, percent"),
    ("table2.diff.drift", 5.8, "1", "printed difference of the roof drift, percent"),
):
    _add(_k + _n, _v, _u, _L22, "Table 2", _L22P + _m, "W05")
# Table 3: parametric design space (same for 20, 30 and 40 stories)
for _i, _v in enumerate((0.7, 1.0)):
    _add(_k + f"table3.a.{_i}", _v, "1", _L22, "Table 3", _L22P + "outrigger location a = z/H", "W05")
for _i, _v in enumerate((3.0, 4.5, 6.0)):
    _add(_k + f"table3.rw_eff.{_i}", _v, "1", _L22, "Table 3", _L22P + "effective seismic reduction factor of the wall", "W05")
for _i, _v in enumerate((0.0, 0.3, 0.5, 0.7, 0.9)):
    _add(_k + f"table3.alpha_f.{_i}", _v, "1", _L22, "Table 3", _L22P + "outrigger relative stiffness (0 = without outrigger)", "W05")
for _i, _v in enumerate((1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0)):
    _add(_k + f"table3.r_otg.{_i}", _v, "1", _L22, "Table 3", _L22P + "seismic reduction factor of the outrigger", "W05")
for _i, _v in enumerate((0.25, 1.0)):
    _add(_k + f"table3.beta.{_i}", _v, "1", _L22, "Table 3", _L22P + "ratio of forward to reverse activation force at the rocking base", "W05")
for _s in (20, 30, 40):
    _add(_k + f"table3.stories.{_s}", float(_s), "1", _L22, "Table 3", _L22P + "prototype height in stories", "W05")
# Table 4: prototype geometry (m) and Ig/h (m3); the story height is not printed
for _s, _b, _l, _tw, _tf, _igh in ((20, 33.0, 7.5, 0.50, 0.50, 1.63), (30, 36.5, 9.0, 0.60, 0.65, 2.44), (40, 40.0, 10.5, 0.70, 0.80, 3.58)):
    for _n, _v, _u in (("B", _b, "m"), ("Lcore", _l, "m"), ("tw", _tw, "m"), ("tf", _tf, "m"), ("Ig_over_h", _igh, "1")):
        _add(_k + f"table4.s{_s}.{_n}", _v, _u, _L22, "Table 4", _L22P + ("plan dimension B" if _n == "B" else "core dimension Lcore = Wcore" if _n == "Lcore" else
             "web thickness tw" if _n == "tw" else "flange thickness tf" if _n == "tf" else "Ig/h, m3 (core gross inertia over height)") + f", {_s} stories", "W05")
# Table 5: fundamental periods (s), rows a = 0.7 and a = 1.0, columns alpha_f = 0.0 .. 0.9
for _s, _a, _row in ((20, "0.7", (1.228, 1.066, 0.943, 0.802, 0.635)), (20, "1.0", (1.228, 1.072, 0.976, 0.886, 0.799)),
                     (30, "0.7", (2.091, 1.816, 1.608, 1.370, 1.088)), (30, "1.0", (2.091, 1.827, 1.666, 1.514, 1.369)),
                     (40, "0.7", (2.991, 2.598, 2.301, 1.962, 1.560)), (40, "1.0", (2.991, 2.616, 2.386, 2.170, 1.963))):
    for _af, _t in zip(("0.0", "0.3", "0.5", "0.7", "0.9"), _row):
        _add(_k + f"table5.s{_s}.a{_a}.af{_af}", _t, "s", _L22, "Table 5", _L22P + f"fundamental period, {_s} stories, a = {_a}, alpha_f = {_af}", "W05")
# parametric study counts and ground-motion selection
for _n, _v, _u, _loc, _m in (
    ("study.n_prototypes", 990.0, "1", "Sec. 3", "unique prototypes analysed (same number as L020; see discrepancy.table3_full_factorial_count)"),
    ("study.n_ground_motions", 23.0, "1", "Sec. 3", "ground motions of the suite"),
    ("study.n_time_histories_min", 45000.0, "1", "Sec. 3", "more than 45,000 time-history analyses across linear and nonlinear evaluations"),
    ("study.run_days", 14.0, "1", "Sec. 3", "computation time with parallel processing, days"),
    ("gm.mag_min", 5.0, "1", "Sec. 3", "lowest magnitude of the selection"),
    ("gm.mag_max", 8.0, "1", "Sec. 3", "highest magnitude of the selection"),
    ("gm.max_per_event", 2.0, "1", "Sec. 3", "no more than two records from any single seismic event (violated by Table 6, see discrepancy)"),
    ("gm.scaling.tmin_factor", 0.2, "1", "Sec. 3", "scaling period range starts at 0.2 times the fundamental period of the shortest prototype"),
    ("gm.scaling.tmax_factor", 2.0, "1", "Sec. 3", "scaling period range ends at 2.0 times the fundamental period of the tallest prototype (L020 prints 1.5)"),
    ("gm.scaling.t_low", 0.4, "s", "Sec. 3", "scaling range stated as periods between 0.4 s"),
    ("gm.scaling.t_high", 7.0, "s", "Sec. 3", "scaling range stated as periods up to 7.0 s"),
    ("gm.target.poe_percent", 2.0, "1", "Sec. 3", "target spectrum: 2 percent probability of exceedance in 50 years (San Diego, Site Class C, ASCE 41-23 hazard tool)"),
    ("study.beta_fig_note", 1.0, "1", "Sec. 4", "figures show only beta = 0.25 (the other beta in the Supplemental Material)"),
):
    _add(_k + _n, _v, _u, _L22, _loc, _L22P + _m, "W05")
# Table 6: ground-motion suite (RSN, year, scale factor, Mw, Rrup km, Rjb km, EpiD km, Vs30 m/s, near-fault flag from the printed Field Classification)
_T6 = ((1149, 1999, 4.04, 7.51, 58.3, 56.5, 99.6, 310.0, 0), (1158, 1999, 1.3, 7.51, 15.4, 13.6, 98.1, 281.9, 1), (1188, 1999, 2.63, 7.62, 66.6, 66.6, 97.5, 200.9, 0),
       (1200, 1999, 3.43, 7.62, 43.8, 43.8, 70.5, 197.6, 0), (1425, 1999, 3.2, 7.62, 94.8, 93.2, 144.1, 308.9, 0), (1633, 1990, 2.04, 7.37, 12.6, 12.6, 40.4, 724.0, 1),
       (175, 1979, 2.95, 6.53, 17.9, 17.9, 32.0, 196.9, 1), (180, 1979, 1.36, 6.53, 4.0, 1.8, 27.8, 205.6, 1), (266, 1980, 2.83, 6.33, 19.0, 18.5, 36.6, 242.1, 1),
       (316, 1981, 1.72, 5.9, 16.7, 16.5, 20.5, 348.7, 1), (322, 1983, 2.63, 6.36, 24.0, 23.8, 30.0, 274.7, 0), (3671, 1986, 2.56, 7.3, 56.2, 56.2, 76.3, 275.8, 0),
       (36, 1968, 2.92, 6.63, 45.7, 45.1, 70.7, 213.4, 0), (3750, 1992, 1.6, 7.01, 25.9, 23.5, 35.3, 515.7, 0), (68, 1971, 4.65, 6.61, 22.8, 22.8, 39.5, 316.5, 0),
       (6915, 2010, 3.03, 7.0, 24.5, 24.4, 53.3, 422.0, 0), (721, 1987, 1.73, 6.54, 18.2, 18.2, 35.8, 192.1, 1), (739, 1989, 3.74, 6.93, 20.3, 19.9, 26.6, 488.8, 0),
       (801, 1989, 4.17, 6.93, 14.7, 14.2, 20.1, 671.8, 1), (827, 1992, 2.97, 7.01, 20.0, 16.0, 29.5, 457.1, 1), (838, 1992, 3.67, 7.28, 34.9, 34.9, 94.7, 370.1, 0),
       (878, 1992, 4.31, 7.28, 157.4, 157.4, 158.2, 267.4, 0), (900, 1992, 1.51, 7.28, 23.6, 23.6, 85.9, 353.6, 0))
for _i, _r in enumerate(_T6, start=1):
    for _n, _v, _u, _m in (("rsn", _r[0], "1", "PEER NGA-West2 record sequence number"), ("year", _r[1], "1", "year of the event"), ("scale", _r[2], "1", "amplitude scale factor"),
                           ("mw", _r[3], "1", "moment magnitude"), ("rrup", _r[4], "1", "closest distance to the rupture, km"),
                           ("rjb", _r[5], "1", "Joyner-Boore distance, km"), ("epid", _r[6], "1", "epicentral distance, km"), ("vs30", _r[7], "1", "Vs30, m/s")):
        _add(_k + f"table6.gm{_i:02d}.{_n}", _v, _u, _L22, "Table 6", _L22P + f"record {_i}: {_m}", "W05")
    _add(_k + f"table6.gm{_i:02d}.near_fault", float(_r[8]), "1", _L22, "Table 6", _L22P + f"record {_i}: printed Field Classification, 1 = Near-fault and 0 = Far-field", "W05")
# results stated in the text (figures not digitised except where noted below)
for _n, _v, _loc, _m in (
    ("res.drift_ratio_min_pct", 38.0, "Sec. 4 on Fig. 9", "lowest peak-drift ratio to the no-outrigger case, percent (depends on alpha_f)"),
    ("res.drift_ratio_max_pct", 82.0, "Sec. 4 on Fig. 9", "highest peak-drift ratio to the no-outrigger case, percent"),
    ("res.optimal_rotg_drift_low", 2.0, "Sec. 4 on Fig. 9", "R_OTG for minimum drift, lower end of the printed 2 to 3 (depends on alpha_f)"),
    ("res.optimal_rotg_drift_high", 3.0, "Sec. 4 on Fig. 9", "R_OTG for minimum drift, upper end"),
    ("res.mmb_20story_noout_rw6", 1.57, "Sec. 4 on Fig. 13", "maximum wall moment over base moment, 20 stories, no outrigger, Rw = 6"),
    ("res.mmb_40story_noout_rw6", 1.9, "Sec. 4 on Fig. 13", "same, 40 stories (printed as up to 1.9)"),
    ("res.mmb_reduction_af05_pct", 50.0, "Sec. 4 on Fig. 13", "moderate stiffness alpha_f of about 0.5 reduces the higher-mode moments by up to about this percent"),
    ("res.rotg_fig13_representative", 4.0, "Sec. 4 on Fig. 13", "R_OTG used in Fig. 13 because M/Mb is insensitive to R_OTG for most configurations"),
    ("res.base_rotation_reduction_stiff_pct", 50.0, "Sec. 4 on Fig. 14 and Sec. 6", "base rotation reduction up to about this percent for stiff outriggers (alpha_f about 1.0)"),
    ("res.base_rotation_reduction_40story_pct", 40.0, "Sec. 4 on Fig. 14", "40 stories with alpha_f of at least 0.5 and R_OTG about 4: base rotation reduced by about this percent"),
    ("res.base_rotation_best_rotg", 4.0, "Sec. 4 on Fig. 14", "moderate outrigger strength R_OTG of about 4 gives the most effective base-rotation reduction"),
    ("res.fourier_peak_low_hz", 0.8, "Sec. 4 on Fig. 11", "secondary mid-frequency peak of the Story-15 moment spectrum, lower bound, Hz"),
    ("res.fourier_peak_high_hz", 1.8, "Sec. 4 on Fig. 11", "secondary mid-frequency peak, upper bound, Hz"),
):
    _add(_k + _n, _v, "1", _L22, _loc, _L22P + _m, "W05")
# digitised from Fig. 14 (20-story, a = 0.7, alpha_f = 0.9, R_OTG = 5, beta = 0.25), read to about +-0.02 on the plot axes
for _rw, _v in ((3.0, 0.255), (4.5, 0.32), (6.0, 0.35)):
    _add(_k + f"fig14.digitized.s20.a0.7.af0.9.rotg5.rw{_rw:g}", _v, "1", _L22, "Fig. 14a", _L22G + f"base rotation over base rotation without outrigger, 20 stories, a = 0.7, alpha_f = 0.9, R_OTG = 5, Rw = {_rw:g} (approximate, +-0.02)", "W05")
# documented paper-internal discrepancies (value = the number or count that disagrees with a printed number; computation is in the test and the guide)
_add(_k + "discrepancy.eq2_shear_term_lo_power", 1.0, "1", _L22, "Eq. 2 first term 2 Ls / (Go Av Lo)", _L22X + "as printed the shear term has the dimension 1/force while the other two terms of Eq. 2 are 1/(force x length); a power of Lo of 2 is dimensionally consistent and equals the Timoshenko result for Lo = 2 Ls (hand derivation in the test); the printed power is 1", "W05")
_add(_k + "discrepancy.table1_ko_unit_reading", 2.84e5, "1", _L22, "Table 1 Ko against alpha_f, Eq. 3", _L22X + "Eq. 3 with Ec Iw = 2.634e6 kN m2 and a H = 15.4 m gives alpha_f = 0.9994 for the printed Ko = 2.84e8 kN m/rad but 0.624 (printed 0.61) when 2.84e8 is read as N m/rad = 2.84e5 kN m/rad; value = Ko in kN m/rad under that reading", "W05")
_add(_k + "discrepancy.table3_full_factorial_count", 1260.0, "1", _L22, "Table 3 against Sec. 3 (990 prototypes)", _L22X + "3 heights x 2 a x 3 Rw x 5 alpha_f x 7 R_OTG x 2 beta = 1260 combinations; 990 is not reproduced by any crossing of Table 3 that the text suggests (collapsing alpha_f = 0 gives 1026 or 1044) and equals the count printed in L020 for its different design space", "W05")
_add(_k + "discrepancy.max_records_per_event_observed", 3.0, "1", _L22, "Table 6 against Sec. 3", _L22X + "Sec. 3 says no more than two records from any single event; Table 6 lists three Chi-Chi (RSN 1188, 1200, 1425) and three Landers (838, 878, 900) records", "W05")
_add(_k + "discrepancy.scaling_range.implied_t_shortest", 2.0, "s", _L22, "Sec. 3 scaling range against Table 5", _L22X + "0.2 T = 0.4 s would need a shortest-prototype period of 2.0 s although Table 5 has 0.635 s (0.2 T = 0.127 s)", "W05")
_add(_k + "discrepancy.scaling_range.implied_t_tallest", 3.5, "s", _L22, "Sec. 3 scaling range against Table 5", _L22X + "2.0 T = 7.0 s would need a tallest-prototype period of 3.5 s although Table 5 has 2.991 s (2.0 T = 5.98 s)", "W05")
_add(_k + "discrepancy.table2_drift_difference_recomputed_pct", 5.8824, "1", _L22, "Table 2 last column", _L22X + "(0.51 - 0.48)/0.51 = 5.88 percent (printed 5.8, truncated rather than rounded); the text calls the quantity peak roof displacement while Table 2 labels it peak roof story drift", "W05")
_add(_k + "discrepancy.flange_thickness_text_minus_fig_mm", 2.0, "1", _L22, "Sec. 2.2 text against Fig. 4c", _L22X + "flange thickness 152 mm in the text, 150 mm on Fig. 4c; value = difference in mm", "W05")
_add(_k + "discrepancy.fig14_text_max_reduction_pct", 50.0, "1", _L22, "Sec. 4 and Sec. 6 against Fig. 14", _L22X + "text: base rotation reduced by up to about 50 percent; Fig. 14a (20 stories, a = 0.7, alpha_f = 0.9, R_OTG = 5, Rw = 3) shows a ratio near 0.26, a 74 percent reduction (digitised keys fig14.digitized.*); value = printed percent", "W05")
_add(_k + "discrepancy.fig14_text_higher_rw_larger_reduction", 1.0, "1", _L22, "Sec. 4 on Fig. 14", _L22X + "text says higher Rw gives greater relative base-rotation reduction; the digitised 20-story curve at alpha_f = 0.9 rises with Rw (0.255, 0.32, 0.35), i.e. a smaller reduction; value 1 = the text asserts it", "W05")
_add(_k + "discrepancy.fig6_beta_defined_as_moment_ratio", 1.0, "1", _L22, "Fig. 6 step 3 against Sec. 3 and Table 3", _L22X + "Fig. 6 calls beta the ratio of forward to reverse activation moment; Sec. 3, Table 3 and Table 1 call it the ratio of activation forces; value 1 = flag", "W05")

# ------------------------------------------------------------------ Tian, Lv and Dong 2026 (L049), Buildings 16(18), 3751, doi:10.3390/buildings16183751
# Time-aware BiLSTM-PSO-SVR surrogate for hysteresis of PIN-ENDED CIRCULAR steel tube braces. Read in full 2026-12-04 (19 of 19 pages, see MASTER_LITERATURE_INDEX L049).
# Data-driven surrogate trained on OpenSees simulations (one qualitative test comparison): reference/background only, NOT an NLTHA production input.
# Provenance classes: DIRECT_PUBLISHED (printed number), DERIVED_FROM_PUBLISHED (arithmetic on printed numbers), DOCUMENTED_DISCREPANCY (paper-internal inconsistency, not resolved).
_L49 = "L049"
_L49P = "DIRECT_PUBLISHED: "
_L49D = "DERIVED_FROM_PUBLISHED: "
_L49X = "DOCUMENTED_DISCREPANCY: "
_k = "tian2026."
for _n, _v, _u, _loc, _m in (
    # Sec. 2.2 OpenSees brace model
    ("model.n_subelements", 8.0, "1", "Sec. 2.2, Fig. 2a (8 DBE)", "serial dispBeamColumn subelements per brace"),
    ("model.integration_points_per_subelement", 5.0, "1", "Sec. 2.2", "integration points per subelement"),
    ("model.fiber_divisions_first", 12.0, "1", "Sec. 2.2", "circular-tube section discretisation printed as 12 x 4 fiber divisions (first number; the paper does not say which direction)"),
    ("model.fiber_divisions_second", 4.0, "1", "Sec. 2.2", "second number of the printed 12 x 4 fiber divisions"),
    ("model.imperfection_ratio", 1.0 / 1000.0, "1", "Sec. 2.2, Fig. 2a", "sinusoidal initial imperfection, mid-length amplitude L/1000 (0.1 percent of the first-to-last node distance)"),
    ("steel02.b", 0.005, "1", "Sec. 2.2", "Steel02 post-yield stiffness ratio b of the circular-tube model"),
    ("steel02.R0", 24.0, "1", "Sec. 2.2", "Steel02 R0"),
    ("steel02.cR1", 0.925, "1", "Sec. 2.2", "Steel02 cR1"),
    ("steel02.cR2", 0.250, "1", "Sec. 2.2", "Steel02 cR2"),
    ("steel02.a1", 0.020, "1", "Sec. 2.2", "Steel02 isotropic-hardening a1"),
    ("steel02.a2", 1.000, "1", "Sec. 2.2", "Steel02 isotropic-hardening a2"),
    ("steel02.a3", 0.020, "1", "Sec. 2.2", "Steel02 isotropic-hardening a3"),
    ("steel02.a4", 1.000, "1", "Sec. 2.2", "Steel02 isotropic-hardening a4"),
    ("fatigue.m", -0.300, "1", "Sec. 2.2", "Fatigue-material Coffin-Manson exponent m wrapped around Steel02 (same number as the Karamanci and Lignos value)"),
    ("eq1.coeff", 0.748, "1", "Eq. (1), p. 4", "eps0 = 0.748 (kL/r)^-0.399 (D/t)^-0.628 (E/Fy)^0.201, circular tube; the paper cites no source for the coefficients and prints no validity range"),
    ("eq1.exp_klr", -0.399, "1", "Eq. (1), p. 4", "exponent of the effective slenderness kL/r"),
    ("eq1.exp_dt", -0.628, "1", "Eq. (1), p. 4", "exponent of the diameter-to-thickness ratio D/t"),
    ("eq1.exp_efy", 0.201, "1", "Eq. (1), p. 4", "exponent of E/Fy"),
    # Sec. 2.3 validation specimen (Black et al. 1980, Pipe4 x 0.237)
    ("validation.length", 3.07, "m", "Sec. 2.3", "length of the validation specimen Pipe4 x 0.237 (Black, Wenger and Popov 1980)"),
    ("validation.slenderness", 80.0, "1", "Sec. 2.3", "slenderness ratio of the validation specimen"),
    ("validation.fy", 328.0, "MPa", "Sec. 2.3", "yield stress of the validation specimen"),
    # Sec. 2.4 loading
    ("ground_motion.magnitude", 6.5, "1", "Table 1", "1987 Superstition Hills, Poe Road, SUPERST/B-POE360, magnitude"),
    ("ground_motion.pga_unscaled", 0.286, "g", "Table 1, Sec. 2.4", "PGA of the unscaled record"),
    ("ground_motion.duration", 22.0, "s", "Table 1, Sec. 2.4", "record duration, X direction"),
    ("ground_motion.frame_scale_pga", 0.4, "g", "Sec. 2.4", "record amplitude-scaled to 0.4 g for the separate CBF frame analysis"),
    ("loading.random_history_scale", 0.5, "1", "Sec. 2.4", "factor applied to the frame-derived first-story brace axial-displacement history before imposing it on the isolated braces"),
    # Sec. 2.5 database and Table 2
    ("database.length.0", 3000.0, "mm", "Sec. 2.5", "member length 1"), ("database.length.1", 4000.0, "mm", "Sec. 2.5", "member length 2"),
    ("database.length.2", 5000.0, "mm", "Sec. 2.5", "member length 3"),
    ("database.fy.0", 345.0, "MPa", "Sec. 2.5", "yield strength 1"), ("database.fy.1", 407.0, "MPa", "Sec. 2.5", "yield strength 2"),
    ("database.fy.2", 460.0, "MPa", "Sec. 2.5", "yield strength 3"),
    ("database.E", 200000.0, "MPa", "Sec. 2.2 and 2.5 (200 GPa)", "elastic modulus, fixed in every database case; printed 200 GPa"),
    ("database.parallel_elastic_modulus", 0.200, "MPa", "Sec. 2.2", "small elastic material placed in parallel with the Fatigue-wrapped Steel02 for numerical stability, printed 0.200 MPa (1e-6 of E; magnitude not checked here)"),
    ("database.sections_per_length_fy", 60.0, "1", "Sec. 2.5", "D-t combinations selected for each length and yield-strength combination"),
    ("database.configurations_per_protocol", 540.0, "1", "Sec. 2.5", "60 sections x 3 lengths x 3 yield strengths"),
    ("database.cyclic_protocols", 3.0, "1", "Sec. 2.4 and 2.5", "ATC-24 and two repeated-cycle variants"),
    ("database.cyclic_curves", 1620.0, "1", "Sec. 2.5, Abstract", "cyclic hysteresis curves"),
    ("database.random_curves", 180.0, "1", "Sec. 2.5, Abstract", "random-history curves, all with l = 5000 mm and Fy = 345, 407 or 460 MPa"),
    ("database.random_length", 5000.0, "mm", "Sec. 2.5", "member length of every random-history brace"),
    ("database.total_curves", 1800.0, "1", "Sec. 2.5, Abstract, Conclusion (2)", "total curves in the database"),
    ("table2.dt_limit.level1", 38.0, "1", "Table 2", "circular-tube D/t limit, level 1 (GB 50011-2010 as summarised by the paper; no Fy factor printed)"),
    ("table2.dt_limit.level2", 40.0, "1", "Table 2", "D/t limit, level 2"), ("table2.dt_limit.level3", 40.0, "1", "Table 2", "D/t limit, level 3"),
    ("table2.dt_limit.level4", 42.0, "1", "Table 2", "D/t limit, level 4"),
    # Sec. 2.6 training procedure
    ("ml.n_model_families", 6.0, "1", "Sec. 2.6", "LSTM, GRU, two-layer LSTM, two-layer GRU, BiLSTM, BiGRU"),
    ("ml.n_configurations", 36.0, "1", "Sec. 2.6, Table 4", "6 families x 6 hidden-unit counts"),
    ("ml.input_features", 6.0, "1", "Sec. 2.5", "baseline inputs D, t, l, Fy, E and axial displacement; target is axial force"),
    ("ml.input_features_time_aware", 7.0, "1", "Sec. 2.7", "the six inputs plus the data-occurrence (sequence-position) index"),
    ("ml.window_length", 40.0, "1", "Sec. 2.6", "sliding window of consecutive points per sample, response reconstruction rather than forecasting"),
    ("ml.window_stride", 1.0, "1", "Sec. 2.6", "stride of the sliding window"),
    ("ml.padding_rows", 39.0, "1", "Sec. 2.6", "zero-valued padding rows prepended to each response history (sequence-position feature follows record order)"),
    ("ml.train_fraction", 0.8, "1", "Sec. 2.6", "curve-level training share of the 8:2 train:test split"),
    ("ml.test_fraction", 0.2, "1", "Sec. 2.6", "curve-level test share"),
    ("ml.validation_fraction_of_train", 0.10, "1", "Sec. 2.6", "share of the training curves held out for validation and early stopping"),
    ("ml.scaler_lower", 0.0, "1", "Sec. 2.6", "MinMaxScaler lower bound, fitted on the training data only"),
    ("ml.scaler_upper", 1.0, "1", "Sec. 2.6", "MinMaxScaler upper bound"),
    ("ml.random_seed", 42.0, "1", "Sec. 2.6", "fixed seed for Python, NumPy and TensorFlow (single-run results)"),
    ("ml.max_epochs", 200.0, "1", "Sec. 2.6", "maximum training epochs"),
    ("ml.early_stopping_patience", 10.0, "1", "Sec. 2.6", "early-stopping patience in epochs"),
    ("ml.batch_size", 64.0, "1", "Sec. 2.6", "batch size"),
    ("ml.output_neurons", 1.0, "1", "Sec. 2.6", "output layer size"),
    # Sec. 2.8 SVR, PSO, fusion
    ("svr.c_min", 1.0, "1", "Sec. 2.8, Conclusion (4)", "PSO search interval of the SVR penalty C, lower"),
    ("svr.c_max", 500.0, "1", "Sec. 2.8, Conclusion (4)", "PSO search interval of C, upper"),
    ("svr.gamma_min", 0.001, "1", "Sec. 2.8, Conclusion (4)", "PSO search interval of the RBF gamma, lower"),
    ("svr.gamma_max", 0.01, "1", "Sec. 2.8, Conclusion (4)", "PSO search interval of gamma, upper"),
    ("svr.pso_swarm_size", 10.0, "1", "Sec. 2.8", "PSO swarm size (objective: mean squared error)"),
    ("svr.pso_max_iterations", 20.0, "1", "Sec. 2.8", "PSO maximum iterations"),
    ("svr.n_kernels_compared", 3.0, "1", "Sec. 2.8", "linear, polynomial and radial-basis-function kernels compared by cross-validation with Ek and Rk^2; RBF retained"),
    ("svr.n_peak_outputs", 12.0, "1", "Sec. 2.8, Sec. 3.4", "selected axial-force peak outputs"),
    ("fusion.savgol_polyorder", 2.0, "1", "Sec. 2.8", "Savitzky-Golay polynomial order used to smooth the trend and corrected peaks"),
    ("fusion.savgol_window", 7.0, "1", "Sec. 2.8", "Savitzky-Golay window length in points (corrected peaks are restored after filtering)"),
    # example braces named in the text
    ("example.fig6.D", 145.0, "mm", "Sec. 2.7, Fig. 6", "circular tube D of the three-repeated-cycle comparison"),
    ("example.fig6.t", 9.0, "mm", "Sec. 2.7, Fig. 6", "wall thickness of the same example"),
    ("example.fig7.D", 205.0, "mm", "Sec. 2.8, Fig. 7", "circular tube D of the peak-correction example"),
    ("example.fig7.t", 14.0, "mm", "Sec. 2.8, Fig. 7", "wall thickness of the peak-correction example"),
    ("example.fig7.fy", 460.0, "MPa", "Sec. 2.8, Fig. 7", "yield strength of the peak-correction example"),
):
    _add(_k + _n, _v, _u, _L49, _loc, _L49P + _m)
for _i, _p in enumerate((3, 6, 7, 9, 10, 12, 13, 15, 16, 18, 19, 21)):
    _add(_k + f"svr.peak_index.{_i}", float(_p), "1", _L49, "Sec. 2.8, Sec. 3.4, Fig. 7c", _L49P + f"index i of the selected output P_i (axial-force peak output vector component), entry {_i + 1} of 12")
# Table 3: 60 sections for l = 3000 mm and Fy = 345 MPa (D mm, t mm, D/t, lambda as printed)
_T3 = ((135, 6, 22.5, 65.71), (135, 7, 19.29, 66.19), (135, 8, 16.88, 66.68), (135, 9, 15.0, 67.17), (135, 10, 13.5, 67.67), (145, 6, 24.17, 60.99), (145,
    7, 20.71, 61.41), (145, 8, 18.13, 61.83), (145, 9, 16.11, 62.26), (145, 10, 14.5, 62.68), (145, 11, 13.18, 63.11), (155, 6, 25.83, 56.9), (155, 7,
    22.14, 57.27), (155, 8, 19.38, 57.64), (155, 9, 17.22, 58.01), (155, 10, 15.5, 58.38), (155, 11, 14.09, 58.75), (155, 12, 12.92, 59.13), (165, 6,
    27.5, 53.33), (165, 7, 23.57, 53.65), (165, 8, 20.63, 53.98), (165, 9, 18.33, 54.3), (165, 10, 16.5, 54.63), (165, 11, 15.0, 54.96), (165, 12,
    13.75, 55.29), (175, 7, 25.0, 50.46), (175, 8, 21.88, 50.75), (175, 9, 19.44, 51.04), (175, 10, 17.5, 51.33), (175, 11, 15.91, 51.62), (175, 12,
    14.58, 51.92), (175, 13, 13.46, 52.21), (185, 8, 23.13, 47.89), (185, 9, 20.56, 48.15), (185, 10, 18.5, 48.41), (185, 11, 16.82, 48.67), (185, 12,
    15.42, 48.93), (185, 13, 14.23, 49.19), (185, 14, 13.21, 49.46), (195, 8, 24.38, 45.33), (195, 9, 21.67, 45.57), (195, 10, 19.5, 45.8), (195, 11,
    17.73, 46.03), (195, 12, 16.25, 46.27), (195, 13, 15.0, 46.5), (195, 14, 13.93, 46.74), (195, 15, 13.0, 46.98), (205, 9, 22.78, 43.25), (205, 10,
    20.5, 43.46), (205, 11, 18.64, 43.67), (205, 12, 17.08, 43.88), (205, 13, 15.77, 44.09), (205, 14, 14.64, 44.31), (205, 15, 13.67, 44.52), (215,
    10, 21.5, 41.34), (215, 11, 19.55, 41.53), (215, 12, 17.92, 41.73), (215, 13, 16.54, 41.92), (215, 14, 15.36, 42.11), (215, 15, 14.33, 42.31))
for _i, (_D, _t, _dt, _lam) in enumerate(_T3):
    _add(_k + f"table3.{_i:02d}.D", float(_D), "mm", _L49, "Table 3", _L49P + f"outer diameter of section {_i + 1} of 60 (l = 3000 mm, Fy = 345 MPa)")
    _add(_k + f"table3.{_i:02d}.t", float(_t), "mm", _L49, "Table 3", _L49P + f"wall thickness of section {_i + 1} of 60")
    _add(_k + f"table3.{_i:02d}.D_over_t", _dt, "1", _L49, "Table 3", _L49P + f"printed D/t of section {_i + 1} of 60")
    _add(_k + f"table3.{_i:02d}.lambda", _lam, "1", _L49, "Table 3", _L49P + f"printed slenderness lambda of section {_i + 1} of 60 (reproduced by l/r with r = sqrt(D^2 + (D-2t)^2)/4, see the guide)")
# Table 4: test-set metrics of the 36 recurrent configurations (MAE kN, MSE kN^2, RMSE kN, R2); MSE kN^2 is stored with the dimensionless unit "1"
_T4 = (("LSTM-4n", 347.87, 227825.31, 477.31, 0.855), ("LSTM-8n", 223.85, 89895.14, 299.83, 0.943), ("LSTM-16n", 192.55, 69226.02, 263.11, 0.956),
    ("LSTM-32n", 174.4, 57638.42, 240.08, 0.963), ("LSTM-64n", 136.07, 36862.15, 192.0, 0.976), ("LSTM-128n", 141.3, 39561.44, 198.9, 0.975),
    ("GRU-4n", 370.1, 247945.41, 497.94, 0.843), ("GRU-8n", 236.3, 101212.46, 318.14, 0.936), ("GRU-16n", 198.34, 74146.46, 272.3, 0.953), ("GRU-32n",
    149.24, 43561.07, 208.71, 0.972), ("GRU-64n", 143.93, 39904.34, 199.76, 0.975), ("GRU-128n", 150.33, 44843.65, 211.76, 0.972), ("LSTM-2h4n",
    293.45, 161626.57, 402.93, 0.897), ("LSTM-2h8n", 186.37, 67725.13, 260.24, 0.957), ("LSTM-2h16n", 150.91, 45625.59, 213.6, 0.971), ("LSTM-2h32n",
    140.03, 39326.71, 198.31, 0.975), ("LSTM-2h64n", 138.1, 39814.93, 199.54, 0.975), ("LSTM-2h128n", 141.92, 41859.74, 204.6, 0.974), ("GRU-2h4n",
    292.23, 160262.94, 400.33, 0.898), ("GRU-2h8n", 223.24, 94890.67, 308.04, 0.94), ("GRU-2h16n", 163.65, 53475.92, 231.25, 0.966), ("GRU-2h32n",
    137.22, 37975.91, 194.87, 0.976), ("GRU-2h64n", 136.03, 38314.1, 195.74, 0.976), ("GRU-2h128n", 141.24, 40644.98, 201.61, 0.974), ("BiLSTM-4n",
    244.1, 112692.97, 335.7, 0.928), ("BiLSTM-8n", 241.87, 115560.19, 339.94, 0.927), ("BiLSTM-16n", 174.05, 56981.84, 238.71, 0.964), ("BiLSTM-32n",
    148.04, 41390.28, 203.45, 0.974), ("BiLSTM-64n", 138.44, 38847.14, 197.1, 0.975), ("BiLSTM-128n", 128.72, 34850.94, 186.68, 0.978), ("BiGRU-4n",
    299.86, 170374.56, 412.76, 0.892), ("BiGRU-8n", 208.84, 82237.11, 286.77, 0.948), ("BiGRU-16n", 166.0, 53162.65, 230.57, 0.966), ("BiGRU-32n",
    164.85, 50933.74, 225.69, 0.968), ("BiGRU-64n", 149.15, 44664.22, 211.34, 0.972), ("BiGRU-128n", 155.5, 47048.33, 216.91, 0.97))
for _name, _mae, _mse, _rmse, _r2 in _T4:
    _add(_k + f"table4.{_name}.mae", _mae, "kN", _L49, "Table 4", _L49P + f"MAE of {_name} on the reported test subset, kN")
    _add(_k + f"table4.{_name}.mse", _mse, "1", _L49, "Table 4", _L49P + f"MSE of {_name}, kN^2")
    _add(_k + f"table4.{_name}.rmse", _rmse, "kN", _L49, "Table 4", _L49P + f"RMSE of {_name}, kN")
    _add(_k + f"table4.{_name}.r2", _r2, "1", _L49, "Table 4", _L49P + f"R2 of {_name}")
for _i, _h in enumerate((4, 8, 16, 32, 64, 128)):
    _add(_k + f"ml.hidden_units.{_i}", float(_h), "1", _L49, "Sec. 2.6, Table 4", _L49P + f"hidden-unit count tested, entry {_i + 1} of 6")
# Table 5 / Sec. 3.3: the time-aware configuration (the BiLSTM-128n row of Table 5 repeats Table 4 and is not registered twice)
for _n, _v, _u, _m in (("mae", 64.69, "kN", "MAE"), ("mse", 7898.09, "1", "MSE, kN^2"), ("rmse", 88.87, "kN", "RMSE"), ("r2", 0.995, "1", "R2")):
    _add(_k + f"table5.tBiLSTM-128n.{_n}", _v, _u, _L49, "Table 5, Sec. 3.3, Abstract", _L49P + f"{_m} of tBiLSTM-128n (BiLSTM-128n plus the sequence-position index) on the reported test subset")
# derived counts (arithmetic on printed numbers; the rounding rule of the curve split is not printed, the counts below are exact)
for _n, _v, _m, _loc in (
    ("derived.curves_test", 360.0, "0.2 x 1800 curves held out for the test subset", "Sec. 2.6 and 2.5"),
    ("derived.curves_train_total", 1440.0, "0.8 x 1800 training curves before the validation hold-out", "Sec. 2.6 and 2.5"),
    ("derived.curves_validation", 144.0, "10 percent of the 1440 training curves", "Sec. 2.6"),
    ("derived.curves_fit", 1296.0, "1440 - 144 curves that update the network weights", "Sec. 2.6"),
    ("derived.windows_per_curve_equals_points", 1.0, "N points + 39 padding rows with a window of 40 and stride 1 gives (N + 39) - 40 + 1 = N windows, one per original point (factor to N)", "Sec. 2.6"),
    ("derived.random_curves_per_fy", 60.0, "180 random-history curves / 3 yield strengths (the 60 sections of one length)", "Sec. 2.5"),
    ("derived.validation_implied_radius_of_gyration", 38.375, "r = 3070 mm / 80 for the Pipe4 x 0.237 specimen, mm", "Sec. 2.3"),
    ("derived.table4.implied_test_variance_kN2_bilstm128", 1584134.0, "MSE / (1 - R2) = 34850.94 / 0.022 for BiLSTM-128n; rounding of R2 to three decimals makes this approximate (about +-2 percent)", "Table 4, Eq. (2)"),
):
    _add(_k + _n, _v, "1", _L49, _loc, _L49D + _m)
# documented paper-internal discrepancies (value = the number that disagrees; the computation is in the test and the guide)
_add(_k + "discrepancy.table4_lstm2h4n_rmse_printed", 402.93, "kN", _L49, "Table 4, row LSTM-2h4n", _L49X + "RMSE printed 402.93 kN while sqrt(MSE) = sqrt(161,626.57) = 402.03 kN; the other 35 rows agree with sqrt(MSE) to 0.01 percent in squares; kept as printed")
_add(_k + "discrepancy.table4_lstm2h4n_rmse_from_mse", 402.0281, "kN", _L49, "Table 4, row LSTM-2h4n", _L49X + "sqrt of the printed MSE of LSTM-2h4n, the value that matches R2 and the other rows (possible digit transposition of 402.03)")
_add(_k + "discrepancy.fig4a_acceleration_unit", 0.286, "g", _L49, "Fig. 4a axis label against Table 1", _L49X + "Fig. 4a labels its ordinate m/s^2 but the trace peaks near 0.29, equal to the PGA printed in g (0.286 g) in Table 1; the record is in g, the axis label is wrong or the plot is normalised")
_add(_k + "discrepancy.fig7c_metric_axis_labels", 1.0, "1", _L49, "Fig. 7c axis titles against Sec. 2.9 and Eqs. (5), (6)", _L49X + "text compares kernels with Ek and Rk^2 (Eqs. 5, 6) but the axes read mean squared error and mean coefficient of determination; Ek has the form of MSE (Eq. 3) over m peak samples and Rk^2 is a squared Pearson correlation, not the Eq. (2) R2 (1 means one disagreement of naming)")
_add(_k + "discrepancy.eq2_ybar_subscript", 1.0, "1", _L49, "Eq. (2), p. 13", _L49X + "the denominator is printed with the mean carrying an index (ybar_i); the intended quantity is the constant mean ybar defined next to it (1 means one notation inconsistency)")

# ------------------------------------------------------------------ Birrell, Astroza, Carreno, Restrepo and Araya-Letelier 2021 (L003), Structural Safety 90, 102062, doi:10.1016/j.strusafe.2020.102062
# Bayesian (Metropolis-Hastings) calibration, sensitivity analysis (I/O correlation and Sobol indices) and a joint multivariate-normal PDF of the Giuffre-Menegotto-Pinto (OpenSees Steel02) parameters,
# from cyclic tests of 36 machined #4 ASTM A615 / A706 Grade 60 coupons. Read in full 2026-12-04 (14 of 14 pages, see MASTER_LITERATURE_INDEX L003).
# Values are for US Grade 60 bars tested as 9 mm machined coupons: reference / sensitivity background, NOT applied to the building model, NOT Fe500 / Fe500D. Percentages are stored as printed (unit "1", key suffix _pct).
# Provenance classes: DIRECT_PUBLISHED (printed number, incl. numbers printed inside a figure), DIGITIZED (axis range read from a figure), DERIVED_FROM_PUBLISHED (arithmetic on printed numbers),
# DOCUMENTED_DISCREPANCY (paper-internal inconsistency, not resolved).
_L3 = "L003"
_L3P = "DIRECT_PUBLISHED: "
_L3G = "DIGITIZED: "
_L3D = "DERIVED_FROM_PUBLISHED: "
_L3X = "DOCUMENTED_DISCREPANCY: "
_k = "birrell2021."
_B_PARAMS = ("Fy", "E", "b", "cR1", "cR2", "a1", "a3")
_B_UNIT = {"Fy": "MPa", "E": "MPa"}
_B_GROUPS = ("A6", "B6", "C6", "A7", "B7", "C7")
# Sec. 2 test programme
for _n, _v, _u, _loc, _m in (
    ("test.n_coupons_cyclic", 36.0, "1", "Abstract, Sec. 2.1", "reinforcing steel coupons cyclically tested (6 groups x 6 coupons)"),
    ("test.n_groups", 6.0, "1", "Sec. 2.1", "coupon groups: 3 mills x 2 ASTM standards"),
    ("test.n_mills", 3.0, "1", "Sec. 2.1", "steel mills A, B and C"),
    ("test.n_cyclic_per_group", 6.0, "1", "Sec. 2.1", "cyclic coupons per group (coupon numbers 4 to 9)"),
    ("test.n_monotonic_per_group", 3.0, "1", "Sec. 2.1", "monotonic coupons per group (one machined, two unmachined)"),
    ("test.bar_size_number", 4.0, "1", "Sec. 2.1", "straight #4 bars, two per mill (one A615, one A706)"),
    ("test.coupon_length", 250.0, "mm", "Sec. 2.1", "length of every coupon"),
    ("test.machined_diameter", 9.0, "mm", "Sec. 2.1", "machined central diameter of the cyclic coupons"),
    ("test.machined_length", 18.0, "mm", "Sec. 2.1", "machined central length of the cyclic coupons"),
    ("test.rate_low", 0.001, "1", "Sec. 2.2", "low strain rate, 1/s"),
    ("test.rate_high", 0.02, "1", "Sec. 2.2", "high strain rate, 1/s"),
    ("test.n_histories_low", 4.0, "1", "Sec. 2.2, Fig. 1", "low-rate strain histories SH1-L to SH4-L"),
    ("test.n_histories_high", 2.0, "1", "Sec. 2.2, Fig. 1", "high-rate strain histories SH1-H and SH2-H"),
    ("test.n_strain_gauges", 2.0, "1", "Sec. 2.2", "high-yield strain gauges placed diametrically opposite on the machined portion"),
    ("test.sampling_rate", 256.0, "Hz", "Sec. 2.2", "data collection rate"),
    ("test.strain_amplitude_limit_pct", 5.0, "1", "Sec. 2.2, Fig. 1", "strain amplitude limited to +-5 percent (gauge working range)"),
):
    _add(_k + _n, _v, _u, _L3, _loc, _L3P + _m)
_add(_k + "fig1.low_rate_axis_end", 600.0, "s", _L3, "Fig. 1 time axis of SH1-L to SH4-L", _L3G + "end of the printed time axis of the low-rate histories (axis tick, not a stated test duration)")
_add(_k + "fig1.high_rate_axis_end", 15.0, "s", _L3, "Fig. 1 time axis of SH1-H and SH2-H", _L3G + "end of the printed time axis of the high-rate histories (axis tick, not a stated test duration)")
# Table 1 chemical composition (percent by mass); B6 vanadium is printed as a dash and is not registered
_T1 = {"A6": (0.42, 1.13, 0.23, 0.11, 0.18, 0.0046, 0.023, 0.009, 0.036, 0.2, 0.64), "B6": (0.42, 1.14, 0.24, 0.08, 0.07, None, 0.017, 0.014, 0.035, 0.2, 0.62),
       "C6": (0.26, 0.75, 0.34, 0.11, 0.11, 0.001, 0.020, 0.015, 0.038, 0.21, 0.44), "A7": (0.28, 1.20, 0.29, 0.11, 0.11, 0.027, 0.025, 0.014, 0.040, 0.21, 0.50),
       "B7": (0.28, 1.21, 0.3, 0.09, 0.13, 0.023, 0.020, 0.006, 0.025, 0.18, 0.51), "C7": (0.27, 1.10, 0.31, 0.12, 0.12, 0.001, 0.028, 0.012, 0.041, 0.21, 0.47)}
for _g, _row in _T1.items():
    for _el, _x in zip(("C", "Mn", "Cu", "Ni", "Cr", "V", "Mo", "P", "S", "Si", "CE"), _row):
        if _x is not None:
            _add(_k + f"table1.{_g}.{_el}_pct", _x, "1", _L3, "Table 1", _L3P + f"{_el} content of coupon group {_g}, percent by mass" + (" (carbon equivalent; formula not printed)" if _el == "CE" else ""))
# Table 2 monotonic results of machined coupons (taken from Carreno et al. 2020, not used for calibration)
_T2 = {"A6": (438, 0.37, 10.4, 839, 1.91), "B6": (537, 0.78, 11.0, 837, 1.56), "C6": (483, 0.66, 14.3, 724, 1.50),
       "B7": (475, 0.42, 12.1, 765, 1.61), "A7": (430, 1.26, 16.2, 653, 1.52), "C7": (522, 1.80, 14.1, 690, 1.32)}
for _g, (_fy, _esh, _eu, _fu, _r) in _T2.items():
    _add(_k + f"table2.{_g}.fy", _fy, "MPa", _L3, "Table 2", _L3P + f"yield strength, machined monotonic coupon {_g}")
    _add(_k + f"table2.{_g}.eps_sh_pct", _esh, "1", _L3, "Table 2", _L3P + f"strain at the start of hardening, percent, {_g}")
    _add(_k + f"table2.{_g}.eps_u_pct", _eu, "1", _L3, "Table 2", _L3P + f"ultimate strain, percent, {_g}")
    _add(_k + f"table2.{_g}.fu", _fu, "MPa", _L3, "Table 2", _L3P + f"tensile strength, {_g}")
    _add(_k + f"table2.{_g}.fu_over_fy", _r, "1", _L3, "Table 2", _L3P + f"Fu/Fy as printed, {_g}")
# Sec. 3 model definition
for _n, _v, _loc, _m in (
    ("model.shift_exponent", 0.8, "Eqs. (7), (8)", "exponent of the isotropic-hardening yield-asymptote shift (Steel02 formulation of Filippou et al.)"),
    ("model.a2_fixed", 1.0, "Sec. 4 after Eq. (8)", "a2 fixed to 1 so that the shift depends on a1 only (compression)"),
    ("model.a4_fixed", 1.0, "Sec. 4 after Eq. (8)", "a4 fixed to 1 so that the shift depends on a3 only (tension)"),
    ("model.R0_fixed", 20.0, "Sec. 4.3.2, Sec. 5", "R0 fixed to 20 in the calibration (literature value; R0 and cR1 uncertainty aggregated into cR1)"),
    ("model.n_parameters_full", 10.0, "Sec. 3", "governing parameters of the model: Fy, E, b, R0, cR1, cR2, a1, a2, a3, a4"),
    ("model.n_parameters_sensitivity", 8.0, "Sec. 4", "parameters sampled in the sensitivity analysis: Fy, E, b, R0, cR1, cR2, a1, a3"),
    ("model.n_parameters_estimated", 7.0, "Sec. 5, Table 4", "parameters estimated by Bayesian updating: Fy, E, b, cR1, cR2, a1, a3"),
):
    _add(_k + _n, _v, "1", _L3, _loc, _L3P + _m)
# Table 3 distributions and bounds used for LSA and GSA (all lognormal)
_T3 = {"Fy": (480.0, 15, 420.0, 540.0), "E": (205000.0, 15, 180000.0, 230000.0), "b": (0.02, 15, 0.01, 0.03), "R0": (20.0, 20, 16.0, 24.0),
       "cR1": (0.915, 5, 0.85, 0.95), "cR2": (0.15, 25, 0.05, 0.2), "a1": (0.04, 375, 0.02, 0.06), "a3": (0.03, 500, 0.01, 0.05)}
for _p, (_mu, _cv, _lo, _hi) in _T3.items():
    _u = _B_UNIT.get(_p, "1")
    _add(_k + f"table3.{_p}.mean", _mu, _u, _L3, "Table 3", _L3P + f"lognormal sampling distribution mean of {_p} for LSA and GSA")
    _add(_k + f"table3.{_p}.cov_pct", _cv, "1", _L3, "Table 3", _L3P + f"c.o.v. (percent) of {_p} for LSA and GSA")
    _add(_k + f"table3.{_p}.lower", _lo, _u, _L3, "Table 3", _L3P + f"lower sampling bound of {_p}")
    _add(_k + f"table3.{_p}.upper", _hi, _u, _L3, "Table 3", _L3P + f"upper sampling bound of {_p}")
# Sec. 4 sensitivity analysis set-up and the values the text quotes (approximate levels read from the text, not from the plots)
for _n, _v, _loc, _m in (
    ("sa.n_mc_samples", 7000.0, "Sec. 4.3", "Monte Carlo samples n for the local sensitivity analysis and the base of the Sobol sampling"),
    ("sa.n_sobol_evaluations", 70000.0, "Sec. 4.3", "model evaluations printed for the Sobol indices, n (k + 2) with n = 7000 and k = 8"),
    ("sa.gsa_to_lsa_wallclock_ratio", 20.0, "Sec. 4.3", "wall-clock time of the global analysis relative to the local one (printed as about twenty times)"),
    ("sa.rho_fy_first_yield", 1.0, "Sec. 4.3.1", "correlation of Fy with the stress at first yield (printed as close to 1)"),
    ("sa.rho_fy_end", 0.7, "Sec. 4.3.1", "correlation of Fy at the end of the excitation (printed as of the order of 0.7)"),
    ("sa.sobol_fy_end", 0.4, "Sec. 4.3.1", "first and total Sobol index of Fy at the end (printed as of the order of 0.4)"),
    ("sa.sobol_e_after_two_cycles", 0.15, "Sec. 4.3.1", "Sobol index of E after two large strain cycles (printed as of the order of 0.15)"),
    ("sa.sobol_b_max", 0.25, "Sec. 4.3.1", "upper end of the printed 0 to 0.25 range of the Sobol indices of b"),
    ("sa.sobol_cR1_peak", 0.8, "Sec. 4.3.2", "peak of the total Sobol index of cR1 (printed as of the order of 0.8)"),
    ("sa.sobol_R0_peak", 0.2, "Sec. 4.3.2", "peak of the total Sobol index of R0 (printed as of the order of 0.2)"),
    ("sa.sobol_a1_peak", 0.5, "Sec. 4.3.3", "peak Sobol index of a1 (printed as 0.5)"),
    ("sa.sobol_a3_peak", 0.4, "Sec. 4.3.3", "peak Sobol index of a3 (printed as 0.4)"),
):
    _add(_k + _n, _v, "1", _L3, _loc, _L3P + _m)
# Table 4 priors (lognormal; R0 is not estimated) and Sec. 5.1 MCMC settings
_T4 = {"Fy": (480.0, 15), "E": (205000.0, 15), "b": (0.02, 15), "cR1": (0.915, 5), "cR2": (0.15, 25), "a1": (0.04, 375), "a3": (0.03, 500)}
for _p, (_mu, _cv) in _T4.items():
    _add(_k + f"table4.{_p}.mean", _mu, _B_UNIT.get(_p, "1"), _L3, "Table 4", _L3P + f"lognormal prior mean of {_p}")
    _add(_k + f"table4.{_p}.cov_pct", _cv, "1", _L3, "Table 4", _L3P + f"lognormal prior c.o.v. (percent) of {_p}")
for _n, _v, _loc, _m in (
    ("mcmc.likelihood_std_pct", 10.0, "Sec. 5.1", "standard deviation of the normal likelihood, constant, percent"),
    ("mcmc.n_chains", 3.0, "Sec. 5.2", "Metropolis-Hastings chains per coupon"),
    ("mcmc.samples_per_chain", 17000.0, "Sec. 5.2", "samples generated per chain"),
    ("mcmc.burn_in", 2000.0, "Sec. 5.2", "first samples of each chain discarded"),
    ("mcmc.combined_samples", 45000.0, "Sec. 5.2, Fig. 4", "samples of the three chains used for the posterior, printed 3 x (17000 - 2000)"),
    ("mcmc.min_mess", 2880.0, "Sec. 5.2", "minimum multivariate effective sample size (Vats et al.) for 7 parameters, confidence 0.99, relative precision 0.1"),
    ("mcmc.mess_confidence", 0.99, "Sec. 5.2", "confidence level of the minimum-ESS rule"),
    ("mcmc.mess_relative_precision", 0.1, "Sec. 5.2", "relative precision of the minimum-ESS rule"),
    ("mcmc.n_datasets", 36.0, "Sec. 5", "independent posteriors, one per coupon"),
):
    _add(_k + _n, _v, "1", _L3, _loc, _L3P + _m)
# Table 5 posterior of coupon C67 (mu, sigma, MCSE, 2.5 and 97.5 percent quantiles, R-hat); the fifth row is printed as cR1 and is cR2 (see the discrepancy keys)
_T5 = {"Fy": (473, 3.7, 0.192, 466, 480, 1.001), "E": (216184, 2184.5, 66.77, 211931, 220550, 1.002), "b": (0.014, 0.001, 3.25e-05, 0.012, 0.015, 1.001),
       "cR1": (0.902, 0.002, 9.60e-05, 0.897, 0.906, 1.002), "cR2": (0.092, 0.010, 2.93e-04, 0.073, 0.112, 1.000), "a1": (0.036, 0.001, 7.32e-05, 0.033, 0.039, 1.000),
       "a3": (0.018, 0.002, 9.76e-05, 0.015, 0.022, 1.000)}
for _p, _row in _T5.items():
    _u = _B_UNIT.get(_p, "1")
    for _s, _x, _su in zip(("mu", "sigma", "mcse", "q025", "q975", "rhat"), _row, (_u, _u, _u, _u, _u, "1")):
        _add(_k + f"table5.C67.{_p}.{_s}", _x, _su, _L3, "Table 5", _L3P + f"posterior statistic {_s} of {_p} for coupon C67")
# Table 6 summary of the 6 coupon groups: mean of the posterior means [c.o.v. percent] over the coupons of a group; RRMSE row last
_T6 = {"Fy": ((517, 529, 491, 512, 477, 412), (4.93, 4.50, 4.25, 3.83, 4.44, 5.43)), "E": ((206037, 208532, 205491, 204958, 206099, 206329), (3.90, 3.68, 4.07, 3.82, 2.99, 4.43)),
       "b": ((0.027, 0.026, 0.015, 0.020, 0.017, 0.015), (12.42, 9.89, 15.05, 11.93, 14.09, 18.55)), "cR1": ((0.901, 0.891, 0.889, 0.883, 0.886, 0.899), (1.26, 1.34, 1.43, 1.44, 1.44, 1.33)),
       "cR2": ((0.084, 0.095, 0.100, 0.090, 0.095, 0.099), (32.44, 30.38, 31.77, 23.51, 26.88, 31.27)), "a1": ((0.041, 0.042, 0.020, 0.040, 0.039, 0.038), (33.16, 30.63, 59.97, 29.84, 30.89, 29.72)),
       "a3": ((0.026, 0.029, 0.012, 0.029, 0.030, 0.029), (32.17, 32.95, 76.74, 32.70, 29.49, 27.93)), "RRMSE": ((6.28, 5.29, 5.31, 5.96, 5.80, 5.74), (11.58, 18.00, 12.85, 11.95, 13.95, 15.27))}
for _p, (_means, _covs) in _T6.items():
    for _g, _x, _c in zip(_B_GROUPS, _means, _covs):
        _u = _B_UNIT.get(_p, "1")
        _add(_k + f"table6.{_g}.{_p}.mean", _x, _u, _L3, "Table 6", _L3P + (f"average over the coupons of group {_g} of the posterior-mean {_p}" if _p != "RRMSE" else f"average RRMSE (percent) of the posterior-mean prediction, group {_g}"))
        _add(_k + f"table6.{_g}.{_p}.cov_pct", _c, "1", _L3, "Table 6", _L3P + f"c.o.v. (percent) within group {_g} of {_p}")
# Tables 7 (A615) and 8 (A706): marginals of the MVN fits over subsets; ABC456789 is the proposed set
_SUBS = ("AB4567", "AC4567", "BC4567", "ABC456", "ABC456789")
_T7 = {"Fy": ((525, 4), (506, 5), (512, 5), (521, 4), (512, 5)), "E": ((210389, 3), (209485, 3), (210291, 3), (207235, 2), (206686, 4)),
       "b": ((0.027, 10), (0.021, 33), (0.020, 32), (0.023, 28), (0.023, 27)), "cR1": ((0.896, 1), (0.897, 1), (0.891, 1), (0.891, 1), (0.893, 1)),
       "cR2": ((0.075, 26), (0.079, 26), (0.084, 22), (0.078, 28), (0.093, 31)), "a1": ((0.041, 29), (0.031, 49), (0.031, 48), (0.029, 40), (0.035, 45)),
       "a3": ((0.029, 30), (0.021, 51), (0.022, 53), (0.023, 53), (0.022, 51))}
_T8 = {"Fy": ((499, 5), (463, 11), (446, 8), (474, 9), (467, 10)), "E": ((207485, 3), (209348, 3), (209383, 3), (206582, 2), (205795, 4)),
       "b": ((0.019, 14), (0.017, 20), (0.016, 16), (0.017, 18), (0.018, 18)), "cR1": ((0.885, 1), (0.894, 2), (0.894, 1), (0.888, 2), (0.889, 2)),
       "cR2": ((0.084, 25), (0.084, 24), (0.085, 25), (0.079, 26), (0.095, 27)), "a1": ((0.041, 25), (0.039, 27), (0.039, 27), (0.035, 21), (0.039, 28)),
       "a3": ((0.032, 25), (0.031, 26), (0.031, 25), (0.030, 29), (0.029, 28))}
for _tn, _tab, _gr in (("table7", _T7, "A615"), ("table8", _T8, "A706")):
    for _p, _cells in _tab.items():
        for _s, (_x, _c) in zip(_SUBS, _cells):
            _add(_k + f"{_tn}.{_s}.{_p}.mean", _x, _B_UNIT.get(_p, "1"), _L3, "Table " + _tn[5:], _L3P + f"{_gr} MVN-fit marginal mean of {_p}, calibration subset {_s}")
            _add(_k + f"{_tn}.{_s}.{_p}.cov_pct", _c, "1", _L3, "Table " + _tn[5:], _L3P + f"{_gr} MVN-fit marginal c.o.v. (percent) of {_p}, subset {_s}")
# Table 9 proposed multivariate normal distribution (grade-specific means and c.o.v.; one common correlation matrix, upper triangle)
# The E mean is printed as 206 under a header that says MPa; it is 206 GPa = 206000 MPa (see the discrepancy keys), stored in GPa.
_T9 = {"A615": {"Fy": (512, 5), "E": (206, 4), "b": (0.023, 27), "cR1": (0.893, 1), "cR2": (0.093, 31), "a1": (0.035, 45), "a3": (0.022, 51)},
       "A706": {"Fy": (467, 10), "E": (206, 4), "b": (0.018, 18), "cR1": (0.889, 2), "cR2": (0.095, 27), "a1": (0.039, 28), "a3": (0.029, 28)}}
for _gr, _cells in _T9.items():
    for _p, (_x, _c) in _cells.items():
        _add(_k + f"table9.{_gr}.{_p}.mean", _x, "GPa" if _p == "E" else _B_UNIT.get(_p, "1"), _L3, "Table 9", _L3P + f"proposed MVN mean of {_p}, {_gr}" + (" (printed 206 under an MPa header; 206 GPa)" if _p == "E" else ""))
        _add(_k + f"table9.{_gr}.{_p}.cov_pct", _c, "1", _L3, "Table 9", _L3P + f"proposed MVN c.o.v. (percent) of {_p}, {_gr}")
_C9 = {("Fy", "E"): 0.3, ("Fy", "b"): -0.2, ("Fy", "cR1"): 0.2, ("Fy", "cR2"): -0.4, ("Fy", "a1"): -0.9, ("Fy", "a3"): -0.7,
       ("E", "b"): -0.4, ("E", "cR1"): 0.7, ("E", "cR2"): 0.0, ("E", "a1"): -0.2, ("E", "a3"): -0.2,
       ("b", "cR1"): -0.8, ("b", "cR2"): -0.3, ("b", "a1"): 0.0, ("b", "a3"): 0.0, ("cR1", "cR2"): 0.3, ("cR1", "a1"): 0.0, ("cR1", "a3"): 0.0,
       ("cR2", "a1"): 0.4, ("cR2", "a3"): 0.4, ("a1", "a3"): 0.8}
for (_p, _q), _x in _C9.items():
    _add(_k + f"table9.corr.{_p}_{_q}", _x, "1", _L3, "Table 9 matrix (also Fig. 8)", _L3P + f"proposed correlation coefficient of {_p} and {_q} (one matrix for both grades)")
# Fig. 6 (posterior of coupon C67) and Fig. 9 (300 samples of the proposed A615 distribution): correlation coefficients printed in the panels
_FIG6 = {("Fy", "E"): 0.41, ("Fy", "b"): -0.22, ("E", "b"): -0.33, ("Fy", "cR1"): 0.24, ("E", "cR1"): 0.58, ("b", "cR1"): -0.77, ("Fy", "cR2"): -0.31, ("E", "cR2"): -0.20,
         ("b", "cR2"): -0.18, ("cR1", "cR2"): 0.35, ("Fy", "a1"): -0.90, ("E", "a1"): -0.34, ("b", "a1"): 0.12, ("cR1", "a1"): -0.11, ("cR2", "a1"): 0.28, ("Fy", "a3"): -0.61,
         ("E", "a3"): -0.14, ("b", "a3"): -0.57, ("cR1", "a3"): 0.39, ("cR2", "a3"): 0.37, ("a1", "a3"): 0.63}
_FIG9 = {("Fy", "E"): 0.19, ("Fy", "b"): -0.12, ("E", "b"): -0.23, ("Fy", "cR1"): 0.06, ("E", "cR1"): 0.60, ("b", "cR1"): -0.77, ("Fy", "cR2"): -0.37, ("E", "cR2"): -0.02,
         ("b", "cR2"): -0.36, ("cR1", "cR2"): 0.35, ("Fy", "a1"): -0.92, ("E", "a1"): -0.11, ("b", "a1"): -0.06, ("cR1", "a1"): 0.13, ("cR2", "a1"): 0.39, ("Fy", "a3"): -0.73,
         ("E", "a3"): -0.12, ("b", "a3"): -0.06, ("cR1", "a3"): 0.10, ("cR2", "a3"): 0.43, ("a1", "a3"): 0.80}
for _fn, _tab, _what in (("fig6", _FIG6, "posterior sample of coupon C67"), ("fig9", _FIG9, "300 samples of the proposed A615 distribution")):
    for (_p, _q), _x in _tab.items():
        _add(_k + f"{_fn}.corr.{_p}_{_q}", _x, "1", _L3, f"Fig. {_fn[3:]} panel text", _L3P + f"correlation coefficient of {_p} and {_q} printed in the figure ({_what})")
_add(_k + "fig7.C67.rrmse_pct", 3.93, "1", _L3, "Fig. 7 legend, Sec. 5.2 text", _L3P + "RRMSE of the posterior-mean prediction of coupon C67 (printed as as low as 3.93 percent)")
# Tables 10 (A615) and 11 (A706): RRMSE (percent) of the MVN fits over subsets, columns AB NAB AC NAC BC NBC ABC NABC (N = uncorrelated sampling)
_COLS = ("AB", "NAB", "AC", "NAC", "BC", "NBC", "ABC", "NABC")
_T10 = {"A64": (8.7, 10.4, 12.1, 13.5, 11.7, 13.4, 10.1, 10.2), "A65": (8.8, 10.3, 10.1, 11.8, 10.1, 12.0, 8.9, 8.9), "A66": (8.7, 10.3, 13.8, 14.9, 12.7, 14.3, 10.9, 10.9),
        "A67": (8.0, 9.5, 11.6, 12.6, 11.0, 12.5, 9.2, 9.9), "A68": (9.3, 10.8, 12.9, 14.2, 12.5, 14.2, 10.6, 11.0), "A69": (8.6, 10.2, 10.8, 12.3, 10.5, 12.3, 8.3, 9.2),
        "B64": (7.9, 9.6, 13.5, 14.5, 12.2, 13.8, 10.5, 10.6), "B65": (6.9, 8.8, 10.9, 12.3, 9.7, 11.6, 8.3, 8.3), "B66": (9.6, 11.0, 15.7, 16.4, 14.1, 15.4, 12.4, 12.4),
        "B67": (7.4, 8.9, 12.5, 13.3, 11.4, 12.7, 9.0, 10.1), "B68": (8.7, 10.2, 14.0, 15.0, 12.9, 14.4, 10.0, 11.4), "B69": (7.4, 9.1, 11.8, 12.9, 10.4, 12.1, 9.0, 9.0),
        "C64": (24.9, 25.4, 14.3, 16.7, 15.6, 17.2, 18.3, 18.3), "C65": (21.8, 22.4, 12.6, 14.9, 14.3, 15.9, 16.4, 16.6), "C66": (22.6, 23.1, 13.2, 15.3, 13.4, 14.9, 14.6, 14.9),
        "C67": (22.0, 22.5, 12.2, 14.5, 13.5, 15.1, 16.2, 16.4), "C68": (23.9, 24.5, 13.8, 16.2, 14.9, 16.6, 15.6, 17.6), "C69": (23.4, 23.9, 14.5, 16.6, 16.2, 17.6, 15.8, 18.2)}
_T11 = {"A74": (7.4, 9.1, 11.3, 13.6, 14.0, 15.4, 10.7, 11.9), "A75": (6.6, 8.4, 10.3, 12.6, 12.8, 14.2, 9.4, 10.8), "A76": (9.1, 10.2, 13.6, 15.2, 16.6, 17.8, 13.1, 13.8),
        "A77": (7.1, 8.6, 11.5, 13.3, 14.2, 15.3, 10.9, 11.8), "A78": (8.6, 10.1, 12.6, 14.5, 15.3, 16.6, 12.1, 13.1), "A79": (7.9, 9.4, 11.3, 13.6, 13.7, 15.1, 10.5, 11.7),
        "B74": (8.3, 10.2, 8.8, 12.3, 9.6, 12.0, 8.3, 10.5), "B75": (8.7, 10.5, 8.0, 11.6, 8.3, 10.7, 7.5, 9.7), "B76": (7.6, 9.5, 9.2, 12.5, 10.7, 12.8, 8.3, 10.3),
        "B77": (7.7, 9.6, 8.6, 11.8, 9.4, 11.4, 8.2, 10.1), "B78": (8.4, 10.3, 9.1, 12.5, 10.1, 12.3, 8.6, 10.7), "B79": (8.8, 10.6, 8.3, 11.8, 8.6, 11.0, 7.7, 9.9),
        "C74": (20.6, 21.8, 14.5, 17.4, 10.6, 12.7, 15.0, 16.8), "C75": (22.2, 23.4, 15.5, 18.0, 11.5, 13.2, 16.5, 17.9), "C76": (19.3, 20.3, 13.6, 16.7, 9.8, 11.9, 13.3, 15.2),
        "C77": (21.6, 22.8, 15.1, 17.8, 10.7, 12.8, 16.1, 17.6), "C78": (21.7, 22.8, 15.8, 18.7, 12.0, 14.0, 16.2, 17.9), "C79": (22.7, 23.8, 16.2, 18.7, 12.3, 14.0, 17.1, 18.5)}
for _tn, _tab, _gr in (("table10", _T10, "A615"), ("table11", _T11, "A706")):
    for _cp, _row in _tab.items():
        for _c, _x in zip(_COLS, _row):
            _add(_k + f"{_tn}.{_cp}.{_c}", _x, "1", _L3, "Table " + _tn[5:], _L3P + f"{_gr} coupon {_cp} RRMSE (percent) of the MVN fit, case {_c}")
# Table 12 impact of parameter correlations on RRMSE (percent) for the proposed MVN (ABC456789): proposed (correlated) and uncorrelated sampling; the Average row exists for the whole table
_T12A = {"A64": (10.2, 12.5), "A65": (8.8, 11.3), "A66": (11.6, 13.4), "A67": (9.9, 11.7), "A68": (11.0, 13.1), "A69": (9.2, 11.6), "B64": (11.1, 12.9), "B65": (8.7, 11.1),
         "B66": (13.3, 14.7), "B67": (10.5, 12.0), "B68": (11.8, 13.5), "B69": (9.5, 11.6), "C64": (17.3, 19.1), "C65": (15.4, 17.3), "C66": (15.8, 17.4), "C67": (15.0, 16.5),
         "C68": (16.5, 18.4), "C69": (17.1, 18.8)}
_T12B = {"A74": (11.3, 13.2), "A75": (10.0, 12.1), "A76": (13.7, 15.1), "A77": (11.5, 13.0), "A78": (12.5, 14.1), "A79": (11.1, 13.0), "B74": (8.4, 11.3), "B75": (7.5, 10.5),
         "B76": (9.1, 11.8), "B77": (8.1, 10.7), "B78": (8.7, 11.5), "B79": (7.8, 10.7), "C74": (14.1, 16.1), "C75": (15.5, 17.0), "C76": (13.7, 15.5), "C77": (14.6, 16.4),
         "C78": (15.1, 17.1), "C79": (16.0, 17.5)}
for _tab in (_T12A, _T12B):
    for _cp, (_pr, _un) in _tab.items():
        _add(_k + f"table12.{_cp}.proposed", _pr, "1", _L3, "Table 12", _L3P + f"RRMSE (percent), coupon {_cp}, proposed correlated MVN, mean of 300 samples")
        _add(_k + f"table12.{_cp}.uncorrelated", _un, "1", _L3, "Table 12", _L3P + f"RRMSE (percent), coupon {_cp}, same distribution sampled without correlation")
for _gr, _pr, _un in (("A615", 12.4, 14.3), ("A706", 11.6, 13.7)):
    _add(_k + f"table12.{_gr}.average.proposed", _pr, "1", _L3, "Table 12 Average row, Sec. 5.4 text", _L3P + f"average RRMSE (percent) over the 18 {_gr} coupons, correlated sampling")
    _add(_k + f"table12.{_gr}.average.uncorrelated", _un, "1", _L3, "Table 12 Average row, Sec. 5.4 text", _L3P + f"average RRMSE (percent) over the 18 {_gr} coupons, uncorrelated sampling")
# Sec. 5.3 and 5.4 statements
for _n, _v, _loc, _m in (
    ("validation.n_samples", 300.0, "Sec. 5.4", "samples drawn from each fitted distribution for the validation"),
    ("validation.n_correlated_cases", 5.0, "Sec. 5.3, 5.4", "MVN fits over subsets: AB4567, AC4567, BC4567, ABC456, ABC456789 (each with a no-correlation twin)"),
    ("validation.bc_a615_min_pct", 9.7, "Sec. 5.4 text on Table 10", "lowest RRMSE of the A615 BC4567 fit over manufacturers A, B, C (percent)"),
    ("validation.bc_a615_max_pct", 16.2, "Sec. 5.4 text on Table 10", "highest RRMSE of the A615 BC4567 fit over manufacturers A, B, C (percent)"),
    ("validation.max_rrmse_excl_ab_pct", 20.0, "Sec. 5.4", "no case other than AB and NAB exceeds 20 percent RRMSE on any dataset"),
    ("validation.text_corr_min_a615_pct", 8.7, "Sec. 5.4 text on Table 12", "printed lowest correlated-sampling RRMSE, A615 (percent)"),
    ("validation.text_corr_max_a615_pct", 17.3, "Sec. 5.4 text on Table 12", "printed highest correlated-sampling RRMSE, A615 (percent)"),
    ("validation.text_corr_min_a706_pct", 7.5, "Sec. 5.4 text on Table 12", "printed lowest correlated-sampling RRMSE, A706 (percent)"),
    ("validation.text_corr_max_a706_pct", 16.0, "Sec. 5.4 text on Table 12", "printed highest correlated-sampling RRMSE, A706 (percent)"),
    ("validation.text_uncorr_min_a615_pct", 11.1, "Sec. 5.4 text on Table 12", "printed lowest uncorrelated-sampling RRMSE, A615 (percent)"),
    ("validation.text_uncorr_max_a615_pct", 19.2, "Sec. 5.4 text on Table 12", "printed highest uncorrelated-sampling RRMSE, A615 (percent)"),
    ("validation.text_uncorr_min_a706_pct", 10.6, "Sec. 5.4 text on Table 12", "printed lowest uncorrelated-sampling RRMSE, A706 (percent)"),
    ("validation.text_uncorr_max_a706_pct", 18.2, "Sec. 5.4 text on Table 12", "printed highest uncorrelated-sampling RRMSE, A706 (percent)"),
    ("posterior.rrmse_range_low_pct", 4.0, "Sec. 5.2 text", "lower end of the printed 4 to 7 percent range of the posterior-mean prediction error"),
    ("posterior.rrmse_range_high_pct", 7.0, "Sec. 5.2 text", "upper end of the printed 4 to 7 percent range"),
):
    _add(_k + _n, _v, "1", _L3, _loc, _L3P + _m)
# derived checks (arithmetic on printed numbers; the arithmetic is repeated in the tests)
_add(_k + "derived.machined_slenderness_L_over_D", 2.0, "1", _L3, "Sec. 2.1 (18 mm / 9 mm)", _L3D + "length-to-diameter ratio of the machined gauge portion, printed as 2")
_add(_k + "derived.n_monotonic_coupons", 18.0, "1", _L3, "Sec. 2.1 (6 groups x 3)", _L3D + "monotonic coupons in total")
_add(_k + "derived.n_cyclic_datasets", 36.0, "1", _L3, "Sec. 2.1 (6 groups x 6)", _L3D + "cyclic coupons, equal to the 36 printed datasets")
_add(_k + "derived.vats_min_ess_p7", 2879.1994301871478, "1", _L3, "Sec. 5.2 with Vats et al. formula (not printed in the paper)", _L3D + "minimum mESS 2^(2/p) pi / (p Gamma(p/2))^(2/p) chi2(0.99, p) / 0.1^2 with p = 7, which rounds up to the printed 2880")
# documented paper-internal inconsistencies (value = the number that disagrees; the comparison is in the tests and the guide)
_add(_k + "discrepancy.table5_row5_label", 0.092, "1", _L3, "Table 5, fifth row", _L3X + "the fifth row is labelled cR1 like the fourth row but its mean 0.092 (95 percent interval 0.073 to 0.112) is cR2: it equals the cR2 axis of Fig. 4 and Fig. 6 and is not cR1 (0.902)")
_add(_k + "discrepancy.table9_E_unit", 206.0, "1", _L3, "Table 9 row E against Tables 7 and 8", _L3X + "E mean printed 206 under the header E (MPa) while Tables 7 and 8 print 206686 and 205795 MPa for the same fit; 206 is GPa")
_add(_k + "discrepancy.corr_b_a3_text_vs_matrix", 0.0, "1", _L3, "Sec. 5.3 text against Table 9 and Fig. 8", _L3X + "text lists b - a3 among the moderate correlations but the proposed matrix and Fig. 8 give 0 for b - a3 (b - cR2 is -0.3); only coupon C67 (Fig. 6) shows b - a3 = -0.57")
_add(_k + "discrepancy.text_uncorr_max_a706_vs_table12", 18.2, "1", _L3, "Sec. 5.4 text against Table 12", _L3X + "text gives the uncorrelated A706 range 10.6 to 18.2 percent but Table 12 holds 10.5 (B75) to 17.5 (C79); A615 max 19.2 against 19.1 (C64)")
_add(_k + "discrepancy.tables10_11_vs_table12", 36.0, "1", _L3, "Table 10/11 columns ABC and NABC against Table 12 and Secs. 5.3, 5.4", _L3X + "AMBIGUOUS LABEL, possible inconsistency, not proven: Sec. 5.3 defines five cases (AB4567, AC4567, BC4567, ABC456, ABC456789) but Tables 10 and 11 show four pairs (coupon numbers omitted from the headers), so ABC may be ABC456 and not the proposed ABC456789 of Table 12; Sec. 5.4 does call Tables 10 and 11 the proposed PDF. None of the 36 coupon rows has ABC and NABC equal to Table 12 Proposed and Uncorrelated (differences up to 1.8 and 2.8 percentage points; averages 11.9 and 12.4 against 12.4 and 14.3 for A615). Table 12 agrees with the panel values of Fig. 10 (15 panels read, A64 to C68, e.g. B66 14.65 against 14.7) and Fig. 11 (A64 to A68, e.g. A64 10.24 against 10.2); Tables 10 and 11 were not found to agree with the figures")
_add(_k + "discrepancy.R0_prior_text_vs_table4", 20.0, "1", _L3, "Sec. 5.1 text against Sec. 4.3.2, Sec. 5 and Table 4", _L3X + "Sec. 5.1 lists R0 among the parameters given a lognormal prior while Table 4, Sec. 4.3.2 and the seven-parameter statement fix R0 at 20 and do not estimate it")
_add(_k + "discrepancy.table3_4_cov_a1", 375.0, "1", _L3, "Tables 3 and 4, a1 row", _L3X + "printed a1 prior c.o.v. 375 percent (and 500 percent for a3) gives a standard deviation (0.15 for a1) far above the mean 0.04 and the printed bounds 0.02 to 0.06 (a3 0.01 to 0.05) and against posterior c.o.v. of 25 to 60 percent; 37.5 and 50 percent would fit the bounds; kept as printed")
_add(_k + "note.table9_fig9_fy_E_sample_correlation_gap", -0.11, "1", _L3, "Table 9 against Fig. 9 panel text", _L3D + "NOT A PAPER INCONSISTENCY, sampling noise: the Fy - E sample correlation printed in Fig. 9 for 300 A615 draws (0.19) is 0.11 below the matrix value 0.3 used for the sampling (b - cR2 -0.36 against -0.3, b - a3 -0.06 against 0); 300 draws, recorded only")

# ------------------------------------------------------------------ Lopez, Massone and Kolozvari 2022 (L036), Eng. Struct. 252, 113590, doi:10.1016/j.engstruct.2021.113590
# E-SFI (Efficient Shear-Flexure Interaction) planar wall element validated on a 252-wall shear database and 10 cyclic tests. Whole paper (12 pages) read 2026-12-04 by
# pdftotext -layout; pages 2, 3, 4 and 5 (Eq. of eps_x, Figs. 1, 3, 4, 5, Tables 1-3) checked on page images. Provenance class is the first token of each meaning:
# DIRECT_PUBLISHED = printed number or equation constant (also numbers printed inside Fig. 1 and Fig. 3a); CODE_SPECIFIED = ACI 318-19 expression as reported in the paper;
# DERIVED_FROM_PUBLISHED = arithmetic on printed numbers; DOCUMENTED_DISCREPANCY = a number that disagrees with another number of the paper or of another registered paper.
_L36 = "L036"
_k = "lopez2022."
_L36D, _L36C, _L36X = "DIRECT_PUBLISHED: ", "CODE_SPECIFIED: ", "DOCUMENTED_DISCREPANCY: "
for _n, _v, _u, _loc, _m, _r in (
    ("esfi.nodes", 2.0, "1", "Sec. 2, Fig. 1", "nodes per E-SFI element", "W06"),
    ("esfi.dof_per_node", 3.0, "1", "Sec. 2", "degrees of freedom per node", "W06"),
    ("esfi.dof_per_element", 6.0, "1", "Sec. 2", "degrees of freedom per element once eps_x is no longer an extra degree of freedom per RC panel", "W06"),
    ("esfi.c", 0.4, "1", "Sec. 2, Fig. 1", "rotation concentrated at height c h of the element (c recommended from comparison with tests; Vulcano et al. 1988)", "W06"),
    ("esfi.epsx.coeff", 0.55, "1", "Sec. 2 equation for eps_x", "eps_x = 0.55 (1 + rho_h)^-60 (1 - 3^(-800 |gamma_xy|)) |gamma_xy|: leading coefficient", "W06"),
    ("esfi.epsx.exponent", -60.0, "1", "Sec. 2 equation for eps_x", "exponent of (1 + rho_h)", "W06"),
    ("esfi.epsx.base", 3.0, "1", "Sec. 2 equation for eps_x", "base of the saturating term 3^(-800 |gamma_xy|)", "W06"),
    ("esfi.epsx.gamma_factor", 800.0, "1", "Sec. 2 equation for eps_x", "factor of |gamma_xy| in the saturating exponent", "W06"),
    ("fsam.eta", 0.35, "1", "Sec. 4.2 (after Massone et al. 2021)", "shear friction (aggregate interlock) coefficient used for ALL ten specimens; Fig. 3a prints tau_cr = eta sigma_cr", "W05"),
    ("fsam.alpha_flexure_medium", 0.005, "1", "Sec. 4.2", "dowel action coefficient (fraction of Es) for flexure-controlled and medium-rise walls", "W05"),
    ("fsam.alpha_shear_controlled", 0.0001, "1", "Sec. 4.2", "dowel action coefficient for shear-controlled walls (reduced because the linear-elastic dowel model distorts the response at high shear deformation)", "W05"),
    ("fsam.Gc_over_Ec", 0.4, "1", "Fig. 3a (printed inside the figure: Gc = 0.4 Ec)", "elastic shear modulus of the aggregate interlock hysteresis as a fraction of Ec", "W05"),
    ("steel.E0", 200000.0, "MPa", "Sec. 4.2 (printed 200.000 MPa, decimal-point thousands separator)", "initial tangent modulus of the Menegotto-Pinto steel model", "W04"),
    ("steel.R0", 20.0, "1", "Sec. 4.2", "initial curvature parameter R0 (after Menegotto and Pinto)", "W04"),
    ("steel.a1", 18.5, "1", "Sec. 4.2", "curvature degradation parameter a1", "W04"),
    ("steel.a2", 0.15, "1", "Sec. 4.2", "curvature degradation parameter a2 for every specimen except RW2", "W04"),
    ("steel.a2_RW2", 0.0015, "1", "Sec. 4.2", "a2 used for RW2 only, from prior work (Orakcal and Wallace 2006)", "W04"),
    ("concrete.ft_coeff", 0.31, "1", "Sec. 4.2 (Belarbi and Hsu 1994)", "tensile strength ft = 0.31 sqrt(f'c), f'c in MPa (coefficient unit MPa^0.5)", "W03"),
    ("concrete.et", 0.00008, "1", "Sec. 4.2", "strain at peak tensile stress", "W02"),
    ("concrete.rt", 1.2, "1", "Sec. 4.2 (Orakcal and Wallace 2006)", "Tsai shape factor of concrete in tension", "W02"),
    ("mesh.elements", 6.0, "1", "Sec. 4.2", "vertical wall elements of each cyclic specimen model except RW2", "W06"),
    ("mesh.macro_fibres", 6.0, "1", "Sec. 4.2", "horizontal macro-fibres of each cyclic specimen model except RW2", "W06"),
    ("mesh.elements_RW2", 8.0, "1", "Sec. 4.2", "vertical wall elements of RW2 (flexure-controlled; better damage distribution)", "W06"),
    ("mesh.macro_fibres_RW2", 8.0, "1", "Sec. 4.2", "horizontal macro-fibres of RW2", "W06"),
    ("mesh.database_elements", 8.0, "1", "Sec. 3", "vertical elements in the 252-wall shear strength database models", "W06"),
    ("mesh.database_fibres", 8.0, "1", "Sec. 3", "horizontal fibres in the database models", "W06"),
    ("hinge.lw_factor", 0.5, "1", "Sec. 4.2", "plastic hinge length Lp = 0.5 lw for M/(V lw) greater than 1.0 (height of the most strained element)", "W06"),
    ("hinge.tw_factor", 2.0, "1", "Sec. 4.2 (Arteta 2015)", "Lp = 2.0 tw for M/(V lw) at or below 1.0", "W06"),
    ("hinge.m_over_vlw_threshold", 1.0, "1", "Sec. 4.2", "M/(V lw) separating the two Lp rules", "W06"),
    ("class.shear_controlled_below", 1.5, "1", "Sec. 1", "shear-controlled walls: M/(V lw) below 1.5", "W06"),
    ("class.flexure_controlled_above", 2.5, "1", "Sec. 1", "flexure-controlled walls: M/(V lw) above 2.5 (medium-rise between 1.5 and 2.5)", "W06"),
    ("aci318.alpha_c_squat", 0.25, "1", "Sec. 3 (ACI 318-19 Eq. 18.10.4.1)", "alpha_c for hw/lw at or below 1.5", "W06"),
    ("aci318.alpha_c_slender", 0.17, "1", "Sec. 3", "alpha_c for hw/lw at or above 2.0 (linear between)", "W06"),
    ("aci318.aspect_low", 1.5, "1", "Sec. 3", "hw/lw below which alpha_c = 0.25", "W06"),
    ("aci318.aspect_high", 2.0, "1", "Sec. 3", "hw/lw above which alpha_c = 0.17", "W06"),
    ("aci318.vn_cap_coeff", 0.83, "1", "Sec. 3", "Vn not greater than 0.83 Acw sqrt(f'c) (SI units, MPa)", "W06"),
    ("aci318.lambda_normal_weight", 1.0, "1", "Sec. 3", "lambda for normal-weight concrete", "W06"),
    ("database.walls", 252.0, "1", "Abstract, Sec. 3", "wall tests in the shear strength database", "W06"),
    ("database.vratio_mean", 1.04, "1", "Abstract, Sec. 3, Sec. 5", "mean Vmodel / Vtest of the E-SFI model", "W06"),
    ("database.vratio_cov", 0.23, "1", "Abstract, Sec. 3, Sec. 5", "coefficient of variation of Vmodel / Vtest", "W06"),
    ("database.vratio_max", 1.83, "1", "Sec. 3", "largest Vmodel / Vtest", "W06"),
    ("database.vratio_min", 0.54, "1", "Sec. 3", "smallest Vmodel / Vtest", "W06"),
    ("database.vratio_share_0p8_1p2_pct", 70.0, "1", "Sec. 3", "percent of walls with Vmodel / Vtest between 0.8 and 1.2", "W06"),
    ("database.aci318_cov", 0.37, "1", "Sec. 3", "COV of ACI 318 strength ratio on the same database (Massone 2010 [30])", "W06"),
    ("database.aci318_max", 1.93, "1", "Sec. 3", "largest ACI 318 strength ratio", "W06"),
    ("database.aci318_min", 0.21, "1", "Sec. 3", "smallest ACI 318 strength ratio", "W06"),
    ("database.flexure_expected_pct", 19.0, "1", "Sec. 3", "percent of database walls expected to fail in flexure (ACI 318-19 Mn); removed from the ACI comparison", "W06"),
    ("database.with_axial_load_pct", 28.0, "1", "Sec. 3", "percent of database walls under axial load", "W06"),
    ("database.axial_above_0p01_pct", 15.0, "1", "Sec. 3.1", "percent of database walls with axial load above 0.01 f'c tw lw", "W06"),
    ("database.aspect_min", 0.29, "1", "Table 1", "shear span-to-depth ratio, lower", "W06"),
    ("database.aspect_max", 2.0, "1", "Table 1", "shear span-to-depth ratio, upper", "W06"),
    ("database.cantilever_pct", 85.0, "1", "Table 1", "cantilever boundary condition share", "W06"),
    ("database.double_curvature_pct", 15.0, "1", "Table 1", "double curvature share", "W06"),
    ("database.rectangular_pct", 32.0, "1", "Table 1", "rectangular cross-section share", "W06"),
    ("database.enlarged_pct", 68.0, "1", "Table 1", "enlarged (flanged or barbell) cross-section share", "W06"),
    ("database.rho_boundary_min_pct", 0.7, "1", "Table 1", "longitudinal boundary reinforcement ratio, lower (percent)", "W06"),
    ("database.rho_boundary_max_pct", 11.0, "1", "Table 1", "upper (percent)", "W06"),
    ("database.rho_web_min_pct", 0.0, "1", "Table 1", "vertical/horizontal web reinforcement ratio, lower (percent)", "W06"),
    ("database.rho_web_max_pct", 3.7, "1", "Table 1", "upper (percent)", "W06"),
    ("database.fy_min", 209.0, "MPa", "Table 1", "steel yield stress, lower", "W04"),
    ("database.fy_max", 624.0, "MPa", "Table 1", "steel yield stress, upper", "W04"),
    ("database.fc_min", 12.4, "MPa", "Table 1", "concrete compressive strength, lower", "W06"),
    ("database.fc_max", 63.4, "MPa", "Table 1", "concrete compressive strength, upper", "W06"),
    ("database.axial_max_ratio", 0.27, "1", "Sec. 3 text (0.27 f'c lw tw)", "largest axial load level of the database as a fraction of f'c lw tw", "W06"),
    ("sensitivity.var_boundary_fc_shape_bc_pct", 10.0, "1", "Sec. 3.1", "variation of Vmodel/Vtest over the whole range of boundary steel, f'c, cross-section, boundary condition: less than", "W06"),
    ("sensitivity.var_web_shear_aspect_pct", 20.0, "1", "Sec. 3.1", "variation over web reinforcement, average shear stress, M/(V lw): less than", "W06"),
    ("sensitivity.var_axial_pct", 30.0, "1", "Sec. 3.1", "variation over the axial load level", "W06"),
):
    _add(_k + _n, _v, _u, _L36, _loc, (_L36C if _n.startswith('aci318.') else _L36D) + _m + (' (ACI 318-19 Eq. 18.10.4.1, Vn = (alpha_c lambda sqrt(f\'c) + rho_t fyt) Acv, as reported in the paper)' if _n == 'aci318.alpha_c_squat' else ''), _r)

# Table 2 (main properties) and Table 3 (material properties) of the ten cyclic specimens, Table 4 (cyclic response comparison). Percent values kept as printed (suffix _pct).
_LSPEC = ("rw2", "rw_a20_p10_s38", "rw_a20_p10_s63", "rw_a15_p10_s51", "rw_a15_p10_s78", "sw_t2_s3_4", "sw_t4_s1_6", "sw_t6_s1_8", "wp_t5_n0_s1", "wp_t5_n5_s1")
_T2 = (  # hw, lw, tw (mm), rho_h_web, rho_v_web, rho_b (percent), M/(V lw), P/(Ag f'c), Vmax/(Acw sqrt(f'c)), Vmax/Vn
    (3660, 1220, 102, 0.33, 0.33, 2.93, 3.00, 0.09, 0.20, 0.52), (2440, 1220, 152, 0.27, 0.27, 3.23, 2.00, 0.10, 0.36, 0.98),
    (2440, 1220, 152, 0.61, 0.61, 7.11, 2.00, 0.10, 0.56, 1.02), (1830, 1220, 152, 0.32, 0.32, 3.23, 1.50, 0.10, 0.46, 0.93),
    (1830, 1220, 152, 0.73, 0.73, 6.06, 1.50, 0.10, 0.61, 0.89), (950, 1500, 120, 0.68, 0.68, 5.15, 0.63, 0.00, 0.84, 1.01),
    (700, 1500, 120, 0.68, 0.68, 3.95, 0.47, 0.00, 0.82, 0.99), (1720, 1500, 120, 0.68, 0.68, 9.75, 1.15, 0.00, 0.86, 1.03),
    (1220, 1370, 152, 0.28, 0.23, 1.33, 0.44, 0.00, 0.36, 0.76), (1220, 1370, 152, 0.28, 0.23, 1.33, 0.44, 0.05, 0.55, 1.20))
for _s, _row in zip(_LSPEC, _T2):
    for _n, _v, _u in zip(("hw", "lw", "tw", "rho_h_web_pct", "rho_v_web_pct", "rho_b_pct", "m_over_vlw", "axial_ratio", "vmax_over_acw_sqrt_fc", "vmax_over_vn"),
                          _row, ("mm", "mm", "mm", "1", "1", "1", "1", "1", "1", "1")):
        _add(f"{_k}table2.{_s}.{_n}", _v, _u, _L36, "Table 2", _L36D + f"specimen {_s}: {_n}", "W06")
_T3 = (  # fc unconf, fc conf (None = dash), ec unconf, ec conf, ft, fyh_web, fyv_web, b_web, fy_boundary, b_boundary
    (42.8, 47.6, 0.0021, 0.0033, 2.03, 448, 448, 0.020, 434, 0.020), (47.1, 62.2, 0.0023, 0.0060, 2.13, 516, 450, 0.020, 473, 0.010),
    (48.6, 65.4, 0.0020, 0.0055, 2.16, 443, 443, 0.020, 477, 0.010), (48.8, 63.9, 0.0022, 0.0056, 2.16, 516, 450, 0.020, 473, 0.010),
    (55.8, 72.2, 0.0024, 0.0059, 2.31, 443, 443, 0.020, 476, 0.010), (29.0, None, 0.0020, None, 1.67, 584, 584, 0.008, 473, 0.008),
    (34.8, None, 0.0021, None, 1.83, 584, 584, 0.008, 519, 0.008), (22.6, None, 0.0019, None, 1.47, 584, 584, 0.008, 528, 0.008),
    (29.9, None, 0.0025, None, 1.70, 424, 424, 0.008, 424, 0.008), (31.9, None, 0.0023, None, 1.75, 424, 424, 0.008, 424, 0.008))
for _s, _row in zip(_LSPEC, _T3):
    for _n, _v, _u in zip(("fc_unconfined", "fc_confined", "ec_unconfined", "ec_confined", "ft", "fyh_web", "fyv_web", "b_web", "fy_boundary", "b_boundary"),
                          _row, ("MPa", "MPa", "1", "1", "MPa", "MPa", "MPa", "1", "MPa", "1")):
        if _v is not None:  # the printed dash (no confined concrete model) is not registered
            _add(f"{_k}table3.{_s}.{_n}", _v, _u, _L36, "Table 3", _L36D + f"specimen {_s}: {_n}", "W06")
_T4 = ((1.00, 0.93, 0.57, 1.07), (0.98, 1.05, 0.81, 1.15), (1.09, 1.00, 0.98, 1.17), (1.14, 1.08, 0.86, 1.15), (1.18, 1.22, 0.81, 1.24), (0.88, 0.76, 1.07, 0.75),
       (0.93, 0.40, 1.24, 1.11), (0.89, 0.57, 1.44, 1.05), (1.00, 0.34, 1.08, 0.74), (1.08, 0.40, 1.03, 1.11))
_T4N = ("vmax_ratio", "uf_max_ratio", "ush_max_ratio", "ed_ratio")
for _s, _row in zip(_LSPEC, _T4):
    for _n, _v in zip(_T4N, _row):
        _add(f"{_k}table4.{_s}.{_n}", _v, "1", _L36, "Table 4", _L36D + f"model over test ratio of specimen {_s}: {_n}", "W06")
for _n, _a, _c in zip(_T4N, (1.02, 0.78, 0.99, 1.05), (0.10, 0.42, 0.25, 0.16)):
    _add(f"{_k}table4.average.{_n}", _a, "1", _L36, "Table 4, Average row", _L36D + f"average of the ten specimens: {_n}", "W06")
    _add(f"{_k}table4.cov.{_n}", _c, "1", _L36, "Table 4, COV row", _L36D + f"coefficient of variation of the ten specimens: {_n}", "W06")
# derived check (arithmetic on printed numbers; repeated in the tests)
_add(_k + "derived.esfi_dof_per_element", 6.0, "1", _L36, "Sec. 2 (2 nodes x 3 dof)", "DERIVED_FROM_PUBLISHED: 2 nodes times 3 dof equals the printed 6", "W06")
# documented inconsistencies (value = the number that disagrees; comparison in the tests and the guide)
_add(_k + "discrepancy.table1_axial_unit", 0.27, "1", _L36, "Table 1 against Sec. 3 text", _L36X + "Table 1 prints the axial load level range as 0.0%-0.27% but the text says up to 0.27 f'c lw tw (27 percent); Fig. 5f axis runs to 0.3; the range is read as a fraction, not percent", "W06")
_add(_k + "discrepancy.specimen_label_typos", 2.0, "1", _L36, "Sec. 4.5", _L36X + "Sec. 4.5 writes RW-A5-P10-S78 and RW-A15-P10-78 for RW-A15-P10-S78 (two misprinted labels)", "W06")
_add(_k + "discrepancy.fsam_alpha_vs_kolozvari2019_squat", 0.0001, "1", _L36, "Sec. 4.2 against L094 Sec. 5.2.3", _L36X + "shear-controlled dowel alpha 0.0001 here; Kolozvari 2019 (SFI-MVLEM-SQ, squat) prints 0.001; both kept, different elements", "W05")
_add(_k + "discrepancy.fsam_eta_vs_kolozvari2019_slender", 0.35, "1", _L36, "Sec. 4.2 against L094 Sec. 5.2.3 and PEER 2015/12", _L36X + "E-SFI uses eta 0.35 for all walls; kolozvari2019 uses 1.0 for slender and medium-rise walls and PEER 2015/12 prints 0.8; both kept, different elements", "W05")
_add(_k + "discrepancy.fsam_alpha_vs_slender_cards", 0.005, "1", _L36, "Sec. 4.2 against L094 Sec. 5.2.3 and PEER 2015/12", _L36X + "E-SFI dowel alpha 0.005 for flexure-controlled and medium-rise walls; kolozvari2019 and the PEER card print 0.01; both kept", "W05")

# ------------------------------------------------------------------ Aguaguina, Zhou and Zhou 2019 (L054), Eng. Struct. 189, 440-457, doi:10.1016/j.engstruct.2019.03.094
# Loading protocols (AISC 341-16 / EN 15129 / Chinese / Japanese / Canadian) for BRB qualification and the proposed GLP-1 / GLP-2. Whole paper (18 PDF pages = journal
# pp. 440-457) read 2026-12-04 by pdftotext (reading order and -layout); Tables 1, 4, 5, 6, 7, Eqs. 1-7 and Figs. 3, 9, 10, 11 checked on page images. Locators carry the journal page.
# Provenance class is the first token of each meaning: DIRECT_PUBLISHED = printed number or number printed inside a figure; DERIVED_FROM_PUBLISHED = arithmetic on printed numbers;
# DOCUMENTED_DISCREPANCY = a number that disagrees with another number of the same paper (both kept; see tests/test_aguaguina_2019_l054_20261204.py).
# Core strains are percent as printed (suffix _pct); amplitudes of the US/EU/CN codes are fractions of the design deformation Dbd; cycle counts are plain numbers.
_L54 = "L054"
_a = "aguaguina2019."
_A4D, _A4X, _A4V = "DIRECT_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: ", "DERIVED_FROM_PUBLISHED: "
for _n, _v, _u, _loc, _m in (
    ("eq1.alpha_deg", 45.0, "1", "Sec. 2.2, p. 442 (Eq. 2 text)", "brace inclination alpha at which the largest brace deformation is obtained; Eq. 2 is Eq. 1.2 with alpha = 45 degrees"),
    ("eq3.Es", 200.0, "GPa", "Sec. 2.2, p. 443 (printed 200 kN/mm2)", "modulus of elasticity of steel used in the ductility demand mu = (eps_sc / YLR-form) Es / Fysc"),
    ("drift.asce7_max", 0.02, "1", "Sec. 3.1.1, pp. 443-444", "ASCE 7-16 maximum inter-story drift ratio of BRBF"),
    ("drift.aisc341_design_min", 0.01, "1", "Sec. 3.1.1, p. 443", "AISC 341-16: design story drift not less than 0.01 times story height for computing Dbd"),
    ("drift.cn_major_eq_limit", 0.02, "1", "Sec. 3.3.2, p. 445 (1/50)", "Chinese inter-story drift limit for steel buildings, major earthquake"),
    ("ylr.typical_min", 0.50, "1", "Sec. 2.2, p. 442", "typical YLR range of actual BRBFs, lower (studies [10, 11])"),
    ("ylr.typical_max", 0.70, "1", "Sec. 2.2, p. 442", "typical YLR range of actual BRBFs, upper"),
    ("ylr.fullscale_min", 0.40, "1", "Sec. 2.2, p. 443", "YLR of full-scale specimens in the 12 compiled campaigns, lower"),
    ("ylr.fullscale_max", 0.70, "1", "Sec. 2.2, p. 443", "YLR of full-scale specimens, upper"),
    ("ylr.majority_min", 0.50, "1", "Sec. 2.2, p. 443", "range where the majority of specimens were found, lower"),
    ("ylr.majority_max", 0.60, "1", "Sec. 2.2, p. 443", "range where the majority of specimens were found, upper"),
    ("ylr.campaigns", 12.0, "1", "Sec. 2.2, p. 442", "experimental BRBF campaigns compiled to investigate YLR"),
    ("ylr.analysis_low", 0.50, "1", "Sec. 4.3, p. 448", "YLR value of the upper-demand analysis case"),
    ("ylr.analysis_high", 0.60, "1", "Sec. 4.3, p. 448", "YLR value of the lower-demand analysis case"),
    ("eps_bd.ylr050_pct", 2.0, "1", "Sec. 4.3, p. 448", "design steel core strain, Dbd = 2.0 percent Ly at YLR 0.50 (drift = code limit)"),
    ("eps_bd.ylr060_pct", 1.65, "1", "Sec. 4.3, p. 448", "design steel core strain, Dbd = 1.65 percent Ly at YLR 0.60; intermediate values by linear interpolation (Fig. 3b)"),
    ("cid.aisc341_min_cpd", 200.0, "1", "Sec. 3.1.1, p. 443; Sec. 4.4.1, p. 449", "AISC 341-16 minimum cumulative inelastic deformation 200 Dby (cumulative plastic ductility CPD 200)"),
    ("cid.jp_min_cps_pct", 66.0, "1", "Sec. 3.4.3, p. 446; Sec. 4.4.1, p. 449", "Japanese minimum cumulative plastic strain CPS, percent of Ly"),
    ("cid.jp_min_cps_as_cpd_text", 355.0, "1", "Sec. 5.1.2, p. 452", "CPS 66.0 percent stated as equivalent to CPD 355 at least"),
    ("cid.us_min_cpd_as_cps_text_pct", 37.2, "1", "Sec. 5.1.2, p. 452", "CPD 200 stated as equivalent to CPS 37.2 percent at most"),
    ("cid.us_min_cps_fig9_pct", 36.7, "1", "Fig. 9a, p. 451 (printed inside the figure)", "minimum CID in US code, CPS = 36.7 percent (specimen S11)"),
    ("cid.jp_min_cpd_fig9", 360.0, "1", "Fig. 9a, p. 451 (printed inside the figure)", "minimum CID in JP code, CPD = 360 (specimen S11)"),
    ("jp.fatigue_strain_a_pct", 2.0, "1", "Sec. 3.4.3, p. 446", "BCJ-16 fatigue test amplitude, option 1 (percent core strain)"),
    ("jp.fatigue_strain_b_pct", 3.0, "1", "Sec. 3.4.3, p. 446", "BCJ-16 fatigue test amplitude, option 2"),
    ("jp.constant_amplitude_tests_min", 3.0, "1", "Sec. 3.4.3 item 3, p. 446", "constant amplitude tests to failure, at least"),
    ("jp.out_of_plane_drift_rad", 0.01, "1", "Sec. 3.4.3 item 2, p. 446", "recommended initial out-of-plane drift"),
    ("cn.jgt209.min_deformation_over_dbd", 1.2, "1", "Sec. 3.3.1, p. 445", "JG/T 209-2012: BRBs sustain at least 1.2 Dbd without strength or stiffness degradation"),
    ("cn.jgt209.cycles_each", 3.0, "1", "Sec. 3.3.1, p. 445", "3 cycles each at Dby, Dbd, 1.2 Dbd"),
    ("cn.jgt209.minimum_total_cycles", 9.0, "1", "Sec. 3.3.1, p. 445", "minimum protocol 3@Dby, 3@Dbd, 3@1.2Dbd"),
    ("cn.jgt209.fatigue_cycles_min", 30.0, "1", "Sec. 3.3.1, p. 445", "constant amplitude cycles at Dbd"),
    ("cn.dbj.cycles_each", 3.0, "1", "Sec. 3.3.2, p. 445", "DBJ/CT 105-2011: 3 cycles at each of five levels"),
    ("cn.dbj.fatigue_cycles_min", 30.0, "1", "Sec. 3.3.2, p. 445", "constant amplitude cycles at l/150"),
    ("cn.dbj.level_denominator_1", 300.0, "1", "Sec. 3.3.2, p. 445", "deformation l/300 (l = overall BRB length)"),
    ("cn.dbj.level_denominator_2", 200.0, "1", "Sec. 3.3.2, p. 445", "l/200"),
    ("cn.dbj.level_denominator_3", 150.0, "1", "Sec. 3.3.2, p. 445", "l/150"),
    ("cn.dbj.level_denominator_4", 100.0, "1", "Sec. 3.3.2, p. 445", "l/100 (= Dbd at design drift 1/50)"),
    ("cn.dbj.level_denominator_5", 80.0, "1", "Sec. 3.3.2, p. 445", "l/80"),
    ("iwata.pgv_L1", 0.25, "m/s", "Sec. 3.4.1, p. 445", "peak ground velocity of level L1"),
    ("iwata.pgv_L4", 1.0, "m/s", "Sec. 3.4.1, p. 445", "peak ground velocity of level L4"),
    ("iwata.drift_L1", 0.005, "1", "Sec. 3.4.1, p. 445 (1/200)", "maximum inter-story drift at L1"),
    ("iwata.drift_L2", 0.01, "1", "Sec. 3.4.1, p. 445 (1/100)", "maximum inter-story drift at L2"),
    ("takeuchi.elastic_pct", 0.1, "1", "Sec. 3.4.2, p. 446", "Takeuchi protocol first (elastic) amplitude, 3 cycles"),
    ("sabelli.models", 5.0, "1", "Sec. 3.1.1, p. 444", "planar BRBF models (two 3-story, three 6-story) behind the AISC protocol"),
    ("sabelli.suites", 3.0, "1", "Sec. 3.1.1, p. 444", "suites of ground motions (Los Angeles)"),
    ("sabelli.motions_per_suite", 20.0, "1", "Sec. 3.1.1, p. 444", "ground motions per suite"),
    ("sabelli.target_dbd_factor", 2.0, "1", "Sec. 3.1.1, p. 444", "AISC target deformation 2.0 Dbd = mean DBE-level BRB maximum deformation demand"),
    ("fahnestock.mce_ductility_min", 20.0, "1", "Sec. 3.1.1, p. 444", "mean plus standard deviation MCE-level BRB maximum ductility demand, lower"),
    ("fahnestock.mce_ductility_max", 25.0, "1", "Sec. 3.1.1, p. 444", "upper"),
    ("db.specimens", 35.0, "1", "Sec. 4.2, p. 447", "BRB specimens in the test database"),
    ("db.studies", 16.0, "1", "Sec. 4.2, p. 447", "experimental studies, published 2002-2018"),
    ("db.country_us", 2.0, "1", "Sec. 4.2, p. 447", "studies conducted in the United States"),
    ("db.country_hungary", 1.0, "1", "Sec. 4.2, p. 447", "Hungary"),
    ("db.country_turkey", 1.0, "1", "Sec. 4.2, p. 447", "Turkey"),
    ("db.country_china", 3.0, "1", "Sec. 4.2, p. 447", "China"),
    ("db.country_taiwan", 2.0, "1", "Sec. 4.2, p. 447", "Taiwan"),
    ("db.country_japan", 5.0, "1", "Sec. 4.2, p. 447", "Japan"),
    ("db.country_canada", 2.0, "1", "Sec. 4.2, p. 447", "Canada"),
    ("db.type_typical", 20.0, "1", "Sec. 4.2, p. 447", "typical BRBs"),
    ("db.type_all_steel", 7.0, "1", "Sec. 4.2, p. 447", "all-steel BRBs"),
    ("db.type_steel_mortar_planks", 8.0, "1", "Sec. 4.2, p. 447", "BRBs with steel mortar planks"),
    ("db.small_normal_size", 33.0, "1", "Sec. 4.2, p. 447", "small and normal size BRBs"),
    ("db.ly_small_min", 945.0, "mm", "Sec. 4.2, p. 447", "yielding length of small and normal BRBs, lower"),
    ("db.ly_small_max", 3450.0, "mm", "Sec. 4.2, p. 447", "upper"),
    ("db.jumbo", 2.0, "1", "Sec. 4.2, p. 447", "jumbo-size BRBs"),
    ("db.ly_jumbo_1", 8000.0, "mm", "Sec. 4.2, p. 447", "yielding length of the first jumbo BRB"),
    ("db.ly_jumbo_2", 9500.0, "mm", "Sec. 4.2, p. 447", "second jumbo BRB"),
    ("db.core_low_yield", 4.0, "1", "Sec. 4.2, p. 447", "cores of low-yield-point steel (group G1)"),
    ("db.core_mild", 19.0, "1", "Sec. 4.2, p. 447", "cores of mild steel (G2)"),
    ("db.core_high_strength", 12.0, "1", "Sec. 4.2, p. 447", "cores of high-strength steel (G3)"),
    ("db.g1_fysc_min", 0.226, "GPa", "Sec. 4.2, p. 447 (printed kN/mm2)", "G1 measured yield strength, lower (kN/mm2 = GPa)"),
    ("db.g1_fysc_max", 0.257, "GPa", "Sec. 4.2, p. 447", "G1 upper"),
    ("db.g1_eps_y_min_pct", 0.11, "1", "Sec. 4.2, p. 447", "G1 yield strain, lower (percent)"),
    ("db.g1_eps_y_max_pct", 0.125, "1", "Sec. 4.2, p. 447", "G1 upper"),
    ("db.g2_fysc_min", 0.263, "GPa", "Sec. 4.2, p. 447", "G2 yield strength, lower"),
    ("db.g2_fysc_max", 0.303, "GPa", "Sec. 4.2, p. 447", "G2 upper"),
    ("db.g2_eps_y_min_pct", 0.13, "1", "Sec. 4.2, p. 447", "G2 yield strain, lower (percent)"),
    ("db.g2_eps_y_max_pct", 0.152, "1", "Sec. 4.2, p. 447", "G2 upper"),
    ("db.g3_fysc_min", 0.334, "GPa", "Sec. 4.2, p. 447", "G3 yield strength, lower"),
    ("db.g3_fysc_max", 0.419, "GPa", "Sec. 4.2, p. 447", "G3 upper"),
    ("db.g3_eps_y_min_pct", 0.167, "1", "Sec. 4.2, p. 447", "G3 yield strain, lower (percent)"),
    ("db.g3_eps_y_max_pct", 0.209, "1", "Sec. 4.2, p. 447", "G3 upper"),
    ("model.symmetric_tension_compression_tol_pct", 5.0, "1", "Sec. 4.3, p. 448", "Steel02 suits BRBs whose tension-compression difference is less than 5 percent"),
    ("model.asymmetry_calibrated_min_pct", 10.0, "1", "Sec. 4.3, p. 448", "asymmetric BRBs (difference 10 to 15 percent) still calibrated accurately enough: lower"),
    ("model.asymmetry_calibrated_max_pct", 15.0, "1", "Sec. 4.3, p. 448", "upper"),
    ("eq4.cpd_offset", 4.0, "1", "Eqs. 4.1 and 4.2, p. 449", "CPD of a symmetric cycle = 2 (|D+| + |D-|) / Dby - 4 (4 mu - 4 for equal peaks)"),
    ("eq4.peak_sum_factor", 2.0, "1", "Eqs. 4.2 and 5, p. 449", "factor 2 on the sum of tension and compression peak core strains"),
    ("eq5.cps_offset_eps_y_factor", 4.0, "1", "Eq. 5, p. 449", "CPS per cycle = 2 (|eps+| + |eps-|) - 4 eps_y"),
    ("eq6.normalisation", 1.0, "1", "Eq. 6, p. 450", "hysteretic energy normalised by Pysc Dby (factor 1)"),
    ("sec5.growth_1", 0.25, "1", "Sec. 5.2 and Table 6, pp. 452-453", "GLP amplitude-growth rule: first inelastic amplitude as a fraction of a_max"),
    ("sec5.growth_2", 0.45, "1", "Sec. 5.2 and Table 6", "second"),
    ("sec5.growth_3", 0.60, "1", "Sec. 5.2 and Table 6", "third"),
    ("sec5.growth_4", 0.75, "1", "Sec. 5.2 and Table 6", "fourth"),
    ("sec5.growth_5", 1.00, "1", "Sec. 5.2 and Table 6", "fifth (a_max)"),
    ("sec5.min_cycles_per_amplitude", 2.0, "1", "Sec. 5.2(c), p. 452", "GLP number of cycles per deformation amplitude is at least 2"),
    ("sec5.average_total_cycles_text", 18.0, "1", "Sec. 5.2(d), p. 452", "average of the total number of cycles of the five code histories"),
    ("sec5.reference_total_cycles", 15.0, "1", "Sec. 5.2(d), p. 452", "reference value set for the total number of cycles"),
    ("sec5.min_cps_pct", 66.0, "1", "Sec. 5.1.2, p. 452", "the Japanese requirement CPS >= 66.0 percent is taken as the minimum CID of the global protocol"),
    ("sec5.max_strain_in_past_tests_pct", 3.9, "1", "Sec. 6.3, p. 455", "maximum steel core strain observed in past BRB tests [48]"),
    ("sec6.cpd_hs_vs_mild_min_pct", 34.0, "1", "Sec. 6.2, p. 455", "CPD of mild-steel specimens larger than high-strength ones by 34 to 38 percent: lower"),
    ("sec6.cpd_hs_vs_mild_max_pct", 38.0, "1", "Sec. 6.2, p. 455", "upper"),
    ("sec6.cpd_hs_vs_lyp_min_pct", 58.0, "1", "Sec. 6.2, p. 455", "CPD of low-yield-point specimens larger than high-strength ones by 58 to 64 percent: lower"),
    ("sec6.cpd_hs_vs_lyp_max_pct", 64.0, "1", "Sec. 6.2, p. 455", "upper"),
    ("sec6.cps_hs_vs_mild_min_pct", 2.0, "1", "Sec. 6.2, p. 455", "CPS of mild-steel specimens larger by 2 to 5 percent: lower"),
    ("sec6.cps_hs_vs_mild_max_pct", 5.0, "1", "Sec. 6.2, p. 455", "upper"),
    ("sec6.cps_hs_vs_lyp_min_pct", 3.0, "1", "Sec. 6.2, p. 455", "CPS of low-yield-point specimens larger by 3 to 7 percent: lower"),
    ("sec6.cps_hs_vs_lyp_max_pct", 7.0, "1", "Sec. 6.2, p. 455", "upper"),
    ("sec6.eu_vs_jp_ylr060_min_pct", 10.0, "1", "Sec. 6.2, p. 455", "EU CPD and CPS larger than JP by 10 to 12 percent at YLR 0.60: lower"),
    ("sec6.eu_vs_jp_ylr060_max_pct", 12.0, "1", "Sec. 6.2, p. 455", "upper"),
    ("sec6.eu_vs_cn_ylr050_min_pct", 22.0, "1", "Sec. 6.2, p. 455", "EU CPD and CPS larger than CN by 22 to 23 percent at YLR 0.50: lower"),
    ("sec6.eu_vs_cn_ylr050_max_pct", 23.0, "1", "Sec. 6.2, p. 455", "upper"),
    ("sec6.eu_vs_us_eh_ylr050_min_pct", 11.0, "1", "Sec. 6.2, p. 455", "EU total hysteretic energy larger than US by 11 to 13 percent at YLR 0.50: lower"),
    ("sec6.eu_vs_us_eh_ylr050_max_pct", 13.0, "1", "Sec. 6.2, p. 455", "upper"),
    ("sec6.glp1_vs_glp2_min_pct", 22.0, "1", "Sec. 6.3, p. 455", "GLP-1 cumulative inelastic deformation larger than GLP-2 by 22 to 23 percent: lower"),
    ("sec6.glp1_vs_glp2_max_pct", 23.0, "1", "Sec. 6.3, p. 455", "upper"),
    ("sec6.glp_vs_eu_cid_min_pct", 2.0, "1", "Sec. 6.3, p. 455", "GLP CPD and CPS smaller than EU by 2 to 4 percent: lower"),
    ("sec6.glp_vs_eu_cid_max_pct", 4.0, "1", "Sec. 6.3, p. 456", "upper"),
    ("sec6.glp_vs_eu_eh_min_pct", 12.0, "1", "Sec. 6.3, p. 456", "GLP hysteretic energy larger than EU by 12 to 13 percent: lower"),
    ("sec6.glp_vs_eu_eh_max_pct", 13.0, "1", "Sec. 6.3, p. 456", "upper"),
    ("sec6.glp2_cps_min_pct", 76.0, "1", "Sec. 6.3, p. 456", "GLP-2 CPS 76 to 79 percent for any material grade: lower"),
    ("sec6.glp2_cps_max_pct", 79.0, "1", "Sec. 6.3, p. 456", "upper"),
    ("sec6.glp1_cps_min_pct", 93.0, "1", "Sec. 6.3, p. 456", "GLP-1 CPS 93 to 96 percent: lower"),
    ("sec6.glp1_cps_max_pct", 96.0, "1", "Sec. 6.3, p. 456", "upper"),
    ("sec6.glp1_mu_hs", 22.0, "1", "Sec. 6.3, p. 455", "GLP-1 maximum ductility demand, high-strength steel (about)"),
    ("sec6.glp1_mu_mild", 28.0, "1", "Sec. 6.3, p. 455", "mild steel (about)"),
    ("sec6.glp1_mu_lyp", 33.0, "1", "Sec. 6.3, p. 455", "low-yield-point steel (about)"),
    ("sec6.glp2_mu_hs", 18.0, "1", "Sec. 6.3, p. 455", "GLP-2 maximum ductility demand, high-strength steel (about)"),
    ("sec6.glp2_mu_mild", 23.0, "1", "Sec. 6.3, p. 455", "mild steel (about)"),
    ("sec6.glp2_mu_lyp", 27.0, "1", "Sec. 6.3, p. 455", "low-yield-point steel (about)"),
    ("sec6.glp1_cpd_hs", 500.0, "1", "Sec. 6.3, p. 456", "GLP-1 CPD, high-strength steel (about)"),
    ("sec6.glp1_cpd_mild", 675.0, "1", "Sec. 6.3, p. 456", "mild steel (about)"),
    ("sec6.glp1_cpd_lyp", 800.0, "1", "Sec. 6.3, p. 456", "low-yield-point steel (about)"),
    ("sec6.glp2_cpd_hs", 400.0, "1", "Sec. 6.3, p. 456", "GLP-2 CPD, high-strength steel (about)"),
    ("sec6.glp2_cpd_mild", 550.0, "1", "Sec. 6.3, p. 456", "mild steel (about)"),
    ("sec6.glp2_cpd_lyp", 650.0, "1", "Sec. 6.3, p. 456", "low-yield-point steel (about)"),
    ("sec6.specimens_without_fatigue_failure", 35.0, "1", "Sec. 6.3, p. 456", "none of the 35 BRB specimens showed a low-cycle fatigue failure under GLP-1 or GLP-2"),
    ("ca.west_intra.duration_s", 20.0, "s", "Table 3, p. 447", "Canadian west intra-plate protocol duration, 25 cycles"),
    ("ca.west_intra.cd", 230.0, "1", "Table 3, p. 447", "cumulative ductility CD"),
    ("ca.west_intra.cpd", 130.0, "1", "Table 3, p. 447", "cumulative plastic ductility CPD"),
    ("ca.east_intra.duration_s", 10.0, "s", "Table 3, p. 447", "east intra-plate protocol duration, 22 cycles"),
    ("ca.east_intra.cd", 164.0, "1", "Table 3, p. 447", "CD"),
    ("ca.east_intra.cpd", 76.0, "1", "Table 3, p. 447", "CPD"),
    ("ca.west_inter.duration_s", 150.0, "s", "Table 3, p. 447", "west inter-plate protocol duration, 30 cycles"),
    ("ca.west_inter.cd", 200.0, "1", "Table 3, p. 447", "CD (printed CD = 200CPD = 80, the two entries run together)"),
    ("ca.west_inter.cpd", 80.0, "1", "Table 3, p. 447", "CPD"),
):
    _add(_a + _n, _v, _u, _L54, _loc, _A4D + _m, "O06")
# Table 1 (p. 444): cycles per amplitude and amplitude as a fraction of Dbd (step 1 of US and CN, and of GLP, is the first-yield deformation Dby)
for _code, _steps, _tot in (("us", ((2, "y"), (2, 0.5), (2, 1.0), (2, 1.5), (2, 2.0)), 10.0),
                            ("eu", ((5, 0.25), (5, 0.5), (10, 1.0)), 20.0),
                            ("cn", ((3, "y"), (3, 0.33), (3, 0.5), (3, 0.67), (3, 1.0), (3, 1.2)), 18.0)):
    for _i, (_c, _f) in enumerate(_steps, 1):
        _add(f"{_a}table1.{_code}.step{_i}.cycles", _c, "1", _L54, "Table 1, p. 444", _A4D + f"{_code.upper()} step {_i}: cycles per amplitude", "O06")
        if _f == "y":
            _add(f"{_a}table1.{_code}.step{_i}.is_first_yield", 1.0, "1", _L54, "Table 1, p. 444", _A4D + f"{_code.upper()} step {_i} amplitude is Dby (first yield of the specimen)", "O06")
        else:
            _add(f"{_a}table1.{_code}.step{_i}.dbd_factor", _f, "1", _L54, "Table 1, p. 444", _A4D + f"{_code.upper()} step {_i}: amplitude as a multiple of Dbd", "O06")
    _add(f"{_a}table1.{_code}.total_cycles", _tot, "1", _L54, "Table 1, p. 444", _A4D + f"{_code.upper()} total number of cycles" + (" (at least; the last US step 1.5 Dbd repeats until CID >= 200 Dby)" if _code == "us" else ""), "O06")
_add(_a + "table1.us.step6.dbd_factor", 1.5, "1", _L54, "Table 1, p. 444", _A4D + "US step 6: @1.5 Dbd until CID >= 200 Dby (cycle count not fixed)", "O06")
# Table 2 (p. 447): Japanese protocol in core strain
for _i, (_c, _a_pct) in enumerate(((3, "y"), (3, 0.5), (3, 1.0), (3, 2.0), (3, 3.0)), 1):
    _add(f"{_a}table2.jp.step{_i}.cycles", _c, "1", _L54, "Table 2, p. 447", _A4D + f"JP step {_i}: cycles per amplitude", "O06")
    if _a_pct == "y":
        _add(f"{_a}table2.jp.step{_i}.is_first_yield", 1.0, "1", _L54, "Table 2, p. 447", _A4D + "JP step 1 amplitude is eps_y (first yield)", "O06")
    else:
        _add(f"{_a}table2.jp.step{_i}.eps_pct", _a_pct, "1", _L54, "Table 2, p. 447", _A4D + f"JP step {_i}: core strain amplitude, percent", "O06")
_add(_a + "table2.jp.total_cycles_min", 15.0, "1", _L54, "Table 2, p. 447", _A4D + "JP total number of cycles, at least (then 3.0 percent until fracture)", "O06")
# Table 3 (p. 447): Canadian protocols (Dehghani and Tremblay), cycles and frequency per amplitude (multiples of Dby)
for _name, _rows, _tot in (("west_intra", ((8, 1.0, 2.87), (6, 1.5, 1.92), (4, 2.5, 1.15), (3, 3.5, 0.82), (2, 4.5, 0.65), (2, 5.5, 0.52)), 25.0),
                           ("east_intra", ((8, 1.0, 4.10), (6, 1.5, 2.74), (4, 2.5, 1.64), (4, 3.5, 1.17)), 22.0),
                           ("west_inter", ((12, 1.0, 0.333), (10, 1.5, 0.222), (5, 2.5, 0.133), (3, 3.5, 0.095)), 30.0)):
    for _i, (_c, _m, _f) in enumerate(_rows, 1):
        _add(f"{_a}table3.ca.{_name}.step{_i}.cycles", _c, "1", _L54, "Table 3, p. 447", _A4D + f"CA {_name} step {_i}: cycles", "O06")
        _add(f"{_a}table3.ca.{_name}.step{_i}.dby_factor", _m, "1", _L54, "Table 3, p. 447", _A4D + f"CA {_name} step {_i}: amplitude as a multiple of Dby", "O06")
        _add(f"{_a}table3.ca.{_name}.step{_i}.frequency_hz", _f, "Hz", _L54, "Table 3, p. 447", _A4D + f"CA {_name} step {_i}: cyclic frequency", "O06")
    _add(f"{_a}table3.ca.{_name}.total_cycles", _tot, "1", _L54, "Table 3, p. 447", _A4D + f"CA {_name} total number of cycles", "O06")
# Table 4 (p. 449): the five code histories in core strain, YLR 0.50 and 0.60 (None = first-yield strain eps_y; amplitudes are percent core strain)
_T4 = {("us", "050"): ((2, None), (2, 1.0), (2, 2.0), (2, 3.0), (2, 4.0)), ("us", "060"): ((2, None), (2, 0.83), (2, 1.65), (2, 2.48), (2, 3.3)),
       ("eu", "050"): ((5, 0.5), (5, 1.0), (10, 2.0)), ("eu", "060"): ((5, 0.41), (5, 0.83), (10, 1.65)),
       ("cn", "050"): ((3, None), (3, 0.67), (3, 1.0), (3, 1.33), (3, 2.0), (3, 2.4)), ("cn", "060"): ((3, None), (3, 0.55), (3, 0.83), (3, 1.1), (3, 1.65), (3, 1.98))}
for (_code, _y), _steps in _T4.items():
    for _i, (_c, _e) in enumerate(_steps, 1):
        _add(f"{_a}table4.{_code}.ylr{_y}.step{_i}.cycles", _c, "1", _L54, "Table 4, p. 449", _A4D + f"{_code.upper()} YLR 0.{_y[1:]} step {_i}: cycles", "O06")
        if _e is None:
            _add(f"{_a}table4.{_code}.ylr{_y}.step{_i}.is_first_yield", 1.0, "1", _L54, "Table 4, p. 449", _A4D + f"{_code.upper()} YLR 0.{_y[1:]} step {_i} amplitude is eps_y", "O06")
        else:
            _add(f"{_a}table4.{_code}.ylr{_y}.step{_i}.eps_pct", _e, "1", _L54, "Table 4, p. 449", _A4D + f"{_code.upper()} YLR 0.{_y[1:]} step {_i}: core strain amplitude, percent", "O06")
for _code, _tot in (("us", 10.0), ("eu", 20.0), ("cn", 18.0)):
    for _y in ("050", "060"):
        _add(f"{_a}table4.{_code}.ylr{_y}.total_cycles", _tot, "1", _L54, "Table 4, p. 449", _A4D + f"{_code.upper()} YLR 0.{_y[1:]} total number of cycles", "O06")
_add(_a + "table4.jp.total_cycles", 15.0, "1", _L54, "Table 4, p. 449", _A4D + "JP total number of cycles", "O06")
_add(_a + "table4.ca.total_cycles", 25.0, "1", _L54, "Table 4, p. 449", _A4D + "CA total number of cycles (west intra-plate protocol in core ductility)", "O06")
# Table 5 (p. 451): group averages of the code histories: (mu_max, CPD, CPS percent, normalised hysteretic energy)
_T5 = {"us": {("g1", "050"): (33.2, 631, 76.1, 943.7), ("g1", "060"): (27.4, 515, 62.1, 722.1), ("g2", "050"): (28.3, 535, 75.5, 703.2), ("g2", "060"): (23.4, 435, 61.5, 538.5),
              ("g3", "050"): (21.5, 399, 74.0, 479.2), ("g3", "060"): (17.8, 323, 60.0, 370.8)},
       "eu": {("g1", "050"): (16.6, 832, 100.3, 1050.5), ("g1", "060"): (13.7, 672, 81.1, 806.2), ("g2", "050"): (14.2, 699, 98.7, 778.5), ("g2", "060"): (11.7, 563, 79.4, 595.0),
              ("g3", "050"): (10.8, 512, 95.1, 540.9), ("g3", "060"): (8.9, 409, 75.9, 413.9)},
       "cn": {("g1", "050"): (19.9, 676, 81.5, 860.9), ("g1", "060"): (16.4, 547, 66.0, 661.3), ("g2", "050"): (17.0, 569, 80.3, 639.0), ("g2", "060"): (14.0, 459, 64.8, 488.9),
              ("g3", "050"): (12.9, 418, 77.6, 444.6), ("g3", "060"): (10.7, 334, 62.1, 341.0)}}
_T5N = ("mu_max", "cpd", "cps_pct", "eh")
for _code, _d in _T5.items():
    for (_g, _y), _row in _d.items():
        for _n, _v in zip(_T5N, _row):
            _add(f"{_a}table5.{_code}.{_g}.ylr{_y}.{_n}", _v, "1", _L54, "Table 5, p. 451", _A4D + f"{_code.upper()} {_g.upper()} YLR 0.{_y[1:]}: {_n}", "O06")
for _code, _d in (("jp", {"g1": (24.9, 599, 72.2, 810.9), "g2": (21.2, 504, 71.2, 602.7), "g3": (16.1, 372, 69.1, 415.2)}),
                  ("ca", {"g1": (5.5, 130, 15.7, 99.5), "g2": (5.5, 130, 18.4, 108.2), "g3": (5.5, 130, 24.2, 129.3)})):
    for _g, _row in _d.items():
        for _n, _v in zip(_T5N, _row):
            _add(f"{_a}table5.{_code}.{_g}.{_n}", _v, "1", _L54, "Table 5, p. 451", _A4D + f"{_code.upper()} {_g.upper()}: {_n}", "O06")
# Fig. 9 and Fig. 10a legends (specimen S11, YLR 0.60), numbers printed inside the figures
for _code, _cpd, _cps, _eh, _nc in (("us", 328, 60.1, 388.6, 10), ("eu", 415, 76.1, 435.0, 20), ("cn", 340, 62.3, 358.7, 18), ("jp", 377, 69.2, 435.1, 15), ("ca", 130, 23.8, 158.5, 25)):
    _add(f"{_a}fig9.s11.{_code}.cpd", _cpd, "1", _L54, "Fig. 9a, p. 451 (printed in the figure)", _A4D + f"specimen S11, {_code.upper()} protocol: CPD", "O06")
    _add(f"{_a}fig9.s11.{_code}.cps_pct", _cps, "1", _L54, "Fig. 9a, p. 451", _A4D + f"specimen S11, {_code.upper()}: CPS percent", "O06")
    _add(f"{_a}fig9.s11.{_code}.eh_total", _eh, "1", _L54, "Fig. 9b and Fig. 10a legend, p. 451", _A4D + f"specimen S11, {_code.upper()}: total normalised hysteretic energy", "O06")
    _add(f"{_a}fig10.s11.{_code}.nc_total", _nc, "1", _L54, "Fig. 10a legend, p. 451", _A4D + f"specimen S11, {_code.upper()}: total number of cycles", "O06")
# Table 6 (p. 453): the proposed global loading protocols; step 1 is the first-yield strain, steps 2-6 are 0.25, 0.45, 0.6, 0.75, 1.0 of a_max
for _g, _y, _steps in (("glp1", "050", ((3, None), (3, 1.0), (2, 1.8), (2, 2.4), (2, 3.0), (2, 4.0))), ("glp2", "060", ((3, None), (3, 0.8), (2, 1.5), (2, 2.0), (2, 2.5), (2, 3.3)))):
    _add(f"{_a}table6.{_g}.ylr", float(_y) / 100.0, "1", _L54, "Table 6, p. 453", _A4D + f"{_g.upper()} is the protocol for YLR 0.{_y[1:]}", "O06")
    _add(f"{_a}table6.{_g}.total_cycles", 14.0, "1", _L54, "Table 6, p. 453", _A4D + f"{_g.upper()} total number of cycles", "O06")
    for _i, (_c, _e) in enumerate(_steps, 1):
        _add(f"{_a}table6.{_g}.step{_i}.cycles", _c, "1", _L54, "Table 6, p. 453", _A4D + f"{_g.upper()} step {_i}: cycles per amplitude", "O06")
        if _e is None:
            _add(f"{_a}table6.{_g}.step{_i}.is_first_yield", 1.0, "1", _L54, "Table 6, p. 453", _A4D + f"{_g.upper()} step 1 amplitude is eps_y (first yield of the specimen)", "O06")
        else:
            _add(f"{_a}table6.{_g}.step{_i}.eps_pct", _e, "1", _L54, "Table 6, p. 453", _A4D + f"{_g.upper()} step {_i}: core strain amplitude, percent", "O06")
_add(_a + "table6.glp1.amax_pct", 4.0, "1", _L54, "Sec. 6.3, p. 455 and Table 6", _A4D + "GLP-1 target deformation a_max = 4.0 percent Ly", "O06")
_add(_a + "table6.glp2.amax_pct", 3.3, "1", _L54, "Sec. 6.3, p. 455 and Table 6", _A4D + "GLP-2 target deformation a_max = 3.3 percent Ly", "O06")
# Table 7 (p. 455): group averages of GLP-1 (YLR 0.50) and GLP-2 (YLR 0.60)
for _g, _rows in (("glp1", {"g1": (33.2, 798, 96.3, 1169.4), "g2": (28.3, 676, 95.4, 870.6), "g3": (21.5, 503, 93.4, 594.9)}),
                  ("glp2", {"g1": (27.4, 652, 78.7, 899.0), "g2": (23.4, 551, 77.8, 669.4), "g3": (17.8, 408, 75.8, 461.7)})):
    for _gr, _row in _rows.items():
        for _n, _v in zip(_T5N, _row):
            _add(f"{_a}table7.{_g}.{_gr}.{_n}", _v, "1", _L54, "Table 7, p. 455", _A4D + f"{_g.upper()} {_gr.upper()}: {_n}", "O06")
# derived checks (arithmetic on printed numbers; repeated in the tests)
_add(_a + "derived.glp_total_cycles", 14.0, "1", _L54, "Table 6 (3+3+2+2+2+2)", _A4V + "cycles of GLP-1 and GLP-2 added up, equals the printed 14", "O06")
_add(_a + "derived.glp_elastic_cycle_fraction", 3.0 / 14.0, "1", _L54, "Table 6 and Fig. 15 (3 elastic of 14 cycles)", _A4V + "elastic cycles over all cycles, about 0.21 (the dotted line at N/Ntotal 0.2 in Fig. 15)", "O06")
_add(_a + "derived.ca_west_intra_cpd_from_table3", 130.0, "1", _L54, "Table 3 (sum n 4 (mu - 1))", _A4V + "Canadian west intra-plate CPD recomputed from its cycles equals the printed 130", "O06")
_add(_a + "derived.group_eps_y_g3_from_us_ylr050_pct", 80.0 / (399.0 + 32.0), "1", _L54, "Table 5 and Table 4 (US YLR 0.50: CPD = 80 / eps_y - 32)", _A4V + "mean yield strain of group G3 implied by the US CPD of 399, percent (L055 Table 2 gives 0.1861)", "O06")
# documented inconsistencies (value = the number that disagrees; comparison in the tests and the guide)
_add(_a + "discrepancy.eq2_ylr060_vs_printed_165", 1.6749, "1", _L54, "Eq. 2 at drift 0.02 against Sec. 4.3, p. 448", _A4X + "Eq. 2 with theta 0.02 and YLR 0.60 gives 1.675 percent (Fig. 3b point reads about 1.68) while the text prints 1.65 percent; YLR 0.50 gives 2.010 against the printed 2.0; the printed 1.65 is what Table 4 uses", "O06")
_add(_a + "discrepancy.cid_equivalence_text_vs_fig9a", 355.0, "1", _L54, "Sec. 5.1.2, p. 452 against Fig. 9a, p. 451", _A4X + "text gives CPS 66.0 percent = CPD 355 and CPD 200 = CPS 37.2 percent, Fig. 9a (specimen S11) prints CPD 360 and CPS 36.7 percent; the ratios 0.186 and 0.1835 are different yield strains", "O06")
_add(_a + "discrepancy.glp_vs_eu_cid_text_vs_tables", 0.2, "1", _L54, "Sec. 6.3, p. 455 against Tables 5 and 7", _A4X + "text says GLP CPD and CPS are 2 to 4 percent smaller than EU; the tables give CPD 0.2 to 4.1 percent smaller (GLP-2 G3: 408 against 409)", "O06")
_add(_a + "discrepancy.glp_vs_eu_eh_text_vs_tables", 10.0, "1", _L54, "Sec. 6.3, p. 456 against Tables 5 and 7", _A4X + "text says GLP hysteretic energy is 12 to 13 percent larger than EU; Tables 5 and 7 give 10.0 (GLP-1 G3) to 12.5 percent (GLP-2 G2)", "O06")
_add(_a + "discrepancy.table7_glp2_g2_eh_vs_l055_group_mean", 669.4, "1", _L54, "Table 7, p. 455 against L055 Tables 5-6 per-specimen results", _A4X + "GLP-2 group G2 normalised hysteretic energy is printed 669.4 here, while the mean of the 19 mild-steel specimens in the data article (L055) is 664.1; the 21 other group averages of Tables 5 and 7 reproduce from L055 within rounding", "O06")
_add(_a + "discrepancy.cn_ylr060_g1_cps_reaches_jp_minimum", 66.0, "1", _L54, "Sec. 5.1.2, p. 452 against Table 5", _A4X + "text says neither US nor CN histories reach the Japanese minimum at YLR 0.60, but the CN group G1 average CPS is 66.0 percent, equal to the minimum", "O06")

# ------------------------------------------------------------------ Pacheco, de Brito, Chastre and Evangelista 2019 (L086), J. Adv. Concr. Technol. 17(3), 102-125, doi:10.3151/jact.17.3.102
# Model uncertainty theta of code relations fc -> Ecm and fc -> fctm (EC2:2008, Model Code 2010, the October 2017 draft of EC2 called "Eurocode 2 (2020)" in the paper, ACI 318-14).
# Whole paper (24 PDF pages = journal pp. 102-125) read 2026-12-04 by pdftotext (reading order and -layout); Table 1 (p. 103), Tables 2 and 4-5 (pp. 109, 113) checked on page images.
# Provenance class is the first token of each meaning: CODE_SPECIFIED = formula constant of a code as restated in Table 1; DIRECT_PUBLISHED = printed number of the paper;
# DERIVED_FROM_PUBLISHED = arithmetic on printed numbers; DOCUMENTED_DISCREPANCY = number that disagrees with another registered source (both kept).
# All strengths are cylinder strengths in MPa; theta = experimental value over code estimate (Eq. 1). theta of Ec uses alpha as specified in each code.
_L86 = "L086"
_p = "pacheco2019."
_P_CS, _P_DP, _P_DV, _P_DX = "CODE_SPECIFIED: ", "DIRECT_PUBLISHED: ", "DERIVED_FROM_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: "
for _n, _v, _u, _loc, _m, _r in (
    ("fcm_offset", 8.0, "MPa", "Sec. 3.1, p. 104", _P_CS + "fcm = fck + 8 MPa used to convert characteristic to mean strength (EC2:2008, EC2 draft 2017, Model Code 2010)", "C01 C09 C16"),
    ("fctm.class_limit", 50.0, "MPa", "Table 1 Eqs. 2 and 3, p. 103 (strength class C50)", _P_CS + "strength class at which the fctm branch changes (fck, MPa)", "C16"),
    ("fctm.ec2008.coeff_le_C50", 0.30, "1", "Table 1 Eq. 2, p. 103", _P_CS + "fctm = 0.30 (fcm - 8)^(2/3) for classes up to C50 (EC2:2008 and Model Code 2010)", "C16"),
    ("fctm.ec2008.exp_le_C50", 2.0 / 3.0, "1", "Table 1 Eq. 2, p. 103", _P_CS + "exponent of (fcm - 8) up to C50", "C16"),
    ("fctm.ec2008.ln_coeff_gt_C50", 2.12, "1", "Table 1 Eq. 2, p. 103", _P_CS + "fctm = 2.12 ln(1 + fcm/10) above C50 (EC2:2008 and Model Code 2010)", "C16"),
    ("fctm.ec2008.ln_divisor_gt_C50", 10.0, "MPa", "Table 1 Eq. 2, p. 103", _P_CS + "fcm divisor inside the logarithm above C50", "C16"),
    ("fctm.draft2017.coeff_le_C50", 0.30, "1", "Table 1 Eq. 3, p. 103", _P_CS + "fctm = 0.30 (fcm - 8)^(2/3) up to C50 (October 2017 draft of EC2)", "C16"),
    ("fctm.draft2017.exp_le_C50", 2.0 / 3.0, "1", "Table 1 Eq. 3, p. 103", _P_CS + "exponent of (fcm - 8) up to C50 in the 2017 draft", "C16"),
    ("fctm.draft2017.coeff_gt_C50", 1.10, "1", "Table 1 Eq. 3, p. 103", _P_CS + "fctm = 1.10 (fcm - 8)^(1/3) above C50 in the 2017 draft", "C16"),
    ("fctm.draft2017.exp_gt_C50", 1.0 / 3.0, "1", "Table 1 Eq. 3, p. 103", _P_CS + "exponent of (fcm - 8) above C50 in the 2017 draft", "C16"),
    ("fctm.aci.splitting_coeff", 0.56, "1", "Table 1 Eq. 4, p. 103", _P_CS + "ACI 318 mean splitting tensile strength 0.56 sqrt(fcm), MPa", "C16"),
    ("fctm.aci.splitting_exp", 0.5, "1", "Table 1 Eq. 4, p. 103", _P_CS + "exponent of fcm in the ACI 318 splitting strength", "C16"),
    ("fctm.fractile_005_factor", 0.7, "1", "Sec. 5.4, p. 114", _P_CS + "EC2 and Model Code 2010 take fctk,0.05 as 0.7 fctm", "C16"),
    ("fctm.fractile_095_factor", 1.3, "1", "Sec. 5.4, p. 114", _P_CS + "EC2 and Model Code 2010 take fctk,0.95 as 1.3 fctm", "C16"),
    ("fctm.splitting_to_uniaxial", 1.0, "1", "Sec. 3.1, p. 104", _P_DP + "factor taken between splitting and uniaxial tensile strength (Malarics and Muller 2010; Model Code 2010)", "C16"),
    ("Ecm.ec2008.coeff", 22000.0, "1", "Table 1 Eq. 5, p. 103", _P_CS + "Ecm = alpha 22000 (fcm/10)^0.3, MPa (EC2:2008)", "C09"),
    ("Ecm.ec2008.exp", 0.3, "1", "Table 1 Eq. 5, p. 103", _P_CS + "exponent of fcm/10 in EC2:2008", "C09"),
    ("Ecm.mc2010.coeff", 21500.0, "1", "Table 1 Eq. 6, p. 103", _P_CS + "Ecm = alpha 21500 (fcm/10)^(1/3), MPa (Model Code 2010)", "C09"),
    ("Ecm.mc2010.exp", 1.0 / 3.0, "1", "Table 1 Eq. 6, p. 103", _P_CS + "exponent of fcm/10 in Model Code 2010", "C09"),
    ("Ecm.draft2017.coeff", 10000.0, "1", "Table 1 Eq. 7, p. 103", _P_CS + "Ecm = alpha 10000 fcm^(1/3), MPa (October 2017 draft of EC2)", "C09"),
    ("Ecm.draft2017.exp", 1.0 / 3.0, "1", "Table 1 Eq. 7, p. 103", _P_CS + "exponent of fcm in the 2017 draft", "C09"),
    ("Ecm.aci.coeff", 4700.0, "1", "Table 1 Eq. 8, p. 103", _P_CS + "Ecm = 4700 sqrt(fcm), MPa (ACI 318, no alpha)", "C09"),
    ("Ecm.aci.exp", 0.5, "1", "Table 1 Eq. 8, p. 103", _P_CS + "exponent of fcm in ACI 318", "C09"),
    ("alpha.quartzite", 1.0, "1", "Sec. 3.1, p. 103", _P_CS + "aggregate factor alpha of Eqs. 5-7 for quartzite", "C09"),
    ("alpha.basalt", 1.2, "1", "Sec. 3.1, p. 103", _P_CS + "alpha for basalt", "C09"),
    ("alpha.sandstone", 0.7, "1", "Sec. 3.1, p. 103", _P_CS + "alpha for sandstone", "C09"),
    ("alpha.limestone", 0.9, "1", "Sec. 3.1, p. 103", _P_CS + "alpha for limestone", "C09"),
    ("alpha.recycled", 0.7, "1", "Sec. 3.1, p. 103", _P_DP + "alpha used by the authors for recycled concrete aggregate (analysis choice after Silva et al. 2016, not a code value); granite has no alpha in the text", "C09"),
    ("cylinder.standard_diameter", 150.0, "mm", "Sec. 2, p. 103", _P_DP + "standard cylinder 150 mm x 300 mm", "C09"),
    ("cylinder.small_diameter", 100.0, "mm", "Sec. 2, p. 103", _P_DP + "small cylinder 100 mm x 200 mm", "C09"),
    ("database.age_days", 28.0, "1", "Sec. 3.3, p. 104", _P_DP + "all test data at 28 days", "C09"),
    ("theta.E.cov", 0.12, "1", "Sec. 4.4, p. 109 and Table 2", _P_DP + "coefficient of variation of theta_E, all codes, both cylinder sizes, all aggregates", "C09"),
    ("theta.fct.cov", 0.15, "1", "Sec. 5.4, p. 113 and Table 4", _P_DP + "coefficient of variation of theta_fct, all codes", "C16"),
    ("theta.fct.rounding", 0.05, "1", "Sec. 5.4, p. 113", _P_DP + "theta_fct data rounded to multiples of this value", "C16"),
    ("sls.beta", 1.5, "1", "Sec. 4.4, p. 110", _P_DP + "target reliability index of irreversible SLS over 50 years (probability of failure about 7 percent)", "C09"),
    ("sls.alpha_R_form", 0.8, "1", "Sec. 4.4, p. 110 (Eurocode 0)", _P_DP + "FORM sensitivity factor of a leading resistance variable, used in Eq. 10", "C09"),
    ("sls.service_life_years", 50.0, "1", "Table 3 caption, p. 110", _P_DP + "design service life of Table 3", "C09"),
    ("weighting.mid_range_factor", 3.0, "1", "Sec. 4.4, p. 109", _P_DP + "mixes in the 30-50 and 50-70 MPa ranges weigh three times those of 10-30, 70-90 and 90-110 MPa when averaging theta_E", "C09"),
    ("aci.fct_rel_error_70_90_pct", 20.0, "1", "Sec. 5.4, p. 113", _P_DP + "relative error of the ACI 318 theta_fctd for concrete of 70-90 MPa, percent (conservative, accepted)", "C16"),
    ("fct.test_above_fc", 70.0, "MPa", "Sec. 6, p. 114", _P_DP + "if fc exceeds this value splitting tensile strength should be tested", "C16"),
):
    _add(_p + _n, _v, _u, _L86, _loc, _m, _r)
# Table 2: average theta_E, 150 mm cylinders. Columns: EC2:2008, Model Code 2010 and EC2 draft 2017, ACI 318.
for _agg, _e, _m, _a in (("LS", 1.20, 1.15, 1.15), ("QZ", 1.00, 0.95, 1.05), ("BS", 0.90, 0.90, 1.10), ("GR", 0.85, 0.80, 0.85), ("RA", 1.20, 1.20, 0.90)):
    for _code, _v in (("ec2008", _e), ("mc2010_draft2017", _m), ("aci", _a)):
        _add(_p + f"table2.theta_E.{_agg}.{_code}", _v, "1", _L86, "Table 2, p. 109",
             _P_DP + f"average theta_E of {_agg} concrete (150 mm cylinders), {_code}; Ec,actual = theta_E Ec,code (Eq. 9)", "C09")
for _agg, _v in (("LS", 0.90), ("GR", 0.90), ("RA", 0.95)):
    _add(_p + f"table2.ratio_100_150.{_agg}", _v, "1", _L86, "Table 2, p. 109",
         _P_DP + f"factor on theta_E when fc comes from 100 mm cylinders, {_agg}, all codes (not developed for QZ and BS)", "C09")
# Table 3: estimated design theta_Ed, beta 1.5, 50 years.
for _agg, _e, _m, _a in (("LS", 1.03, 0.98, 0.98), ("QZ", 0.86, 0.81, 0.90), ("BS", 0.77, 0.77, 0.94), ("GR", 0.73, 0.68, 0.73), ("RA", 1.03, 1.03, 0.77)):
    for _code, _v in (("ec2008", _e), ("mc2010_draft2017", _m), ("aci", _a)):
        _add(_p + f"table3.theta_Ed.{_agg}.{_code}", _v, "1", _L86, "Table 3, p. 110",
             _P_DP + f"estimated design value theta_Ed of {_agg} concrete (beta 1.5, 50 years, Eq. 10), {_code}", "C09")
# Table 4: average theta_fct, 150 mm cylinders; Table 5: design value and 5 / 95 percent fractiles.
for _morph, _e, _a, _re, _ra in (("CNA", 1.25, 1.15, 0.90, 0.90), ("CRA", 1.20, 1.00, 0.85, 0.90)):
    _add(_p + f"table4.theta_fct.{_morph}.ec2008_mc2010_draft2017", _e, "1", _L86, "Table 4, p. 113", _P_DP + f"average theta_fct, {_morph}, EC2 (2008 and 2017 draft) and Model Code 2010; fct,actual = theta_fct fct,code (Eq. 11)", "C16")
    _add(_p + f"table4.theta_fct.{_morph}.aci", _a, "1", _L86, "Table 4, p. 113", _P_DP + f"average theta_fct, {_morph}, ACI 318", "C16")
    _add(_p + f"table4.ratio_100_150.{_morph}.ec2008_mc2010_draft2017", _re, "1", _L86, "Table 4, p. 113", _P_DP + f"factor on theta_fct for 100 mm cylinders, {_morph}, EC2 and Model Code 2010", "C16")
    _add(_p + f"table4.ratio_100_150.{_morph}.aci", _ra, "1", _L86, "Table 4, p. 113", _P_DP + f"factor on theta_fct for 100 mm cylinders, {_morph}, ACI 318", "C16")
for _morph, _d, _da, _k5, _k95 in (("CNA", 1.03, 0.94, 0.94, 1.56), ("CRA", 0.98, 0.82, 0.90, 1.50)):
    _add(_p + f"table5.theta_fctd.{_morph}.ec2008_mc2010_draft2017", _d, "1", _L86, "Table 5, p. 113", _P_DP + f"estimated design theta_fctd, {_morph}, EC2 and Model Code 2010", "C16")
    _add(_p + f"table5.theta_fctd.{_morph}.aci", _da, "1", _L86, "Table 5, p. 113", _P_DP + f"estimated design theta_fctd, {_morph}, ACI 318", "C16")
    _add(_p + f"table5.theta_fctk005.{_morph}", _k5, "1", _L86, "Table 5, p. 113", _P_DP + f"theta_fctk,0.05, {_morph}, EC2 and Model Code 2010 (ACI 318 gives none)", "C16")
    _add(_p + f"table5.theta_fctk095.{_morph}", _k95, "1", _L86, "Table 5, p. 113", _P_DP + f"theta_fctk,0.95, {_morph}, EC2 and Model Code 2010 (ACI 318 gives none)", "C16")
# derived checks (arithmetic on printed numbers; repeated in the tests)
_add(_p + "derived.design_factor_E", 1.0 - 0.8 * 1.5 * 0.12, "1", _L86, "Eq. 10 with Sec. 4.4 (1 - alpha_R beta CoV)", _P_DV + "theta_Ed / average theta_E = 0.856; reproduces every entry of Table 3 within 0.006", "C09")
_add(_p + "derived.design_factor_fct", 1.0 - 0.8 * 1.5 * 0.15, "1", _L86, "Eq. 10 with Sec. 5.4 (1 - alpha_R beta CoV)", _P_DV + "theta_fctd / average theta_fct = 0.82; reproduces the theta_fctd entries of Table 5 within 0.006", "C16")
_add(_p + "derived.alpha_effective_recycled_draft2017", 0.7 * 1.20, "1", _L86, "Table 2 (RA, draft 2017) times alpha 0.7", _P_DV + "alpha x average theta_E for recycled aggregate under the 2017 draft: the Ec of such concrete is on average 0.84 of the draft formula with alpha 1", "C09")
_add(_p + "derived.draft2017_over_en2023_kE_quartzite", 10000.0 / 9500.0, "1", _L86, "Table 1 Eq. 7 against en2023.kE_default", _P_DV + "ratio of the 2017 draft coefficient (alpha 1.0) to the kE default of the published EN 1992-1-1:2023 (L068)", "C09")
# documented inconsistencies (both numbers are kept; comparison in the tests and the guide)
_add(_p + "discrepancy.draft2017_kE_vs_en2023_default", 10000.0, "1", _L86, "Table 1 Eq. 7, p. 103 against en2023.kE_default (L068 Eq. 5.1)", _P_DX + "the October 2017 draft prints Ecm = alpha 10000 fcm^(1/3); the published EN 1992-1-1:2023 default kE is 9500 (5 percent lower). Both are kept; the register's en2023 value is used by the model layer", "C09")
_add(_p + "discrepancy.GR_ratio_100_150_actual_vs_recommended", 1.05, "1", _L86, "Table 2 footnote, p. 109", _P_DX + "actual 100/150 mm ratio found for granite is 1.05, above 1.0 and not physically meaningful; 0.90 is recommended instead (Table 2 and table2.ratio_100_150.GR)", "C09")

# ------------------------------------------------------------------ Ruiz, De La Rosa, Poveda, Zanon, Schafer and Wolf 2023 (L087), Hormigon y Acero 74(299-300), 187-198, doi:10.33586/hya.2022.3092
# Compressive model of prEN 1992-1-1:2022 (draft of 10 November 2022): Sargin curve with k = 1.05 eps_c1 Ecm / fcm for plain concrete and the steel-fibre (SFRC) changes of Annex L.
# Whole paper (12 PDF pages = journal pp. 187-198) read 2026-12-04; pdftotext reading order is scrambled by overlaid text, so pages 3-10 were read on page images (Eqs. 1-23, Tables 1-4, Figs. 1-7).
# Provenance class is the first token of each meaning: CODE_SPECIFIED = constant of the draft as quoted; DIRECT_PUBLISHED = number printed by the authors; DERIVED_FROM_PUBLISHED = arithmetic on printed
# numbers; DOCUMENTED_DISCREPANCY = printed number that disagrees with its own equations. The SFRC rows are REFERENCE_ONLY: the building model uses plain concrete.
# Per-mille quantities are stored with unit per_mille; the printed 0.03 and 2.2 of the SFRC equations are per MPa of fR,1k and are kept as plain numbers.
_L87 = "L087"
_r = "ruiz2023."
_R_CS, _R_DP, _R_DV, _R_DX = "CODE_SPECIFIED: ", "DIRECT_PUBLISHED: ", "DERIVED_FROM_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: "
for _n, _v, _u, _loc, _m, _c in (
    ("plain.sargin_k_coeff", 1.05, "1", "Eq. 4, p. 189", _R_CS + "k = 1.05 eps_c1 Ecm / fcm of the Sargin curve (Formula 5.6 of the draft), up to the peak; k is dimensionless", "C01"),
    ("plain.eps_c1_coeff", 0.7, "1", "Eq. 5, p. 189", _R_CS + "eps_c1 [per mille] = 0.7 fcm^(1/3), fcm in MPa", "C01"),
    ("plain.eps_c1_cap", 2.8, "per_mille", "Eq. 5, p. 189", _R_CS + "upper limit of eps_c1", "C01"),
    ("plain.eps_cu1_base", 2.8, "per_mille", "Eq. 7, p. 189", _R_CS + "eps_cu1 [per mille] = 2.8 + 14 (1 - fcm/108)^4", "C01"),
    ("plain.eps_cu1_coeff", 14.0, "per_mille", "Eq. 7, p. 189", _R_CS + "coefficient of the fcm term of eps_cu1", "C01"),
    ("plain.eps_cu1_fcm_ref", 108.0, "MPa", "Eq. 7, p. 189", _R_CS + "fcm in the denominator of eps_cu1", "C01"),
    ("plain.eps_cu1_cap", 3.5, "per_mille", "Eq. 7, p. 189", _R_CS + "upper limit of eps_cu1 (the 3.5 per mille cap)", "C01"),
    ("plain.uls_eps_c2", 0.0020, "1", "Sec. 2.2, p. 188 and Eq. 15, p. 190", _R_CS + "parabola-rectangle peak strain of plain concrete", "C01"),
    ("plain.uls_eps_cu", 0.0035, "1", "Sec. 2.2, p. 188 and Eq. 15, p. 190", _R_CS + "parabola-rectangle ultimate strain of plain concrete", "C01"),
    ("sfrc.eps_c1_fR1k_coeff", 0.03, "1", "Eq. 1, p. 188", _R_CS + "SFRC eps_c1 = 0.7 fcm^(1/3) (1 + 0.03 fR,1k), fR,1k in MPa (0.03 per MPa); REFERENCE_ONLY", "C01"),
    ("sfrc.k_numerator", 20.0, "1", "Eq. 2, p. 188", _R_CS + "SFRC descending branch k = 1 + 20 / sqrt(82 - 2.2 fR,1k), eps_cu1 = k eps_c1; numerator", "C01"),
    ("sfrc.k_radicand_const", 82.0, "1", "Eq. 2, p. 188", _R_CS + "constant inside the square root of the SFRC k", "C01"),
    ("sfrc.k_radicand_slope", 2.2, "1", "Eq. 2, p. 188", _R_CS + "per MPa of fR,1k inside the square root of the SFRC k", "C01"),
    ("sfrc.uls_eps_c2", 0.0025, "1", "Annex L.8.1 (4) quoted on p. 188", _R_CS + "SFRC parabola-rectangle peak strain", "C01"),
    ("sfrc.uls_eps_cu", 0.0060, "1", "Annex L.8.1 (4) quoted on p. 188", _R_CS + "SFRC parabola-rectangle ultimate strain", "C01"),
    ("sfrc.sigR_over_fcm_const", 0.1839, "1", "Eq. 12, p. 190", _R_DP + "sigma_R / fcm = 0.1839 + 0.02203 fR,1k (residual compressive strength, eta = 3), constant", "C01"),
    ("sfrc.sigR_over_fcm_slope", 0.02203, "1", "Eq. 12, p. 190", _R_DP + "slope per MPa of fR,1k of sigma_R / fcm", "C01"),
    ("sfrc.eq20_const", -1.77, "1", "Eq. 20, p. 192", _R_DP + "sigma_R [MPa] = -1.77 + 1.807 fR,1k + 9.12 fR,3k / fR,1k, constant", "C01"),
    ("sfrc.eq20_fR1k_coeff", 1.807, "1", "Eq. 20, p. 192", _R_DP + "coefficient of fR,1k (MPa) in Eq. 20", "C01"),
    ("sfrc.eq20_ratio_coeff", 9.12, "1", "Eq. 20, p. 192", _R_DP + "coefficient of fR,3k / fR,1k in Eq. 20", "C01"),
    ("sfrc.table1.W1.mean", 1.45, "1", "Table 1, p. 191", _R_DP + "mean unit toughness increase up to the peak, W_f1 / W_c1", "C01"),
    ("sfrc.table1.W1.std", 0.52, "1", "Table 1, p. 191", _R_DP + "standard deviation of W_f1 / W_c1", "C01"),
    ("sfrc.table1.W1.min", 0.91, "1", "Table 1, p. 191", _R_DP + "minimum of W_f1 / W_c1", "C01"),
    ("sfrc.table1.W1.max", 3.73, "1", "Table 1, p. 191", _R_DP + "maximum of W_f1 / W_c1", "C01"),
    ("sfrc.table1.W2.mean", 2.83, "1", "Table 1, p. 191", _R_DP + "mean unit toughness increase after the peak up to 3 eps_f1, W_f2 / W_c2", "C01"),
    ("sfrc.table1.W2.std", 1.09, "1", "Table 1, p. 191", _R_DP + "standard deviation of W_f2 / W_c2", "C01"),
    ("sfrc.table1.W2.min", 1.12, "1", "Table 1, p. 191", _R_DP + "minimum of W_f2 / W_c2", "C01"),
    ("sfrc.table1.W2.max", 5.49, "1", "Table 1, p. 191", _R_DP + "maximum of W_f2 / W_c2", "C01"),
    ("sfrc.text.eps_f2_from_W1", 0.0029, "1", "Sec. 3.2, p. 191", _R_DP + "eps_f2 from eps_c2 x 1.45, printed 0.0029 and rounded down to 0.0025", "C01"),
    ("sfrc.text.eps_fu_over_eps_f2", 2.30, "1", "Sec. 3.2, p. 191 (Eq. 19)", _R_DP + "printed ratio eps_fu / eps_f2 from Table 1 means", "C01"),
    ("sfrc.text.eps_fu_for_0029", 0.0067, "1", "Sec. 3.2, p. 191", _R_DP + "eps_fu obtained for eps_f2 = 0.0029", "C01"),
    ("sfrc.text.eps_fu_for_0025", 0.0057, "1", "Sec. 3.2, p. 191", _R_DP + "eps_fu obtained for eps_f2 = 0.0025, rounded to 0.0060 for Annex L", "C01"),
    ("sfrc.text.energy_up_to_peak_increase_pct", 45.0, "1", "Sec. 3.2, p. 191", _R_DP + "average increase of the energy up to the peak against the base concrete, percent", "C01"),
    ("sfrc.text.energy_post_peak_increase_pct", 183.0, "1", "Sec. 3.2, p. 191", _R_DP + "average increase of the post-peak energy up to 3 eps_f1, percent", "C01"),
    ("sfrc.database.compression_tests", 197.0, "1", "Abstract, p. 187", _R_DP + "well-documented SFRC compressive tests in the database (hooked-end fibres only)", "C01"),
    ("sfrc.database.flexural_tests", 484.0, "1", "Abstract, p. 187", _R_DP + "flexural tests in the database", "C01"),
    ("sfrc.table2.ratio_a", 0.5, "1", "Table 2, p. 192", _R_DP + "fR,3k >= 0.5 SC, ductility class a", "C01"),
    ("sfrc.table2.ratio_b", 0.7, "1", "Table 2, p. 192", _R_DP + "fR,3k >= 0.7 SC, class b", "C01"),
    ("sfrc.table2.ratio_c", 0.9, "1", "Table 2, p. 192", _R_DP + "fR,3k >= 0.9 SC, class c", "C01"),
    ("sfrc.table2.ratio_d", 1.1, "1", "Table 2, p. 192", _R_DP + "fR,3k >= 1.1 SC, class d", "C01"),
    ("sfrc.table2.ratio_e", 1.3, "1", "Table 2, p. 192", _R_DP + "fR,3k >= 1.3 SC, class e", "C01"),
    ("example.fcd", 19.8, "MPa", "Fig. 6, p. 194", _R_DP + "design compressive strength of the C35/45 slab in the composite example", "C01"),
    ("example.slab_width", 850.0, "mm", "Fig. 6, p. 194", _R_DP + "concrete flange width of the composite example", "C01"),
    ("example.slab_thickness", 150.0, "mm", "Fig. 6, p. 194", _R_DP + "concrete flange thickness (steel section HEM400, S460)", "C01"),
    ("example.M_full_plastic", 3132.0, "kN*m", "Fig. 6, p. 194", _R_DP + "full-plastic resistance of the composite section", "C01"),
    ("example.M_simple_en1994_2005", 2662.0, "kN*m", "Fig. 6, p. 194", _R_DP + "simplified method EN 1994-1-1 (2005), reference for the percentages", "C01"),
    ("example.M_simple_pren1994_2021", 2818.0, "kN*m", "Fig. 6, p. 194", _R_DP + "simplified method prEN 1994-1-1 (2021), plain concrete", "C01"),
    ("example.M_advanced_plain", 2864.0, "kN*m", "Fig. 6, p. 194", _R_DP + "advanced method prEN 1994-1-1 (2021), plain C35/45 slab", "C01"),
    ("example.M_advanced_sfrc", 3071.0, "kN*m", "Fig. 6, p. 194", _R_DP + "advanced method, SFRC C35/45 4.0b slab", "C01"),
    ("example.gain_simple_pct", 5.9, "1", "Fig. 6, p. 194", _R_DP + "simplified prEN method against EN 1994-1-1 (2005), percent", "C01"),
    ("example.gain_advanced_plain_pct", 7.6, "1", "Fig. 6, p. 194", _R_DP + "advanced method, plain slab, against EN 1994-1-1 (2005), percent", "C01"),
    ("example.gain_advanced_sfrc_pct", 15.4, "1", "Fig. 6, p. 194 and Conclusions p. 196", _R_DP + "advanced method, SFRC slab, against EN 1994-1-1 (2005), percent (abstract: 15 percent)", "C01"),
    ("example.fig7_plain_ratio_pct", 91.8, "1", "Fig. 7, p. 195", _R_DP + "moment over full-plastic moment at the end of the plain-concrete curve, percent", "C01"),
    ("example.fig7_sfrc_ratio_pct", 98.1, "1", "Fig. 7, p. 195", _R_DP + "moment over full-plastic moment at the end of the SFRC curve, percent", "C01"),
    ("example.ductility_gain_pct", 100.0, "1", "Abstract, p. 187", _R_DP + "ductility gain of the SFRC section stated in the abstract, percent (text: more than doubled)", "C01"),
):
    _add(_r + _n, _v, _u, _L87, _loc, _m, _c)
# derived checks (arithmetic on printed numbers; repeated in the tests)
_add(_r + "derived.eps_fu_over_eps_f2_from_table1", 2.0 / 3.0 * 2.83 / 1.45 + 1.0, "1", _L87, "Eq. 19 with Table 1 means", _R_DV + "2/3 x 2.83 / 1.45 + 1 = 2.301, equals the printed 2.30", "C01")
_add(_r + "derived.eps_f2_from_W1", 0.0020 * 1.45, "1", _L87, "Eq. 16 with Table 1 mean", _R_DV + "eps_c2 x 1.45 = 0.0029 as printed", "C01")
_add(_r + "derived.k_plain_C30", 1.05 * (0.7 * 38.0 ** (1.0 / 3.0) / 1000.0) * (9500.0 * 38.0 ** (1.0 / 3.0)) / 38.0, "1", _L87, "Eq. 4 with en2023.eps_c1 and en2023.kE_default, fck 30 (fcm 38)", _R_DV + "plain-concrete Sargin k for C30 with kE 9500 (the draft gives no Ecm formula in this paper)", "C01")
# documented inconsistency (both numbers kept; computation in the tests)
_add(_r + "discrepancy.table3_fcm_class_a_SC45_printed", 37.0, "MPa", _L87, "Table 3, p. 192 against Eqs. 20 and 21", _R_DX + "printed fcm 37 MPa for class a, SC 4.5; Eq. 21 with fR,1k 4.5 and fR,3k 0.5 x 4.5 gives 38.6 (neighbours 36 and 40 fit Eq. 21 within 1 MPa)", "C01")

# ------------------------------------------------------------------ Kaveh and Zakian 2014 (L052), read in full 2026-12-05
# KSCE J. Civ. Eng. 18(7):2181-2190, doi:10.1007/s12205-014-0640-x. All 10 pages; pp. 2184-2189 and the Fig. 11 page viewed as images.
# The earlier upload 0001.KSCE12-640re.pdf is the online-first version of the same paper (pages 1-10, same numbers; Table 1 headings
# print P0 without phi). Ledger: engineering/agent_edits/20261205_L052_kaveh_zakian_2014.md. CONTEXT ONLY: cost optimisation of an
# ACI/ASCE 7 dual system with linear (equivalent static) analysis; no nonlinear-model value. REFERENCE_ONLY.
_KZ = "L052"
for _n, _v, _u, _loc, _m in (
    ("css.iterations", 200.0, "1", "Sec. 2.1 Rule 9, p. 2182", "constant number of CSS iterations (termination criterion)"),
    ("penalty.kappa1", 1.0, "1", "eq. 7, p. 2185", "f_penalty = (1 + kappa1 nu)^kappa2, nu = sum of max(0, g_i)"),
    ("penalty.kappa2", 2.0, "1", "eq. 7, p. 2185", "exponent of the penalty"),
    ("constraints.total", 16.0, "1", "Sec. 4.1 and 4.3.1, pp. 2185-2187", "seven ordinary and nine seismic constraints g1-g16"),
    ("column.rho_min", 0.01, "1", "Sec. 3.1, p. 2183", "column reinforcement ratio lower limit"),
    ("column.rho_max", 0.06, "1", "Sec. 3.1, p. 2183", "column reinforcement ratio upper limit"),
    ("column.cover", 40.0, "mm", "Sec. 3.1, p. 2183", "column concrete cover"),
    ("column.bar_d", 25.0, "mm", "Sec. 3.1, p. 2183", "column bar diameter"),
    ("column.width_min", 300.0, "mm", "Sec. 3.1", "column width domain 300-1200 mm, 50 mm steps"),
    ("column.width_max", 1200.0, "mm", "Sec. 3.1", "column width upper bound"),
    ("column.depth_min", 300.0, "mm", "Sec. 3.1", "column depth domain 300-1400 mm, aspect ratio 1-2"),
    ("column.depth_max", 1400.0, "mm", "Sec. 3.1", "column depth upper bound"),
    ("column.step", 50.0, "mm", "Sec. 3.1", "column dimension interval"),
    ("column.database_size", 432.0, "1", "Sec. 3.1 and Table 1", "column sections generated"),
    ("beam.cover", 40.0, "mm", "Sec. 3.2, p. 2183", "beam concrete cover"),
    ("beam.bar_d", 22.0, "mm", "Sec. 3.2", "beam bar diameter"),
    ("beam.mid_compression_bars", 2.0, "1", "Sec. 3.2", "constant number of compression bars at mid-span"),
    ("beam.width_min", 300.0, "mm", "Sec. 3.2", "beam width domain 300-450 mm, 50 mm steps"),
    ("beam.width_max", 450.0, "mm", "Sec. 3.2", "beam width upper bound"),
    ("beam.depth_min", 450.0, "mm", "Sec. 3.2", "beam depth domain 450-900 mm, aspect ratio 1.5-2.5"),
    ("beam.depth_max", 900.0, "mm", "Sec. 3.2", "beam depth upper bound"),
    ("beam.database_size", 1092.0, "1", "Sec. 3.2 and Table 2", "beam sections generated"),
    ("beam.cutoff_alpha", 0.3, "1", "eq. 2, p. 2184", "end-reinforcement length alpha L with alpha = 0.3 (Wight and MacGregor)"),
    ("wall.length", 6.0, "m", "Sec. 3.3, p. 2183", "wall length lw = hw + 2 tf"),
    ("wall.tw_min", 200.0, "mm", "Sec. 3.3", "web thickness range 200-400 mm"),
    ("wall.tw_max", 400.0, "mm", "Sec. 3.3", "web thickness upper bound"),
    ("wall.tf_min", 600.0, "mm", "Sec. 3.3, p. 2184", "flange (boundary element) length range 600-1000 mm"),
    ("wall.tf_max", 1000.0, "mm", "Sec. 3.3", "flange length upper bound"),
    ("wall.bf_min", 200.0, "mm", "Sec. 3.3", "flange width range 200-1000 mm"),
    ("wall.bf_max", 1000.0, "mm", "Sec. 3.3", "flange width upper bound"),
    ("wall.ssh_min", 300.0, "mm", "Sec. 3.3", "web shear-bar spacing range 300-450 mm (ACI 318-11)"),
    ("wall.ssh_max", 450.0, "mm", "Sec. 3.3", "web shear-bar spacing upper bound"),
    ("wall.ssh_step", 50.0, "mm", "Sec. 3.3", "spacing interval"),
    ("wall.dim_step", 100.0, "mm", "Sec. 3.3", "wall dimension interval"),
    ("wall.web_bar_d", 16.0, "mm", "Sec. 3.3", "web shear-bar diameter (vertical = horizontal)"),
    ("wall.be_bar_d", 30.0, "mm", "Sec. 3.3", "boundary-element bar diameter"),
    ("wall.cover", 60.0, "mm", "Sec. 3.3", "wall concrete cover"),
    ("wall.Asf_min_ratio", 0.01, "1", "Sec. 3.3", "Asf,min = 0.01 tf bf per flange"),
    ("wall.Asf_max_ratio", 0.04, "1", "Sec. 3.3", "Asf,max = 0.04 tf bf per flange"),
    ("wall.database_size", 1848.0, "1", "Sec. 3.3 and Table 3", "wall sections generated"),
    ("cost.concrete", 60.0, "USD/m3", "Sec. 4.1, p. 2184", "unit cost of concrete UCc"),
    ("cost.steel", 0.9, "USD/kg", "Sec. 4.1", "unit cost of steel UCs"),
    ("cost.formwork", 18.0, "USD/m2", "Sec. 4.1", "unit cost of formwork UCf, same for all members"),
    ("steel.density", 7850.0, "kg/m3", "Sec. 4.1", "steel density gamma_s (printed with the unit $/m3, see discrepancy)"),
    ("phi.tension", 0.90, "1", "text after eq. 17, p. 2185", "strength reduction factor phi_t (ACI)"),
    ("phi.compression", 0.65, "1", "text after eq. 17", "strength reduction factor phi_c (ACI)"),
    ("eq17.concrete_factor", 0.85, "1", "eq. 17, p. 2185", "Cua = phi_c [0.85 f'c (Ag - As) + As fy]"),
    ("scwb.factor", 1.2, "1", "eq. 20, p. 2186", "sum Mnc / (1.2 sum Mnb) - 1 >= 0"),
    ("beam.positive_over_negative", 0.5, "1", "eq. 13, p. 2185", "rho'/(0.5 rho) - 1 >= 0 (positive moment strength at least half the negative)"),
    ("frame.lateral_share", 0.25, "1", "eq. 22, p. 2186", "frame component (wall removed) checked for 25 percent of the seismic load (FEMA-451)"),
    ("example.stories", 20.0, "1", "Sec. 5, Fig. 6", "storeys of the dual-system example"),
    ("example.column_groups", 4.0, "1", "Sec. 5, p. 2188", "column groups"),
    ("example.beam_groups", 5.0, "1", "Sec. 5", "beam groups"),
    ("example.design_variables", 10.0, "1", "Sec. 5", "4 column + 5 beam groups + 1 wall"),
    ("example.dead_load", 16.5, "kN/m_line", "Sec. 5, p. 2188", "beam dead load"),
    ("example.live_load", 7.2, "kN/m_line", "Sec. 5", "beam live load"),
    ("example.fc", 23.5, "MPa", "Sec. 5", "concrete compressive strength"),
    ("example.fy", 392.0, "MPa", "Sec. 5", "steel yield strength (printed 'fc = 392 MPa' for steel; Table 1 reproduces with fy = 392)"),
    ("example.drift_allowable", 0.0045, "1", "Sec. 5", "allowable drift ratio, 'according to ASCE 7-10' as printed"),
    ("example.lc1.D", 1.2, "1", "Sec. 5", "U = 1.2D + 1.6L"), ("example.lc1.L", 1.6, "1", "Sec. 5", "live factor, case 1"),
    ("example.lc23.D", 1.2, "1", "Sec. 5", "U = 1.2D + 1.0L +- 1.4E"), ("example.lc23.L", 1.0, "1", "Sec. 5", "live factor, cases 2-3"),
    ("example.lc23.E", 1.4, "1", "Sec. 5", "seismic factor, cases 2-5 as printed"),
    ("example.lc45.D", 0.9, "1", "Sec. 5", "U = 0.9D +- 1.4E"),
    ("example.seismic_top_load", 29.4, "kN", "Fig. 6, p. 2187", "lateral load at roof (Fig. 6 annotation; 1.5 kN at level 1)"),
    ("example.seismic_first_load", 1.5, "kN", "Fig. 6", "lateral load at the first level"),
    ("result.cost", 116012.35, "USD", "Table 4, p. 2188", "optimal cost"),
    ("result.violation_sum", 0.0018, "1", "Table 4", "sum of violated constraint values (beam stress constraint)"),
    ("result.hours", 10.0, "1", "Table 4", "computational time, hours"),
    ("result.wall.section", 1580.0, "1", "Table 4", "wall section number"),
    ("result.wall.tw", 400.0, "mm", "Table 4", "optimal wall web thickness"),
    ("result.wall.tf", 900.0, "mm", "Table 4", "optimal flange length"),
    ("result.wall.bf", 800.0, "mm", "Table 4", "optimal flange width"),
    ("result.wall.Nrl", 14.0, "1", "Table 4", "boundary element bar count N_rl (phi 30)"),
    ("result.wall.Nud", 16.0, "1", "Table 4", "boundary element bar count N_ud"),
    ("result.wall.Ssh", 400.0, "mm", "Table 4", "web shear-bar spacing (phi 16)"),
    ("result.max_drift_fig11", 0.0017, "1", "Fig. 11, p. 2190", "DIGITIZED (about +-0.0001): peak storey drift ratio near storeys 9-11, far below 0.0045"),
):
    _add("kaveh2014." + _n, _v, _u, _KZ, _loc, ("" if _m.startswith("DIGITIZED") else "DIRECT_PUBLISHED: ") + _m, "dual-system context")
for _cg, _st, _sec, _w, _d, _nb in (("Cg1", "1-5", 427, 1150, 1350, 32), ("Cg2", "6-10", 384, 950, 1200, 26), ("Cg3", "11-15", 321, 800, 1150, 20), ("Cg4", "16-20", 263, 700, 1100, 16)):
    for _k, _v, _u in (("section", _sec, "1"), ("width", _w, "mm"), ("depth", _d, "mm"), ("bars_d25", _nb, "1")):
        _add(f"kaveh2014.result.{_cg}.{_k}", float(_v), _u, _KZ, "Table 4, p. 2188", f"DIRECT_PUBLISHED: optimal column group {_cg} (storeys {_st}) {_k}", "dual-system context")
for _bg, _st, _sec, _w, _d, _ct, _cc, _et, _ec in (("Bg1", "1-4", 601, 400, 700, 6, 2, 6, 3), ("Bg2", "5-8", 485, 400, 600, 8, 2, 5, 4), ("Bg3", "9-12", 207, 300, 600, 6, 2, 5, 3),
                                                   ("Bg4", "13-16", 460, 350, 650, 7, 2, 6, 3), ("Bg5", "17-20", 1036, 450, 900, 8, 2, 5, 4)):
    for _k, _v, _u in (("section", _sec, "1"), ("width", _w, "mm"), ("depth", _d, "mm"), ("center_tension", _ct, "1"), ("center_compression", _cc, "1"),
                       ("end_tension", _et, "1"), ("end_compression", _ec, "1")):
        _add(f"kaveh2014.result.{_bg}.{_k}", float(_v), _u, _KZ, "Table 4, p. 2188", f"DIRECT_PUBLISHED: optimal beam group {_bg} (storeys {_st}) {_k} (bars phi 22)", "dual-system context")
# Table 1 printed rows (p. 2183): width, depth, bars phi 25, phiP0, phiP0(max), phiP0' in kN; phiPnb and the moment columns are not registered
KAVEH2014_TABLE1 = {1: (300, 300, 4, 1643.3, 1314.7, 692.7), 2: (300, 300, 6, 1880.7, 1504.6, 1039.1), 3: (300, 350, 4, 1838.1, 1470.5, 692.7),
                    4: (300, 350, 6, 2075.5, 1660.4, 1039.1), 429: (1200, 1300, 32, 24053.1, 19242.5, 5541.8), 430: (1200, 1300, 34, 24290.5, 19432.4, 5888.1),
                    431: (1200, 1350, 34, 25069.5, 20055.6, 5888.1), 432: (1200, 1400, 34, 25848.5, 20678.8, 5888.1)}
for _no, (_w, _d, _nb, _p0, _p0m, _p0t) in KAVEH2014_TABLE1.items():
    for _k, _v, _u in (("width", _w, "mm"), ("depth", _d, "mm"), ("bars_d25", _nb, "1"), ("phiP0", _p0, "kN"), ("phiP0_max", _p0m, "kN"), ("phiP0_tension", _p0t, "kN")):
        _add(f"kaveh2014.table1.c{_no}.{_k}", float(_v), _u, _KZ, "Table 1, p. 2183", f"DIRECT_PUBLISHED: column database row {_no}, {_k}", "dual-system context")
_add("kaveh2014.derived.phiP0_max_over_phiP0", 0.8, "1", _KZ, "Table 1, eight printed rows",
     "DERIVED_FROM_PUBLISHED: phiP0(max)/phiP0 = 0.80 reproduces every printed row to 0.1 kN (factor not printed in the paper)", "dual-system context")
for _n, _v, _u, _loc, _m in (
    ("steel_fy_label", 392.0, "MPa", "Sec. 5, p. 2188", "steel strength printed as 'fc = 392 MPa'; it is fy (Table 1 phiP0 and phiP0' reproduce with fy = 392, f'c = 23.5)"),
    ("steel_density_unit", 7850.0, "kg/m3", "Sec. 4.1, p. 2184", "steel density printed '7850$/m3'; the unit is kg/m3"),
    ("eq8_capacity_point", 1.0, "1", "eq. 8, p. 2185", "LOCATOR ONLY (flag): OA = La printed as sqrt((phi Pu)^2 + (phi Mu)^2), demand symbols; read literally g1 = 1/phi - 1 for every load. A is the interaction-curve point on OB; the code takes its coordinates as input"),
    ("eq4_beam_sum_indices", 1.0, "1", "eq. 4, p. 2184", "LOCATOR ONLY (flag): the beam formwork sum is printed over ncg and nc(i) (column groups); eq. 2 sums beams over nbg and nb(i)"),
    ("flowchart_figure_number", 5.0, "1", "Sec. 4.3.1, p. 2186", "LOCATOR ONLY (figure number): text cites the flowchart as Fig. 6; it is Fig. 5 (Fig. 6 is the 20-storey geometry)"),
    ("table3_heading_Nrl_twice", 1.0, "1", "Table 3, p. 2184", "LOCATOR ONLY (flag): both bar-count columns are headed N_rl; the second is N_ud (Fig. 2, Table 4)"),
    ("alpha_wording", 0.3, "1", "text after eq. 2, p. 2184", "alpha described as '0.3 times of the considered beam span length' while eq. 2 multiplies alpha by L; alpha = 0.3 used"),
):
    _add("kaveh2014.discrepancy." + _n, _v, _u, _KZ, _loc, "DOCUMENTED_DISCREPANCY: " + _m, "dual-system context")

# ------------------------------------------------------------------ Inam and Dindar 2025 (L050), Buildings 15(19) 3563, doi:10.3390/buildings15193563
# 2D ETABS NLTHA of 24- and 48-storey RC frames with a BRB or RC-wall core and BRB outriggers at 0.33H / 0.66H / 1.0H (single and dual),
# five mainshock-aftershock sequences matched to a TBSC-2018 DBE spectrum, MIDR and Park-Ang SDI/GDI. All 39 PDF pages read as text and
# viewed as page images (ledger engineering/agent_edits/20261205_L050_inam_dindar_2025.md). COMPARISON/CONTEXT ONLY: the outriggers are
# BRB links, not fluid viscous dampers; nothing here validates a damper, the thesis BRB card or the thesis building. Percentages stored as
# printed (unit "1", key suffix _pct). Provenance: DIRECT_PUBLISHED, DERIVED_FROM_PUBLISHED, DOCUMENTED_DISCREPANCY.
_IN = "L050"
_INP = "DIRECT_PUBLISHED: "
_INR = "outrigger-location comparison (context, not damper validation)"
_k = "inam2025."
_IN_ARCH = ("24_BRB", "48_BRB", "24_SW", "48_SW")
_IN_CFG = ("none", "0_33H", "0_66H", "1H", "0_33H_0_66H", "0_33H_1H", "0_66H_1H")
_IN_SS = ("SS1", "SS2", "SS3", "SS4", "SS5", "avg")
for _n, _v, _u, _loc, _m in (
    ("model.story_height", 4.0, "m", "Sec. 3.1, p. 5", "storey height of all archetypes"),
    ("model.bay_width_plan", 24.0, "m", "Fig. 3, p. 6", "overall frame width dimension printed under both elevations"),
    ("model.sdl", 3.0, "kN/m2", "Sec. 3.1, p. 5", "superimposed dead load (applied to all beams)"),
    ("model.live", 2.4, "kN/m2", "Sec. 3.1, p. 5", "live load (applied to all beams)"),
    ("model.fc", 40.0, "MPa", "Sec. 3.1, p. 5", "concrete compressive strength, all models"),
    ("model.fy_rebar", 500.0, "MPa", "Sec. 3.1, p. 5", "yield strength of longitudinal and transverse reinforcement"),
    ("model.column_rho_pct", 1.0, "1", "Sec. 3.1, p. 5", "column longitudinal reinforcement ratio, percent"),
    ("model.beam_As_each_face", 1256.0, "mm2", "Sec. 3.1, p. 5", "beam top and bottom longitudinal reinforcement area each"),
    ("model.wall_rho_v_pct", 0.25, "1", "Sec. 3.1, p. 5", "RC wall core vertical reinforcement ratio, percent (TBSC-2018)"),
    ("t1.24.column_1_8", 110.0, "cm", "Table 1, p. 7", "24-storey column side, storeys 1-8 (square)"),
    ("t1.24.column_9_16", 90.0, "cm", "Table 1, p. 7", "24-storey column side, storeys 9-16"),
    ("t1.24.column_17_24", 70.0, "cm", "Table 1, p. 7", "24-storey column side, storeys 17-24"),
    ("t1.48.column_1_3", 160.0, "cm", "Table 1, p. 7", "48-storey column side, rows printed '1-3'"),
    ("t1.48.column_4_6", 140.0, "cm", "Table 1, p. 7", "48-storey column side, rows printed '4-6'"),
    ("t1.48.column_7_8", 120.0, "cm", "Table 1, p. 7", "48-storey column side, rows printed '7-8' (see discrepancy table1_48story_column_rows)"),
    ("t1.24.wall_thickness", 50.0, "cm", "Table 1, p. 7", "24-storey RC wall thickness"),
    ("t1.48.wall_thickness", 70.0, "cm", "Table 1, p. 7", "48-storey RC wall thickness"),
    ("t1.beam_width", 30.0, "cm", "Table 1, p. 7", "beam width, both heights"),
    ("t1.beam_depth", 70.0, "cm", "Table 1, p. 7", "beam depth, both heights"),
    ("brb.fy", 235.0, "MPa", "Sec. 3.2, p. 7", "BRB core plate yield strength"),
    ("brb.area_ratio_elastic_to_yield", 3.2, "1", "Sec. 3.2, p. 7", "elastic-segment area / yielding-segment area"),
    ("brb.area_ratio_yield_to_transition", 2.4, "1", "Sec. 3.2, p. 7", "yielding-segment area / transition-segment area, as printed"),
    ("brb.length_fraction.yield", 0.24, "1", "Sec. 3.2, p. 7", "yielding segment / work-point length"),
    ("brb.length_fraction.transition", 0.06, "1", "Sec. 3.2, p. 7", "transition segment / work-point length"),
    ("brb.length_fraction.elastic", 0.7, "1", "Sec. 3.2, p. 7", "elastic segment / work-point length"),
    ("brb.disp_ultimate", 51.45, "mm", "Sec. 3.2, p. 8", "ultimate displacement of all BRB links"),
    ("brb.disp_yield", 4.79, "mm", "Sec. 3.2, p. 8", "yield displacement of all BRB links"),
    ("brb.hardening_factor", 1.3, "1", "Sec. 3.2, p. 8", "ETABS BRB-hardening hysteresis: hardening factor used in the archetypes"),
    ("brb.max_plastic_def_ratio", 7.0, "1", "Sec. 3.2, p. 8", "maximum plastic deformation at full hardening / yield"),
    ("brb.accum_plastic_def_ratio", 7.0, "1", "Sec. 3.2, p. 8", "maximum accumulated plastic deformation at full hardening / yield"),
    ("brb.accum_plastic_proportion", 0.0, "1", "Sec. 3.2, p. 8", "proportion of accumulated plastic deformation"),
    ("brb.target_stiffness_ratio_k", 1.0, "1", "Eq. (1), p. 7", "k = K_BRB / K_FR target used to size the BRB core"),
    ("validation.1G.hardening_factor", 1.31, "1", "Sec. 2, p. 4", "ETABS hardening factor calibrated to specimen 1G (Merritt et al. 2003); its plastic-deformation ratios are only said to 'exceed 7'"),
    ("validation.3G.hardening_factor", 1.38, "1", "Sec. 2, p. 4", "ETABS hardening factor calibrated to specimen 3G (Newell et al. 2006)"),
    ("validation.3G.plastic_def_ratio", 6.5, "1", "Sec. 2, p. 4", "maximum and cumulative plastic deformation ratio, specimen 3G"),
    ("beam_hinge.My", 437.8, "kN*m", "Sec. 3.2, p. 8", "beam yield moment (Mander confined concrete)"),
    ("beam_hinge.Mu", 452.04, "kN*m", "Sec. 3.2, p. 8", "beam ultimate moment"),
    ("beam_hinge.phi_y", 0.00608, "1/m", "Sec. 3.2, p. 8", "beam yield curvature"),
    ("beam_hinge.phi_u", 0.158, "1/m", "Sec. 3.2, p. 8", "beam ultimate curvature"),
    ("beam_hinge.drop_pct", 75.0, "1", "Sec. 3.2, p. 8", "drop percentage of the maximum moment after the peak"),
    ("beam_hinge.length_over_depth", 0.5, "1", "Sec. 3.2, p. 8", "plastic hinge length / section depth (beams and columns)"),
    ("nltha.dt", 0.01, "s", "Sec. 4.1, p. 8", "time step (HHT direct integration)"),
    ("nltha.rest_gap", 20.0, "s", "Sec. 4.1, p. 9", "zero-acceleration gap between mainshock and aftershock"),
    ("nltha.dbe_poe_pct", 10.0, "1", "Sec. 4.2, p. 10", "target spectrum exceedance probability, percent in 50 years"),
    ("park_ang.beta", 0.05, "1", "Eq. (2), p. 21", "strength-deterioration coefficient beta (from ref. 30)"),
    ("park_ang.beta_range_low", 0.03, "1", "Sec. 6.3, p. 34", "lower beta of the qualitative sensitivity statement"),
    ("park_ang.beta_range_high", 0.15, "1", "Sec. 6.3, p. 34", "upper beta of the qualitative sensitivity statement"),
    ("t7.upper.slight", 0.10, "1", "Table 7, p. 22", "DI upper bound of 'slight' (Ang 1988)"),
    ("t7.upper.minor", 0.25, "1", "Table 7, p. 22", "DI upper bound of 'minor'"),
    ("t7.upper.moderate", 0.40, "1", "Table 7, p. 22", "DI upper bound of 'moderate'"),
    ("t7.upper.severe", 1.00, "1", "Table 7, p. 22", "DI upper bound of 'severe' (collapse above)"),
    ("pi.w_misd", 0.5, "1", "Eq. (5), p. 29", "default MISD weight of the performance index"),
    ("pi.w_gdi", 0.5, "1", "Eq. (5), p. 29", "default GDI weight of the performance index"),
    ("pi.24_BRB.0_33H_0_66H.below_baseline_pct", 5.9, "1", "Sec. 5.3, p. 29", "mean PI below the no-outrigger baseline, approximately (best 24-storey BRB layout)"),
    ("pi.24_SW.0_33H_1H.below_baseline_pct", 15.6, "1", "Sec. 5.3, p. 29", "mean PI below the no-outrigger baseline, approximately (best 24-storey RC wall layout)"),
    ("gdi.24_BRB.0_33H_0_66H.reduction_pct", 4.0, "1", "Sec. 6.2, p. 33", "average GDI reduction vs no outrigger, approximately"),
    ("gdi.24_BRB.0_66H_1H.reduction_pct", 3.9, "1", "Sec. 6.2, p. 33", "average GDI reduction vs no outrigger, approximately"),
    ("gdi.24_SW.0_33H.reduction_pct", 22.1, "1", "Sec. 6.2, p. 33", "average GDI reduction vs no outrigger, approximately"),
    ("gdi.24_SW.0_33H_1H.reduction_pct", 21.9, "1", "Sec. 6.2, p. 33", "average GDI reduction vs no outrigger, approximately"),
    ("gdi.48_BRB.0_66H_1H.reduction_pct", -20.9, "1", "Sec. 6.2, p. 33", "average GDI change vs no outrigger (negative = increase)"),
    ("gdi.48_SW.0_33H_0_66H.reduction_pct", 3.3, "1", "Sec. 6.2, p. 33", "average GDI reduction vs no outrigger, approximately"),
    ("gdi.48_SW.1H.reduction_pct", -39.0, "1", "Sec. 6.2, p. 33", "average GDI change vs no outrigger (negative = increase)"),
):
    _add(_k + _n, _v, _u, _IN, _loc, _INP + _m, _INR)
# Table 2 (p. 7): fundamental period T (s)
for _a, _row in zip(_IN_ARCH, ((4.175, 4.032, 4.121, 4.172, 3.978, 4.030, 4.119), (8.861, 8.596, 8.771, 8.854, 8.498, 8.580, 8.765),
                               (3.183, 3.072, 3.112, 3.134, 3.005, 3.025, 3.067), (7.653, 7.295, 7.544, 7.585, 7.196, 7.232, 7.481))):
    for _c, _v in zip(_IN_CFG, _row):
        _add(f"{_k}t2.T1.{_a}.{_c}", _v, "s", _IN, "Table 2, p. 7", _INP + f"fundamental period, M{_a.replace('_', '-')} outrigger layout {_c}", _INR)
# Table 3 (p. 8): frame storey stiffness K_FR, summed BRB yield area (k = 1), link input yield and ultimate force
for _h, _rows in (("24", (("0_1", 203794, 5188, 610, 881), ("2_8", 78265, 1992, 234, 338), ("9_16", 32098, 817, 96, 139), ("17_24", 30285, 771, 91, 131))),
                  ("48", (("0_1", 512648, 13050, 1533, 2215), ("2_16", 183029, 4659, 547, 791), ("17_32", 39388, 1003, 118, 170), ("33_48", 36966, 941, 111, 160)))):
    for _st, _kfr, _asc, _ty, _tu in _rows:
        for _q, _v, _u in (("KFR", _kfr, "kN/m"), ("Asc", _asc, "mm2"), ("Ty", _ty, "kN"), ("Tu", _tu, "kN")):
            _add(f"{_k}t3.{_h}.{_st}.{_q}", float(_v), _u, _IN, "Table 3, p. 8", _INP + f"{_h}-storey, storeys {_st.replace('_', '-')}: {_q}", _INR)
_add(_k + "derived.KFR_over_Asc", 39.28, "1", _IN, "Table 3, all eight rows",
     "DERIVED_FROM_PUBLISHED: K_FR [kN/m] / A_sc [mm2] = 39.28 in every row (k = 1 sizing, constant not printed)", _INR)
_add(_k + "derived.Ty_over_Asc_fy", 0.5, "1", _IN, "Table 3 with Sec. 3.2 fy 235 MPa",
     "DERIVED_FROM_PUBLISHED: T_y = 0.5 A_sc fy to within 0.6 kN in every row (A_sc is the summed area of the braces of a storey; the 0.5 is not stated)", _INR)
_add(_k + "derived.Tu_over_Ty", 1.444, "1", _IN, "Table 3, all eight rows",
     "DERIVED_FROM_PUBLISHED: T_u / T_y = 1.44 in every row (1.43-1.45 after rounding); the paper does not state how T_u was set (hardening factor printed as 1.3)", _INR)
# Table 4 (p. 10): sequences; record sequence number (RSN), PGA (g), magnitude, D_S5-95 (s), Arias intensity (m/s)
for _ss, _rsn, _pga, _mw, _ds, _ia in (("SS1", 230, 0.44, 6.1, 9.18, 2.245), ("SS1", 240, 0.48, 5.7, 3.67, 0.647), ("SS2", 547, 0.27, 5.8, 8.48, 0.525),
                                       ("SS2", 558, 0.45, 6.2, 6.17, 1.938), ("SS3", 406, 0.52, 5.8, 8.51, 0.543), ("SS3", 418, 0.68, 5.2, 2.84, 0.576),
                                       ("SS4", 691, 0.19, 6.0, 11.44, 0.130), ("SS4", 716, 0.21, 5.3, 3.70, 0.094), ("SS5", 1748, 0.27, 6.1, 14.38, 0.491),
                                       ("SS5", 1752, 0.30, 5.9, 13.44, 0.624)):
    for _q, _v, _u in (("pga", _pga, "g"), ("magnitude", _mw, "1"), ("ds595", _ds, "s"), ("arias", _ia, "m/s")):
        _add(f"{_k}t4.RSN{_rsn}.{_q}", _v, _u, _IN, "Table 4, p. 10", _INP + f"{_ss} record RSN {_rsn} (unscaled record): {_q}", _INR)
# Table 5 (p. 20): MIDR per sequence and average; Table 6 (pp. 20-21): percentage reduction vs no outrigger
_IN_T5 = {
    "24_BRB": ((0.007088, 0.008253, 0.005186, 0.012745, 0.007277, 0.00811), (0.007714, 0.007107, 0.004925, 0.01224, 0.007282, 0.00785),
               (0.007396, 0.007878, 0.005092, 0.010911, 0.006847, 0.00762), (0.007279, 0.008212, 0.0051, 0.013201, 0.007416, 0.00824),
               (0.007479, 0.006831, 0.004798, 0.01032, 0.007158, 0.00732), (0.007413, 0.007081, 0.004872, 0.012095, 0.00707, 0.00771),
               (0.00719, 0.008091, 0.004974, 0.011065, 0.006763, 0.00762)),
    "24_SW": ((0.005804, 0.005367, 0.005995, 0.00811, 0.008936, 0.00684), (0.010539, 0.009958, 0.008636, 0.007948, 0.01064, 0.00954),
              (0.006092, 0.005739, 0.005818, 0.007288, 0.013916, 0.00777), (0.009644, 0.009974, 0.007539, 0.008372, 0.010215, 0.00915),
              (0.005943, 0.005478, 0.005838, 0.005887, 0.008102, 0.00625), (0.005753, 0.005463, 0.005439, 0.005932, 0.008323, 0.00618),
              (0.005868, 0.005313, 0.005224, 0.005956, 0.008352, 0.00614)),
    "48_BRB": ((0.006867, 0.008128, 0.006187, 0.005252, 0.006772, 0.00664), (0.006773, 0.008102, 0.00634, 0.00681, 0.006346, 0.00687),
               (0.00672, 0.008378, 0.006339, 0.006546, 0.006889, 0.00697), (0.006586, 0.007901, 0.006053, 0.005745, 0.006787, 0.00661),
               (0.006764, 0.007847, 0.006109, 0.007197, 0.005973, 0.00678), (0.006381, 0.007989, 0.005853, 0.00649, 0.006161, 0.00657),
               (0.006526, 0.008574, 0.005881, 0.006494, 0.00695, 0.00689)),
    "48_SW": ((0.005021, 0.006711, 0.007524, 0.003863, 0.007296, 0.00608), (0.005024, 0.006112, 0.007744, 0.004378, 0.006409, 0.00593),
              (0.005047, 0.006451, 0.007814, 0.004298, 0.007413, 0.0062), (0.005108, 0.006312, 0.0071, 0.004019, 0.00731, 0.00597),
              (0.005225, 0.006078, 0.007992, 0.003971, 0.006444, 0.00594), (0.005219, 0.005901, 0.007281, 0.003984, 0.007079, 0.00589),
              (0.005076, 0.005877, 0.007084, 0.003934, 0.007136, 0.00582)),
}
_IN_T6 = {
    "24_BRB": ((-8.83, 13.89, 5.03, 3.96, -0.07, 3.16), (-4.35, 4.54, 1.81, 14.39, 5.91, 5.98), (-2.69, 0.50, 1.66, -3.58, -1.91, -1.63),
               (-5.52, 17.23, 7.48, 19.03, 1.64, 9.77), (-4.59, 14.20, 6.05, 5.10, 2.84, 4.98), (-1.44, 1.96, 4.09, 13.18, 7.06, 6.08)),
    "24_SW": ((-81.58, -85.54, -44.05, 2.00, -19.07, -39.49), (-4.96, -6.93, 2.95, 10.14, -55.73, -13.57), (-66.16, -85.84, -25.75, -3.23, -14.31, -33.71),
              (-2.39, -2.07, 2.62, 27.41, 9.33, 8.66), (0.88, -1.79, 9.27, 26.86, 6.86, 9.65), (-1.10, 1.01, 12.86, 26.56, 6.54, 10.23)),
    "48_BRB": ((1.37, 0.32, -2.47, -29.66, 6.29, -3.51), (2.14, -3.08, -2.46, -24.64, -1.73, -5.02), (4.09, 2.79, 2.17, -9.39, -0.22, 0.40),
               (1.50, 3.46, 1.26, -37.03, 11.80, -2.06), (7.08, 1.71, 5.40, -23.57, 9.02, 1.00), (4.97, -5.49, 4.95, -23.65, -2.63, -3.67)),
    "48_SW": ((-0.06, 8.93, -2.92, -13.33, 12.16, 2.46), (26.50, 3.87, -3.85, -11.26, -1.60, -2.00), (25.62, 5.95, 5.64, -4.04, -0.19, 1.86),
              (23.91, 9.43, -6.22, -2.80, 11.68, 2.32), (24.00, 12.07, 3.23, -3.13, 2.97, 3.13), (26.08, 12.43, 5.85, -1.84, 2.19, 4.30)),
}
for _a in _IN_ARCH:
    for _c, _row in zip(_IN_CFG, _IN_T5[_a]):
        for _s, _v in zip(_IN_SS, _row):
            _add(f"{_k}t5.midr.{_a}.{_c}.{_s}", _v, "1", _IN, "Table 5, p. 20", _INP + f"maximum inter-storey drift ratio, M{_a.replace('_', '-')} {_c}, {_s}", _INR)
    for _c, _row in zip(_IN_CFG, ((0.0,) * 6,) + _IN_T6[_a]):
        for _s, _v in zip(_IN_SS, _row):
            _add(f"{_k}t6.red_pct.{_a}.{_c}.{_s}", _v, "1", _IN, "Table 6, pp. 20-21",
                 _INP + f"percent reduction of peak MIDR vs no outrigger, M{_a.replace('_', '-')} {_c}, {_s}", _INR)
# Table 8 (p. 32): ASCE 7 approximate period benchmark
for _a, _h, _sys, _ct, _ta, _ratios in (("24_BRB", 96, "braced/dual", 0.0731, 2.242, (1.86, 1.80, 1.84, 1.86, 1.77, 1.80, 1.84)),
                                        ("24_SW", 96, "shear wall", 0.0488, 1.497, (2.13, 2.05, 2.08, 2.09, 2.01, 2.02, 2.05)),
                                        ("48_BRB", 192, "braced/dual", 0.0731, 3.770, (2.35, 2.28, 2.33, 2.35, 2.25, 2.28, 2.32)),
                                        ("48_SW", 192, "shear wall", 0.0488, 2.517, (3.04, 2.90, 3.00, 3.01, 2.86, 2.87, 2.97))):
    for _q, _v, _u in (("h", _h, "m"), ("Ct", _ct, "1"), ("x", 0.75, "1"), ("Ta", _ta, "s")):
        _add(f"{_k}t8.{_a}.{_q}", float(_v), _u, _IN, "Table 8, p. 32", _INP + f"{_a} ({_sys}) {_q} of Ta = Ct h^x", _INR)
    for _c, _v in zip(_IN_CFG, _ratios):
        _add(f"{_k}t8.T1_over_Ta.{_a}.{_c}", _v, "1", _IN, "Table 8, p. 32", _INP + f"T1/Ta, {_a} {_c}", _INR)
# Table A1 (pp. 34-36): mode-1 period and mass participation only (modes 2-5 read, not registered)
for _a, _rows in (("24_BRB", ((4.175, 70.88), (4.032, 70.33), (4.122, 71.57), (4.173, 70.92), (3.978, 71.09), (4.03, 70.37), (4.12, 71.60))),
                  ("24_SW", ((2.683, 63.85), (2.621, 63.59), (2.638, 64.11), (2.6, 64.55), (2.577, 63.85), (2.585, 63.90), (2.603, 64.41))),
                  ("48_BRB", ((8.861, 66.07), (8.587, 65.53), (8.772, 66.55), (8.854, 66.11), (8.498, 66.03), (8.58, 65.57), (8.765, 66.58))),
                  ("48_SW", ((7.653, 64.71), (7.296, 64.10), (7.544, 65.01), (7.586, 64.98), (7.196, 64.41), (7.233, 64.39), (7.482, 65.27)))):
    for _c, (_t, _mx) in zip(_IN_CFG, _rows):
        _add(f"{_k}ta1.T1.{_a}.{_c}", _t, "s", _IN, "Table A1, pp. 34-36", _INP + f"mode-1 period, {_a} {_c}", _INR)
        _add(f"{_k}ta1.Mx1_pct.{_a}.{_c}", _mx, "1", _IN, "Table A1, pp. 34-36", _INP + f"mode-1 mass participation percent, {_a} {_c}", _INR)
for _n, _v, _u, _loc, _m in (
    ("table_a1_24sw_periods", 3.183, "s", "Table A1 p. 35 vs Table 2 p. 7 and Table 8 p. 32",
     "Table A1 prints 24F-SW mode-1 periods 2.577-2.683 s for all seven layouts; Tables 2 and 8 print 3.005-3.183 s (value = Table 2 no-outrigger T1; A1 prints 2.683). Not resolved"),
    ("table_a1_minor_period_rounding", 0.009, "s", "Table A1 vs Table 2",
     "other archetypes differ by 0.001 s (e.g. 24F-BRB 0.66H 4.122 vs 4.121) except 48F-BRB 0.33H 8.587 vs 8.596 (value = largest difference, s)"),
    ("text_24brb_ranking_vs_table6", 9.77, "1", "p. 18 text vs Table 6 p. 20",
     "text: in 24-storey BRB-core models the 0.66H+1.0H double and 0.66H single layouts gave the highest average reductions; Table 6 average is highest for 0.33H+0.66H (9.77 percent, the value)"),
    ("text_m48sw1_least_drift_vs_table5", 0.00608, "1", "p. 15 text vs Table 5 p. 20",
     "text: M48-SW-1 (no outrigger) has the least drift of the M48-SW series; Table 5 average 0.00608 (the value) is the second-largest of the seven M48-SW averages (0.66H is 0.0062), i.e. 6th of 7 by least drift, not 1st"),
    ("table6_48sw_ss1_column", 26.5, "1", "Table 6 p. 21 vs Table 5 p. 20",
     "48-storey RC wall core, SS-1: Table 6 prints 26.50, 25.62, 23.91, 24.00, 26.08 percent for 0.66H, 1H, 0.33H+0.66H, 0.33H+1H, 0.66H+1H; Table 5 MIDR gives -0.52, -1.73, -4.06, -3.94, -1.10 (value = first printed cell). All other 115 per-sequence cells reproduce to 0.01"),
    ("table1_48story_column_rows", 8.0, "1", "Table 1, p. 7",
     "48-storey column rows are printed for storeys 1-3, 4-6 and 7-8 only (value = last storey listed); sizes above storey 8 are not given"),
    ("gdi_sum_vs_eq4_weighted_mean", 1.0, "1", "p. 21 text vs Eq. (4)",
     "text calls the global index 'the sum of the DI of all stories'; Eq. (4) is the hysteretic-energy-weighted mean of storey indices (1 = one wording inconsistency)"),
    ("citation_slips", 2.0, "1", "Sec. 4.1 p. 8; Sec. 5.1 p. 15",
     "ETABS cited as [1] (reference 1 is Samadi and Jahan); 48-storey BRB-core response cited as Fig. 11b (that panel is the RC wall core, Fig. 11a is BRB) (value = 2 slips)"),
):
    _add(_k + "discrepancy." + _n, _v, _u, _IN, _loc, "DOCUMENTED_DISCREPANCY: " + _m, _INR)

# ------------------------------------------------------------------ Hope, Bhandari and Lallotra 2025 (L051), Asian J. Civ. Eng., doi:10.1007/s42107-025-01607-1
# SAP2000 nonlinear static pushover of 10-, 15- and 20-storey RC frames (5 x 5 bays of 5 m, 3 m storeys, IS 1893 Zone V) with a 300 mm core
# wall and one to three FVD "damped outriggers" (exponential FVD links, 500 kN). All 27 PDF pages read as text and viewed as page images
# (ledger engineering/agent_edits/20261205_L051_hope_bhandari_lallotra_2025.md). Pushover only: the FVD velocity law plays no role in a
# static analysis, so nothing here validates a damper or its parameters; comparison/context only. Several printed percentages do not follow
# from the printed magnitudes (documented below). Percentages stored as printed (unit "1", key suffix pct).
_HO = "L051"
_HOP = "DIRECT_PUBLISHED: "
_HOR = "damped-outrigger pushover comparison (context, not damper validation)"
_k = "hope2025."
for _n, _v, _u, _loc, _m in (
    ("t1.fc", 30.0, "MPa", "Table 1, p. 9", "M30 compressive strength (unit printed 'N/mm3'; text p. 8: 30 MPa)"),
    ("t1.nu_concrete", 0.2, "1", "Table 1, p. 9", "concrete Poisson ratio"),
    ("t1.Ec", 27386.0, "MPa", "Table 1, p. 9", "concrete modulus as tabulated (text p. 8 prints 28,386 MPa)"),
    ("t1.fy", 415.0, "MPa", "Table 1, p. 9", "Fe 415 'ultimate yield strength' (unit printed 'N/mm3')"),
    ("t1.nu_steel", 0.3, "1", "Table 1, p. 9", "steel Poisson ratio"),
    ("text.Es", 200.0, "GPa", "p. 8 text", "steel modulus as stated in the text (Table 1 prints '200 MPa')"),
    ("t1.column_b", 1200.0, "mm", "Table 1, p. 9", "column section 1200 x 950 mm, first dimension"),
    ("t1.column_h", 950.0, "mm", "Table 1, p. 9", "column section, second dimension"),
    ("t1.beam_b", 600.0, "mm", "Table 1, p. 9", "beam 600 x 600 mm as tabulated (text p. 8: 600 x 400 mm)"),
    ("t1.beam_h", 600.0, "mm", "Table 1, p. 9", "beam second dimension as tabulated"),
    ("t1.slab_thickness", 150.0, "mm", "Table 1, p. 9", "slab thickness"),
    ("t1.core_wall_thickness", 300.0, "mm", "Table 1, p. 9", "core shear wall thickness"),
    ("t1.dl_beam_floor", 12.0, "kN/m_line", "Table 1, p. 9", "masonry dead load on floor beams"),
    ("t1.dl_beam_roof_peripheral", 6.0, "kN/m_line", "Table 1, p. 9", "dead load on roof peripheral beams"),
    ("t1.dl_slab", 2.5, "kN/m2", "Table 1, p. 9", "slab dead load"),
    ("t1.ll_slab", 3.0, "kN/m2", "Table 1, p. 9", "slab live load"),
    ("model.n_bays", 5.0, "1", "p. 8 text, Fig. 5", "bays in each plan direction"),
    ("model.bay_spacing", 5.0, "m", "p. 8 text, Fig. 5", "bay spacing"),
    ("model.storey_height", 3.0, "m", "p. 8 text", "floor-to-floor height"),
    ("model.stiffness_modifier_column", 0.7, "1", "p. 8 text", "column stiffness modifier (IS 1893)"),
    ("model.stiffness_modifier_beam", 0.35, "1", "p. 8 text", "beam stiffness modifier (IS 1893)"),
    ("model.zone_factor", 0.36, "1", "p. 8 text", "IS 1893 Zone V acceleration coefficient"),
    ("model.importance_factor", 1.0, "1", "p. 8 text", "importance factor"),
    ("model.response_reduction", 5.0, "1", "p. 8 text", "response reduction factor"),
    ("model.damping_pct", 5.0, "1", "p. 8 text", "damping ratio, percent"),
    ("model.masonry_thickness", 230.0, "mm", "p. 8 text", "masonry infill thickness on beams"),
    ("model.masonry_unit_weight", 20.0, "kN/m3", "p. 8 text", "masonry unit weight"),
    ("model.concrete_unit_weight", 25.0, "kN/m3", "p. 8 text", "concrete unit weight"),
    ("model.hinge_location_fraction", 0.05, "1", "p. 8 text", "plastic hinges at 5 percent of member length from each end"),
    ("model.pushover_target_disp", 1200.0, "mm", "p. 11 text", "pushover target displacement"),
    ("eq8.zeta0", 0.05, "1", "Eq. (8), p. 7", "inherent damping ratio in Ceq = 2 zeta0 omega_j"),
    ("t2.depth", 250.0, "mm", "Table 2, p. 9", "outrigger brace section total height"),
    ("t2.flange_width", 125.0, "mm", "Table 2, p. 9", "flange width (printed 'top flange height')"),
    ("t2.flange_thickness", 12.5, "mm", "Table 2, p. 9", "flange thickness, top and bottom"),
    ("t2.web_thickness", 6.9, "mm", "Table 2, p. 9", "web thickness"),
    ("t3.effective_stiffness", 2204.0, "kN/m", "Table 3, p. 9", "FVD link effective stiffness"),
    ("t3.effective_damping_pct", 5.0, "1", "Table 3, p. 9", "FVD link effective damping, percent"),
    ("t3.initial_stiffness", 98831.0, "kN/m", "Table 3, p. 9", "FVD link initial (Maxwell) stiffness"),
    ("t3.damping_coefficient_as_printed", 9841.48, "1", "Table 3, p. 9", "damping coefficient printed '9841.48 Ns/m' with alpha 0.3; stored unconverted (see discrepancy damping_coefficient_unit)"),
    ("t3.damping_exponent", 0.3, "1", "Table 3, p. 9", "damping exponent alpha in F = C V^alpha"),
    ("t3.damping_force", 500.0, "kN", "Table 3, p. 9", "damper force"),
    ("t3.damper_mass", 98.0, "kg", "Table 3, p. 9", "damper weight (printed 98 kg)"),
    ("capacity.10.BF.V", 31000.0, "kN", "p. 13 text (Fig. 12a)", "10-storey bare frame base shear capacity, kN"),
    ("capacity.10.BF.disp", 610.0, "mm", "p. 13 text", "10-storey bare frame displacement capacity, mm"),
    ("capacity.10.1DO.V", 40000.0, "kN", "p. 13 text", "10-storey core wall + single damped outrigger base shear, kN"),
    ("capacity.10.1DO.V_pct", 29.0, "1", "p. 13 text", "increase over bare frame, percent"),
    ("capacity.10.1DO.disp", 340.0, "mm", "p. 13 text", "10-storey core wall + single damped outrigger displacement, mm"),
    ("capacity.10.1DO.disp_pct", 44.0, "1", "p. 13 text", "reduction vs bare frame, percent"),
    ("capacity.15.BF.V", 25000.0, "kN", "p. 13 text (Fig. 12b)", "15-storey bare frame base shear, kN"),
    ("capacity.15.BF.disp", 370.0, "mm", "p. 13 text", "15-storey bare frame displacement, mm"),
    ("capacity.15.1DO.V", 33000.0, "kN", "p. 13 text", "15-storey core wall + single damped outrigger base shear, kN"),
    ("capacity.15.1DO.V_pct", 32.0, "1", "p. 13 text", "increase over bare frame, percent"),
    ("capacity.15.1DO.disp", 500.0, "mm", "p. 13 text", "15-storey core wall + single damped outrigger displacement, mm"),
    ("capacity.15.1DO.disp_pct", 35.0, "1", "p. 13 text", "increase vs bare frame, percent"),
):
    _add(_k + _n, _v, _u, _HO, _loc, _HOP + _m, _HOR)
_HO_M = ("BF", "CW", "1DO", "2DO", "3DO")
# Table 5 (p. 14) base shear (kN) and printed percentage increase; Table 6 (p. 15) IDR (%) and printed decrease;
# Table 7 (p. 18) storey displacement (mm) and printed decrease; Table 8 (p. 20) performance-point displacement (mm) and printed decrease
for _tab, _q, _u, _loc, _data in (
    ("t5", "V", "kN", "Table 5, p. 14", {
        ("perf", "10"): ((16964.387, None), (17585.301, 1.4), (20780.332, 25.6), (23192.29, 58.3), (26101.395, 81.7)),
        ("perf", "15"): ((15522.076, None), (16654.097, 7.3), (22878.127, 47.4), (26400.839, 70.1), (30115.373, 94.0)),
        ("perf", "20"): ((20581.933, None), (20867.838, 3.7), (25840.571, 22.5), (32587.113, 36.7), (37364.529, 53.9)),
        ("collapse", "10"): ((34645.19, None), (38894.89, 11.5), (42288.79, 19.9), (46807.37, 29.8), (57029.81, 48.8)),
        ("collapse", "15"): ((16834.02, None), (18145.1, 7.5), (32182.7, 62.6), (35265.04, 70.8), (38764.11, 78.8)),
        ("collapse", "20"): ((18849.72, None), (18308.8, 3.0), (27782.74, 38.0), (28815.98, 41.8), (34110.75, 57.6))}),
    ("t6", "idr_pct", "1", "Table 6, p. 15", {
        ("perf", "10"): ((0.849, None), (0.499, 41.3), (0.467, 45.1), (0.459, 45.8), (0.387, 54.4)),
        ("perf", "15"): ((1.062, None), (0.556, 47.7), (0.549, 48.2), (0.542, 49.0), (0.466, 56.0)),
        ("perf", "20"): ((1.173, None), (0.623, 46.8), (0.606, 48.3), (0.576, 50.9), (0.534, 54.5)),
        ("collapse", "10"): ((3.215, None), (1.258, 60.0), (1.311, 58.8), (1.259, 72.1), (1.295, 66.3)),
        ("collapse", "15"): ((1.174, None), (0.658, 56.4), (1.355, -14.3), (1.256, -6.7), (0.984, 17.62)),
        ("collapse", "20"): ((1.336, None), (0.668, 66.6), (1.285, 4.0), (1.3, 3.0), (1.228, 8.5))}),
    ("t7", "disp", "mm", "Table 7, p. 18", {
        ("perf", "10"): ((186.0, None), (132.0, 29.0), (114.0, 38.7), (111.0, 40.3), (90.75, 51.2)),
        ("perf", "15"): ((324.0, None), (222.0, 31.5), (198.0, 38.9), (182.92, 43.5), (162.38, 49.8)),
        ("perf", "20"): ((432.0, None), (312.0, 28.3), (282.0, 35.2), (255.08, 41.4), (237.75, 45.34)),
        ("collapse", "10"): ((619.08, None), (333.19, 60.0), (338.84, 58.5), (291.08, 72.1), (310.97, 66.3)),
        ("collapse", "15"): ((361.72, None), (263.75, 31.3), (488.08, 29.7), (422.54, 15.5), (340.5, 6.0)),
        ("collapse", "20"): ((496.68, None), (335.31, 38.8), (582.66, 15.9), (540.28, 8.4), (524.78, 5.5))}),
    ("t8", "disp", "mm", "Table 8, p. 20", {
        ("pp", "10"): ((184.729, None), (132.199, 28.4), (116.37, 37.0), (100.927, 45.4), (91.96, 50.2)),
        ("pp", "15"): ((321.662, None), (223.863, 30.4), (195.396, 39.3), (177.339, 44.9), (162.422, 49.5)),
        ("pp", "20"): ((433.047, None), (314.982, 27.3), (281.305, 35.0), (255.287, 41.4), (235.852, 45.5))}),
):
    for (_pt, _st), _rows in _data.items():
        _pre = f"{_k}{_tab}.{_st}." if _tab == "t8" else f"{_k}{_tab}.{_pt}.{_st}."
        for _m, (_v, _p) in zip(_HO_M, _rows):
            _what = {"t5": "base shear", "t6": "maximum inter-storey drift ratio, percent", "t7": "top storey displacement", "t8": "performance-point displacement"}[_tab]
            _add(f"{_pre}{_m}.{_q}", _v, _u, _HO, _loc, _HOP + f"{_what}, {_st}-storey {_m}, {'collapse point' if _pt == 'collapse' else 'performance point'}", _HOR)
            if _p is not None:
                _add(f"{_pre}{_m}.pct", _p, "1", _HO, _loc, _HOP + f"printed percentage change vs BF for that cell (sign convention as printed; '+' rows stored negative)", _HOR)
# Table 9 (p. 21): numbers of hinges (IO, LS, CP); '-' cells are not registered
for (_pt, _st), _rows in {
    ("perf", "10"): ((48, None, 8), (None, None, None), (37, None, 2), (108, None, 8), (116, None, 2)),
    ("perf", "15"): ((163, 8, 6), (26, None, None), (38, 4, 2), (84, 8, 8), (130, 6, 6)),
    ("perf", "20"): ((126, None, 8), (4, None, None), (46, 2, 2), (86, 8, 6), (129, 14, 12)),
    ("collapse", "10"): ((364, 90, 82), (52, 247, None), (349, None, 66), (283, 10, 55), (343, 19, 111)),
    ("collapse", "15"): ((265, 16, 40), (46, 4, None), (378, 8, 48), (406, 8, 44), (243, 22, 70)),
    ("collapse", "20"): ((276, None, 60), (12, None, None), (372, 16, 58), (420, 2, 88), (431, 28, 99)),
}.items():
    for _m, _cells in zip(_HO_M, _rows):
        for _lvl, _v in zip(("IO", "LS", "CP"), _cells):
            if _v is not None:
                _add(f"{_k}t9.{_pt}.{_st}.{_m}.{_lvl}", float(_v), "1", _HO, "Table 9, p. 21", _HOP + f"number of hinges at {_lvl}, {_st}-storey {_m}, {_pt}", _HOR)
_add(_k + "derived.t7_20storey_implied_bf_disp", 435.0, "mm", _HO, "Table 7, p. 18, 20-storey performance-point column",
     "DERIVED_FROM_PUBLISHED: the four printed 20-storey percentages follow (to 0.1) from a bare-frame displacement of 435 mm, not the printed 432 mm", _HOR)
for _n, _v, _u, _loc, _m in (
    ("table5_perf_columns_10_20_swapped", 20581.933, "kN", "Table 5 and Fig. 13, p. 14",
     "the 10-storey performance-point percentages (1.4, 25.6, 58.3, 81.7) follow from the 20-storey base shears and the 20-storey percentages from the 10-storey ones; Fig. 13a bars agree with the 20-storey magnitudes (value = the 20-storey BF base shear that the 10-storey percentages use)"),
    ("table5_collapse_pct_not_reproducible", 12.27, "1", "Table 5, p. 14",
     "complete list, collapse point, increase vs BF computed from the printed shears / printed (CW, 1-DO, 2-DO, 3-DO): 10-storey 12.27/11.5, 22.06/19.9, 35.10/29.8, 64.61/48.8; 15-storey 7.79/7.5, 91.18/62.6, 109.49/70.8, 130.27/78.8; 20-storey -2.87/+3.0, 47.39/38.0, 52.87/41.8, 80.96/57.6. None of the 12 reproduces to 0.2 (value = first computed cell)"),
    ("table6_collapse_pct_not_reproducible", 60.8, "1", "Table 6, p. 15",
     "complete list, collapse point, decrease vs BF computed from the printed IDR / printed (CW, 1-DO, 2-DO, 3-DO; printed '+' = increase, stored negative): 10-storey 60.87/60.0, 59.22/58.8, 60.84/72.1, 59.72/66.3; 15-storey 43.95/56.4, -15.42/-14.3, -6.98/-6.7, 16.18/17.62; 20-storey 50.00/66.6, 3.82/4.0, 2.69/3.0, 8.08/8.5. None of the 12 reproduces to 0.15 (every performance-point cell does); the 10-storey 72.1 and 66.3 equal the Table 7 collapse percentages (value = 10-storey 2-DO computed)"),
    ("table7_collapse_pct_not_reproducible", 46.2, "1", "Table 7, p. 18",
     "complete list, collapse point, decrease vs BF computed from the printed displacements / printed (CW, 1-DO, 2-DO, 3-DO): 10-storey 46.18/60.0, 45.27/58.5, 52.98/72.1, 49.77/66.3; 15-storey 27.08/31.3, -34.93/29.7, -16.81/15.5, 5.87/6.0; 20-storey 32.49/38.8, -17.31/15.9, -8.78/8.4, -5.66/5.5. 11 of 12 do not reproduce (15-storey 3-DO does, to 0.13); five cells are increases printed as decreases (value = 10-storey CW computed)"),
    ("table8_20storey_2do", 41.05, "1", "Table 8, p. 20", "20-storey BF+CORE+2-DO decrease from the printed displacements is 41.05 (value), printed 41.4"),
    ("text_pp_reduction_15storey", 49.9, "1", "p. 20 text vs Table 8", "text quotes 49.9 percent for the 15-storey 3-DO performance point; Table 8 prints 49.5"),
    ("text_553_9", 553.9, "1", "p. 15 text", "text quotes a 553.9 percent base-shear increase for the 20-storey 3-DO model; Table 5 prints 53.9"),
    ("abstract_91pct_displacement", 91.0, "1", "Abstract, p. 1", "abstract: up to 91 percent storey-displacement reduction for 10 storeys; Table 7 maxima are 51.2 (performance) and 72.1 (collapse)"),
    ("beam_size_table_vs_text", 400.0, "mm", "Table 1 p. 9 vs text p. 8", "beam printed 600 x 600 mm in Table 1 and 600 x 400 mm in the text (value = text depth)"),
    ("concrete_modulus_table_vs_text", 28386.0, "MPa", "Table 1 p. 9 vs text p. 8", "Ec printed 27,386 MPa in Table 1 and 28,386 MPa in the text (value = text)"),
    ("steel_modulus_units", 200.0, "MPa", "Table 1 p. 9 vs text p. 8", "Table 1 prints Es = 200 MPa (value as printed); the text prints 200 GPa; strengths in Table 1 carry the unit N/mm3"),
    ("iswb450_vs_table2_depth", 450.0, "mm", "p. 8 text vs Table 2 p. 9", "outrigger bracing named ISWB 450 (450 mm designation, value) while Table 2 gives a 250 mm deep section with 125 mm flanges"),
    ("damping_coefficient_unit", 9841.48, "1", "Table 3, p. 9",
     "damping coefficient printed 9841.48 'Ns/m' for an exponential damper with alpha 0.3; N s/m is the unit of a linear damper, so the value cannot be converted or used"),
    ("reaction_unit", 8823.0, "1", "p. 9 text", "maximum reaction 'full dead load + 50% live load = 8823 kN/m2' (a reaction printed with a pressure unit)"),
    ("outrigger_heights_text", 1.0, "1", "p. 8 text vs pp. 10-11",
     "p. 8 places outriggers at the top (H), 2H/3 and H/3; the placement section uses H/2 (single), H/3 and 2H/3 (double) and H/2, H/3, 2H/3 (triple) (1 = one inconsistency)"),
    ("fig10_caption_storeys", 15.0, "1", "Fig. 10, p. 12", "Fig. 10 caption reads '15-storey building' (as Fig. 9); the elevations are the 20-storey models (value = printed storey count)"),
):
    _add(_k + "discrepancy." + _n, _v, _u, _HO, _loc, "DOCUMENTED_DISCREPANCY: " + _m, _HOR)

# ------------------------------------------------------------------ Akalp et al. 2026 (L002), Bull. Earthq. Eng., doi:10.1007/s10518-026-02696-2: ELECTRONIC SUPPLEMENT ONLY
# The main paper PDF (s10518-026-02696-2) was NOT supplied: NEEDS_CONTEXT, none of its procedure or constants is registered.
# Only ESM1 (10518_2026_2696_MOESM1_ESM.docx, sha256 daaa82b6...c717) is present: a one-paragraph appendix and seven figures (Fig. 12-18) of
# 27 buildings (F1-F11, D1-D16), each with the printed effective-yield and target-displacement labels of the critical-direction pushover.
# The labels are typeset in Cambria Math glyph runs inside EMF images; they were read from the EMF text records (glyph ids 882-891 = digits)
# and assigned to panels by position in a LibreOffice rendering, then checked against the plotted point positions (ledger
# engineering/agent_edits/20261205_L002_akalp2026_esm_supplement.md). Percent of total height H_tot or total weight W, stored as printed.
# CONTEXT ONLY (2-8 storey buildings of the main paper's procedure); not applicable to the 25-storey thesis model.
_AK = "L002"
# Panel-to-building assignment: 26 panels by exact digit-multiset match at their rendered glyph positions, F5 by elimination;
# only the 8 panels in _AK_EYE were also checked by eye against the plotted yield/target points (ratios to about 5 percent).
# Registration under L002 although the main paper is absent: coordinator ruling (task 6 fix round) - the brief asked for the supplement;
# nothing from the main paper is registered.
_AK_EYE = ("F1", "F5", "F9", "F10", "D5", "D6", "D7", "D8")
for _b, (_dy, _vy, _dd, _vd), _fig in (
    ("F1", (0.61, 8.1, 2.20, 11.7), 12), ("F2", (0.62, 8.2, 2.20, 11.7), 12), ("F3", (0.61, 8.0, 2.21, 11.8), 12), ("F4", (0.63, 8.3, 2.17, 11.7), 12),
    ("F5", (0.60, 6.4, 2.42, 11.2), 13), ("F6", (0.67, 7.3, 2.37, 12.3), 13), ("F7", (0.41, 5.8, 2.13, 10.8), 13), ("F8", (0.48, 9.4, 1.80, 17.5), 13),
    ("F9", (0.49, 8.1, 1.95, 14.1), 14), ("F10", (0.65, 18.9, 2.16, 27.3), 14), ("F11", (0.77, 16.8, 2.46, 22.0), 14),
    ("D1", (0.43, 14.2, 1.35, 20.1), 15), ("D2", (0.27, 15.5, 1.07, 23.9), 15), ("D3", (0.28, 13.6, 1.11, 19.7), 15), ("D4", (0.29, 14.6, 1.16, 21.2), 15),
    ("D5", (0.34, 15.6, 1.10, 22.4), 16), ("D6", (0.47, 8.8, 1.43, 12.4), 16), ("D7", (0.13, 16.8, 0.51, 24.0), 16), ("D8", (0.37, 5.1, 1.05, 7.1), 16),
    ("D9", (0.34, 17.9, 1.04, 23.1), 17), ("D10", (0.23, 17.2, 0.8, 22.4), 17), ("D11", (0.34, 13.2, 1.11, 18.7), 17), ("D12", (0.37, 20.5, 1.05, 28.4), 17),
    ("D13", (0.36, 19.7, 1.07, 23.9), 18), ("D14", (0.41, 12.5, 1.36, 17.9), 18), ("D15", (0.30, 12.6, 1.26, 18.0), 18), ("D16", (0.34, 11.0, 1.30, 16.1), 18),
):
    for _q, _v, _w in (("dy_H_pct", _dy, "effective yield roof drift Delta_y/H_tot, percent"), ("vy_W_pct", _vy, "effective yield base shear V_y/W, percent"),
                       ("dd_H_pct", _dd, "target roof drift Delta_d/H_tot, percent"), ("vd_W_pct", _vd, "base shear at target V_d/W, percent")):
        _how = ("panel assigned BY ELIMINATION (one glyph lost in the rendering; the other three panels of Fig. 13 match exactly), eye-checked against the plotted points" if _b == "F5"
                else "panel matched by glyph position, eye-checked against the plotted points" if _b in _AK_EYE
                else "panel matched by glyph position only (NOT eye-checked)")
        _add(f"akalp2026_esm.{_b}.{_q}", _v, "1", _AK, f"ESM1 Fig. {_fig}, building {_b}",
             "DIRECT_PUBLISHED: " + _w + " (supplement label decoded from EMF glyph ids; " + _how + ")", "context only (main paper NEEDS_CONTEXT)")

# ------------------------------------------------------------------ Bathe and Dvorkin 1985 (L041), IJNME 21:367-383, doi:10.1002/nme.1620210213
# MITC4 plate element (the plate special case of the L048 shell element; the formulation behind OpenSees ShellMITC4). All 17 PDF pages read as
# text (OCR layer) and viewed as page images (ledger engineering/agent_edits/20261205_L041_bathe_dvorkin_1985.md). Benchmark inputs and the
# printed benchmark ratios only, in the paper's consistent (unstated) units; Fig. 11 is in lb/in. REFERENCE ONLY: no model value changes.
_BD = "L041"
_BDP = "DIRECT_PUBLISHED: "
_BDR = "ShellMITC4 formulation benchmark (verification reference, not ETABS equivalence)"
_k = "bathe1985."
_add(_k + "eq4.k_shear", 5.0 / 6.0, "1", _BD, "Eq. (4) and text p. 369",
     _BDP + "shear correction factor k in Cs = E h k / (2 (1 + nu)), 'appropriately set to 5/6'", _BDR)
_add(_k + "gauss_inplane", 2.0, "1", _BD, "p. 376 text",
     _BDP + "2 x 2 standard Gauss integration is adequate even for highly distorted elements (points per direction)", _BDR)
for _n, (_x, _y) in {1: (0.0, 10.0), 2: (0.0, 0.0), 3: (4.0, 7.0), 4: (2.0, 2.0), 5: (8.0, 7.0), 6: (8.0, 3.0), 7: (10.0, 10.0), 8: (10.0, 0.0)}.items():
    _add(_k + f"fig3.node{_n}.x", _x, "1", _BD, "Fig. 3(a), p. 372", _BDP + f"patch-test node {_n} x coordinate", _BDR)
    _add(_k + f"fig3.node{_n}.y", _y, "1", _BD, "Fig. 3(a), p. 372", _BDP + f"patch-test node {_n} y coordinate", _BDR)
for _n, _v, _u, _loc, _m in (
    ("fig3.E", 2.1e6, "1", "Fig. 3(a), p. 372", "patch-test Young's modulus (consistent units)"),
    ("fig3.nu", 0.3, "1", "Fig. 3(a), p. 372", "patch-test Poisson ratio"),
    ("fig3.t_thick", 1.0, "1", "Fig. 3(a), p. 372", "patch-test thickness, thick case"),
    ("fig3.t_thin", 0.001, "1", "Fig. 3(a), p. 372", "patch-test thickness, thin case"),
    ("fig4.E", 2.1e6, "1", "Fig. 4, p. 373", "circular plate under through-thickness temperature gradient: Young's modulus"),
    ("fig4.nu", 0.3, "1", "Fig. 4, p. 373", "circular plate: Poisson ratio"),
    ("fig4.thickness", 5.0, "1", "Fig. 4, p. 373 (image reads 5.0; the OCR text layer reads '50')", "circular plate thickness"),
    ("fig4.radius", 50.0, "1", "Fig. 4, p. 373", "circular plate radius"),
    ("fig4.alpha_T", 2e-5, "1", "Fig. 4, p. 373", "coefficient of thermal expansion"),
    ("fig4.centre_disp_error_pct", 0.0, "1", "Fig. 4 caption, p. 373", "percent error in centre displacement with four distorted elements on a quarter plate"),
    ("fig5.E", 2.1e6, "1", "Fig. 5, p. 373", "cantilever under tip moment: Young's modulus"),
    ("fig5.nu", 0.3, "1", "Fig. 5, p. 373", "cantilever under tip moment: Poisson ratio"),
    ("fig5.thickness", 0.1, "1", "Fig. 5, p. 373", "cantilever thickness"),
    ("fig5.L", 100.0, "1", "Fig. 5(a), p. 373", "cantilever length; one- and two-element (distorted, 0.1L offset) meshes coincide with Bernoulli theory"),
    ("fig6.L", 3.6, "1", "Fig. 6, p. 374", "cantilever under tip load P (as two P/2): length"),
    ("fig6.E", 2.0e6, "1", "Fig. 6, p. 374", "Young's modulus"),
    ("fig6.nu", 0.0, "1", "Fig. 6, p. 374", "Poisson ratio"),
    ("fig6.t_thick", 0.36, "1", "Fig. 6, p. 374", "thickness for h/L = 1/10"),
    ("fig6.t_thin", 0.036, "1", "Fig. 6, p. 374", "thickness for h/L = 1/100"),
    ("fig6.P", 100.0, "1", "Fig. 6, p. 374", "tip load; analytical displacement PL^3/(3EI) + PL/(AG)"),
    ("fig7.E", 1e7, "1", "Fig. 7(a) inset, p. 374", "single-element twist case: Young's modulus"),
    ("fig7.nu", 0.25, "1", "Fig. 7(a) inset, p. 374", "single-element twist case: Poisson ratio"),
    ("fig7.h", 0.05, "1", "Fig. 7(a) inset, p. 374", "single-element twist case: thickness"),
    ("fig8.L_over_h", 1000.0, "1", "Fig. 8 caption, p. 375", "thin square plate slenderness used in Figs. 8-10"),
    ("fig9.distortion_over_L", 1.0 / 40.0, "1", "Fig. 9 caption, p. 376", "mesh distortion parameter Delta = L/40"),
    ("fig10.w_ratio.meshI", 0.93, "1", "Fig. 10 table, p. 377", "w_FEM / w_Kirchhoff at centre, Mesh I (distorted, coarse)"),
    ("fig10.w_ratio.meshII", 1.01, "1", "Fig. 10 table, p. 377", "w_FEM / w_Kirchhoff at centre, Mesh II"),
    ("fig10.M_ratio.meshI", 0.85, "1", "Fig. 10 table, p. 377", "M_FEM / M_Kirchhoff at centre, Mesh I"),
    ("fig10.M_ratio.meshII", 1.02, "1", "Fig. 10 table, p. 377", "M_FEM / M_Kirchhoff at centre, Mesh II"),
    ("fig11.E", 4.6e5, "psi", "Fig. 11(a), p. 377", "curved plate (Coull and Das) Young's modulus, 4.6 x 10^5 lb/in2"),
    ("fig11.nu", 0.35, "1", "Fig. 11(a), p. 377", "curved plate Poisson ratio"),
    ("fig11.thickness", 0.168, "in", "Fig. 11(a), p. 377", "curved plate thickness"),
    ("fig12.E", 21000.0, "1", "Fig. 12, p. 380", "cylindrical shell large-deflection elastic-plastic: Young's modulus"),
    ("fig12.Et", 0.0, "1", "Fig. 12, p. 380", "tangent (hardening) modulus"),
    ("fig12.nu", 0.0, "1", "Fig. 12, p. 380", "Poisson ratio"),
    ("fig12.sigma_y", 4.2, "1", "Fig. 12, p. 380", "yield stress"),
    ("fig12.L", 15200.0, "1", "Fig. 12, p. 380", "shell length"),
    ("fig12.R", 7600.0, "1", "Fig. 12, p. 380", "shell radius"),
    ("fig12.thickness", 76.0, "1", "Fig. 12, p. 380", "shell thickness"),
    ("fig12.phi_deg", 40.0, "1", "Fig. 12, p. 380", "half-angle phi in degrees"),
    ("fig12.wB_reference_limit", 125.0, "1", "Fig. 12 caption, p. 380", "Krakeland's reference solution reported up to w_B = 125 (coincident with the present one)"),
):
    _add(_k + _n, _v, _u, _BD, _loc, _BDP + _m, _BDR)
for _ab, (_e10, _e100) in {"1": (0.69, 0.69), "5": (1.58, 1.75), "58": (2.57, 2.96)}.items():
    _add(_k + f"fig6.err_pct.ab{_ab}.hL10", _e10, "1", _BD, "Fig. 6 table, p. 374", _BDP + f"percent error in tip displacement, a/b = {_ab}, h/L = 1/10", _BDR)
    _add(_k + f"fig6.err_pct.ab{_ab}.hL100", _e100, "1", _BD, "Fig. 6 table, p. 374", _BDP + f"percent error in tip displacement, a/b = {_ab}, h/L = 1/100", _BDR)
_add(_k + "derived.fig6_root_moment", 360.0, "1", _BD, "Fig. 6: P L = 100 x 3.6; the moment plot axis tops at 360",
     "DERIVED_FROM_PUBLISHED: analytical root moment of the Fig. 6 cantilever", _BDR)

# ------------------------------------------------------------------ Dvorkin and Bathe 1984 (L048), Eng. Comput. 1(1):77-88, doi:10.1108/eb023562
# The general nonlinear 4-node (MITC4) shell element. All 13 PDF pages (cover + journal pp. 77-88) read as text and viewed as images
# (ledger engineering/agent_edits/20261205_L048_dvorkin_bathe_1984.md). Benchmarks in consistent (unstated) units. REFERENCE ONLY.
_DB = "L048"
_k = "dvorkin1984."
for _n, _v, _loc, _m in (
    ("gauss_inplane", 2.0, "p. 81 text", "2 x 2 Gauss integration in the r3 = 0 surface (points per direction)"),
    ("gauss_thickness_elastic", 2.0, "p. 81 text", "Gauss points through the thickness, elastic analyses"),
    ("gauss_thickness_plastic", 4.0, "p. 81 text", "Gauss points through the thickness, elastoplastic analyses"),
    ("fig4.E", 2.1e6, "Fig. 4 caption, p. 81", "patch tests: Young's modulus"),
    ("fig4.nu", 0.3, "Fig. 4 caption, p. 81", "patch tests: Poisson ratio"),
    ("fig4.t_thick", 1.0, "Fig. 4 caption, p. 81", "patch tests: thickness, thick case"),
    ("fig4.t_thin", 0.001, "Fig. 4 caption, p. 81", "patch tests: thickness, thin case"),
    ("fig5.E", 2.1e6, "Fig. 5 caption, p. 82", "cantilever under tip moment: Young's modulus"),
    ("fig5.nu", 0.3, "Fig. 5 caption, p. 82", "cantilever under tip moment: Poisson ratio"),
    ("fig5.thickness", 0.1, "Fig. 5 caption and p. 82 text", "cantilever thickness (unit width; lengths 10 and 100)"),
    ("fig6.E", 2.1e6, "Fig. 6, p. 82", "cantilever under transverse tip load: Young's modulus"),
    ("fig6.nu", 0.0, "Fig. 6, p. 82", "Poisson ratio"),
    ("fig6.thickness", 0.1, "Fig. 6, p. 82", "thickness (thin case)"),
    ("fig6.P", 1.0, "Fig. 6, p. 82", "tip load (two P/2), thin case"),
    ("fig6.L", 10.0, "Fig. 6(a), p. 82", "cantilever length"),
    ("fig6.width", 1.0, "Fig. 6(a), p. 82", "cantilever width"),
    ("fig6.r3_station", 0.57735, "Fig. 6 caption, p. 82", "Gauss station r3 at which stresses are plotted"),
    ("fig6.tau22_root", 3464.10, "Fig. 6(b) and 6(d), p. 82", "analytical (Bernoulli) bending stress at the root at r3 = 0.57735 (plot axis label)"),
    ("fig6.tau23", 10.0, "Fig. 6(b), p. 82", "transverse shear stress, constant along the span (plot axis label)"),
    ("fig6d.t_thick", 2.0, "Fig. 6(d), p. 82 (printed 'THICKNESS = 2 0', decimal point lost)", "thick distorted case thickness"),
    ("fig6d.P_thick", 400.0, "Fig. 6(d), p. 82 (printed 'P = 400 0'; read as 400.0 like '0 1' = 0.1 and '1 0' = 1.0 on the same panel)", "thick distorted case tip load"),
    ("t1.N1", 0.750, "Table 1, p. 82", "u3_tip^FEM / (PL^3/3EI + PL/AG), 1 element"),
    ("t1.N4", 0.984, "Table 1, p. 82", "u3_tip^FEM / (PL^3/3EI + PL/AG), 4 equal elements"),
    ("t2.t01.pointB", 0.989, "Table 2, p. 82", "eta = u3 distorted / u3 non-distorted at point B, thickness 0.1"),
    ("t2.t01.pointA", 0.996, "Table 2, p. 82", "eta at point A, thickness 0.1"),
    ("t2.t20.pointB", 1.0013, "Table 2, p. 82", "eta at point B, thickness 2.0"),
    ("t2.t20.pointA", 0.995, "Table 2, p. 82", "eta at point A, thickness 2.0"),
    ("fig7.distortion", 2.50, "Fig. 7(a), p. 83", "mesh distortion Delta of the simply-supported plate quarter model"),
    ("fig7.x3_station", 0.028868, "Fig. 7(b) caption, p. 83", "x3 at which plate stresses are given"),
    ("t3.nondist", 0.995, "Table 3, p. 83", "u3^FEM / u3^thin plate at centre, non-distorted mesh"),
    ("t3.dist", 0.992, "Table 3, p. 83", "u3^FEM / u3^thin plate at centre, distorted mesh"),
    ("t4.mode11", 1.02, "Table 4, p. 83", "f^FEM / f^thin plate, mode 1-1"),
    ("t4.mode13", 1.18, "Table 4, p. 83", "f^FEM / f^thin plate, mode 1-3"),
    ("t4.mode33", 1.17, "Table 4, p. 83", "f^FEM / f^thin plate, mode 3-3"),
    ("fig8.q", 0.26066, "Fig. 8 caption, p. 84", "rhombic cantilever constant pressure"),
    ("fig8.E", 10.5e6, "Fig. 8 caption, p. 84", "rhombic cantilever Young's modulus"),
    ("fig8.thickness", 0.125, "Fig. 8 caption, p. 84", "rhombic cantilever thickness"),
    ("fig8.nu", 0.3, "Fig. 8 caption, p. 84", "rhombic cantilever Poisson ratio"),
    ("fig9.R", 300.0, "Fig. 9 caption, p. 84", "Scordelis-Lo roof radius"),
    ("fig9.L", 600.0, "Fig. 9 caption, p. 84", "Scordelis-Lo roof length"),
    ("fig9.phi_deg", 40.0, "Fig. 9 caption, p. 84", "half-angle in degrees"),
    ("fig9.thickness", 3.0, "Fig. 9 caption, p. 84", "thickness"),
    ("fig9.E", 3e6, "Fig. 9 caption, p. 84", "Young's modulus"),
    ("fig9.nu", 0.0, "Fig. 9 caption, p. 84", "Poisson ratio"),
    ("fig9.specific_weight", 0.208333, "Fig. 9 caption, p. 84", "specific weight (dead load)"),
    ("buckling_ratio", 1.02, "p. 84 text", "sigma_cr (finite element) / sigma_cr (analytical), stiffened plate"),
    ("fig14.E", 2.1e6, "Fig. 14 caption, p. 87", "stiffened plate Young's modulus"),
    ("fig14.nu", 0.3, "Fig. 14 caption, p. 87", "stiffened plate Poisson ratio"),
    ("imperfection_over_t", 0.2, "p. 85 text", "initial imperfection amplitude = 1/5 of plate thickness"),
    ("fig10.R_over_t", 100.0, "Fig. 10(a) caption, p. 85", "pinched cylinder R/t"),
    ("fig10.L_over_R", 2.0, "Fig. 10(a) caption, p. 85", "pinched cylinder L/R"),
    ("t6.wc_hat_analytic", -164.24, "Table 6 footnote, p. 85", "series solution of Lindberg et al., w_c E t / P"),
    ("fig11.b", 1.0, "Fig. 11(a) caption, p. 86", "large-deflection cantilever width"),
    ("fig11.t", 1.0, "Fig. 11(a) caption, p. 86", "thickness"),
    ("fig11.L", 12.0, "Fig. 11(a) caption, p. 86", "length"),
    ("fig11.E", 1800.0, "Fig. 11(a) caption, p. 86", "Young's modulus"),
    ("fig11.nu", 0.0, "Fig. 11(a) caption, p. 86", "Poisson ratio"),
):
    _add(_k + _n, _v, "1", _DB, _loc, _BDP + _m, _BDR)
for _n, _dof, _r in (("5x5", 130, 0.51), ("10x10", 510, 0.83), ("20x20", 2020, 0.96)):
    _add(_k + f"t6.{_n}.dof", _dof, "1", _DB, "Table 6, p. 85", _BDP + f"degrees of freedom, {_n} mesh on 1/8 of the pinched cylinder", _BDR)
    _add(_k + f"t6.{_n}.ratio", _r, "1", _DB, "Table 6, p. 85", _BDP + f"w_c^FEM / w_c^analyt, 4-node element, {_n} mesh", _BDR)
for _el, _n, _dof, _r in (("4node", "20x20", 2020, 0.96), ("16node", "10x10", 4530, 0.98)):
    _add(_k + f"t7.{_el}.dof", _dof, "1", _DB, "Table 7, p. 85", _BDP + f"degrees of freedom, {_el} element, {_n} mesh", _BDR)
    _add(_k + f"t7.{_el}.ratio", _r, "1", _DB, "Table 7, p. 85", _BDP + f"w_c^FEM / w_c^analyt, {_el} element", _BDR)
for _el, _row in (("DKT", (0.293, 0.196, 0.114, 0.118, 0.055, 0.024)), ("4node", (0.272, 0.183, 0.106, 0.102, 0.046, 0.019)),
                  ("16node", (0.266, 0.182, 0.110, 0.105, 0.048, 0.019)), ("experimental", (0.297, 0.204, 0.121, 0.129, 0.056, 0.022))):
    for _i, _v in enumerate(_row, 1):
        _add(_k + f"t5.{_el}.loc{_i}", _v, "1", _DB, "Table 5, p. 84", _BDP + f"rhombic cantilever deflection at location {_i}, {_el}", _BDR)
for _model, _vals in (("modelI", ((0.13, 0.13, 0.13), (0.01, 0.01, 0.01), (0.10, 0.11, 0.12))), ("modelIII", ((0.95, 0.84, 0.76), (0.89, 0.68, 0.56), (0.95, 0.86, 0.81)))):
    for _q, _trip in zip(("phi", "u", "w"), _vals):
        for _st, _v in zip((2, 5, 8), _trip):
            _add(_k + f"t8.{_model}.{_q}.step{_st}", _v, "1", _DB, "Table 8, p. 87", _BDP + f"{_q}^FEM / {_q}^analyt, distorted {_model}, load step {_st}", _BDR)
for _st, _deg in ((2, 18.0), (5, 45.0), (8, 72.0)):
    _add(_k + f"t8.phi_analyt_deg.step{_st}", _deg, "1", _DB, "Table 8, p. 87", _BDP + f"analytical tip rotation in degrees at load step {_st}", _BDR)
_add(_k + "discrepancy.table5_text_vs_experiment", 1.0, "1", _DB, "p. 83 text vs Table 5, p. 84",
     "DOCUMENTED_DISCREPANCY (interpretive: qualitative wording vs numbers): the text reports good correspondence of the new 4-node element with the experiment, but Table 5 puts the 4-node "
     "deflections below the experimental ones at all six locations (ratios 0.79-0.92) and farther from them than the DKT element at every location", _BDR)

# ------------------------------------------------------------------ Alhaddad, Halabi, Xu and Lei 2020 (L042), Adv. Civ. Eng. 2020:2589735, doi:10.1155/2020/2589735
# Review Part II: guideline for optimum outrigger/belt-truss topology and size. Tables 1-11 summarise OTHER studies' optimum outrigger
# locations X/H measured from the bottom (secondary data: the review's numbers, not re-read from the cited studies). Pages 1-9 and 19-25
# read closely, pages 10-18 (formulation and search techniques) scanned, pages 25-30 are references
# (ledger engineering/agent_edits/20261205_L042_alhaddad_2020.md). CONTEXT ONLY: none of these studies is the 25-storey NBC damped-outrigger model.
_AL = "L042"
_ALP = "SECONDARY_REVIEW_SUMMARY (L042 summary of cited studies, not re-read in them): "
_ALR = "outrigger topology context (not applied to the M0-M6 layouts)"
_k = "alhaddad2020."
# (table, row id, cited ref, H in m or None, (X1/H, X2/H, ...) or ((lo, hi),...) ranges, outrigger storeys or None, criterion)
_AL_ROWS = (
    (1, 1, 18, 260, (0.55,), 2, "minimizing top drift"), (1, 2, 176, None, (0.6,), 1, "minimizing top drift"),
    (1, 3, 57, 288, (0.4,), 1, "minimizing top drift"), (1, 4, 49, 210, (0.6,), 1, "minimizing top drift"),
    (1, 5, 45, 280, (0.73,), 2, "minimizing top drift"), (1, 6, 48, 210, (0.73,), 2, "minimizing top drift"),
    (1, 7, 19, 260, (0.65,), 1, "minimizing interstory drift"), (1, 8, 17, 280, (0.64,), 4, "structure weight"),
    (1, 9, 45, 280, (0.725,), 2, "decrease the differential shortening"), (1, 10, 111, 201, (0.313,), 1, "compliance minimization under wind loading"),
    (1, 11, 57, 288, (0.3,), 1, "core base moment"), (1, 12, 107, 42, (0.5,), 1, "frequency"),
    (2, 1, 177, 175, (0.72,), 1, "minimum top drift (flexible outrigger)"), (2, 2, 177, 175, (0.57,), 2, "minimum top drift (infinitely rigid outrigger)"),
    (2, 3, 13, 210, (0.53,), 2, "minimum top drift"), (2, 4, 20, 400, (0.61,), 2, "minimize the structure weight"),
    (3, 1, 36, 87, (0.68,), None, "top drift"), (3, 2, 15, 70, (0.6,), 1, "weight optimization"),
    (4, 1, 81, None, (0.42, 1.0), 1, "top drift"), (4, 2, 41, 180, (0.45, 1.0), 1, "top drift"), (4, 3, 180, 90, (0.5, 1.0), 1, "top drift"),
    (4, 4, 13, 210, (0.55, 1.0), 2, "top drift"), (4, 5, 20, 400, (0.41, 0.73), 2, "minimize the structure weight"),
    (4, 6, 106, None, (0.33, 0.66), 2, "minimize the differential shortening"), (4, 7, 63, None, (0.46, 1.0), 1, "ductility"),
    (5, 1, 18, 260, (0.32, 0.69), 2, "top drift"), (5, 2, 51, 87, (0.48, 0.79), 1, "top drift"), (5, 3, 58, 288, (0.50, 0.88), 1, "top drift"),
    (5, 4, 49, 210, (0.53, 1.00), 1, "top drift"), (5, 5, 6, 90, (0.50, 1.00), 1, "top drift"), (5, 7, 19, 260, (0.54, 0.77), 1, "interstory drift"),
    (5, 8, 17, 280, (0.50, 0.79), 4, "structure weight"), (5, 9, 26, 598, (0.44, 0.66), 2, "structure weight"),
    (5, 10, 45, 280, (0.56, 0.83), 2, "decrease the differential shortening"), (5, 11, 111, 201, (0.24, 0.43), 1, "compliance minimization under wind loading"),
    (5, 12, 18, 260, (0.32, 0.69), 2, "base core moment"), (5, 13, 6, 90, (0.23, 1.00), 1, "base core moment"),
    (5, 14, 21, 200, (0.17, 0.49), None, "minimize the core base moment with drift under H/400"), (5, 15, 6, 90, (0.33, 1.00), 1, "decrease the column forces"),
    (6, 1, 38, 160, (0.50, 1.00), 2, "drift"), (6, 2, 179, 240, (0.33, 0.67), 2, "drift"), (6, 3, 43, 105, (0.50, 1.00), 3, "drift"),
    (6, 4, 47, 120, (0.50, 1.00), 1, "drift"), (6, 9, 7, 150, (0.33, 1.00), 1, "drift"), (6, 10, 16, 153, (0.49, 0.67), 2, "weight optimization"),
    (7, 1, 30, 236, (0.26, 0.48, 0.71), 1, "drift-interstory drift"), (7, 2, 42, 180, (0.33, 0.67, 1.00), 1, "drift-interstory drift"),
    (7, 3, 49, 210, (0.42, 0.58, 1.00), 1, "drift-interstory drift"), (7, 4, 15, 70, (0.30, 0.60, 0.80), 1, "drift-interstory drift"),
    (7, 5, 58, 577.5, (0.34, 0.60, 0.86), 1, "drift-interstory drift"), (7, 6, 111, 201, (0.16, 0.28, 0.42), 1, "compliance minimization under wind loading"),
    (7, 7, 18, 260, (0.23, 0.47, 0.76), 2, "Pareto optimal solutions (drift with moment)"),
    (7, 8, 21, 200, (0.06, 0.26, 0.46), 2, "minimize the core base moment (drift under H/400)"),
    (7, 9, 20, 400, (0.33, 0.55, 0.80), 2, "minimize the structure weight"), (7, 10, 15, 140, (0.3, 0.50, 0.80), 1, "minimize the structure weight"),
    (7, 11, 21, None, (0.05, 0.18, 0.32), 1, "minimize the structure weight (as grouped in the table)"), (7, 12, 17, 280, (0.46, 0.65, 0.85), 4, "minimize the structure weight"),
    (8, 1, 20, 400, (0.29, 0.47, 0.64, 0.84), 2, "minimize the structure weight"), (8, 2, 15, 175, (0.24, 0.36, 0.60, 0.84), 1, "minimize the structure weight"),
    (8, 3, 17, 280, (0.42, 0.55, 0.71, 0.89), 4, "minimize the structure weight"),
    (8, 4, 111, 201, (0.16, 0.42, 0.55, 0.70), 1, "compliance minimization under wind loading"), (8, 5, 111, 201, (0.43, 0.55, 0.71, 0.89), 1, "compliance minimization under wind loading"),
    (8, 6, 18, 260, (0.18, 0.36, 0.56, 0.80), 2, "Pareto optimal solutions (drift with moment)"),
    (8, 7, 21, 200, (0.07, 0.27, 0.47, 0.67), 2, "minimize the core base moment with drift under H/400 (fixed outrigger stiffness)"),
    (8, 8, 21, 240, (0.05, 0.18, 0.32, 0.59), 2, "minimize the core base moment with drift under H/400 (more rigid)"),
    (8, 9, 21, 240, (0.19, 0.366, 0.558, 0.8), 2, "minimize the core base moment with drift under H/400 (more flexible)"),
    (8, 10, 80, None, (0.32, 0.48, 0.66, 1.00), None, "minimize the top drift, rigid omega = 0.2"),
    (8, 11, 80, None, (0.47, 0.59, 0.72, 1.00), None, "minimize the top drift, flexible omega = 0.9"),
    (8, 12, 80, None, (0.11, 0.20, 0.31, 1.00), None, "minimize the base moment in core, rigid omega = 0.2"),
    (8, 13, 80, None, (0.22, 0.30, 0.43, 1.00), None, "minimize the base moment in core, flexible omega = 0.9"),
    (8, 14, 15, 105, (0.20, 0.40, 0.60, 0.80), 1, "optimal roof displacement"), (8, 15, 15, 140, (0.30, 0.50, 0.65, 0.85), 1, "optimal roof displacement"),
    (8, 16, 15, 175, (0.24, 0.52, 0.68, 0.84), 1, "optimal roof displacement"),
    (8, 17, 18, 260, (0.18, 0.36, 0.56, 0.80), 2, "Pareto optimal solutions (drift with core moment)"),
    (9, 1, 17, 280, (0.41, 0.54, 0.65, 0.78, 0.91), 4, "structure weight"), (9, 2, 18, 260, (0.14, 0.29, 0.45, 0.62, 0.83), 2, "Pareto optimal solutions (drift with moment)"),
    (9, 3, 21, 200, (0.07, 0.27, 0.47, 0.66, 0.86), 2, "minimize the core base moment with drift limit under H/400 (fixed stiffness)"),
    (9, 4, 21, 240, (0.05, 0.18, 0.32, 0.45, 0.58), 2, "minimize the core base moment with drift limit under H/400 (more rigid)"),
    (9, 5, 21, 240, (0.06, 0.2, 0.336, 0.491, 0.752), 2, "minimize the core base moment with drift limit under H/400 (more flexible)"),
    (10, 1, 21, 240, (0.05, 0.18, 0.32, 0.45, 0.59, 0.72), 2, "minimize the core base moment with drift limit under H/400 (more rigid)"),
    (10, 2, 21, 240, (0.114, 0.247, 0.381, 0.514, 0.647, 0.83), 2, "minimize the core base moment with drift limit under H/400 (more flexible)"),
    (10, 3, 18, 260, (0.12, 0.24, 0.37, 0.51, 0.67, 0.85), 2, "Pareto optimal solutions (drift with moment)"),
    (11, 1, 21, 240, (0.05, 0.18, 0.32, 0.45, 0.58, 0.71, 0.85), 2, "minimize the core base moment with drift limit under H/400 (more rigid)"),
    (11, 2, 21, 240, (0.052, 0.185, 0.319, 0.452, 0.585, 0.719, 0.852), 2, "minimize the core base moment with drift limit under H/400 (more flexible)"),
    (11, 3, 18, 260, (0.11, 0.21, 0.32, 0.44, 0.56, 0.70, 0.86), 2, "Pareto optimal solutions (drift with core moment)"),
)
_AL_TITLE = {1: "RC core walls with one steel outrigger truss", 2: "RC core walls with one RC outrigger", 3: "steel braced core with one steel outrigger truss",
             4: "RC core walls with two RC outriggers", 5: "RC core walls with two steel outrigger trusses", 6: "steel braced core with two steel outrigger trusses",
             7: "three-outrigger structures", 8: "four-outrigger structures", 9: "five-outrigger structures", 10: "six-outrigger structures", 11: "seven-outrigger structures"}
for _t, _r, _ref, _H, _xs, _st, _crit in _AL_ROWS:
    _pre = _k + f"t{_t}.r{_r}."
    _loc = f"Table {_t}, p. {22 if _t <= 5 else 23 if _t <= 8 else 24}, row {_r} (ref. [{_ref}])"
    _desc = f"{_AL_TITLE[_t]}, ref. [{_ref}], criterion: {_crit}" + (f", outrigger {_st} storey(s) high" if _st else "")
    if _H is not None:
        _add(_pre + "H", _H, "m", _AL, _loc, _ALP + "building height, " + _desc, _ALR)
    for _i, _x in enumerate(_xs, 1):
        _add(_pre + f"x{_i}_over_H", _x, "1", _AL, _loc, _ALP + f"optimum location X{_i}/H from the bottom, " + _desc, _ALR)
# Ranges printed as 'a to b' (Table 3 [16] X zipper core and Table 5 [190] BRB outriggers; Table 6 [14] storey-dependent ranges, second outrigger at 1.00)
for _pre, _lo, _hi, _loc, _m in (
    ("t3.r3.x1_over_H", 0.55, 0.65, "Table 3, p. 22, row 3 (ref. [16], H = 136 m)", "steel braced X zipper core, weight optimization"),
    ("t5.r6.x1_over_H", 0.28, 0.56, "Table 5, p. 22, row 6 (ref. [190])", "first BRB outrigger, top drift"),
    ("t5.r6.x2_over_H", 0.7, 0.8, "Table 5, p. 22, row 6 (ref. [190])", "second BRB outrigger, top drift"),
    ("t6.r5.x1_over_H", 0.4, 0.68, "Table 6, p. 23, ref. [14], 35 stories", "drift"), ("t6.r6.x1_over_H", 0.35, 0.66, "Table 6, p. 23, ref. [14], 30 stories", "drift"),
    ("t6.r7.x1_over_H", 0.3, 0.6, "Table 6, p. 23, ref. [14], 25 stories", "drift"), ("t6.r8.x1_over_H", 0.2, 0.5, "Table 6, p. 23, ref. [14], 20 stories", "drift"),
    ("t6.r11.x1_over_H", 0.34, 0.65, "Table 6, p. 23, ref. [14], 35 stories", "fundamental period"), ("t6.r12.x1_over_H", 0.3, 0.63, "Table 6, p. 23, ref. [14], 30 stories", "fundamental period"),
    ("t6.r13.x1_over_H", 0.2, 0.52, "Table 6, p. 23, ref. [14], 25 stories", "fundamental period"), ("t6.r14.x1_over_H", 0.2, 0.45, "Table 6, p. 23, ref. [14], 20 stories", "fundamental period"),
    ("t6.r15.x1_over_H", 0.3, 0.6, "Table 6, p. 23, ref. [14], H", "increases stiffness (seismic)"),
):
    _add(_k + _pre + ".lo", _lo, "1", _AL, _loc, _ALP + "lower end of the printed optimum range, " + _m, _ALR)
    _add(_k + _pre + ".hi", _hi, "1", _AL, _loc, _ALP + "upper end of the printed optimum range, " + _m, _ALR)
_add(_k + "t3.r3.H", 136.0, "m", _AL, "Table 3, p. 22, row 3 (ref. [16])", _ALP + "building height, steel braced X zipper core, weight optimization", _ALR)
for _n, _v, _loc, _m in (
    ("s4.refuge_floor_spacing_min", 12.0, "Sec. 4.1.1, p. 2", "mechanical/refuge floors (natural outrigger levels) recur about every 12 to 15 storeys: lower value"),
    ("s4.refuge_floor_spacing_max", 15.0, "Sec. 4.1.1, p. 2", "upper value of the 12-15 storey spacing"),
    ("s4.max_efficient_levels", 4.0, "Sec. 4.1.2, p. 3", "more than four outrigger levels is reported as not efficient except for super tall buildings"),
    ("s8.core_column_ratio_insignificant_above", 3.0, "Sec. 8.1.10(i), p. 20", "core-to-column flexural rigidity ratio above which further drift reduction is insignificant"),
    ("s8.3.single_stiffness_lo", 0.5, "Sec. 8.3(iii), p. 21", "single outrigger optimum for stiffness, lower X/H"),
    ("s8.3.single_stiffness_hi", 0.55, "Sec. 8.3(iii), p. 21", "single outrigger optimum for stiffness, upper X/H"),
    ("s8.3.min_outriggers_period", 3.0, "Sec. 8.3(iv), p. 21", "minimum number of outriggers to control the period"),
    ("s8.3.single_period", 0.5, "Sec. 8.3(v), p. 21", "single outrigger optimum X/H for period reduction"),
    ("s8.3.n_drift_period", 5.0, "Sec. 8.3(vi), p. 21", "optimum number of outriggers for drift and period"),
    ("s8.3.diff_shortening", 0.5, "Sec. 8.3(vii), p. 21", "placing the outrigger at 0.5H reduces column differential shortening, which falls to about zero at the outrigger level (refs. [45, 106, 115]); not stated as the optimum"),
    ("s8.3.core_column_ratio", 3.0, "Sec. 8.3(x), p. 21", "optimum core-to-perimeter-column flexural rigidity ratio"),
    ("s8.3.core_column_ratio_5pct_damping", 3.7, "Sec. 8.3(xi), p. 21", "core-to-column flexural rigidity ratio to achieve 5 percent damping (damped outrigger, ref. [63])"),
    ("s8.3.core_outrigger_ratio", 4.0, "Sec. 8.3(xii), p. 21", "optimum core-to-outrigger relative stiffness"),
    ("s8.2.diagonal_vs_chord_weight", 8.0, "Sec. 8.2.6(i), p. 20", "importance of diagonal members equals eight times that of chord members for weight"),
    ("s8.2.web_energy_pct", 96.0, "Sec. 8.2.7(iii), p. 21", "percent of input energy dissipated by the truss web (diagonal) members (ref. [35])"),
    ("s8.4.rsa_tha_diff_lo_pct", 10.0, "Sec. 8.4(viii), p. 24", "RSA vs THA disagreement, lower percent"),
    ("s8.4.rsa_tha_diff_hi_pct", 20.0, "Sec. 8.4(viii), p. 24", "RSA vs THA disagreement, upper percent"),
):
    _add(_k + _n, _v, "1", _AL, _loc, _ALP + _m, _ALR)
_add(_k + "discrepancy.top_drift_text_vs_table1", 1.0, "1", _AL, "Sec. 8.3(i), p. 21 vs Table 1, p. 22",
     "DOCUMENTED_DISCREPANCY: Sec. 8.3(i) recommends placing the outrigger between 0 and 0.5H from the TOP for drift, i.e. X/H >= 0.5 from the bottom, "
     "while Table 1 lists ref. [57] (H = 288 m) at X/H = 0.4 from the bottom for minimizing top drift", _ALR)
_add(_k + "discrepancy.diff_shortening_text_vs_tables", 1.0, "1", _AL, "Sec. 8.3(vii), p. 21 vs Tables 1, 4, 5",
     "DOCUMENTED_DISCREPANCY (text vs table difference, not strictly contradictory): Sec. 8.3(vii) says placing the outrigger at 0.5H reduces "
     "differential shortening (it does not call 0.5H the optimum); the tables list optima of 0.725 (Table 1, [45]), 0.33/0.66 (Table 4, [106]) "
     "and 0.56/0.83 (Table 5, [45]) for the same criterion", _ALR)
_add(_k + "discrepancy.same_ref_different_height", 1.0, "1", _AL, "Tables 3/6 (ref. [16]) and Tables 5/7 (ref. [58]), pp. 22-23",
     "DOCUMENTED_DISCREPANCY (cannot be resolved from the review alone): ref. [16] is listed at H = 136 m (Table 3) and 153 m (Table 6); "
     "ref. [58] at H = 288 m (Table 5) and 577.5 m (Table 7). Either the cited studies analysed several buildings or the review mistyped a "
     "height; the cited studies were not read. Refs. [15] and [21] list several heights by design (several buildings)", _ALR)
_add(_k + "discrepancy.table7_ref21_grouping", 1.0, "1", _AL, "Table 7, p. 23, row 11",
     "DOCUMENTED_DISCREPANCY: Table 7 groups ref. [21] (0.05/0.18/0.32) under 'minimize the structure weight', while ref. [21] appears in every "
     "other table under 'minimize the core base moment with drift under H/400'; the same first three locations recur in Tables 8-11 for [21] 'more rigid'", _ALR)

# ------------------------------------------------------------------ PEER TBI 2017 (L046) additions, 2026-12-05 (task 7): SUPPLEMENTARY_NOT_NBC, REFERENCE ONLY
# Chapters 3.6, 4, 5 and 6 read in full text; key pages viewed as images (ledger engineering/agent_edits/20261205_L046_tbi_2017.md).
# NBC 105:2025 governs the thesis; none of these replaces an NBC clause, load purpose (1.0D+1.0L gravity benchmark, Table 5-1 seismic weight)
# or the project's 8 matched Soil-C record pairs. US units are kept as printed where the clause is unit-specific.
_TP = "SUPPLEMENTARY_NOT_NBC DIRECT_PUBLISHED: "
_TR = "TBI reference (not NBC; not applied)"
_TB = "L046"  # _T is rebound to a number further up the module; use a dedicated name
for _n, _v, _u, _loc, _m in (
    ("damping.coeff_ft", 0.36, "1", "Eq. (4-1), p. 4-7", "zeta_critical = 0.36 / sqrt(H) with H = roof height above grade in feet (SLE)"),
    ("damping.coeff_m", 0.20, "1", "Sec. 4.2.7 text, p. 4-7", "coefficient replacing 0.36 when H is in metres"),
    ("damping.cap", 0.05, "1", "Eq. (4-1), p. 4-7", "upper bound on the additional modal or viscous damping fraction"),
    ("damping.mce_floor", 0.025, "1", "Sec. 4.2.7 text, p. 4-7", "for MCER shaking the Eq. (4-1) value need not be taken less than this"),
    ("damping.modal_period_ratio", 0.2, "1", "Sec. 4.2.7 commentary, p. 4-7", "modal damping applied from the fundamental mode up to modes with period > 0.2 T1"),
    ("gravity.D_factor", 1.0, "1", "Sec. 4.2.5 and 6.5, pp. 4-5, 6-5", "expected-gravity combination 1.0D + 0.5L in nonlinear analysis (NOT the thesis 1.0D+1.0L benchmark)"),
    ("gravity.L_factor", 0.5, "1", "Sec. 4.2.5 and 6.5, pp. 4-5, 6-5", "live-load factor of the expected-gravity combination"),
    ("gravity.L_fraction_heavy", 0.8, "1", "Sec. 4.2.5, p. 4-5", "L = 80 percent of unreduced live loads exceeding 100 psf"),
    ("gravity.L_fraction_other", 0.4, "1", "Sec. 4.2.5, p. 4-5", "L = 40 percent of other unreduced live loads"),
    ("gravity.heavy_threshold", 4.79, "kN/m2", "Sec. 4.2.5, p. 4-5 (100 psf printed as 4.79 kN/m2)", "live-load intensity threshold"),
    ("gravity.D0L_skip_live_over_dead", 0.25, "1", "Sec. 6.5 commentary, p. 6-5", "1.0D + 0.0L need not be run if total 0.5L <= 25 percent of total dead load ..."),
    ("gravity.D0L_skip_area_fraction", 0.75, "1", "Sec. 6.5 commentary, p. 6-5", "... and live load is below 100 psf over at least 75 percent of the structure"),
    ("torsion.mass_shift", 0.05, "1", "Sec. 4.2.5 commentary and 6.2.2, pp. 4-6, 6-2", "accidental centre-of-mass shift as a fraction of the plan dimension"),
    ("torsion.twisting_index_trigger", 1.2, "1", "Sec. 6.2.2, p. 6-2", "A*x = delta_max,ta / delta_max,t above which accidental torsion enters the MCER analyses"),
    ("records.mce_pairs_min", 11.0, "1", "Sec. 3.6, p. 3-9", "minimum horizontal record pairs per MCER-compatible target spectrum (as ASCE 7)"),
    ("records.sle_pairs_nonlinear", 7.0, "1", "Sec. 3.6, p. 3-9", "SLE record pairs when nonlinear response history analysis is used"),
    ("records.sle_pairs_linear", 3.0, "1", "Sec. 3.6, p. 3-9", "SLE record pairs when linear response history analysis is used"),
    ("records.mass_participation", 0.90, "1", "Sec. 3.6 commentary, p. 3-10, and Sec. 4.3.1, p. 4-9", "participating mass fraction for the relevant periods / RSA modes"),
    ("records.source_share_trigger", 0.20, "1", "Sec. 3.6, p. 3-10", "a source contributing more than 20 percent of the hazard gets its own records"),
    ("records.per_source_min", 5.0, "1", "Sec. 3.6, p. 3-10", "minimum records per significantly contributing source"),
    ("records.pulse_subset_min", 5.0, "1", "Sec. 3.6, p. 3-11", "minimum records in the pulse or no-pulse subset where pulses are considered"),
    ("records.rc3_suite_for_one_unacceptable", 20.0, "1", "Sec. 6.7.1, p. 6-6", "Risk Category III: one unacceptable response allowed only with at least 20 motions"),
    ("diaphragm.rigid_span_depth_max", 3.0, "1", "Sec. 4.2.4, p. 4-4", "concrete diaphragms may be rigid only if span-to-depth ratio < 3 (and other conditions)"),
    ("steel.fye_factor.plate_A36", 1.3, "1", "Table 4-2 (plates), p. 4-22", "Fye / Fy, A36 plates"),
    ("steel.fue_factor.plate_A36", 1.2, "1", "Table 4-2 (plates), p. 4-22", "Fue / Fu, A36 plates"),
    ("steel.fye_factor.plate_A572_Gr50_55", 1.1, "1", "Table 4-2 (plates), p. 4-22", "Fye / Fy, A572 Grade 50, 55 plates"),
    ("steel.fue_factor.plate_A572_Gr50_55", 1.2, "1", "Table 4-2 (plates), p. 4-22", "Fue / Fu, A572 Grade 50, 55 plates"),
    ("stiff.coupling_beam.flexural_coeff", 0.07, "1", "Table 4-3, p. 4-24", "coupling beam flexural stiffness 0.07 (l/h) EcIg (service and MCER)"),
    ("stiff.coupling_beam.flexural_cap", 0.3, "1", "Table 4-3, p. 4-24", "cap: coupling beam flexural stiffness <= 0.3 EcIg"),
    ("stiff.coupling_beam.axial", 1.0, "1", "Table 4-3, p. 4-24", "coupling beam axial stiffness x EcAg"),
    ("stiff.coupling_beam.shear", 0.4, "1", "Table 4-3, p. 4-24", "coupling beam shear stiffness x EcAg"),
    ("stiff.composite_EI_trans_EcIg_coeff", 0.2, "1", "Table 4-3 footnote 2, p. 4-24", "(EI)trans = EcIg/5 + EsIs per ACI 318"),
    ("wall.Vne_coeff", 1.5, "1", "Eq. (4-2), p. 4-29", "Vne = 1.5 Acv (2 lambda sqrt(f'ce) + rho_t fye), psi units"),
    ("wall.Vne_conc_coeff", 2.0, "1", "Eq. (4-2), p. 4-29", "concrete term coefficient (psi units)"),
    ("wall.Vne_cap_coeff", 15.0, "1", "Eq. (4-2), p. 4-29", "Vne <= 15 Acv sqrt(f'ce) (psi units)"),
    ("wall.Vne_hw_lw_min", 2.0, "1", "Sec. 4.6.5.6, p. 4-29", "Eq. (4-2) applies for hw/lw >= 2 ..."),
    ("wall.Vne_eps_c_max", 0.005, "1", "Sec. 4.6.5.6, p. 4-29", "... with mean maximum concrete compressive strain <= 0.005 ..."),
    ("wall.Vne_eps_s_max", 0.01, "1", "Sec. 4.6.5.6, p. 4-29", "... and mean maximum rebar tensile strain <= 0.01"),
    ("wall.panel_conc_coeff", 3.0, "1", "Eq. (4-3), p. 4-29", "panel zone Vne = Acv (3 lambda sqrt(f'ce) + rho_t fye) (psi units)"),
    ("wall.panel_cap_coeff", 25.0, "1", "Eq. (4-3), p. 4-29", "panel zone Vne <= 25 Acv sqrt(f'ce) (psi units)"),
    ("wall.gauge_over_lw_max", 0.5, "1", "Sec. 4.6.5.6 commentary, p. 4-29", "strain gauge length about one storey height but not more than lw/2"),
    ("sle.return_period", 43.0, "1", "Sec. 5.3, p. 5-2", "minimum SLE return period in years (50 percent in 30 years)"),
    ("sle.drift_limit", 0.005, "1", "Sec. 5.6.1, p. 5-5", "SLE story drift limit (0.5 percent of story height)"),
    ("sle.dcr_deformation", 1.5, "1", "Sec. 5.7.1, p. 5-6", "linear SLE demand-to-capacity limit, deformation-controlled actions"),
    ("sle.dcr_force", 1.0, "1", "Sec. 5.7.2, p. 5-6", "linear SLE demand-to-capacity limit, force-controlled actions"),
    ("sle.dcr_deformation_rc3", 1.2, "1", "Sec. 5.7.2 commentary, p. 5-7", "optional Risk Category III value 1.5/1.25"),
    ("mce.mean_transient_drift", 0.03, "1", "Sec. 6.7.2, p. 6-7", "mean of peak transient story drift ratios per suite must not exceed this"),
    ("mce.mean_residual_drift", 0.01, "1", "Sec. 6.7.3, p. 6-7", "mean of residual story drift ratios must not exceed this"),
    ("mce.median_multiplier_unacceptable", 1.2, "1", "Sec. 6.6 exception, p. 6-5", "with an unacceptable response use 120 percent of the suite median"),
    ("mce.eq61_D_factor", 1.2, "1", "Eqs. (6-1), (6-3), pp. 6-9, 6-10", "dead-load factor (plus 0.2 SMS)"),
    ("mce.eq61_vertical_coeff", 0.2, "1", "Eqs. (6-1)-(6-4), pp. 6-9, 6-10", "0.2 SMS D vertical term"),
    ("mce.eq62_D_factor", 0.9, "1", "Eqs. (6-2), (6-4), pp. 6-9, 6-10", "dead-load factor (minus 0.2 SMS)"),
    ("mce.eq63_QT_factor", 1.3, "1", "Eq. (6-3), p. 6-10", "load factor on (QT - Qns) times Ie"),
    ("mce.phi_s_ordinary", 0.9, "1", "Table 6-1, p. 6-12", "seismic resistance factor, ordinary force-controlled element"),
    ("mce.phi_s_noncritical", 1.0, "1", "Table 6-1, p. 6-12", "seismic resistance factor, noncritical force-controlled element"),
    ("mce.cov_record_to_record", 0.3, "1", "Sec. 6.8.3 commentary, p. 6-11", "COV of record-to-record demand assumed in setting 1.3"),
    ("mce.cov_mean_demand", 0.2, "1", "Sec. 6.8.3 commentary, p. 6-11", "additional uncertainty of the calculated mean demand"),
    ("mce.avg_phi", 0.85, "1", "Sec. 6.8.3 commentary, p. 6-11", "average resistance factor assumed in the derivation"),
    ("mce.cov_resistance", 0.15, "1", "Sec. 6.8.3 commentary, p. 6-11", "COV in resistance"),
    ("mce.Rne_over_Rn", 1.1, "1", "Sec. 6.8.3 commentary, p. 6-11", "mean expected / nominal resistance assumed"),
    ("mce.example.phi_wall_shear", 0.75, "1", "Sec. 6.8.3 commentary example, pp. 6-11, 6-12", "ACI 318-14 phi for wall shear (critical action)"),
    ("mce.example.Rne_over_Rnexp", 1.5, "1", "Sec. 6.8.3 commentary example, p. 6-12", "Rne = 1.5 Rn,exp for walls with low strains (Sec. 4.6.5.6)"),
    ("mce.example.Rnexp_over_Rn", 1.15, "1", "Sec. 6.8.3 commentary example, p. 6-12", "Rn,exp about 1.15 Rn"),
    ("mce.example.B", 1.55, "1", "Sec. 6.8.3 commentary example, p. 6-12", "B = 0.9 (1.5)(1.15) = 1.55 as printed"),
    ("mce.example.phiB", 1.16, "1", "Sec. 6.8.3 commentary example, p. 6-12", "0.75 (1.55) = 1.16 as printed"),
    ("mce.example.QT_factor", 1.12, "1", "Sec. 6.8.3 commentary example, p. 6-12", "1.12 QT <= Vn as printed"),
):
    _add("tbi." + _n, _v, _u, _TB, _loc, _TP + _m, _TR)
for _comp, (_svc, _nl) in {"transfer_diaphragm_nonPT": ((0.5, 0.5, 0.4), (0.25, 0.25, 0.1)), "transfer_diaphragm_PT": ((0.8, 0.8, 0.4), (0.5, 0.5, 0.2)),
                           "mat_in_plane": ((0.8, 0.8, 0.8), (0.5, 0.5, 0.5))}.items():
    for _level, _vals in (("service", _svc), ("nonlinear", _nl)):
        for _mode, _v in zip(("axial", "flexural", "shear"), _vals):
            _add(f"tbi.stiff.{_comp}.{_level}.{_mode}", _v, "1", _TB, "Table 4-3, p. 4-24", _TP + f"{_comp} {_mode} stiffness factor, {_level} model", _TR)
_add("tbi.stiff.mat_out_of_plane.service.flexural", 0.8, "1", _TB, "Table 4-3, p. 4-24", _TP + "mat out-of-plane flexural factor x EcIg, service", _TR)
_add("tbi.stiff.mat_out_of_plane.nonlinear.flexural", 0.5, "1", _TB, "Table 4-3, p. 4-24", _TP + "mat out-of-plane flexural factor x EcIg, MCER", _TR)

# ------------------------------------------------------------------ Task 9 (plan 2), 2026-12-05: L062, L063, L064, L024, L025, L011, L015, L016, L006 additions
# REFERENCE ONLY. Ledgers engineering/agent_edits/20261205_<ID>_*.md list the pages opened. Nothing here is read by the building model; no default changed.
# The OpenSees framework overview paper of this task was read in full and registers nothing (software-framework paper, no printed value cited by the repo).
_DP, _DD, _DX = "DIRECT_PUBLISHED: ", "DERIVED_FROM_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: "
_SEC = "DIRECT_PUBLISHED (secondary reprint of another model, REFERENCE_ONLY): "

# L062 Heo and Kunnath 2008, 14WCEE paper 05-01-0125 (8 pp., all read). 12-storey RC frame, material-model sensitivity.
_HK = "L062"
for _n, _v, _u, _loc, _m in (
    ("eq2_1.c_root", 2.254, "1", "Eq. (2.1), p. 2", _SEC + "Mander et al. (1988) f'cc/f'co = 2.254 sqrt(1 + 7.94 fL/f'co) - 2 fL/f'co - 1.254: root coefficient"),
    ("eq2_1.c_inner", 7.94, "1", "Eq. (2.1), p. 2", _SEC + "coefficient inside the root"),
    ("eq2_1.c_linear", 2.0, "1", "Eq. (2.1), p. 2", _SEC + "coefficient of the linear term"),
    ("eq2_1.c_const", 1.254, "1", "Eq. (2.1), p. 2", _SEC + "constant term"),
    ("eq2_2.hoshikuma_circular", 3.83, "1", "Eq. (2.2), p. 2", _SEC + "Hoshikuma et al. (1997) f'cc/f'co = 1 + 3.83 rho_s fyh/f'co, circular section (no repo consumer)"),
    ("eq2_2.hoshikuma_square", 0.73, "1", "Eq. (2.2), p. 2", _SEC + "Hoshikuma et al. (1997) f'cc/f'co = 1 + 0.73 rho_s fyh/f'co, square section (no repo consumer)"),
    ("fig1a.E0_factor", 2.0, "1", "Fig. 1(a), p. 3", _DP + "initial modulus of the OpenSees base concrete curve E0 = 2 f'c / eps_c0"),
    ("frame.storeys", 12.0, "1", "Sec. 3, Table 3.1, p. 4", _DP + "storeys of the IBC-2000 moment frame"),
    ("frame.bays", 5.0, "1", "Table 3.1, p. 4", _DP + "bays"),
    ("frame.bay_width", 24.0, "ft", "Table 3.1, p. 4", _DP + "bay width"),
    ("frame.storey_height", 12.0, "ft", "Table 3.1, p. 4", _DP + "storey height"),
    ("model.cover_fibres", 3.0, "1", "Sec. 3.1, p. 4", _DP + "fibres in each cover region"),
    ("model.core_fibre_size", 10.0, "mm", "Sec. 3.1, p. 4", _DP + "uniform core fibre size"),
    ("model.steel02_b_base", 0.01, "1", "Sec. 3.3.1, p. 5", _DP + "Steel02 post-yield stiffness ratio in Figs. 3-4"),
    ("model.steel02_b_alt", 0.02, "1", "Sec. 3.3.1, p. 5; Fig. 4(a)", _DP + "re-run post-yield ratio giving a significant change in demand"),
    ("model.roof_drift_target", 0.02, "1", "Sec. 3.2, p. 4", _DP + "records scaled to give roof drift of about 2 percent"),
    ("model.simulations_per_record", 9.0, "1", "Sec. 3.2, p. 4", _DP + "nine simulations per record, one per concrete/steel material-model combination "
     "(merge 2026-12-06: was heo2008.simulations_per_record, re-checked on p. 4)"),
    ("result.peak_drift_change_record", 0.5, "1", "Sec. 3.3.1, p. 6 (Fig. 5b)", _DP + "peak demand change 'as much as 50%' when the record changes"),
    ("result.concrete02_vs_01_increase", 0.6, "1", "Sec. 3.3.1, p. 6 (Fig. 5c)", _DP + "Concrete02 demands about 60 percent higher at floors 5-6 THAN THE REFERENCE MODEL "
     "(the key name says 'vs 01', but the comparison base is the reference model; Concrete01 gives even higher differences at floors 8-9). Name kept for compatibility"),
    ("element.ip_low", 4.0, "1", "Sec. 3.3.1 (element models), p. 7", _DP + "integration points, distributed-plasticity base case"),
    ("element.ip_high", 7.0, "1", "Sec. 3.3.1 (element models), p. 7", _DP + "integration points, upper sensitivity case"),
    ("element.hinge_fraction", 0.1, "1", "Sec. 3.3.1 (element models), p. 7", _DP + "alternative plastic-hinge length, 10 percent of element length"),
):
    _add("heo2008." + _n, _v, _u, _HK, _loc, _m, "C05 context")
for _i, (_pga, _sf) in enumerate(((0.66, 2.0), (0.49, 2.0), (0.46, 2.0), (0.84, 1.0), (0.45, 1.3), (0.45, 1.5), (0.42, 1.2), (0.62, 2.0)), start=1):
    _add(f"heo2008.table3_2.EQ{_i}.pga", _pga, "g", _HK, "Table 3.2, p. 5", _DP + f"unscaled PGA of record EQ{_i}", "context")
    _add(f"heo2008.table3_2.EQ{_i}.scale", _sf, "1", _HK, "Table 3.2, p. 5", _DP + f"scale factor of record EQ{_i}", "context")

# L063 Bilgin and Plaku 2024, SDHM 18(3):197-222, doi:10.32604/sdhm.2024.048645 (26 pp., all read; equation pages imaged at 110 dpi).
_BP = "L063"
for _n, _v, _u, _loc, _m in (
    ("kp.eq9.num_const", 3.0, "1", "Eq. (9), p. 201", _SEC + "modified Kent-Park eps50u = (3 + 0.29 f'c)/(145 f'c - 1000), f'c in MPa"),
    ("kp.eq9.num_coeff", 0.29, "1", "Eq. (9), p. 201", _SEC + "coefficient of f'c in the numerator"),
    ("kp.eq9.den_coeff", 145.0, "1", "Eq. (9), p. 201", _SEC + "coefficient of f'c in the denominator"),
    ("kp.eq9.den_const", 1000.0, "1", "Eq. (9), p. 201", _SEC + "constant in the denominator"),
    ("kp.eq10.coeff", 0.75, "1", "Eq. (10), p. 201", _SEC + "eps50h = (3/4) rho_s sqrt(b''/sh)"),
    ("kp.eq11.coeff", 0.8, "1", "Eq. (11), p. 201", _SEC + "eps20c = 0.8/Z + 0.002 K"),
    ("kp.residual", 0.2, "1", "Eqs. (5), (12), pp. 201", _SEC + "residual 0.2 K f'c"),
    ("sr.eq17.factor", 5.0, "1", "Eq. (17), p. 202", _SEC + "Saatcioglu-Razvi eps_cc = eps_co (1 + 5K)"),
    ("sr.eq18.eps_co", 0.002, "1", "Eq. (18), p. 202", _SEC + "eps_co = 0.002"),
    ("sr.eq21.k1_coeff", 6.7, "1", "Eq. (21), p. 202 (image)", _SEC + "k1 = 6.7 (f'l)^-0.17 (the text layer drops the minus sign; the page image shows it)"),
    ("sr.eq21.k1_exponent", -0.17, "1", "Eq. (21), p. 202 (image)", _SEC + "exponent of k1"),
    ("sr.eq23.k2_coeff", 0.26, "1", "Eq. (23), p. 202", _SEC + "k2 = 0.26 sqrt((bc/s)(bc/sl)(1/fl))"),
    ("sr.eq27.coeff", 260.0, "1", "Eq. (27), p. 203", _SEC + "eps85c = 260 rho_sh eps_cc + eps85u"),
    ("mander.eq32.cyl_over_cube", 0.8, "1", "Eq. (32), p. 204", _SEC + "f'c = 0.8 fck (cylinder over cube, as printed)"),
    ("mander.eq34.eps_co", 0.002, "1", "Eq. (34), p. 204", _SEC + "eps_cc = 0.002 [1 + 5 (f'cc/f'c - 1)]"),
    ("mander.eq34.factor", 5.0, "1", "Eq. (34), p. 204", _SEC + "factor 5 in eps_cc"),
    ("mander.eq36.Ec_coeff", 5000.0, "1", "Eq. (36), p. 204", _SEC + "Ec = 5000 sqrt(f'c), MPa"),
    ("table1.hoshikuma.square", 0.73, "1", "Table 1, p. 200 (image)", _SEC + "Hoshikuma f'cc = fuc [1 + 0.73 rho_s fy/fuc]"),
    ("table1.cusson.coeff", 2.1, "1", "Table 1, p. 200 (image)", _SEC + "Cusson et al. peak stress printed fuc + 2.1 (fl/fuc)^0.7"),
    ("table1.cusson.exponent", 0.7, "1", "Table 1, p. 200 (image)", _SEC + "exponent of fl/fuc in that row"),
    ("table1.assa.coeff", 3.36, "1", "Table 1, p. 200 (image)", _SEC + "Assa et al. f'cc = fuc [1 + 3.36 fl/fuc]"),
    ("case.floor_height", 2.8, "m", "Tables 7-8, pp. 210, 215", _DP + "storey height, 4- and 7-storey frames"),
    ("case.bay_x", 4.0, "m", "Tables 7-8", _DP + "bay width, x"),
    ("case.bay_y", 3.0, "m", "Tables 7-8", _DP + "bay width, y"),
    ("case4.floors", 4.0, "1", "Table 7, p. 210", _DP + "storeys, first frame"),
    ("case7.floors", 7.0, "1", "Table 8, p. 215", _DP + "storeys, second frame"),
    ("case4.weight", 6830.04, "kN", "Table 7, p. 210", _DP + "frame weight, 4-storey"),
    ("case7.weight", 15100.96, "kN", "Table 8, p. 215", _DP + "frame weight, 7-storey"),
    ("case.cover", 25.0, "mm", "Tables 7-8", _DP + "concrete cover"),
    ("case.fc_nominal", 16.0, "MPa", "Tables 7-8", _DP + "concrete grade, cases x.1 and x.3"),
    ("case.fc_low", 10.0, "MPa", "Tables 7-8", _DP + "concrete grade, cases x.2 and x.4"),
    ("case.fy", 220.0, "MPa", "Tables 7-8", _DP + "steel grade"),
    ("case.s_close", 100.0, "mm", "Tables 7-8", _DP + "stirrup spacing, cases x.1 and x.4"),
    ("case.s_wide", 250.0, "mm", "Tables 7-8", _DP + "stirrup spacing, cases x.2 and x.3"),
    ("case4.T_x", 0.55409, "s", "Sec. 8.1, p. 215", _DP + "period x, 4-storey"),
    ("case4.T_y", 0.54321, "s", "Sec. 8.1, p. 215", _DP + "period y, 4-storey"),
    ("case7.T_x", 0.76456, "s", "Sec. 8.2, p. 216", _DP + "period x, 7-storey"),
    ("case7.T_y", 0.75352, "s", "Sec. 8.2, p. 216", _DP + "period y, 7-storey"),
    ("case.target_drift", 0.04, "1", "Secs. 8.1-8.2", _DP + "pushover target displacement as a fraction of frame height"),
    ("case4.target_disp", 448.0, "mm", "Sec. 8.1, p. 215", _DP + "target displacement, 4-storey"),
    ("case7.target_disp", 784.0, "mm", "Sec. 8.2, p. 216", _DP + "target displacement, 7-storey"),
    ("case4.column_axial", 358.0, "kN", "Sec. 8.1, p. 211", _DP + "axial force on the ground-floor C250x500 column"),
    ("case4.shear_span.beam_xz", 0.85, "m", "Sec. 8.1, p. 211", _DP + "average beam shear span, xz"),
    ("case4.shear_span.beam_yz", 0.70, "m", "Sec. 8.1, p. 211", _DP + "average beam shear span, yz"),
    ("case4.shear_span.col_ground", 1.91, "m", "Sec. 8.1, p. 211", _DP + "column shear span, ground floor"),
    ("case4.shear_span.col_1_2", 1.44, "m", "Sec. 8.1, p. 211", _DP + "column shear span, first and second floors"),
    ("case4.shear_span.col_3", 1.50, "m", "Sec. 8.1, p. 211", _DP + "column shear span, third floor"),
    ("discrepancy.eq19_strain_equals_stress", 0.2, "1", "Eq. (19), p. 202", _DX + "printed eps20c = 0.2 f'cc equates a strain with a stress (should read: strain at which the stress falls to 0.2 f'cc)"),
    ("discrepancy.eq29_strain_equals_stress", 0.85, "1", "Eq. (29), p. 203", _DX + "printed eps85c = 0.85 f'cc, same dimensional slip as Eq. (19)"),
    ("discrepancy.table1_cusson_missing_fuc", 2.1, "1", "Table 1, p. 200", _DX + "printed fuc + 2.1 (fl/fuc)^0.7 adds a dimensionless term to a stress; L064 Eq. (4) prints a different Cusson-Paultre law (1 + 5.0 fl/f'c); primary paper not read, neither adopted"),
):
    _add("bilgin2024." + _n, _v, _u, _BP, _loc, _m, "C05 C06 C07 context")
for _pt, _a, _b, _c, _d in (("before_cracking", 39.73, 0.000713, 32.56, 0.000713), ("cracking", 39.73, 0.000713, 32.56, 0.000668),
                            ("yield", 219.61, 0.008434, 220.32, 0.006000), ("ultimate", 205.01, 0.031003, 219.28, 0.036500)):
    _add(f"bilgin2024.table4.no_comp.{_pt}.M", _a, "kN*m", _BP, "Table 4, p. 206", _DP + f"moment, {_pt}, no compression bars (Kent-Park example)", "context")
    _add(f"bilgin2024.table4.no_comp.{_pt}.phi", _b, "1/m", _BP, "Table 4, p. 206", _DP + f"curvature, {_pt}, no compression bars", "context")
    _add(f"bilgin2024.table4.comp.{_pt}.M", _c, "kN*m", _BP, "Table 4, p. 206", _DP + f"moment, {_pt}, with compression bars", "context")
    _add(f"bilgin2024.table4.comp.{_pt}.phi", _d, "1/m", _BP, "Table 4, p. 206", _DP + f"curvature, {_pt}, with compression bars", "context")

# L064 Pham 2026, DTU J. Sci. Technol. 02(75):56-70 (15 pp., all read; equation page imaged at 100 dpi). One square column, monotonic only.
_PH = "L064"
for _n, _v, _u, _loc, _m in (
    ("eq3.mander_ecu_coeff", 0.2, "1", "Eq. (3), p. 61 (image)", _DX + "printed 'Mander' ultimate strain eps_cu = eps_cc (1 + 0.2 fl,eff/f'c); Mander et al. 1988 (L031) uses the energy balance (mander_confinement.ultimate_strain_energy_balance), not this rule"),
    ("eq4.cusson_fcc_coeff", 5.0, "1", "Eq. (4), p. 61 (image)", _SEC + "Cusson-Paultre as printed here: f'cc = f'c (1 + 5.0 fl,eff/f'c) (differs from L063 Table 1)"),
    ("eq5.cusson_ecc_coeff", 7.5, "1", "Eq. (5), p. 61", _SEC + "eps_cc = eps_co (1 + 7.5 fl,eff/f'c)"),
    ("eq6.cusson_ecu_coeff", 1.4, "1", "Eq. (6), p. 61", _SEC + "eps_cu = eps_cc (1 + 1.4 fl,eff/f'c)"),
    ("eq7.attard_fcc_coeff", 4.1, "1", "Eq. (7), p. 62", _SEC + "Attard-Setunge as printed here: f'cc = f'c (1 + 4.1 fl,eff/f'c) (L070 primary eqs. not compared)"),
    ("eq8.attard_ecc_coeff", 7.5, "1", "Eq. (8), p. 62", _SEC + "eps_cc = eps_co (1 + 7.5 fl,eff/f'c)"),
    ("eq9.attard_ecu_coeff", 1.5, "1", "Eq. (9), p. 62", _SEC + "eps_cu = eps_cc (1 + 1.5 fl,eff/f'c)"),
    ("model.height", 1.0, "m", "Sec. 3, p. 63", _DP + "cantilever column height"),
    ("model.section", 300.0, "mm", "Sec. 3, p. 63", _DP + "square section side"),
    ("model.e_over_L", 0.1, "1", "Sec. 3, p. 63", _DP + "constant eccentricity ratio"),
    ("model.n_0", 0.0, "1", "Sec. 3, p. 63", _DP + "axial-load ratio n = P/(f'c Ag), case 1"),
    ("model.n_1", 0.1, "1", "Sec. 3, p. 63", _DP + "case 2"),
    ("model.n_2", 0.4, "1", "Sec. 3, p. 63", _DP + "case 3"),
    ("model.n_3", 0.7, "1", "Sec. 3, p. 63", _DP + "case 4"),
    ("model.concrete_fibres", 100.0, "1", "Sec. 3, p. 63", _DP + "concrete fibres"),
    ("model.bars", 4.0, "1", "Sec. 3, p. 63", _DP + "longitudinal bars"),
    ("model.integration_points", 5.0, "1", "Sec. 3, p. 63", _DP + "Gauss-Lobatto points"),
    ("model.normdispincr_tol", 1e-7, "1", "Sec. 3, p. 63", _DP + "NormDispIncr tolerance"),
    ("model.steel_grade", 400.0, "MPa", "Sec. 3, p. 63", _DP + "Steel02 Grade-400 properties"),
    ("result.peak_gain_low", 0.55, "1", "Sec. 4.1, p. 64; Sec. 5", _DP + "confined peak force gain over unconfined at n = 0, lower"),
    ("result.peak_gain_high", 0.70, "1", "Sec. 4.1, p. 64; Sec. 5", _DP + "upper"),
    ("result.peak_force_confined_low", 4200.0, "kN", "Sec. 4.1, p. 64", _DP + "confined peak force range, lower"),
    ("result.peak_force_confined_high", 5000.0, "kN", "Sec. 4.1, p. 64", _DP + "upper"),
    ("result.peak_force_unconfined", 3000.0, "kN", "Sec. 4.1, p. 64", _DP + "unconfined peak force (approximately)"),
    ("result.core_stress_low", 45.0, "MPa", "Sec. 4.1, p. 64", _DP + "confined core stress range, lower"),
    ("result.core_stress_high", 55.0, "MPa", "Sec. 4.1, p. 64", _DP + "upper"),
    ("result.unconfined_stress", 32.0, "MPa", "Sec. 4.1, p. 64", _DP + "unconfined peak stress (~32 MPa)"),
    ("result.Ksec_confined_low", 0.30, "1", "Sec. 4.2, p. 65", _DP + "Ksec/K0 at 3-4 permille, confined, low n, lower"),
    ("result.Ksec_confined_high", 0.45, "1", "Sec. 4.2, p. 65", _DP + "upper"),
    ("result.Ksec_unconfined", 0.20, "1", "Sec. 4.2, p. 65", _DP + "unconfined"),
    ("result.strength_index_low", 1.35, "1", "Sec. 4.4, p. 68", _DP + "strength enhancement index, Samani-Attard"),
    ("result.strength_index_high", 1.70, "1", "Sec. 4.4, p. 68", _DP + "strength enhancement index, Cusson-Paultre"),
    ("result.strain_index_mander", 3.0, "1", "Sec. 4.4, p. 68", _DP + "ultimate strain enhancement index, Mander (~3)"),
    ("result.strain_index_high_low", 12.0, "1", "Sec. 4.4, p. 68", _DP + "Cusson-Paultre / Attard-Setunge, lower"),
    ("result.strain_index_high_high", 13.0, "1", "Sec. 4.4, p. 68", _DP + "upper"),
    ("threshold.flexure_n", 0.1, "1", "Sec. 1, p. 58; Sec. 5", _DP + "n at or below 0.1: bending-dominant / full confinement benefit"),
    ("threshold.crushing_n_intro", 0.6, "1", "Sec. 1, p. 58", _DP + "n above about 0.6: rapid crushing (introduction)"),
    ("threshold.compression_n_concl", 0.7, "1", "Sec. 5, p. 69", _DP + "n at or above 0.7: compression-controlled (conclusions; the intro says 0.6)"),
    ("discrepancy.peak_gain_from_forces", 4200.0 / 3000.0 - 1.0, "1", "Sec. 4.1, p. 64", _DX + "the printed confined forces 4200-5000 kN against ~3000 kN give 40-67 percent, not the printed 55-70 percent at the lower end"),
):
    _add("pham2026." + _n, _v, _u, _PH, _loc, _m, "C05 C06 C07 context")

# L024 Zhou and Li 2013, Struct. Design Tall Spec. Build., doi:10.1002/tal.1098 (17 pp., all read). SAP2000 model of an 8-storey 7.2 m steel
# model with fixed or viscous-damped outriggers (the Guangzhou University shaking-table specimen); NOT a calibration of the thesis dampers.
_ZL = "L024"
for _n, _v, _u, _loc, _m in (
    ("model.storeys", 8.0, "1", "Sec. 2.1, p. 4", _DP + "storeys"),
    ("model.storey_height", 900.0, "mm", "Sec. 2.1, p. 4", _DP + "storey height"),
    ("model.height", 7200.0, "mm", "Sec. 2.1, p. 4", _DP + "total height"),
    ("model.plan_x", 1600.0, "mm", "Sec. 2.1, p. 4", _DP + "plan dimension X"),
    ("model.plan_y", 400.0, "mm", "Sec. 2.1, p. 4", _DP + "plan dimension Y"),
    ("model.core_x", 200.0, "mm", "Sec. 2.1, p. 4", _DP + "box core X"),
    ("model.core_t", 8.0, "mm", "Sec. 2.1, p. 4", _DP + "core thickness"),
    ("model.column_b", 50.0, "mm", "Sec. 2.1, p. 4", _DP + "box column side"),
    ("model.column_t", 5.0, "mm", "Sec. 2.1, p. 4", _DP + "box column thickness"),
    ("model.slab_t", 12.0, "mm", "Sec. 2.1, p. 4", _DP + "slab thickness"),
    ("model.added_mass", 280.0, "kg", "Sec. 2.1, p. 4", _DP + "additional mass on each slab"),
    ("model.fy_Q345", 345.0, "MPa", "Sec. 2.1, p. 5", _DP + "Q345 yield strength"),
    ("model.outrigger_storey_low", 4.0, "1", "Sec. 2.1, p. 5", _DP + "outrigger storey"),
    ("model.outrigger_storey_high", 8.0, "1", "Sec. 2.1, p. 5", _DP + "outrigger storey"),
    ("damper.C_printed_N_per_mps_alpha", 10000.0, "N/(m/s)^a", "Sec. 2.1, p. 5", _DP + "F = 10000 v^0.2: C = 10000 N/(m/s)^0.2 as printed; held in the SI velocity basis kN/(m/s)^a (= 10), cross-basis value in the derived key (merge 2026-12-06: was stored dimensionless; canonical for the former zhou2013.device.C)"),
    ("damper.alpha", 0.2, "1", "Sec. 2.1, p. 5", _DP + "damping exponent"),
    ("damper.C", 10.0 / 1000.0 ** 0.2, "kN/(mm/s)^a", "Sec. 2.1, p. 5", _DD + "10000 N/(m/s)^0.2 = 10 kN/(m/s)^0.2 = 10/1000^0.2 kN/(mm/s)^0.2"),
    ("rs.damping_minor", 0.04, "1", "Sec. 3, p. 6", _DP + "structural damping ratio, minor earthquake"),
    ("rs.damping_major", 0.05, "1", "Sec. 3, p. 6", _DP + "major earthquake"),
    ("rs.alpha_max_minor", 0.086, "1", "Sec. 3, p. 6", _DP + "maximum seismic coefficient, intensity 7, minor (GB 50011)"),
    ("rs.alpha_max_major", 0.500, "1", "Sec. 3, p. 6", _DP + "major"),
    ("rs.Tg_minor", 0.45, "s", "Sec. 3, p. 6", _DP + "characteristic period, minor"),
    ("rs.Tg_major", 0.50, "s", "Sec. 3, p. 6", _DP + "major"),
    ("rs.base_shear", 3484.08, "N", "Sec. 3 and Table 4, p. 10", _DP + "response-spectrum base shear X, minor"),
    ("pga.minor", 0.035, "g", "Sec. 4, p. 10", _DP + "minor-earthquake PGA"),
    ("pga.moderate", 0.1, "g", "Sec. 4, p. 10", _DP + "moderate"),
    ("pga.major", 0.22, "g", "Sec. 4, p. 10", _DP + "major"),
    ("pga.mega", 0.4, "g", "Sec. 4, p. 10", _DP + "mega"),
    ("simqke.AMOR", 0.04, "1", "Sec. 3.2, p. 7", _DP + "damping of the target spectrum"),
    ("simqke.DUR", 40.0, "s", "Sec. 3.2, p. 7", _DP + "total duration"),
    ("table8.add_damping_major", 0.0262, "1", "Table 8, p. 16", _DP + "average additional damping ratio at 0.22 g (printed 2.62 percent)"),
    ("table8.add_damping_mega", 0.0369, "1", "Table 8, p. 16", _DP + "at 0.4 g (printed 3.69 percent)"),
    ("code.add_damping_cap", 0.25, "1", "Sec. 4.4, p. 14", _DP + "Chinese-code upper limit of additional damping ratio (25 percent)"),
    ("code.drift_limit_150m_denominator", 800.0, "1", "Sec. 1, p. 2", _DP + "elastic drift limit 1/800 for a 150 m RC frame-core wall (minor earthquake)"),
    ("ref.manila.supp_damping_low", 0.052, "1", "Sec. 1, p. 2", "DIRECT_PUBLISHED (secondary, REFERENCE_ONLY): St Francis Shangri-la, 100-year wind supplemental damping, lower"),
    ("ref.manila.supp_damping_high", 0.112, "1", "Sec. 1, p. 2", "DIRECT_PUBLISHED (secondary, REFERENCE_ONLY): upper"),
    ("discrepancy.table5_sign", 0.0, "1", "Table 5 header, p. 11", _DX + "header defines effect = (with - without)/without, yet reductions at 0.22 g and 0.4 g are printed positive (magnitudes); Table 6 drift columns are headed '(g)'. "
     "DIRECTION (cleanup 2026-12-06): every Table 5/6 effect is stored as a magnitude. At 0.035 g the dampers INCREASE peak accelerations (storeys 2-8) and "
     "drifts (all storeys, e.g. 1/2208 vs 1/2491); at 0.1 g accelerations increase at storeys 2-3 and decrease above, drifts increase at every storey; "
     "at 0.22 g and 0.4 g responses decrease. The per-cell direction is in each effect key's meaning"),
):
    _add("zhou2013." + _n, _v, _u, _ZL, _loc, _m, "D01 D02 context")
for _i, (_a, _b, _c) in enumerate(((0.485, 0.667, "translation X"), (0.435, 0.440, "translation Y"), (0.128, 0.129, "torsion")), start=1):
    _add(f"zhou2013.table1.mode{_i}.T_fixed", _a, "s", _ZL, "Table 1, p. 6", _DP + f"period without dampers, {_c}", "context")
    _add(f"zhou2013.table1.mode{_i}.T_damped", _b, "s", _ZL, "Table 1, p. 6", _DP + f"period with dampers, {_c}", "context")
for _m_, _a, _b in ((1, 72, 68), (4, 15, 19), (7, 5, 6)):
    _add(f"zhou2013.table2.mode{_m_}.mass_fixed", _a / 100.0, "1", _ZL, "Table 2, p. 6", _DP + f"X modal mass ratio, mode {_m_}, fixed (printed percent)", "context")
    _add(f"zhou2013.table2.mode{_m_}.mass_damped", _b / 100.0, "1", _ZL, "Table 2, p. 6", _DP + f"damped (printed percent)", "context")
for _r, _v in (("ElCentro", 3846.62), ("Borrego", 2805.66), ("ChiChi", 3344.01), ("HectorMine", 3827.74), ("Alaska", 3749.74), ("No8", 3304.47), ("No9", 3343.80), ("Average", 3460.29)):
    _add(f"zhou2013.table4.{_r}.base_shear", _v, "N", _ZL, "Table 4, p. 10", _DP + f"base shear at 0.035 g, {_r}", "context")
for _r, _v in (("ElCentro", 1.10), ("Borrego", 0.81), ("ChiChi", 0.96), ("HectorMine", 1.10), ("Alaska", 1.08), ("No8", 0.95), ("No9", 0.96), ("Average", 0.99)):
    _add(f"zhou2013.table4.{_r}.ratio", _v, "1", _ZL, "Table 4, p. 10", _DP + f"time-history / response-spectrum base shear, {_r}", "context")
_ZT5 = {"0.035": ((0.035, 0.035, 0.00), (0.045, 0.046, 2.22), (0.056, 0.059, 5.36), (0.066, 0.072, 9.09), (0.075, 0.085, 13.33), (0.084, 0.096, 14.29), (0.105, 0.117, 11.43), (0.127, 0.140, 10.24)),
        "0.1": ((0.100, 0.100, 0.00), (0.128, 0.130, 1.56), (0.159, 0.164, 3.14), (0.188, 0.189, 0.53), (0.213, 0.212, 0.47), (0.241, 0.239, 0.83), (0.299, 0.294, 1.67), (0.363, 0.354, 2.48)),
        "0.22": ((0.218, 0.218, 0.00), (0.265, 0.259, 2.26), (0.324, 0.313, 3.40), (0.379, 0.341, 10.03), (0.425, 0.362, 14.82), (0.492, 0.378, 23.17), (0.614, 0.443, 27.85), (0.735, 0.552, 24.90)),
        "0.4": ((0.396, 0.396, 0.00), (0.482, 0.465, 3.53), (0.589, 0.542, 7.98), (0.689, 0.570, 17.27), (0.772, 0.566, 26.68), (0.894, 0.577, 35.46), (1.117, 0.672, 39.84), (1.335, 0.906, 32.13))}
for _pga, _rows in _ZT5.items():
    for _s, (_a, _b, _e) in enumerate(_rows, start=1):
        _t = _pga.replace(".", "p")
        _add(f"zhou2013.table5.pga{_t}.s{_s}.acc_fixed", _a, "g", _ZL, "Table 5, p. 11", _DP + f"average peak acceleration, storey {_s}, PGA {_pga} g, without dampers", "context")
        _add(f"zhou2013.table5.pga{_t}.s{_s}.acc_damped", _b, "g", _ZL, "Table 5, p. 11", _DP + f"with dampers", "context")
        _dir = "dampers INCREASE acceleration" if _b > _a else ("dampers reduce acceleration" if _b < _a else "no change")
        _add(f"zhou2013.table5.pga{_t}.s{_s}.effect", _e / 100.0, "1", _ZL, "Table 5, p. 11", _DP + f"printed damping effect magnitude (percent); direction: {_dir}", "context")
_ZT6 = {"0.035": ((2491, 2208, 12.79), (1249, 1120, 11.54), (988, 872, 13.35), (939, 852, 10.22), (939, 842, 11.50), (892, 816, 9.27), (944, 886, 6.60), (1085, 1036, 4.78)),
        "0.1": ((871, 893, 2.47), (437, 450, 2.97), (346, 347, 0.31), (328, 334, 1.65), (328, 328, 0.14), (312, 319, 2.14), (330, 346, 4.59), (380, 403, 5.76)),
        "0.22": ((430, 539, 20.26), (215, 269, 20.12), (170, 207, 17.86), (160, 193, 17.19), (160, 188, 14.85), (152, 184, 17.36), (161, 196, 18.09), (185, 220, 15.89)),
        "0.4": ((236, 330, 28.45), (118, 162, 27.07), (93, 122, 23.77), (88, 110, 20.28), (88, 104, 15.85), (83, 101, 17.08), (88, 104, 14.95), (102, 111, 8.50))}
for _pga, _rows in _ZT6.items():
    for _s, (_a, _b, _e) in enumerate(_rows, start=1):
        _t = _pga.replace(".", "p")
        _add(f"zhou2013.table6.pga{_t}.s{_s}.drift_fixed_den", float(_a), "1", _ZL, "Table 6, p. 14", _DP + f"inter-storey drift 1/x, storey {_s}, PGA {_pga} g, without dampers (x stored)", "context")
        _add(f"zhou2013.table6.pga{_t}.s{_s}.drift_damped_den", float(_b), "1", _ZL, "Table 6, p. 14", _DP + "with dampers (x stored)", "context")
        _dir = "dampers INCREASE drift" if _b < _a else ("dampers reduce drift" if _b > _a else "no change")
        _add(f"zhou2013.table6.pga{_t}.s{_s}.effect", _e / 100.0, "1", _ZL, "Table 6, p. 14", _DP + f"printed damping effect magnitude (percent); direction: {_dir}", "context")
for _pga, _a, _b, _e in (("0.035", 3460.29, 3439.58, 0.60), ("0.1", 9886.83, 8459.37, 14.44), ("0.22", 19710.16, 14215.46, 27.88), ("0.4", 35836.54, 22027.80, 38.53)):
    _t = _pga.replace(".", "p")
    _add(f"zhou2013.table7.pga{_t}.V_fixed", _a, "N", _ZL, "Table 7, p. 15", _DP + f"average base shear, PGA {_pga} g, without dampers", "context")
    _add(f"zhou2013.table7.pga{_t}.V_damped", _b, "N", _ZL, "Table 7, p. 15", _DP + "with dampers", "context")
    _add(f"zhou2013.table7.pga{_t}.effect", _e / 100.0, "1", _ZL, "Table 7, p. 15", _DP + "printed damping effect (percent)", "context")

# L025 Lin, Chen and Chung 2023, EESD 52:1593-1616, doi:10.1002/eqe.3831 (24 pp., all read). Friction-damped outrigger, 9 m steel specimen;
# comparison/validation context only (friction, not viscous, dampers; steel, not RC).
_LC = "L025"
for _n, _v, _u, _loc, _m in (
    ("bench.storeys", 20.0, "1", "Sec. 2.1, p. 1595", _DP + "benchmark storeys"),
    ("bench.DL", 0.8, "1", "Sec. 2.1, p. 1595", _DP + "dead load, tonf/m2 (printed unit)"),
    ("bench.LL", 0.3, "1", "Sec. 2.1, p. 1595", _DP + "live load, tonf/m2 (printed unit)"),
    ("bench.floor_mass", 1280.0, "1", "Sec. 2.1, p. 1595", _DP + "mass per floor, tonf (printed unit)"),
    ("bench.fy_SM570", 420.0, "MPa", "Sec. 2.1, p. 1595", _DP + "SM570 yield strength"),
    ("bench.outrigger_span", 10.0, "m", "Sec. 2.1, p. 1596", _DP + "outrigger truss span"),
    ("bench.outrigger_depth", 7.2, "m", "Sec. 2.1, p. 1596", _DP + "outrigger truss depth"),
    ("bench.outrigger_stiffness", 1085.0, "kN/mm", "Sec. 2.1, p. 1596", _DP + "flexural stiffness of each outrigger"),
    ("bench.T1", 2.630, "s", "Sec. 2.1, p. 1596", _DP + "fundamental period without outrigger (OpenSees)"),
    ("bench.R", 4.0, "1", "Sec. 2.1, p. 1596", _DP + "response modification factor"),
    ("bench.Cs", 0.10, "1", "Sec. 2.1, p. 1596", _DP + "elastic design base shear coefficient"),
    ("bench.height", 72000.0, "mm", "Sec. 2.1, p. 1597 (Sl)", _DP + "benchmark height used in Sl"),
    ("spec.length", 5500.0, "mm", "Sec. 2.1, p. 1596", _DP + "specimen length NS"),
    ("spec.width", 520.0, "mm", "Sec. 2.1, p. 1596", _DP + "specimen width EW"),
    ("spec.height", 8650.0, "mm", "Sec. 2.1, p. 1597", _DP + "specimen height"),
    ("spec.storeys", 10.0, "1", "Sec. 2.1, p. 1597", _DP + "specimen storeys"),
    ("spec.floor_mass", 1.5, "1", "Sec. 2.1, p. 1597", _DP + "weight per floor, tonf (printed unit)"),
    ("spec.lead_block", 250.0, "kg", "Sec. 2.1, p. 1597", _DP + "lead block, four per floor (printed kfg)"),
    ("spec.T1", 0.395, "s", "Sec. 2.1, p. 1597", _DP + "fundamental period (OpenSees)"),
    ("scale.Sl", 0.12, "1", "Sec. 2.1, p. 1597", _DP + "length scale (8650/72000)"),
    ("scale.Sm", 0.00059, "1", "Sec. 2.1, p. 1597", _DP + "mass scale (1.5/2/1280)"),
    ("scale.Sa", 4.0, "1", "Sec. 2.1, p. 1597", _DP + "acceleration scale"),
    ("scale.ST", 0.173, "1", "Eq. (1), p. 1597", _DP + "required period scale"),
    ("scale.T_ratio", 0.15, "1", "Sec. 2.1, p. 1597", _DP + "0.395/2.630"),
    ("model.fy_A36", 248.0, "MPa", "Sec. 2.2, p. 1599", _DP + "A36 yield strength"),
    ("model.fy_SN490", 325.0, "MPa", "Sec. 2.2, p. 1599", _DP + "SN490 yield strength"),
    ("model.post_yield", 0.02, "1", "Sec. 2.2, p. 1599", _DP + "bilinear post-yield stiffness ratio"),
    ("model.OP_stiffness", 194.0, "kN/mm", "Sec. 2.2, p. 1600", _DP + "O-P connector flexural stiffness (FE)"),
    ("model.Cf", 0.49, "1", "Sec. 2.2, p. 1600; Sec. 3.1", _DP + "friction coefficient adopted (average of Table 1)"),
    ("model.pin_rot_stiffness", 703.0, "kN*m", "Sec. 2.2, p. 1600", _DP + "rotational spring of every pinned connection (calibrated, printed kN-m)"),
    ("model.bolt_offset", 152.0, "mm", "Sec. 2.2, p. 1599", _DP + "damper bolt to perimeter column centre line"),
    ("model.rigid_E_factor", 1000.0, "1", "Sec. 2.2, p. 1599", _DP + "Young's modulus amplification for the rigid C-D element"),
    ("rsa.h0", 0.04, "1", "Eq. (4), p. 1602", _DP + "inherent damping ratio h0 (calibrated)"),
    ("rsa.Dh_coeff", 75.0, "1", "Eq. (5), p. 1602", _DP + "Dh = sqrt((1 + 75 h0)/(1 + 75 heq))"),
    ("rsa.heq_increment_max", 0.05, "1", "Sec. 2.4, p. 1603", _DP + "increase of the equivalent damping ratio up to about 0.05 only"),
    ("rsa.stiffness_gain_6F", 1.12, "1", "Sec. 2.3, p. 1601", _DP + "core lateral stiffness increase ~112 percent with outrigger at 6F (T 0.368 -> 0.253 s)"),
    ("test.daq_dt", 1.0 / 256.0, "s", "Eq. (7), p. 1610", _DP + "data acquisition interval 1/256 s"),
    ("test.wn_pga", 0.03, "g", "Sec. 3.3, p. 1605", _DP + "white-noise PGA"),
    ("test.max_pga", 0.64, "g", "Abstract, Sec. 1", _DP + "maximum PGA of the input motions"),
    ("test.T_RF", 0.330, "s", "Sec. 4.1, p. 1607", _DP + "mean fundamental period, outrigger at RF"),
    ("test.T_8F", 0.289, "s", "Sec. 4.1, p. 1607", _DP + "at 8F"),
    ("test.T_6F", 0.274, "s", "Sec. 4.1, p. 1607", _DP + "at 6F (Table 6 and the conclusions use 0.270)"),
    ("test.T_core", 0.364, "s", "Sec. 4.1, p. 1607", _DP + "core only"),
    ("test.T_core_PB", 0.334, "s", "Sec. 4.3, p. 1611", _DP + "core with perimeter beams"),
    ("test.stiff_gain_RF", 0.217, "1", "Sec. 4.1, p. 1607", _DP + "overall stiffness enlarged 21.7 percent, RF"),
    ("test.stiff_gain_8F", 0.586, "1", "Sec. 4.1, p. 1607", _DP + "58.6 percent, 8F"),
    ("test.stiff_gain_6F", 0.818, "1", "Sec. 4.1, p. 1607", _DP + "81.8 percent, 6F"),
    ("test.stiff_gain_PB", 0.188, "1", "Sec. 4.3, p. 1611", _DP + "perimeter beams add 18.8 percent"),
    ("test.energy_ratio_max", 0.33, "1", "Sec. 7 (5), p. 1614", _DP + "dissipated / input energy up to 33 percent at 20 kN"),
    ("design.opt_location_low", 0.6, "1", "Sec. 6, p. 1613", _DP + "optimal outrigger elevation 60-80 percent of height, lower"),
    ("design.opt_location_high", 0.8, "1", "Sec. 6, p. 1613", _DP + "upper"),
    ("concl.period_red_test_RF", 0.09, "1", "Sec. 7 (3)", _DP + "period reduction vs no outrigger, test, RF"),
    ("concl.period_red_test_8F", 0.21, "1", "Sec. 7 (3)", _DP + "test, 8F"),
    ("concl.period_red_test_6F", 0.26, "1", "Sec. 7 (3)", _DP + "test, 6F"),
    ("concl.period_red_num_RF", 0.09, "1", "Sec. 7 (3)", _DP + "numerical, RF"),
    ("concl.period_red_num_8F", 0.20, "1", "Sec. 7 (3)", _DP + "numerical, 8F"),
    ("concl.period_red_num_6F", 0.31, "1", "Sec. 7 (3)", _DP + "numerical, 6F"),
    ("discrepancy.stiff_gain_6F_period", 0.270, "s", "Sec. 4.1 vs Table 3/Table 6", _DX + "81.8 percent equals (0.364/0.270)^2 - 1, i.e. uses 0.270 s; the mean of the six 6F white-noise periods in Table 3 is 0.274 s (text), which gives 76.5 percent"),
):
    _add("lin2023." + _n, _v, _u, _LC, _loc, _m, "O05 context")
for _i, (_f, _amp, _cyc, _nb, _na, _temp, _cf) in enumerate((
        (0.1, 15, 10, 43.9, 41.4, 52, 0.562), (0.2, 15, 10, 40.3, 40.1, 51, 0.524), (0.3, 15, 10, 39.0, 37.1, 53, 0.481), (0.4, 15, 10, 34.6, 33.4, 55, 0.473),
        (0.5, 15, 10, 33.1, 32.4, 53, 0.448), (0.6, 13, 10, 32.3, 31.9, 55, 0.447), (0.8, 10, 10, 31.9, 31.6, 65, 0.459), (1, 6, 60, 31.7, 28.2, 77, 0.478),
        (1.5, 5, 90, 27.8, 26.6, 85, 0.460), (2, 3, 120, 26.1, 24.5, 88, 0.497), (3, 2, 180, 24.1, 22.8, 92, 0.500), (4, 2, 240, 22.6, 21.2, 72, 0.496),
        (1, 6, 30, 77.0, 71.3, 88, 0.456), (4, 2, 120, 56.0, 55.1, 80, 0.518)), start=1):
    for _n, _v, _u in (("freq", _f, "Hz"), ("amp", _amp, "mm"), ("cycles", _cyc, "1"), ("N_before", _nb, "kN"), ("N_after", _na, "kN"), ("Cf", _cf, "1")):
        _add(f"lin2023.table1.test{_i}.{_n}", _v, _u, _LC, "Table 1, p. 1604", _DP + f"friction damper component test {_i}: {_n}", "context")
for _ev, _sf, _pga in (("BCJ_L2", 0.963, 0.349), ("ElCentro", 1.413, 0.492), ("ImperialValley", 1.748, 0.527), ("Tabas", 0.413, 0.334), ("ChiChi", 1.424, 0.637)):
    _add(f"lin2023.table2.{_ev}.scale", _sf, "1", _LC, "Table 2, p. 1605", _DP + f"scale factor, {_ev}", "context")
    _add(f"lin2023.table2.{_ev}.pga", _pga, "g", _LC, "Table 2, p. 1605", _DP + f"scaled PGA, {_ev}", "context")
for _cfg, _vals in (("RF", (0.313, 0.345, 0.333, 0.333, 0.333, 0.323)), ("8F", (0.294, 0.294, 0.294, 0.286, 0.278, 0.286)),
                    ("6F", (0.270, 0.278, 0.278, 0.286, 0.270, 0.263)), ("6F0", (0.323, 0.345)), ("core", (0.357, 0.370))):
    for _j, _v in enumerate(_vals, start=1):
        _add(f"lin2023.table3.{_cfg}.wn{_j}.T", _v, "s", _LC, "Table 3, p. 1606", _DP + f"white-noise fundamental period, {_cfg}, WN record {_j} in table order", "context")
_LT = {"table4": {"ElCentro": (-8, -8, -8, -24, -24, -20, -40, -44, -40), "Tabas": (-13, -13, -13, -25, -25, -19, -19, -19, -19), "ChiChi": (-7, -7, -7, -33, -50, -33, -50, -70, -50)},
       "table5": {"ElCentro": (-7, -14, -18, -27, -27, -18, -14, 10, 11), "Tabas": (-14, -17, -18, -15, -20, -20, 13, 12, 11), "ChiChi": (1, -5, -4, -21, -20, -23, -19, -27, -27)}}
_LCOL = ("RF5", "RF10", "RF20", "8F5", "8F10", "8F20", "6F5", "6F10", "6F20")
for _tab, _d in _LT.items():
    for _gm, _vals in _d.items():
        for _c, _v in zip(_LCOL, _vals):
            _add(f"lin2023.{_tab}.{_gm}.{_c}", _v / 100.0, "1", _LC, ("Table 4" if _tab == "table4" else "Table 5") + ", p. 1608",
                 _DP + ("peak roof drift" if _tab == "table4" else "peak roof acceleration") + f" change vs core, {_gm}, {_c} (printed percent)", "context")
for _loc_, _num, _tst, _dif in (("RF", 0.334, 0.330, 1.2), ("8F", 0.294, 0.289, 1.7), ("6F", 0.253, 0.270, -6.3), ("core", 0.368, 0.364, 1.1)):
    _add(f"lin2023.table6.{_loc_}.T_model", _num, "s", _LC, "Table 6, p. 1612", _DP + f"model period, {_loc_}", "context")
    _add(f"lin2023.table6.{_loc_}.T_test", _tst, "s", _LC, "Table 6, p. 1612", _DP + f"test period, {_loc_}", "context")
    _add(f"lin2023.table6.{_loc_}.diff", _dif / 100.0, "1", _LC, "Table 6, p. 1612", _DP + f"printed difference (percent), {_loc_}", "context")

# L011 Ozkaya and Gurbuz 2026, Bull. Earthq. Eng. 24:4377-4407, doi:10.1007/s10518-026-02428-6 (31 pp., all read). ETABS FNA of a 20-storey
# irregular composite building with Taylor 17170 FVDs (alpha 0.4); one record. Placement context only, not the thesis dampers.
_OG = "L011"
for _n, _v, _u, _loc, _m in (
    ("bldg.storeys", 20.0, "1", "Sec. 3.1, p. 4383", _DP + "storeys"),
    ("bldg.height", 90.0, "m", "Sec. 3.1, p. 4383", _DP + "height"),
    ("table1.garage.storeys", 2.0, "1", "Table 1, p. 4383", _DP + "garage storeys"), ("table1.garage.h", 4.0, "m", "Table 1", _DP + "garage storey height"), ("table1.garage.D", 66.0, "m", "Table 1", _DP + "garage diameter"),
    ("table1.podium.storeys", 3.0, "1", "Table 1", _DP + "podium storeys"), ("table1.podium.h", 5.0, "m", "Table 1", _DP + "podium storey height"), ("table1.podium.D", 51.0, "m", "Table 1", _DP + "podium diameter"),
    ("table1.typical.storeys", 15.0, "1", "Table 1", _DP + "typical storeys"), ("table1.typical.h", 4.0, "m", "Table 1", _DP + "typical storey height"), ("table1.typical.D", 36.0, "m", "Table 1", _DP + "typical diameter"),
    ("table1.heliport.storeys", 1.0, "1", "Table 1", _DP + "heliport storeys"), ("table1.heliport.h", 7.0, "m", "Table 1", _DP + "heliport height"), ("table1.heliport.D", 21.2, "m", "Table 1", _DP + "heliport diameter"),
    ("stiffness.column", 0.70, "1", "Sec. 2.1, p. 4381", _DP + "effective stiffness 0.70 EcIg, columns (TBDY-2018 as cited)"),
    ("stiffness.beam", 0.35, "1", "Sec. 2.1, p. 4381", _DP + "0.35 EcIg, beams"),
    ("stiffness.wall", 0.50, "1", "Sec. 2.1, p. 4381", _DP + "0.50 EcIg, coupled shear walls"),
    ("steel.Es_sec21", 210.0, "GPa", "Sec. 2.1, p. 4381", _DP + "S355 modulus (Sec. 2.1)"),
    ("steel.Es_sec211", 200.0, "GPa", "Sec. 2.1.1, p. 4381", _DX + "S355 modulus printed 200 GPa in Sec. 2.1.1 against 210 GPa in Sec. 2.1 and Table 6"),
    ("steel.fy", 355.0, "MPa", "Sec. 2.1.1, p. 4381", _DP + "S355 yield"),
    ("pdelta.tol", 1e-4, "1", "Sec. 2.1.2, p. 4381", _DP + "P-Delta convergence tolerance"),
    ("fvd.alpha", 0.4, "1", "Sec. 2.2, Table 6", _DP + "velocity exponent"),
    ("fvd.C_printed_kN_per_mps_alpha", 2639.0, "kN/(m/s)^a", "Table 6, printed p. 4388 (PDF p. 12)", _DP + "C = 2639 kN(s/m)^alpha as printed. Table 6 identifies C as derived from capacity; the cross-basis value is a separate derived key."),
    ("fvd.C", 2639.0 / 1000.0 ** 0.4, "kN/(mm/s)^a", "Table 6, p. 4388", _DD + "2639 kN/(m/s)^0.4 converted to kN/(mm/s)^0.4 (divide by 1000^0.4)"),
    ("fvd.Fmax", 2000.0, "kN", "Table 6, p. 4388", _DP + "maximum force capacity (~2000 kN)"),
    ("fvd.Fmax_kips", 440.0, "kip", "Table 6, p. 4388", _DP + "nominal 440 kips"),
    ("fvd.Keff", 525378.0, "kN/m", "Table 6, p. 4388", _DP + "extender effective stiffness (series spring)"),
    ("fvd.brace_E", 210000.0, "MPa", "Table 6, p. 4388", _DP + "extender modulus"),
    ("fvd.brace_A", 0.022, "m2", "Table 6, p. 4388", _DP + "extender area"),
    ("site.Ss", 1.283, "g", "Sec. 3.3, p. 4389", _DP + "DD-1 Ss, Bakirkoy, ZA"),
    ("site.S1", 0.348, "g", "Sec. 3.3, p. 4389", _DP + "DD-1 S1"),
    ("fna.modal_damping", 0.025, "1", "Sec. 3.3, p. 4391", _DP + "constant modal damping"),
    ("irreg.eta_podium", 2.0, "1", "Sec. 3.1.1, p. 4386", _DP + "torsional irregularity factor, storeys 1-5"),
    ("irreg.eta_limit", 1.2, "1", "Sec. 3.1.1, p. 4386", _DP + "TBDY-2018 A1 threshold"),
    ("nltha.ramp", 5.0, "s", "Sec. 3.4.1, p. 4392", _DP + "gravity ramp"),
    ("nltha.window", 11.29, "s", "Sec. 3.4.2, p. 4392", _DP + "analysed window including the ramp"),
    ("nltha.pga", 0.43, "g", "Sec. 3.4.2, p. 4392", _DP + "PGA reached in the window"),
    ("nltha.pga_fraction", 0.72, "1", "Sec. 3.4.2, p. 4392", _DP + "72 percent of the record's maximum intensity"),
    ("table8.input", 8353.39, "kN*m", "Table 8, printed p. 4394 (PDF p. 18), Max row", _DP + "reported input energy maximum; compare only like statistics"),
    ("table8.kinetic", 4060.554, "kN*m", "Table 8, p. 4394, Max row", _DP + "reported kinetic energy maximum"),
    ("table8.potential", 3849.887, "kN*m", "Table 8, p. 4394, Max row", _DP + "reported potential energy maximum"),
    ("table8.global_damping", 3432.193, "kN*m", "Table 8, p. 4394, Max row", _DP + "reported global damping energy maximum"),
    ("table8.link_damper", 713.0205, "kN*m", "Table 8, p. 4394, Max row", _DP + "reported link damper energy maximum"),
    ("table8.link_hysteresis", 2.2754, "kN*m", "Table 8, p. 4394, Max row", _DP + "reported link hysteresis energy maximum"),
    ("table8.error_min", -29.3, "1", "Table 8", _DP + "minimum energy error as printed (no unit printed)"),
    ("result.xi_eff_low", 0.20, "1", "Sec. 4.4, p. 4403 (PDF p. 27); Table 9, p. 4395 (PDF p. 19)", _DX + "lower prose estimate uses 40–50% drift reduction, while Table 9 gives ESS6 a 29.9% reduction"),
    ("result.xi_eff_high", 0.25, "1", "Sec. 4.4, p. 4403 (PDF p. 27); Table 9, p. 4395 (PDF p. 19)", _DX + "upper prose estimate; the stated drift-reduction basis conflicts with Table 9"),
    ("result.ess6_fewer_devices", 0.78, "1", "Sec. 5, p. 4405", _DP + "ESS 6 uses 78 percent fewer devices than ESS 7"),
    ("discrepancy.hysteresis_share", 0.0002, "1", "Sec. 3.4.2, p. 4395", _DX + "prose estimates 0.02 percent. Dividing the printed maxima gives 0.027 percent; the table supplies no shared response time for an energy balance"),
    ("discrepancy.table9_drift_054p6", 0.546, "1", "Table 9, p. 4395", _DX + "ESS 4 and ESS 7 both print drift 0.40 percent but reductions 54.5 and 54.6 percent (printed ratios are rounded)"),
    ("discrepancy.table5_ess2_ritz", 303.0, "1", "Table 5, p. 4388", _DX + "every other row prints Ritz vectors = dampers + 60; ESS 2 prints 303 for 240 dampers (Tables 5 and 7), "
     "not 300 if 240 is right. Cleanup 2026-12-06: see discrepancy.table7_ess3_union; 303 = 243 dampers + 60 would also fit, so the ESS 2 damper count "
     "rather than (or as well as) its Ritz count may be the misprint; unresolvable from the paper"),
    ("discrepancy.table7_ess3_union", 363.0, "1", "Table 7, p. 4389 (checked 2026-12-06)", _DX + "ESS 3 (exterior frames, 3rd-20th) is the union of ESS 1 "
     "(3rd-5th, 63 dampers) and ESS 2 (6th-20th, 240 dampers) = 303, yet prints 363 dampers; 363 - 63 = 300 suggests the ESS 2 count is misprinted. Not resolved"),
):
    _add("ozkaya2026." + _n, _v, _u, _OG, _loc, _m, "D01 D02 context")
for _cfg, _nd, _rz in (("CSS", 0, 60), ("ESS1", 63, 123), ("ESS2", 240, 303), ("ESS3", 363, 423), ("ESS4", 243, 303), ("ESS5", 43, 103), ("ESS6", 143, 203), ("ESS7", 663, 723)):
    _add(f"ozkaya2026.table5.{_cfg}.dampers", float(_nd), "1", _OG, "Tables 5 and 7, pp. 4388-4389", _DP + f"dampers, {_cfg}", "context")
    _add(f"ozkaya2026.table5.{_cfg}.ritz", float(_rz), "1", _OG, "Table 5, p. 4388", _DP + f"Ritz vectors, {_cfg}", "context")
for _cfg, _d, _rd, _dr, _rdr, _v, _rv in (("CSS", 496, None, 0.88, None, 280338, None), ("ESS1", 426, 14.1, 0.61, 30.8, 232374, 17.1), ("ESS2", 321, 35.3, 0.52, 41.0, 155197, 44.6),
                                          ("ESS3", 307, 38.1, 0.54, 38.7, 160727, 42.7), ("ESS4", 264, 46.8, 0.40, 54.5, 145403, 48.1), ("ESS5", 417, 15.8, 0.73, 17.0, 205562, 26.7),
                                          ("ESS6", 365, 26.3, 0.62, 29.9, 180886, 35.5), ("ESS7", 221, 55.4, 0.40, 54.6, 141687, 49.5)):
    _add(f"ozkaya2026.table9.{_cfg}.roof_disp", _d, "mm", _OG, "Table 9, p. 4395", _DP + f"max roof displacement, {_cfg}", "context")
    _add(f"ozkaya2026.table9.{_cfg}.drift", _dr / 100.0, "1", _OG, "Table 9, p. 4395", _DP + f"max drift ratio (printed percent), {_cfg}", "context")
    _add(f"ozkaya2026.table9.{_cfg}.base_shear", _v, "kN", _OG, "Table 9, p. 4395", _DP + f"base shear, {_cfg}", "context")
    if _rd is not None:
        _add(f"ozkaya2026.table9.{_cfg}.red_disp", _rd / 100.0, "1", _OG, "Table 9, p. 4395", _DP + f"printed displacement reduction, {_cfg}", "context")
        _add(f"ozkaya2026.table9.{_cfg}.red_drift", _rdr / 100.0, "1", _OG, "Table 9, p. 4395", _DP + f"printed drift reduction, {_cfg}", "context")
        _add(f"ozkaya2026.table9.{_cfg}.red_shear", _rv / 100.0, "1", _OG, "Table 9, p. 4395", _DP + f"printed base-shear reduction, {_cfg}", "context")

# L015 Rezapour, Ghassemieh and Hajian 2026, Bull. Earthq. Eng. 24:1819-1852, doi:10.1007/s10518-025-02353-0 (34 pp., all read; canonical copy
# 4555542e, sha256 21c4c2bd...; the 'Moein_Rezapour' upload f0194134 is an image-only Print-to-PDF of the same article). MVLEM for coupled walls
# with openings (Warashina et al. specimens); wall-modelling context only.
_RZ = "L015"
for _n, _v, _u, _loc, _m in (
    ("mvlem.c_inelastic", 0.4, "1", "Sec. 2, p. 1823", _DP + "centre-of-rotation factor c (Vulcano et al. 1988) adopted"),
    ("mvlem.c_elastic", 0.5, "1", "Sec. 2, p. 1823", _DP + "c accurate in the elastic range for triangular curvature"),
    ("spec.scale", 0.4, "1", "Sec. 3, p. 1823", _DP + "test scale 40 percent (Warashina et al. 2008)"),
    ("spec.vertical_load_each_end", 244.0, "kN", "Sec. 3, p. 1823", _DP + "vertical load at each end"),
    ("spec.axial_variation_coeff", 0.42, "1", "Sec. 3, pp. 1823-1824", _DP + "+/-0.42 V axial variation"),
    ("protocol.d1", 0.0004, "1", "Sec. 3, p. 1824", _DP + "drift amplitude 0.04 percent"), ("protocol.d2", 0.001, "1", "Sec. 3", _DP + "0.1 percent"),
    ("protocol.d3", 0.0025, "1", "Sec. 3", _DP + "0.25 percent"), ("protocol.d4", 0.005, "1", "Sec. 3", _DP + "0.5 percent"),
    ("protocol.d5", 0.0075, "1", "Sec. 3", _DP + "0.75 percent"), ("protocol.d6", 0.01, "1", "Sec. 3", _DP + "1.0 percent"), ("protocol.d7", 0.015, "1", "Sec. 3", _DP + "1.5 percent"),
    ("protocol.count_printed", 6.0, "1", "Sec. 3, p. 1824", _DX + "text says '6 drifts' but lists seven amplitudes"),
    ("micro.mesh", 100.0, "mm", "Sec. 4, p. 1825", _DP + "converged solid mesh"),
    ("micro.beam_mesh_x", 50.0, "mm", "Sec. 4, p. 1825", _DP + "beam mesh in X"),
    ("concrete.selby_coeff", 200.0, "1", "Eq. (4), p. 1827", _DP + "ft = f't/(1 + sqrt(200 eps_t)) (Selby and Vecchio)"),
    ("concrete.k_confinement", 1.31, "1", "Sec. 5, p. 1830", _DP + "k from Tables 1-2 (inputs of Eq. 7 not fully stated; not recomputed)"),
    ("concrete.residual", 0.2, "1", "Sec. 5, p. 1830", _DP + "constant stress 0.2 k f'c"),
    ("concrete.eq8_attribution", 0.75, "1", "Eq. (8), p. 1830", _DX + "Eq. (8) (0.75 rho_v sqrt(b/s) term) is the modified Kent-Park softening (Scott et al. 1982, L074) but is attributed to Mander et al. 1988"),
    ("part26.thin_h", 100.0, "mm", "Sec. 5.2, p. 1836", _DP + "parts 2 and 4: 10 cm at 8 cm thickness"),
    ("part26.thick_h", 300.0, "mm", "Sec. 5.2, p. 1836", _DP + "30 cm at 20 cm thickness"),
    ("part6.level1_h", 350.0, "mm", "Sec. 5.2, p. 1836", _DP + "part 6, first level height"),
    ("part6.level2_h", 400.0, "mm", "Sec. 5.2, p. 1836", _DP + "second level height"),
    ("speedup.monotonic", 1800.0, "1", "Sec. 6.4, p. 1848", _DP + "macro model 'nearly 1800 times faster', monotonic"),
    ("speedup.cyclic", 1600.0, "1", "Sec. 6.4, p. 1848", _DP + "'1600 times faster', cyclic"),
):
    _add("rezapour2026." + _n, _v, _u, _RZ, _loc, _m, "W01 W06 context")
for _b, _E, _fy, _fu in (("D6", 204, 425, 538), ("D10", 180, 366, 509), ("D13", 189, 369, 522), ("D16", 194, 400, 569), ("D19", 183, 384, 616), ("Phi", 197, 985, 1143)):
    _add(f"rezapour2026.table2.{_b}.E", _E, "GPa", _RZ, "Table 2, p. 1825", _DP + f"Young's modulus, {_b}", "context")
    _add(f"rezapour2026.table2.{_b}.fy", _fy, "MPa", _RZ, "Table 2, p. 1825", _DP + f"yield, {_b}", "context")
    _add(f"rezapour2026.table2.{_b}.fu", _fu, "MPa", _RZ, "Table 2, p. 1825", _DP + f"ultimate, {_b}", "context")
for _w, _fc, _ft, _E in (("SSW", 32.7, 2.9, 23.3), ("ASW", 28.9, 2.2, 26.0)):
    _add(f"rezapour2026.table3.{_w}.fc", _fc, "MPa", _RZ, "Table 3, p. 1825", _DP + f"concrete strength, {_w}", "context")
    _add(f"rezapour2026.table3.{_w}.ft", _ft, "MPa", _RZ, "Table 3, p. 1825", _DP + f"tensile strength, {_w}", "context")
    _add(f"rezapour2026.table3.{_w}.E", _E, "GPa", _RZ, "Table 3, p. 1825", _DP + f"modulus, {_w}", "context")
for _mdl, _r2 in (("SSW1", 0.93), ("SSW2", 0.94), ("SSW3", 0.98), ("ASW1", 0.93), ("ASW2", 0.94), ("ASW3", 0.98)):
    _add(f"rezapour2026.table4.{_mdl}.R2", _r2, "1", _RZ, "Table 4, p. 1842", _DP + f"R2 against the micro model, {_mdl}", "context")
for _mdl, _k, _d in (("SSW", 3706, None), ("SSW1", 4185, 12.9), ("SSW2", 3365, 9.2), ("SSW3", 3596, 2.9), ("ASW", 3846, None), ("ASW1", 4547, 18.2), ("ASW2", 3490, 9.3), ("ASW3", 3647, 5.2)):
    _add(f"rezapour2026.table5.{_mdl}.K", _k, "kN/mm", _RZ, "Table 5, p. 1842", _DP + f"elastic stiffness, {_mdl}", "context")
    if _d is not None:
        _add(f"rezapour2026.table5.{_mdl}.diff", _d / 100.0, "1", _RZ, "Table 5, p. 1842", _DP + f"printed difference from the micro model (percent), {_mdl}", "context")
for _mdl, _fs in (("SSW", (6.06, 17.96, 28.13, 36.37, 41.12)), ("SSW3", (5.41, 16.81, 26.83, 34.52, 39.96)), ("ASW", (5.12, 15.05, 22.82, 30.12, 34.82)), ("ASW3", (4.95, 14.76, 21.05, 29.65, 33.59))):
    for _j, _f in enumerate(_fs, start=1):
        _add(f"rezapour2026.table6.{_mdl}.f{_j}", _f, "Hz", _RZ, "Table 6, p. 1848", _DP + f"mode {_j} frequency, {_mdl}", "context")
for _eq, _ms, _dist, _pga in (("Northridge1994", 6.8, 69.5, 0.36), ("Kobe1995", 6.9, 25.4, 0.51), ("ImperialValley1979", 6.5, 29.2, 0.34)):
    _add(f"rezapour2026.table7.{_eq}.Ms", _ms, "1", _RZ, "Table 7, p. 1848", _DP + f"magnitude Ms, {_eq}", "context")
    _add(f"rezapour2026.table7.{_eq}.distance_km", _dist, "km", _RZ, "Table 7, printed p. 1848 (PDF p. 30)", _DP + f"source station distance, {_eq}", "context")
    _add(f"rezapour2026.table7.{_eq}.pga", _pga, "g", _RZ, "Table 7, p. 1848", _DP + f"PGA, {_eq}", "context")
for _lt, _sm, _sM, _am, _aM in (("monotonic", 443, 14, 485, 16), ("cyclic", 2362, 84, 2612, 102), ("kobe", 1069, 57, 1210, 71), ("northridge", 735, 44, 843, 52), ("imperial_valley", 921, 51, 1084, 63)):
    _add(f"rezapour2026.table8.{_lt}.SSW_micro", _sm, "min", _RZ, "Table 8, p. 1849", _DP + f"CPU time, micro SSW, {_lt}", "context")
    _add(f"rezapour2026.table8.{_lt}.SSW3_macro", _sM, "s", _RZ, "Table 8, p. 1849", _DP + f"CPU time, macro SSW3, {_lt}", "context")
    _add(f"rezapour2026.table8.{_lt}.ASW_micro", _am, "min", _RZ, "Table 8, p. 1849", _DP + f"CPU time, micro ASW, {_lt}", "context")
    _add(f"rezapour2026.table8.{_lt}.ASW3_macro", _aM, "s", _RZ, "Table 8, p. 1849", _DP + f"CPU time, macro ASW3, {_lt}", "context")

# L016 Tura, Orakcal, Gullu and Ilki 2026 (Part II), Bull. Earthq. Eng. 24:93-134, doi:10.1007/s10518-025-02165-2 (42 pp.; text all pages,
# images all pages at 28 dpi, Table 1 at 110 dpi; printed pp. 110-123 (Secs. 4.3 end - 4.5) only scanned for numbers: PARTIAL). LFSAFE
# layered shell validated on U- and H-shaped walls; validation context for the wall formulation choice, not calibration of the thesis walls.
_TU = "L016"
for _n, _v, _u, _loc, _m in (
    ("calib.ft_coeff", 0.31, "1", "Sec. 4.2, p. 107", _DP + "ft = 0.31 sqrt(f'c) MPa (Belarbi and Hsu 1994)"),
    ("calib.et", 0.00008, "1", "Sec. 4.2, p. 107", _DP + "cracking strain"),
    ("calib.steel.R0", 20.0, "1", "Sec. 4.2, p. 107", _DP + "Menegotto-Pinto / Dhakal-Maekawa R0"),
    ("calib.steel.a1", 18.5, "1", "Sec. 4.2, p. 107", _DP + "a1"),
    ("calib.steel.a2", 0.15, "1", "Sec. 4.2, p. 107", _DP + "a2 (0.15, Menegotto and Pinto; the PEER B.3 card holds 0.0015)"),
    ("fsam.interlock_friction", 0.40, "1", "Sec. 4.2, p. 108", _DP + "crack-interlock friction coefficient used (FSAM shear-friction coefficient)"),
    ("fsam.interlock_friction_tassios", 0.44, "1", "Sec. 4.2, p. 108", _DP + "value recommended by Tassios and Vintzeleou 1987"),
    ("mesh.layers", 9.0, "1", "Sec. 4.1, p. 105", _DP + "membrane layers through the thickness"),
    ("mesh.max_l_over_t", 2.0, "1", "Sec. 4.1, p. 105", _DP + "boundary element length-to-thickness limit"),
    ("collar.torsion_factor", 0.05, "1", "Sec. 4.1, p. 106; Sec. 4.3", _DP + "cracked torsional stiffness 0.05 GJ of the collar-beam middle segment"),
    ("collar.axial_flexural_factor", 1000.0, "1", "Sec. 4.3, p. 109", _DP + "1000 AE and 1000 EI for the collar-beam frame elements"),
    ("strain_penetration.depth", 220.0, "mm", "Sec. 4.3, p. 114", _DP + "strain-penetration depth (Hoult et al. 2022)"),
    ("UW1.M_over_Vlw_NS", 7.51, "1", "Table 1, p. 101; Sec. 3", _DP + "UW1 shear span ratio, N to S"),
    ("UW1.M_over_Vlw_SN", 5.43, "1", "Table 1, p. 101; Sec. 3", _DP + "UW1 shear span ratio, S to N"),
    ("H.MT_ratio_25", 3.0, "1", "Sec. 3, p. 103", _DP + "overturning-moment-to-torque ratio, specimens x25"),
    ("H.MT_ratio_50", 1.0, "1", "Sec. 3, p. 103", _DP + "x50"),
    ("H.MT_ratio_75", 0.33, "1", "Sec. 3, p. 103", _DP + "HW75"),
    ("H.moment_red_test_HW25", 0.03, "1", "Sec. 4.6, p. 124", _DP + "measured bending capacity reduction vs HW00, HW25"),
    ("H.moment_red_test_HW50", 0.53, "1", "Sec. 4.6, p. 124", _DP + "HW50"),
    ("H.moment_red_test_HW75", 0.80, "1", "Sec. 4.6, p. 124", _DP + "HW75"),
    ("H.moment_red_model_HW25", 0.06, "1", "Sec. 4.6, p. 124", _DP + "model, HW25"),
    ("H.moment_red_model_HW50", 0.46, "1", "Sec. 4.6, p. 124", _DP + "model, HW50"),
    ("H.moment_red_model_HW75", 0.77, "1", "Sec. 4.6, p. 124", _DP + "model, HW75"),
):
    _add("tura2025ii." + _n, _v, _u, _TU, _loc, _m, "W01 W05 context")
for _sp, _hw, _tw, _lns, _lew, _rns, _rew, _fc, _fy, _rhw, _ax in (
        ("UW1", 2000, 100, 1050, 1300, 1.91, 1.54, 38.2, 580, 0.38, 0.050), ("UW2", 2000, 100, 1050, 1300, 1.91, 1.54, 37.1, 580, 0.38, 0.050),
        ("TUB", 2720, 100, 1050, 1300, 2.59, 2.09, 54.7, 471, 0.45, 0.040), ("TUC", 2720, 100, 1050, 1300, 2.59, 2.09, 42.0, 563, 0.45, 0.060),
        ("HW25", 1200, 80, 880, 800, 1.36, 1.50, 57.9, 403, 0.71, 0.011)):
    for _n, _v, _u in (("hw", _hw, "mm"), ("tw", _tw, "mm"), ("lw_1", _lns, "mm"), ("lw_2", _lew, "mm"), ("hw_over_lw_1", _rns, "1"), ("hw_over_lw_2", _rew, "1"),
                       ("fc", _fc, "MPa"), ("fy_BE", _fy, "MPa"), ("rho_h_web", _rhw / 100.0, "1"), ("axial_ratio", _ax, "1")):
        _q = " (the cell prints 563 'Corner/Edge' and 529 'Corner'; only 563 registered, 529 noted here, cleanup 2026-12-06)" if (_sp, _n) == ("TUC", "fy_BE") else ""
        _add(f"tura2025ii.table1.{_sp}.{_n}", _v, _u, _TU, "Table 1, p. 101 (image)", _DP + f"{_sp}: {_n} (direction 1 = N-S or strong, 2 = E-W or weak; percent stored as fraction){_q}", "context")
for _sp, _fc, _ax in (("HW50", 57.8, 0.011), ("HW75", 64.1, 0.010), ("HS25", 57.6, 0.011), ("HS50", 57.9, 0.011), ("HD25", 62.5, 0.010)):
    _add(f"tura2025ii.table1.{_sp}.fc", _fc, "MPa", _TU, "Table 1, p. 101 (image)", _DP + f"{_sp}: f'c", "context")
    _add(f"tura2025ii.table1.{_sp}.axial_ratio", _ax, "1", _TU, "Table 1, p. 101 (image)", _DP + f"{_sp}: P/(Ag f'c)", "context")

# L006 PEER Report 2015/12 additions (Kolozvari, Orakcal, Wallace). Upload 1c501a98 (sha256 c330b740...) is byte-identical to the three
# uploads named '_L043' that carry this report (39de7b72, bf35885a, c4bce723); L043 proper is the 2018 journal paper (ef8ae5ed...).
# Pages read for this addition: PDF pp. 8-10 (contents), 46-48 (Sec. 3.1, Table 3.1), 54-55 (Sec. 3.2.2), 63-66 (Secs. 3.3.3.1-3.3.3.3,
# Table 3.2), 118-119 (Appendix C.1 material block); PARTIAL. Existing peer_b3.* / peer2015_12.* keys are not repeated.
_PR2 = "L006"
for _i, (_d, _h, _ad, _rv, _rh, _fy, _fc, _P, _ar) in enumerate(((24, 96, 2.0, 0.0136, 0.0013, 65.8, 4.32, 4.23, 0.002), (24, 72, 3.0, 0.0210, 0.0132, 65.4, 3.74, 133, 0.070),
                                                                   (24, 72, 1.5, 0.0104, 0.0017, 67.0, 4.36, 113, 0.057), (18, 116, 3.2, 0.0194, 0.0007, 48.0, 4.80, 113, 0.073)), start=1):
    for _n, _v, _u in (("size", _d, "in"), ("height", _h, "in"), ("span_depth", _ad, "1"), ("rho_v", _rv, "1"), ("rho_h", _rh, "1"), ("fy", _fy, "ksi"), ("fc", _fc, "ksi"),
                       ("P", _P, "kip"), ("axial_ratio", _ar, "1")):
        _add(f"peer2015_12.table3_1.spec{_i}.{_n}", _v, _u, _PR2, "Table 3.1, printed p. 34 (PDF p. 47)", _DP + f"column specimen {_i} (1 S1 McDaniel; 2 H/D(3)-T/M(0.0)/1.32 % Shanmugam; 3 Priestley-Benzoni #2; 4 2CLH18 Lynn; 1-3 circular diameter, 4 square side): {_n}", "W05")
for _n, _v, _u, _m in (("boundary.fc", 7.705, "ksi", "boundary (confined) f'c"), ("web.fc", 5.00, "ksi", "web (unconfined) f'c"), ("boundary.eps_c", 0.005, "1", "boundary strain at peak"),
                       ("web.eps_c", 0.002, "1", "web strain at peak"), ("tension.et", 0.00008, "1", "tension strain at peak")):
    _add(f"peer2015_12.table3_2.{_n}", _v, _u, _PR2, "Table 3.2, printed p. 52 (PDF p. 65)", _DP + _m + " (wall-frame example)", "W02")
for _n, _v, _u, _m in (
        ("boundary.Ec_printed", 38810.0, "1", "boundary Ec printed '38810' with unit ksi; Appendix C.1 computes 57 sqrt(7705 psi) = 5003 ksi: unit/number inconsistent, stored dimensionless"),
        ("web.Ec_printed", 34963.0, "1", "web Ec printed '34963' ksi; Appendix C.1 gives 57 sqrt(5000 psi) = 4030 ksi"),
        ("tension.ft_printed", 2.13, "1", "ft printed '2.13 ksi'; Appendix C.1 gives 3.7334e-3 sqrt(5000 psi) = 0.264 ksi (= 0.31 sqrt(f'c MPa))"),
        ("boundary.xcr_printed", 1.015, "1", "Table 3.2 boundary xcr- 1.015 and web 1.03; Appendix C.1 assigns 1.015 to unconfined and 1.03 to confined (swapped)"),
        ("boundary.r_printed", 15.0, "1", "Table 3.2 boundary r 15 and web 13; Appendix C.1 assigns 15 to unconfined and 13 to confined (swapped)")):
    _add(f"peer2015_12.table3_2.{_n}", _v, _u, _PR2, "Table 3.2 (PDF p. 65) vs Appendix C.1 (PDF p. 118)", _DX + _m, "W02")
for _n, _v, _u, _m in (
        ("steel.fy", 60.0, "ksi", "Steel02 fy (also Sec. 3.3.3.2)"), ("steel.b", 0.015, "1", "strain hardening (also Sec. 3.3.3.2)"), ("steel.Es", 29000.0, "ksi", "Young's modulus"),
        ("steel.R0", 20.0, "1", "R0 (same value as peer2015_12.steel02.R0; listing location kept as a cross-check)"), ("steel.cR1", 0.925, "1", "cR1 (= a1/R0 = 18.5/20)"), ("steel.cR2", 0.15, "1", "cR2 (Menegotto-Pinto a2; same value as peer2015_12.steel02.a2_menegotto)"),
        ("concrete.unconfined.fc", 5.0, "ksi", "fc_uc"), ("concrete.unconfined.ec0", 0.0020, "1", "ec0_uc (magnitude)"), ("concrete.unconfined.r", 15.0, "1", "r_uc"),
        ("concrete.unconfined.xcrn", 1.015, "1", "xcrn_uc"), ("concrete.Ec_coeff_psi", 57.0, "1", "Ec = 57 sqrt(fc psi) ksi (57000 sqrt(psi) psi)"),
        ("concrete.ft_coeff_psi", 3.7334e-3, "1", "ft = 3.7334e-3 sqrt(fc psi) ksi"), ("concrete.et", 0.00008, "1", "et (same value as peer_b3.concrete.et)"), ("concrete.rt", 1.2, "1", "rt"), ("concrete.xcrp", 10000.0, "1", "xcrp"),
        ("concrete.confined.fc", 7.705, "ksi", "fc_con"), ("concrete.confined.ec0", 0.0050, "1", "ec0_con (magnitude)"), ("concrete.confined.r", 13.0, "1", "r_con"),
        ("concrete.confined.xcrn", 1.03, "1", "xcrn_con"), ("fsam.rouXw", 0.0025, "1", "web horizontal ratio"), ("fsam.rouYw", 0.0025, "1", "web vertical ratio"),
        ("fsam.rouYb", 0.0693, "1", "boundary vertical ratio (16-#11 each boundary)"), ("element.n_fibers", 6.0, "1", "macro-fibres"), ("element.c_rot", 0.4, "1", "centre of rotation (same value as peer2015_12.mvlem.c)"),
        ("element.n_elements", 10.0, "1", "SFI-MVLEM elements over the height (two per storey; Sec. 3.3.3.1)"),
        ("fsam.nu_range_max_listing", 1.0, "1", "listing comment '0.0 < nu < 1.0' (Appendix A.3 prints 0 < nu < 1.5: DOCUMENTED_DISCREPANCY)"),
        ("fsam.alfadow_range_max_listing", 0.1, "1", "listing comment '0.0 < alfadow < 0.1' (Appendix A.3 prints < 0.05: DOCUMENTED_DISCREPANCY)"),
        ("ground_motion.pga", 0.30, "g", "PGA of the wall-frame record (Sec. 3.3.3.3)")):
    _pref = _DX if "range_max" in _n else _DP
    _add(f"peer2015_12.appC1.{_n}", _v, _u, _PR2, "Appendix C.1 listing, printed pp. 105-106 (PDF pp. 118-119); Secs. 3.3.3.1-3.3.3.3", _pref + _m + " (wall-frame example)", "W02 W04 W05")
for _n, _v, _u, _m in (("thickness", 6.0, "in", "RW-A15-P10-S78 thickness"), ("length", 48.0, "in", "length"), ("height", 72.0, "in", "height"), ("aspect", 1.5, "1", "shear-span-to-depth ratio"),
                       ("n_elements", 5.0, "1", "SFI-MVLEM elements"), ("hinge_element_h", 12.0, "in", "height of each of the two bottom elements"), ("n_panels", 5.0, "1", "RC panels (2 confined, 3 web)"),
                       ("yield_load", 180.0, "kip", "approximate lateral load at flexural/shear yielding")):
    _add(f"peer2015_12.sec3_2_2.{_n}", _v, _u, _PR2, "Sec. 3.2.2, printed pp. 41-42 (PDF pp. 54-55)", _DP + _m, "W05 W06")

# ------------------------------------------------------------------ Task 10 (2026-12-06): Indian Standards L069 / L077 / L078 and the EC2 class table L079
# SUPPLEMENTARY_NOT_NBC, REFERENCE ONLY. NBC 105:2025 governs every seismic load, mass, analysis and acceptance check of the thesis; these Indian
# Standards are material/detailing reference documents used in Nepal practice (NBC 105:2025 Annex A carries its own detailing minima, which govern).
# None of these values is a model default; no default changed. Ledgers: engineering/agent_edits/20261205_L069_*, _L077_*, _L078_*, _L079_*.
# Provenance class = first token(s) of the meaning before ':'.
_ISC = "SUPPLEMENTARY_NOT_NBC CODE_SPECIFIED: "
_ISX = "SUPPLEMENTARY_NOT_NBC DOCUMENTED_DISCREPANCY: "

# IS 456:2000 (L069): upload b85438a8 (sha256 0054cc34...), 127 PDF pages = Fourteenth Reprint Aug 2014 incl. Amd 1-4, Amd 5 (Jul 2019) appended,
# reaffirmed 2021. Scanned with OCR layer; registered numbers checked on the page images. Printed page = PDF page - 1 in the main body.
_I456 = "L069"
_I456E = "IS 456:2000 (reprint 2014 with Amd 1-4 listed/appended, body not amended; Amd 5 2019 appended; reaffirmed 2021)"
for _n, _v, _u, _loc, _m in (
        ("cl5_6_3.Es", 200.0, "GPa", "Cl. 5.6.3, printed p. 15 (PDF p. 16); also Fig. 23, p. 70", "modulus of elasticity of steel, printed 200 kN/mm2"),
        ("cl6_2_2.fcr_coeff", 0.7, "1", "Cl. 6.2.2, printed p. 16 (PDF p. 17), image checked", "flexural tensile strength fcr = 0.7 sqrt(fck) N/mm2, fck = characteristic CUBE strength"),
        ("cl6_2_3_1.Ec_coeff", 5000.0, "1", "Cl. 6.2.3.1, printed p. 16 (PDF p. 17), image checked", "short-term static modulus Ec = 5000 sqrt(fck) N/mm2, fck = characteristic cube strength"),
        ("cl6_2_3_1.Ec_scatter", 0.20, "1", "Cl. 6.2.3.1, printed p. 16", "actual measured values may differ by +/- 20 percent from 5000 sqrt(fck)"),
        ("cl6_2_4_1.shrinkage", 0.0003, "1", "Cl. 6.2.4.1, printed p. 16", "approximate total shrinkage strain for design in the absence of test data"),
        ("cl6_2_5_1.creep_7d", 2.2, "1", "Cl. 6.2.5.1, printed p. 16", "ultimate creep coefficient, loading at 7 days"),
        ("cl6_2_5_1.creep_28d", 1.6, "1", "Cl. 6.2.5.1, printed p. 16", "ultimate creep coefficient, loading at 28 days"),
        ("cl6_2_5_1.creep_1yr", 1.1, "1", "Cl. 6.2.5.1, printed p. 16", "ultimate creep coefficient, loading at 1 year"),
        ("table2_amd4.max_grade", 100.0, "MPa", "Amd 4 (May 2013) substitutes Table 2, PDF p. 115", "highest grade M100 (150 mm cube, 28 days) after Amd 4"),
        ("table2_amd4.note2_limit", 60.0, "MPa", "Amd 4 Table 2 Note 2, PDF p. 115", "above M60 the standard's design parameters may not be applicable"),
        ("cl38_1.eps_cu", 0.0035, "1", "Cl. 38.1(b) and Fig. 21, printed p. 69 (PDF p. 70), image checked", "maximum compressive strain at the outermost fibre in bending"),
        ("cl38_1.eps_c0", 0.002, "1", "Fig. 21, printed p. 69", "strain at the end of the parabolic branch (design stress-strain curve)"),
        ("cl38_1.strength_factor", 0.67, "1", "Cl. 38.1(c), printed p. 69", "compressive strength in the structure = 0.67 x characteristic (cube) strength"),
        ("cl38_1.gamma_m_concrete", 1.5, "1", "Cl. 38.1(c), printed p. 69", "partial safety factor for concrete"),
        ("cl38_1.gamma_m_steel", 1.15, "1", "Cl. 38.1(e), printed p. 69", "partial safety factor for steel"),
        ("cl38_1.block_area", 0.36, "1", "Cl. 38.1 Note and Fig. 22, printed p. 69", "area of stress block = 0.36 fck xu"),
        ("cl38_1.block_centroid", 0.42, "1", "Cl. 38.1 Note and Fig. 22, printed p. 69", "depth of centre of compressive force = 0.42 xu"),
        ("cl38_1.steel_extra_strain", 0.002, "1", "Cl. 38.1(f), printed p. 69", "minimum tension steel strain at failure = fy/(1.15 Es) + 0.002"),
        ("cl38_1.xu_max_d.fy250", 0.53, "1", "Cl. 38.1 Note, printed p. 70 (PDF p. 71), image checked", "limiting xu,max/d for fy = 250"),
        ("cl38_1.xu_max_d.fy415", 0.48, "1", "Cl. 38.1 Note, printed p. 70", "limiting xu,max/d for fy = 415"),
        ("cl38_1.xu_max_d.fy500", 0.46, "1", "Cl. 38.1 Note, printed p. 70", "limiting xu,max/d for fy = 500"),
        ("cl39_1.eps_axial", 0.002, "1", "Cl. 39.1(a), printed p. 70", "maximum compressive strain in axial compression"),
        ("cl39_1.eps_min_factor", 0.75, "1", "Cl. 39.1(b), printed p. 70", "max strain = 0.0035 - 0.75 x strain at least compressed fibre (no tension)"),
        ("cl26_5_1_1.As_min_coeff", 0.85, "1", "Cl. 26.5.1.1(a), printed p. 47 (PDF p. 48), image checked", "beam minimum tension steel As/(b d) = 0.85 / fy"),
        ("cl26_5_1_1.As_max", 0.04, "1", "Cl. 26.5.1.1(b), printed p. 47", "beam maximum tension steel 0.04 b D"),
        ("cl26_5_1_2.Asc_max", 0.04, "1", "Cl. 26.5.1.2, printed p. 47", "beam maximum compression steel 0.04 b D"),
        ("cl26_5_1_6.Asv_coeff", 0.4, "1", "Cl. 26.5.1.6, printed p. 48 (PDF p. 49)", "minimum stirrups Asv/(b sv) >= 0.4/(0.87 fy)"),
        ("cl26_5_1_6.fy_cap", 415.0, "MPa", "Cl. 26.5.1.6, printed p. 48", "stirrup fy taken not greater than 415 N/mm2 in that check"),
        ("cl26_5_2_1.slab_min_mild", 0.0015, "1", "Cl. 26.5.2.1, printed p. 48", "slab minimum steel, mild steel, fraction of gross section"),
        ("cl26_5_2_1.slab_min_hysd", 0.0012, "1", "Cl. 26.5.2.1, printed p. 48", "slab minimum steel, high strength deformed bars or welded fabric"),
        ("cl26_5_3_1.col_min", 0.008, "1", "Cl. 26.5.3.1(a), printed p. 48", "column longitudinal steel not less than 0.8 percent of gross area"),
        ("cl26_5_3_1.col_max", 0.06, "1", "Cl. 26.5.3.1(a), printed p. 48", "column longitudinal steel not more than 6 percent"),
        ("cl26_5_3_1.col_practical", 0.04, "1", "Cl. 26.5.3.1(a) Note, printed p. 48", "where bars are lapped, steel should usually not exceed 4 percent")):
    _add("is456_2000." + _n, _v, _u, _I456, f"{_I456E} {_loc}", _ISC + _m)
_add("is456_2000.discrepancy.table2_body_vs_amd4", 55.0, "MPa", _I456, f"{_I456E} Table 2 Note 2 in the reprint body, printed p. 16 vs Amd 4, PDF p. 115",
     _ISX + "the reprint body still prints Table 2 to M80 with Note 2 limit 'greater than M55'; Amendment 4 (appended) substitutes M10-M100 and 'above M60'. "
     "The amended table governs; 55 MPa is the superseded body value")
_add("is456_2000.discrepancy.flexural_vs_repo_fctm", 1.0, "1", _I456, f"{_I456E} Cl. 6.2.2 vs components/sections/concrete_grade.py",
     _ISX + "IS 456 prints the FLEXURAL strength 0.7 sqrt(fck_cube); the repo wall-card ft is 0.3 (0.8 fck)^(2/3) (direct mean tension, EN/fib form on an "
     "ASSUMED cylinder). Different quantities (3.83 vs 2.50 MPa at M30); repo not changed")

# IS 1786:2008 (L077): upload cb9dd818 (sha256 89124bad...), 15 pp, Fourth Revision (May 2008), reaffirmed to 2018; the amendment table is empty.
_I1786 = "L077"
_I1786E = "IS 1786:2008 (Fourth Revision, reaffirmed 2018; no amendment listed in the file)"
_add("is1786_2008.cl3_6.density", 7850.0, "kg/m3", _I1786, f"{_I1786E} Cl. 3.6 and 7.2.1, printed p. 2", _ISC + "density for nominal mass, printed 0.00785 kg/mm2 per metre")
for _g, _fy, _el, _ex, _ts, _agt in (("fe415", 415.0, 14.5, 10.0, 485.0, None), ("fe415d", 415.0, 18.0, 12.0, 500.0, 5.0), ("fe500", 500.0, 12.0, 8.0, 545.0, None),
                                      ("fe500d", 500.0, 16.0, 10.0, 565.0, 5.0), ("fe550", 550.0, 10.0, 6.0, 585.0, None), ("fe550d", 550.0, 14.5, 8.0, 600.0, 5.0),
                                      ("fe600", 600.0, 10.0, 6.0, 660.0, None)):
    _t3 = f"{_I1786E} Table 3, printed p. 6 (PDF p. 8), image checked at 150 dpi"
    _add(f"is1786_2008.t3.{_g}.fy_min", _fy, "MPa", _I1786, _t3, _ISC + f"{_g.upper()} minimum 0.2 percent proof stress / yield stress")
    _add(f"is1786_2008.t3.{_g}.elong_min", _el, "percent", _I1786, _t3, _ISC + f"{_g.upper()} minimum elongation on gauge length 5.65 sqrt(A)")
    _add(f"is1786_2008.t3.{_g}.ts_excess", _ex, "percent", _I1786, _t3, _ISC + f"{_g.upper()} tensile strength at least this much more than the ACTUAL 0.2 percent proof/yield stress")
    _add(f"is1786_2008.t3.{_g}.ts_min", _ts, "MPa", _I1786, _t3, _ISC + f"{_g.upper()} ... but tensile strength not less than this")
    if _agt is not None:
        _add(f"is1786_2008.t3.{_g}.agt_min", _agt, "percent", _I1786, _t3, _ISC + f"{_g.upper()} minimum total elongation at maximum force (test where specified by the purchaser; '-' for non-D grades)")
for _d, _a, _w in ((8, 50.3, 0.395), (10, 78.6, 0.617), (12, 113.1, 0.888), (16, 201.2, 1.58), (20, 314.3, 2.47), (25, 491.1, 3.85), (28, 615.8, 4.83), (32, 804.6, 6.31),
                   (36, 1018.3, 7.99), (40, 1257.2, 9.86)):
    _t1 = f"{_I1786E} Table 1, printed p. 5 (PDF p. 7)"
    _add(f"is1786_2008.t1.d{_d}.area", _a, "mm2", _I1786, _t1, _ISC + f"nominal cross-sectional area, {_d} mm bar (printed; within 0.1 percent of pi d^2/4, last digit not consistently pi or 22/7)")
    _add(f"is1786_2008.t1.d{_d}.mass", _w, "kg/m", _I1786, _t1, _ISC + f"nominal mass per metre, {_d} mm bar")

# IS 13920:2016 (L078): upload bbbf2582 (sha256 1bdc61b2...), 33 pp: First Revision July 2016 + Amd 1 (Sep 2017) + Amd 2 (Nov 2020), reaffirmed 2021.
# IDENTITY: the index row L078 was labelled IS 13920:1993 (retitled to 2016 on 2026-12-06 by coordinator ruling); this is the 2016 revision. Values below are 2016 (+amendments) only, never mixed with 1993.
_I139 = "L078"
_I139E = "IS 13920:2016 (First Revision + Amd 1 2017 + Amd 2 2020, reaffirmed 2021)"
for _n, _v, _u, _loc, _m in (
        ("cl5_2.min_grade", 20.0, "MPa", "Cl. 5.2, printed p. 3", "minimum grade M20 (cube)"),
        ("cl5_2.min_grade_over_15m", 25.0, "MPa", "Cl. 5.2(a), printed p. 3", "M25 for buildings more than 15 m tall in Zones III-V"),
        ("amd2.cl5_3_1.elong_min", 14.5, "percent", "Amd 2 substitutes Cl. 5.3.1, PDF p. 31", "steel elongation at least 14.5 percent"),
        ("amd2.cl5_3_1.ts_over_proof_max", 1.25, "1", "Amd 2 Cl. 5.3.1(b), PDF p. 31", "ratio ultimate stress / 0.2 percent proof stress not more than 1.25"),
        ("amd2.cl5_3_1.grade_415", 415.0, "MPa", "Amd 2 Cl. 5.3.1(d), PDF p. 31", "permitted strength grade: minimum 0.2 percent proof stress 415 MPa (with IS 1786); merge 2026-12-06, was L104 is13920_2016.amd2.grade_415"),
        ("amd2.cl5_3_1.grade_500", 500.0, "MPa", "Amd 2 Cl. 5.3.1(d), PDF p. 31", "permitted strength grade 500 MPa; merge 2026-12-06, was L104 is13920_2016.amd2.grade_500"),
        ("amd2.cl5_3_1.grade_550", 550.0, "MPa", "Amd 2 Cl. 5.3.1(d), PDF p. 31", "permitted strength grade 550 MPa; merge 2026-12-06, was L104 is13920_2016.amd2.grade_550"),
        ("amd2.cl5_3_1.ts_over_proof_min", 1.15, "1", "Amd 2 Cl. 5.3.1(c), PDF p. 31 (original Cl. 5.3.3, deleted by Amd 2, also printed 1.15)", "ratio ultimate / 0.2 percent proof stress at least 1.15"),
        ("cl5_3_2.proof_overstrength_max", 20.0, "percent", "Cl. 5.3.2, printed p. 4 ('strength' -> 'stress' by Amd 2)", "actual 0.2 percent proof stress must not exceed characteristic by more than 20 percent"),
        ("cl6_1.beam_axial_limit", 0.08, "1", "Cl. 6.1, printed p. 4", "beam provisions apply while factored axial compressive stress <= 0.08 fck"),
        ("cl6_2_1.rho_min_coeff", 0.24, "1", "Cl. 6.2.1(b), printed p. 5", "beam rho_min = 0.24 sqrt(fck)/fy on any face"),
        ("cl6_2_2.rho_max", 0.025, "1", "Cl. 6.2.2, printed p. 5", "beam rho_max on any face"),
        ("cl7_1.axial_limit", 0.40, "1", "Cl. 7.1, printed p. 7 (Amd 2 wording)", "factored axial compressive stress in columns limited to 0.40 fck"),
        ("amd1.cl7_1_2.aspect_min", 0.4, "1", "Amd 1 substitutes 0.4 for 0.45 in Cl. 7.1.2, PDF p. 25", "minimum column cross-section aspect ratio (original print 0.45)"),
        ("cl7_2_1.strong_column_ratio", 1.4, "1", "Cl. 7.2.1, printed p. 8", "sum of column design strengths >= 1.4 x sum of beam design strengths at a joint"),
        ("cl8_1.lo_min", 450.0, "mm", "Cl. 8.1(a) (7.6.1 after Amd 1), printed p. 11", "confinement length lo not less than 450 mm (or larger member dimension, or 1/6 clear span)"),
        ("cl8_1.lo_span_fraction", 1.0 / 6.0, "1", "Cl. 8.1(a)(2), printed p. 11", "lo not less than 1/6 of clear span"),
        ("cl8_1.ash_circ_c1", 0.09, "1", "Cl. 8.1(c)(1), printed p. 11, image checked", "circular: Ash >= 0.09 sv Dk (fck/fy)(Ag/Ak - 1)"),
        ("cl8_1.ash_circ_c2", 0.024, "1", "Cl. 8.1(c)(1), printed p. 11", "circular: Ash >= 0.024 sv Dk fck/fy"),
        ("cl8_1.ash_rect_c1", 0.18, "1", "Cl. 8.1(c)(2), printed p. 12", "rectangular: Ash >= 0.18 sv h (fck/fy)(Ag/Ak - 1)"),
        ("cl8_1.ash_rect_c2", 0.05, "1", "Cl. 8.1(c)(2), printed p. 12", "rectangular: Ash >= 0.05 sv h fck/fy"),
        ("cl8_1.h_max", 300.0, "mm", "Cl. 8.1(c)(2), printed p. 12", "longer link dimension h not exceeding 300 mm"),
        ("amd1.cl7_6_1.spacing_db", 6.0, "1", "Amd 1 substitutes Cl. 8.1(b) (renumbered 7.6.1(b)), PDF p. 28", "confinement spacing not more than 6 x smallest longitudinal bar diameter (original also min dim/4 and 100 mm)"),
        ("amd2.cl9_1_1.joint_4faces", 1.5, "1", "Amd 2 substitutes Cl. 9.1.1, PDF p. 32", "joint nominal shear strength 1.5 sqrt(fck) MPa, confined on four faces"),
        ("amd2.cl9_1_1.joint_3faces", 1.2, "1", "Amd 2 Cl. 9.1.1", "1.2 sqrt(fck), confined on three faces"),
        ("amd2.cl9_1_1.joint_other", 1.0, "1", "Amd 2 Cl. 9.1.1", "1.0 sqrt(fck), other joints"),
        ("cl10_1_2.t_min", 150.0, "mm", "Cl. 10.1.2, printed p. 14", "special shear wall minimum thickness"),
        ("cl10_1_2.t_min_coupled", 300.0, "mm", "Cl. 10.1.2(b), printed p. 14", "minimum thickness with coupled shear walls"),
        ("cl10_1_3.Lw_over_tw_min", 4.0, "1", "Cl. 10.1.3, printed p. 14", "minimum wall length to thickness ratio"),
        ("cl10_1_4.squat_limit", 1.0, "1", "Cl. 10.1.4, printed pp. 14-15", "squat hw/Lw < 1; intermediate 1-2; slender > 2"),
        ("cl10_1_4.slender_limit", 2.0, "1", "Cl. 10.1.4, printed p. 15", "slender walls hw/Lw > 2"),
        ("cl10_1_7.two_curtain_tau_coeff", 0.25, "1", "Cl. 10.1.7(a), printed p. 15", "two curtains when factored shear stress > 0.25 sqrt(fck) MPa"),
        ("cl10_1_7.two_curtain_t", 200.0, "mm", "Cl. 10.1.7(b), printed p. 15", "two curtains when wall thickness >= 200 mm"),
        ("cl10_1_8.bar_dia_over_t", 0.1, "1", "Cl. 10.1.8, printed p. 15", "largest bar diameter <= 1/10 of the thickness"),
        ("cl10_1_9.spacing_max", 450.0, "mm", "Cl. 10.1.9, printed p. 15", "max bar spacing = min(Lw/5, 3 tw, 450 mm)"),
        ("t1.rho_h_min", 0.0025, "1", "Table 1, printed p. 15 (PDF p. 17), image checked", "minimum horizontal ratio (all wall types; slender walls amplified)"),
        ("t1.rho_v_web_min", 0.0025, "1", "Table 1, printed p. 15", "minimum vertical web ratio (intermediate, slender)"),
        ("t1.rho_v_be_min", 0.008, "1", "Table 1, printed p. 15", "minimum vertical ratio in each boundary element (intermediate, slender)"),
        ("t1.rho_v_net_coeff", 0.01375, "1", "Table 1, printed p. 15", "(rho_v,net)min = 0.0025 + 0.01375 (tw/Lw)"),
        ("t1.squat_rho_v_factor", 0.5, "1", "Table 1 row (i), printed p. 15 (Amd 1: Lw for tw)", "(rho_v)min = 0.0025 + 0.5 (1 - hw/Lw)(rho_h - 0.0025)"),
        ("cl10_2_1.dw_over_Lw", 0.8, "1", "Cl. 10.2.1, printed p. 15", "effective depth dw = 0.8 Lw for rectangular sections"),
        ("cl10_4_1.trigger", 0.2, "1", "Cl. 10.4.1, printed p. 16", "boundary elements when extreme-fibre compressive stress > 0.2 fck (linear elastic, gross section)"),
        ("cl10_4_1.discontinue", 0.15, "1", "Cl. 10.4.1, printed p. 16", "may be discontinued where stress < 0.15 fck"),
        ("cl10_4_2_1.gravity_factor", 0.8, "1", "Cl. 10.4.2.1, printed p. 16", "gravity load factor 0.8 if gravity gives higher boundary-element axial strength"),
        ("cl10_4_3.rho_min", 0.008, "1", "Cl. 10.4.3, printed p. 16", "boundary element vertical steel >= 0.8 percent"),
        ("cl10_4_3.rho_max", 0.06, "1", "Cl. 10.4.3, printed p. 16", "<= 6 percent"),
        ("cl10_4_3.rho_practical", 0.04, "1", "Cl. 10.4.3, printed p. 16", "practical upper limit 4 percent"),
        ("cl10_4_4.ash_coeff", 0.05, "1", "Cl. 10.4.4, printed p. 16", "boundary-element confinement Ash = 0.05 sv h fck/fy"),
        ("cl10_5_2.coupling_coeff", 0.1, "1", "Cl. 10.5.2, printed p. 16", "diagonal reinforcement when tau_ve > 0.1 sqrt(fck) Ls/D"),
        ("cl10_5_2.asd_coeff", 1.74, "1", "Cl. 10.5.2(a), printed p. 16", "Asd = Vu / (1.74 fy sin alpha)"),
        ("cl10_5_3.anchorage_factor", 1.5, "1", "Cl. 10.5.3, printed p. 16", "diagonal anchorage = 1.5 x development length in tension"),
        ("cl10_7.cj_coeff", 0.92, "1", "Cl. 10.7, printed p. 17", "Ast/Ag >= (0.92/fy)(tau_v - Pu/Ag) across a construction joint"),
        ("annexA.eps_cu", 0.0035, "1", "Annex A-1, printed p. 18 (PDF p. 20), image checked", "concrete strain in the wall moment-of-resistance expressions"),
        ("annexA.c_0416", 0.416, "1", "Annex A-1(a), printed p. 18", "constant in Mu/(fck tw Lw^2) for xu/Lw < xu*/Lw"),
        ("annexA.c_0168", 0.168, "1", "Annex A-1(a), printed p. 18", "constant (0.168 + beta^2/3)"),
        ("amd2.cl3_5.hook_ext_db", 8.0, "1", "Amd 2 Cl. 3.5 / Amd 1 Cl. 6.3.1, 7.4.1 (PDF pp. 25, 31)", "135-degree hook extension 8 bar diameters (original 6)"),
        ("amd1.hook_ext_min", 75.0, "mm", "Amd 1 Cl. 6.3.1(a), 7.4.1, PDF p. 25", "hook extension not less than 75 mm (original 65 mm)")):
    _add("is13920_2016." + _n, _v, _u, _I139, f"{_I139E} {_loc}", _ISC + _m)
_add("is13920_2016.identity.index_row_1993", 1993.0, "1", _I139, "IS 13920:2016 title page (supplied file) vs LITERATURE/MASTER_LITERATURE_INDEX.csv row L078 (previously labelled 1993)",
     _ISX + "the index row L078 was labelled IS 13920:1993 (boundary-element definition 3.1 read earlier from a resource.org copy); the supplied file is "
     "IS 13920:2016 First Revision with Amd 1 and 2. 2016 defines boundary elements in 3.2 and 10.4 ('may have the same thickness as the web'). "
     "No 1993 value is registered; editions are not mixed. Coordinator ruling 2026-12-06: the index row was retitled to IS 13920:2016 (Amd 1, 2); "
     "its note keeps 'previously labelled 1993'. Value 1993 = the superseded label year")
_add("is13920_2016.discrepancy.nbc_spacing", 8.0, "1", _I139, "IS 13920:2016 Amd 1 Cl. 7.6.1(b) vs components/nbc105/annex_a_rc_detailing.py (NBC 105:2025 Annex A 4.3 b)",
     _ISX + "NBC 105:2025 Annex A (governing) limits column confinement spacing to min(Bc/4, 8 db, 100 mm) (4.3 b); IS 13920:2016 Amd 1 prints 6 db only. "
     "Same pattern for beams: NBC Annex A 4.1.3(g), printed p. 63, spaces links over 2d at min(d/4, 8 db, 100 mm) (need not be < 75 mm), while "
     "IS 13920 Amd 1 6.3.5(b) and Fig. 6 give 6 db. NBC kept")
_add("is13920_2016.discrepancy.fe500_elongation", 12.0, "percent", _I139, "IS 13920:2016 Amd 2 Cl. 5.3.1(a) vs IS 1786:2008 Table 3 (L077)",
     _ISX + "plain Fe 500 (IS 1786 minimum elongation 12 percent) does not meet the 14.5 percent of IS 13920 Amd 2; Fe 500D (16 percent) does. "
     "The repo's 'nominal Fe500' Steel02 card is a nominal yield assumption and is not changed")

# EurocodeApplied.com 'Table of concrete design properties' (L079). The supplied PDF 6fc84bf5 (sha256 0aa876e5..., 5 pp, 'Microsoft: Print To PDF', dated
# Sat Dec 05 2026, no text layer) is a PRINTOUT OF THE SAME WEB PAGE, not the primary EN 1992-1-1 Table 3.1. The page states 'EN 1992-1-1:2004+AC:2010
# Sections 3.1.2, 3.1.3, 9.2.1.1(1)'. C12/15-C50/60 columns (fck .. fctd) are printed in the PDF (read from images); C55/67-C90/105 and the rho rows
# were hidden by the page's scroll box and come from the live page (WebFetch 2026-12-06). SECONDARY, REFERENCE ONLY; not cross-checked against the
# primary Table 3.1 (NOT SUPPLIED: NEEDS_CONTEXT for the primary table).
_E79 = "L079"
_E79S = "SECONDARY_REFERENCE_ONLY (web design aid, not a code clause): "
_E79T = "eurocodeapplied.com concrete-design-properties table (EN 1992-1-1:2004+AC:2010 per the page; gamma_c 1.5, fyk 500)"
for _cls, _fck, _cube, _fcm, _fctm, _ecm, _fcd1, _fcd85, _fctd, _rmin, _rw in (
        ("C12_15", 12, 15, 20, 1.57, 27085, 8.00, 6.80, 0.73, 0.130, 0.055), ("C16_20", 16, 20, 24, 1.90, 28608, 10.67, 9.07, 0.89, 0.130, 0.064),
        ("C20_25", 20, 25, 28, 2.21, 29962, 13.33, 11.33, 1.03, 0.130, 0.072), ("C25_30", 25, 30, 33, 2.56, 31476, 16.67, 14.17, 1.20, 0.133, 0.080),
        ("C30_37", 30, 37, 38, 2.90, 32837, 20.00, 17.00, 1.35, 0.151, 0.088), ("C35_45", 35, 45, 43, 3.21, 34077, 23.33, 19.83, 1.50, 0.167, 0.095),
        ("C40_50", 40, 50, 48, 3.51, 35220, 26.67, 22.67, 1.64, 0.182, 0.101), ("C45_55", 45, 55, 53, 3.80, 36283, 30.00, 25.50, 1.77, 0.197, 0.107),
        ("C50_60", 50, 60, 58, 4.07, 37278, 33.33, 28.33, 1.90, 0.212, 0.113), ("C55_67", 55, 67, 63, 4.21, 38214, 36.67, 31.17, 1.97, 0.219, 0.119),
        ("C60_75", 60, 75, 68, 4.35, 39100, 40.00, 34.00, 2.03, 0.226, 0.124), ("C70_85", 70, 85, 78, 4.61, 40743, 46.67, 39.67, 2.15, 0.240, 0.134),
        ("C80_95", 80, 95, 88, 4.84, 42244, 53.33, 45.33, 2.26, 0.252, 0.143), ("C90_105", 90, 105, 98, 5.04, 43631, 60.00, 51.00, 2.35, 0.262, 0.152)):
    _inpdf = _fck <= 50
    _locm = ("L079 PDF pp. 1-2 (image) and live page" if _inpdf else
             "live page only, hidden in the L079 printout: WebFetch 2026-12-06 MODEL SUMMARY of the page, not verbatim page text; formula-consistent only")
    for _n, _v, _u, _m in (("fck", _fck, "MPa", "characteristic cylinder strength"), ("fck_cube", _cube, "MPa", "characteristic cube strength"),
                           ("fcm", _fcm, "MPa", "mean cylinder strength"), ("fctm", _fctm, "MPa", "mean tensile strength"), ("Ecm", _ecm, "MPa", "secant modulus"),
                           ("fcd_acc100", _fcd1, "MPa", "design strength alpha_cc 1.00"), ("fcd_acc085", _fcd85, "MPa", "design strength alpha_cc 0.85"),
                           ("fctd", _fctd, "MPa", "design tensile strength alpha_ct 1.00")):
        _xm = ""
        if _n == "fck_cube" and not _inpdf:
            _xm = ("; NOT derivable from a formula and NOT verbatim: equals fib MC2010 Table 5.1-3 (L066, fib2010.t513.*), "
                   "a different code with the same class names; not verified against EN 1992-1-1:2004 (primary table not supplied)")
        _add(f"ec2_applied.{_cls}.{_n}", _v, _u, _E79, f"{_E79T}; {_locm}", _E79S + f"{_cls.replace('_', '/')} {_m}{_xm}")
    for _n, _v, _m in (("rho_min", _rmin, "minimum longitudinal tension ratio (fyk 500)"), ("rho_w_min", _rw, "minimum shear reinforcement ratio (fyk 500)")):
        _add(f"ec2_applied.{_cls}.{_n}", _v, "percent", _E79,
             f"{_E79T}; live page only, rows hidden in the L079 printout: WebFetch 2026-12-06 MODEL SUMMARY of the page, not verbatim page text; formula-consistent only",
             _E79S + f"{_cls.replace('_', '/')} {_m}")
for _n, _v, _u, _loc, _m in (
        ("fcm_offset", 8.0, "MPa", "Details, PDF p. 3", "fcm = fck + 8 MPa (page cites Table 3.1)"),
        ("fctm_coeff_le_C50", 0.30, "1", "Details, PDF p. 3", "fctm = 0.30 fck^(2/3) for classes <= C50/60"),
        ("fctm_ln_coeff_gt_C50", 2.12, "1", "Details, PDF p. 3", "fctm = 2.12 ln(1 + fcm/10) for classes > C50/60 (2004 edition; the 2023 edition L068 uses 1.1 fck^(1/3))"),
        ("fctk005_factor", 0.7, "1", "Details, PDF p. 3", "fctk,0.05 = 0.7 fctm"),
        ("fctk095_factor", 1.3, "1", "Details, PDF p. 4", "fctk,0.95 = 1.3 fctm"),
        ("Ecm_coeff", 22000.0, "MPa", "Details, PDF p. 4", "Ecm = 22000 (fcm/10)^0.3 MPa, quartzite aggregates (2004 edition; 2023 uses kE fcm^(1/3))"),
        ("Ecm_exponent", 0.3, "1", "Details, PDF p. 4", "exponent of (fcm/10)"),
        ("Ecm_limestone_factor", 0.9, "1", "Notes 1 and Details, PDF pp. 2, 4", "limestone aggregates: reduce Ecm by 10 percent"),
        ("Ecm_sandstone_factor", 0.7, "1", "Notes 1 and Details", "sandstone aggregates: reduce by 30 percent"),
        ("Ecm_basalt_factor", 1.2, "1", "Notes 1 and Details", "basalt aggregates: increase by 20 percent"),
        ("nu_uncracked", 0.2, "1", "General properties table, PDF p. 2", "Poisson's ratio, uncracked"),
        ("nu_cracked", 0.0, "1", "General properties table, PDF p. 2", "Poisson's ratio, cracked"),
        ("gamma_c", 1.5, "1", "Nationally Defined Parameters, PDF p. 1", "partial factor used for the printed fcd/fctd (NDP default shown)"),
        ("fyk_input", 500.0, "MPa", "Input, PDF p. 1", "steel yield strength used for the printed rho rows"),
        ("rho_min_coeff", 0.26, "1", "Details, PDF p. 4", "As,min = max(0.26 fctm/fyk, 0.0013) bt d"),
        ("rho_min_floor", 0.0013, "1", "Details, PDF p. 4", "lower bound of As,min/(bt d)"),
        ("rho_w_min_coeff", 0.08, "1", "Details, PDF p. 4", "rho_w,min = 0.08 sqrt(fck)/fyk")):
    _add("ec2_applied." + _n, _v, _u, _E79, f"{_E79T}; {_loc}", _E79S + _m)
_add("ec2_applied.identity.not_primary_table", 1.0, "1", _E79, "L079 PDF title/producer vs index row L079",
     _E79S + "DOCUMENTED_DISCREPANCY: the index row describes EN 1992-1-1 Table 3.1 (with eps_c1 = 0.7 fcm^0.31); the supplied PDF is a browser printout of "
     "eurocodeapplied.com, which prints no eps_c1 or eps_cu rows. The primary EN 1992-1-1:2004 Table 3.1 was not supplied (NEEDS_CONTEXT); "
     "concrete_grade.EN1992_EPS_C1_COEFFICIENTS stays unverified by this source")

# ------------------------------------------------------------------ Task 11 (2026-12-09): L118 Bhandary 2021, L119 Lamichhane 2025, L120 Chaulagain 2015, L121 Amini and Rezaee 2026
# REFERENCE ONLY. None of these values is a model default and no default changed. NBC 105:2025 governs every seismic load, mass, analysis and acceptance check of the thesis.
# Provenance class = first token of each meaning before ':'. DIRECT_PUBLISHED = number printed by the authors (table, text or equation); SECONDARY_CITED = number the paper
# quotes from another work (not re-read there); DERIVED_FROM_PUBLISHED = arithmetic on printed numbers (the arithmetic is in the meaning); DOCUMENTED_DISCREPANCY = a printed number
# that does not reproduce from the paper's own inputs or disagrees with another printed number of the same paper; NBC2020_AS_QUOTED = value of NBC 105 (2020) as quoted by L119,
# NOT an NBC 105:2025 value. All four PDFs were read 2026-12-09; uploads hashed in LITERATURE/MASTER_LITERATURE_INDEX.csv. Edit ledger: engineering/agent_edits/20261209_literature_L118_L121_site_ssi_hazard.md.
_DP = "DIRECT_PUBLISHED: "
_SC = "SECONDARY_CITED: "
_DF = "DERIVED_FROM_PUBLISHED: "
_DD = "DOCUMENTED_DISCREPANCY: "

# ---- L118 Bhandary, Paudyal and Okamura 2021, Environmental Earth Sciences 80:459, doi:10.1007/s12665-021-09754-9 (16 pages; two byte-identical uploads)
_B = "L118"
_BP = "Bhandary et al. 2021 "
for _n, _v, _u, _loc, _m in (
        ("kramer.coeff", 0.1, "s", "Eq. 1, p. 8", _SC + "T = 0.1 N seconds for an N-storey RC frame; the paper attributes the rule to Kramer (1996), which was not read here"),
        ("method.sampling", 100.0, "Hz", "Materials and methods, p. 6", _DP + "sampling rate of the NewPIC three-axis velocity sensor"),
        ("method.sensor_natural_frequency", 4.5, "Hz", "Fig. 6, p. 6", _DP + "sensor natural frequency printed in the figure"),
        ("method.record_length", 300.0, "s", "p. 7", _DP + "length of each noise record (30,000 samples)"),
        ("method.window_samples", 2048.0, "1", "p. 7", _DP + "samples per Fourier window (20.48 s)"),
        ("method.windows_per_record", 15.0, "1", "p. 7", _DP + "windows per component and record"),
        ("method.windows_used_min", 7.0, "1", "p. 8", _DP + "fewest windows kept per point after removing noisy windows"),
        ("method.windows_used_max", 12.0, "1", "p. 8", _DP + "most windows kept per point"),
        ("method.parzen_bandwidth", 0.5, "Hz", "p. 8", _DP + "Parzen smoothing window bandwidth"),
        ("survey.buildings", 33.0, "1", "Abstract and Table 1, p. 11", _DP + "tall buildings measured"),
        ("survey.storeys_min", 7.0, "1", "Abstract, p. 1", _DP + "fewest storeys of a surveyed building"),
        ("survey.storeys_max", 19.0, "1", "Abstract, p. 1", _DP + "most storeys of a surveyed building"),
        ("survey.storey_height", 3.0, "m", "p. 2", _DP + "storey height, printed as one storey about 3 m"),
        ("result.building_period_min", 0.33, "s", "Results, p. 8 and Concluding remarks, p. 13", _DP + "shortest predominant period of a surveyed building"),
        ("result.building_period_max", 1.92, "s", "Results, p. 8 and Concluding remarks, p. 13", _DP + "longest predominant period of a surveyed building"),
        ("result.fraction_close", 25.0, "%", "Abstract and p. 13", _DP + "share of buildings whose period is close to the ground period (stated as about 25 percent)"),
        ("result.fraction_almost_equal", 35.0, "%", "Abstract and p. 13", _DP + "share of buildings whose period is almost equal to the ground period (stated as about 35 percent)"),
        ("band.almost_equal_max", 0.16, "s", "p. 8", _DP + "building-ground period difference up to 0.16 s counts as almost equal"),
        ("band.close_max", 0.32, "s", "p. 8", _DP + "difference from 0.16 s up to 0.32 s counts as close; above 0.32 s is far"),
        ("geology.sediment_thickness_max_intro", 600.0, "m", "Introduction, p. 2", _DP + "deepest lacustrine deposit, printed as 350 m to 600 m"),
        ("geology.sediment_thickness_max_geology", 650.0, "m", "Geological setting, p. 3", _DP + "basin-fill thickness, printed as 350 m to 650 m"),
        ("discrepancy.sediment_thickness_difference", 50.0, "m", "p. 2 against p. 3", _DD + "the same paper prints a 600 m and a 650 m upper bound for the basin sediment; the value is the difference"),
        ("gorkha.shaking_duration", 60.0, "s", "Abstract and p. 2", _SC + "duration of strong shaking in the valley, printed as more than 60 s (records of other studies)"),
        ("gorkha.ground_period", 4.0, "s", "Abstract, p. 1", _SC + "dominant ground period during the 2015 shaking, printed as about 4 s; the authors cite Takai et al. 2016, not read here"),
        ("gorkha.tall_building_damage_period_min", 3.0, "s", "p. 2", _SC + "Takai et al. 2016 as quoted: natural period range 3 s to 5 s that long-period basin oscillations could damage"),
        ("gorkha.tall_building_damage_period_max", 5.0, "s", "p. 2", _SC + "upper end of the same quoted range"),
        ("basin.resonance_frequency_min", 0.3, "Hz", "p. 2", _SC + "resonant frequency of the central basin, 0.3 Hz to 0.488 Hz (Yamada et al. 2016, Paudyal et al. 2012a as quoted)"),
        ("basin.resonance_frequency_max", 0.488, "Hz", "p. 2", _SC + "upper end of the same quoted range"),
        ("dudbc.inspected", 50.0, "1", "p. 6", _DP + "tall buildings rapidly inspected by DUDBC after the earthquake"),
        ("dudbc.red", 2.0, "1", "p. 6", _DP + "red-tagged buildings among those inspected"),
        ("dudbc.yellow", 42.0, "1", "p. 6", _DP + "yellow-tagged buildings, as printed"),
        ("dudbc.green", 6.0, "1", "p. 6", _DP + "green-tagged buildings, as printed"),
        ("discrepancy.table1_green_count", 24.0, "1", "Table 1, p. 11 against p. 6", _DD + "Table 1 shows 24 of the 33 surveyed buildings with a green label, more than the 6 green tags printed for all 50 inspected buildings; the printed tag counts cannot contain Table 1")):
    _add("bhandary2021." + _n, _v, _u, _B, f"{_BP}{_loc}", _m)

# Table 1 (p. 11), transcribed from the page image: building number, storeys, DUDBC label (0 green, 1 yellow, 2 red), TBX, TBY, TGAvg (s), the printed delta T (s).
# The printed 0.1N column is not stored: it equals 0.1 N for every row (tests check it) and kramer.coeff holds the coefficient.
_B_TABLE1 = (
    (1, 10, 0, 1.25, 1.47, 0.89, 0.58), (2, 14, 1, 0.91, 0.89, 0.85, 0.05), (3, 18, 0, 0.95, 0.89, 0.79, 0.16), (4, 18, 1, 1.72, 1.59, 1.02, 0.70),
    (5, 16, 0, 1.25, 1.11, 0.80, 0.45), (6, 12, 0, 0.90, 0.85, 1.15, 0.25), (7, 15, 0, 0.91, 1.00, 0.56, 0.44), (8, 10, 1, 0.62, 0.60, 0.85, 0.23),
    (9, 10, 0, 0.70, 0.74, 0.79, 0.05), (10, 12, 0, 0.61, 0.69, 1.28, 0.59), (11, 13, 0, 0.87, 0.89, 1.11, 0.22), (12, 14, 1, 0.89, 0.91, 1.14, 0.23),
    (13, 17, 2, 1.82, 1.92, 1.85, 0.07), (14, 19, 0, 1.54, 1.43, 0.89, 0.65), (15, 10, 0, 0.64, 0.62, 2.08, 1.44), (16, 8, 0, 0.79, 0.82, 0.67, 0.15),
    (17, 8, 0, 0.50, 0.51, 1.00, 0.49), (18, 15, 1, 0.95, 0.98, 1.37, 0.39), (19, 14, 0, 0.89, 0.89, 1.00, 0.11), (20, 13, 0, 0.71, 0.82, 1.47, 0.65),
    (21, 10, 0, 0.82, 0.76, 1.00, 0.18), (22, 15, 0, 0.79, 0.82, 0.93, 0.11), (23, 13, 0, 0.71, 0.71, 1.11, 0.40), (24, 11, 0, 0.64, 0.79, 1.00, 0.21),
    (25, 13, 1, 0.79, 0.74, 1.10, 0.31), (26, 10, 0, 0.60, 0.57, 0.89, 0.29), (27, 10, 0, 0.71, 0.66, 1.15, 0.44), (28, 7, 2, 0.42, 0.42, 0.51, 0.09),
    (29, 7, 1, 0.56, 0.62, 0.76, 0.14), (30, 9, 0, 0.64, 0.64, 0.79, 0.15), (31, 12, 0, 0.56, 0.68, 0.53, 0.16), (32, 10, 0, 0.54, 0.50, 0.69, 0.15),
    (33, 7, 0, 0.34, 0.33, 0.85, 0.51))
for _no, _N, _dm, _x, _y, _g, _dt in _B_TABLE1:
    _k = f"bhandary2021.table1.b{_no:02d}."
    _loc = f"{_BP}Table 1, p. 11 (page image checked), building {_no}"
    _add(_k + "N", _N, "1", _B, _loc, _DP + "number of storeys")
    _add(_k + "damage_code", _dm, "1", _B, _loc, _DP + "DUDBC label after the 2015 earthquake: 0 green, 1 yellow, 2 red")
    _add(_k + "TBX", _x, "s", _B, _loc, _DP + "predominant period of the building, longitudinal direction (FSR peak)")
    _add(_k + "TBY", _y, "s", _B, _loc, _DP + "predominant period of the building, transverse direction (FSR peak)")
    _add(_k + "TGAvg", _g, "s", _B, _loc, _DP + "average predominant period of the nearby free-field ground (HVSR peak)")
    _add(_k + "dT", _dt, "s", _B, _loc, _DP + "printed delta T between ground and building; the header defines it as |TGAvg - TBY| but only 21 of the 33 rows fit that definition (tests list the others)")

# ---- L119 Lamichhane, Bhattarai, Rajan, Sharma and Pokhrel 2025, Geoenvironmental Disasters 12:15, doi:10.1186/s40677-025-00320-0 (23 pages, open access CC BY 4.0)
_L = "L119"
_LP = "Lamichhane et al. 2025 "
_L_T4 = {"biratnagar": (0.30, 0.06, 0.20, 0.38), "dhangadhi": (0.32, 0.07, 0.25, 0.49), "bharatpur": (0.39, 0.07, 0.25, 0.50), "tulsipur": (0.33, 0.09, 0.15, 0.45),
         "kathmandu": (0.47, 0.10, 0.33, 0.61), "pokhara": (0.39, 0.09, 0.19, 0.49), "chautara": (0.42, 0.10, 0.23, 0.61), "gamgadhi": (0.41, 0.11, 0.29, 0.61)}
_L_T5 = {"biratnagar": (0.54, 0.11, 0.41, 0.70), "dhangadhi": (0.62, 0.16, 0.50, 0.99), "bharatpur": (0.77, 0.34, 0.35, 1.55), "tulsipur": (0.64, 0.24, 0.40, 1.00),
         "kathmandu": (0.82, 0.27, 0.35, 1.13), "pokhara": (0.73, 0.21, 0.35, 0.99), "chautara": (0.77, 0.23, 0.44, 1.13), "gamgadhi": (0.71, 0.24, 0.45, 1.13)}
for _tab, _T, _rp in (("table4", _L_T4, 475), ("table5", _L_T5, 2475)):
    for _city, _vals in _T.items():
        for _stat, _val in zip(("mean", "std", "min", "max"), _vals):
            _add(f"lamichhane2025.{_tab}.{_city}.{_stat}", _val, "g", _L, f"{_LP}Table {_tab[-1]}, p. 16 (page image checked)",
                 _DP + f"{_stat} of the PGA estimates of the reviewed PSHA studies, {_rp}-year return period, {_city.capitalize()}; studies mix bedrock and soil results, so this is a spread of estimates, not a hazard value")
for _n, _v, _u, _loc, _m in (
        ("nbc2020.pga475.kathmandu", 0.35, "g", "p. 13", _DP.replace("DIRECT_PUBLISHED", "NBC2020_AS_QUOTED") + "NBC 105 (2020) PGA for a 475-year return period, Kathmandu, as quoted by the review; NOT an NBC 105:2025 value"),
        ("nbc2020.pga475.pokhara", 0.30, "g", "p. 13", "NBC2020_AS_QUOTED: NBC 105 (2020) PGA475 Pokhara as quoted; NOT an NBC 105:2025 value"),
        ("nbc2020.pga475.dhangadhi", 0.40, "g", "p. 13", "NBC2020_AS_QUOTED: NBC 105 (2020) PGA475 Dhangadhi as quoted; NOT an NBC 105:2025 value"),
        ("nbc2020.pga475.biratnagar", 0.35, "g", "p. 13", "NBC2020_AS_QUOTED: NBC 105 (2020) PGA475 Biratnagar as quoted; NOT an NBC 105:2025 value"),
        ("nbc2020.pga475.bharatpur_tulsipur", 0.40, "g", "p. 13", "NBC2020_AS_QUOTED: NBC 105 (2020) PGA475 for both Siwalik cities as quoted; NOT an NBC 105:2025 value"),
        ("nbc2020.pga475.chautara", 0.30, "g", "p. 13", "NBC2020_AS_QUOTED: NBC 105 (2020) PGA475 Chautara as quoted; NOT an NBC 105:2025 value"),
        ("nbc2020.pga475.gamgadhi", 0.25, "g", "p. 13", "NBC2020_AS_QUOTED: NBC 105 (2020) PGA475 Gamgadhi as quoted; NOT an NBC 105:2025 value"),
        ("nbc1994.pga", 0.33, "g", "p. 2", "NBC2020_AS_QUOTED: PGA of the first Nepal code NBC 105 (1994) as quoted; historical, NOT an NBC 105:2025 value"),
        ("nbc2020.spectrum_plateau_text", 0.75, "g", "p. 15", _DD + "text gives 0.75 g for 0.1 s to 0.5 s as the NBC 105 (2020) spectral acceleration, while the NBC curve drawn in Fig. 10 plateaus visibly higher; not resolved here and not an NBC 105:2025 value"),
        ("review.gmpe_unique", 36.0, "1", "p. 8", _DP + "unique ground motion prediction equations used across the reviewed studies"),
        ("review.gmpe_subduction", 19.0, "1", "p. 8", _DP + "unique equations used for the subduction zone"),
        ("review.gmpe_shallow_crustal", 17.0, "1", "p. 8", _DP + "unique equations used for the active shallow crustal zone"),
        ("kathmandu.pga475_rout2015", 0.33, "g", "Introduction, p. 2", _DP + "PGA475 for Kathmandu from Rout et al. 2015, as compared by the review"),
        ("kathmandu.pga475_chaulagain2015", 0.77, "g", "Introduction, p. 2", _DP + "PGA475 for Kathmandu from Chaulagain et al. 2015 (soil conditions included), as compared by the review"),
        ("kathmandu.pga475_parajuli2010", 0.51, "g", "p. 8", _DP + "highest PGA475 near Kathmandu from Parajuli et al. 2010 (soft-soil condition, 5 percent damping)"),
        ("kathmandu.pga200_rajaure2021", 0.23, "g", "p. 12", _DP + "PGA for a 200-year return period, Kathmandu Valley, Rajaure 2021"),
        ("kathmandu.pga500_rajaure2021", 0.40, "g", "p. 12", _DP + "PGA for a 500-year return period, Kathmandu Valley, Rajaure 2021"),
        ("pokhara.pga475_baruwal2020_bedrock", 0.387, "g", "Table 3, p. 14", _DP + "PGA475 Pokhara valley, bedrock, Baruwal et al. 2020"),
        ("pokhara.pga475_baruwal2020_soil", 0.525, "g", "Table 3, p. 14", _DP + "PGA475 Pokhara valley, soil, Baruwal et al. 2020")):
    _add("lamichhane2025." + _n, _v, _u, _L, f"{_LP}{_loc}", _m)

# ---- L120 Chaulagain, Rodrigues, Silva, Spacone and Varum 2015, Natural Hazards 78:583-602, doi:10.1007/s11069-015-1734-6 (20 pages; printed page = PDF page + 582)
_C = "L120"
_CP = "Chaulagain et al. 2015 "
for _pe, _lo, _hi in ((10, 0.22, 0.50), (5, 0.30, 0.64), (2, 0.42, 0.85), (1, 0.51, 1.07)):
    _add(f"chaulagain2015.pga_range.p{_pe:02d}_lo", _lo, "g", _C, f"{_CP}Section 3.1, p. 595", _DP + f"lowest mapped PGA in Nepal for {_pe} percent probability of exceedance in 50 years (soil: USGS Vs30 map)")
    _add(f"chaulagain2015.pga_range.p{_pe:02d}_hi", _hi, "g", _C, f"{_CP}Section 3.1, p. 595", _DP + f"highest mapped PGA in Nepal for {_pe} percent probability of exceedance in 50 years")
for _n, _v, _u, _loc, _m in (
        ("uhs.kathmandu_475", 0.67, "g", "Section 3.2, p. 597", _DP + "maximum spectral acceleration of the 5 percent damped uniform hazard spectrum, Kathmandu, 475-year return period"),
        ("uhs.biratnagar_475", 0.70, "g", "Section 3.2, p. 597", _DP + "same, Biratnagar"),
        ("uhs.pokhara_475", 0.66, "g", "Section 3.2, p. 597", _DP + "same, Pokhara"),
        ("uhs.lamjung_475", 0.97, "g", "Section 3.2, p. 597", _DP + "same, Lamjung district"),
        ("uhs.kathmandu_2475", 1.38, "g", "Section 3.2, p. 597", _DP + "maximum spectral acceleration, Kathmandu, 2475-year return period"),
        ("hazard.b_value", 0.85, "1", "Section 2.1.2, p. 588", _SC + "Gutenberg-Richter b value, taken from Thapa and Guoxin 2013"),
        ("hazard.source_zones", 23.0, "1", "Section 2.1.2, p. 588", _SC + "area source zones, taken from Thapa and Guoxin 2013"),
        ("hazard.gmpe_logic_tree_members", 5.0, "1", "Section 2.1.1, p. 587", _DP + "ground motion prediction equations in the logic tree (Boore-Atkinson 2008, Chiou-Youngs 2008, Campbell-Bozorgnia 2008, Atkinson-Boore 2003, Youngs et al. 1997)"),
        ("hazard.vs30_min", 268.0, "m/s", "Fig. 4, p. 594", _DP + "lowest Vs30 class of the USGS map legend used for site effects"),
        ("hazard.vs30_max", 760.0, "m/s", "Fig. 4, p. 594", _DP + "highest Vs30 class of the map legend"),
        ("site.amplification_short", 1.5, "1", "Section 3.3, p. 597", _SC + "soft-soil spectral amplification for short periods, Steward et al. 2015 as quoted"),
        ("site.amplification_long", 2.0, "1", "Section 3.3, p. 597", _SC + "soft-soil spectral amplification for longer periods, Steward et al. 2015 as quoted"),
        ("consequence.moderate", 0.30, "1", "Table 7, p. 594", _DP + "damage ratio for moderate damage"),
        ("consequence.extensive", 0.60, "1", "Table 7, p. 594", _DP + "damage ratio for extensive damage"),
        ("consequence.collapse", 1.00, "1", "Table 7, p. 594", _DP + "damage ratio for collapse"),
        ("stock.rc_ccp_share", 7.54, "%", "Table 3, p. 591", _DP + "current construction practice RC buildings, share of all Nepal buildings (2011 census)"),
        ("stock.rc_nbc_share", 0.80, "%", "Table 3, p. 591", _DP + "RC buildings designed to the Nepal building code, share of all buildings"),
        ("stock.rc_nbc_plus_share", 0.80, "%", "Table 3, p. 591", _DP + "RC buildings to the modified code (NBC+), share of all buildings"),
        ("stock.rc_wds_share", 0.80, "%", "Table 3, p. 591", _DP + "well-designed RC structures, share of all buildings")):
    _add("chaulagain2015." + _n, _v, _u, _C, f"{_CP}{_loc}", _m)
_C_Z = (6.5, 6.5, 6.5, 6.5, 6.5, 6.5, 7.0, 6.5, 8.0, 8.5, 8.5, 8.0, 7.5, 8.5, 8.5, 8.5, 8.5, 8.0, 6.5, 6.5, 6.5, 6.5, 6.5)
for _i, _mw in enumerate(_C_Z, 1):
    _add(f"chaulagain2015.table2.z{_i:02d}.Mmax", _mw, "1", _C, f"{_CP}Table 2, p. 589 (table credited to Thapa and Guoxin 2013)", _DP + f"maximum magnitude Mw of area source zone Z{_i}")
_C_T5 = {"ccp": (0.38, (0.25, 0.13), (0.71, 0.17), (1.22, 0.27)), "nbc": (0.32, (0.35, 0.17), (0.85, 0.20), (1.35, 0.32)),
         "nbc_plus": (0.25, (0.45, 0.17), (1.00, 0.35), (1.57, 0.32)), "wds": (0.21, (0.57, 0.20), (1.33, 0.30), (1.73, 0.38))}
for _typ, (_ty, *_states) in _C_T5.items():
    _add(f"chaulagain2015.table5.{_typ}.Ty", _ty, "s", _C, f"{_CP}Table 5, p. 592 (page image checked)", _DP + f"yield period of the low-rise RC typology {_typ}")
    for _st, (_mu, _sg) in zip(("moderate", "extensive", "collapse"), _states):
        _add(f"chaulagain2015.table5.{_typ}.{_st}.mu", _mu, "g", _C, f"{_CP}Table 5, p. 592",
             _DP + f"mean spectral acceleration at the yield period for {_st} damage, typology {_typ}; the table prints no unit, g is read from the text 'spectral acceleration' and is NOT_PRINTED")
        _add(f"chaulagain2015.table5.{_typ}.{_st}.sigma", _sg, "g", _C, f"{_CP}Table 5, p. 592",
             _DP + f"standard deviation for {_st} damage, typology {_typ}; unit not printed, same reading as mu")

# ---- L121 Amini and Rezaee 2026, Innovative Infrastructure Solutions 11:549, doi:10.1007/s41062-026-02940-3 (18 pages)
_A = "L121"
_AP = "Amini and Rezaee 2026 "
for _n, _v, _u, _loc, _m in (
        ("model.plan_side", 40.0, "m", "Methodology, p. 7", _DP + "square plan, 20 bays of 2 m in each direction"),
        ("model.storey_height", 4.0, "m", "p. 7", _DP + "storey height of all three structures"),
        ("model.height_50", 200.0, "m", "p. 7", _DP + "height of the 50-storey structure"),
        ("model.height_60", 240.0, "m", "p. 7", _DP + "height of the 60-storey structure"),
        ("model.height_70", 280.0, "m", "p. 7", _DP + "height of the 70-storey structure"),
        ("model.slab_thickness", 0.1, "m", "p. 8", _DP + "slab thickness, modelled as a membrane"),
        ("model.wall_reinforcement_ratio", 1.5, "%", "p. 8", _DP + "longitudinal and transverse reinforcement of the core shear walls as a percentage of the wall concrete section"),
        ("ssi.soil_density", 1600.0, "kg/m3", "p. 9", _DP + "soil unit weight printed as 1600 kg/m3; used as a mass density in G = 0.78 rho Vs^2"),
        ("ssi.vs", 750.0, "m/s", "p. 9 calculation", _DP + "shear wave velocity of the foundation soil (site class C in the paper)"),
        ("ssi.g0_reduction", 0.78, "1", "p. 9 calculation", _DP + "G = 0.78 G0, strain-compatible shear modulus reduction"),
        ("ssi.springs", 128.0, "1", "p. 9", _DP + "equivalent soil springs under the 40 m x 40 m foundation"),
        ("ssi.spring_area_side", 3.5, "m", "p. 9", _DP + "side of the effective square area assigned to each spring (printed as 3.5 m; 40 x 40 / 128 gives 3.54 m)"),
        ("ssi.poisson", 0.3, "1", "p. 9 calculation", _DF + "2 - nu = 1.7 in the printed spring formulas gives nu = 0.3; the paper prints the symbol gamma and also uses gamma for the soil unit weight"),
        ("ssi.effective_height_ratio", 0.7, "1", "p. 9", _DP + "effective structural height is 70 percent of the total height"),
        ("ssi.alpha", 1.0, "1", "p. 9 calculation", _DP + "effective weight ratio alpha used in the effective period formula"),
        ("ssi.alpha_theta", 1.0, "1", "p. 9 calculation", _DP + "dynamic stiffness modification factor of the foundation"),
        ("ssi.ra", 22.57, "m", "p. 9 calculation", _DP + "characteristic foundation radius sqrt(A/pi) for 40 m x 40 m"),
        ("ssi.rm", 22.83, "m", "p. 9 calculation", _DP + "characteristic foundation radius (4 Io / pi)^(1/4) with Io = 40^4/12"),
        ("ssi.G", 702.0, "MPa", "p. 9 calculation", _DD + "G printed as 702e6 N/m2 (702 MPa); the number equals 0.78 x 1600 x 750^2, while the printed formula divides by 9.81, which would give 71.6 MPa"),
        ("ssi.base_damping", 0.05, "1", "p. 10", _DP + "5 percent term in beta_e = beta_0 + 0.05 / (Te/T)^3"),
        ("ssi.foundation_damping", 0.0, "1", "p. 10", _DP + "foundation damping ratio beta_0 used"),
        ("ssi.weight_50", 5.2769e8, "N", "Table 2, p. 8", _DP + "structural weight of the 50-storey structure from the finite element model"),
        ("ssi.weight_60", 6.1992e8, "N", "Table 2, p. 8", _DP + "structural weight, 60-storey"),
        ("ssi.weight_70", 6.9326e8, "N", "Table 2, p. 8", _DP + "structural weight, 70-storey"),
        ("table2.k_long", 5.80e8, "N/m", "Table 2, p. 8", _DP + "longitudinal stiffness of each equivalent spring, identical for 50, 60 and 70 storeys"),
        ("table2.k_rot", 2.48e11, "N*m", "Table 2, p. 8", _DP + "rotational stiffness of each equivalent spring; the table prints the unit N/m, physically moment per radian"),
        ("table2.damping_50", 0.0312, "1", "Table 2, p. 8", _DP + "effective damping ratio, 50-storey"),
        ("table2.damping_60", 0.036, "1", "Table 2, p. 8", _DD + "effective damping ratio, 60-storey, as printed; 0.05/(6.04/5.12)^3 gives 0.0305, so the printed value does not reproduce"),
        ("table2.damping_70", 0.032, "1", "Table 2, p. 8", _DP + "effective damping ratio, 70-storey"),
        ("table2.Te_50", 4.71, "s", "Table 2, p. 8", _DP + "effective period with soil-structure interaction from the closed formula, 50-storey"),
        ("table2.Te_60", 6.04, "s", "Table 2, p. 8", _DP + "effective period, 60-storey"),
        ("table2.Te_70", 7.93, "s", "Table 2, p. 8", _DP + "effective period, 70-storey"),
        ("table2.T_fe_ssi_50", 4.74, "s", "Table 2, p. 8", _DP + "first-mode period from the finite element model with springs, 50-storey"),
        ("table2.T_fe_ssi_60", 5.96, "s", "Table 2, p. 8", _DP + "same, 60-storey"),
        ("table2.T_fe_ssi_70", 7.77, "s", "Table 2, p. 8", _DP + "same, 70-storey"),
        ("table2.T_fixed_50", 4.026, "s", "Table 2, p. 8", _DP + "first-mode period without soil-structure interaction, 50-storey"),
        ("table2.T_fixed_60", 5.12, "s", "Table 2, p. 8", _DP + "same, 60-storey"),
        ("table2.T_fixed_70", 6.83, "s", "Table 2, p. 8", _DP + "same, 70-storey"),
        ("table3.validation_present", 0.924, "rad/s", "Table 3, p. 9", _DP + "first-mode frequency of the present 70-storey model (the fixed-base period 6.83 s equals 0.920 rad/s)"),
        ("table3.validation_reference", 0.989, "rad/s", "Table 3, p. 9", _DP + "first-mode frequency of the reference 70-storey tubular frame with a shear wall core (Maleknezhad and Rahgozar, as cited)"),
        ("table3.validation_difference", 6.57, "%", "Table 3, p. 9", _DP + "printed difference; (0.989 - 0.924)/0.989 gives 6.57 percent"),
        ("table4.period_increase_50", 14.5, "%", "Table 4 and Conclusion, pp. 9, 17", _DD + "printed SSI period increase, 50-storey; 14.5 percent equals (Te - T)/Te, not the increase over the fixed-base period (17.7 percent)"),
        ("table4.period_increase_60", 14.1, "%", "Table 4 and Conclusion, pp. 9, 17", _DD + "printed SSI period increase, 60-storey; equals (T_fe_ssi - T_fixed)/T_fe_ssi, the increase over the fixed-base period is 16.4 percent"),
        ("table4.period_increase_70", 12.1, "%", "Table 4 and Conclusion, pp. 9, 17", _DD + "printed SSI period increase, 70-storey; same basis as the 60-storey row, increase over the fixed-base period is 13.8 percent"),
        ("conclusion.accel_reduction_50", 32.7, "%", "Abstract and Conclusion, pp. 1, 17", _DP + "reduction of storey accelerations by SSI, up to, 50-storey (average of 11 records)"),
        ("conclusion.accel_reduction_60", 49.0, "%", "Abstract and Conclusion, pp. 1, 17", _DP + "same, 60-storey"),
        ("conclusion.accel_reduction_70", 49.3, "%", "Abstract and Conclusion, pp. 1, 17", _DP + "same, 70-storey"),
        ("conclusion.drift_increase_50", 29.5, "%", "Abstract and Conclusion, pp. 1, 17", _DP + "increase of storey drifts by SSI, up to, 50-storey"),
        ("conclusion.drift_increase_60", 38.6, "%", "Abstract and Conclusion, pp. 1, 17", _DP + "same, 60-storey"),
        ("conclusion.drift_increase_70", 40.1, "%", "Abstract and Conclusion, pp. 1, 17", _DP + "same, 70-storey"),
        ("conclusion.base_shear_reduction_50", 26.1, "%", "Abstract and Conclusion, pp. 1, 17", _DP + "reduction of base shear by SSI, 50-storey"),
        ("conclusion.base_shear_reduction_60", 29.1, "%", "Abstract and Conclusion, pp. 1, 17", _DP + "same, 60-storey"),
        ("conclusion.base_shear_reduction_70", 31.2, "%", "Abstract and Conclusion, pp. 1, 17", _DP + "same, 70-storey"),
        ("conclusion.energy_reduction_50", 18.6, "%", "Abstract and Conclusion, pp. 1, 17", _DP + "reduction of absorbed energy by SSI, 50-storey"),
        ("conclusion.energy_reduction_60", 19.7, "%", "Abstract and Conclusion, pp. 1, 17", _DP + "same, 60-storey"),
        ("conclusion.energy_reduction_70", 20.35, "%", "Abstract and Conclusion, pp. 1, 17", _DP + "same, 70-storey"),
        ("discrepancy.I_theta_printed_over_recomputed", 9.8104, "1", "p. 9 calculation", _DD + "printed I_theta 80118.27 against m (a^2 + b^2)/12 with the printed m = 4000 and a = b = 3.5, which gives 8166.67; the ratio is about g and the unit is printed as N.m2"),
        ("discrepancy.k_bar_weight_as_mass", 8.98e8, "N/m", "p. 9 calculation", _DD + "structural stiffness printed as 4 pi^2 (0.7 W)/T^2 with W the weight in N used as a mass; dividing W by g gives 9.17e7 N/m. The value is not used by the effective period formula"),
        ("discrepancy.Te_over_T_printed_as_T_over_Te", 1.17, "1", "p. 10", _DD + "the paper prints T/Te = 1.17 but the ratio is Te/T = 4.71/4.026"),
        ("table5.accel_reduction_hu", 22.0, "%", "Table 5, p. 9", _SC + "acceleration reduction of a conventional hybrid system, Hu et al. as quoted"),
        ("table5.accel_reduction_fathi", 28.5, "%", "Table 5, p. 9", _SC + "acceleration reduction of a base isolation system, Fathi et al. as quoted"),
        ("table5.accel_reduction_present", 32.7, "%", "Table 5, p. 9", _DP + "acceleration reduction of the present system, as printed in the comparison")):
    _add("amini2026." + _n, _v, _u, _A, f"{_AP}{_loc}", _m)
_A_REC = (("Imperial Valley-01 1938 El Centro Array 9", 5.0, 213.44), ("Imperial Valley-03 1951 El Centro Array 9", 5.6, 215.24), ("Imperial Valley-04 1953 El Centro Array 9", 5.5, 210.49),
          ("Northern California-03 1954 Ferndale City Hall", 5.6, 211.23), ("Hollister-01 1961 Hollister City Hall", 5.6, 219.31), ("Hollister-02 1961 Hollister City Hall", 5.5, 198.77),
          ("Northern California-05 1967 Ferndale City Hall", 5.6, 229.61), ("Northern California-06 1967 Hollister City Hall", 5.2, 199.72), ("Lytle Creek 1970 Colton-So Cal Edison", 5.33, 301.95),
          ("San Fernando 1971 Whittier Narrows Dam", 6.61, 298.7), ("San Fernando 1971 LA-Hollywood Storage FF", 6.61, 316.46))
for _i, (_name, _mw, _vs) in enumerate(_A_REC, 1):
    _add(f"amini2026.table1.r{_i:02d}.Mw", _mw, "1", _A, f"{_AP}Table 1, p. 7 (page image checked), {_name}", _DP + "moment magnitude of the far-fault record used in the linear time history")
    _add(f"amini2026.table1.r{_i:02d}.Vs30", _vs, "m/s", _A, f"{_AP}Table 1, p. 7, {_name}", _DP + "Vs30 of the recording station; the foundation model itself uses Vs 750 m/s")


# ------------------------------------------------------------------ Task 12 (2026-12-09): L122 Lak 2023, L123 Kim and Kang 2017, L124 Kavyashree 2022, L125 Xue 2023, L126 Kamgar and Rahgozar 2017, L127 Shayanfar 2020
# REFERENCE ONLY (SOURCE_CHECKED). No value here is a model default and no default changed; each paper stays its own source. Provenance classes are as in Task 11.
# L128 (Kamgar and Rahgozar 2019) and L129 (Kasliwal 2026 review) are indexed and read but contribute only the Table values below / no register keys (review summaries are SECONDARY and not copied).
# Edit ledger: engineering/agent_edits/20261209_literature_L122_L129_outrigger_damper_upload.md.

# ---- L122 Lak, Zahrai, Mirhosseini and Zeighami 2023, Earthq Eng Eng Vib 22(4):1065-1080, doi:10.1007/s11803-023-2209-5 (16 pages)
_LK = "L122"
_LP = "Lak et al. 2023 "
_LAK_TABLE2 = "Table 2 and Fig. 21, printed p. 1078 (PDF p. 14)"
_LAK_EQ10 = "Sec. 2.1, Eq. (10), printed p. 1068 (PDF p. 4)"
for _k, _v, _u, _loc, _m in (
        ("linear.Dc", 125.0, "mm", "Sect. 3 (damper geometry)", "cylinder diameter of the tested viscous damper"),
        ("linear.Ds", 50.0, "mm", "Sect. 3", "piston-rod diameter"),
        ("linear.n", 2.0, "1", "Sect. 3", "number of straight orifices in the linear damper"),
        ("linear.d", 2.7, "mm", "Sect. 3", "orifice diameter of the linear damper"),
        ("linear.L", 100.0, "mm", "Sect. 3", "orifice length"),
        ("linear.KL", 1.0, "1", "Sect. 2 (Bernoulli), chamfered entrance", "entrance loss coefficient used in the closed-form damping coefficient"),
        ("linear.KL_sharp", 1.5, "1", "Sect. 2", "entrance loss coefficient for a sharp-edged orifice"),
        ("linear.mu", 0.35, "Pa*s", "Sect. 3", "dynamic viscosity of the damper fluid, linear damper"),
        ("nonlinear.mu", 2.0, "Pa*s", "Sect. 3", "dynamic viscosity of the damper fluid, nonlinear damper (one-way pressure-responsive valve)"),
        ("fluid.rho", 1000.0, "kg/m3", "Sect. 3", "fluid density used in the closed-form and CFD models"),
        ("eq10.c0", 1.42, "kN*s/mm", _LAK_EQ10, "constant term of C = 1.42 + 0.004 udot, linear damper, udot in mm/s"),
        ("eq10.c1", 0.004, "kN*s2/mm2", _LAK_EQ10, "slope of C = 1.42 + 0.004 udot; unit inferred from the equation"),
        ("table2.cfd_linear.C", 1.85, "kN/(mm/s)^a", _LAK_TABLE2, "CFD damping coefficient, linear damper, units kN s^a/mm^a"),
        ("table2.cfd_linear.alpha", 1.0, "1", _LAK_TABLE2, "CFD exponent, linear damper"),
        ("table2.test_linear.C", 1.56, "kN/(mm/s)^a", _LAK_TABLE2, "test damping coefficient, linear damper"),
        ("table2.test_linear.alpha", 1.0, "1", _LAK_TABLE2, "test exponent, linear damper"),
        ("table2.cfd_nonlinear.C", 22.0, "kN/(mm/s)^a", _LAK_TABLE2, "CFD damping coefficient, nonlinear damper"),
        ("table2.cfd_nonlinear.alpha", 0.41, "1", _LAK_TABLE2, "CFD exponent, nonlinear damper"),
        ("table2.test_nonlinear.C", 30.0, "kN/(mm/s)^a", _LAK_TABLE2, "test damping coefficient, nonlinear damper"),
        ("table2.test_nonlinear.alpha", 0.35, "1", _LAK_TABLE2, "test exponent, nonlinear damper"),
        ("test.seismic_waveforms", 3.0, "1", "Table 1", "seismic waveforms (Cape Mendocino, Manjil, Erzincan)"),
        ("test.wind.cycles", 1300.0, "1", "Sect. 3 (wind protocol)", "cycles of the wind-type heating test"),
        ("test.wind.amplitude", 8.0, "mm", "Sect. 3", "amplitude of the wind-type test"),
        ("test.wind.frequency", 0.83, "Hz", "Sect. 3", "frequency of the wind-type test"),
        ("test.wind.temp_rise_min", 50.0, "degC", "Sect. 3", "external temperature rise exceeded in the wind test (printed as above 50 deg C)"),
        ("test.seismic.temp_rise", 3.0, "degC", "Sect. 3", "approximate temperature rise in the seismic protocols, nonlinear damper"),
        ("cfd.orifice_velocity_max", 170.0, "m/s", "Sect. 4", "fluid velocity in the orifices, up to about"),
):
    _add("lak2023." + _k, _v, _u, _LK, _LP + _loc, _DP + _m)
_add("lak2023.test.harmonic_protocols", 21.0, "1", _LK, _LP + "Table 1, printed p. 1073 (PDF p. 9)",
     _DF + "count of harmonic protocols in rows 1-21; the remaining three rows are seismic")
_add("lak2023.test_over_cfd.linear", 1.56 / 1.85, "1", _LK, _LP + _LAK_TABLE2, _DF + "test C / CFD C for the common linear exponent = 1.56/1.85")
_lak_test = _TABLE["lak2023.table2.test_nonlinear.C"].value * 100.0 ** _TABLE["lak2023.table2.test_nonlinear.alpha"].value
_lak_cfd = _TABLE["lak2023.table2.cfd_nonlinear.C"].value * 100.0 ** _TABLE["lak2023.table2.cfd_nonlinear.alpha"].value
_add("lak2023.test_over_cfd.nonlinear.force_at_100_mm_s", _lak_test / _lak_cfd, "1", _LK, _LP + _LAK_TABLE2,
     _DF + "force ratio (30 x 100^0.35)/(22 x 100^0.41) at a common illustrative piston speed of 100 mm/s")

# ---- L123 Kim and Kang 2017, Int J Steel Struct 17(4):1263-1272, doi:10.1007/s13296-017-1201-1 (10 pages)
_KM = "L123"
_KP = "Kim and Kang 2017 "
for _k, _v, _u, _loc, _m in (
        ("model.storeys", 50.0, "1", "Sect. 2", "storeys of the simplified outrigger model"),
        ("model.E", 2.8e11, "Pa", "Sect. 2", "elastic modulus printed as 2.8e11 N/m2"),
        ("model.storey_height", 4.0, "m", "Sect. 2", "storey height"),
        ("model.width", 40.0, "m", "Sect. 2", "plan width"),
        ("model.core", 12.0, "m", "Sect. 2", "core width"),
        ("model.storey_mass", 400000.0, "kg", "Sect. 2", "mass per storey"),
        ("model.total_mass", 2.0e7, "kg", "Sect. 2", "total mass as printed (equals 50 x 400000)"),
        ("model.T1_no_outrigger", 4.17, "s", "Sect. 2", "first period without outrigger"),
        ("model.T1_conventional_outrigger", 2.18, "s", "Sect. 2", "first period with a conventional outrigger"),
        ("mr.base_capacity", 2000.0, "kN", "Sect. 3", "base capacity of the Bouc-Wen MR damper model before scaling"),
        ("mr.voltage_max", 5.0, "1", "Sect. 3", "maximum command voltage in volts"),
        ("load.eq.pga", 0.144, "g", "Sect. 4", "artificial earthquake PGA (KBC2009, zone factor 0.22, site class SB)"),
        ("load.eq.zone_factor", 0.22, "1", "Sect. 4", "KBC2009 zone factor"),
        ("load.eq.duration", 30.0, "s", "Sect. 4", "earthquake duration"),
        ("load.eq.dt", 0.01, "s", "Sect. 4", "earthquake time step"),
        ("load.wind.speed", 30.0, "m/s", "Sect. 4", "Kaimal wind speed"),
        ("load.wind.duration", 600.0, "s", "Sect. 4", "wind record length"),
        ("load.wind.dt", 0.1, "s", "Sect. 4", "wind time step"),
        ("damper1.capacity", 15000.0, "kN", "Sect. 5", "MR damper 1 capacity (wind-optimal)"),
        ("damper2.capacity", 3500.0, "kN", "Sect. 5", "MR damper 2 capacity (earthquake-optimal)"),
        ("table2.wind.J1", 0.5626, "1", "Table 2", "damper 1, wind, performance index J1"),
        ("table2.wind.J2", 0.2038, "1", "Table 2", "damper 1, wind, J2"),
        ("table2.eq.J1", 0.6660, "1", "Table 2", "damper 1, earthquake, J1"),
        ("table2.eq.J2", 0.7125, "1", "Table 2", "damper 1, earthquake, J2"),
        ("table3.wind.J1", 1.1071, "1", "Table 3", "damper 2, wind, J1 (the text prints 1.1072)"),
        ("table3.wind.J2", 0.2670, "1", "Table 3", "damper 2, wind, J2"),
        ("table3.eq.J1", 0.5547, "1", "Table 3", "damper 2, earthquake, J1"),
        ("table3.eq.J2", 0.2789, "1", "Table 3", "damper 2, earthquake, J2"),
        ("table4.eq.J1", 0.3084, "1", "Table 4", "fuzzy logic controller, earthquake, J1"),
        ("table4.eq.J2", 0.2427, "1", "Table 4", "fuzzy logic controller, earthquake, J2"),
        ("table4.wind.J1", 0.3110, "1", "Table 4", "fuzzy logic controller, wind, J1"),
        ("table4.wind.J2", 0.1952, "1", "Table 4", "fuzzy logic controller, wind, J2"),
        ("table4.avg.J1", 0.3097, "1", "Table 4", "fuzzy logic controller, average of wind and earthquake, J1"),
        ("table4.avg.J2", 0.2190, "1", "Table 4", "fuzzy logic controller, average, J2"),
        ("nsga2.population", 100.0, "1", "Sect. 5", "NSGA-II population"),
        ("nsga2.generations_max", 1000.0, "1", "Sect. 5", "NSGA-II generations, up to"),
):
    _add("kim2017." + _k, _v, _u, _KM, _KP + _loc, _DP + _m)
_add("kim2017.table3.wind.J1_text", 1.1072, "1", _KM, _KP + "Sect. 5 text", _DD + "the text prints 1.1072 for damper 2 wind J1 while Table 3 prints 1.1071; both stored, Table 3 is used")

# ---- L124 Kavyashree, Patil and Rao 2022, Innov Infrastruct Solut 7:68, doi:10.1007/s41062-021-00645-3 (15 pages)
_KV = "L124"
_VP = "Kavyashree et al. 2022 "
for _k, _v, _u, _loc, _m in (
        ("model.height", 210.0, "m", "Sect. 3 (St. Francis Shangri-La replica)", "building height"),
        ("model.storey_height", 3.5, "m", "Sect. 3", "storey height; 210/3.5 gives 60 storeys"),
        ("model.plan", 20.0, "m", "Sect. 3", "square plan side"),
        ("model.core", 12.0, "m", "Sect. 3", "core outer width"),
        ("model.core_wall", 0.5, "m", "Sect. 3", "core wall thickness"),
        ("model.slab", 0.15, "m", "Sect. 3", "slab thickness"),
        ("model.Ec", 3.6e10, "Pa", "Sect. 3", "concrete elastic modulus"),
        ("model.rho", 2400.0, "kg/m3", "Sect. 3", "concrete density"),
        ("model.outrigger_floor", 42.0, "1", "Sect. 3", "outrigger at the 42nd floor"),
        ("model.dampers", 16.0, "1", "Sect. 3", "viscous dampers, 8 per direction"),
        ("model.e", 12.0, "m", "Sect. 3", "damper lever arm e in Eq. 13"),
        ("model.rayleigh", 2.0, "percent", "Sect. 3", "Rayleigh damping ratio"),
        ("model.Cvis", 90.0, "MN*s/m", "Sect. 3", "viscous damper coefficient used; literature range 5-800 MN s/m"),
        ("model.Cvis_range_min", 5.0, "MN*s/m", "Sect. 3", "lower end of the quoted literature range"),
        ("model.Cvis_range_max", 800.0, "MN*s/m", "Sect. 3", "upper end of the quoted literature range"),
        ("eq13.coeff", 8.0, "1", "Eq. 13", "Cpdamp = 8 Cvis e^2 (rotational damping of the 8 dampers of one direction acting through lever arm e)"),
        ("model.core_area", 23.0, "m2", "Sect. 3", "core area as printed (equals 12^2 - 11^2)"),
        ("model.core_I", 507.91, "m4", "Sect. 3", "core second moment of area as printed (equals (12^4 - 11^4)/12)"),
        ("model.J", 4463725.0, "kg*m2", "Sect. 3", "mass moment of inertia as printed"),
        ("table1.elcentro.uncontrolled.disp", 0.5046, "m", "Table 1", "peak top displacement, El Centro 1940, uncontrolled"),
        ("table1.elcentro.uncontrolled.acc", 7.807, "m/s2", "Table 1", "peak top acceleration, El Centro, uncontrolled"),
        ("table1.elcentro.viscous.disp", 0.3495, "m", "Table 1", "peak displacement, El Centro, viscous dampers"),
        ("table1.elcentro.viscous.acc", 3.566, "m/s2", "Table 1", "peak acceleration, El Centro, viscous dampers"),
        ("table1.elcentro.mr_on.disp", 0.028, "m", "Table 1", "peak displacement, El Centro, MR passive-on"),
        ("table1.elcentro.mr_on.acc", 4.182, "m/s2", "Table 1", "peak acceleration, El Centro, MR passive-on"),
        ("table1.elcentro.mr_pid.disp", 7.527e-4, "m", "Table 1", "peak displacement, El Centro, MR with PID (99.9 % reduction not independently checked)"),
        ("table1.elcentro.mr_pid.acc", 2.9224, "m/s2", "Table 1", "peak acceleration, El Centro, MR with PID"),
        ("table1.kobe.uncontrolled.disp", 0.66, "m", "Table 1", "peak displacement, Kobe 1995, uncontrolled"),
        ("table1.kobe.uncontrolled.acc", 14.47, "m/s2", "Table 1", "peak acceleration, Kobe, uncontrolled"),
        ("table1.kobe.viscous.disp", 0.388, "m", "Table 1", "peak displacement, Kobe, viscous dampers"),
        ("table1.kobe.viscous.acc", 6.59, "m/s2", "Table 1", "peak acceleration, Kobe, viscous dampers"),
        ("table1.kobe.mr_on.disp", 0.022, "m", "Table 1", "peak displacement, Kobe, MR passive-on"),
        ("table1.kobe.mr_on.acc", 2.081, "m/s2", "Table 1", "peak acceleration, Kobe, MR passive-on"),
        ("table1.kobe.mr_pid.disp", 0.001, "m", "Table 1", "peak displacement, Kobe, MR with PID"),
        ("table1.kobe.mr_pid.acc", 2.176, "m/s2", "Table 1", "peak acceleration, Kobe, MR with PID"),
):
    _add("kavyashree2022." + _k, _v, _u, _KV, _VP + _loc, _DP + _m)
_add("kavyashree2022.model.mass_per_m", 90308.6, "kg/m", _KV, _VP + "Sect. 3", _DD + "printed mass per metre; three readings of the printed geometry and density give 96343, 81531 and 83897 kg/m, none equals 90308.6")
_add("kavyashree2022.text.viscous_disp_reduction", 50.0, "percent", _KV, _VP + "Sect. 5 text", _DD + "text says viscous dampers reduce displacement by up to 50 %, while Table 1 peaks give 31 % (El Centro) and 41 % (Kobe)")

# ---- L125 Xue, Zhang, Luo, Qi and Yan 2023, Arch Civ Mech Eng 23:37, doi:10.1007/s43452-022-00574-7 (19 pages)
_XU = "L125"
_XP = "Xue et al. 2023 "
for _k, _v, _u, _loc, _m in (
        ("avdo.lever_ratio", 2.0, "1", "Sect. 2 and test", "lever amplification f = lv/lh of the tested amplified VDO"),
        ("avdo.alpha", 0.3, "1", "Sect. 2 and test", "damper velocity exponent"),
        ("test.C", 150.0, "kN/(m/s)^a", "Sect. 3", "test damper coefficient, kN/(m/s)^0.3 at 1/4 scale"),
        ("test.scale", 0.25, "1", "Sect. 3", "length scale of the test damper (force 1/16, time 1/2, frequency 2 under the stated similitude)"),
        ("test.frequency", 0.4, "Hz", "Sect. 3", "loading frequency"),
        ("test.amp_min", 5.0, "mm", "Sect. 3", "smallest amplitude"),
        ("test.amp_max", 30.0, "mm", "Sect. 3", "largest amplitude (2.5 mm steps, 11 cases)"),
        ("test.amplification_at_5mm", 0.65, "1", "Sect. 4", "measured amplification at 5 mm as a fraction of the nominal ratio 2"),
        ("beta.vdo.theory_min", 0.89, "1", "Table 6", "working efficiency of the plain VDO, theoretical, lowest"),
        ("beta.vdo.theory_max", 0.98, "1", "Table 6", "working efficiency of the plain VDO, theoretical, highest"),
        ("beta.vdo.test_min", 0.80, "1", "Table 6", "plain VDO, test, lowest"),
        ("beta.vdo.test_max", 0.92, "1", "Table 6", "plain VDO, test, highest"),
        ("beta.avdo.theory_min", 0.73, "1", "Table 6", "AVDO, theoretical, lowest"),
        ("beta.avdo.theory_max", 0.93, "1", "Table 6", "AVDO, theoretical, highest"),
        ("beta.avdo.test_min", 0.66, "1", "Table 6", "AVDO, test, lowest"),
        ("beta.avdo.test_max", 0.89, "1", "Table 6", "AVDO, test, highest"),
        ("beta.target", 0.90, "1", "Eq. 33", "working-efficiency target for the minimum stiffness ratio"),
        ("beta.ke_linear_min", 3.0, "1", "Eq. 30", "minimum ke = Ko/Kde for a linear damper"),
        ("jgj297.Ko_coeff", 6.0, "1", "Eq. 28 (JGJ 297)", "Ko >= 6 pi C / T for a linear damper; the factor is 6 pi"),
        ("bldg.height", 258.0, "m", "Sect. 5", "prototype height"),
        ("bldg.floors", 59.0, "1", "Sect. 5", "storeys of the prototype"),
        ("bldg.h_standard", 4.2, "m", "Sect. 5", "standard storey height"),
        ("bldg.h_refuge", 5.0, "m", "Sect. 5", "refuge storey height"),
        ("bldg.vdo_floor_1", 28.0, "1", "Sect. 5", "first VDO floor"),
        ("bldg.vdo_floor_2", 37.0, "1", "Sect. 5", "second VDO floor"),
        ("bldg.vdo_floor_3", 48.0, "1", "Sect. 5", "third VDO floor"),
        ("bldg.vds", 48.0, "1", "Sect. 5", "viscous dampers in total (24 VDOs x 2 in parallel)"),
        ("bldg.C_each", 2000.0, "kN/(m/s)^a", "Sect. 5", "each damper, kN/(m/s)^0.3; two in parallel give 4000"),
        ("bldg.T_x", 5.42, "s", "Sect. 5", "first period, X"),
        ("bldg.T_y", 5.41, "s", "Sect. 5", "first period, Y"),
        ("bldg.T_torsion", 3.74, "s", "Sect. 5", "first torsion period"),
        ("bldg.site_period", 0.4, "s", "Sect. 5", "site characteristic period"),
        ("bldg.inherent_damping", 4.0, "percent", "Sect. 5", "inherent damping ratio"),
        ("bldg.pga_frequent", 0.07, "g", "Sect. 5 (GB 50011)", "PGA, frequent level"),
        ("bldg.pga_design", 0.20, "g", "Sect. 5", "PGA, design level"),
        ("bldg.pga_rare", 0.40, "g", "Sect. 5", "PGA, rare level"),
        ("result.idr_reduction_A1_vs_V1", 24.8, "percent", "Sect. 6", "maximum inter-storey drift of A-1 below V-1"),
        ("result.idr_reduction_A2_vs_V2", 25.4, "percent", "Sect. 6", "maximum inter-storey drift of A-2 below V-2"),
        ("result.base_shear_mitigation_vp_level1", 15.0, "percent", "Sect. 6", "base-shear mitigation of V-p, first level"),
        ("result.base_shear_mitigation_vp_level3", 5.0, "percent", "Sect. 6", "base-shear mitigation of V-p, third level"),
        ("table5.Ae.C", 1624.5, "kN/(m/s)^a", "Table 5", "equivalent coefficient of case A-e (reproduces as 4000/2^1.3)"),
):
    _add("xue2023." + _k, _v, _u, _XU, _XP + _loc, _DP + _m)

# ---- L172 Morales-Beltran, Turan, Dursun and Nijsse 2018, Struct Des Tall Spec Build 28:e1554, doi:10.1002/tal.1554 (20 pages, all read)
# 2D Diana-FEA 60-storey, 210 m core + outrigger model with LINEAR dampers (exponent 1). Cd is for the whole outrigger set (two outriggers modelled as one).
_MB = "L172"
_MP = "Morales-Beltran et al. 2018 "
for _k, _v, _u, _loc, _m in (
        ("bldg.height", 210.0, "m", "Fig. 1", "height of the analytical building, 60 storeys"),
        ("bldg.inherent_damping", 2.0, "percent", "Sect. 2.2", "inherent damping ratio of the bare structure; optimal zeta values are absolute and include it"),
        ("bldg.T1", 5.26, "s", "Table 2", "first period, single damped configuration"),
        ("fvd.alpha", 1.0, "1", "Sect. 2.3", "velocity exponent kappa used in all analyses (linear damper)"),
        ("fvd.alpha_range_min", 0.15, "1", "Sect. 2.3", "lowest exponent the text cites for real dampers"),
        ("fvd.alpha_range_max", 2.0, "1", "Sect. 2.3", "highest exponent the text cites for real dampers"),
        ("sweep.lambda_step", 0.1, "1", "Sect. 2.2", "outrigger location lambda = elevation / H swept 0.1 to 1.0 in steps of 0.1"),
        ("sweep.Cd_min", 2.4e4, "kN*s/m", "Sect. 2.2", "lowest Cd of the sensitivity sweep"),
        ("sweep.Cd_max", 6.72e5, "kN*s/m", "Sect. 2.2", "highest Cd of the sweep (steps of 7.2e4)"),
        ("sweep.Cd_no_effect_below", 1.5e3, "kN*s/m", "Sect. 2.2", "below this the building behaves as a cantilever, dampers without influence"),
        ("sweep.Cd_stiff_above", 1.5e6, "kN*s/m", "Sect. 2.2", "above this the damper dynamically stiffens and acts like a conventional outrigger"),
        ("single.lambda_min", 0.7, "1", "Sect. 3.1", "optimal single damped outrigger location, lower end"),
        ("single.lambda_max", 0.8, "1", "Sect. 3.1", "optimal single damped outrigger location, upper end"),
        ("single.Cd_opt", 9.6e4, "kN*s/m", "Sect. 3.1", "optimal Cd of the single damped outrigger"),
        ("single.zeta_opt", 8.0, "percent", "Sect. 3.1", "optimal absolute damping ratio of the single damped outrigger"),
        ("double.lambda1", 0.5, "1", "Sect. 3.2", "lower damped outrigger of the optimal double damped pair"),
        ("double.lambda2_min", 0.7, "1", "Sect. 3.2", "upper damped outrigger, lower end"),
        ("double.lambda2_max", 0.8, "1", "Sect. 3.2", "upper damped outrigger, upper end (0.8 chosen as the cheaper)"),
        ("double.Cd1", 1.68e5, "kN*s/m", "Sect. 3.2", "optimal Cd at the lower outrigger"),
        ("double.Cd2_lambda0.8", 3.84e5, "kN*s/m", "Sect. 3.2", "optimal Cd at the upper outrigger when lambda2 = 0.8"),
        ("double.Cd2_lambda0.7", 4.56e5, "kN*s/m", "Sect. 3.2", "optimal Cd at the upper outrigger when lambda2 = 0.7"),
        ("double.zeta_opt", 8.8, "percent", "Sect. 3.2", "optimal absolute damping ratio, double damped"),
        ("combined.zeta_opt", 8.6, "percent", "Sect. 3.4", "damped outrigger at 0.5H plus a conventional (fixed) one at 0.7H, Cd 1.68e5"),
        ("double_fixed.zeta_opt", 1.8, "percent", "Sect. 3.3", "two fixed outriggers lower the damping to 1.4 to 1.8 percent, below the bare structure"),
        ("upper_damped_over_lower_fixed.zeta_opt", 6.2, "percent", "Sect. 3.5", "fixed outrigger at 0.1H plus damped at 0.7H"),
        ("table5.single.Cd_required", 4.8e4, "kN*s/m", "Table 5", "required at the damping point, single damped (optimum 9.6e4 divided by two)"),
        ("table5.double.Cd_required_lower", 8.4e4, "kN*s/m", "Table 5", "required at the damping point, double damped, lower outrigger"),
        ("table5.double.Cd_required_upper", 1.92e5, "kN*s/m", "Table 5", "required at the damping point, double damped, upper outrigger"),
        ("table5.damper_B4.Cd", 5.0e4, "kN*s/m", "Table 5", "commercial damper type B4, supplied Cd per damper"),
        ("table5.damper_B7.Cd", 8.75e4, "kN*s/m", "Table 5", "commercial damper type B7, supplied Cd per damper"),
        ("table5.damper_max_force", 2000.0, "kN", "Sect. 6", "maximum force capacity of the selected commercial dampers"),
        ("table5.single.n_dampers", 8.0, "1", "Table 5", "dampers per set, single damped"),
        ("table5.double.n_dampers", 40.0, "1", "Table 5", "dampers in the double damped set (8 lower plus 32 upper)"),
        ("table5.combined.n_dampers", 8.0, "1", "Table 5", "dampers per set, combined damped and fixed"),
        ("energy.single.EDampers_EI_severe", 0.31, "1", "Table 7", "peak supplemental-damper energy over input energy, single, severe"),
        ("energy.double.EDampers_EI_severe", 0.41, "1", "Table 7", "double damped, severe"),
        ("energy.combined.EDampers_EI_severe", 0.33, "1", "Table 7", "combined, severe"),
        ("energy.single.EH_EI_severe", 0.19, "1", "Table 7", "hysteretic energy ratio, single, severe"),
        ("energy.double.EH_EI_severe", 0.14, "1", "Table 7", "double damped, severe"),
        ("energy.conventional.EH_EI_severe", 0.23, "1", "Table 7", "conventional outriggers without dampers, severe"),
        ("cost.single.total_change", -6.0, "percent", "Table 6", "total cost change of the single damped design against conventional (steel plus dampers)"),
        ("cost.double.total_change", 46.0, "percent", "Table 6", "double damped, total cost change"),
        ("cost.combined.total_change", -21.0, "percent", "Table 6", "combined damped and fixed, total cost change"),
        ("cost.damper_unit", 9771.46, "USD", "Sect. 6", "estimated cost of one 2000 kN oil viscous damper"),
        ("limit.drift_target_ratio", 555.0, "1", "Sect. 5.1", "interstorey drift normalised by storey height / 555; above 1 likely damage"),
):
    _add("morales2018." + _k, _v, _u, _MB, _MP + _loc, _DP + _m)

# ---- L126 Kamgar and Rahgozar 2017, Int J Steel Struct 17(1):1-8, doi:10.1007/s13296-014-0172-8 (8 pages)
_KR = "L126"
_RP = "Kamgar and Rahgozar 2017 "
for _k, _v, _u, _loc, _m in (
        ("limit.uniform", 0.441, "1", "Sect. 4", "rigid-outrigger optimum location x/L for uniform load (root of 5 a^2 - 9 a + 3 = 0 is 0.4417)"),
        ("limit.triangular", 0.49, "1", "Sect. 4", "rigid-outrigger optimum x/L, triangular load (root of 7 a^3 - 18 a + 8 = 0 is 0.4903)"),
        ("limit.top_load", 0.667, "1", "Conclusion and Fig. 5", "rigid-outrigger optimum x/L, load at the top (2/3)"),
        ("range.uniform_min", 0.26, "1", "Sect. 4", "optimum x/L, uniform load, lower end of the studied range"),
        ("range.uniform_max", 0.63, "1", "Sect. 4", "optimum x/L, uniform load, upper end"),
        ("range.triangular_min", 0.30, "1", "Sect. 4", "optimum x/L, triangular load, lower end"),
        ("range.triangular_max", 0.67, "1", "Sect. 4", "optimum x/L, triangular load, upper end"),
        ("range.top_min", 0.45, "1", "Sect. 4", "optimum x/L, top load, lower end"),
        ("range.top_max", 0.83, "1", "Sect. 4", "optimum x/L, top load, upper end"),
        ("table1.r1.mu", 2.5, "1", "Table 1", "mu of the first check row (as read from the text layer)"),
        ("table1.r1.eta", 0.1, "1", "Table 1", "eta of the first check row"),
        ("table1.r1.alpha", 0.5058, "1", "Table 1", "proposed optimum x/L, first row (reproduced by Eq. 12)"),
        ("table1.r1.alpha_smith_coull", 0.62, "1", "Table 1", "Stafford Smith and Coull value, first row"),
        ("table1.r2.mu", 10.0, "1", "Table 1", "mu, second row"),
        ("table1.r2.eta", 1.4, "1", "Table 1", "eta, second row"),
        ("table1.r2.alpha", 0.5215, "1", "Table 1", "proposed optimum x/L, second row (reproduced by Eq. 12)"),
        ("table1.r2.alpha_smith_coull", 0.675, "1", "Table 1", "Stafford Smith and Coull value, second row"),
        ("table1.r3.mu", 15.0, "1", "Table 1", "mu, third row"),
        ("table1.r3.eta", 5.0, "1", "Table 1", "eta, third row"),
        ("table1.r3.alpha", 0.4382, "1", "Table 1", "proposed optimum x/L, third row (reproduced by Eq. 12)"),
        ("table1.r3.alpha_smith_coull", 0.545, "1", "Table 1", "Stafford Smith and Coull value, third row"),
):
    _add("kamgar2017." + _k, _v, _u, _KR, _RP + _loc, _DP + _m)
_add("kamgar2017.limit.top_load_sect43", 0.677, "1", _KR, _RP + "Sect. 4.3", _DD + "Sect. 4.3 prints 0.677 for the top-load rigid limit while the conclusion and Fig. 5 text print 0.667; 2/3 is exact, so 0.677 is a typo")

# ---- L127 Shayanfar, Broujerdian and Ghamari 2020, Iran J Sci Technol Trans Civ Eng 44:151-163, doi:10.1007/s40996-019-00246-2 (13 pages); steel-plate coupled shear wall, low relevance to the RC thesis
_SH = "L127"
_SP = "Shayanfar et al. 2020 "
for _k, _v, _u, _loc, _m in (
        ("verify.height", 67.0, "m", "Sect. 5", "verification structure height"),
        ("verify.fe_roof", 10.790, "mm", "Sect. 5", "finite-element roof displacement of the verification structure"),
        ("verify.eq_roof", 10.839, "mm", "Sect. 5", "roof displacement from the proposed equations"),
        ("study.models", 30.0, "1", "Sect. 6", "parametric models"),
        ("study.storeys", 31.0, "1", "Sect. 6", "storeys of the parametric models"),
        ("study.storey_height", 3.0, "m", "Sect. 6", "storey height"),
        ("study.span", 5.0, "m", "Sect. 6", "bay span"),
):
    _add("shayanfar2020." + _k, _v, _u, _SH, _SP + _loc, _DP + _m)
_add("shayanfar2020.verify.difference", abs(10.839 - 10.790) / 10.790, "1", _SH, _SP + "Sect. 5 (arithmetic)", _DF + "(10.839 - 10.790)/10.790 = 0.45 %, equations against finite elements")

# ---- L128 Kamgar and Rahgozar 2019, Asian J Civ Eng 20(6):759-768, doi:10.1007/s42107-019-00142-0 (10 pages); multi-belt-truss energy method, 50-storey SAP2000 check
_K9 = "L128"
_9P = "Kamgar and Rahgozar 2019 "
for _k, _v, _u, _loc, _m in (
        ("table1.one.smith", 0.55, "1", "Table 1", "one belt truss, Stafford Smith x1/L"),
        ("table1.one.uniform", 0.44, "1", "Table 1", "one belt truss, proposed, uniform load"),
        ("table1.one.triangular", 0.49, "1", "Table 1", "one belt truss, proposed, triangular load"),
        ("table1.one.top", 0.67, "1", "Table 1", "one belt truss, proposed, top load"),
        ("table1.two.uniform_x1", 0.25, "1", "Table 1", "two belt trusses, proposed, uniform load, x1/L"),
        ("table1.two.uniform_x2", 0.58, "1", "Table 1", "two belt trusses, proposed, uniform load, x2/L"),
        ("table1.three.uniform_x1", 0.18, "1", "Table 1", "three belt trusses, proposed, uniform load, x1/L"),
        ("table1.three.uniform_x2", 0.43, "1", "Table 1", "three belt trusses, proposed, uniform load, x2/L"),
        ("table1.three.uniform_x3", 0.72, "1", "Table 1", "three belt trusses, proposed, uniform load, x3/L"),
        ("model.storeys", 50.0, "1", "Sect. 5", "storeys of the SAP2000 check building"),
        ("model.storey_height", 3.0, "m", "Sect. 5", "storey height"),
        ("model.load", 360.0, "kN/m_line", "Sect. 5", "uniform lateral load"),
        ("model.E", 20.4e8, "Pa", "Sect. 5", "elastic modulus printed as 20.4e8 N/m2 (a low value for a concrete building)"),
        ("model.core", 5.0, "m", "Sect. 5", "core width"),
        ("roof.none", 22.15, "cm", "Sect. 5", "roof displacement without belt truss"),
        ("roof.one.smith", 20.60, "cm", "Table 2", "one belt truss, Stafford Smith location"),
        ("roof.one.proposed", 20.28, "cm", "Table 2", "one belt truss, proposed location"),
        ("roof.two.smith", 18.91, "cm", "Table 2", "two belt trusses, Stafford Smith"),
        ("roof.two.proposed", 18.48, "cm", "Table 2", "two belt trusses, proposed"),
        ("roof.three.smith", 17.46, "cm", "Table 2", "three belt trusses, Stafford Smith"),
        ("roof.three.proposed", 17.23, "cm", "Table 2", "three belt trusses, proposed"),
        ("axial.one.smith", 4484.04, "kN", "Table 3", "first-storey column axial force, one belt truss, Stafford Smith"),
        ("axial.one.proposed", 4421.04, "kN", "Table 3", "one belt truss, proposed"),
        ("axial.two.smith", 4271.64, "kN", "Table 3", "two belt trusses, Stafford Smith"),
        ("axial.two.proposed", 4099.22, "kN", "Table 3", "two belt trusses, proposed"),
        ("axial.three.smith", 4016.06, "kN", "Table 3", "three belt trusses, Stafford Smith"),
        ("axial.three.proposed", 3880.55, "kN", "Table 3", "three belt trusses, proposed"),
):
    _add("kamgar2019." + _k, _v, _u, _K9, _9P + _loc, _DP + _m)


# ------------------------------------------------------------------ Task 13 (2026-12-09): L130-L148, nineteen papers on Nepal hazard and Gorkha ground motion, tall-building SSI, outrigger-soil interaction, collapse risk and PBEE methods
# REFERENCE ONLY (SOURCE_CHECKED). No value is a model default and no default changed; each paper stays its own source. None of these is an NBC 105:2025 value.
# Reading depth is PARTLY READ for every paper (abstract, introduction, selected methods/results and conclusions as text; tables and figures mostly not read), so only numbers printed in the
# parts actually read are stored. Provenance classes are as in Task 11. Edit ledger: engineering/agent_edits/20261209_literature_L130_L148_hazard_ssi_risk_upload.md.

# ---- L131 Parajuli, Bhusal and Paudel 2021, Arab J Geosci 14:2090, doi:10.1007/s12517-021-08475-4 (abstract and introduction read)
_P1 = "L131"
_P1P = "Parajuli et al. 2021 "
for _k, _v, _u, _loc, _m in (
        ("pga.hard_min", 0.12, "g", "Abstract", "PGA range over Nepal, hard soil, lowest (475-year level is not stated in the abstract)"),
        ("pga.hard_max", 0.52, "g", "Abstract", "PGA range, hard soil, highest"),
        ("pga.medium_min", 0.22, "g", "Abstract", "PGA range, medium soil, lowest"),
        ("pga.medium_max", 0.55, "g", "Abstract", "PGA range, medium soil, highest"),
        ("pga.soft_min", 0.25, "g", "Abstract", "PGA range, soft soil, lowest"),
        ("pga.soft_max", 0.59, "g", "Abstract", "PGA range, soft soil, highest"),
        ("sa.max_soft", 1.24, "g", "Abstract", "maximum spectral acceleration, soft soil, for natural periods of 0.15-0.25 s"),
        ("sa.max_medium", 1.21, "g", "Abstract", "maximum spectral acceleration, medium soil"),
        ("sa.max_hard", 1.07, "g", "Abstract", "maximum spectral acceleration, hard soil"),
        ("sa.plateau_t_min", 0.15, "s", "Abstract", "start of the natural-period band of the maximum spectral acceleration"),
        ("sa.plateau_t_max", 0.25, "s", "Abstract", "end of the natural-period band of the maximum spectral acceleration"),
        ("zones.count", 5.0, "1", "Abstract", "seismic zones into which Nepal is divided"),
):
    _add("parajuli2021." + _k, _v, _u, _P1, _P1P + _loc, _DP + _m)

# ---- L133 Ram and Wang 2013, Earthq Eng Eng Vib 12:577-586, doi:10.1007/s11803-013-0191-z (abstract and introduction read)
_R3 = "L133"
_R3P = "Ram and Wang 2013 "
for _k, _v, _u, _loc, _m in (
        ("zones.count", 23.0, "1", "Abstract", "seismic source zones delineated for Nepal and surroundings"),
        ("catalogue.start", 1255.0, "1", "Abstract", "first year of the earthquake catalogue"),
        ("catalogue.end", 2011.0, "1", "Abstract", "last year of the earthquake catalogue"),
        ("pga63.min", 0.07, "g", "Abstract", "bedrock PGA, 63 % in 50 years, lowest"),
        ("pga63.max", 0.16, "g", "Abstract", "bedrock PGA, 63 % in 50 years, highest"),
        ("pga10.min", 0.21, "g", "Abstract", "bedrock PGA, 10 % in 50 years, lowest"),
        ("pga10.max", 0.62, "g", "Abstract", "bedrock PGA, 10 % in 50 years, highest"),
        ("pga2.min", 0.38, "g", "Abstract", "bedrock PGA, 2 % in 50 years, lowest"),
        ("pga2.max", 1.1, "g", "Abstract", "bedrock PGA, 2 % in 50 years, highest"),
):
    _add("ram2013." + _k, _v, _u, _R3, _R3P + _loc, _DP + _m)

# ---- L130 Shen, Yang, Xu and Yang 2022, Nat Hazards 112:2853-2871, doi:10.1007/s11069-022-05291-1 (abstract and introduction read)
_S0 = "L130"
_S0P = "Shen et al. 2022 "
for _k, _v, _u, _loc, _m in (
        ("sim.period_min", 2.0, "s", "Abstract", "shortest simulated period of the spectral-element ground motion"),
        ("sim.period_max", 20.0, "s", "Abstract", "longest simulated period"),
        ("basin.amp_f_min", 0.2, "Hz", "Abstract", "lower end of the horizontal amplification band in the Kathmandu valley (absent in the vertical component)"),
        ("basin.amp_f_max", 0.4, "Hz", "Abstract", "upper end of the horizontal amplification band"),
        ("event.mw", 7.8, "1", "Abstract", "moment magnitude of the 2015 Gorkha earthquake as printed by this paper (L148 gives 7.9)"),
):
    _add("shen2022." + _k, _v, _u, _S0, _S0P + _loc, _DP + _m)

# ---- L132 Basu, Podili, Raghukanth and Srinagesh 2022, Nat Hazards 116:2091-2134, doi:10.1007/s11069-022-05755-4 (abstract and introduction read)
_B2 = "L132"
_B2P = "Basu et al. 2022 "
for _k, _v, _u, _loc, _m in (
        ("params.count", 21.0, "1", "Abstract", "ground motion parameters analysed for the mainshock and five major aftershocks"),
        ("aftershocks.major", 5.0, "1", "Abstract", "major aftershocks analysed with the mainshock"),
        ("aftershocks.mw_gt5", 30.0, "1", "Introduction", "aftershocks of Mw above 5 in the three weeks around the mainshock"),
        ("aftershocks.mw_gt6", 5.0, "1", "Introduction", "aftershocks of Mw above 6"),
        ("event.mw", 7.9, "1", "Introduction", "mainshock moment magnitude as printed by this paper"),
):
    _add("basu2022." + _k, _v, _u, _B2, _B2P + _loc, _DP + _m)

# ---- L148 Kubo, Dhakal, Suzuki and Kunugi 2016, Earth Planets Space 68:16, doi:10.1186/s40623-016-0393-5 (abstract and introduction read)
_KB = "L148"
_KBP = "Kubo et al. 2016 "
for _k, _v, _u, _loc, _m in (
        ("m0", 7.5e20, "N*m", "Abstract", "estimated seismic moment of the 2015 Gorkha earthquake"),
        ("mw", 7.9, "1", "Abstract", "moment magnitude"),
        ("slip_max", 7.3, "m", "Abstract", "maximum slip"),
        ("duration", 50.0, "s", "Abstract", "total source duration, approximately"),
        ("longperiod_limit", 4.0, "s", "Abstract", "ground motions simulated for periods longer than this"),
        ("observed_period_min", 4.0, "s", "Abstract", "predominant period of the strong motions observed in the Kathmandu basin, lower end"),
        ("observed_period_max", 5.0, "s", "Abstract", "predominant period of the observed motions, upper end"),
):
    _add("kubo2016." + _k, _v, _u, _KB, _KBP + _loc, _DP + _m)

# ---- L143 Varum, Dumaru, Furtado, Barbosa, Gautam and Rodrigues 2018, book chapter 3, doi:10.1016/B978-0-12-812808-4.00003-1 (introduction read)
_VR = "L143"
_VRP = "Varum et al. 2018 "
for _k, _v, _u, _loc, _m in (
        ("event.mw", 7.8, "1", "Sect. 3.1", "mainshock moment magnitude, 25 April 2015"),
        ("event.aftershock_mw_min", 6.5, "1", "Sect. 3.1", "several aftershocks above this magnitude"),
        ("event.may12_mw", 7.3, "1", "Sect. 3.1", "strongest aftershock, 12 May 2015"),
        ("loss.casualties", 8790.0, "1", "Sect. 3.1", "casualties"),
        ("loss.injured", 22000.0, "1", "Sect. 3.1", "injured"),
        ("loss.collapsed", 498852.0, "1", "Sect. 3.1", "residential buildings collapsed (government of Nepal figure)"),
        ("loss.partly_damaged", 256697.0, "1", "Sect. 3.1", "residential buildings partly damaged"),
):
    _add("varum2018." + _k, _v, _u, _VR, _VRP + _loc, _DP + _m)
_add("varum2018.loss.collapsed_share", 498852.0 / (498852.0 + 256697.0), "1", _VR, _VRP + "Sect. 3.1 (arithmetic)", _DF + "collapsed / (collapsed + partly damaged) residential buildings = 66 %")

# ---- L139 Budak, Sucuoglu and Celik 2023, Bull Earthq Eng 21:375-395, doi:10.1007/s10518-022-01527-4 (abstract, conclusions and the hazard-curve passage read; design tables not read)
_BU = "L139"
_BUP = "Budak et al. 2023 "
for _k, _v, _u, _loc, _m in (
        ("bldg.height", 253.0, "m", "Title and abstract", "height of the RC core-wall building in Istanbul"),
        ("rp.wind", 50.0, "1", "Abstract", "wind return period of the serviceability check, years"),
        ("rp.sle", 43.0, "1", "Abstract", "earthquake return period of the serviceability check, years"),
        ("rp.mce", 2475.0, "1", "Abstract", "earthquake return period of the safety check, years"),
        ("overstrength.x", 5.8, "1", "Sect. 10", "ratio of MCE to SLE base shear demand, X direction"),
        ("overstrength.y", 4.6, "1", "Sect. 10", "ratio of MCE to SLE base shear demand, Y direction"),
        ("collapse.partial_rp", 12000.0, "1", "Sect. 9", "return period of the mean partial-collapse motion, years"),
        ("collapse.near_rp", 27000.0, "1", "Sect. 9", "return period of the mean near-collapse motion, years"),
        ("collapse.partial_rate", 8e-5, "1", "Sect. 10", "annual frequency of the mean partial-collapse motion (1/12000)"),
        ("collapse.near_rate", 4e-5, "1", "Sect. 10", "annual frequency of the mean near-collapse motion (1/27000)"),
        ("collapse.mce_rate", 4e-4, "1", "Sect. 10", "annual frequency of the MCE target (1/2475)"),
):
    _add("budak2022." + _k, _v, _u, _BU, _BUP + _loc, _DP + _m)
_add("budak2022.abstract.collapse_rate", 8e-5, "1", _BU, _BUP + "Abstract", _DD + "the abstract calls 8e-5 the annual frequency of incipient collapse while Sect. 10 assigns 8e-5 to partial collapse and 4e-5 to near collapse")

# ---- L140 Odabasi, Kohrangi and Bazzurro 2021, Bull Earthq Eng 19:6545-6571, doi:10.1007/s10518-021-01188-9 (abstract and introduction read)
_OD = "L140"
_ODP = "Odabasi et al. 2021 "
for _k, _v, _u, _loc, _m in (
        ("cases", 25.0, "1", "Abstract", "building-and-site cases (5 archetypes x 5 sites)"),
        ("p_collapse_2475", 0.10, "1", "Abstract", "average collapse probability at the 2 % in 50 years intensity"),
        ("mafc_min", 0.1e-4, "1", "Abstract", "lowest mean annual rate of collapse"),
        ("mafc_max", 6.1e-4, "1", "Abstract", "highest mean annual rate of collapse"),
        ("mafc_mean", 1.7e-4, "1", "Abstract", "average mean annual rate of collapse"),
        ("mafc_tolerable", 2.0e-4, "1", "Abstract", "tolerable collapse rate attributed to the FEMA Building Seismic Safety Council"),
        ("share_above_tolerable", 0.36, "1", "Abstract", "share of the cases above the tolerable rate"),
):
    _add("odabasi2021." + _k, _v, _u, _OD, _ODP + _loc, _DP + _m)

# ---- L142 Azzam, Eltaly, Elsobky and El-shenrawy 2026, Water Science 40:36, doi:10.1007/s44533-026-00035-7 (abstract, model description, results passage and conclusions read; open access CC BY-NC-ND)
_AZ = "L142"
_AZP = "Azzam et al. 2026 "
for _k, _v, _u, _loc, _m in (
        ("bldg.storeys", 20.0, "1", "Sect. numerical model", "storeys of the RC building with core shear walls and outrigger belt"),
        ("concrete.fc", 50.0, "MPa", "Table 1", "concrete compressive strength"),
        ("concrete.ft", 5.0, "MPa", "Table 1", "concrete tensile strength"),
        ("concrete.E", 30.0, "GPa", "Table 1", "concrete elastic modulus"),
        ("concrete.nu", 0.2, "1", "Table 1", "concrete Poisson ratio"),
        ("steel.fy", 500.0, "MPa", "Table 1", "reinforcement yield strength"),
        ("steel.E", 200.0, "GPa", "Table 1", "steel elastic modulus"),
        ("soil.E50_over_cu_min", 250.0, "1", "Sect. soil parameters", "Es = 250 to 400 cu used to choose the secant modulus"),
        ("soil.E50_over_cu_max", 400.0, "1", "Sect. soil parameters", "upper end of Es/cu"),
        ("soil.nu_clay", 0.49, "1", "Sect. soil parameters", "undrained Poisson ratio of the clay"),
        ("soil.r_interface", 0.7, "1", "Sect. soil parameters", "interface reduction factor, clay-concrete"),
        ("soil.gwl", -20.0, "m", "Sect. soil parameters", "ground-water level"),
        ("soil.gamma_medium1", 16.0, "kN/m3", "Sect. soil parameters", "clay unit weight, medium 1 (printed as kN/m2)"),
        ("soil.gamma_medium2", 17.0, "kN/m3", "Sect. soil parameters", "clay unit weight, medium 2 (printed as kN/m2)"),
        ("soil.gamma_stiff", 18.5, "kN/m3", "Sect. soil parameters", "clay unit weight, stiff clay (printed as kN/m2)"),
        ("load.base_shear_coeff", 0.0985, "1", "Table 6 and text", "equivalent static base shear coefficient Fb = 0.0985 W; the analysis is static, not time history"),
        ("drift.top_no_outrigger", 0.23, "m", "Results, Cu 40", "top drift without outrigger"),
        ("drift.top_1_level", 0.166, "m", "Results, Cu 40", "top drift with one outrigger level"),
        ("drift.top_2_levels", 0.119, "m", "Results, Cu 40", "top drift with two outrigger levels"),
        ("drift.top_3_levels", 0.109, "m", "Results, Cu 40", "top drift with three outrigger levels"),
        ("drift.red_1_level", 0.28, "1", "Results, Cu 40", "printed reduction with one level"),
        ("drift.red_2_levels", 0.48, "1", "Results, Cu 40", "printed reduction with two levels"),
        ("drift.red_3_levels", 0.53, "1", "Results and abstract", "printed reduction with three levels (abstract: up to 53 % on stiff clay, cu 40 kN/m2)"),
        ("drift.red_single_third", 0.28, "1", "Conclusion 1, cu 80", "single-level outrigger at 1/3 H, drift reduction"),
        ("drift.red_single_twothirds", 0.21, "1", "Conclusion 1, cu 80", "single-level outrigger at 2/3 H, drift reduction"),
        ("drift.red_single_top", 0.039, "1", "Conclusion 1, cu 80", "single-level outrigger at the top (1 H), drift reduction"),
        ("found.settlement_increase", 0.10, "1", "Conclusion 3, cu 40", "increase in total settlement with the outrigger"),
        ("found.horizontal_increase", 0.30, "1", "Conclusion 8, cu 40", "increase in horizontal displacement at foundation level"),
        ("found.pile_normal_increase", 0.35, "1", "Conclusion 7, cu 40", "increase in pile normal load"),
        ("found.pile_shear_increase", 0.79, "1", "Conclusion 7, cu 40", "increase in pile horizontal shear"),
):
    _add("azzam2026." + _k, _v, _u, _AZ, _AZP + _loc, _DP + _m)
_add("azzam2026.drift.check_1_level", (0.23 - 0.166) / 0.23, "1", _AZ, _AZP + "Results (arithmetic)", _DF + "(0.23 - 0.166)/0.23 = 27.8 %, reproduces the printed 28 %")
_add("azzam2026.drift.check_2_levels", (0.23 - 0.119) / 0.23, "1", _AZ, _AZP + "Results (arithmetic)", _DF + "(0.23 - 0.119)/0.23 = 48.3 %, reproduces the printed 48 %")
_add("azzam2026.drift.check_3_levels", (0.23 - 0.109) / 0.23, "1", _AZ, _AZP + "Results (arithmetic)", _DF + "(0.23 - 0.109)/0.23 = 52.6 %, reproduces the printed 53 %")

# ---- L141 Hasan, Hore, Al Alim and Hore 2024, Arab J Geosci 18:10, doi:10.1007/s12517-024-12155-4 (abstract read)
_HS = "L141"
_HSP = "Hasan et al. 2024 "
for _k, _v, _u, _loc, _m in (
        ("bldg.storeys", 42.0, "1", "Abstract", "storeys of the Dhaka tall building on a pile-mat foundation"),
        ("bldg.basements", 4.0, "1", "Abstract", "basement levels"),
):
    _add("hasan2024." + _k, _v, _u, _HS, _HSP + _loc, _DP + _m)

# ---- L144 Dorrinia, Pahlavan, Shamekhi Amiri and Sirjani 2025, Iran J Sci Technol Trans Civ Eng 50:647-666, doi:10.1007/s40996-025-01837-y (abstract and introduction read)
_DO = "L144"
_DOP = "Dorrinia et al. 2025 "
for _k, _v, _u, _loc, _m in (
        ("bldg.storeys", 33.0, "1", "Abstract", "storeys of the RC frame-core building with pile-raft foundation (Babolsar)"),
        ("records.per_level", 8.0, "1", "Sect. ground motions", "records per hazard level"),
        ("rp.low", 72.0, "1", "Sect. ground motions", "lower hazard-level return period, years"),
        ("rp.design", 475.0, "1", "Sect. ground motions", "design hazard-level return period, years"),
):
    _add("dorrinia2025." + _k, _v, _u, _DO, _DOP + _loc, _DP + _m)

# ---- methods papers: counts printed in the abstracts only
_add("lyu2023.bldg.storeys", 24.0, "1", "L134", "Lyu et al. 2023 Abstract", _DP + "storeys of the RC shear-wall application structure")
_add("lyu2023.bldg.dofs", 280000.0, "1", "L134", "Lyu et al. 2023 Abstract", _DP + "degrees of freedom of the application structure, nearly")
_add("li2020.params.count", 22.0, "1", "L135", "Li et al. 2020 Abstract", _DP + "modelling uncertainty parameters screened with the tornado diagram")
_add("li2020.params.critical", 10.0, "1", "L135", "Li et al. 2020 Abstract", _DP + "critical parameters kept after the sensitivity screening")
_add("cantagallo2024.im.count", 8.0, "1", "L146", "Cantagallo et al. 2024 Abstract", _DP + "scalar intensity measures compared for sufficiency")
_add("cantagallo2024.records.sets", 2.0, "1", "L146", "Cantagallo et al. 2024 Abstract", _DP + "sets of ground motion records")
_add("cantagallo2024.records.pairs", 20.0, "1", "L146", "Cantagallo et al. 2024 Abstract", _DP + "record pairs in each set")
_add("donaire2026.frame.storeys", 6.0, "1", "L145", "Donaire-Avila et al. 2026 Abstract", _DP + "storeys of the RC bare frame under earthquake sequences")


# ---- L149 Koketsu, Miyake, Okumura and Suzuki 2024, Earth Planets Space 76:75, doi:10.1186/s40623-024-02018-3 (abstract, source-model construction and conclusions read; open access CC BY)
# Lengths printed in km, areas in km2, velocities in km/s and density in g/cm3 are stored in the registry's canonical m, m2 (via m), m/s and kg/m3.
_KK = "L149"
_KKP = "Koketsu et al. 2024 "
for _k, _v, _u, _loc, _m in (
        ("scenario.m0", 15.9e20, "N*m", "Sect. source model, Eq. 1", "scenario-earthquake seismic moment from the crustal area-moment scaling"),
        ("scenario.mw", 8.1, "1", "Sect. source model", "moment magnitude of the scenario earthquake"),
        ("scenario.length", 220000.0, "m", "Sect. source model", "rupture length (printed 220 km)"),
        ("scenario.width", 64000.0, "m", "Sect. source model", "rupture width (printed 64 km)"),
        ("scenario.area", 14080.0e6, "m2", "Sect. source model", "rupture area (printed 14,080 km2)"),
        ("scenario.rake", 90.0, "1", "Sect. source model", "rake in degrees, pure reverse faulting"),
        ("scenario.mu", 33000.0, "MPa", "Table 2", "rigidity (printed 33 GPa)"),
        ("scenario.stress_drop", 2.3, "MPa", "Table 2", "average stress drop"),
        ("scenario.slip_avg", 3.4, "m", "Table 2", "average slip"),
        ("scenario.beta", 3500.0, "m/s", "Table 2", "S-wave velocity of the source medium (printed 3.5 km/s)"),
        ("scenario.rho", 2700.0, "kg/m3", "Table 2", "density (printed 2.7 g/cm3)"),
        ("scenario.fmax", 6.0, "Hz", "Table 2", "high-frequency limit of the simulation"),
        ("bedrock.vs_eng", 440.0, "m/s", "Sect. velocity model", "S-wave velocity of the engineering bedrock layer (printed 0.44 km/s)"),
        ("bedrock.vs_basement", 2900.0, "m/s", "Sect. velocity model", "S-wave velocity of the basement layer (printed 2.9 km/s)"),
        ("gorkha.m0", 7.4e20, "N*m", "Sect. source model", "seismic moment this paper assumes for the 2015 Gorkha earthquake (after Kobayashi et al. 2016)"),
        ("gorkha.mw", 7.8, "1", "Sect. source model", "moment magnitude this paper assumes for the 2015 Gorkha earthquake"),
        ("gorkha.area", 9600.0e6, "m2", "Sect. source model", "Gorkha rupture area taken as 120 km x 80 km"),
        ("scaling.coefficient", 1.035e-10, "1", "Eq. 1", "S[km2] = 1.035e-10 * M0[N*m]^(2/3), crustal-earthquake scaling in SI-based units"),
):
    _add("koketsu2024." + _k, _v, _u, _KK, _KKP + _loc, _DP + _m)
_add("koketsu2024.gorkha.m0_vs_kubo", 7.4e20, "N*m", _KK, _KKP + "Sect. source model vs L148", _DD + "this paper adopts Gorkha M0 7.4e20 N*m (Mw 7.8) while Kubo et al. 2016 (L148) estimate 7.5e20 N*m (Mw 7.9); both stay as printed")


# ------------------------------------------------------------------ Task 14 (2026-12-09): L150-L163, fourteen papers on wall and frame modelling validation, Rayleigh damping, viscous dampers and record selection
# REFERENCE ONLY (SOURCE_CHECKED). No value is a model default; each paper stays its own source. Reading depth: L150, L157, L158, L159 PARTLY READ (abstract plus the passages named in the index row); the rest abstract-level.
# Edit ledger: engineering/agent_edits/20261209_literature_L150_L163_wall_damping_damper_upload.md.
_X = (
    # prefix, source, (key, printed value, unit, locator, meaning)
    ("sun2023.", "L150", "Sun et al. 2023 ", (
        ("bldg.storeys", 10.0, "1", "Abstract", "storeys of the E-Defense 2015 full-scale RC test building"),
        ("damping.target", 0.025, "1", "Sect. 3.3", "damping ratio set at the two anchor modes of the Rayleigh model"),
        ("damping.asce7_cap", 0.025, "1", "Sect. 3.3", "ASCE 7-16 limit on inherent damping in the significant modes, as quoted by the paper"),
        ("damping.measured_wall", 0.025, "1", "Sect. 3.3", "identified average damping ratio of the first three modes, wall direction"),
        ("damping.measured_frame", 0.016, "1", "Sect. 3.3", "identified average damping ratio of the first three modes, frame direction"),
        ("damping.mode_a", 1.0, "1", "Sect. 3.3", "first Rayleigh anchor mode (1st translational, frame direction)"),
        ("damping.mode_b", 9.0, "1", "Sect. 3.3", "second Rayleigh anchor mode (3rd translational, wall direction)"),
        ("drift.max_frame", 0.029, "1", "Abstract", "maximum inter-storey drift of the test under JMA-Kobe 100 percent, frame direction"),
        ("drift.wall_error", 0.148, "1", "Conclusion 1", "average error of the peak inter-storey drift in the wall direction, JMA-Kobe 100 percent"),
    )),
    ("janevski2023.", "L151", "Janevski et al. 2023 ", (
        ("bldg.storeys", 10.0, "1", "Abstract", "storeys of the same E-Defense test building"),
        ("drift.wall_calc", 0.019, "1", "Abstract", "calculated maximum drift, wall direction, strongest test"),
        ("drift.wall_meas", 0.015, "1", "Abstract", "measured maximum drift, wall direction"),
        ("drift.frame_calc", 0.029, "1", "Abstract", "calculated maximum drift, frame direction"),
        ("drift.frame_meas", 0.031, "1", "Abstract", "measured maximum drift, frame direction"),
        ("acc.wall_calc", 13.8, "m/s2", "Abstract", "calculated maximum acceleration, wall direction"),
        ("acc.wall_meas", 13.5, "m/s2", "Abstract", "measured maximum acceleration, wall direction"),
        ("acc.frame_calc", 15.8, "m/s2", "Abstract", "calculated maximum acceleration, frame direction"),
        ("acc.frame_meas", 19.0, "m/s2", "Abstract", "measured maximum acceleration, frame direction"),
        ("joint.yield_rot_factor", 0.55, "1", "Abstract", "average reduction of the scissors-model yield rotation for substandard joints, as a share of the standard value"),
        ("joint.strength_factor", 0.30, "1", "Abstract", "average reduction of the near-collapse joint strength, as a share of the standard value"),
    )),
    ("tsai2025.", "L152", "Tsai et al. 2025 ", (
        ("eq.mw", 6.3, "1", "Abstract", "moment magnitude of the 29 May 2008 Olfus earthquake used in the challenge step"),
        ("bldg.storeys", 4.0, "1", "Abstract", "storeys of the Icelandic RC wall building assessed"),
        ("shake.levels", 9.0, "1", "Abstract", "intensity levels of the U-shaped wall shaking-table test"),
    )),
    ("zapata2025.", "L153", "Zapata et al. 2025 ", (
        ("slab.factor_min", 1.1, "1", "Abstract", "lowest factor by which models without slabs misjudge deformation capacity and shear capacity"),
        ("slab.factor_max", 2.0, "1", "Abstract", "highest such factor"),
        ("wall.thickness_min", 80.0, "mm", "Abstract", "lowest wall thickness of thin RC wall buildings"),
        ("wall.thickness_max", 150.0, "mm", "Abstract", "highest wall thickness"),
        ("bldg.low_storeys", 5.0, "1", "Abstract", "storeys of the low-rise Colombian building"),
        ("bldg.mid_storeys", 15.0, "1", "Abstract", "storeys of the mid-rise Colombian building"),
    )),
    ("navarro2024.", "L155", "Navarro Carranza et al. 2024 ", (
        ("tests.count", 23.0, "1", "Abstract", "RC wall cyclic tests used to validate the bar-fracture model"),
    )),
    ("gremer2022.", "L157", "Gremer et al. 2022 ", (
        ("modal_mass.threshold", 0.95, "1", "Conclusions", "cumulative effective modal mass share used to choose the second Rayleigh anchor mode"),
    )),
    ("dedomenico2021.", "L158", "De Domenico and Hajirasouliha 2021 ", (
        ("alpha.comm_min", 0.1, "1", "Sect. 2", "lowest velocity exponent of commercially available nonlinear viscous dampers"),
        ("alpha.comm_max", 0.5, "1", "Sect. 2", "highest velocity exponent of commercially available devices"),
        ("alpha.linear", 1.0, "1", "Sect. 2", "exponent of an ideal linear viscous damper"),
        ("frames.low", 3.0, "1", "Abstract", "storeys of the smallest steel frame"),
        ("frames.mid", 7.0, "1", "Abstract", "storeys of the middle steel frame"),
        ("frames.high", 12.0, "1", "Abstract", "storeys of the tallest steel frame"),
    )),
    ("kiral2024.", "L159", "Kiral et al. 2024 ", (
        ("alpha.min", 0.3, "1", "Sect. 2", "lowest velocity exponent the paper quotes (its Ref. 34)"),
        ("alpha.max", 2.0, "1", "Sect. 2", "highest velocity exponent the paper quotes"),
        ("period.fixed", 0.84, "s", "Sect. 4", "fundamental period of the fixed bridge system"),
        ("period.isolated", 1.06, "s", "Sect. 4", "fundamental period of the isolated bridge system"),
    )),
    ("pant2016.", "L160", "Pant and Maharjan 2016 ", (
        ("records.min", 7.0, "1", "Abstract", "number of time histories found sufficient for isolation displacement demand"),
        ("records.subset_min", 7.0, "1", "Abstract", "smallest record subset studied"),
        ("records.subset_max", 14.0, "1", "Abstract", "largest record subset studied"),
    )),
    ("mehmood2020.", "L162", "Mehmood et al. 2020 ", (
        ("bldg.storeys", 44.0, "1", "Abstract", "storeys of the RC core-wall building used to verify the modal decomposition method"),
    )),
)
for _pre, _src, _auth, _rows in _X:
    for _k, _v, _u, _loc, _m in _rows:
        _add(_pre + _k, _v, _u, _src, _auth + _loc, _DP + _m)
_add("dedomenico2021.alpha.vs_kiral", 0.5, "1", "L158", "De Domenico and Hajirasouliha 2021 Sect. 2 vs L159", _DD + "L158 gives 0.1 to 0.5 for commercial devices while L159 quotes 0.3 to 2; both stay as printed and the thesis damper card keeps its own single source")


# ------------------------------------------------------------------ Task 15 (2026-12-09): NLTHA minimum-data survey from the deeper read of L139, L150, L152-L155
# REFERENCE ONLY (SOURCE_CHECKED). Damping, anchor modes, record count, slab stiffness and integration values printed in the passages read; no model default changed.
# Ledger: engineering/agent_edits/20261209_nltha_minimum_data_priority.md. Gravity and damping-basis differences are kept as DOCUMENTED_DISCREPANCY.
_N = (
    ("budak2022.", "L139", "Budak et al. 2023 ", (
        ("damping.target", 0.025, "1", "Sect. 4 (NTHA)", "Rayleigh damping ratio set at the first and fifth modes of the 253 m core-wall building"),
        ("damping.mode_a", 1.0, "1", "Sect. 4 (NTHA)", "first Rayleigh anchor mode"),
        ("damping.mode_b", 5.0, "1", "Sect. 4 (NTHA)", "second Rayleigh anchor mode"),
        ("damping.sle_spectrum", 0.025, "1", "Sect. 3 (SLE spectrum)", "viscous damping ratio of the serviceability spectrum, because little cracking is expected"),
        ("records.pairs", 18.0, "1", "Sect. 4 (NTHA)", "ground-motion pairs scaled to the MCE spectrum (ASCE 7-16 scaling on the geometric mean)"),
    )),
    ("deng2026.", "L154", "Deng and Henry 2026 ", (
        ("damping.target", 0.03, "1", "Sect. 2.1", "tangent-stiffness Rayleigh damping ratio for tall RC walls, citing CTBUH 2008 and Gilles and McClure 2012"),
    )),
    ("zapata2025.", "L153", "Zapata et al. 2025 ", (
        ("damping.target", 0.025, "1", "Sect. 3.1", "Rayleigh damping ratio at the first and third modes, proportional to the initial stiffness"),
        ("damping.mode_a", 1.0, "1", "Sect. 3.1", "first Rayleigh anchor mode"),
        ("damping.mode_b", 3.0, "1", "Sect. 3.1", "second Rayleigh anchor mode"),
        ("newmark.beta", 0.25, "1", "Sect. 3.1", "Newmark beta of the integration scheme"),
        ("newmark.gamma", 0.5, "1", "Sect. 3.1", "Newmark gamma of the integration scheme"),
        ("gravity.live_factor", 0.25, "1", "Sect. 3.1", "live-load factor in the gravity combination 1.0 D + 0.25 L"),
        ("slab.ig_ls10", 0.10, "1", "Sect. 3.3", "slab inertia as a share of gross inertia, validation case (label printed LS10)"),
        ("slab.ig_ls25", 0.24, "1", "Sect. 3.3", "slab inertia share printed as 24 percent in the text while the case is labelled LS25"),
        ("slab.ig_ls40", 0.40, "1", "Sect. 3.3", "slab inertia share, validation case LS40"),
        ("slab.ig_ls50", 0.50, "1", "Table 3", "linear slab with 50 percent of gross inertia"),
        ("slab.ig_ls100", 1.0, "1", "Table 3", "linear slab with the full gross inertia"),
    )),
    ("tsai2025.", "L152", "Tsai et al. 2025 ", (
        ("damping.pre_sim", 0.05, "1", "Sect. shaking-table test", "Rayleigh damping ratio of the blind prediction model"),
        ("damping.post_sim", 0.02, "1", "Sect. shaking-table test", "ratio after the post-simulation, which improved the fit"),
    )),
    ("navarro2024.", "L155", "Navarro Carranza et al. 2024 ", (
        ("psi.min", 0.17, "1", "Table 2", "lowest calibrated equivalent slenderness factor over the 23 walls"),
        ("psi.max", 1.79, "1", "Table 2", "highest calibrated equivalent slenderness factor"),
        ("gauge_length", 203.2, "mm", "Sect. 4.2.4", "reference gauge length of the monotonic bar tests (8 inches) used by the fracture model"),
    )),
)
for _pre, _src, _auth, _rows in _N:
    for _k, _v, _u, _loc, _m in _rows:
        _add(_pre + _k, _v, _u, _src, _auth + _loc, _DP + _m)
_add("zapata2025.damping.basis_vs_sun", 0.025, "1", "L153", "Zapata et al. 2025 Sect. 3.1 vs L150 Sect. 3.3", _DD + "L153 builds Rayleigh damping on the initial stiffness while L150 and L154 use the tangent stiffness; the ratio 0.025 agrees, the stiffness basis does not")
_add("zapata2025.gravity.vs_thesis", 0.25, "1", "L153", "Zapata et al. 2025 Sect. 3.1", _DD + "L153 uses 1.0 D + 0.25 L; the thesis full gravity benchmark is 1.0 D + 1.0 L and its seismic weight follows NBC 105:2025 Table 5-1, so this factor is not transferred")


# ------------------------------------------------------------------ Task 16 (2026-12-09): FVD exponent bracket and example exponent (full read of L115 and L116)
# REFERENCE ONLY (SOURCE_CHECKED). The bracket 0.3 to 1.0 is the user's thesis bracket; L115 printed the two end cases it compares.
_add("altieri2018.alpha.low", 0.3, "1", "L115", "Altieri et al. 2018 conclusions", _DP + "lower velocity exponent compared in the reliability-based design")
_add("altieri2018.alpha.high", 1.0, "1", "L115", "Altieri et al. 2018 conclusions", _DP + "linear damper, the upper case compared")
_add("altieri2018.force_reduction.alpha03_vs_1", 0.30, "1", "L115", "Altieri et al. 2018 conclusions", _DP + "reduction of the sum of damper forces for alpha 0.3 against alpha 1")
_add("altieri2018.target_pf", 0.10, "1", "L115", "Altieri et al. 2018 conclusions", _DP + "target failure probability in 50 years for that reduction")
_add("tan2014.position.example", 0.51, "1", "L116", "Tan et al. 2014 Sect. 5.3, Table 2", _DP + "outrigger position ratio (alpha, height of the damped outrigger over the building height) of the worked example; NOT a damper velocity exponent")
for _p, _c, _z in ((0, 0.47, 0.93), (0.5, 0.23, 0.27), (1, 0.16, 0.17), (2, 0.10, 0.09), (4, 0.06, 0.05)):
    _k = str(_p).replace(".", "_")
    _add(f"tan2014.table2.p{_k}.c_opt", _c, "1", "L116", "Tan et al. 2014 Table 2", _DP + f"optimal non-dimensional damping coefficient of the first mode, core-to-column stiffness ratio p = {_p}, position 0.51")
    _add(f"tan2014.table2.p{_k}.zeta_max", _z, "1", "L116", "Tan et al. 2014 Table 2", _DP + f"maximum first-mode modal damping ratio, p = {_p}, position 0.51")


# ------------------------------------------------------------------ Task 17 (2026-12-09): Baker 2007 pulse classification (L164, read in full)
# REFERENCE ONLY (SOURCE_CHECKED). The wavelet extraction is not coded; these are the printed coefficients, thresholds and counts.
_B7 = (
    ("logit.c0", -23.3, "1", "Eq. 3", "constant of the logistic pulse indicator"),
    ("logit.c_pgv", 14.6, "1", "Eq. 3", "coefficient of the PGV ratio (residual over original record) in the pulse indicator"),
    ("logit.c_energy", 20.5, "1", "Eq. 3", "coefficient of the energy ratio in the pulse indicator"),
    ("pulse_threshold", 0.85, "1", "Classification section", "records with a pulse indicator above this are classified as pulses"),
    ("nonpulse_threshold", 0.15, "1", "Classification section", "records with a pulse indicator below this are classified as non-pulses"),
    ("pgv_min", 300.0, "mm/s", "Exclusion of Ground Motions with PGV < 30 cm/sec", "peak ground velocity floor, printed as 30 cm/s and held as 300 mm/s"),
    ("early.t_orig_pct", 0.20, "1", "Exclusion of Late-Arriving Pulses", "share of the original record's cumulative squared velocity used for the early-pulse test"),
    ("early.t_pulse_pct", 0.10, "1", "Exclusion of Late-Arriving Pulses", "share of the extracted pulse's cumulative squared velocity used for the early-pulse test"),
    ("pulse_coefficients", 10.0, "1", "Extraction of the Velocity Pulse", "wavelet coefficients kept in the extracted pulse (Daubechies order 4 mother wavelet)"),
    ("training.records", 398.0, "1", "Determination of the Significance", "fault-normal NGA records (Mw above 5.5, within 30 km) classified manually"),
    ("training.pulse", 124.0, "1", "Determination of the Significance", "manual classification: potentially pulse-like"),
    ("training.nonpulse", 190.0, "1", "Determination of the Significance", "manual classification: non-pulse-like"),
    ("training.ambiguous", 84.0, "1", "Determination of the Significance", "manual classification: ambiguous"),
    ("agreement", 0.88, "1", "Determination of the Significance", "share of manually classified pulse or non-pulse records that the automatic rule classified the same way"),
    ("ambiguous_share", 0.11, "1", "Determination of the Significance", "share of those records the rule called ambiguous"),
    ("misclassified", 0.01, "1", "Determination of the Significance", "share the rule misclassified (two missed pulses)"),
    ("nga.pulses_found", 91.0, "1", "Exclusion of Ground Motions with PGV < 30 cm/sec; Table 1", "fault-normal NGA components meeting all three criteria out of about 3500 recordings"),
    ("tp.c0", -5.78, "1", "Eq. 5", "intercept of E[ln Tp] = c0 + c_mw Mw"),
    ("tp.c_mw", 1.02, "1", "Eq. 5", "magnitude coefficient of E[ln Tp]"),
    ("tp.sigma_ln", 0.55, "1", "Observed Pulses as a Function of Seismological Parameters", "standard deviation of ln Tp about Eq. 5 (0.70 when Tp is taken from the velocity-spectrum peak)"),
)
for _k, _val, _u, _loc, _m in _B7:
    _add("baker2007." + _k, _val, _u, "L164", "Baker 2007 " + _loc, _DP + _m)

# ------------------------------------------------------------------ Task 18 (2026-12-09): modelling values read from L140 and L145 (uploaded 20-paper batch)
# REFERENCE ONLY (SOURCE_CHECKED). No model default changed. L140 modelling passage (Sect. 3) and L145 Sect. 2-3 read as text; other sections not read.
for _k, _v, _u, _loc, _m in (
        ("odabasi2021.damping.modal", 0.025, "1", "Odabasi et al. 2021 Sect. 3 (modelling)", "modal damping ratio applied to all computed modes of the OpenSees archetypes"),
        ("odabasi2021.damping.rayleigh", 0.0025, "1", "Odabasi et al. 2021 Sect. 3 (modelling)", "additional Rayleigh damping ratio at the first and second translational modes"),
        ("odabasi2021.ip.count", 5.0, "1", "Odabasi et al. 2021 Sect. 3 (modelling)", "integration points of each force-based beam-column element"),
        ("odabasi2021.ip.beam_nonlinear", 2.0, "1", "Odabasi et al. 2021 Sect. 3 (modelling)", "end integration points of a beam that carry nonlinear fiber sections (inner three stay elastic)"),
        ("donaire2026.damping.total", 0.05, "1", "Donaire-Avila et al. 2026 Sect. 2", "Rayleigh equivalent viscous damping ratio of the 6-storey RC frame (prEN 1998-1-2:2025, buildings up to 30 m)"),
        ("donaire2026.damping.inherent", 0.02, "1", "Donaire-Avila et al. 2026 Sect. 2", "inherent part of the 5 percent; the rest stands for soil-structure interaction not modelled"),
        ("donaire2026.solver.tol", 1e-5, "1", "Donaire-Avila et al. 2026 Sect. 2", "convergence tolerance of the energy-increment test used with HHT integration"),
        ("donaire2026.fck", 25.0, "MPa", "Donaire-Avila et al. 2026 Sect. 2", "characteristic concrete cylinder strength of the frame"),
        ("donaire2026.fyk", 500.0, "MPa", "Donaire-Avila et al. 2026 Sect. 2", "characteristic reinforcement yield strength"),
        ("donaire2026.fym_factor", 1.15, "1", "Donaire-Avila et al. 2026 Sect. 2", "mean yield strength fym = 1.15 fyk"),
):
    _add(_k, _v, _u, "L140" if _k.startswith("odabasi") else "L145", _loc, _DP + _m)
_add("odabasi2021.mass.live_share", 0.25, "1", "L140", "Odabasi et al. 2021 Sect. 3 (modelling)", _DD + "L140 takes seismic mass and static load as dead plus 25 percent of the code live load; the thesis full gravity benchmark is 1.0 D + 1.0 L and its seismic weight follows NBC 105:2025 Table 5-1, so this share is not adopted")
_add("donaire2026.stiffness.cracked_ratio", (1.25 / 1.53) ** 2, "1", "L145", "Donaire-Avila et al. 2026 Sect. 3 (T1 1.25 s to 1.53 s after gravity)", _DF + "(1.25/1.53)^2 = 0.667, reproduces the printed 66 percent loss of the initial lateral stiffness")

# ------------------------------------------------------------------ Task 19 (2026-12-09): L158 NVD frames and L155 MVLEM mesh (second upload batch)
# REFERENCE ONLY (SOURCE_CHECKED). L158: modelling passage and damper-brace Sect. 2 read as text. L155: Sect. 4 mesh passages read as text.
for _k, _v, _u, _src, _loc, _m in (
        ("l158.frame.gauss_lobatto_points", 5.0, "1", "L158", "Sect. 2 (frames)", "Gauss-Lobatto integration points of each force-based nonlinearBeamColumn element"),
        ("l158.frame.fibres_beam", 40.0, "1", "L158", "Sect. 2 (frames)", "fibres of a wide-flange beam section"),
        ("l158.frame.fibres_column", 52.0, "1", "L158", "Sect. 2 (frames)", "fibres of a square hollow column section"),
        ("l158.steel.fy", 275.0, "MPa", "L158", "Sect. 2 (frames)", "S275 nominal yield strength of beams and columns"),
        ("l158.steel.hardening_ratio", 0.01, "1", "L158", "Sect. 2 (frames)", "strain-hardening ratio of the frame steel"),
        ("l158.damping.rayleigh", 0.05, "1", "L158", "Sect. 2 (frames)", "Rayleigh damping ratio at the first mode and the mode reaching cumulative mass participation above 95 percent"),
        ("l158.damping.mass_participation_mode", 0.95, "1", "L158", "Sect. 2 (frames)", "cumulative mass participation that sets the second Rayleigh anchor mode"),
        ("l158.newmark.beta", 0.25, "1", "L158", "Sect. 2 (frames)", "Newmark constant average acceleration scheme, beta"),
        ("l158.newmark.gamma", 0.5, "1", "L158", "Sect. 2 (frames)", "Newmark constant average acceleration scheme, gamma"),
        ("l155.fibres.boundary", 36.0, "1", "L155", "Sect. 4.2.6", "baseline fibres of each boundary element in the validation models"),
        ("l155.fibres.web", 30.0, "1", "L155", "Sect. 4.2.6", "baseline fibres of the unconfined portion of the wall section"),
        ("l155.fibres.pugh_converged", 32.0, "1", "L155", "Sect. 4.2.6 (citing Pugh 2012)", "fibres along a force-based section that Pugh found enough to converge"),
        ("l155.base_element_size", 203.2, "mm", "L155", "Sect. 4.2.6 (8 in, ASTM A370 gauge length)", "element length at the wall base, tied to the bar-test gauge length"),
):
    _add(_k, _v, _u, _src, _src + " " + _loc, _DP + _m)

# ---- L158 De Domenico and Hajirasouliha 2021 (2026-12-10 third pass): FVD design procedure, Sects. 2.2, 3.2, 3.4 and 7 read as text.
# REFERENCE ONLY (SOURCE_CHECKED). 3-, 7- and 12-storey steel frames with an EC8 spectrum and NO outrigger; interstorey dampers. Not thesis defaults.
for _k, _v, _u, _loc, _m in (
        ("l158.design.alpha", 0.3, "1", "p. 5026 Sect. 3.2", "velocity exponent fixed at every storey in the design runs (citing Altieri et al. 2018)"),
        ("l158.design.drift_target.DBE", 1.5, "percent", "p. 5026 Sect. 3.2", "target interstorey drift ratio at DBE (life safety, FEMA-356 braced steel frames)"),
        ("l158.design.drift_target.MCE", 2.0, "percent", "p. 5026 Sect. 3.2", "target interstorey drift ratio at MCE (collapse prevention)"),
        ("l158.update.gamma", 2.0, "1", "pp. 5028-5030 Sect. 3.4", "convergence factor of Eq. 16 used in all later analyses"),
        ("l158.update.gamma_range_min", 1.0, "1", "p. 5030 Sect. 3.4", "lower end of the convergence-factor range found reasonable (1.0 to 2.0)"),
        ("l158.update.gamma_not_above", 4.0, "1", "p. 5029 Sect. 3.4", "values above this are not recommended (fluctuation, no convergence)"),
        ("l158.update.iterations_min", 10.0, "1", "p. 5030 Sect. 3.4", "lower end of the nonlinear analyses generally needed to converge (10 to 15)"),
        ("l158.update.iterations_max", 15.0, "1", "p. 5030 Sect. 3.4", "upper end of the nonlinear analyses generally needed to converge"),
        ("l158.brace.u_tot", 10.8, "mm", "p. 5022 Sect. 2.2", "total damper-brace elongation used in Eq. 15 for the 5.94 m S275 brace of the study frames"),
        ("l158.market.stroke_max", 900.0, "mm", "p. 5023 Sect. 2.2", "extended stroke (plus or minus) quoted for market dampers (Taylor Devices 2020); damper limit states are not modelled"),
        ("l158.result.added_damping_ratio", 15.0, "percent", "p. 5045 Sect. 7", "added damping ratio of the optimum uniform-damage-distribution solution"),
):
    _add(_k, _v, _u, "L158", "L158 " + _loc, _DP + _m)

# ------------------------------------------------------------------ Task 20 (2026-12-09): L154 fibre-wall, L152 MVLEM-3D wall and L157 damping values (re-uploaded batch)
# REFERENCE ONLY (SOURCE_CHECKED). L154 Sect. 2.1-2.2, L152 Sect. 2.2.1-2.2.3 and L157 Sect. 4 and 9 read as text.
for _k, _v, _u, _src, _loc, _m in (
        ("l154.integration.gauss_legendre_points", 5.0, "1", "L154", "Sect. 2.1", "Gauss-Legendre points of each displacement-based wall element (citing Calabrese et al. 2010)"),
        ("l154.shear_spring.area_factor", 0.8, "1", "L154", "Sect. 2.1", "share of the gross area used for the elastic shear spring, k = G * 0.8 Ag / tributary length"),
        ("l154.shear_share_of_drift", 0.10, "1", "L154", "Sect. 2.1", "shear deformation share of total lateral deformation in tall flexure-controlled walls, about 10 percent"),
        ("l154.concrete.ft_coeff", 0.3, "1", "L154", "Sect. 2.2", "tensile strength 0.3 fck^(2/3) from the fib Model Code 2010"),
        ("l152.rebar.fracture_strain", 0.05, "1", "L152", "Sect. 2.2.3", "tensile strain limit that defines rebar fracture in the post-simulation (Panagiotou and Restrepo 2011)"),
        ("l152.concrete.crush_strain_unconfined", 0.004, "1", "L152", "Sect. 2.2.3", "compression strain limit of unconfined concrete (Humar et al. 2011)"),
        ("l152.concrete.crush_strain_confined", 0.015, "1", "L152", "Sect. 2.2.3", "compression strain limit of confined concrete (Humar et al. 2011)"),
        ("l152.concrete.Ec_coeff", 5000.0, "1", "L152", "Sect. 2.2.1", "Ec = 5000 sqrt(fc') in MPa, used for the Concrete04 wall model"),
        ("l152.steel.E_default", 200000.0, "MPa", "L152", "Sect. 2.2.1", "steel modulus used where no test value existed (200 GPa)"),
        ("l157.damping.ratio", 0.05, "1", "L157", "Sect. 4", "damping ratio of the first mode and of the second anchor mode in all Rayleigh variants"),
        ("l157.overdamp.eight_storey_mode7", 0.125, "1", "L157", "Sect. 4", "damping of the seventh (first vertical) mode of the eight-storey frame when Rayleigh uses mode 1 and the 95 percent horizontal-mass mode"),
):
    _add(_k, _v, _u, _src, _src + " " + _loc, _DP + _m)

# ------------------------------------------------------------------ Task 21 (2026-12-09): BRB values, fourth upload batch (L165 Ghowsi and Sahoo, L166 Catalan et al., L167 Lin and Takeuchi)
# REFERENCE ONLY (SOURCE_CHECKED). Modelling passages read as text. L166 used IDARC (Bouc-Wen), L165 ABAQUS, L167 OpenSees with a bilinear BRB truss.
for _k, _v, _u, _src, _loc, _m in (
        ("lin2019.brb.post_yield_ratio", 0.01, "1", "L167", "Sect. 2-3", "post-yield stiffness ratio of the bilinear BRB truss element in the OpenSees outrigger model"),
        ("lin2019.brb.yield_deformation_over_length", 0.001, "1", "L167", "Sect. 3", "required BRB yield deformation, approximately 1/1000 of the BRB length"),
        ("lin2019.damping.rayleigh", 0.02, "1", "L167", "Sect. 4", "Rayleigh damping ratio at the first and second modes in all nonlinear response history analyses"),
        ("lin2019.records.count", 8.0, "1", "L167", "Sect. 4", "ground motions scaled to the design spectrum between 0.2 T1 and 1.5 T1"),
        ("lin2019.scale.t_lower", 0.2, "1", "L167", "Sect. 4", "lower period factor of the scaling range, times T1"),
        ("lin2019.scale.t_upper", 1.5, "1", "L167", "Sect. 4", "upper period factor of the scaling range, times T1"),
        ("catalan2025.brb.core_strain_min", 0.02, "1", "L166", "Sect. 3 (design)", "lower end of the maximum average core strain taken as satisfactory"),
        ("catalan2025.brb.core_strain_max", 0.03, "1", "L166", "Sect. 3 (design)", "upper end of the maximum average core strain taken as satisfactory"),
        ("catalan2025.brb.force_ratio_cp", 1.4, "1", "L166", "Sect. 3, Step V", "maximum BRB force at collapse prevention over yield force, from laboratory tests"),
        ("catalan2025.brb.force_ratio_ls", 1.25, "1", "L166", "Sect. 3, Step V", "maximum force over yield force at life safety"),
        ("catalan2025.brb.force_ratio_io", 1.20, "1", "L166", "Sect. 3, Step V", "maximum force over yield force at immediate occupancy"),
        ("catalan2025.brb.kcp_over_kop_min", 0.05, "1", "L166", "Sect. 3, Step V", "minimum ratio of the stiffness at collapse prevention to the stiffness at operational level"),
        ("ghowsi2019.friction.optimum", 0.15, "1", "L165", "Sect. 5.1", "friction coefficient between core and restrainer giving the best cyclic behaviour in the ABAQUS study"),
        ("ghowsi2019.friction.range_max", 0.5, "1", "L165", "Abstract", "upper end of the friction coefficient range studied (0 to 0.5)"),
        ("ghowsi2019.gap.range_max", 5.0, "mm", "L165", "Abstract", "upper end of the core-restrainer gap range studied (0 to 5 mm)"),
):
    _add(_k, _v, _u, _src, _src + " " + _loc, _DP + _m)
_add("lin2019.damping.vs_repo", 0.02, "1", "L167", "L167 Sect. 4 vs repo DEFAULT_INHERENT_DAMPING_RATIO", _DD + "L167 uses 2 percent Rayleigh at modes 1 and 2 for a BRB outrigger study, while the repo default and L139, L140 and L153 use 2.5 percent; a documented difference, no default changed")

# ------------------------------------------------------------------ access
def keys(prefix: str = "") -> list:
    """Return sorted register keys matching the supplied prefix.

    Args:
        prefix: String prefix (empty means all registered keys).

    Returns:
        A fresh list of exact key strings in the original lexicographic order.

    References:
        [REF docs/source/components/sections/verified_source_values.py.md]

    Limitations:
        The register is populated during import; the private registration
        helper invalidates the key index. Values are never cached here.
    """
    global _SORTED_KEYS
    if type(prefix) is not str:
        # Preserve startswith tuple, subclass and invalid-type behavior.
        return sorted(k for k in _TABLE if k.startswith(prefix))
    if not _SORTED_KEYS:
        _SORTED_KEYS = tuple(sorted(_TABLE))
    ordered = _SORTED_KEYS
    if not prefix:
        return list(ordered)
    lo = bisect_left(ordered, prefix)
    hi = lo
    while hi < len(ordered) and ordered[hi].startswith(prefix):
        hi += 1
    return list(ordered[lo:hi])


def get(key: str) -> VerifiedValue:
    """[REF docs/source/components/sections/verified_source_values.py.md]"""
    try:
        return _TABLE[key]
    except KeyError:
        raise KeyError(f"no verified value {key!r}; use keys() to list them") from None


def convert(value: float, from_unit: str, to_unit: str) -> float:
    """Convert between units of the same dimension (stress, stiffness, ratio). [REF docs/source/components/sections/verified_source_values.py.md]"""
    (d1, f1), (d2, f2) = _UNITS[from_unit], _UNITS[to_unit]
    if d1 != d2:
        raise ValueError(f"cannot convert {from_unit} ({d1}) to {to_unit} ({d2})")
    return value * f1 / f2


def value(key: str, unit: str | None = None) -> float:
    """Verified value, in its canonical unit or in ``unit`` (e.g. ``value('carreno.E', 'kN/m2')``). [REF docs/source/components/sections/verified_source_values.py.md]"""
    v = get(key)
    return v.value if unit is None else convert(v.value, v.unit, unit)


def damping_coefficient(c: float, from_unit: str, to_unit: str, alpha: float) -> float:
    """Convert C of F = C |v|^alpha between 'kN/(mm/s)^a' and 'kN/(m/s)^a' (velocity unit changes by 1000, so C changes by 1000^alpha). [REF docs/source/components/sections/verified_source_values.py.md]"""
    ok = ("kN/(mm/s)^a", "kN/(m/s)^a")
    if from_unit not in ok or to_unit not in ok:
        raise ValueError(f"units must be one of {ok}")
    if from_unit == to_unit:
        return float(c)
    f = 1000.0 ** float(alpha)
    return c * f if from_unit == ok[0] else c / f


# ------------------------------------------------------------------ EN 1992-1-1:2023 formulas (fck, fcm are cylinder strengths in MPa)
def en2023_fcm(fck_mpa: float) -> float:
    """[REF docs/source/components/sections/verified_source_values.py.md]"""
    return float(fck_mpa) + value("en2023.fcm_offset")


def en2023_fctm(fck_mpa: float) -> float:
    """Table 5.1 mean tensile strength, MPa. [REF docs/source/components/sections/verified_source_values.py.md]"""
    fck = float(fck_mpa)
    if fck <= value("en2023.fctm_class_limit"):
        return value("en2023.fctm_coeff_le_C50") * fck ** (2.0 / 3.0)
    return value("en2023.fctm_coeff_gt_C50") * fck ** (1.0 / 3.0)


def en2023_ecm(fck_mpa: float, kE: float | None = None) -> float:
    """Eq. 5.1, MPa. kE defaults to 9500 (quartzite) and must lie in 5000-13000. [REF docs/source/components/sections/verified_source_values.py.md]"""
    k = value("en2023.kE_default") if kE is None else float(kE)
    if not value("en2023.kE_min") <= k <= value("en2023.kE_max"):
        raise ValueError("kE must lie between 5000 and 13000")
    return k * en2023_fcm(fck_mpa) ** (1.0 / 3.0)


def en2023_eps_c1(fck_mpa: float) -> float:
    """Eq. 5.9: eps_c1 = min(0.7 fcm^(1/3) per mille, 2.8 per mille). Positive strain, dimensionless. [REF docs/source/components/sections/verified_source_values.py.md]"""
    return min(value("en2023.eps_c1_coeff") * en2023_fcm(fck_mpa) ** (1.0 / 3.0) / 1000.0, value("en2023.eps_c1_cap"))


def en2023_eps_cu1(fck_mpa: float) -> float:
    """Eq. 5.10: eps_cu1 = min(2.8 + 14 (1 - fcm/108)^4 per mille, 3.5 per mille). Positive strain, dimensionless. [REF docs/source/components/sections/verified_source_values.py.md]"""
    r = 1.0 - en2023_fcm(fck_mpa) / value("en2023.eps_cu1_fcm_ref")
    return min(value("en2023.eps_cu1_base") + value("en2023.eps_cu1_coeff") * r ** 4, value("en2023.eps_cu1_cap"))


# ------------------------------------------------------------------ Pacheco et al. 2019 (L086): code relations and model-uncertainty factors, reference only
_PACHECO_AGGREGATES = ("quartzite", "basalt", "sandstone", "limestone", "recycled")
_PACHECO_TABLE_AGG = {"LS": "limestone", "QZ": "quartzite", "BS": "basalt", "GR": "granite", "RA": "recycled"}
_PACHECO_CODES = ("ec2008", "mc2010_draft2017", "aci")


def pacheco2019_alpha(aggregate: str) -> float:
    """Aggregate factor alpha of the code Ecm relations (quartzite 1.0, basalt 1.2, sandstone 0.7, limestone 0.9; recycled 0.7 as used by the authors). [REF L086 Pacheco et al. 2019 doi:10.3151/jact.17.3.102 Sec. 3.1 p. 103; docs/source/components/sections/verified_source_values.py.md]"""
    if aggregate not in _PACHECO_AGGREGATES:
        raise ValueError(f"aggregate must be one of {_PACHECO_AGGREGATES}")
    return value("pacheco2019.alpha." + aggregate)


def pacheco2019_fctm_draft2017(fcm_mpa: float) -> float:
    """Eq. 3 (October 2017 draft of EC2), MPa: 0.30 (fcm - 8)^(2/3) up to C50, 1.10 (fcm - 8)^(1/3) above; the class follows fck = fcm - 8. Reference only. [REF L086 Table 1 p. 103; docs/source/components/sections/verified_source_values.py.md]"""
    fck = float(fcm_mpa) - value("pacheco2019.fcm_offset")
    if fck <= 0.0:
        raise ValueError("fcm must exceed 8 MPa")
    if fck <= value("pacheco2019.fctm.class_limit"):
        return value("pacheco2019.fctm.draft2017.coeff_le_C50") * fck ** value("pacheco2019.fctm.draft2017.exp_le_C50")
    return value("pacheco2019.fctm.draft2017.coeff_gt_C50") * fck ** value("pacheco2019.fctm.draft2017.exp_gt_C50")


def pacheco2019_ecm_draft2017(fcm_mpa: float, aggregate: str = "quartzite") -> float:
    """Eq. 7 (October 2017 draft of EC2), MPa: alpha 10000 fcm^(1/3). The published EN 1992-1-1:2023 default is 9500 (see en2023_ecm); reference only. [REF L086 Table 1 p. 103; docs/source/components/sections/verified_source_values.py.md]"""
    if float(fcm_mpa) <= 0.0:
        raise ValueError("fcm must be positive")
    return pacheco2019_alpha(aggregate) * value("pacheco2019.Ecm.draft2017.coeff") * float(fcm_mpa) ** value("pacheco2019.Ecm.draft2017.exp")


def pacheco2019_mean_theta_E(aggregate: str, code: str = "mc2010_draft2017", cylinder_mm: int = 150) -> float:
    """Table 2 average theta_E (Ec,actual = theta_E Ec,code) for LS, QZ, BS, GR or RA; code is ec2008, mc2010_draft2017 or aci. For 100 mm cylinders the printed ratio multiplies it (LS, GR, RA only). [REF L086 Table 2 p. 109; docs/source/components/sections/verified_source_values.py.md]"""
    if aggregate not in _PACHECO_TABLE_AGG or code not in _PACHECO_CODES:
        raise ValueError("aggregate must be LS, QZ, BS, GR or RA and code one of " + str(_PACHECO_CODES))
    theta = value(f"pacheco2019.table2.theta_E.{aggregate}.{code}")
    if int(cylinder_mm) == 150:
        return theta
    if int(cylinder_mm) != 100:
        raise ValueError("cylinder_mm must be 150 or 100")
    if aggregate not in ("LS", "GR", "RA"):
        raise ValueError("the 100/150 ratio is not developed for QZ and BS")
    return theta * value(f"pacheco2019.table2.ratio_100_150.{aggregate}")


def pacheco2019_design_theta(average_theta: float, cov: float, beta: float | None = None, alpha_r: float | None = None) -> float:
    """Eq. 10: theta_d = average - alpha_R beta CoV average, with the printed beta 1.5 and alpha_R 0.8 unless given. [REF L086 Eq. 10 p. 110; docs/source/components/sections/verified_source_values.py.md]"""
    b = value("pacheco2019.sls.beta") if beta is None else float(beta)
    a = value("pacheco2019.sls.alpha_R_form") if alpha_r is None else float(alpha_r)
    if average_theta <= 0.0 or cov < 0.0 or b < 0.0 or a < 0.0:
        raise ValueError("average_theta must be positive; cov, beta and alpha_r non-negative")
    return float(average_theta) * (1.0 - a * b * float(cov))


# ------------------------------------------------------------------ Ruiz et al. 2023 (L087): Sargin curve of the prEN 1992-1-1:2022 draft, reference only
def ruiz2023_sargin_k(fck_mpa: float, ecm_mpa: float | None = None) -> float:
    """Eq. 4: k = 1.05 eps_c1 Ecm / fcm (dimensionless). eps_c1 and fcm follow EN 1992-1-1:2023 (en2023_eps_c1, fck + 8); Ecm defaults to en2023_ecm (kE 9500) because the paper gives no Ecm formula. Reference only. [REF L087 Ruiz et al. 2023 doi:10.33586/hya.2022.3092 Eq. 4 p. 189; docs/source/components/sections/verified_source_values.py.md]"""
    ecm = en2023_ecm(fck_mpa) if ecm_mpa is None else float(ecm_mpa)
    if ecm <= 0.0:
        raise ValueError("ecm_mpa must be positive")
    return value("ruiz2023.plain.sargin_k_coeff") * en2023_eps_c1(fck_mpa) * ecm / en2023_fcm(fck_mpa)


def ruiz2023_sargin_stress_ratio(eta: float, k: float) -> float:
    """Eq. 3: sigma_c / fcm = (k eta - eta^2) / (1 + (k - 2) eta), eta = eps_c / eps_c1 >= 0. The ratio is 1 at eta = 1 and 0 at eta = k whatever k. Reference only. [REF L087 Eq. 3 p. 189; docs/source/components/sections/verified_source_values.py.md]"""
    if eta < 0.0 or k <= 0.0:
        raise ValueError("eta must be non-negative and k positive")
    d = 1.0 + (k - 2.0) * eta
    if d <= 0.0:
        raise ValueError("denominator 1 + (k - 2) eta must be positive")
    return (k * eta - eta * eta) / d


def ruiz2023_sfrc_eps_c1(fcm_mpa: float, fr1k_mpa: float) -> float:
    """Eq. 1 of Annex L (steel-fibre concrete): eps_c1 = 0.7 fcm^(1/3) (1 + 0.03 fR,1k) per mille, returned as a strain (not per mille). REFERENCE_ONLY, plain concrete is used by the model. [REF L087 Eq. 1 p. 188; docs/source/components/sections/verified_source_values.py.md]"""
    if fcm_mpa <= 0.0 or fr1k_mpa < 0.0:
        raise ValueError("fcm must be positive and fR,1k non-negative")
    return value("ruiz2023.plain.eps_c1_coeff") * float(fcm_mpa) ** (1.0 / 3.0) * (1.0 + value("ruiz2023.sfrc.eps_c1_fR1k_coeff") * float(fr1k_mpa)) / 1000.0


def ruiz2023_sfrc_k_descending(fr1k_mpa: float) -> float:
    """Eq. 2 of Annex L: k = 1 + 20 / sqrt(82 - 2.2 fR,1k) for the descending branch (eps_cu1 = k eps_c1). REFERENCE_ONLY. [REF L087 Eq. 2 p. 188; docs/source/components/sections/verified_source_values.py.md]"""
    r = value("ruiz2023.sfrc.k_radicand_const") - value("ruiz2023.sfrc.k_radicand_slope") * float(fr1k_mpa)
    if fr1k_mpa < 0.0 or r <= 0.0:
        raise ValueError("fR,1k must be non-negative and below 82 / 2.2 MPa")
    return 1.0 + value("ruiz2023.sfrc.k_numerator") / math.sqrt(r)


def ruiz2023_sfrc_fcm_for_class(fr1k_mpa: float, fr3k_mpa: float) -> float:
    """Eq. 21: fcm = (-1.77 + 1.807 fR,1k + 9.12 fR,3k / fR,1k) / (0.1839 + 0.02203 fR,1k), MPa; hooked-end fibres only. REFERENCE_ONLY. [REF L087 Eq. 21 p. 192; docs/source/components/sections/verified_source_values.py.md]"""
    if fr1k_mpa <= 0.0 or fr3k_mpa < 0.0:
        raise ValueError("fR,1k must be positive and fR,3k non-negative")
    num = value("ruiz2023.sfrc.eq20_const") + value("ruiz2023.sfrc.eq20_fR1k_coeff") * fr1k_mpa + value("ruiz2023.sfrc.eq20_ratio_coeff") * fr3k_mpa / fr1k_mpa
    return num / (value("ruiz2023.sfrc.sigR_over_fcm_const") + value("ruiz2023.sfrc.sigR_over_fcm_slope") * fr1k_mpa)


# ------------------------------------------------------------------ model-ready sets
def carreno_steel02(bar: str = "A615") -> dict:
    """Steel02 parameter set of Carreno Table 12 in project units (MPa, dimensionless). bar is 'A615' or 'A706'. [REF docs/source/components/sections/verified_source_values.py.md]"""
    if bar not in ("A615", "A706"):
        raise ValueError("bar must be 'A615' or 'A706'")
    d = {"E_MPa": value("carreno.E"), "Fy_MPa": value(f"carreno.fy_{bar}"), "b": value(f"carreno.b_{bar}")}
    d.update({k: value(f"carreno.{k}") for k in ("R0", "cR1", "cR2", "a1", "a2", "a3", "a4")})
    return d


def peer_b3_wall_cards() -> dict:
    """PEER 2015/12 Appendix B.3 specimen cards in MPa: web concrete, confined concrete, steel (web/X and boundary), FSAM, element.
    SteelMPF cR1 = A1/R0 (see research_building_materials._steelmpf_transition); cR2 is the printed A2. [REF docs/source/components/sections/verified_source_values.py.md]"""
    c = lambda k: value(f"peer_b3.concrete.{k}")
    s = lambda k: value(f"peer_b3.steel.{k}")
    web = dict(fpcc=-c("fpc"), epcc=c("ec0"), Ec=c("Ec"), rc=c("ru"), xcrn=c("xcrnu"), ft=c("ft"), et=c("et"), rt=c("rt"), xcrp=c("xcrp"))
    conf = dict(fpcc=-c("fpcc"), epcc=c("ec0c"), Ec=c("Ecc"), rc=c("rc"), xcrn=c("xcrnc"), ft=c("ft"), et=c("et"), rt=c("rt"), xcrp=c("xcrp"))

    def steel(fy, b):
        return dict(fyp=fy, fyn=fy, E0=s("Es"), bp=b, bn=b, R0=s("R0"), cR1=s("A1") / s("R0"), cR2=s("A2"), a1=0.0, a2=1.0, a3=0.0, a4=1.0)
    return {"web_concrete": web, "confined_concrete": conf, "steel_web": steel(s("fyX"), s("byw")), "steel_boundary": steel(s("fyYb"), s("byb")),
            "fsam": {"nu": value("peer_b3.fsam.nu"), "alpha": value("peer_b3.fsam.alfadow")},
            "rho": {k: value(f"peer_b3.rho.{k}") for k in ("rouXw", "rouXb", "rouYw", "rouYb")}, "CoR": value("peer_b3.element.c")}


def kolozvari2019_ft_mpa(fc_mpa: float) -> float:
    """Wall concrete tensile strength used with the calibrated SFI-MVLEM walls: 0.31 sqrt(f'c) in MPa (L094 Section 5.2.2). [REF docs/source/components/sections/verified_source_values.py.md]"""
    return value("kolozvari2019.concrete.ft_coeff") * float(fc_mpa) ** 0.5


def scott1982_K(fc_mpa: float, rho_s: float, fyh_mpa: float) -> float:
    """Strength enhancement K = 1 + rho_s f_yh / f'c of the modified Kent-Park curve (L074 eq. 3). [REF docs/source/components/sections/verified_source_values.py.md]"""
    return 1.0 + rho_s * fyh_mpa / fc_mpa


def scott1982_Z(fc_mpa: float, rho_s: float, h_core_mm: float, s_mm: float, K: float) -> float:
    """Softening slope Zm of the modified Kent-Park curve (L074 eq. 4), f'c in MPa. [REF docs/source/components/sections/verified_source_values.py.md]"""
    return value("scott1982.Z_coeff") / ((3.0 + 0.29 * fc_mpa) / (145.0 * fc_mpa - 1000.0)
                                         + value("scott1982.Z_hoop_coeff") * rho_s * (h_core_mm / s_mm) ** 0.5
                                         - value("scott1982.peak_strain_coeff") * K)


def saatcioglu1992_fcc(fco_mpa: float, fle_mpa: float) -> float:
    """f'cc = f'co + k1 f_le with k1 = 6.7 f_le^-0.17 (L075 eqs. 4-5). [REF docs/source/components/sections/verified_source_values.py.md]"""
    return fco_mpa + value("saatcioglu1992.k1_coeff") * fle_mpa ** value("saatcioglu1992.k1_exponent") * fle_mpa


def popovics1973_n(fc_mpa: float) -> float:
    """Curve exponent n = 0.4e-3 f0 + 1 with f0 converted from MPa to psi (L065 eq. 3). [REF docs/source/components/sections/verified_source_values.py.md]"""
    return value("popovics1973.n_slope_per_psi") * fc_mpa * 145.0377377 + 1.0


def popovics1973_eps0(fc_mpa: float) -> float:
    """Peak strain eps0 = 2.7e-4 f0^(1/4), f0 in psi (L065 eq. 6). [REF docs/source/components/sections/verified_source_values.py.md]"""
    return value("popovics1973.eps0_coeff_psi") * (fc_mpa * 145.0377377) ** 0.25


def karthik2011_eps_co(fc_mpa: float) -> float:
    """Unconfined peak strain 0.0015 + f'c/70000, f'c in MPa (L061 Table 1). [REF docs/source/components/sections/verified_source_values.py.md]"""
    return value("karthik2011.eps_co_base") + fc_mpa / value("karthik2011.eps_co_fc_divisor")


def karthik2011_ft_mpa(fc_mpa: float) -> float:
    """Tensile strength 0.625 sqrt(f'c) in MPa (L061 Table 1). [REF docs/source/components/sections/verified_source_values.py.md]"""
    return value("karthik2011.ft_coeff") * fc_mpa ** 0.5


def chen_moehle2024_effective_width(c1: float, l1: float) -> float:
    """Slab effective beam width be = 2 c1 + l1/3, same length unit in and out (L095 eq. 2). [REF docs/source/components/sections/verified_source_values.py.md]"""
    return value("chen_moehle2024.be_c1_coeff") * c1 + value("chen_moehle2024.be_span_fraction") * l1


def tbi_expected_rebar_yield_mpa(spec: str) -> float:
    """TBI Table 4-2 expected yield strength, MPa. spec: A615_Gr60, A615_Gr75, A706_Gr60, A706_Gr80. No Fe500 row exists. [REF docs/source/components/sections/verified_source_values.py.md]"""
    return value(f"tbi.rebar.fye.{spec}")


def tbi_expected_concrete_mpa(fc_mpa: float) -> float:
    """f'ce = 1.3 f'c (TBI Table 4-2). Sensitivity only: the building model does not apply it by default. [REF docs/source/components/sections/verified_source_values.py.md]"""
    return value("tbi.concrete.fce_factor") * float(fc_mpa)


def tbi_effective_stiffness(component: str, mode: str, level: str = "nonlinear") -> float:
    """Table 4-3 factor on EcAg (axial, shear) or EcIg (flexural). component wall|basement_wall|beam|column; level service|nonlinear. [REF docs/source/components/sections/verified_source_values.py.md]"""
    return value(f"tbi.stiff.{component}.{level}.{mode}")


# 2026-12-05 Markdown intake (origin/main): source-specific comparison data, never building defaults.
# Merge 2026-12-06: the intake keys that duplicated a full-read branch key of the same paper were removed; the branch key is canonical
# (map in engineering/agent_edits/20261206_MERGE_origin_main_reconciliation.md). Only values not otherwise registered remain here.
# [REF L011 L015 L016 L025 L072]
_add("lin2023_friction.surfaces", 2, "1", "L025", "Sec. 2.2 (PDF p. 8)", "REFERENCE_ONLY: number of active friction surfaces in yield-force relation")
_add("lin2023_friction.normal_low", 5, "kN", "L025", "Abstract (PDF p. 1)", "REFERENCE_ONLY: nominal normal force in shaking-table study")
_add("lin2023_friction.normal_mid", 10, "kN", "L025", "Abstract (PDF p. 1)", "REFERENCE_ONLY: nominal normal force in shaking-table study")
_add("lin2023_friction.normal_high", 20, "kN", "L025", "Abstract (PDF p. 1)", "REFERENCE_ONLY: nominal normal force in shaking-table study")
_add("lin2023.discrepancy.specimen_height_abstract", 9, "m", "L025", "Abstract and Sec. 1 (PDF p. 1) vs Sec. 2.1, p. 1597", "DOCUMENTED_DISCREPANCY: the abstract/introduction call the specimen 9-m-tall; Sec. 2.1 prints 8650 mm (lin2023.spec.height). Rounded nominal height, kept beside the section value (merge 2026-12-06, was lin2023_friction.specimen_height)")

# [REF L024 Zhou and Li 2013] all intake keys duplicated zhou2013.* branch keys (removed at merge 2026-12-06).

# [REF L062 L063 L064 L069 L077 L079 L104] Fourth intake (origin/main): every key duplicated a full-read branch key or was re-registered under the
# branch prefix of the same paper at the 2026-12-06 merge (heo2008.model.simulations_per_record).


# [REF L104 Amendment 2, Cl. 5.3.1] L104 is the same IS 13920:2016 (+Amd 1, 2) edition as L078 (different file bytes). At the 2026-12-06 merge its
# clause values were reconciled onto the L078 keys and the three permitted grades re-registered as is13920_2016.amd2.cl5_3_1.grade_* (L078 PDF p. 31).


# [REF L108 Rodrigues et al. 2016; L109 Salawdeh and Goggins 2013; L110 Massone et al. 2019;
# L111 Shegay et al. 2018; L113 Marder et al. 2018].
for _prefix, _source, _locator, _values in (
    ("rodrigues2016.pc01_n19", "L108", "Fig. 1, p. 04015085-2", (
        ("width", 300, "mm"), ("depth", 500, "mm"), ("actuator_height", 1500, "mm"),
        ("longitudinal_count", 14, "1"), ("long_face_bars_including_corners", 5, "1"),
        ("short_face_bars_including_corners", 4, "1"), ("longitudinal_diameter", 12, "mm"),
        ("hoop_diameter", 6, "mm"), ("lower_hoop_spacing", 150, "mm"),
        ("upper_hoop_spacing", 75, "mm"), ("lower_detail_height", 1200, "mm"),
    )),
    ("rodrigues2016.pc01_n19", "L108", "Table 1, PC01-N19, p. 04015085-2", (
        ("fcm", 27.92, "MPa"), ("fy", 575.6, "MPa"), ("fu", 682.8, "MPa"),
        ("Es", 195980, "MPa"), ("ultimate_steel_strain", 0.2204, "1"),
    )),
    ("rodrigues2016.pc01_n19", "L108", "Fig. 5, PC01-N19, p. 04015085-4", (
        ("axial_mean", 300, "kN"), ("axial_half_range", 150, "kN"),
    )),
    ("rodrigues2016.pc01_n19", "L108", "Table 2, PC01-N19, p. 04015085-7", (
        ("peak_force_positive", 167.6, "kN"), ("peak_force_negative", -122.4, "kN"),
    )),
    ("salawdeh2013.g2", "L109", "Table 1, G2, p. 334", (
        ("width", 40, "mm"), ("depth", 40, "mm"), ("thickness", 2.5, "mm"),
        ("length", 1100, "mm"), ("fy", 285, "MPa"), ("normalized_slenderness", 0.40, "1"),
        ("camber_over_length", 0.10, "%"), ("test_cycles_to_fracture", 15, "1"),
        ("model_cycles_to_fracture", 14, "1"),
    )),
    ("salawdeh2013.g2", "L109", "Sec. 3, pp. 335–336 and Fig. 4, p. 336", (
        ("unstiffened_elements", 2, "1"), ("lobatto_points_each_unstiffened_element", 10, "1"),
        ("fibers_through_wall", 3, "1"), ("min_section_fibers", 180, "1"),
    )),
    ("salawdeh2013.g2", "L109", "Sec. 4, p. 340", (
        ("fatigue_E0", 0.19, "1"), ("fatigue_m", -0.50, "1"),
    )),
    ("massone2019.mr2", "L110", "Sec. 2.1 pp. 319–320 and Fig. 2, MR2, p. 320", (
        ("width", 900, "mm"), ("thickness", 150, "mm"), ("clear_height", 2650, "mm"),
        ("opening_width", 270, "mm"), ("opening_height", 300, "mm"),
        ("end_bars_each", 4, "1"), ("end_bar_diameter", 16, "mm"),
        ("jamb_bars_each", 2, "1"), ("jamb_bar_diameter", 10, "mm"),
        ("above_opening_vertical_web_bars", 4, "1"), ("web_bar_diameter", 8, "mm"),
        ("standard_web_horizontal_spacing", 200, "mm"), ("end_stirrup_diameter", 6, "mm"),
        ("lower_end_stirrup_spacing", 70, "mm"),
    )),
    ("massone2019.mr2", "L110", "Sec. 2.2 p. 319 and Table 1, p. 320", (
        ("fc", 39.6, "MPa"), ("end_fy", 495, "MPa"), ("end_fu", 688, "MPa"),
        ("jamb_fy", 490, "MPa"), ("jamb_fu", 698, "MPa"),
        ("web_fy", 507, "MPa"), ("web_fu", 690, "MPa"),
        ("stirrup_fy", 415, "MPa"), ("stirrup_fu", 480, "MPa"),
    )),
    ("massone2019.mr2", "L110", "Sec. 2.5, p. 321; Fig. 4, p. 322", (
        ("nominal_axial_ratio", 0.07, "1"), ("actuator_height", 2800, "mm"),
    )),
    ("massone2019.mr2", "L110", "Fig. 15(b,f), MR2 SAFE zones, p. 328", (
        ("safe_opening_web_rho_horizontal", 0.43, "%"), ("safe_opening_web_rho_vertical", 0, "%"),
        ("safe_lower_end_rho_horizontal", 0.84, "%"), ("safe_lower_end_rho_vertical", 3.97, "%"),
        ("safe_above_opening_web_rho_horizontal", 0.34, "%"), ("safe_above_opening_web_rho_vertical", 0.21, "%"),
        ("safe_upper_end_rho_horizontal", 0.72, "%"), ("safe_upper_end_rho_vertical", 3.97, "%"),
        ("safe_top_web_rho_horizontal", 0.68, "%"), ("safe_top_web_rho_vertical", 0.42, "%"),
        ("safe_jamb_rho_horizontal", 0.34, "%"), ("safe_jamb_rho_vertical", 0.78, "%"),
    )),
    ("massone2019.mr2", "L110", "Table 2, MR2, tests column, p. 329", (
        ("measured_maximum_drift", 2.6, "%"),
    )),
    ("shegay2018.c10", "L111", "Test Wall Design, Fig. 2, p. 04018124-3; Fig. 4(a), p. 04018124-4", (
        ("width", 2250, "mm"), ("thickness", 200, "mm"), ("clear_height", 3500, "mm"),
        ("end_bar_diameter", 16, "mm"), ("end_bar_spacing", 80, "mm"),
        ("end_bars_per_curtain_each_end", 5, "1"), ("curtains", 2, "1"),
        ("end_bar_center_offset", 45, "mm"), ("web_bar_diameter", 10, "mm"),
        ("web_vertical_bars_per_curtain", 10, "1"), ("web_vertical_spacing", 140, "mm"),
        ("web_horizontal_spacing", 130, "mm"), ("boundary_hoop_diameter", 6, "mm"),
        ("boundary_hoop_spacing", 65, "mm"), ("top_to_base_moment_ratio", 0.57, "1"),
    )),
    ("shegay2018.c10", "L111", "Tables 2–3, C10, p. 04018124-3", (
        ("target_axial_ratio", 0.10, "1"), ("rho_long_end", 0.027, "1"),
        ("rho_long_web", 0.0052, "1"),
    )),
    ("shegay2018.c10", "L111", "Table 5, C10 and coupon rows, p. 04018124-5", (
        ("fc", 32.7, "MPa"), ("concrete_peak_strain", -0.0026, "1"),
        ("hoop_fy", 393, "MPa"), ("hoop_fu", 534, "MPa"),
        ("web_fy", 507, "MPa"), ("web_fu", 653, "MPa"),
        ("end_fy", 543, "MPa"), ("end_fu", 677, "MPa"),
    )),
    ("shegay2018.c10", "L111", "Table 7, C10, p. 04018124-10", (
        ("measured_axial_ratio", 0.09, "1"), ("mean_peak_base_moment", 4622, "kN*m"),
        ("drift_at_twenty_percent_strength_loss", 3.1, "%"),
    )),
    ("marder2018.cyc", "L113", "DesignSafe manuscript Fig. 1, PDF p. 5", (
        ("width", 320, "mm"), ("depth", 720, "mm"), ("projecting_length", 2750, "mm"),
        ("clear_cover", 25, "mm"), ("bars_top", 4, "1"), ("bars_bottom", 4, "1"),
        ("longitudinal_diameter", 20, "mm"), ("stirrup_diameter", 10, "mm"),
        ("hinge_stirrup_legs", 4, "1"), ("hinge_stirrup_spacing", 120, "mm"),
        ("hinge_detail_length", 1440, "mm"), ("outer_stirrup_legs", 2, "1"),
        ("outer_stirrup_spacing", 145, "mm"),
    )),
    ("marder2018.cyc", "L113", "DesignSafe manuscript Fig. 2, PDF p. 6", (
        ("actuator_height", 2580, "mm"),
    )),
    ("marder2018.cyc", "L113", "DesignSafe manuscript Fig. 5 text, PDF p. 10, and Table 2, PDF p. 11, CYC", (
        ("fc", 40.9, "MPa"), ("concrete_peak_strain_magnitude", 0.0014, "1"),
        ("concrete_secant_at_0p4fc", 39500, "MPa"),
    )),
    ("marder2018.cyc", "L113", "DesignSafe manuscript Table 3, PDF p. 12, batch including CYC", (
        ("longitudinal_fy", 301, "MPa"), ("longitudinal_fu", 444, "MPa"),
        ("longitudinal_strain_at_hardening", 0.023, "1"),
        ("longitudinal_strain_at_ultimate", 0.207, "1"),
        ("stirrup_fu", 670, "MPa"), ("stirrup_strain_at_ultimate", 0.113, "1"),
    )),
    ("marder2018.cyc", "L113", "DesignSafe manuscript loading protocols, PDF pp. 13–14", (
        ("protocol_reference_yield_displacement", 7.0, "mm"),
        ("protocol_cycles_at_each_level", 2, "1"),
    )),
):
    for _name, _printed, _units in _values:
        _add(f"{_prefix}.{_name}", _printed, _units, _source, _locator,
             "REFERENCE_ONLY: " + _name.replace("_", " "))


def _main():  # python -m components.sections.verified_source_values
    for k in keys():
        v = _TABLE[k]
        print(f"{k:42s} {v.value:>14.6g} {v.unit:6s} (printed {v.printed_value:g} {v.printed_unit}) {v.source} {v.locator}")


# L189: Lee's Pinching4 specimen transfer for the isolated Case 3 bay check.
for _i, (_slip, _force) in enumerate(((2.3, 539), (22.9, 615), (160.0, 646), (228.6, 185)), 1):
    _add(f'lee2022.hinge_stroke_{_i}', _slip, 'mm', 'L189', 'p. 62, Table 2-19, Floor 17', 'Printed hinge deformation for the separate research specimen')
    _add(f'lee2022.hinge_force_{_i}', _force, 'kN', 'L189', 'p. 62, Table 2-19, Floor 17', 'Printed hinge shear for the separate research specimen')
for _name, _printed in (('rDisp', 0.05), ('rForce', 0.55), ('uForce', 0.01),
                        ('gK1', 0.5), ('gK2', 0.45), ('gK3', 0.4), ('gK4', 0.35), ('gKLim', 1.0)):
    _add(f'lee2022.{_name}', _printed, '1', 'L189', 'p. 59, Table 2-17', 'Printed positive-side Pinching4 parameter')
_add('lee2022.flexure_coefficient', 0.07, '1', 'L189', 'p. 57, Section 2.6', 'Coefficient multiplying clear span/depth for effective bending stiffness')

# L304: pinching of diagonally reinforced coupling beams. The force on unloading, as a share of the monotonic strength.
for _name, _printed in (("CB-2A", -0.1), ("P07", -0.15), ("DCB-1", -0.25), ("CB24F", 0.05), ("SD-3.5", -0.1), ("CB30-DB", 0.3)):
    _add(f"koh2017.{_name}.uForce", _printed, "1", "L304", "p. 308, Table 2", "Calibrated Pinching4 uForce of the test, with rDisp = rForce = 1.0")
# L305: the same midspan hinge as in this project, calibrated on longer beams. Kept for comparison.
for _name, _printed in (("CB24F", 0.70), ("CB24F-PT", 0.55), ("FB33", 0.35)):
    _add(f"tauberg2019.{_name}.rForce", _printed, "1", "L305", "p. 60, Fig. 3.8", "REFERENCE_ONLY: Pinching4 rForceP with rDispP 0.05 and uForceP 0.01")

if __name__ == "__main__":
    _main()
