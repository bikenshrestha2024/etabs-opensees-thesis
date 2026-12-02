"""Effective flexural stiffness of the repo's RC fiber sections vs PEER TBI 2017 Table 4-3.

[REF L046 PEER TBI 2017 Table 4-3 (effective stiffness); L031 Mander et al. 1988;
OpenSees documentation: zeroLengthSection, Concrete01, Concrete04, Steel02]

Runs a monotonic moment-curvature analysis (zeroLengthSection, axial load first, then curvature control)
on the sections built by ``components.sections.definitions`` with the research-baseline materials, and
reports EI_eff / (Ec Ig). Two EI measures: the secant to first yield of the tension bars (the Priestley
effective stiffness, My'/phi_y') and the secant at the nominal moment (extreme concrete strain 0.004 or
steel strain 0.015, whichever comes first). Ec is shown two ways: IS 456 5000 sqrt(fck) and the Concrete01
fiber tangent 2 f'c / eps_c0. Gross Ig only.

This compares a monotonic section calculation with a design-guideline stiffness table. It is not a
validation of the building model and not an acceptance result. Axial load ratios are swept (0 to 0.3) and
also taken from the building's own columns: median, 90th percentile and maximum compression of a
1.0 D + 1.0 L gravity solve of a container rebuild (docs/validation/20261202_COLUMN_AXIAL_1D1L_REBUILT.json,
produced by tools/extract_column_axial_1d1l.py). That rebuild's applied total is 2.8 percent above the
user's primary run, so the loads are approximate.

Usage: python tools/compute_fiber_effective_stiffness.py [--out-dir docs/validation]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ops = None  # Native import is deferred; report readers need no solver.

from components.sections import definitions as defs  # noqa: E402
from components.sections.column_confinement_option import (  # noqa: E402
    is_column_key, literature_core_values, consistent_core_values,
    consistent_unconfined_core_values,
)

EPS_STEEL_NOMINAL = 0.015
EPS_CONCRETE_NOMINAL = 0.004
STEEL = dict(fy_rebar_mpa=500.0, E0_mpa=200000.0, steel_b=0.01, steel_R0=20.0, steel_cR1=0.925, steel_cR2=0.15)
# PEER TBI 2017 Table 4-3 (read 2026-12-02): flexural effective stiffness, MCER level, fraction of Ec Ig
TBI_MCER = {"column": 0.7, "beam": 0.3, "wall_in_plane": 0.35}
AXIAL_EVIDENCE = ROOT / "docs" / "validation" / "20261202_COLUMN_AXIAL_1D1L_REBUILT.json"
SECTION_NAMES = {"RC_COLUMN_1100x1100_FIBER": "Col 1100*1100", "RC_COLUMN_1250x1250_FIBER": "Col 1250*1250"}
REAL_LOAD_STATS = ("median_kN", "p90_kN", "max_kN")


def real_axial_stats() -> dict:
    """Per-section compression statistics from the stored 1.0 D + 1.0 L gravity solve (see AXIAL_EVIDENCE)."""
    return json.loads(AXIAL_EVIDENCE.read_text(encoding="utf-8"))


def _bases() -> dict:
    cover = json.loads((ROOT / "Material_Catalog" / "Official_Concrete01.json").read_text(encoding="utf-8-sig"))["parameters"]
    return {"M30_BASELINE_24MPa": 24.0, "PRIMER_5KSI": abs(float(cover["fpc_MPa"]))}


def _prepare(key: str, fco: float, case: str) -> dict:
    q = dict(defs.RC_SECTION_CONFIG[key])
    q.update(cover_fc_mpa=fco, core_fcc_mpa=fco, cover_epsc0=-0.002, core_epsc0=-0.002, cover_fcu_mpa=0.0,
             core_fpcu_mpa=0.0, cover_epsU=-0.006, core_epsU=-0.006, **STEEL)
    legacy = ("UNCONFINED", "CONFINED_CONCRETE01", "CONFINED_CONCRETE04")
    matched = ("UNCONFINED_CONSISTENT", "CONSISTENT_CONCRETE01", "CONSISTENT_CONCRETE04")
    if case not in legacy + matched:
        raise ValueError(f"Unknown fiber stiffness case {case!r}")
    if not is_column_key(key) and case != "UNCONFINED":
        raise ValueError("Confinement sensitivity applies only to column sections")
    if case in matched:
        lit = (consistent_unconfined_core_values(q) if case == "UNCONFINED_CONSISTENT"
               else consistent_core_values(q, ecu_coefficient=0.6))
        q.update({k: lit[k] for k in ("core_fcc_mpa", "core_epsc0", "core_fpcu_mpa", "core_epsU", "core_patch_boundary")})
        if case == "CONSISTENT_CONCRETE04":
            q.update(core_model="Concrete04", core_Ec_mpa=lit["core_Ec_mpa"])
    elif case != "UNCONFINED":
        lit = literature_core_values(q, fco_mpa=fco, fyh_mpa=500.0, ecu_coefficient=0.6)
        q.update({k: lit[k] for k in ("core_fcc_mpa", "core_epsc0", "core_fpcu_mpa", "core_epsU")})
        if case == "CONFINED_CONCRETE04":
            q.update(core_model="Concrete04", core_Ec_mpa=lit["core_Ec_mpa"])
    return q


def _moment_curvature(build, axial_kn: float, dof: int, curv_max: float, steps: int, bar_probe=None):
    global ops
    if ops is None:
        import openseespy.opensees as ops
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0, 0, 0)
    ops.node(2, 0, 0, 0)
    ops.fix(1, 1, 1, 1, 1, 1, 1)
    tag = build()
    ops.element("zeroLengthSection", 1, 1, 2, tag)
    fixes = [1, 1, 1, 1, 1, 1]
    fixes[0] = 0
    fixes[dof - 1] = 0
    ops.fix(2, *fixes)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, -axial_kn, 0, 0, 0, 0, 0)
    ops.constraints("Plain"); ops.numberer("Plain"); ops.system("BandGeneral")
    ops.test("NormDispIncr", 1e-10, 60); ops.algorithm("Newton")
    ops.integrator("LoadControl", 0.1); ops.analysis("Static")
    if ops.analyze(10) != 0:
        raise RuntimeError("axial load step failed")
    ops.loadConst("-time", 0.0)
    ops.timeSeries("Linear", 2)
    ops.pattern("Plain", 2, 2)
    load = [0.0] * 6
    load[dof - 1] = 1.0
    ops.load(2, *load)
    ops.integrator("DisplacementControl", 2, dof, curv_max / steps)
    ops.analysis("Static")
    curve = []
    for _ in range(steps):
        if ops.analyze(1) != 0:
            ops.algorithm("ModifiedNewton")
            if ops.analyze(1) != 0:
                break
            ops.algorithm("Newton")
        f = ops.eleResponse(1, "section", "force")
        d = ops.eleResponse(1, "section", "deformation")
        kappa = abs(d[1 if dof == 6 else 2])
        moment = abs(f[1 if dof == 6 else 2])
        eps0 = d[0]
        curve.append((kappa, moment, eps0, bar_probe() if bar_probe else None))
    return curve


def _interp(x0, y0, x1, y1, x):
    return y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def stiffness_from_curve(curve, depth_m: float, eps_y: float):
    """Return first-yield and nominal-moment points from a (kappa, M, eps0, max_bar_strain) curve."""
    first = nominal = None
    prev = None
    for k, m, e0, bar in curve:
        eps_c = e0 - k * depth_m / 2.0          # extreme compression fibre strain (negative)
        eps_s = bar
        if first is None and eps_s is not None and eps_s >= eps_y and prev is not None:
            pk, pm, _, pbar = prev
            t = (eps_y - pbar) / (eps_s - pbar)
            first = (pk + t * (k - pk), pm + t * (m - pm))
        hit = (eps_s is not None and eps_s >= EPS_STEEL_NOMINAL) or (-eps_c >= EPS_CONCRETE_NOMINAL)
        if nominal is None and hit and prev is not None:
            nominal = (k, m)
        prev = (k, m, e0, eps_s)
    return first, nominal


def run_case(key: str, basis: str, fco: float, case: str, p_ratio: float, dof: int, load_label: str = "SWEEP") -> dict:
    q = _prepare(key, fco, case)
    saved = dict(defs.RC_SECTION_CONFIG[key])
    defs.RC_SECTION_CONFIG[key] = q
    try:
        y_ext, z_ext = q["width_mm"], q["depth_mm"]       # _define_rc: y extent = width_mm, z extent = depth_mm
        depth_mm, breadth_mm = (y_ext, z_ext) if dof == 6 else (z_ext, y_ext)
        ig = breadth_mm / 1000.0 * (depth_mm / 1000.0) ** 3 / 12.0
        ag = y_ext * z_ext / 1.0e6
        axial = p_ratio * fco * 1000.0 * ag                 # kN (MPa x 1000 = kPa)
        n = int(q["bars_per_side"])
        offset = q["cover_mm"] + q["tie_diameter_mm"] + q["bar_diameter_mm"] / 2.0
        coord = (y_ext / 2.0 - offset) / 1000.0 if dof == 6 else (z_ext / 2.0 - offset) / 1000.0
        other = (z_ext / 2.0 - offset) / 1000.0 if dof == 6 else (y_ext / 2.0 - offset) / 1000.0
        probes = []
        for sign in (1.0, -1.0):                       # tension may be on either face of the bending depth
            for j in range(n):
                along = -other + 2 * other * j / (n - 1)
                probes.append((sign * coord, along) if dof == 6 else (along, sign * coord))

        def build():
            info = defs._define_rc(ops, key, "kN-m")
            return info["section_tag"]

        def bar_probe():
            return max(ops.eleResponse(1, "section", "fiber", yy, zz, int(q["rebar_tag"]), "stressStrain")[1] for yy, zz in probes)

        eps_y = q["fy_rebar_mpa"] / q["E0_mpa"]
        curve = _moment_curvature(build, axial, dof, 0.12, 600, bar_probe)
        first, nominal = stiffness_from_curve(curve, depth_mm / 1000.0, eps_y)
    finally:
        defs.RC_SECTION_CONFIG[key] = saved
    ec_is = 5000.0 * math.sqrt(fco) * 1000.0
    ec_tan = 2.0 * fco / 0.002 * 1000.0
    out = {"section": key, "strength_basis": basis, "fco_mpa": round(fco, 3), "core_case": case, "axial_ratio": p_ratio, "load_label": load_label,
           "bending_depth_mm": depth_mm, "axial_kN": round(axial, 1), "steps_completed": len(curve),
           "Ig_m4": ig, "Ec_IS456_kPa": ec_is, "Ec_tangent_kPa": ec_tan}
    kind = "column" if is_column_key(key) else "beam"
    out["tbi_mcer_fraction"] = TBI_MCER[kind]
    if first:
        out.update(phi_y1=first[0], M_y1_kNm=first[1], EI_first_yield=first[1] / first[0],
                   ratio_first_yield_IS456=first[1] / first[0] / (ec_is * ig), ratio_first_yield_tangent=first[1] / first[0] / (ec_tan * ig))
    if nominal:
        out.update(phi_n=nominal[0], M_n_kNm=nominal[1], EI_secant_at_Mn=nominal[1] / nominal[0],
                   ratio_Mn_secant_IS456=nominal[1] / nominal[0] / (ec_is * ig), ratio_Mn_secant_tangent=nominal[1] / nominal[0] / (ec_tan * ig))
    return out


def elastic_check(e_mpa: float = 30000.0, b: float = 0.6, h: float = 0.8) -> dict:
    """Machinery check: an elastic fiber section must return E Ig."""
    def build():
        ops.uniaxialMaterial("Elastic", 1, e_mpa * 1000.0)
        ops.section("Fiber", 1, "-GJ", 1.0e6)
        ops.patch("rect", 1, 40, 20, -h / 2, -b / 2, h / 2, b / 2)
        return 1
    curve = _moment_curvature(build, 0.0, 6, 1.0e-3, 4)
    k, m = curve[-1][0], curve[-1][1]
    exact = e_mpa * 1000.0 * b * h ** 3 / 12.0
    return {"EI_numeric": m / k, "EI_exact": exact, "relative_error": abs(m / k - exact) / exact}


def build() -> dict:
    runs = []
    axial = real_axial_stats()
    for basis, fco in _bases().items():
        for key in defs.RC_SECTION_CONFIG:
            if not key.startswith("RC_"):
                continue
            if is_column_key(key):
                for case in ("UNCONFINED", "CONFINED_CONCRETE01", "CONFINED_CONCRETE04"):
                    for pr in (0.0, 0.1, 0.2, 0.3):
                        runs.append(run_case(key, basis, fco, case, pr, 6))
                    ag = defs.RC_SECTION_CONFIG[key]["width_mm"] * defs.RC_SECTION_CONFIG[key]["depth_mm"] / 1.0e6
                    for stat in REAL_LOAD_STATS:
                        p_kn = axial["stats_by_section"][SECTION_NAMES[key]][stat]
                        runs.append(run_case(key, basis, fco, case, round(p_kn / (fco * 1000.0 * ag), 4), 6, "REAL_" + stat[:-3]))
            else:
                for dof in (6, 5):
                    runs.append(run_case(key, basis, fco, "UNCONFINED", 0.0, dof))
    return {"status": "SECTION_CALCULATION_NOT_VALIDATION", "tbi_table_4_3_mcer_fraction": TBI_MCER,
            "axial_evidence": {"file": AXIAL_EVIDENCE.name, "label": axial["label"], "applied_total_kN": axial["applied_total_kN"],
                               "contract_primary_run_total_kN": axial["contract_primary_run_total_kN"]},
            "elastic_machinery_check": elastic_check(), "runs": runs}


def _fmt(x):
    return "n/a" if x is None else f"{x:.2f}"


def summary(data: dict) -> dict:
    """Headline numbers used by the markdown and by the concrete parameter register."""
    runs = data["runs"]
    col = [r for r in runs if r["section"].startswith("RC_COLUMN") and "ratio_first_yield_IS456" in r and r["load_label"] == "SWEEP"]
    real = [r for r in runs if r["load_label"].startswith("REAL_") and "ratio_first_yield_IS456" in r]
    beam = [r for r in runs if r["section"].startswith("RC_BEAM") and "ratio_first_yield_IS456" in r]

    def at(case, key="RC_COLUMN_1100x1100_FIBER", basis="M30_BASELINE_24MPa", p=0.3):
        return next(r for r in runs if (r["section"], r["strength_basis"], r["core_case"], r["axial_ratio"]) == (key, basis, case, p))["ratio_first_yield_IS456"]

    u, c1, c4 = at("UNCONFINED"), at("CONFINED_CONCRETE01"), at("CONFINED_CONCRETE04")
    return {"column_fy_min": min(r["ratio_first_yield_IS456"] for r in col), "column_fy_max": max(r["ratio_first_yield_IS456"] for r in col),
            "beam_fy_min": min(r["ratio_first_yield_IS456"] for r in beam), "beam_fy_max": max(r["ratio_first_yield_IS456"] for r in beam),
            "real_fy_min": min(r["ratio_first_yield_IS456"] for r in real), "real_fy_max": max(r["ratio_first_yield_IS456"] for r in real),
            "real_ratio_min": min(r["axial_ratio"] for r in real), "real_ratio_max": max(r["axial_ratio"] for r in real),
            "fy_unconfined_p03": u, "fy_confined_concrete01_p03": c1, "fy_confined_concrete04_p03": c4,
            "concrete01_vs_unconfined": c1 / u, "concrete04_vs_unconfined": c4 / u}


def markdown(data: dict) -> str:
    sm = summary(data)
    out = ["# Fiber-section effective stiffness vs PEER TBI 2017 Table 4-3 (2026-12-02)", "",
           "**Status:** `SECTION_CALCULATION_NOT_VALIDATION`. Monotonic moment-curvature of the repo's RC fiber sections with the research-baseline "
           "materials, compared with the TBI 2017 flexural effective stiffness for MCER analysis (columns 0.7, beams 0.3 of Ec Ig). "
           "The measure is the first-yield secant EI = My1 / phi_y1 (the Priestley effective stiffness), divided by Ec Ig with gross Ig and "
           "Ec = IS 456 5000 sqrt(fck). The secant at nominal moment (in the JSON) includes post-yield softening and is not comparable to the table. "
           "This does not validate the building model. Axial ratios are swept (0 to 0.3) and also taken from the building's own columns "
           "(median, 90th percentile and maximum compression of a 1.0 D + 1.0 L gravity solve of a container rebuild; see Axial load source).", "",
           f"**Machinery check (elastic section, must equal E Ig):** relative error {data['elastic_machinery_check']['relative_error']:.1e}.", "",
           "## Axial load source", "",
           f"Real axial loads: `{data['axial_evidence']['file']}`, label `{data['axial_evidence']['label']}`. Full gravity 1.0 D + 1.0 L (not the NBC 105:2025 Table 5-1 seismic weight), "
           f"32 physical supports. Applied total {data['axial_evidence']['applied_total_kN']:.2f} kN against {data['axial_evidence']['contract_primary_run_total_kN']:.2f} kN in the "
           "user's primary run: the rebuild uses default assembler policies (gross beam length), so column forces are approximate. Solver PASS is a total-reaction "
           "balance only, not native acceptance and not a per-joint ETABS comparison.", "",
           "## Headline", "",
           f"- Columns: EI/(Ec Ig) from {sm['column_fy_min']:.2f} to {sm['column_fy_max']:.2f} over swept axial ratios 0 to 0.3, against TBI 0.7.",
           f"- Columns at the building's own axial loads (P/(f'c Ag) {sm['real_ratio_min']:.2f} to {sm['real_ratio_max']:.2f}, all cases and both strength bases): "
           f"{sm['real_fy_min']:.2f} to {sm['real_fy_max']:.2f}.",
           f"- Beams (zero axial load): {sm['beam_fy_min']:.2f} to {sm['beam_fy_max']:.2f}, against TBI 0.3.",
           "- The fibers have no concrete tension, so the section is cracked from the first load step. Low reinforcement ratios (about 0.5 to 0.65 percent in the "
           "column templates) and the curved Concrete01 compression law at first yield lower the ratio further. TBI's table is a design value with a different basis, so a "
           "lower fiber value is a prompt to check the model, not proof that it is wrong.",
           f"- Confined-core artifact, 1100 mm column, P = 0.3 f'c Ag, 24 MPa: Concrete01 confined core gives {sm['fy_confined_concrete01_p03']:.2f} against "
           f"{sm['fy_unconfined_p03']:.2f} unconfined ({(sm['concrete01_vs_unconfined'] - 1) * 100:+.0f} percent), although confinement should not soften the elastic range. "
           f"The Concrete04 core gives {sm['fy_confined_concrete04_p03']:.2f} ({(sm['concrete04_vs_unconfined'] - 1) * 100:+.0f} percent).", "",
           "## Columns", "", "FY = first-yield secant ratio with Ec = IS 456; FYt = same with Ec = Concrete01 tangent 2 f'c / eps_c0.", "",
           "| Section | Strength basis | Core case | Load | P/(f'c Ag) | FY | FYt | TBI |", "|---|---|---|---|---|---|---|---|"]
    for r in data["runs"]:
        if r["section"].startswith("RC_COLUMN"):
            out.append(f"| {r['section']} | {r['strength_basis']} | {r['core_case']} | {r['load_label']} | {r['axial_ratio']} | "
                       f"{_fmt(r.get('ratio_first_yield_IS456'))} | {_fmt(r.get('ratio_first_yield_tangent'))} | {r['tbi_mcer_fraction']} |")
    out += ["", "## Beams (zero axial load), both bending axes", "",
            "The repo's section definition puts width_mm along local y and depth_mm along local z, so which axis is the strong axis depends on element "
            "orientation in the building model, which this check did not inspect.", "",
            "| Section | Strength basis | Bending depth (mm) | FY | FYt | TBI |", "|---|---|---|---|---|---|"]
    for r in data["runs"]:
        if r["section"].startswith("RC_BEAM"):
            out.append(f"| {r['section']} | {r['strength_basis']} | {r['bending_depth_mm']} | "
                       f"{_fmt(r.get('ratio_first_yield_IS456'))} | {_fmt(r.get('ratio_first_yield_tangent'))} | {r['tbi_mcer_fraction']} |")
    out += ["", "## Limits", "",
            "- Monotonic loading, gross Ig, no shear or bar-slip flexibility, no strain hardening beyond Steel02 b = 0.01.",
            "- Some runs stop before 600 steps when Newton fails past large curvature; first yield was found in every listed row.",
            "- The TBI value is read from PEER Report 2017/06 Table 4-3; its intended use (elastic segments between hinges, member type, axial load) was not studied here."]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(ROOT / "docs" / "validation"))
    a = ap.parse_args()
    data = build()
    out = Path(a.out_dir)
    (out / "20261202_FIBER_EFFECTIVE_STIFFNESS_VS_TBI.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    (out / "20261202_FIBER_EFFECTIVE_STIFFNESS_VS_TBI.md").write_text(markdown(data), encoding="utf-8")
    print(f"runs={len(data['runs'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
