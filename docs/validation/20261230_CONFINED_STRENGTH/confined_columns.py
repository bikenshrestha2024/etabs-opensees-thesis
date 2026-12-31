"""Installed columns of finished short runs against plain and hoop-confined strength. No earthquake run starts here.

    python -B docs/validation/20261230_CONFINED_STRENGTH/confined_columns.py <outputs folder> <new result folder> [T3]

Without ``T3`` it reads the nine windows of the earlier buildings, with it the finished runs of the final sizes.

Each cage is bent in OpenSees with the materials of the nonlinear model, once with plain and once with confined concrete
(``member_strengths.bend``). The saved N, My and Mz of every column end are then compared with both, the two moments simply added.
``both_axes_use`` compares them with the confined strength in their real direction (``bend_both``).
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
ANGLES = 0., 15., 30., 45.                                 # direction of the moment from an axis of the square section, in degrees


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


def bend_both(section, axial_kN, angle, fy=550.):
    """Largest moment in kNm when the moment points ``angle`` degrees away from an axis, at constant axial force, with confined concrete.

    The end of the test is the same as in ``member_strengths.bend``: the crushing strain at the corner of the core or a bar strain of 0.05.
    """
    import openseespy.opensees as ops
    from components.nbc105.member_strengths import BAR_LIMIT, model

    ops.wipe()
    try:
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        built = model.DesignedModel(ops, dict(steel_fy_MPa=fy))
        tag, half = built.section(*section, confined=True), section[2] / 2e3
        limit, edge = built.rows[0]["eps_cu"], half - (section[5] + section[6] / 2) / 1e3
        for node in (1, 2):
            ops.node(node, 0., 0., 0.)
        ops.fix(1, *[1] * 6)
        ops.fix(2, 0, 1, 1, 1, 0, 0)
        ops.element("zeroLengthSection", 1, 1, 2, tag)
        ops.timeSeries("Constant", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(2, -axial_kN, 0., 0., 0., 0., 0.)
        for name, *values in (("constraints", "Plain"), ("numberer", "Plain"), ("system", "BandGeneral"), ("test", "NormUnbalance", 1e-3, 100), ("algorithm", "Newton"),
                              ("integrator", "LoadControl", 1.), ("analysis", "Static")):
            getattr(ops, name)(*values)
        if ops.analyze(1):
            raise RuntimeError("The section does not carry its axial force.")
        ops.loadConst("-time", 0.)
        ops.timeSeries("Linear", 2)
        ops.pattern("Plain", 2, 2)
        ops.load(2, 0., 0., 0., 0., float(np.cos(np.radians(angle))), float(np.sin(np.radians(angle))))
        ops.integrator("DisplacementControl", 2, 5, 1e-4 / half)
        ops.analysis("Static")
        moment, turn = 0., 0.
        while turn < 1. / half and not ops.analyze(1):
            middle, turn, side = ops.nodeDisp(2, 1), abs(ops.nodeDisp(2, 5)), abs(ops.nodeDisp(2, 6))
            moment = max(moment, ops.getTime())
            if (turn + side) * edge - middle >= limit or middle + max(turn * abs(z) + side * abs(y) for y, z, _ in section[4]) / 1e3 >= BAR_LIMIT:
                break
        return moment
    finally:
        ops.wipe()


def both_axes(axial, my, mz, surface):
    """The moment over the confined strength in its own direction. ``surface`` is (axial forces, angles, moment for each of them)."""
    axial, my, mz, (at, angles, moment) = np.asarray(axial, float), np.abs(my), np.abs(mz), surface
    if axial.min() < at[0] or axial.max() > at[-1]:
        raise ValueError(f"An axial force of {axial.min():.0f} to {axial.max():.0f} kN lies outside the bent range.")
    turn = np.degrees(np.arctan2(np.minimum(my, mz), np.maximum(my, mz)))
    strength = np.array([np.interp(axial, at, column) for column in np.transpose(moment)])
    place = np.interp(turn, angles, np.arange(len(angles)))
    low = np.minimum(place.astype(int), len(angles) - 2)
    step = np.arange(len(axial))
    return np.hypot(my, mz) / (strength[low, step] * (low + 1 - place) + strength[low + 1, step] * (place - low))


def _both(job):
    return bend_both(*job)


def surfaces(held, pool):
    """The confined strength of every cage for each axial force and direction. All four sides of a cage must have the same bars."""
    out = {}
    for key, (section, _) in held.items():
        if sorted((round(y, 3), round(z, 3)) for y, z, _ in section[4]) != sorted((round(z, 3), round(y, 3)) for y, z, _ in section[4]):
            raise ValueError("A column cage differs between its two directions.")
        at = axial_forces(section)
        out[key] = at, ANGLES, np.reshape(list(pool.map(_both, [(section, n, a) for n in at for a in ANGLES])), (len(at), len(ANGLES)))
    return out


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


def final_runs(outputs, place=FINAL_RUNS):
    """The finished runs with the final sizes, in the form of ``columns52.sources``."""
    rows = []
    for file in sorted((outputs / place / "Runs").glob("*/Finished.json")):
        done = json.loads(file.read_bytes())
        job = json.loads((file.parent / "Identity.json").read_bytes())["job"]
        plan = job["plan"]
        history = file.parent / done["run"] / "NONLINEAR_RC" / plan["orientation"]
        columns = json.loads((history / "Member_History_Index.json").read_bytes())["columns"]
        rows.append(dict(place=place, job=file.parent.name, variant="T3", layout=job["layout"], axis=plan["orientation"], event=plan["event"], finished_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                         states=done["gate"]["accepted_states"], samples=(history / "Member_History.f32").stat().st_size // 4 // columns))
    return rows


def _load(outputs, run):
    sys.path[:0] = [str(HERE.parent / "20261230_REVIEW52")]
    import columns52 as old

    old.LOCATIONS["T3"] = run.get("place", FINAL_RUNS)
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
    outputs, run, curves, limits, slanted = job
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
            row["both_axes_use"] = float(both_axes(axial, my, mz, slanted[key]).max())
            rows.append(row)
    return rows


def write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        table = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        table.writeheader()
        table.writerows({k: round(v, 5) if isinstance(v, float) else v for k, v in row.items()} for row in rows)


def run_row(name, rows):
    """The largest use of every check in one run, with the storey and the column of that check, and the number of column ends over 1."""
    top = {k: max(rows, key=lambda x: x[k]) for k in rows[0] if k.endswith("_use")}
    return dict(run=name, ends=len(rows), **{k: r[k] for k, r in top.items()}, **{f"over_{k}": sum(x[k] > 1 for x in rows) for k in top},
                **{f"{k}_{place}": r[place] for k, r in top.items() for place in ("storey", "column")})


def main(outputs, target, which=""):
    sys.path[:0] = [str(HERE.parent / "20261230_REVIEW52")]
    import columns52 as old

    runs = final_runs(outputs) if which == "T3" else old.sources(outputs)
    held = cages(outputs, next(r for r in runs if r["layout"] == "M5"))
    with ProcessPoolExecutor(12) as pool:
        bent = list(pool.map(_bend, [(k, g, c, n, s) for k, (s, _) in held.items() for g in GRADES for c in (False, True) for n in axial_forces(s)]))
        slanted = surfaces(held, pool)
    curves = {}
    for row in bent:
        curves.setdefault((row["cage"], row["fck_MPa"], row["core"]), ([], []))
        for values, key in zip(curves[row["cage"], row["fck_MPa"], row["core"]], ("axial_kN", "moment_kNm")):
            values.append(row[key])
    with ProcessPoolExecutor(3) as pool:
        found = [row for part in pool.map(compare, [(outputs, r, curves, {k: axial_limit(s, 45.) for k, (s, _) in held.items()}, slanted) for r in runs]) for row in part]
    target.mkdir(parents=True)
    write(target / "Strength_curves.csv", [dict(r, cage=old.OPTIONS[r["cage"]], fcc_in_model_MPa=held[r["cage"]][1]) for r in bent])
    worst = {}
    for row in found:
        key = row["column"], row["end"]
        if row["design_use"] > worst.get(key, {"design_use": .8})["design_use"]:
            worst[key] = row
    write(target / "Columns_above_80_percent.csv", sorted(worst.values(), key=lambda r: -r["design_use"]))
    uses = [k for k in found[0] if k.endswith("_use")]
    write(target / "Runs.csv", [run_row(r["job"], [x for x in found if x["run"] == r["job"]]) for r in runs])
    write(target / "Grades.csv", grade_rows(held, found))
    print(json.dumps({k: [round(max(x[k] for x in found), 4), sum(x[k] > 1 for x in found)] for k in uses}))


if __name__ == "__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:3]), *sys.argv[3:4])
