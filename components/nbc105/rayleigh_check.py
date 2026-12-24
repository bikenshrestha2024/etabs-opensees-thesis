"""Rayleigh period of NBC 105:2025 for one saved model, floor by floor.

It needs no assistant and takes less than a minute per limit state:

    python -m components.nbc105.rayleigh_check "<export>"

One Excel file holds the floor table of both directions with live formulas. One CSV per direction can be loaded in the
NBC 105 §5 window for a hand check. A matching period is not design acceptance.

[REF NBC105-2025 §§5.1, 5.1.1–5.1.3, printed pp. 28–30]
[REF docs/source/components/nbc105/rayleigh_check.py.md]
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import json
import math
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from components.nbc105.clause_05_dynamic_characteristics import (
    SHEAR_WALL_KT_NUMERATOR, adopted_period_s, empirical_period_s, rayleigh_period_s,
)
from components.nbc105.constants import GRAVITY_M_S2

AXES = ("X", "Y")
FOLDER = Path("09_SOFTWARE_DIAGNOSTICS") / "Rayleigh_Check"
COLUMNS = ("Storey", "Height m", "Wi kN", "Fi kN", "di m", "Wi di² kN m²", "Fi di kN m")
TOLERANCE = 1e-3
CLAUSES = "NBC 105:2025 §5.1.1 Eq. 5.1(1), printed p. 28 · §5.1.2, printed p. 29 · §5.1.3, printed p. 30"


def floor_rows(stories, displacements):
    """One row per floor with both products of the quotient.

    [REF NBC105-2025 §5.1.1, printed p. 28] Wi is the seismic weight, Fi the lateral force and di the elastic
    displacement of the centre of mass without torsion.
    [REF docs/source/components/nbc105/rayleigh_check.py.md]
    """
    return [dict(zip(COLUMNS, (int(s["story_number"]), float(s["height_m"]), w := float(s["seismic_weight_kN"]),
                               f := float(s["lateral_force_kN"]), float(d), w * d * d, f * d)))
            for s, d in zip(stories, displacements, strict=True)]


def review(rows, *, height_m, aw_m2):
    """Rayleigh, empirical and used period. The shorter of Rayleigh and 1.25 × empirical is used.

    [REF NBC105-2025 §§5.1, 5.1.1–5.1.3, printed pp. 28–30]
    [REF docs/source/components/nbc105/rayleigh_check.py.md]
    """
    rayleigh = rayleigh_period_s(*([row[key] for row in rows] for key in ("Wi kN", "di m", "Fi kN")))
    empirical = empirical_period_s(height_m, "concrete shear-wall", aw_m2)
    period = adopted_period_s(empirical, rayleigh)
    return dict(height_m=float(height_m), aw_m2=float(aw_m2), rayleigh_s=rayleigh, empirical_s=empirical,
                limit_s=period["amplified_s"], adopted_s=period["adopted_s"],
                governs="Rayleigh" if rayleigh <= period["amplified_s"] else "1.25 × empirical")


def held_displacements(ops, forces, tied, dof, supports):
    """Centre-of-mass displacement of every floor with its twist held at zero.

    ``forces`` holds the storey force at each diaphragm master and ``tied`` the floor nodes of that master.

    [REF NBC105-2025 §5.1.1, printed p. 28] "ignoring the effects of torsion"
    [REF docs/source/components/nbc105/rayleigh_check.py.md]
    """
    from components.nbc105.linear_foundation_combinations import _STATIC_TAG, _clean_state

    _clean_state(ops)
    ops.timeSeries("Linear", _STATIC_TAG)
    ops.pattern("Plain", _STATIC_TAG, _STATIC_TAG)
    for master, force in forces.items():
        load = [0.0] * 6
        load[dof - 1] = force
        ops.load(master, *load)
        ops.sp(master, 6, 0.0)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    if ops.analyze(1):
        raise RuntimeError("The first-order OpenSees solve failed.")
    ops.reactions()
    base, total = math.fsum(ops.nodeReaction(n, dof) for n in supports), math.fsum(forces.values())
    if not abs(base + total) <= 1e-6 * abs(total):
        raise RuntimeError(f"Base reaction {base:.3f} kN does not balance the storey forces {total:.3f} kN.")
    result = []
    for master in forces:
        moves = [ops.nodeDisp(n, dof) for n in tied[master]]
        if max(abs(ops.nodeDisp(n, 6)) for n in tied[master]) > 1e-9 or max(moves) - min(moves) > 1e-8:
            raise RuntimeError(f"Floor {master} still twists.")
        result.append(math.fsum(moves) / len(moves))
    return result


def write_floors(path, rows):
    """[REF docs/source/components/nbc105/rayleigh_check.py.md]"""
    with Path(path).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return Path(path)


def read_floors(path):
    """Height and (Wi, di, Fi) rows of a saved table, for the §5 window. [REF docs/source/components/nbc105/rayleigh_check.py.md]"""
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or not set(COLUMNS) <= set(rows[0]):
        raise ValueError(f"{Path(path).name} is not a floor table of the Rayleigh check.")
    return dict(height_m=max(float(r["Height m"]) for r in rows),
                rows=[(float(r["Wi kN"]), float(r["di m"]), float(r["Fi kN"])) for r in rows])


def write_workbook(path, axes, *, state):
    """One sheet per direction. Column B holds formulas, column C the program's own values.

    [REF docs/source/components/nbc105/rayleigh_check.py.md]
    """
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    book = Workbook()
    book.remove(book.active)
    bold, head = Font(name="Arial", bold=True), PatternFill("solid", fgColor="DCE6EC")
    for axis, data in axes.items():
        sheet = book.create_sheet(axis)
        first, last = 14, 13 + len(data["floors"])
        lines = [
            (f"Rayleigh period · {state} · direction {axis}",), (CLAUSES,), ("Quantity", "Formula", "Program"),
            ("Height H, m", data["height_m"]), ("Wall area Aw, m²", data["aw_m2"]), ("g, m/s²", GRAVITY_M_S2),
            ("Rayleigh period T1, s", f"=2*PI()*SQRT(SUM(F{first}:F{last})/(B6*SUM(G{first}:G{last})))", data["rayleigh_s"]),
            ("Empirical period, s", f"={SHEAR_WALL_KT_NUMERATOR}/SQRT(B5)*B4^0.75", data["empirical_s"]),
            ("1.25 × empirical, s", "=1.25*B8", data["limit_s"]),
            ("Period used, s", "=MIN(B7,B9)", data["adopted_s"]), ("Governs", data["governs"]), (), COLUMNS]
        lines += [(r["Storey"], r["Height m"], r["Wi kN"], r["Fi kN"], r["di m"], f"=C{i}*E{i}*E{i}", f"=D{i}*E{i}")
                  for i, r in enumerate(data["floors"], first)]
        for i, line in enumerate(lines, 1):
            for j, value in enumerate(line, 1):
                cell = sheet.cell(i, j, value)
                cell.font = bold if i in (1, 3, 10, 13) else Font(name="Arial")
                if i in (3, 13):
                    cell.fill, cell.alignment = head, Alignment(horizontal="left" if j == 1 else "right")
                elif i >= first:
                    cell.number_format = ("0", "0.00", "#,##0.0", "#,##0.0", "0.000000", "0.00000", "0.0000")[j - 1]
                elif 4 <= i <= 10 and j > 1:
                    cell.number_format = "0.0000"
        for column, width in zip("ABCDEFG", (26, 16, 14, 14, 14, 16, 14)):
            sheet.column_dimensions[column].width = width
        sheet.freeze_panes = "A14"
    book.save(path)
    return Path(path)


def saved_periods(folder, state, model_sha256, config_sha256):
    """Rayleigh periods of the newest saved ESM run of this same model, else nothing.

    [REF docs/source/components/nbc105/rayleigh_check.py.md]
    """
    found = Path(folder).glob(f"03_ESM/RUNS/LINEAR_FOUNDATION_{state}/*/*/02_RESULTS/Linear_Combination_Source.json")
    for path in sorted(found, key=lambda p: p.parents[1].name, reverse=True):
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if (data.get("model_sha256"), data.get("config_sha256")) == (model_sha256, config_sha256):
            return {axis: data["esm_axes"][axis]["rayleigh_s"] for axis in AXES}
    return {}


def run(source, output=None, *, state="ULS", site=None):
    """Solve both directions of one saved model and write the floor tables. Nothing in the export's model changes.

    [REF NBC105-2025 §5.1.1, printed p. 28] The storey forces are the ESM forces of §6.3 at the empirical period, as in
    the design run.
    [REF docs/source/components/nbc105/rayleigh_check.py.md]
    """
    import openseespy.opensees as ops
    from components.equivalent_static.calculation_and_gui import read_story_csv
    from components.equivalent_static.code_basis import calculate_esm
    from components.inputs.output_contract import atomic_json
    from components.model.assembly import build_complete_model
    from components.model.damper_hosts import hosts_for_case
    from components.model.load_case_purpose import require_seismic_build_report
    from components.model.run_all_checks import study_site_values
    from components.model.support_case_contract import require_runtime_support_case, solver_reaction_support_tags
    from components.nbc105.linear_foundation_combinations import _site_inputs
    from components.nonlinear_time_history.source_model_handoff import source_file_fingerprints, stage_existing_model_sources
    from components.ui.opensees_studio_case import load_case

    case = load_case(source)
    site, wall = _site_inputs(case, state, site or study_site_values(case.root) or None)
    stories = read_story_csv(case.root / "NBC105_ESM_Story_Weights_Assembled_V118.csv")
    groups = {int(g["master_tag"]): [int(n) for n in g["slave_node_tags"]] for g in case.payload["diaphragms"]}
    out = Path(output) if output else case.root / FOLDER / f"{datetime.now():%Y%m%d_%H%M%S}_{state}"
    out.mkdir(parents=True, exist_ok=False)
    fingerprint = source_file_fingerprints(case.root)
    environment = dict(OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE", OPENSEES_SUPPORT_CASE="PHYSICAL_32",
                       OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED", OPENSEES_GRAVITY_GUI_MODE="")
    before = {key: os.environ.get(key) for key in environment}
    axes = {}
    try:
        with TemporaryDirectory(prefix="nbc-rayleigh-") as tmp:
            local = Path(tmp) / "model"
            stage_existing_model_sources(case.root, local, expected_fingerprints=fingerprint)
            os.environ.update(environment)
            built = build_complete_model(local, mode="elastic", preload=False, limit_state=state, first_order=True,
                                         damper_hosts=hosts_for_case(case))
            require_seismic_build_report(built)
            require_runtime_support_case("PHYSICAL_32", built)
            supports = sorted(solver_reaction_support_tags(built, "PHYSICAL_32"))
            for dof, axis in enumerate(AXES, 1):
                height, area = wall["seismic_height_m"], wall["aw_candidate_m2"][axis]
                esm = calculate_esm(stories, period_s=empirical_period_s(height, "concrete shear-wall", area),
                                    soil_type=site["soil"], zoning_factor_z=site["Z"], importance_factor_i=site["I"],
                                    limit_state=state, r_mu=site["rmu"], omega_u=site["omegau"], omega_s=site["omegas"],
                                    diagnostic_reference=True)["stories"]
                forces = {int(s["master_node_tag"]): float(s["lateral_force_kN"]) for s in esm}
                rows = floor_rows(esm, held_displacements(ops, forces, groups, dof, supports))
                axes[axis] = dict(review(rows, height_m=height, aw_m2=area), floors=rows)
                write_floors(out / f"Rayleigh_{state}_{axis}.csv", rows)
    finally:
        ops.wipe()
        for key, value in before.items():
            os.environ.pop(key, None) if value is None else os.environ.__setitem__(key, value)
    if source_file_fingerprints(case.root) != fingerprint:
        raise ValueError("The selected export changed while the Rayleigh check was running.")
    saved, apart = saved_periods(case.root, state, case.model_sha256, case.config_sha256), []
    for axis, data in axes.items():
        other = saved.get(axis)
        data["saved_esm_rayleigh_s"] = other
        same = other is not None and math.isclose(data["rayleigh_s"], other, rel_tol=TOLERANCE)
        if other is not None and not same:
            apart.append(axis)
        note = "no saved ESM run of this model" if other is None else f"saved ESM run {other:.4f} s, {'agrees' if same else 'DIFFERS'}"
        print(f"[RESULT] Rayleigh {state} {axis}: T1 {data['rayleigh_s']:.4f} s · 1.25 × empirical {data['limit_s']:.4f} s · "
              f"used {data['adopted_s']:.4f} s ({data['governs']}) · {note}", flush=True)
    write_workbook(out / f"Rayleigh_{state}.xlsx", axes, state=state)
    atomic_json(out / "Rayleigh_Check.json", dict(state=state, clauses=CLAUSES, axes=axes, agrees=not apart,
                                                   model_sha256=case.model_sha256, config_sha256=case.config_sha256))
    print(f"[OUTPUT] {out}", flush=True)
    if apart:
        raise ValueError(f"The saved ESM period differs in {', '.join(apart)}. Run the load combinations again.")
    return axes


def main(argv=None):
    """Command line entry. [REF docs/source/components/nbc105/rayleigh_check.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("export", type=Path, nargs="+", help="Saved model folders, for example M0 M1")
    parser.add_argument("--state", choices=("ULS", "SLS"), nargs="+", help="Default: every limit state the model holds")
    parser.add_argument("--output", type=Path, help="New folder for the tables of one model and one limit state")
    parser.add_argument("--site", type=Path, help="JSON with soil, Z, I, rmu, omegau, omegas and optional wall areas")
    opts = parser.parse_args(argv)
    from components.inputs.project_workbooks import source_limit_state
    if opts.output and (len(opts.export) > 1 or len(opts.state or ()) != 1):
        parser.error("--output takes one model and one --state.")
    site, failed = json.loads(opts.site.read_text(encoding="utf-8")) if opts.site else None, False
    for export in opts.export:
        label = source_limit_state(export)[0]
        for state in opts.state or ([label] if label in ("ULS", "SLS") else ["ULS", "SLS"]):
            print(f"{export.name} {state}", flush=True)
            try:
                run(export, opts.output, state=state, site=site)
            except (OSError, RuntimeError, ValueError) as error:
                print(f"FAILED {export.name} {state}: {error}", flush=True)
                failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
