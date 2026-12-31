"""Installed columns of finished short runs against plain and hoop-confined strength. No earthquake run starts here.

    python -B docs/validation/20261230_CONFINED_STRENGTH/confined_columns.py <outputs folder> <new result folder> [T3]

Without ``T3`` it reads the nine windows of the earlier buildings, with it the finished runs of the final sizes.

Each cage is bent in OpenSees with the materials of the nonlinear model, once with plain and once with confined concrete
(``member_strengths.bend``). The saved N, My and Mz of every column end are then compared with both.
``Grades.csv`` shows what M50, the highest grade of the project, would change against M45.
[REF ACI 318-25 §A.7.2.2(c), p. 624, §RA.10.2, p. 629, and §22.4.2, p. 440; Mander et al. (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804)]
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
AXIAL_KN = tuple(float(v) for v in (-5000, 0, 5000, 10000, 15000, 20000, 25000, 30000, 35000, 40000, 45000, 50000, 55000))
GRADES = 45., 50.


def axial_forces(section, fy=550.):
    """The forces at which a cage is bent, from 97 % of the pull that yields its bars."""
    return -.97 * sum(area for *_, area in section[4]) * fy / 1e3, *AXIAL_KN


def closeness(axial, my, mz, curve):
    """(|My| + |Mz|) / M(N), the straight line between the two axes. It is on the safe side for a square column.

    ``curve`` is (axial forces, moments), both in kN and m. An axial force outside it raises an error.
    """
    axial, (at, moment) = np.asarray(axial, float), curve
    if axial.min() < at[0] or axial.max() > at[-1]:
        raise ValueError(f"An axial force of {axial.min():.0f} to {axial.max():.0f} kN lies outside the bent range.")
    return (np.abs(my) + np.abs(mz)) / np.interp(axial, at, moment)


def axial_limit(section, grade, fy=550.):
    """0.80 P0 in kN with plain concrete, P0 = 0.85 f'c (Ag - As) + fy As. [REF ACI 318-25 §22.4.2, p. 440]"""
    steel = sum(area for *_, area in section[4])
    return .8 * (.85 * .8 * grade * (section[1] * section[2] - steel) + fy * steel) / 1e3


def grade_rows(held, columns):
    """What M50 changes against M45: the strengths, the forces and the column use. No building is solved with M50."""
    from components.nbc105 import rc_section_design as rc
    from components.nbc105.clause_04_seismic_hazard import spectral_shape_factor
    from components.nonlinear_time_history.designed_reinforcement import frame_core

    core = lambda g: [frame_core((*s[:3], g, *s[4:]), .8 * g, .002, 550., .6)["fcc"] for s, _ in held.values()]
    spread = lambda v: f"{min(v):.1f} to {max(v):.1f}"
    period, layers = 2.23, [(60., 12 * 804.2), (1090., 12 * 804.2)]                    # M5, and a beam above the braces with 12 bars of 32 mm on each face
    shape = lambda g: spectral_shape_factor(period * (45 / g) ** .25, "C", method="equivalent_static")
    moment = lambda g: float(rc.moment_capacity(rc.interaction(950., 1150., layers, g, 550.), 0.))
    rows = [("Cube strength fck (MPa)", 45., 50.), ("Plain concrete in the nonlinear model, 0.8 fck (MPa)", 36., 40.), ("Confined core of the columns (MPa)", spread(core(45.)), spread(core(50.))),
            ("Elastic modulus 5000 √fck (MPa)", 5000 * 45 ** .5, 5000 * 50 ** .5), (f"Base shear, from the NBC spectrum at {period:g} s (relative)", 1., shape(50.) / shape(45.)),
            ("Bending strength of a beam above the braces (relative)", 1., moment(50.) / moment(45.)), ("Strength of the coupling beam diagonals (relative)", 1., 1.),
            ("Wall shear stress limit, NBC 105:2025 Annex A §5.2 (MPa)", .62 * 45 ** .5, .62 * 50 ** .5),
            *((f"Largest column use, {core} concrete", max(r[f"M45_{core}_use"] for r in columns), max(r[f"M50_{core}_use"] for r in columns)) for core in ("plain", "confined"))]
    return [dict(item=n, M45=a, M50=b, change="" if isinstance(a, str) else b / a - 1) for n, a, b in rows]


def _bend(job):
    from components.nbc105.member_strengths import bend

    key, grade, confined, axial, section = job
    moment, _, _, ended = bend((*section[:3], grade, *section[4:]), 550., axial, 1, confined)
    return dict(cage=key, fck_MPa=grade, core="confined" if confined else "plain", axial_kN=axial, moment_kNm=moment, ended_by=ended)


FINAL_RUNS = "OutriggerBeams/T3/Critical"


