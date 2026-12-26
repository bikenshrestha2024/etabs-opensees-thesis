"""Nonlinear component parameter register: fiber sections (rebar), shear wall, FVD, BRB, steel brace.

[REF L006 Kolozvari et al. 2015 PEER 2015/12; L007 Kolozvari Lopez Massone 2023; L010 Korkmaz & Kircil 2026;
L012 Guerrero Bobadilla et al. 2025; L046 PEER TBI 2017; L053 Uriz & Mahin 2008 PEER 2008/08;
L054 Aguaguina et al. 2019; L059 Karzad et al. 2022; L089 Uriz Filippou Mahin 2008; L090 Karamanci & Lignos 2014]

Companion of tools/build_concrete_parameter_register.py (concrete rows C01-C16). Writes
LITERATURE/Components/NONLINEAR_COMPONENT_PARAMETER_REGISTER.{csv,md}. Code-held values (Value_in_code) are READ
from the live Material_Catalog cards and modules, so the register cannot drift from them. Source, status and
limit text is authored here. Status words describe the evidence for a number; nothing is EXPERIMENT_VALIDATED
or CODE_ACCEPTED.

Usage: python tools/build_component_parameter_register.py [--check]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.nonlinear_time_history import research_building_materials as rbm  # noqa: E402
from components.nonlinear_time_history.steel02_carreno_reference import COMMON as CARRENO  # noqa: E402
from components.sections import concrete_grade as cg  # noqa: E402

OUT_DIR = ROOT / "LITERATURE" / "Components"
OUT_CSV = OUT_DIR / "NONLINEAR_COMPONENT_PARAMETER_REGISTER.csv"
OUT_MD = OUT_DIR / "NONLINEAR_COMPONENT_PARAMETER_REGISTER.md"
FIELDS = ["ID", "Component", "Parameter", "Where_in_code", "Value_in_code", "Basis_class", "Sources",
          "What_was_read", "Status", "Limitation_or_action"]

# Steel02 cyclic overstrength of a BRB-like core: peak stress / fy after three symmetric cycles to 2 percent strain,
# computed with OpenSeesPy 3.x testUniaxialMaterial on 2026-12-02. tests/test_component_parameter_register.py
# recomputes these when OpenSeesPy is installed.
BRB_OVERSTRENGTH_2PCT = {"repo_card": (1.1027, 1.0873), "guerrero_table5": (1.6240, 1.6219)}

BASIS_CLASSES = (
    "LITERATURE_PARAMETER_SET", "LITERATURE_FORM_ONLY", "PUBLISHED_SPECIMEN_INPUT",
    "OPENSEES_DOCUMENTATION_DEFAULT", "NOMINAL_DESIGN_VALUE", "MODELLING_ASSUMPTION", "UNSUPPORTED_BY_LITERATURE",
)


def _card(name: str) -> dict:
    return json.loads((ROOT / "Material_Catalog" / name).read_text(encoding="utf-8-sig"))


def _fmt(d: dict, keys=None) -> str:
    keys = keys or list(d)
    return ", ".join(f"{k} {d[k]:g}" if isinstance(d[k], (int, float)) else f"{k} {d[k]}" for k in keys)


def rows() -> list[dict]:
    s02 = _card("M30_Fe500_Steel02.json")["parameters"]
    brb = _card("M30_Fe500_BRB.json")["parameters"]
    fvd = _card("M30_Fe500_FVD.json")["parameters"]
    wall = _card("PEER_Web_ESFI_Patch.json")
    wc, ws, fsam = wall["wall_concrete"], wall["wall_steel"], wall["fsam"]
    wp = wall["parameters"]
    brace = rbm.brace_steel_parameters()
    mpf = rbm._steelmpf_transition("OPENSEES_DOCUMENTED")
    g30 = cg.grade_properties("M30")
    cd_m = fvd["Cd"]
    cd_mm = cd_m / 1000 ** fvd["alpha"]
    r = []

    def add(i, comp, par, where, val, basis, src, read, status, limit=""):
        assert basis in BASIS_CLASSES, basis
        r.append(dict(ID=i, Component=comp, Parameter=par, Where_in_code=where, Value_in_code=val, Basis_class=basis,
                      Sources=src, What_was_read=read, Status=status, Limitation_or_action=limit))

    # ---------------------------------------------------------------- fiber sections: reinforcing steel
    F = "Fiber sections"
    add("F01", F, "Rebar yield strength Fy (Steel02)", "Material_Catalog/M30_Fe500_Steel02.json; frame sections",
        f"Fy {s02['Fy_MPa']:g} MPa (nominal Fe500)", "NOMINAL_DESIGN_VALUE", "L077 IS 1786:2008 (secondary); L046 PEER TBI 2017 Table 4-2",
        "Nominal grade value only. No coupon data, no expected-strength factor applied. TBI Table 4-2 (read in full text) lists expected rebar yield of 70 ksi for A615 Grade 60 and 69 ksi for A706 Grade 60 (483 and 476 MPa; ratios 1.17 and 1.15 to the nominal 60 ksi, computed here), and L091 recommends fy 480 (A615) and 476 (A706) MPa for analysis. TBI has no row for Fe500, so no factor is adopted for this steel.",
        "NOMINAL_NOT_EXPECTED_STRENGTH",
        "Quantify an expected-strength case (as C03 does for concrete); the ratio for Fe500 bars needs Nepalese or Indian coupon data, since the TBI ratios are for US bars.")
    add("F02", F, "Rebar elastic modulus Es", "Steel02 card", f"E {s02['E_MPa']:g} MPa", "MODELLING_ASSUMPTION", "L091 Carreno 2020 Table 12 (E 202000 MPa, US Grade 60 bars)",
        "Conventional 200 GPa (TBI Section 4.6 also uses Es = 29,000 ksi = 200 GPa for steel). L091 Table 12, read in full, gives 202 GPa for unmachined Grade 60 bars; that is a US bar and differs by 1 percent.", "ASSUMPTION_WITHIN_1_PERCENT_OF_L091",
        "Cite the code clause (IS 456 or IS 1786) once read; the difference is not significant for the frame response.")
    add("F03", F, "Post-yield hardening ratio b", "Steel02 card", f"b {s02['b']:g}", "MODELLING_ASSUMPTION",
        "L006 PEER 2015/12 App. B.3 (b 0.02 specimen steel); L012 Guerrero 2025 Table 5 (b 0.02, BRB); L053 PEER 2008/08 (b 0.003, HSS brace)",
        "Other repo sources use 0.02 (specimen rebar and BRB frame study) and 0.003 (HSS pipe brace). The 0.01 here lies between them and matches none.",
        "ASSUMPTION_BRACKETED_BY_LITERATURE", "Run b = 0.005 / 0.01 / 0.02 sensitivity; replace with an Fe500 coupon fit if tests exist.")
    add("F04", F, "Steel02 transition R0, cR1, cR2", "Steel02 card; research_building_materials",
        _fmt(s02, ["R0", "cR1", "cR2"]), "OPENSEES_DOCUMENTATION_DEFAULT",
        "L091 Carreno 2020 Table 12 (" + _fmt(CARRENO, ["R0", "cR1", "cR2"]) + "); L053 (same constants as the repo in the PEER 2008/08 example); L012 Table 5 (R0 25, cR1 0.925, cR2 0.15)",
        "Repo values are the original Menegotto-Pinto (1973) constants, as printed in PEER 2015/12 (R0 20, a1 18.5, a2 0.15; cR1 = 18.5/20 = 0.925) and the OpenSees documentation. L091 Table 12 (read in the paper itself, matches steel02_carreno_reference.py) gives calibrated values for unmachined US Grade 60 bars: cR1 0.9 and cR2 0.08 against repo 0.925 and 0.15.",
        "DEFAULT_NOT_CALIBRATED_L091_TABLE_VERIFIED", "Run the L091 set as a labelled sensitivity (steel02_carreno_reference.build_carreno_study); SteelMPF cR2 (0.0015) is a different form and is not interchangeable with Steel02 cR2.")
    add("F05", F, "Steel02 isotropic hardening a1-a4", "Steel02 card", _fmt(s02, ["a1", "a2", "a3", "a4"]),
        "MODELLING_ASSUMPTION", "L091 Table 12 (" + _fmt(CARRENO, ["a1", "a2", "a3", "a4"]) + "); L012 Table 5 (a1 = a3 = 0.05, BRB core)",
        "Disabled in the repo rebar. L091 Table 12 (verified in the paper) gives a1 0.039 and a3 0.029 for Grade 60 bars, so isotropic hardening is part of the calibrated rebar set. The repo card therefore omits a calibrated effect.",
        "DISABLED_LITERATURE_ENABLES", "Include the L091 a1 to a4 in the sensitivity set above; effect is greatest in long cyclic histories.")
    add("F06", F, "Rebar bond slip, buckling, fracture", "not modelled", "none", "UNSUPPORTED_BY_LITERATURE",
        "L090 Karamanci 2014 (steel brace fatigue, not rebar)",
        "The Steel02 card states it excludes fracture, buckling and bond slip. No rebar low-cycle fatigue law is wired in.", "NOT_MODELLED",
        "State in the thesis that fiber results end at first rebar rupture or buckling, which the model cannot predict.")
    add("F07", F, "Fiber section effective flexural stiffness", "docs/validation/20261202_FIBER_EFFECTIVE_STIFFNESS_VS_TBI.md",
        "first-yield EI/(Ec Ig): columns 0.22 to 0.36 at building axial loads, beams 0.11 to 0.14", "LITERATURE_FORM_ONLY",
        "L046 PEER TBI 2017 Table 4-3 (columns 0.7, beams 0.3 for MCER)", "Own section calculation compared with the TBI design table; different bases.",
        "SECTION_CALCULATION_NOT_VALIDATION", "Low ratios are a prompt to check cracking, reinforcement ratio and the Concrete01 law, not proof of error. No concrete tension in the fibers.")
    add("F08", F, "Concrete (cover and confined core), grade-driven parameters", "components/sections/concrete_grade.py; register C01-C16",
        f"M30: f'c {g30['fc_cylinder_mpa']:g} MPa, Ec {g30['Ec_mpa']:.0f} MPa, eps_c0 {g30['eps_c0']:g}", "LITERATURE_PARAMETER_SET",
        "L031 Mander 1988; L066 fib MC2010; L068 EN 1992-1-1; L079; L084; L085; L086; L087; L088 and the rest of C01-C16",
        "See LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md for each concrete value, its source and its limit.",
        "SEE_CONCRETE_REGISTER", "Concrete values are not repeated here; this row only links the two registers.")

    # ---------------------------------------------------------------- shear wall
    W = "Shear wall"
    add("W01", W, "Wall element formulation", "components/nonlinear_time_history/research_building_materials.py; wall_adapters",
        f"{wall['wall_formulation']}, patch {wp['width_m']:g} x {wp['height_m']:g} x {wp['thickness_m']:g} m, {wp['fibers']} fibers (verification card)",
        "LITERATURE_PARAMETER_SET", "L047 Kolozvari 2021 (3D SFI-MVLEM); L007 Kolozvari Lopez Massone 2023 (E-SFI); L043 Kolozvari 2018; L006 PEER 2015/12; L036 Lopez & Massone 2022",
        "Formulation papers describe the element; the building mapping of walls to elements is a project decision. L094 (read in full) states the baseline zero-horizontal-stress assumption holds for cantilever walls of aspect ratio above 1.0 and underpredicts squat walls; it discretises each wall with at least two boundary macro-fibres and the rest as web, and solves with Newton, tolerance 1e-5 on the displacement norm, switching to the initial stiffness after 100 iterations.", "FORMULATION_SOURCED_APPLICABILITY_LIMIT_READ",
        "Planar patch card is a numerical check, not the building core; no experiment of the L-shaped asymmetric core exists in the sources.")
    add("W02", W, "Wall web concrete ConcreteCM, default basis", "OPENSEES_RESEARCH_MATERIAL_BASIS=PUBLISHED_REFERENCE; Material_Catalog/PEER_Web_ESFI_Patch.json",
        _fmt(wc, ["fpcc", "epcc", "Ec", "rc", "xcrn", "ft", "et", "rt", "xcrp"]), "PUBLISHED_SPECIMEN_INPUT",
        "L006 PEER 2015/12 Appendix B.3 (specimen RW-A15-P10-S78, printed pp. 90-91)",
        "These are the test specimen's web concrete values (fpcc 55.8 MPa), not an M30 wall. The default basis therefore does not represent a Nepalese M30 wall. L094 reports a different concrete model for the same specimen family (Concrete02 after Yassin, with ft = 0.31 sqrt(f'c), et 0.00008 and tension post-peak slope 0.05 Ec) while the PEER listing and this repo use ConcreteCM; ft and et agree.",
        "SPECIMEN_VALUES_NOT_BUILDING", "Run with OPENSEES_CONCRETE_GRADE so fpcc, epcc, Ec, ft and et follow the grade; rc, xcrn, rt and xcrp stay specimen-fitted shape constants and have no M30 calibration.")
    add("W03", W, "Wall concrete grade override", "components/sections/concrete_grade.py apply_to_wall_concrete",
        f"M30 -> fpcc {-g30['fc_cylinder_mpa']:g}, epcc {g30['wall_concrete_updates']['epcc']:g}, Ec {g30['wall_concrete_updates']['Ec']:g} MPa, ft {g30['wall_concrete_updates']['ft']:g} MPa",
        "LITERATURE_PARAMETER_SET", "L066 / L084 (fctm 0.3 f'c^(2/3)); L087, L088 (consistency of fctm and Ec); L094 Section 5.2.2 (0.31 sqrt(f'c))",
        "Tensile strength form cross-checked against three independent sources (see C16). Conflict with the wall source: the PEER card ft 2.315 MPa equals 0.31 sqrt(f'c) at 55.78 MPa, the formula L094 Section 5.2.2 used for the calibrated walls, but the grade override applies 0.3 f'c^(2/3), which is " + f"{cg.grade_properties('M30')['fctm_mpa']:.2f} MPa at M30 against {0.31 * (cg.grade_properties('M30')['fc_cylinder_mpa'] ** 0.5):.2f} MPa from 0.31 sqrt(f'c) ({cg.grade_properties('M30')['fctm_mpa'] / (0.31 * cg.grade_properties('M30')['fc_cylinder_mpa'] ** 0.5):.2f} times).", "GRADE_DRIVEN_NOT_CALIBRATED_FT_FORMULA_DIFFERS_FROM_WALL_SOURCE",
        "The ConcreteCM tension and compression shape parameters were fitted to a 55.8 MPa specimen; applying them at 24 MPa is an extrapolation.")
    add("W04", W, "Wall web steel SteelMPF", "Material_Catalog/PEER_Web_SteelMPF.json; wall card",
        _fmt(ws, ["fyp", "E0", "bp", "R0", "cR1", "cR2"]), "PUBLISHED_SPECIMEN_INPUT",
        "L006 PEER 2015/12 Appendix B.3 (printed a1 18.5 converted to cR1 0.925); L094 Section 5.2.1", "Specimen web bar properties (fy 58.41 ksi = 402.7 MPa, E 29000 ksi, b 0.02, R0 20, a1 18.5, a2 0.0015 printed in Appendix B.3 and verified in the report), unlike the frame's Fe500 at 500 MPa. Source conflict: the 2019 paper (L094 Section 5.2.1) used a2 = 0.15 for every specimen except RW2 and TW2, which includes RW-A15-P10-S78, so it is not the 0.0015 that the PEER listing prints for that specimen; both are Menegotto-Pinto constants, 0.0015 after Orakcal and Wallace.",
        "SPECIMEN_VALUES_NOT_BUILDING", "Frame (Fe500) and wall (specimen 403 MPa) steel differ in the default basis: decide one project steel and override wall.* keys; M30_FE500_SENSITIVITY basis exists for that. Run cR2 0.0015 against 0.15 as a sensitivity.")
    add("W05", W, "Wall panel FSAM constants nu, alpha", "wall card fsam", _fmt(fsam), "LITERATURE_PARAMETER_SET",
        "L006 PEER 2015/12 Appendix B.3 (nu 0.8, alfadow 0.01); L094 Kolozvari et al. 2019 Section 5.2.3 (read in full: eta 1.0 and alpha 0.01 for slender and medium-rise walls, eta 0.35 and alpha 0.001 for squat walls with SFI-MVLEM-SQ); L332 Orakcal, Massone and Ulugtekin 2019, p. 19 (read in full: eta 0.5 recommended for real walls, 0.1 and 0.2 used for the small panels)",
        "alpha 0.01 agrees in both sources. The shear-friction coefficient differs: PEER 2015/12 prints 0.8 for the specimen the card reproduces, while the 2019 paper used 1.0 for all its slender and medium-rise walls (RW2, WSH6, RW-A15-P10-S78, R2, TW2, TUB). The 2019 paper does not say why. The squat-wall values do not apply to a cantilever core wall of aspect ratio above 1.",
        "ALPHA_AGREES_NU_DIFFERS_BETWEEN_SOURCES", "One designed pier was tested with 0.35, 0.5, 0.8 and 1.0 (components/validation/crack_friction_check.py): at the shear angles of the M1 runs 0.5 lowers the shear by about 22 percent, so 0.8 is on the safe side for wall shear and not for drift. A building run with 0.5 is still to come; no value is calibrated for this core.")
    add("W06", W, "SFI_MVLEM_3D element inputs (Poisson, CoR, ThickMod)", "wall card parameters; wall_adapters; area_elements", _fmt(wp, ["nu", "CoR", "ThickMod"]) + " (card key nu = out-of-plane Poisson)", "OPENSEES_DOCUMENTATION_DEFAULT",
        "L047 Kolozvari et al. 2021 (read in full text: element description and input table); L093 OpenSees documentation (same defaults); L046 TBI Table 4-3; L006 Appendix B.3 (c = 0.4); L007 Fig. 2c",
        "L047 (read in full) prints all three defaults: c = 0.4 (citing Vulcano, Bertero and Colotti 1988; recommended), tMod = 0.63 (to account for the reduction of out-of-plane stiffness by cracking; input table: equivalent to 25 percent of uncracked stiffness) and Nu = 0.25 (Poisson ratio of the out-of-plane stiffness). The out-of-plane part is a linear-elastic four-node Kirchhoff plate, so these inputs do not touch in-plane shear: the card key nu 0.25 is NOT the FSAM friction nu 0.8. The paper prints no FSAM nu or alpha values (those come from L006). The OpenSees documentation prints the same defaults, 0.63 cubed is 0.250, and TBI Table 4-3 gives 0.25 EcIg for out-of-plane wall bending. They are the element's default values, not calibrated for this core; L047 gives no derivation of 0.63 beyond the 25 percent statement.",
        "DEFAULTS_VERIFIED_IN_PRIMARY_PAPER_CORROBORATED_BY_TBI", "Keep the defaults; run out-of-plane stiffness 0.25 against 0.5 EcIg only if out-of-plane core response matters.")
    add("W07", W, "Wall reinforcement ratio rho", "wall card", f"rho_x = rho_y = {wp['rho_x']:g} (web, PEER specimen)", "UNSUPPORTED_BY_LITERATURE",
        "L006 Appendix B.3 (web 0.0074 x and y, boundary 0.0082 x and 0.0587 y)", "Specimen web value verified. The building's real wall bar schedule is not in the repo as verified data.", "NOT_PROJECT_VERIFIED",
        "Replace with the ETABS wall reinforcement (or design output) before NLTHA conclusions; the card says patch assumption.")
    add("W08", W, "Wall boundary-element confinement", "components/nonlinear_time_history/wall_boundary_mapping.py; register C12",
        "PEER boundary card f'cc/f'co 1.295, eps_cc/eps_co 2.48; parametric Mander estimate 1.12-1.28 and 1.6-2.4", "PUBLISHED_SPECIMEN_INPUT",
        "L006 Appendix B.3 (confined fpcc 10.48 ksi vs unconfined 8.09 ksi, ratio 1.295; ec0c -0.005873 vs -0.002371, ratio 2.48, both verified); L031 Mander 1988; see C12", "Specimen boundary confinement versus a parametric estimate for assumed detailing.", "ASSUMED_DETAILING",
        "Needs the real wall boundary hoop schedule; see C12 limit.")
    add("W09", W, "Wall effective stiffness and deformation limits", "not implemented", "none", "UNSUPPORTED_BY_LITERATURE",
        "L046 PEER TBI 2017 Table 4-3, Sections 6.7 and 6.8.2 commentary (strain limits; earlier cited as 6.9); L073 Shegay 2019 (read in full 2026-12-04: flexural wall curvature-ductility limits, comparison only via components/sections/wall_deformation_capacity.py, not applied to the building wall)", "TBI Table 4-3 gives in-plane wall nonlinear effective stiffness 0.35 EcIg flexural and 0.2 EcAg shear for line-element walls, and states fiber wall models capture cracking automatically (footnote 1). TBI wall material guidance: unconfined concrete peak at 0.002 falling to 50 percent at 0.003, ACI special boundary concrete peak 0.008 falling to 80 percent at 0.015, rebar rupture strain 0.05; unacceptable response includes peak transient story drift above 0.045 or residual above 0.015. None of these was compared with the wall element response.",
        "LIMITS_READ_NOT_APPLIED", "Add a wall section check similar to F07 and apply the TBI strain and drift limits before reporting wall performance.")

    # ---------------------------------------------------------------- FVD
    D = "FVD"
    add("D01", D, "FVD law and exponent alpha", "components/sections/devices.py define_fvd_material; Material_Catalog/M30_Fe500_FVD.json",
        f"F = Cd |v|^alpha, alpha {fvd['alpha']:g}", "LITERATURE_PARAMETER_SET", "L010 Korkmaz & Kircil 2026 Eq. 5 (alpha 1 or 0.3); L051 Hope 2025 Table 3 (alpha 0.3)",
        "Law form and the alpha = 0.3 nonlinear value are the same in the repo, L010 and L051. Akcelyan 2018 (L092) tested alpha 0.38 devices, so 0.3 is a design choice, not a property of all dampers.", "FORM_AND_ALPHA_SUPPORTED", "")
    add("D02", D, "FVD damping coefficient Cd, catalog card", "Material_Catalog/M30_Fe500_FVD.json",
        f"{cd_mm:.1f} kN (s/mm)^0.3 = {cd_m:.1f} kN (s/m)^0.3", "UNSUPPORTED_BY_LITERATURE",
        "L010 Table 4 (C 150 to 981 kN (s/m)^0.3 for 100 to 750 kN devices); OpenSees ViscousDamper documentation (example device)",
        "The card values (K 300 kN/mm, Cd 280.3 kN (s/mm)^0.3, alpha 0.3) match the OpenSees documentation example. They are not in Akcelyan et al. 2018, which was read in full and tests other devices; this register's earlier source line for D02 wrongly listed Akcelyan as their origin (corrected here; Akcelyan remains the source of the damper numerical algorithm). The card Cd is 2.3 times the largest L010 device (981). It is neither a catalogue device nor sized for this building.",
        "EXAMPLE_DEVICE_NOT_SIZED", "Size Cd from the target supplemental damping ratio (L010 procedure) and run the Table 4 range as sensitivity.")
    add("D02b", D, "FVD damping coefficient Cd, project policy baseline", "docs/engineering/20261122_DIRECT_PEER_LITERATURE_NLTHA_PARAMETERS.md (documentation only, no card or code)",
        "C = 700 kN/(mm/s)^0.3 = 5560.3 kN (s/m)^0.3, alpha 0.3, no K given", "LITERATURE_PARAMETER_SET",
        "L057 Yang et al. 2021 (read in full text: design constraint damping coefficient below 700 kN/(mm/s)^0.3 from commonly available product parameters, alpha 0.3; parametric cases c = 600, 700, 800; optimised rows list 635 and 665)", "700 is both the design-constraint upper limit (commonly available products) and the value of the initial trial rows; optimised rows are 635 and 665. It is a starting trial inside a limit, not an optimum or a general baseline. The paper gives no K for the dampers in the extracted text.",
        "INITIAL_TRIAL_AND_UPPER_LIMIT_VERIFIED", "5.7 times the largest L010 device. It has no card or code path yet. Treat 635 to 700 as the range in the Yang case study only; this 95 m building needs its own sizing (L010 procedure).")
    add("D03", D, "FVD stiffness K (Maxwell spring)", "Material_Catalog/M30_Fe500_FVD.json", f"K {fvd['K_kN_m']:g} kN/m (300 kN/mm)", "UNSUPPORTED_BY_LITERATURE",
        "L010 Table 4 (damper with brace 33095 to 126455 kN/m); L051 (initial stiffness 98831 kN/m for 500 kN); Akcelyan et al. 2018 (read in full: tested device stiffness of the damper portion 119 to 438 kN/mm, series stiffness with brace 60 to 179 kN/mm)",
        "Repo K of 300 kN/mm lies inside the Akcelyan damper-portion range (119 to 438 kN/mm) but is 2.4 to 9 times the damper-with-brace range of L010 (33 to 126 kN/mm) and above the Akcelyan series range. Whether K is a bare Maxwell spring or includes the brace decides which range applies.",
        "EXAMPLE_DEVICE_NOT_SIZED", "Decide the mapping: K of the ViscousDamper plus the brace/link stiffness in series must reproduce the chosen device-with-support stiffness.")
    add("D04", D, "FVD stroke, force capacity, gap, temperature", "devices.py (LGap input only)", "no stroke or force limit in the element", "UNSUPPORTED_BY_LITERATURE",
        "L010 Table 4 (stroke limit 7.6 or 10.2 cm)", "Model has no stroke stop, force limit or temperature factor; the stroke is only post-processed.", "NOT_MODELLED",
        "Report maximum relative stroke against the chosen device stroke; flag exceedance as unmodelled.")
    add("D05", D, "FVD-structure series (brace, connection) flexibility", "components/sections/devices.py add_fvd_link", "link-only construction", "LITERATURE_FORM_ONLY",
        "L010 Section 3.1 (ViscousDamper in twoNodeLink)", "Same element construction as the paper; outrigger-specific brace stiffness is a design input.", "CONSTRUCTION_SUPPORTED", "")

    # ---------------------------------------------------------------- BRB
    B = "BRB"
    rc_t, rc_c = BRB_OVERSTRENGTH_2PCT["repo_card"]
    gb_t, gb_c = BRB_OVERSTRENGTH_2PCT["guerrero_table5"]
    add("B01", B, "BRB core yield Fy and E", "Material_Catalog/M30_Fe500_BRB.json", f"Fy {brb['Fy_MPa']:g} MPa, E {brb['E_MPa']:g} MPa",
        "MODELLING_ASSUMPTION", "L012 (fye 300 MPa in Table 5; measured mean fy 316 MPa, A-36); L050 (fy 235 MPa, ETABS link); L055 (35-specimen fy range)",
        "Repo value is a hypothetical ductile core; literature cores are 235 to 316 MPa steels.", "ASSUMPTION", "Fix the core steel grade from the supplier or thesis design before sizing; sweep 235 to 355 MPa.")
    add("B02", B, "BRB post-yield ratio b", "BRB card", f"b {brb['b']:g}", "MODELLING_ASSUMPTION",
        "L012 (measured post-yield stiffness 5 to 6 percent; Table 5 b 0.02)", "Below both the measured 5 to 6 percent and the authors' modelling value 0.02.", "BELOW_LITERATURE",
        "Raise to 0.02 as a sensitivity and compare peak brace force.")
    add("B03", B, "BRB isotropic hardening a1-a4 and resulting overstrength", "BRB card; computed with Steel02",
        f"{_fmt(brb, ['a1', 'a2', 'a3', 'a4'])}; peak stress / fy after 3 cycles to 2 percent strain: tension {rc_t:.2f}, compression {rc_c:.2f}",
        "UNSUPPORTED_BY_LITERATURE",
        f"L012 (Table 5 set a1 = a3 = 0.05 gives {gb_t:.2f} and {gb_c:.2f} in the same test; measured omega up to 1.6, beta about 1.2); L050 (hardening factor 1.3)",
        "Computed here with OpenSeesPy Steel02: repo card 1.10 / 1.09, Table 5 set 1.62 / 1.62. Measured omega reaches 1.6 (L012) and an ETABS-calibrated hardening factor is 1.3 (L050), so the repo card gives 15 to 31 percent less.",
        "UNDERESTIMATES_BRB_OVERSTRENGTH",
        "Brace, connection and adjacent-member design forces would be too low with the repo card. Adopt a calibrated hardening set (or the Table 5 set as a labelled sensitivity) before capacity checks. Steel02 cannot give tension-compression asymmetry beta.")
    add("B04", B, "BRB transition R0, cR1, cR2", "BRB card", _fmt(brb, ["R0", "cR1", "cR2"]), "OPENSEES_DOCUMENTATION_DEFAULT",
        "L053 (HSS brace example, not a BRB); L012 (R0 25)", "Constants come from a pipe-brace example and the default, not a BRB calibration.", "DEFAULT_NOT_CALIBRATED",
        "Fit to a BRB test loop (L059 Karzad dataset) when matching hysteresis shape.")
    add("B05", B, "BRB core area and yielding length", "BRB card", f"core area {brb['core_area_m2']:g} m2, yielding length {brb['yielding_length_m']:g} m",
        "MODELLING_ASSUMPTION", "L054 Aguaguina 2019 (YLR 0.40 to 0.70, typically 0.50 to 0.60); L012 (Lc 1550 mm specimen)",
        "Sizing assumptions. Core strain from drift depends on the yielding length ratio, which the thesis brace has not defined.", "ASSUMPTION",
        "Derive core area from the outrigger force target and the yielding length from the drawn brace; compute YLR and the core-strain demand.")
    add("B06", B, "BRB fatigue and cumulative-ductility acceptance", "devices.py define_brb_fatigue_material; brb_cumulative_ductility_from_hysteresis",
        "wrapper requires explicit Coffin-Manson inputs; cumulative ductility post-processing present", "LITERATURE_FORM_ONLY",
        "L012 Eq. 5; L054 Aguaguina 2019 (read in full 2026-12-02; Table 1 reports the AISC 341-16 protocol: 2 cycles each at Dby, 0.5, 1.0, 1.5 and 2.0 Dbd, then cycles at 1.5 Dbd until cumulative inelastic deformation CID >= 200 Dby, at least 10 cycles, Dbd not below 0.01 story height; the EU protocol imposes the largest CID demand and the US/CN protocols the smallest of the four compared)", "Post-processing and the fatigue wrapper follow the papers; no project fatigue constants are chosen. The AISC clause is quoted through L054, not from AISC 341-16 itself (not read).",
        "METRIC_SOURCED_CONSTANTS_NOT_CHOSEN", "Choose the fatigue constants from tested data (L012 or L059) and label them.")
    add("B07", B, "BRB casing stability, connections, out-of-plane behaviour", "not modelled", "uniform corotTruss core", "UNSUPPORTED_BY_LITERATURE",
        "L013 Cao 2024 (out-of-plane eccentric BRB); L059 Karzad 2022 (measured BRB workbook)", "The brace card states it does not reproduce a tested assembly or casing stability.", "NOT_MODELLED",
        "State the limit; check connection and gusset design outside the analysis.")

    # ---------------------------------------------------------------- steel brace
    S = "Steel brace"
    add("S01", S, "Conventional steel brace element and material", "research_building_materials.brace_steel_parameters",
        f"Steel01 corotTruss, fy {brace['fy_mpa']:g} MPa, b {brace['hardening_ratio']:g}", "MODELLING_ASSUMPTION",
        "L089 Uriz Filippou Mahin 2008; L090 Karamanci & Lignos 2014; L053 PEER 2008/08",
        "A truss with Steel01 cannot buckle, so compression strength and post-buckling loss are not represented. The 345 MPa value is a user baseline, not a certified grade.",
        "AXIAL_IDEALISATION_ONLY", "Use only for tension-brace or elastic-brace studies, or replace with the fiber-brace route below.")
    add("S02", S, "Brace buckling model (fibre option)", "steel_brace_models.define_uriz_fiber_brace", "force-based fiber elements, corotational, 2 elements per brace (4 if asymmetric), 0.05 to 0.1 percent L camber, 3 integration points, 10 to 15 layers",
        "LITERATURE_FORM_ONLY", "L089 (all pages read in the 2026-11-17 review); L053 Uriz & Mahin PEER 2008/08 (read 2026-12-02, section 4.4 parametric study and its recommendations: two inelastic beam-column elements per brace, three or four if asymmetric buckling is likely; initial camber 0.05 to 0.1 percent of brace length; 10 to 15 fibre layers across the depth with 5 near the flange edges; at least three integration points per element, two shown to under-integrate)", "Paper's validated arrangement; Fig. 14 of L089 states a plain fiber model still misses local wall buckling of noncompact HSS. Both sources agree on the 0.05 to 0.1 percent camber and two elements.",
        "OPTION_BUILT_NOT_APPLIED_TO_BUILDING", "Option built (tests/test_steel_brace_models.py: buckles near the Euler load, yields in tension, degrades post-buckling). The building still uses corotTruss Steel01; switching needs HSS dimensions and a project decision. Does not capture local buckling or fracture. Steel02 shape parameters are the paper's specimen example.")
    add("S03", S, "Brace low-cycle fatigue and fracture", "steel_brace_models.fatigue_parameters", "eps0 = 0.291 (kL/r)^-0.484 (w/t)^-0.613 (E/Fy)^0.303, m -0.300", "LITERATURE_PARAMETER_SET",
        "L090 (calibration domain: kL/r 27 to 85, w/t 4.2 to 30.4, Fy 223 to 532 MPa, R2 0.493)", "Source-fit relation for HSS braces, with its published domain and scatter.",
        "OPTION_WIRED_NOT_APPLIED_TO_BUILDING", "fatigue_parameters refuses sections outside the calibration domain unless explicitly allowed, and returns E0 and m for the OpenSees Fatigue wrapper. R2 0.49 means a wide scatter band: an indicator, not a limit. The equation number was not recorded in the index note; locate it before citing.")
    add("S04", S, "Brace Menegotto-Pinto parameters", "steel_brace_models.menegotto_pinto_parameters", "b 0.001, R0 22, cR1 0.925, cR2 0.25 (rectangular HSS, Table 1 average)", "LITERATURE_PARAMETER_SET",
        "L090 Table 1", "Average calibrated set for the source's modelling arrangement (8 displacement-based segments, 5 integration points).",
        "OPTION_WIRED_NOT_APPLIED_TO_BUILDING", "Kept as a separate option (KARAMANCI_LIGNOS_2014) from the Uriz arrangement; the two option sets are never mixed in one brace. The source's own element arrangement was not read in full, so this option cannot build elements.")
    add("S05", S, "Damping with degrading braces", "damping_regions", "Rayleigh regions", "LITERATURE_FORM_ONLY",
        "L090 (initial-stiffness Rayleigh damping on degraded braces overestimates collapse capacity); L045 Charney 2008; L035 Chopra & McKenna 2015",
        "L090 shows spurious damping forces in degrading braces. L035 Chopra & McKenna (read in full 2026-12-02) show Rayleigh damping creates spurious forces in concentrated-plasticity models, recommend superposed modal damping, and report that with distributed-plasticity (fibre) elements the response is not sensitive to the damping model; the repo applies two-term initial-stiffness Rayleigh to structural regions only.", "KNOWN_ISSUE", "Keep Rayleigh damping off the brace and device elements, as damping_regions allows.")
    return r


def _markdown(rs: list[dict]) -> str:
    out = ["# Nonlinear component parameter register", "",
           "Generated by `tools/build_component_parameter_register.py` (2026-12-02). Values marked as code values are read from the live Material_Catalog cards and modules.",
           "Concrete rows live in [`../Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md`](../Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md); this register covers reinforcing steel in fiber sections, shear walls, FVDs, BRBs and steel braces.",
           "Status words describe the evidence for a number. No row is EXPERIMENT_VALIDATED or CODE_ACCEPTED, and none proves the model matches ETABS or the real building. "
           "Source IDs resolve in [`../MASTER_LITERATURE_INDEX.csv`](../MASTER_LITERATURE_INDEX.csv). The criteria that use this register are in [`../../docs/validation/20261202_NONLINEAR_MODELLING_CRITERIA.md`](../../docs/validation/20261202_NONLINEAR_MODELLING_CRITERIA.md).", ""]
    comp = None
    for x in rs:
        if x["Component"] != comp:
            comp = x["Component"]
            out += [f"# {comp}", ""]
        out += [f"## {x['ID']} {x['Parameter']}", "", f"- **In code:** {x['Where_in_code']}; {x['Value_in_code']}",
                f"- **Basis:** {x['Basis_class']}", f"- **Sources:** {x['Sources']}", f"- **What was read:** {x['What_was_read']}",
                f"- **Status:** `{x['Status']}`"]
        if x["Limitation_or_action"]:
            out.append(f"- **Limit or action:** {x['Limitation_or_action']}")
        out.append("")
    return "\n".join(out)


def render() -> tuple[str, str]:
    rs = rows()
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writeheader()
    w.writerows(rs)
    return buf.getvalue(), _markdown(rs)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    csv_text, md_text = render()
    if a.check:
        ok = OUT_CSV.exists() and OUT_CSV.read_text(encoding="utf-8") == csv_text and OUT_MD.read_text(encoding="utf-8") == md_text
        print("UP_TO_DATE" if ok else "STALE")
        return 0 if ok else 1
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_CSV.write_text(csv_text, encoding="utf-8")
    OUT_MD.write_text(md_text, encoding="utf-8")
    print(f"rows={len(csv_text.splitlines()) - 1}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
