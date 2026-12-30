"""Excel, Word, figures and member checks of a finished nonlinear run whose bars came as a verified bar pack.

The report of a run reads the beams and columns from its bar design. A bar pack names every bar of every section instead.
``design_rows`` brings the pack into the form of a bar design, so the usual report works without a change of the run.
[REF docs/source/components/nonlinear_time_history/record_demands.py.md; IS 456:2000 38.1, 39.1, 40.2 and 40.4]

    python nonlinear_report.py <run folder> <results of check_trials> <report folder>
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

COVER = {"BEAM": 25., "COLUMN": 40.}
OUTER = 100.                       # mm, the bars of one face stand in at most this height


def frame_row(section):
    """One beam or column section of a pack: sizes in mm, stresses in MPa, moments in kN m."""
    from components.nbc105 import rc_section_design as rc

    kind, (width, depth, fck, link, pitch) = section["kind"], (float(section[k]) for k in ("width_mm", "depth_mm", "fck_MPa", "link_mm", "pitch_mm"))
    bars = [tuple(p) for p in json.loads(section["fibres_y_z_mm_area_mm2"])]
    faces = {}
    for name, sign in (("top", 1), ("bottom", -1)):
        half = [(sign * z, a) for _, z, a in bars if sign * z > 0]
        layer = [(z, a) for z, a in half if kind == "COLUMN" or z >= max(z for z, _ in half) - OUTER]
        area = sum(a for _, a in layer)
        faces[name] = depth / 2 + sum(z * a for z, a in layer) / area, area
    row = dict(fck_MPa=fck, depth_mm=depth, top_effective_mm=faces["top"][0], bottom_effective_mm=faces["bottom"][0], T_kNm=0.,
               hoops=dict(hoop_mm=link, spacing_mm=pitch, legs=int(section["legs_y"]), stress_limit_MPa=rc.table_20(fck),
                          concrete_MPa=min(rc.table_19(100 * a / (width * d), fck) for d, a in faces.values()),
                          provided_mm2_per_m=int(section["legs_y"]) * rc.bar_area(link) / pitch * 1e3),
               model_section=(kind, width, depth, fck, bars, *(float(section[k]) for k in ("cover_mm", "link_mm", "pitch_mm", "tie_bar_mm")),
                              int(section["legs_y"]), int(section["legs_z"])),
               curves=[rc.interaction(width, depth, [(depth / 2 + side * z, a) for _, z, a in bars], fck, float(section["fy_MPa"])) for side in (1, -1)])
    return dict(row, size_mm=width) if kind == "COLUMN" else dict(row, width_mm=width)


def design_rows(pack, results):
    """The pack with beam and column rows. ``results`` gives the highest linear use and its axial force."""
    from components.nbc105.rc_section_design import moment_capacity

    known = {(r["beam"], r["zone"]): r for r in (*results["beams"], *results["beams_present_bars"])}
    pressed = {r["segment"]: r for r in results["columns"]}
    held = {r["column"]: r for r in results["columns_present_bars"]}
    made = {name: frame_row(s) for name, s in pack["sections"].items()}
    beams, columns = [], []
    for part in pack["frame_map"]:
        row = {k: v for k, v in made[part["matched_id"]].items() if k != "curves"}
        curves = made[part["matched_id"]]["curves"]
        if part["kind"] == "COLUMN":
            segment, = part["indices"]
            force = pressed[segment]
            columns.append(dict(row, column=part["member"], segment=segment, z_m=force["z_m"], N_kN=force["N_kN"], use=held[part["member"]]["use"],
                                Mr_kNm=float(moment_capacity(curves[0], force["N_kN"]))))
        else:
            linear = known[part["member"], part["zone"]]
            hogging, sagging = (float(moment_capacity(c, 0.)) for c in curves)
            beams.append(dict(row, beam=part["member"], zone=part["zone"], segments=part["indices"], z_m=linear["z_m"], use=linear["use"],
                              Mr_hogging_kNm=hogging, Mr_sagging_kNm=sagging))
    headers = [dict({k: v for k, v in b.items() if k != "diagonal_hoops_mm"}, thickness_m=.6, depth_m=1.5) for b in pack["coupling_beams"]]
    return dict(pack, cover_mm=COVER, beams=beams, columns=columns, coupling_beams=headers)


def highest(rows):
    """The member with the highest use of every check, highest first."""
    best = {}
    for r in rows:
        if r["use"] > best.get(r["check"], dict(use=-1.))["use"]:
            best[r["check"]] = r
    return sorted(best.values(), key=lambda r: -r["use"])


def report(folder, results, target):
    from components.nonlinear_time_history import record_demands, report_tables, result_book, run_report

    folder, results = Path(folder), json.loads(Path(results).read_bytes())
    design = design_rows(json.loads((folder / "Reinforcement_Design.json").read_bytes()), results)
    report_tables._design = lambda run: design
    run = result_book.load_run(folder)
    made = run_report.build(folder, Path(target), run=run)
    rows = record_demands.member_rows(run, design)
    with (made / "Member_Checks.csv").open("w", encoding="utf-8", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(("check", "decides", "storey", "member", "demand", "limit", "unit", "use", "basis"))
        for r in highest(rows):
            c = record_demands.CHECKS[r["check"]]
            out.writerow((f"{c[0]}: {c[1]}", "no" if len(c) > 4 and c[4] else "yes", r["storey"], r["member"], f"{r['demand']:.6g}", f"{r['limit']:.6g}", c[2], f"{r['use']:.3f}", c[3]))
    return made


if __name__ == "__main__":
    print(report(*sys.argv[1:4]))
