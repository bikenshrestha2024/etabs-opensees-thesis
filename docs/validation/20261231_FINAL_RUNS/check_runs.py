"""Members of the finished short runs with the final sizes against the strength they really have. No earthquake run starts here.

    python -B docs/validation/20261231_FINAL_RUNS/check_runs.py <outputs folder>

Every finished run is read once and its values are kept in ``QuickResults/Sizes/Checks.csv``. ``Results.csv`` beside it has one row for each check with the
largest value of every earthquake and direction. ``size_report.py`` adds the response of the runs and the sizes. A value of 1 is the limit. Concrete counts with its hoops, steel with its real yield
strength, and a member that may yield is judged by strain or rotation. The checks are those of the first seven runs (``review_runs.MEASURES``), the other wall
checks that decide in the report of a run (``WALLS``), and the shear of every beam-column joint from the saved forces (``joint_shear.py``).
[REF docs/validation/20261231_NONLINEAR_STRENGTH/README.md; docs/validation/20261230_CONFINED_STRENGTH/README.md]
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE), str(HERE.parent / "20261231_NONLINEAR_STRENGTH"), str(HERE.parent / "20261230_CONFINED_STRENGTH")]
FOLDER = HERE / "QuickResults/Sizes"
PLACES = "OutriggerBeams/T3/Critical", "OutriggerBeams/T3/Nonlinear_M0_M6"       # the first seven runs, and the queue
JOINTS = "Joints", "Shear over the strength of the joint concrete and its hoops", "joint_shear"
WALLS = (                                                                     # with the limits of record_demands.CHECKS
    ("Shear walls", "Shear of all walls of one direction, with safety factors", "wall_shear_storey"), ("Shear walls", "Shear of the whole wall over its expected strength", "wall_shear_strength"),
    ("Shear walls", "Strain of the diagonal concrete over 0.0035", "wall_shear_struts"), ("Shear walls", "Strain of the horizontal bars over yield", "wall_shear_bars"),
    ("Shear walls", "Shear angle of the piers over 0.60 %", "wall_shear_angle"), ("Shear walls", "Least horizontal steel over the steel in place", "wall_bars"))
FIELDS = "run", "layout", "event", "direction", "part", "member", "compared", "check", "use", "storey", "place"


def saved(path):
    """The rows of the runs that were read before."""
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as source:
        return [dict(r, use=float(r["use"])) for r in csv.DictReader(source)]


def measures():
    """Every check of the results in its order. Each one that decides in the report of a run is here, so none can fail unseen."""
    import review_runs

    last = max(k for k, m in enumerate(review_runs.MEASURES) if m[0] == "Shear walls") + 1
    return (*review_runs.MEASURES[:last], *WALLS, *review_runs.MEASURES[last:])


def largest(rows, measures, columns):
    """The largest use of every measure in one run. ``columns`` is the row of the confined column check."""
    out = []
    for member, title, check, *_ in measures:
        if check in columns:
            best = dict(use=float(columns[check]), storey=columns[check + "_storey"], member=columns[check + "_column"])
        else:
            best = max((r for r in rows if r["check"] == check), key=lambda r: r["use"], default=None)
        if best:
            out.append(dict(member=member, compared=title, check=check, use=round(best["use"], 5), storey=best["storey"], place=best["member"]))
    return out


def results(rows):
    """One row for each check: the largest use in every earthquake and direction, and where the largest of all is."""
    sets = list(dict.fromkeys(f"{r['event']} {r['direction']}" for r in rows))
    out = []
    for check in dict.fromkeys(r["check"] for r in rows):
        mine = [r for r in rows if r["check"] == check]
        top = max(mine, key=lambda r: r["use"])
        out.append(dict(member=top["member"], compared=top["compared"], **{s: max((r["use"] for r in mine if f"{r['event']} {r['direction']}" == s), default="") for s in sets},
                        largest=top["use"], run=f"{top['layout']} {top['event']} {top['direction']}", storey=top["storey"], place=top["place"], over=sum(r["use"] > 1 for r in mine)))
    return out


def page(rows):
    """The table for the reader."""
    table, runs = results(rows), len({r["run"] for r in rows})
    over = [r for r in table if r["over"]]
    lines = [f"## Members in the {runs} finished runs", "",
             "**No listed governing ratio exceeds 1. Review the supplementary comparisons and missing evidence separately.**" if not over else "**Over the limit:** " + "; ".join(f"{r['member'].lower()}, {r['compared'][0].lower()}{r['compared'][1:]}, {r['largest']:.5f} in {r['run']}" for r in over) + ".", "",
             "1 is the limit. Short intervals in one direction, no full records of NBC 105:2025 main code §9.3, pp. 45–48. Written by `check_runs.py`.", "",
             "| Member | Compared with | Highest | Run | Storey |", "| --- | --- | --- | --- | --- |"]
    lines += [f"| {r['member']} | {r['compared']} | **{r['largest']:.2f}** | {r['run']} | {r['storey']} |" for r in table]
    return "\n".join(lines) + "\n"


def write(path, rows, fields):
    with path.open("w", encoding="utf-8", newline="") as target:
        table = csv.DictWriter(target, fields, lineterminator="\n")
        table.writeheader()
        table.writerows(rows)


def read(job):
    """Checks of one run without the columns."""
    import review_runs

    return review_runs.read(job)["rows"]


def joint(top):
    """The joint with the highest shear of one run. ``top`` is the folder of the run with Finished.json."""
    from components.nonlinear_time_history import bar_pack, joint_shear, member_histories, report_tables

    top = Path(top)
    folder = top / json.loads((top / "Finished.json").read_bytes())["run"]
    identity, card = json.loads((top / "Identity.json").read_bytes()), json.loads((folder / "Inputs.json").read_bytes())
    data = folder / "NONLINEAR_RC" / card["plan"]["orientation"]
    pack = json.loads((folder / "Reinforcement_Design.json").read_bytes())
    arm = {k: joint_shear.lever_arm(float(s["depth_mm"]), json.loads(s["fibres_y_z_mm_area_mm2"])) for k, s in pack["sections"].items() if s["kind"] == "BEAM"}
    arms = {i: arm[p["matched_id"]] for p in pack["frame_map"] if p["kind"] == "BEAM" for i in p["indices"]}
    # The first seven runs have the first set of bars too, so the linear check of the queue holds for them.
    parent = top.parents[1]
    if parent.name == "Proof":
        parent = parent.parent
    place = bar_pack.setup_folder(parent.parent / Path(PLACES[1]).name, identity["setup_sha256"])
    linear = json.loads((place / "Linear" / f"T3_{card['layout']}_AISC.json").read_bytes())
    if linear["model_sha256"] != card["model_sha256"]:
        raise ValueError(f"{top.name}: the linear check belongs to another model.")
    base = json.loads((data / "Full_Recorder_Index.json").read_bytes())["frame_tag_base"]
    return max(joint_shear.rows(member_histories.SavedHistories(data), report_tables.payload(dict(folder=folder))["frames"], linear["joints_present_bars"], arms, base), key=lambda r: r["use"])


def joints_of(tops):
    """``joint`` for several runs at a time."""
    with ProcessPoolExecutor(3) as pool:
        return list(pool.map(joint, tops))


def walls(top):
    """All checks of the report of one run. ``top`` is the folder of the run with Finished.json."""
    from components.nonlinear_time_history import record_demands, result_book
    from components.nonlinear_time_history.bar_pack import design_rows, linear_results

    folder = Path(top) / json.loads((Path(top) / "Finished.json").read_bytes())["run"]
    return record_demands.member_rows(result_book.load_run(folder), design_rows(json.loads((folder / "Reinforcement_Design.json").read_bytes()), linear_results(folder)))


def walls_of(tops):
    """``walls`` for several runs at a time."""
    with ProcessPoolExecutor(4) as pool:
        return list(pool.map(walls, tops))


def update(outputs, folder=FOLDER):
    """Read the runs that are new and write both tables into ``folder``. The published rows are the start of a new folder. Gives all rows."""
    import column_runs
    import confined_columns as cc

    outputs = Path(outputs).resolve()
    kept = max(saved(folder / "Checks.csv"), saved(FOLDER / "Checks.csv"), key=len)
    known = {r["run"] for r in kept}
    finished = [r for place in PLACES for r in column_runs.finished(outputs, place)]
    new = [r for r in finished if r["job"] not in known]
    if new:
        held = {}
        for r in {r["bars"]: r for r in new}.values():                 # one run for each set of bars. The new cages have other names
            held.update(column_runs.cages(outputs, r))
        with ProcessPoolExecutor(4) as pool:
            slanted = cc.surfaces(held, pool)
            bent = list(pool.map(cc._bend, [(k, g, c, n, s) for k, (s, _) in held.items() for g in cc.GRADES for c in (False, True) for n in cc.axial_forces(s)]))
        curves = {}
        for row in bent:
            axial, moment = curves.setdefault((row["cage"], row["fck_MPa"], row["core"]), ([], []))
            axial.append(row["axial_kN"]), moment.append(row["moment_kNm"])
        limits = {k: cc.axial_limit(s, 45.) for k, (s, _) in held.items()}
        with ProcessPoolExecutor(2) as pool:
            ends = list(pool.map(column_runs.compare, [(outputs, r, curves, limits, slanted) for r in new]))
            checks = list(pool.map(read, [outputs / r["place"] / "Runs" / r["job"] / "Finished.json" for r in new]))
        for r, columns, rows in zip(new, ends, checks, strict=True):
            part = r["job"].rsplit("_", 1)[1]
            kept += [dict(run=r["job"], layout=r["layout"], event=r["event"], direction=r["axis"], part=part, **row) for row in largest(rows, measures(), cc.run_row(r["job"], columns))]
    jointed = {r["run"] for r in kept if r["check"] == JOINTS[2]}
    late = [r for r in finished if r["job"] not in jointed]
    for r, top in zip(late, joints_of([outputs / r["place"] / "Runs" / r["job"] for r in late]) if late else (), strict=True):
        same = next(k for k in kept if k["run"] == r["job"])
        kept.append({k: same[k] for k in FIELDS[:5]} | dict(zip(("member", "compared", "check"), JOINTS)) | dict(use=round(top["use"], 5), storey=str(top["storey"]), place=f"{top['member']} {top['direction']}"))
    walled = {r["run"] for r in kept if r["check"] == WALLS[0][2]}
    late = [r for r in finished if r["job"] not in walled]
    for r, rows in zip(late, walls_of([outputs / r["place"] / "Runs" / r["job"] for r in late]) if late else (), strict=True):
        same = next(k for k in kept if k["run"] == r["job"])
        kept += [{k: same[k] for k in FIELDS[:5]} | dict(row, storey=str(row["storey"])) for row in largest(rows, WALLS, {})]
    runs, order = list(dict.fromkeys(r["run"] for r in kept)), [m[2] for m in measures()]
    order.insert(max(k for k, m in enumerate(measures()) if m[0] == "Columns") + 1, JOINTS[2])
    kept.sort(key=lambda r: (runs.index(r["run"]), order.index(r["check"])))
    if kept:
        folder.mkdir(parents=True, exist_ok=True)
        write(folder / "Checks.csv", kept, FIELDS)
        table = results(kept)
        write(folder / "Results.csv", table, list(table[0]))
    return kept


if __name__ == "__main__":
    print(page(update(sys.argv[1])))
