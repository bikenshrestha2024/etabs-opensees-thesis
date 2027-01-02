"""Highest ratio of every member under gravity alone, under ESM and under MRSM, each by itself. Saved forces are read, and only the frame alone is solved.

    python -B docs/validation/20261231_FINAL_RUNS/linear_methods.py <outputs folder> [M0 M1 ...]

``check_trials.py`` takes the worst of all load cases together. Here the same checks see one group of load cases at a time. Hoops, joints, the strong column and the
horizontal wall bars follow from the strength of the members themselves, so they belong to no method and stand as "Member strength". The worst of all groups must be the ratio in ``Linear.csv``.
[REF docs/validation/20261231_FINAL_RUNS/README.md; docs/validation/20261230_OUTRIGGER_BEAMS/check_trials.py]
[REF NBC105-2025 §3.6, §6 and §7, printed pp. 38-41; Annex A §§4-5, printed pp. 60-80]
"""
import copy
import csv
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE.parent / "20261230_OUTRIGGER_BEAMS")]
TABLES = HERE.parent / "20261231_BEAM_BARS/Tables"
LINEAR = HERE / "QuickResults/Sizes/Linear.csv"
STARTS = {"ULS_GRAVITY": "Gravity", "SLS_GRAVITY": "Gravity", "ESM_": "ESM", "MRSM_": "MRSM", "FRAME25_": "Frame alone"}
GROUPS = tuple(dict.fromkeys(STARTS.values()))
CAPACITY = "Member strength"


def method_of(case):
    """The method that a load case belongs to."""
    for start, name in STARTS.items():
        if case.startswith(start):
            return name
    raise ValueError(f"Unknown load case {case}")


def part(actions, method):
    """The same forces with the load cases of one method only, or None when there is none."""
    at = [k for k, name in enumerate(actions.names) if method_of(name) == method]
    if not at:
        return None
    out = copy.copy(actions)
    out.names, out.signed = [actions.names[k] for k in at], [actions.signed[k] for k in at]
    for key in ("frame_g", "frame_e", "wall_g", "wall_e"):
        setattr(out, key, getattr(actions, key)[at])
    return out


def highest(rows, name, key):
    """Ratio, member, height and load case of the worst row."""
    top = max(rows, key=lambda r: r[key], default=None)
    return top and (top[key], str(top[name]), top.get("z_m", ""), top.get("case", ""))


def layout_rows(outputs, layout):
    """All groups of one layout."""
    import check_trials as ct
    from components.nbc105 import reinforcement_design as rd
    from components.shared.file_hashing import sha256_file

    case = ct.cases(outputs)[f"T3_{layout}"]
    payload, sha = json.loads((case / ct.MODEL).read_bytes()), sha256_file(case / ct.MODEL)
    actions, place, _ = rd.gather(payload, sha, rd.design_folders(case, sha), frame_alone=case)
    steel = any(payload["frames"][i]["category"] == "BRACE" for i in place)
    actions.pulls, actions.adjacent = rd.brace_pulls(payload, place, residual=ct.SHARE if steel else 0.), {}
    beams, apex = rd.design_beams(payload, actions, place), set(actions.pulls)
    present, cages = json.loads((TABLES / "WallAndHeader.json").read_bytes()), json.loads(gzip.decompress((outputs / ct.CAGES).read_bytes()))["columns"]
    walls, headers = {w["pier"]: w for w in present["walls"]}, {r["beam"]: r for r in present["coupling_beams"]}
    loaded = {k: dict(w, horizontal_ratio=1e9) for k, w in walls.items()}     # leaves bending with axial force and the shear stress
    out = []

    def add(member, method, found):
        if found:
            out.append(dict(layout=layout, member=member, method=method, use=round(float(found[0]), 4), place=found[1], z_m=found[2], case=found[3]))

    for method in GROUPS:
        mine = part(actions, method)
        if mine is None:
            continue
        held = ct.held_beams(payload, mine, place, beams, set(), apex, TABLES)
        add("Beams", method, highest(held, "beam", "bending_use"))
        if method == "ESM":                                                   # the hoops are the same under every method
            add("Beams", CAPACITY, highest([dict(r, case="") for r in held], "beam", "hoop_use"))
        add("Columns", method, highest(ct.held_columns(payload, mine, place, cages), "column", "use"))
        if method == "Frame alone":                                           # NBC 105:2025 §1.3: the frame alone carries 25 %, without the walls
            continue
        add("Shear walls", method, highest(ct.held_walls(mine, loaded), "pier", "use"))
        if method == "ESM":                                                   # the horizontal bars carry the shear limit of the wall, whatever the load is
            add("Shear walls", CAPACITY, highest([dict(r, case="") for r in ct.held_walls(mine, walls)], "pier", "horizontal_use"))
        add("Coupling beams", method, highest(ct.held_coupling_beams(mine, headers), "beam", "use"))
        if steel:
            add("Steel braces", method, highest(rd.design_braces(payload, mine, place), "brace", "use"))
    joints = ct.installed_joints(payload, actions, place, ct.installed_ends(payload, beams, apex, TABLES), cages)
    add("Joints", CAPACITY, highest([dict(r, use=ct.joint_result(r)["use"]) for r in joints], "node", "use"))
    return out


def agree(rows, linear):
    """The worst group of every member must be the ratio that the form already shows."""
    for known in linear:
        if known["state"] != "ULS":
            continue
        for member in dict.fromkeys(r["member"] for r in rows if r["layout"] == known["layout"]):
            most = max(r["use"] for r in rows if r["layout"] == known["layout"] and r["member"] == member)
            if abs(most - float(known["use_" + member])) > .00011:
                raise SystemExit(f"{known['layout']} {member}: {most} here and {known['use_' + member]} in Linear.csv")


def main(outputs, layouts):
    rows = [r for layout in layouts for r in layout_rows(Path(outputs), layout)]
    with LINEAR.open(encoding="utf-8-sig", newline="") as file:
        linear = list(csv.DictReader(file))
    for r in linear:                                                          # the drift is already known for each method
        if r["layout"] in layouts and r["state"] == "ULS":
            for method in ("ESM", "MRSM"):
                use, axis = max((float(r[f"{method}_drift_{a}_percent"]) / float(r["limit_percent"]), a) for a in "XY")
                rows.append(dict(layout=r["layout"], member="Storeys", method=method, use=round(use, 4), place=f"Direction {axis}", z_m="", case="ULS drift"))
    target = LINEAR.with_name("Methods.csv") if len(layouts) == 7 else Path(f"Methods_{'_'.join(layouts)}.csv")
    with target.open("w", encoding="utf-8", newline="") as file:
        w = csv.DictWriter(file, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    agree(rows, linear)
    print(target.name, len(rows), "rows agree with Linear.csv")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] or [f"M{k}" for k in range(7)])
