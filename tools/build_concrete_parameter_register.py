"""Nonlinear concrete parameter register: every value, its source and its status.

[REF L031 Mander et al. 1988; L060 Chang & Mander 1994; L062 Heo & Kunnath 2008;
L063 Bilgin & Plaku 2024; L064 Pham 2026; L065 Popovics 1973; L066 fib MC2010; L069 IS 456:2000;
PEER 2015/12 (R01); PEER TBI 2017 (L046)]

Writes LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.{csv,md}. Code-held values (Value_in_code)
are READ from the live modules, so the register cannot drift from them; Source and Status text is
authored here. Status words are not acceptance: nothing is EXPERIMENT_VALIDATED or CODE_ACCEPTED.

Usage: python tools/build_concrete_parameter_register.py [--check]
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import definitions as defs  # noqa: E402
from components.sections import concrete_grade as cg
from components.sections.column_confinement_option import ASSUMPTIONS, literature_core_values  # noqa: E402

OUT_CSV = ROOT / "LITERATURE" / "Concrete" / "NONLINEAR_CONCRETE_PARAMETER_REGISTER.csv"
OUT_MD = ROOT / "LITERATURE" / "Concrete" / "NONLINEAR_CONCRETE_PARAMETER_REGISTER.md"
FIELDS = ["ID", "Parameter", "Where_in_code", "Value_in_code", "Basis_class", "Sources", "What_was_read", "Status", "Limitation_or_action"]

# Basis classes
PUBLISHED_EXAMPLE = "PUBLISHED_SOFTWARE_EXAMPLE_VALUE"
LIT_FORMULA = "LITERATURE_FORMULA"
CODE_FORMULA = "CODE_OR_STANDARD_FORMULA_ADOPTED_BY_REPO"
ASSUMED = "ASSUMPTION"
SPECIMEN = "SPECIMEN_TRANSFER"
SIMPLIFY = "MODELLING_SIMPLIFICATION"


def _catalog(name: str) -> dict:
    return json.loads((ROOT / "Material_Catalog" / name).read_text(encoding="utf-8-sig"))["parameters"]


def _live() -> dict:
    cover = _catalog("Official_Concrete01.json")
    m30 = _catalog("M30_Fe500_Concrete01.json")
    fco = abs(float(cover["fpc_MPa"]))
    cfg = defs.RC_SECTION_CONFIG["RC_COLUMN_1100x1100_FIBER"]
    lit = literature_core_values(cfg, fco_mpa=fco, fyh_mpa=500.0, ecu_coefficient=0.6)
    lit_k14 = literature_core_values(cfg, fco_mpa=fco, fyh_mpa=500.0, ecu_coefficient=1.4)
    ratios = []
    for basis_fco in (fco, abs(float(m30["fpc_MPa"]))):
        for key, c in defs.RC_SECTION_CONFIG.items():
            if key.startswith("RC_COLUMN"):
                ratios.append(literature_core_values(c, fco_mpa=basis_fco, fyh_mpa=500.0)["initial_tangent_ratio_concrete01"])
    ec = {}
    for name, f in (("m30_0p8", abs(float(m30["fpc_MPa"]))), ("primer_5ksi", fco)):
        ec[name] = {"fck": round(f, 3), "IS456_5000sqrt": round(5000 * math.sqrt(f)), "ACI_4700sqrt": round(4700 * math.sqrt(f)),
                    "MC2010_Eci_quartzite": round(21500 * ((f + 8.0) / 10.0) ** (1 / 3)), "Concrete01_tangent_2f_over_eps0": round(2 * f / 0.002)}
    return {"cover": cover, "m30": m30, "fco": fco, "lit": lit, "lit_k14": lit_k14, "ratio_lo": min(ratios), "ratio_hi": max(ratios), "ec": ec,
            "wall_unconf": defs.WALL_REFERENCE_PROFILE["concrete_unconfined"], "wall_conf": defs.WALL_REFERENCE_PROFILE["concrete_confined"],
            "template": {k: defs.RC_SECTION_CONFIG["RC_COLUMN_1100x1100_FIBER"][k]
                         for k in ("cover_epsU", "core_fcc_mpa", "core_epsc0", "core_fpcu_mpa", "core_epsU")}}


def _stiffness():
    """Headline numbers from docs/validation/20261202_FIBER_EFFECTIVE_STIFFNESS_VS_TBI.json, if it exists."""
    path = ROOT / "docs" / "validation" / "20261202_FIBER_EFFECTIVE_STIFFNESS_VS_TBI.json"
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location("fiber_stiffness", ROOT / "tools" / "compute_fiber_effective_stiffness.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.summary(json.loads(path.read_text(encoding="utf-8")))


def _sens():
    """Headline numbers from docs/validation/20261202_CONCRETE_PARAMETER_SENSITIVITIES.json, if it exists."""
    path = ROOT / "docs" / "validation" / "20261202_CONCRETE_PARAMETER_SENSITIVITIES.json"
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location("concrete_sens", ROOT / "tools" / "compute_concrete_parameter_sensitivities.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.summary(json.loads(path.read_text(encoding="utf-8")))


def rows() -> list[dict]:
    v = _live()
    sm = _stiffness()
    sn = _sens()
    c, m, w, wc, ec = v["cover"], v["m30"], v["wall_unconf"], v["wall_conf"], v["ec"]
    r = []

    def add(*a):
        r.append(dict(zip(FIELDS, a)))

    add("C01", "Unconfined peak strain eps_c0", "Material_Catalog/*.json epsc0; ASSUMPTIONS['eps_co']",
        f"{c['epsc0']} (catalog), {ASSUMPTIONS['eps_co']} (Mander module)", LIT_FORMULA,
        "L031 Mander 1988; L063 Bilgin & Plaku 2024 Eq. 18; L069 IS 456 Fig. 21 (via secondary summary); L066 fib MC2010 Table 5.1-8",
        "Karthik and Mander 2011 Table 1 (read in full) give eps_co = 0.0015 + f'c/70000 (MPa), 0.00184 at the repo's f'co 24 MPa against the 0.002 used here (an 8 percent difference, recorded DIFFERS_DOCUMENTED; Scott et al. 1982 use 0.002 for unconfined). Bilgin & Plaku state eps_co = 0.002 for the Mander and Saatcioglu-Razvi models. The OpenSees primer example uses -0.002. IS 456 Fig. 21 (printed p. 69, PDF p. 70) uses 0.002 as a design-diagram transition and §39.1(a) (printed p. 70, PDF p. 71) uses 0.002 for the pure axial design limit. Those design values do not establish a measured material peak.",
        "LITERATURE_SUPPORTED_NORMAL_STRENGTH",
        ("fib Model Code 2010 Table 5.1-8 gives eps_c1 = 2.1, 2.2, 2.3, 2.3, 2.4, 2.5, 2.6 per mille for C20, C25, C30, C35, C40, C45, C50 (values as coded in the fib structuralcodes package v0.7.3, whose source was read as text; the 2010 draft chapter agrees at C20, C30, C40 and prints 2.5 at C50). EN 1992-1-1:2004 gives 0.7 fcm^0.31 per mille (secondary slides); EN 1992-1-1:2023 Eq. 5.9, as coded in the same package, gives min(0.7 fcm^(1/3), 2.8) per mille (confirmed in the standard text: Table 5.1 and Eq. 5.9 of a user-supplied BS EN 1992-1-1:2023 copy, read by OCR; Ruiz et al. also print the same eps_c1 = 0.7 fcm^(1/3) <= 2.8 per mille and eps_cu1 = 2.8 + 14 (1 - fcm/108)^4 <= 3.5 for the prEN 1992-1-1:2022 draft, L087). By grade (f'c = 0.8 fck): MC2010 / EN 2004 / EN 2023: "
         + ", ".join(f"{g} {cg.mc2010_eps_c1(cg.grade_properties(g)['fc_cylinder_mpa']):.5f} / {cg.en1992_eps_c1(cg.grade_properties(g)['fc_cylinder_mpa']):.5f} / {cg.en1992_2023_eps_c1(cg.grade_properties(g)['fc_cylinder_mpa']):.5f}" for g in ("M30", "M35", "M40", "M45"))
         + ". The repo keeps -0.002 for every grade, which is 0.00005 to 0.00047 below the three (sensitivity not run)."))
    add("C02", "Cover crushing strain eps_U with zero residual stress", "Material_Catalog/Official_Concrete01.json epsU; fpcu",
        f"epsU {c['epsU']}, fpcu {c['fpcu_MPa']} MPa (template in definitions.py: {v['template']['cover_epsU']})", PUBLISHED_EXAMPLE,
        "OpenSees Examples 1.1, Example 3.1 (cover material tag 2); L062 Heo & Kunnath 2008",
        "The catalog card records -0.006 as a direct published numerical example, not an experiment. Heo & Kunnath say cover spalls at small strain and that modelling it is not critical for damage limit states, and give no spalling strain value.",
        "SOFTWARE_EXAMPLE_NOT_EXPERIMENTAL",
        "Mander 1988's own spalling strain was not read; do not call -0.006 calibrated. definitions.py templates use -0.005, an unsourced legacy value that the research path overrides (inconsistency recorded, not changed).")
    add("C03", "Concrete compressive strength used for cover and core", "research_building_materials.py basis; Material_Catalog/M30_Fe500_Concrete01.json; ASSUMPTIONS['expected_strength_factor_peer_tbi']",
        f"{abs(m['fpc_MPa'])} MPa (M30 baseline) or {v['fco']:.3f} MPa (primer reference); expected-strength factor {ASSUMPTIONS['expected_strength_factor_peer_tbi']} available as a quantified sensitivity, not applied", ASSUMED,
        "L046 PEER TBI 2017 Section 4.6.1 / Table 4-2; tools/compute_concrete_parameter_sensitivities.py",
        "M30 is a cube grade and 0.8 x 30 is an assumed conversion. PEER TBI 2017 Table 4-2 recommends an expected strength of 1.3 f'c for nonlinear analysis, based on low-to-moderate strength mixes and possibly smaller for high strength. The nominal baseline is kept as the project's design-level choice and the 1.3 factor is quantified beside it."
        + (f" Effect on the 1100 mm column on the 24 MPa basis: confined strength {sn['fcc_nominal_expected'][0]:.1f} to {sn['fcc_nominal_expected'][1]:.1f} MPa; first-yield EI/(Ec Ig) at the real median and p90 axial loads stays {sn['stiffness_range'][0]:.2f} to {sn['stiffness_range'][1]:.2f} over both strengths." if sn else ""),
        "NOMINAL_BASELINE_EXPECTED_STRENGTH_SENSITIVITY_QUANTIFIED",
        "Report best-estimate response at 1.3 f'c only after running it; project cylinder tests supersede both the 0.8 x cube conversion and the factor.")
    add("C04", "Confined core residual stress fpcu = 0.2 f'cc", "column_confinement_option.literature_core_values",
        f"{v['lit']['core_fpcu_mpa']:.2f} MPa for the 1100 mm column on the primer basis", ASSUMED,
        "L074 Scott, Park & Priestley 1982; L076 ACI Struct. J. 121(2) 2024 Table 1; L075 Saatcioglu & Razvi (strength and ductility of confined concrete); Material_Catalog/M30_Fe500_Concrete01.json",
        "Scott, Park and Priestley's modified Kent-Park law is reproduced in a 2024 ACI Structural Journal table as stress = f'cc [1 - Zm (strain - 0.002 K)], not less than 0.2 f'cc, with K = 1 + rho_s f_yh / f'co; a search snippet of a confined-concrete paper states a constant residual at 20 percent of strength. The 1982 paper itself was read in full from the user's scanned PDF (OCR, 2026-12-02): peak at 0.002K, K = 1 + rho_s fyh/f'c, descending line K f'c [1 - Zm (eps - 0.002K)] not below 0.2 K f'c with Zm = 0.5 / ((3 + 0.29 f'c)/(145 f'c - 1000) + 0.75 rho_s sqrt(h''/sh) - 0.002K) (eqs. 1-4, MPa); Saatcioglu and Razvi 1992 was also read in full and states the constant residual at 20 percent of f'cc (eq. 16, Fig. 7). The two papers therefore agree on the 0.2 f'cc residual, and the earlier secondary-only caveat is closed for this value. The repo catalog still labels the 0.2 residual for the unconfined cover a research assumption.",
        "CORE_RESIDUAL_0P2_FCC_LITERATURE_SUPPORTED_SECONDARY", "Core residual 0.2 f'cc matches the modified Kent-Park floor; the cover residual of 0 follows the OpenSees primer example (C02). Vary 0 to 0.2 f'cc in a sensitivity; the Concrete04 option has no residual (zero beyond eps_cu). Note this is a Kent-Park feature, not part of Mander 1988.")
    add("C05", "Confined strength f'cc (Mander five-parameter surface reduced to smaller lateral pressure)", "components/sections/mander_confinement.py",
        f"fcc/fco = {v['lit']['mander']['fcc_over_fco']:.4f} (1100 mm column, primer basis)", LIT_FORMULA,
        "L031 Mander 1988; L063 Bilgin & Plaku Eq. 30; L064 Pham 2026; CUMBIA guide",
        "Bilgin & Plaku, Pham 2026 and the CUMBIA guide all print f'cc = f'co[2.254 sqrt(1 + 7.94 f'l/f'co) - 2 f'l/f'co - 1.254]. The Mander et al. 1988 paper itself was read in full on 2026-12-02: the closed form is its eq. 29 and is stated for equal lateral pressure (circular hoops or spirals). For rectangular sections with unequal f'lx and f'ly the paper reads f'cc from the multiaxial chart of its Fig. 4; its worked example (f'co 30 MPa, f'lx 2.7 MPa, f'ly 5.1 MPa) gives f'cc = 49.5 MPa, whereas this closed form gives 45.5 MPa at the smaller pressure (8 percent lower, conservative) and 55.8 MPa at the larger. The repo therefore uses a documented conservative simplification, not the paper's rectangular chart procedure.",
        "LITERATURE_FORMULA_CONFIRMED_BY_THREE_SECONDARY_SOURCES",
        "Using the smaller of the two lateral pressures is conservative; the full multiaxial surface is not implemented.")
    add("C06", "Strain at peak confined stress eps_cc", "components/sections/mander_confinement.py",
        f"{abs(v['lit']['core_epsc0']):.5f} (1100 mm column, primer basis)", LIT_FORMULA,
        "L031 Mander 1988; L063 Bilgin & Plaku Eq. 34; L064 Pham 2026; CUMBIA guide Eq. 3",
        "All three print eps_cc = eps_co[1 + 5(f'cc/f'co - 1)]. Saatcioglu and Razvi 1992 (read in full) prints the same form as eps1 = eps01 (1 + 5K) with K = k1 f'le / f'co (eqs. 12-13), identical because f'cc - f'co = k1 f'le; Karthik and Mander 2011 Table 1 (read in full) prints it as eps_cc = eps_co[1 + 5(K - 1)].", "LITERATURE_FORMULA_CONFIRMED_BY_THREE_SECONDARY_SOURCES", "")
    add("C07", "Ultimate confined strain eps_cu = 0.004 + k rho_s f_yh eps_su / f'cc", "ASSUMPTIONS['ecu_coefficients'], mander_confinement.py",
        f"k in {ASSUMPTIONS['ecu_coefficients']}; eps_cu {abs(v['lit']['core_epsU']):.5f} at k=0.6 and {abs(v['lit_k14']['core_epsU']):.5f} at k=1.4 (1100 mm column, primer basis; both below the 0.05 cap)", LIT_FORMULA,
        "L031 Mander 1988 energy balance; L072 Niroomandi 2016; L071 WCEE-14 paper; L073 Shegay et al. 2019 (NZ Assessment Guideline strain limit, k = 0.6, cap 0.05); CUMBIA guide Eq. 6; L096 Benedetti & Bairan 2026 (limited confinement)",
        "Mander et al. 1988 (read in full) derive the ultimate strain only by the energy balance of eqs. 59-64 (U_sf = 110 MJ/m3, U_co = 0.017 sqrt(f'co) MJ/m3, solved numerically); they do not print the closed form 0.004 + k rho_s fyh eps_su / f'cc. Niroomandi et al. 2016 (eq. 2) and Bosco, Ghersi and Leanza 2008 (eq. 3.1) were read in full and print eps_cu = 0.004 + 1.4 rho_s fyh eps_su / f'cc, with eps_su 0.06 and 0.10 respectively. Karthik and Mander 2011 (read in full) use a different rule, eps_cu = 5 eps_cc, which is recorded but not applied. The 0.004 term and the 1.4 coefficient are printed in the CUMBIA guide, in Niroomandi et al. 2016 (L072, Eq. 2 attributed to Priestley et al. 1996, with the remark that it is conservative by at least 50 percent in flexure) and in a WCEE-14 paper (Eq. 3.1, Priestley et al. 2007). The 0.6 coefficient is printed, with a cap of 0.05, as the NZ Seismic Assessment Guideline (NZSEE 2017) concrete compressive strain limit: eps_cm = min(0.004 + 0.6 rho_st f_yh eps_su / f'cc, 0.05) in Table 1 of Shegay, Motter, Elwood and Henry, Earthquake Spectra 35(3) 2019 (L073). That is a conservative assessment limit, not the Mander hoop-fracture estimate (k = 1.4).",
        "K_1P4_ULTIMATE_AND_K_0P6_ASSESSMENT_LIMIT_BOTH_LITERATURE_SUPPORTED_SECONDARY", "Use 0.6 (default) as the conservative assessment-type strain and 1.4 as the energy-balance ultimate estimate; they answer different questions, so label results with k. The 0.05 cap is not applied in code (both values are far below it here). Priestley et al. 1996/2007 primary texts and the guideline text itself were not read; the repo's earlier 'conservative lower bound' wording is now traced to L073. L096 concerns limited confinement with poor transverse anchorage; do not transfer its strain model to adequately detailed new columns without validation.")
    add("C08", "Hoop ultimate strain eps_su", "ASSUMPTIONS['hoop_ultimate_strain']", str(ASSUMPTIONS["hoop_ultimate_strain"]), LIT_FORMULA,
        "L072 Niroomandi et al. 2016 (0.06 ULS design value, Kowalsky 2000 / NZSEE 2006); L071 WCEE-14 paper 14_08-02-0067 (0.10); L077 IS 1786:2008 (total elongation at maximum force)",
        "Default 0.06 is the ultimate-limit-state design value of Niroomandi et al. and sits above the IS 1786:2008 minimum total elongation at maximum force (about 5 percent for the ductile grades, read only in secondary listings and not resolved per grade); 0.10 from a WCEE-14 paper is kept as the high sensitivity and 0.05 as the code-minimum low. The default was lowered from 0.10 to 0.06 on 2026-12-02, which reduces eps_cu to 72 percent at k = 0.6 and in proportion elsewhere."
        + (f" eps_cu (k = 0.6, 1100 mm column, primer basis): {sn['eps_cu_k06_by_esu'][0.05]:.4f} at 0.05, {sn['eps_cu_k06_by_esu'][0.06]:.4f} at 0.06, {sn['eps_cu_k06_by_esu'][0.1]:.4f} at 0.10." if sn else ""),
        "LITERATURE_DESIGN_VALUE_WITH_RANGE_NOT_COUPON_MEASURED",
        "Replace with project coupon data (strain at maximum stress of the hoop steel) when available.")
    add("C09", "Elastic modulus: section torsion uses IS 456 5000 sqrt(fck); fibers use Concrete01 tangent 2 f'c / eps_c0", "definitions._define_rc_materials; Concrete01",
        "; ".join(f"{k}: IS {d['IS456_5000sqrt']}, ACI {d['ACI_4700sqrt']}, MC2010 {d['MC2010_Eci_quartzite']}, Concrete01 tangent {d['Concrete01_tangent_2f_over_eps0']} MPa" for k, d in ec.items()),
        CODE_FORMULA, "L069 IS 456:2000 Cl. 6.2.3.1; L066 fib MC2010 Eq. 5.1-21; ACI 318 4700 sqrt(f'c) (secondary)",
        "IS 456 5000 sqrt(fck) and ACI 4700 sqrt(f'c) come from secondary summaries; the IS 456 text was illegible in the fetched copy, and IS 456 states measured values may differ by 20 percent. The fib constant 21500 MPa is from the structuralcodes documentation. The three standards differ by up to about 40 percent at 24 MPa, and Concrete01 fixes its own tangent from f'c and eps_c0. EN 1992-1-1:2023 Eq. 5.1 as coded in structuralcodes v0.7.3 (L085) is Ecm = kE fcm^(1/3), kE 5000 to 13000 by aggregate, default 9500, fcm = f'c + 8; at f'c = 0.8 fck it gives "
        + ", ".join(f"{g} {cg.en1992_2023_ecm(cg.grade_properties(g)['fc_cylinder_mpa']):.0f} MPa (IS 456: {cg.grade_properties(g)['Ec_mpa']:.0f})" for g in ("M30", "M35", "M40", "M45"))
        + " at the default kE. Cross-checks: the JRC 2025 workshop example C30/37 gives Ec = 32 GPa, matching 9500 fcm^(1/3) = 31.9 GPa but not 10000 fcm^(1/3) = 33.6 GPa (the formula of the October 2017 draft with alpha = 1, L086); the kE range 5000 to 13000 and the default 9500 were confirmed in the standard text (Eq. 5.1, kE 9500 for quartzite, range 5000 to 13000, fcm = fck + 8) by OCR of a user-supplied BS EN 1992-1-1:2023 copy.",
        "CODE_FORMULA_ADOPTED_NOT_PROJECT_TESTED", "Fiber stiffness (2f'c/eps_c0) and section Ec used for torsion differ. The first IS comparison applies the formula to the cylinder-strength number for comparison only; the grade-based IS formula and the section torsion use cube strength (M30: 27386 MPa). Use a tested project Ec when available. NBC 105 gives no concrete modulus.")
    add("C10", "Concrete tensile strength in fibers", "Concrete01 (no tension); Concrete04 option passes no fct",
        "0 MPa", SIMPLIFY, "L060 Chang & Mander 1994 (tension envelope in Concrete07 / ConcreteCM); L046 PEER TBI 2017 Table 4-3",
        "OpenSees Concrete07 follows Chang & Mander's tension envelope; Concrete04 accepts fct and et. PEER TBI Table 4-3 gives effective flexural stiffness for MCER analysis: columns 0.7 EcIg, beams 0.3 EcIg, walls 0.35 EcIg.",
        "SIMPLIFICATION_NOT_CALIBRATED",
        ("Computed (docs/validation/20261202_FIBER_EFFECTIVE_STIFFNESS_VS_TBI.md): first-yield EI/(Ec Ig) is "
         f"{sm['column_fy_min']:.2f} to {sm['column_fy_max']:.2f} for the columns over axial ratios 0 to 0.3 and "
         f"{sm['real_fy_min']:.2f} to {sm['real_fy_max']:.2f} at the building's own 1.0D+1.0L axial loads (rebuild, approximate; TBI 0.7), and "
         f"{sm['beam_fy_min']:.2f} to {sm['beam_fy_max']:.2f} for the beams (TBI 0.3). Monotonic section calculation, not validation; "
         "the strong-axis orientation of beams was not extracted.") if sm else "Stiffness comparison not yet generated.")
    add("C11", "Wall ConcreteCM unconfined card (fc, eps_c0, Ec, rc, xcrn, ft)", "components/sections/definitions.py WALL_REFERENCE_PROFILE['concrete_unconfined']",
        f"fc {w['fc_ksi']} ksi, eps {w['epsc0']}, Ec {w['Ec_ksi']} ksi, rc {w['rc']}, xcrn {w['xcrn']}, ft {w['ft_ksi']} ksi", SPECIMEN,
        "PEER Report 2015/12 Appendix B.3 (R01); L060 Chang & Mander 1994; Waugh 2009 thesis via OpenSees Concrete07 page",
        "Values are the tested specimen RW-A15-P10-S78 input card, as the code comment states.",
        "SPECIMEN_TRANSFER_NOT_PROJECT_CALIBRATED", "Not valid for the building core without project concrete data; code already flags research_transfer_only.")
    add("C12", "Wall ConcreteCM confined card", "definitions.py WALL_REFERENCE_PROFILE['concrete_confined']; tools/compute_concrete_parameter_sensitivities.py",
        f"fc {wc['fc_ksi']} ksi, eps {wc['epsc0']}, Ec {wc['Ec_ksi']} ksi, rc {wc['rc']}, xcrn {wc['xcrn']}", SPECIMEN,
        "PEER Report 2015/12 Appendix B.3 (R01); Mander 1988 via mander_confinement.py; L078 IS 13920 (boundary-element definition); L016 and L097 Tura et al. (2026); L098 Hoult et al. (2026)",
        "The card is the tested specimen RW-A15-P10-S78, not the building. research_building_materials.py accepts an optional explicit boundary_plan and calls define_peer_boundary; without a plan, the web material is used throughout. The building wall is ETABS 'Wall 600' (M45, 600 mm). A parametric Mander estimate for an assumed 900 mm boundary with three hoop cases was computed"
        + (f": f'cc/f'co {sn['wall_fcc_over_fco'][0]:.2f} to {sn['wall_fcc_over_fco'][1]:.2f} and eps_cc/eps_co {sn['wall_eps_ratio'][0]:.1f} to {sn['wall_eps_ratio'][1]:.1f}, against {sn['peer_fcc_over_fco']:.2f} and {sn['peer_eps_ratio']:.2f} for the PEER card" if sn else "")
        + ". The detailing is assumed. The PEER web card strength (8.09 ksi, 55.8 MPa) is also well above 0.8 x M45 = 36 MPa for the building web.",
        "OPTIONAL_PEER_BOUNDARY_TRANSFER_PROJECT_DETAILING_NOT_VALIDATED",
        "Needs source-verified boundary length, bars, hoops, spacing, anchorage and cover. The global grade override changes web strength, modulus and tension while the PEER boundary card is independently defined. source_purity.py marks the mixed basis and rejects it when OPENSEES_REQUIRE_SINGLE_SOURCE=1; neither route establishes project qualification. L016/L097/L098 are validation references for coupled response, not permission to copy specimen constants.")
    add("C13", "Concrete01 confined-core initial stiffness vs cover", "column_confinement_option.literature_core_values['initial_tangent_ratio_concrete01']",
        f"{v['ratio_lo']:.3f} to {v['ratio_hi']:.3f} over the repo column templates and both strength bases", SIMPLIFY,
        "OpenSees Concrete01 source (initial tangent 2 f'c/eps_c0); L065 Popovics 1973 and OpenSees Concrete04 wiki (explicit Ec)",
        "Computed from code, then checked: the installed OpenSees 3.8.0.0 Concrete04 follows Popovics to eps_cu and returns zero stress beyond it, while the Concrete04 wiki says the envelope continues beyond eps_cu. The wiki wording does not match this build.",
        "FINDING_COMPUTED_FROM_CODE",
        ("Concrete04 core is opt-in (OPENSEES_COLUMN_CORE_MODEL); default unchanged; no full-building run yet. "
         + (f"Section effect (1100 mm column, P = 0.3 f'c Ag, 24 MPa): first-yield stiffness of the Concrete01 confined core is {(sm['concrete01_vs_unconfined'] - 1) * 100:+.0f} percent "
            f"against unconfined; Concrete04 is {(sm['concrete04_vs_unconfined'] - 1) * 100:+.0f} percent." if sm else "")))
    add("C14", "Default confinement mode UNCONFINED, confined cases as sensitivity", "OPENSEES_COLUMN_CORE_CONFINEMENT", "UNCONFINED default", SIMPLIFY,
        "L063 Bilgin & Plaku 2024; L064 Pham 2026; L062 Heo & Kunnath 2008",
        "Bilgin & Plaku: column moment-curvature depends strongly on the confined model but the capacity curve does not. Pham 2026: confinement benefit falls with axial load ratio (single square column, monotonic only). Heo & Kunnath: calibrate material parameters before seismic evaluation.",
        "SUPPORTS_RUNNING_BOTH_CASES", "These are frame studies with different materials; none validates this building.")
    add("C15", "Cube-to-cylinder factor f'c = 0.8 fck (concrete grade driver)", "components/sections/concrete_grade.py; OPENSEES_CYLINDER_FACTOR",
        f"{cg.CYLINDER_FACTOR} default; accepted range {cg.MIN_CYL}-{cg.MAX_CYL}; EN 1992-1-1 classes C20/25 to C50/60 imply {min(cg.en1992_implied_cylinder_ratios().values()):.3f} to {max(cg.en1992_implied_cylinder_ratios().values()):.3f}", LIT_FORMULA,
        "L079 EN 1992-1-1 Table 3.1 (secondary tables); L080 Malaikah 2005 (30 high-strength mixes); L081 Pacheco et al. (recycled aggregate); L082 De La Rosa & Ruiz 2025; L083 HK DEVB cylinder-cube study",
        "The 0.8 default sits inside the ratio implied by the EN 1992-1-1 strength classes and equals the average (0.80, individual mixes 0.66 to 0.97, cylinder strengths 35 to 90 MPa) found by Malaikah (2005) in 30 high-strength mixes (150x300 cylinder over 150 cube); note that those mixes are stronger than M30 to M45. The sources also show the ratio is not a constant: it varies with strength level, specimen size and concrete type; the EN conversion over-predicts cylinder strength for recycled-aggregate concrete; a Hong Kong study fitted strength-dependent relations; and De La Rosa & Ruiz (2025) report discrepancies with fib Model Code 2010 predictions. None of these is Nepal- or India-specific, and IS 456 gives no conversion.",
        "LITERATURE_SUPPORTED_RANGE_NOT_PROJECT_TESTED",
        "Replace 0.8 with the ratio of the project's own cylinder and cube results when available. concrete_grade.cylinder_strength is the only conversion in the code. OPENSEES_CYLINDER_FACTOR changes the research material path alone. Ec is kept on the cube grade fck, which is what the ETABS export uses.")
    add("C16", "Concrete mean tensile strength fctm (wall ConcreteCM ft)", "components/sections/concrete_grade.py; wall_concrete ft, et",
        ", ".join(f"{g} {cg.grade_properties(g)['fctm_mpa']:.2f} MPa" for g in ("M30", "M35", "M40", "M45")), LIT_FORMULA,
        "L084 fib MC2010 chapter 5.1 Eq. 5.1-3a (draft text read); L079 EN 1992-1-1 Table 3.1 (secondary tables); L085 structuralcodes v0.7.3 source (EN 1992-1-1:2023 Table 5.1 as coded); L086 Pacheco et al. 2019 (October 2017 EC2 draft); L088 JRC 2025 workshop example",
        "The secondary EN 1992-1-1 tables give fctm = 2.56 MPa for C25/30, 2.90 for C30/37, 3.21 for C35/45 and 3.51 for C40/50, and a design-tool page states fct = 0.3 fc^(2/3) for fc up to 50 MPa. The repo's M30 catalog card uses ft = 2.0 MPa, 20 percent below the grade formula at 24 MPa. Both branches of the second-generation formula (0.30 fck^(2/3) to C50, 1.10 fck^(1/3) above) were also printed in a comparison of the October 2017 EC2 draft (L086), and the JRC 2025 workshop example lists fctm = 2.89 MPa for C30/37 against 2.896 from the formula. The wall-calibration paper Kolozvari et al. 2019 (L094, read in full) used ft = 0.31 sqrt(f'c) for its walls, which is the formula behind the PEER card ft 2.315 MPa; at f'c = 24 MPa that formula gives 1.52 MPa against 2.50 MPa here, so the wall tension strength changes with the formula choice.",
        "LITERATURE_FORMULA_MC2010_DRAFT_AND_EN2023_STANDARD_TEXT_READ",
        "Applies only to the ConcreteCM wall card when a grade is set. Frame Concrete01 has no tension. Use project splitting-tension results when available.")
    return r


def _markdown(rs: list[dict]) -> str:
    out = ["# Nonlinear concrete parameter register", "",
           "Generated by `tools/build_concrete_parameter_register.py` (2026-12-02). Values marked as code values are read from the live modules.",
           "Status words describe the evidence for a number. No row is EXPERIMENT_VALIDATED or CODE_ACCEPTED, and none proves the model matches ETABS or the real building. "
           "Source IDs resolve in [`../MASTER_LITERATURE_INDEX.csv`](../MASTER_LITERATURE_INDEX.csv) (L-numbers) or [`../NLTHA_SOURCE_KEYS.csv`](../NLTHA_SOURCE_KEYS.csv).", "",
           "EN 1992-1-1:2023 (L068) concrete clauses (Table 5.1, Eqs. 5.1, 5.6 to 5.10) were read in a user-supplied copy and match the values used here. fib Model Code 2020 (L067) was checked for existence only; no value here claims to follow it.", ""]
    for x in rs:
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
        ok = OUT_CSV.read_text(encoding="utf-8") == csv_text and OUT_MD.read_text(encoding="utf-8") == md_text
        print("UP_TO_DATE" if ok else "STALE")
        return 0 if ok else 1
    OUT_CSV.write_text(csv_text, encoding="utf-8")
    OUT_MD.write_text(md_text, encoding="utf-8")
    print(f"rows={len(csv_text.splitlines()) - 1}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
