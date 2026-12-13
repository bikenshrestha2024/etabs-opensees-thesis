"""Lintel (spandrel) shear envelope from an ETABS 'Spandrel Forces' export, for provisional sizing.

[REF NBC105-2025 Annex A §5.5, pp.78–80, R10]
[REF docs/source/tools/lintel_shear_demand_from_etabs.py.md]
Reads the ETABS table (Story, Spandrel, Output Case, Case Type, Location, V2) with openpyxl, keeps the load combinations, takes the largest |V2| over both
ends and all combinations for each spandrel and storey, then reports combination stress, the earthquake threshold, the nominal strength Vn = Vu/0.87 for the hinge and the diagonal
area product Asd*sin(alpha) = Vu/(1.74 fy). The workbook itself is never copied or committed; only the derived envelope is written.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from components.sections import lintel_diagonal_design as L  # noqa: E402


def read_envelope(xlsx_path):
    import openpyxl
    workbook = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        rows = list(workbook["Spandrel Forces"].iter_rows(values_only=True))
    finally:
        workbook.close()
    from components.validation.etabs_wall_combinations import require_consistent_combinations
    require_consistent_combinations(rows)
    head = [str(c) for c in rows[1]]
    ix = {h: head.index(h) for h in ("Story", "Spandrel", "Output Case", "Case Type", "Location", "V2")}
    if str(rows[2][ix["V2"]]).strip().lower() != "kn":
        raise ValueError("Spandrel V2 must be in kN")
    env = defaultdict(lambda: [0.0, None])
    n = 0
    for r in rows[3:]:
        if not r[0] or r[ix["Case Type"]] != "Combination":
            continue
        n += 1
        v = abs(float(r[ix["V2"]]))
        if not math.isfinite(v):
            raise ValueError("Nonfinite spandrel V2")
        k = (r[ix["Story"]], r[ix["Spandrel"]])
        if v > env[k][0]:
            env[k] = [v, r[ix["Output Case"]]]
    if not env:
        raise ValueError("No combination rows in Spandrel Forces")
    return env, n


def build(env, *, fck_mpa, ln_m, depth_m, tw_m, fy_grades=(415.0, 500.0)):
    trig_v, trig_tau = L.trigger_shear_kN(fck_mpa=fck_mpa, ln_m=ln_m, depth_m=depth_m, tw_m=tw_m)
    out = []
    for (story, sp), (vu, case) in sorted(env.items(), key=lambda kv: (int("".join(c for c in kv[0][0] if c.isdigit()) or 0), kv[0][1])):
        row = dict(story=story, spandrel=sp, vu_kN=vu, governing_combination=case,
                   combination_stress_mpa=vu / (1000. * tw_m * depth_m),
                   tau_ve_mpa=None, diagonals_required=None, vn_nominal_kN=round(vu / L.PARTIAL_FACTOR, 1))
        for fy in fy_grades:
            row[f"asd_sin_alpha_mm2_fy{int(fy)}"] = round(vu * 1000.0 / (L.ASD_COEFF * fy), 0)
        out.append(row)
    return dict(trigger_tau_mpa=round(trig_tau, 3), trigger_shear_kN=round(trig_v, 1), geometry=dict(ln_m=ln_m, depth_m=depth_m, tw_m=tw_m, fck_mpa=fck_mpa),
                n=len(out), n_above_trigger=None, lintels=out,
                n_combination_above_threshold=sum(r["vu_kN"] > trig_v for r in out),
                status="COMBINATION_ENVELOPE_ONLY_EARTHQUAKE_STRESS_AND_FACTORS_UNVERIFIED")


BAR_DIAMETERS_MM = (16, 20, 25, 28, 32)
MIN_BARS_PER_GROUP = L.MIN_BARS_PER_GROUP


def propose_bars(asd_mm2):
    """Fewest-bars choice (even count >= 4, at most 16) from BAR_DIAMETERS_MM covering asd_mm2; ties go to the smaller diameter; None if nothing fits."""
    best = None
    for dia in BAR_DIAMETERS_MM:
        if dia < L.MIN_DIAMETER_MM:
            continue
        area = math.pi * dia * dia / 4.0
        n = max(MIN_BARS_PER_GROUP, 2 * math.ceil(asd_mm2 / area / 2.0))
        if n <= 16 and (best is None or n < best[0]):
            best = (n, dia, n * area)
    return best


def add_schedule(res, *, alpha_deg, fy_mpa):
    """Add a PROPOSED diagonal bar schedule for every lintel (including those below the trigger): Asd = Vu/(1.74 fy sin alpha) per diagonal group."""
    for r in res["lintels"]:
        asd = L.diagonal_area_mm2(r["vu_kN"], fy_mpa, alpha_deg)
        r["asd_per_group_mm2"] = round(asd, 0)
        pb = propose_bars(asd)
        r["proposed_bars_per_group"] = f"{pb[0]}-D{pb[1]}" if pb else "DOES_NOT_FIT_16_BARS_REVISE_SECTION"
        r["proposed_area_mm2"] = round(pb[2], 3) if pb else None
        resistance = L.diagonal_shear_resistance_kN(pb[2], fy_mpa, alpha_deg) if pb else None
        r["proposed_shear_resistance_kN"] = round(resistance, 3) if resistance else None
        r["combination_to_proposed_resistance"] = round(r["vu_kN"] / resistance, 6) if resistance else None
        r["installed_shear_resistance_kN"] = None
    res["schedule_basis"] = dict(min_diameter_mm=L.MIN_DIAMETER_MM,
                                 design_confinement_spacing_mm=L.MAX_CONFINEMENT_SPACING_MM,
                                 max_confinement_spacing_mm=L.MAX_CONFINEMENT_SPACING_MM,
                                 anchorage_factor=L.ANCHORAGE_FACTOR, alpha_deg=alpha_deg, fy_mpa=fy_mpa, status="PROPOSED_UNREVIEWED_ASSUMED_ALPHA_AND_FY_ENGINEER_MUST_CHECK_FIT_ANCHORAGE_CONFINEMENT",
                                 min_bars_per_group=MIN_BARS_PER_GROUP, bar_diameters_mm=list(BAR_DIAMETERS_MM))
    res["n_not_fitting"] = sum(1 for r in res["lintels"] if r["proposed_bars_per_group"].startswith("DOES_NOT"))
    return res


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("spandrel_xlsx", type=Path)
    p.add_argument("--out-json", type=Path, required=True)
    p.add_argument("--out-csv", type=Path)
    p.add_argument("--model-data", type=Path, help="Matching assembled model data JSON for hinge sizing")
    p.add_argument("--expect-outrigger-storey", type=int, nargs="+", help="Storey or storeys of the ETABS case")
    p.add_argument("--fck", type=float, default=55.8)
    p.add_argument("--ln", type=float, default=2.0)
    p.add_argument("--depth", type=float, default=1.5)
    p.add_argument("--tw", type=float, default=0.6)
    p.add_argument("--alpha-deg", type=float, default=33.0, help="assumed diagonal angle: atan((D - 2 x 100 mm)/ln) = 33 deg for 100 mm bar-centre cover")
    p.add_argument("--fy", type=float, default=500.0, help="candidate diagonal steel yield strength in MPa")
    a = p.parse_args(argv)
    from components.model.input_identity import input_identity, verify_expected_outrigger_storeys
    from components.shared.file_hashing import sha256_file
    if bool(a.model_data) != bool(a.expect_outrigger_storey):
        p.error("Supply --model-data and --expect-outrigger-storey together for a model-bound envelope.")
    paths = [f.resolve() for f in (a.model_data, a.spandrel_xlsx, a.out_json, a.out_csv) if f]
    if len(set(paths)) != len(paths):
        p.error("Use distinct workbook, model data, JSON and CSV paths.")
    evidence = {"source_workbook_sha256": sha256_file(a.spandrel_xlsx)}
    if a.model_data:
        import hashlib
        raw = a.model_data.read_bytes()
        case = verify_expected_outrigger_storeys(input_identity(json.loads(raw)), a.expect_outrigger_storey)
        evidence.update(input_identity=case, model_data_sha256=hashlib.sha256(raw).hexdigest())
    env, n = read_envelope(a.spandrel_xlsx)
    if sha256_file(a.spandrel_xlsx) != evidence["source_workbook_sha256"]:
        raise ValueError("Spandrel workbook changed during extraction")
    res = build(env, fck_mpa=a.fck, ln_m=a.ln, depth_m=a.depth, tw_m=a.tw)
    res.update(evidence, source_rows_combination=n)
    add_schedule(res, alpha_deg=a.alpha_deg, fy_mpa=a.fy)
    a.out_json.write_text(json.dumps(res, indent=1), encoding="utf-8")
    if a.out_csv:
        with a.out_csv.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(res["lintels"][0]), lineterminator="\n")
            w.writeheader(); w.writerows(res["lintels"])
    print(f"{res['n']} combination envelopes. Earthquake stress unknown. "
          f"{res['n_not_fitting']} exceed the 16-bar candidate schedule.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