def final_runs(outputs):
    """The finished runs with the final sizes, in the form of ``columns52.sources``."""
    rows = []
    for file in sorted((outputs / FINAL_RUNS / "Runs").glob("*/Finished.json")):
        done = json.loads(file.read_bytes())
        job = json.loads((file.parent / "Identity.json").read_bytes())["job"]
        plan = job["plan"]
        history = file.parent / done["run"] / "NONLINEAR_RC" / plan["orientation"]
        columns = json.loads((history / "Member_History_Index.json").read_bytes())["columns"]
        rows.append(dict(job=file.parent.name, variant="T3", layout=job["layout"], axis=plan["orientation"], event=plan["event"], finished_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                         states=done["gate"]["accepted_states"], samples=(history / "Member_History.f32").stat().st_size // 4 // columns))
    return rows


def _load(outputs, run):
    sys.path[:0] = [str(HERE.parent / "20261230_REVIEW52")]
    import columns52 as old

    old.LOCATIONS.setdefault("T3", FINAL_RUNS)
    return old, old.load(outputs, run)


def cages(outputs, run):
    """The four cages of a run as arguments of ``DesignedModel.section``, with the hoops that the model really used."""
    old, loaded = _load(outputs, run)
    tags, group, folder = loaded[0], loaded[1], loaded[-1]
    steel = json.loads((folder / "Designed_Reinforcement_In_Model.json").read_bytes())
    design = json.loads((folder.parents[1] / "Reinforcement_Design.json").read_bytes())
    used = {row["section_tag"]: row for row in steel["layouts"] if row["kind"] == "COLUMN"}
    out = {}
    for tag in group["tags"]:
        key, row = tags[tag]["matched_id"], used[steel["frame_section"][str(tag - json.loads((folder / "Full_Recorder_Index.json").read_bytes())["frame_tag_base"])]] if tags[tag]["matched_id"] not in out else None
        if row is None:
            continue
        c = design["sections"][key]
        bars = tuple(map(tuple, json.loads(c["fibres_y_z_mm_area_mm2"])))
        out[key] = ("COLUMN", 1300., 1300., 45., bars, 40., row["hoop_mm"], row["spacing_mm"], float(c["tie_bar_mm"]), int(float(c["legs_y"])), int(float(c["legs_z"]))), row["fcc_MPa"]
    return out


def compare(job):
    outputs, run, curves, limits = job
    old, (tags, group, cages, full, _, _, matrix, sel, data, start, _) = _load(outputs, run)
    at = {c: group["channels"].index(c) for c in ("N", "MY_I", "MZ_I", "MY_J", "MZ_J")}
    rows = []
    for j, (tag, name) in enumerate(zip(group["tags"], group["members"], strict=True)):
        key, storey = tags[tag]["matched_id"], 1 + full["storey_of"][str(tag)]
        axial = -data[:, j, at["N"]].astype(float)
        for end, foot in (("I", "foot"), ("J", "top")):
            my, mz = (data[:, j, at[f"M{d}_{end}"]].astype(float) for d in "YZ")
            design = old.rc.evaluate(cages[key], axial, my, mz, 3800 if storey in (13, 25) else 4000)[0]
            row = dict(run=run["job"], column=name, storey=storey, end=foot, cage=old.OPTIONS[key], design_use=float(design.max()))
            i = int(design.argmax())
            row.update(record_s=start + matrix[sel[i], 0], axial_kN=axial[i], My_kNm=my[i], Mz_kNm=mz[i])
            row["axial_use"] = float(axial.max()) / limits[key]
            for grade in GRADES:
                for core in ("plain", "confined"):
                    row[f"M{grade:.0f}_{core}_use"] = float(closeness(axial, my, mz, curves[key, grade, core]).max())
            rows.append(row)
    return rows


def write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        table = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        table.writeheader()
        table.writerows({k: round(v, 5) if isinstance(v, float) else v for k, v in row.items()} for row in rows)


def main(outputs, target, which=""):
    sys.path[:0] = [str(HERE.parent / "20261230_REVIEW52")]
    import columns52 as old

    runs = final_runs(outputs) if which == "T3" else old.sources(outputs)
    held = cages(outputs, next(r for r in runs if r["layout"] == "M5"))
    with ProcessPoolExecutor(12) as pool:
        bent = list(pool.map(_bend, [(k, g, c, n, s) for k, (s, _) in held.items() for g in GRADES for c in (False, True) for n in axial_forces(s)]))
    curves = {}
    for row in bent:
        curves.setdefault((row["cage"], row["fck_MPa"], row["core"]), ([], []))
        for values, key in zip(curves[row["cage"], row["fck_MPa"], row["core"]], ("axial_kN", "moment_kNm")):
            values.append(row[key])
    with ProcessPoolExecutor(3) as pool:
        found = [row for part in pool.map(compare, [(outputs, r, curves, {k: axial_limit(s, 45.) for k, (s, _) in held.items()}) for r in runs]) for row in part]
    target.mkdir(parents=True)
    write(target / "Strength_curves.csv", [dict(r, cage=old.OPTIONS[r["cage"]], fcc_in_model_MPa=held[r["cage"]][1]) for r in bent])
    worst = {}
    for row in found:
        key = row["column"], row["end"]
        if row["design_use"] > worst.get(key, {"design_use": .8})["design_use"]:
            worst[key] = row
    write(target / "Columns_above_80_percent.csv", sorted(worst.values(), key=lambda r: -r["design_use"]))
    uses = [k for k in found[0] if k.endswith("_use")]
    write(target / "Runs.csv", [dict(run=r["job"], ends=len(rows), **{k: max(x[k] for x in rows) for k in uses}, **{f"over_{k}": sum(x[k] > 1 for x in rows) for k in uses})
                                for r in runs for rows in [[x for x in found if x["run"] == r["job"]]]])
    write(target / "Grades.csv", grade_rows(held, found))
    print(json.dumps({k: [round(max(x[k] for x in found), 4), sum(x[k] > 1 for x in found)] for k in uses}))


if __name__ == "__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:3]), *sys.argv[3:4])
