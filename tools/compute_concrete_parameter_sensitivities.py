"""Quantify the three previously open concrete parameters: hoop strain, expected strength, wall boundary confinement.

[REF L046 PEER TBI 2017 Table 4-2: expected concrete strength 1.3 f'c]
[REF L072 Niroomandi et al. 2016 and L071 WCEE-14 paper: hoop eps_su 0.06 / 0.10; L077 IS 1786:2008 total elongation at maximum force]
[REF Mander, Priestley & Park (1988) via components/sections/mander_confinement.py]
[REF L078 IS 13920 (boundary elements: edge portions of a wall strengthened by longitudinal and transverse steel)]

Outputs docs/validation/20261202_CONCRETE_PARAMETER_SENSITIVITIES.{md,json}. Section/material calculations only:
not a validation of the building model, not native acceptance. The wall part is a PARAMETRIC estimate: the
building wall boundary detailing is not in the repository, so every wall detailing case is an ASSUMPTION.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import definitions as defs  # noqa: E402
from components.sections.concrete_grade import grade_properties  # noqa: E402
from components.sections.column_confinement_option import ASSUMPTIONS, literature_core_values  # noqa: E402
from components.sections.mander_confinement import column_confinement_from_detailing  # noqa: E402
from tools import compute_fiber_effective_stiffness as stiff  # noqa: E402

REPORT = ROOT / "docs" / "validation" / "20261202_CONCRETE_PARAMETER_SENSITIVITIES"
COLUMNS = ("RC_COLUMN_1100x1100_FIBER", "RC_COLUMN_1250x1250_FIBER")
BASES = {"M30_BASELINE_24MPa": 24.0, "PRIMER_5KSI": 34.4738}
PEER_UNCONF_KSI, PEER_CONF_KSI = 8.09, 10.479723
PEER_EPS0, PEER_EPSCC = 0.002371, 0.005873
# Building wall: ETABS property 'Wall 600', material M45, 0.6 m thick (container rebuild of Saved_Project_V156).
WALL = {"thickness_mm": 600.0, "cube_mpa": 45.0, "cylinder_factor": 0.8}
# ASSUMED boundary-element detailing cases (not project data); legs and bars per face chosen to be plausible, not designed.
WALL_CASES = (
    {"id": "W1", "boundary_length_mm": 900.0, "cover_mm": 40.0, "hoop_mm": 10.0, "spacing_mm": 150.0, "bar_mm": 20.0, "bars_per_side": 5, "legs_x": 3, "legs_y": 4},
    {"id": "W2", "boundary_length_mm": 900.0, "cover_mm": 40.0, "hoop_mm": 10.0, "spacing_mm": 100.0, "bar_mm": 20.0, "bars_per_side": 5, "legs_x": 3, "legs_y": 4},
    {"id": "W3", "boundary_length_mm": 900.0, "cover_mm": 40.0, "hoop_mm": 12.0, "spacing_mm": 100.0, "bar_mm": 25.0, "bars_per_side": 5, "legs_x": 3, "legs_y": 4},
)


def hoop_strain_table() -> list:
    rows = []
    for key in COLUMNS:
        for basis, fco in BASES.items():
            for esu in ASSUMPTIONS["hoop_ultimate_strain_sensitivity"]:
                for k in (0.6, 1.4):
                    v = literature_core_values(defs.RC_SECTION_CONFIG[key], fco_mpa=fco, fyh_mpa=ASSUMPTIONS["fyh_mpa"], ecu_coefficient=k, hoop_ultimate_strain=esu)
                    rows.append({"section": key, "basis": basis, "eps_su": esu, "k": k, "eps_cu": abs(v["core_epsU"])})
    return rows


def expected_strength_table() -> list:
    rows = []
    factor = ASSUMPTIONS["expected_strength_factor_peer_tbi"]
    for key in COLUMNS:
        for basis, fco in BASES.items():
            for f in (1.0, factor):
                v = literature_core_values(defs.RC_SECTION_CONFIG[key], fco_mpa=fco * f, fyh_mpa=ASSUMPTIONS["fyh_mpa"], ecu_coefficient=0.6)
                rows.append({"section": key, "basis": basis, "factor": f, "fco_mpa": fco * f, "fcc_mpa": v["core_fcc_mpa"],
                             "eps_cc": abs(v["core_epsc0"]), "eps_cu": abs(v["core_epsU"]), "tangent_ratio": v["initial_tangent_ratio_concrete01"]})
    return rows


def expected_strength_stiffness() -> list:
    """First-yield EI / (Ec Ig) of the 1100 column at fixed real axial force, nominal versus expected strength."""
    ev = stiff.real_axial_stats()["stats_by_section"][stiff.SECTION_NAMES[COLUMNS[0]]]
    cfg = defs.RC_SECTION_CONFIG[COLUMNS[0]]
    ag = cfg["width_mm"] * cfg["depth_mm"] / 1.0e6
    rows = []
    factor = ASSUMPTIONS["expected_strength_factor_peer_tbi"]
    for f in (1.0, factor):
        fco = 24.0 * f
        for stat in ("median_kN", "p90_kN"):
            p_kn = ev[stat]
            for case in ("UNCONFINED", "CONFINED_CONCRETE01"):
                r = stiff.run_case(COLUMNS[0], "M30_BASELINE_24MPa", fco, case, round(p_kn / (fco * 1000.0 * ag), 4), 6, "REAL_" + stat[:-3])
                rows.append({"factor": f, "fco_mpa": fco, "axial_kN": p_kn, "core_case": case, "ratio_first_yield": r.get("ratio_first_yield_IS456")})
    return rows


def grade_table() -> list:
    """M30-M45: every grade-derived value from components/sections/concrete_grade.py, plus confinement and stiffness."""
    cfg = defs.RC_SECTION_CONFIG[COLUMNS[0]]
    rows = []
    for g in ("M30", "M35", "M40", "M45"):
        gp = grade_properties(g)
        lit = literature_core_values(cfg, fco_mpa=gp["fc_cylinder_mpa"], fyh_mpa=ASSUMPTIONS["fyh_mpa"], ecu_coefficient=0.6)
        ei = {case: stiff.run_case(COLUMNS[0], "GRADE_" + g, gp["fc_cylinder_mpa"], case, 0.3, 6, "GRADE")["ratio_first_yield_IS456"]
              for case in ("UNCONFINED", "CONFINED_CONCRETE01")}
        rows.append({"grade": g, "fck_cube_mpa": gp["fck_cube_mpa"], "fc_cylinder_mpa": gp["fc_cylinder_mpa"], "Ec_mpa": gp["Ec_mpa"],
                     "fctm_mpa": gp["fctm_mpa"], "eps_c1_en1992": gp["eps_c1_en1992_not_applied"], "eps_c1_mc2010": gp["eps_c1_mc2010_not_applied"], "eps_c1_en2023": gp["eps_c1_en1992_2023_not_applied"], "Ecm_en2023": gp["Ecm_en1992_2023_kE9500_not_applied"], "fcc_mpa": lit["core_fcc_mpa"], "eps_cc": abs(lit["core_epsc0"]), "eps_cu": abs(lit["core_epsU"]),
                     "tangent_ratio": lit["initial_tangent_ratio_concrete01"], "EI_ratio_unconfined_P0p3": ei["UNCONFINED"],
                     "EI_ratio_confined_P0p3": ei["CONFINED_CONCRETE01"]})
    return rows


def wall_boundary_table() -> dict:
    fco = WALL["cube_mpa"] * WALL["cylinder_factor"]
    rows = []
    for c in WALL_CASES:
        m = column_confinement_from_detailing(
            width_mm=WALL["thickness_mm"], depth_mm=c["boundary_length_mm"], cover_mm=c["cover_mm"], hoop_diameter_mm=c["hoop_mm"],
            hoop_spacing_mm=c["spacing_mm"], longitudinal_bar_diameter_mm=c["bar_mm"], bars_per_side=c["bars_per_side"],
            legs_x=c["legs_x"], legs_y=c["legs_y"], fco_mpa=fco, fyh_mpa=ASSUMPTIONS["fyh_mpa"], eps_co=ASSUMPTIONS["eps_co"],
            hoop_ultimate_strain=ASSUMPTIONS["hoop_ultimate_strain"], ecu_coefficients=(0.6, 1.4))
        rows.append({**c, "fco_mpa": fco, "fcc_over_fco": m["fcc_over_fco"], "eps_cc": m["eps_cc"], "eps_cc_over_eps_co": m["eps_cc"] / ASSUMPTIONS["eps_co"],
                     "eps_cu_k0p6": m["eps_cu_by_coefficient"]["0.6"], "eps_cu_k1p4": m["eps_cu_by_coefficient"]["1.4"], "ke": m["ke"],
                     "rho_total": m["rho_x"] + m["rho_y"]})
    peer = {"fcc_over_fco": PEER_CONF_KSI / PEER_UNCONF_KSI, "eps_cc_over_eps_co": PEER_EPSCC / PEER_EPS0,
            "unconfined_fc_mpa": PEER_UNCONF_KSI * 6.894757293, "confined_fc_mpa": PEER_CONF_KSI * 6.894757293}
    return {"building_wall_fco_mpa": fco, "cases": rows, "peer_card": peer}


def build() -> dict:
    return {"status": "SECTION_AND_MATERIAL_CALCULATION_NOT_VALIDATION", "hoop_strain": hoop_strain_table(),
            "expected_strength": expected_strength_table(), "expected_strength_stiffness": expected_strength_stiffness(), "grade_table": grade_table(),
            "wall_boundary": wall_boundary_table(), "defaults": {"hoop_ultimate_strain": ASSUMPTIONS["hoop_ultimate_strain"],
            "expected_strength_factor_peer_tbi": ASSUMPTIONS["expected_strength_factor_peer_tbi"]}}


def summary(d: dict) -> dict:
    hs = [r for r in d["hoop_strain"] if r["basis"] == "PRIMER_5KSI" and r["section"] == COLUMNS[0] and r["k"] == 0.6]
    es = {(r["basis"], r["factor"]): r for r in d["expected_strength"] if r["section"] == COLUMNS[0]}
    st = d["expected_strength_stiffness"]
    wb = d["wall_boundary"]
    return {"eps_cu_k06_by_esu": {r["eps_su"]: r["eps_cu"] for r in hs},
            "fcc_nominal_expected": (es[("M30_BASELINE_24MPa", 1.0)]["fcc_mpa"], es[("M30_BASELINE_24MPa", 1.3)]["fcc_mpa"]),
            "stiffness_range": (min(r["ratio_first_yield"] for r in st), max(r["ratio_first_yield"] for r in st)),
            "wall_fcc_over_fco": (min(c["fcc_over_fco"] for c in wb["cases"]), max(c["fcc_over_fco"] for c in wb["cases"])),
            "wall_eps_ratio": (min(c["eps_cc_over_eps_co"] for c in wb["cases"]), max(c["eps_cc_over_eps_co"] for c in wb["cases"])),
            "peer_fcc_over_fco": wb["peer_card"]["fcc_over_fco"], "peer_eps_ratio": wb["peer_card"]["eps_cc_over_eps_co"]}


def markdown(d: dict) -> str:
    sm = summary(d)
    out = ["# Concrete parameter sensitivities (hoop strain, expected strength, wall boundary)", "",
           f"Status: `{d['status']}`. Generated by `tools/compute_concrete_parameter_sensitivities.py`. Section and material calculations only; not a validation of the building model and not native acceptance.", "",
           "## Headline", "",
           f"- C08 hoop strain: eps_cu (k = 0.6, 1100 mm column, primer basis) is {sm['eps_cu_k06_by_esu'][0.05]:.4f} at eps_su 0.05, {sm['eps_cu_k06_by_esu'][0.06]:.4f} at 0.06 (default) and {sm['eps_cu_k06_by_esu'][0.1]:.4f} at 0.10.",
           f"- C03 expected strength: factor 1.3 raises the 1100 mm confined strength from {sm['fcc_nominal_expected'][0]:.1f} to {sm['fcc_nominal_expected'][1]:.1f} MPa (24 MPa basis) and the first-yield EI/(Ec Ig) at the real median and 90th percentile axial loads spans {sm['stiffness_range'][0]:.2f} to {sm['stiffness_range'][1]:.2f} over both strengths and core cases.",
           f"- C12 wall boundary: assumed detailing cases give f'cc/f'co {sm['wall_fcc_over_fco'][0]:.2f} to {sm['wall_fcc_over_fco'][1]:.2f} and eps_cc/eps_co {sm['wall_eps_ratio'][0]:.1f} to {sm['wall_eps_ratio'][1]:.1f}; the PEER specimen card has {sm['peer_fcc_over_fco']:.2f} and {sm['peer_eps_ratio']:.2f}.", "",
           "## C08 eps_cu by hoop ultimate strain", "", "| Section | Basis | eps_su | k | eps_cu |", "|---|---|---|---|---|"]
    out += [f"| {r['section']} | {r['basis']} | {r['eps_su']} | {r['k']} | {r['eps_cu']:.5f} |" for r in d["hoop_strain"]]
    out += ["", "## C03 nominal versus expected strength (k = 0.6)", "", "| Section | Basis | Factor | f'co (MPa) | f'cc (MPa) | eps_cc | eps_cu | Concrete01 tangent ratio |", "|---|---|---|---|---|---|---|---|"]
    out += [f"| {r['section']} | {r['basis']} | {r['factor']} | {r['fco_mpa']:.2f} | {r['fcc_mpa']:.2f} | {r['eps_cc']:.5f} | {r['eps_cu']:.5f} | {r['tangent_ratio']:.3f} |" for r in d["expected_strength"]]
    out += ["", "First-yield EI/(Ec Ig), 1100 mm column, fixed real axial force (1.0 D + 1.0 L rebuild, approximate):", "",
            "| Factor | f'c (MPa) | Axial (kN) | Core case | EI/(Ec Ig) |", "|---|---|---|---|---|"]
    out += [f"| {r['factor']} | {r['fco_mpa']:.1f} | {r['axial_kN']:.0f} | {r['core_case']} | {r['ratio_first_yield']:.3f} |" for r in d["expected_strength_stiffness"]]
    out += ["", "## Grade table (one input drives all of these; 1100 mm column, k = 0.6, axial ratio 0.3 f'c Ag)", "",
            "| Grade | fck cube | f'c (0.8 fck) | Ec (IS 456) | fctm | eps_c1 EN 1992-2004 / MC2010 / EN 1992-2023 (not applied) | f'cc | eps_cc | eps_cu | Concrete01 tangent ratio | EI/(Ec Ig) unconfined | EI/(Ec Ig) confined |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    out += [f"| {r['grade']} | {r['fck_cube_mpa']:.0f} | {r['fc_cylinder_mpa']:.1f} | {r['Ec_mpa']:.0f} | {r['fctm_mpa']:.2f} | {r['eps_c1_en1992']:.5f} / {r['eps_c1_mc2010']:.5f} / {r['eps_c1_en2023']:.5f} | {r['fcc_mpa']:.1f} | {r['eps_cc']:.5f} | {r['eps_cu']:.5f} | {r['tangent_ratio']:.3f} | {r['EI_ratio_unconfined_P0p3']:.3f} | {r['EI_ratio_confined_P0p3']:.3f} |" for r in d["grade_table"]]
    w = d["wall_boundary"]
    out += ["", f"## C12 wall boundary-element confinement estimate (ASSUMED detailing; M45 wall, {WALL['thickness_mm']:.0f} mm, f'co {w['building_wall_fco_mpa']:.1f} MPa)", "",
            "| Case | Boundary length (mm) | Hoop (mm) @ spacing | Bars | k_e | f'cc/f'co | eps_cc/eps_co | eps_cu k 0.6 | eps_cu k 1.4 |", "|---|---|---|---|---|---|---|---|---|"]
    out += [f"| {c['id']} | {c['boundary_length_mm']:.0f} | {c['hoop_mm']:.0f} @ {c['spacing_mm']:.0f} | {c['bars_per_side']} per side of {c['bar_mm']:.0f} mm | {c['ke']:.3f} | {c['fcc_over_fco']:.3f} | {c['eps_cc_over_eps_co']:.2f} | {c['eps_cu_k0p6']:.4f} | {c['eps_cu_k1p4']:.4f} |" for c in w["cases"]]
    out += ["", f"PEER 2015/12 B.3 specimen card for comparison: f'cc/f'co {w['peer_card']['fcc_over_fco']:.3f}, eps_cc/eps_co {w['peer_card']['eps_cc_over_eps_co']:.2f}; its unconfined strength is {w['peer_card']['unconfined_fc_mpa']:.1f} MPa against {w['building_wall_fco_mpa']:.1f} MPa for the building's M45 wall at 0.8 x 45.", "",
            "## Limits", "",
            "- The building wall boundary detailing (boundary length, bars, hoops) is not in the repository; the wall cases are assumptions for a parametric estimate, not a design and not an NBC 105:2025 or IS 13920 check. No value is applied to the building model, which uses the PEER web card only.",
            "- The 1.3 expected-strength factor is a PEER TBI recommendation for nonlinear analysis of new buildings; the project baseline stays nominal. Both are quantified here.",
            "- Hoop strain 0.06 is a design value from secondary sources; IS 1786:2008 minimum total elongation at maximum force was read only in secondary listings and not resolved per grade. A coupon test supersedes it.", ""]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(REPORT.parent))
    a = ap.parse_args(argv)
    d = build()
    base = Path(a.out_dir) / REPORT.name
    base.with_suffix(".json").write_text(json.dumps(d, indent=1), encoding="utf-8")
    base.with_suffix(".md").write_text(markdown(d), encoding="utf-8")
    print(json.dumps(summary(d), indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
