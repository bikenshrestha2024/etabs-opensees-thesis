"""Largest pull of a brace pair on the beam above it, and the largest use of the brace deformation limits, in every finished nonlinear run with steel braces.
Reads saved histories only.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/recorded_pulls.py <outputs folder> <result folder>

[REF docs/source/components/nonlinear_time_history/member_histories.py.md; README.md beside this file]
"""
import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_trials as members

L5 = "Study42/Trials/Runs/L5R40_M5_Kocaeli_XY_ULS_1/M5_Kocaeli_XY_ULS_1"


def pairs(payload):
    """{upper joint: (its height, {brace: sine of its rise})} for each joint where two braces meet from below."""
    nodes, meeting = payload["nodes"], defaultdict(dict)
    for f in payload["frames"]:
        if f["category"] == "BRACE":
            low, high = sorted((f["nodes"][0], f["nodes"][-1]), key=lambda n: nodes[str(n)][2])
            way = np.array(nodes[str(high)], float) - nodes[str(low)]
            meeting[high][str(f["object"])] = float(way[2] / np.linalg.norm(way))
    return {n: (float(nodes[str(n)][2]), legs) for n, legs in meeting.items() if len(legs) == 2}


def largest(force, places, found):
    """(pull, row, joint) of the largest downward sum over all joints. ``force`` holds one column of axial force for each brace, tension positive."""
    best = None
    for joint, (_, legs) in found.items():
        if all(b in places for b in legs):
            total = sum(force[:, places[b]] * rise for b, rise in legs.items())
            k = int(total.argmax())
            if best is None or total[k] > best[0]:
                best = float(total[k]), k, joint
    return best


def deformation(run_folder):
    """Largest shortening and extension of a brace over the life safety limit of ANSI/AISC 342-22 Table C3.4, printed pp. 38-39.

    The saved design of the run gives the clear length of each brace. Without it the longer distance between the joints would soften the limit.
    """
    sys.path.insert(0, str(HERE.parents[2]))
    from components.nonlinear_time_history import record_demands, report_tables, result_book

    run, use, design = result_book.load_run(run_folder), dict(brace_shortening=0., brace_extension=0.), run_folder / "Reinforcement_Design.json"
    design = json.loads(design.read_text("utf8")) if design.is_file() else None
    for check, _, _, value, limit, *_ in record_demands.brace_deformations(run, report_tables._braces(run).rows, design):
        if check in use:
            use[check] = max(use[check], value / limit)
    return {f"{k}_use": v for k, v in use.items()}


def one(job):
    folder, model = (Path(v) for v in job)
    index = json.loads((folder / "Member_History_Index.json").read_text("utf8"))
    group = next((g for g in index["groups"] if g["category"] == "BRACE"), None)
    if group is None:
        return None
    raw = model.read_bytes()
    cut = raw.find(b'  "gravity":')
    found = pairs(json.loads(raw[:cut] + b'"gravity":{}}' if cut > 0 else raw))
    step, first = len(group["channels"]), 1 + group["first"]
    data = np.memmap(folder / index["data"], dtype="<f4", mode="r").reshape(-1, index["columns"])
    force = np.array(data[:, first + group["channels"].index("N"):first + step * len(group["members"]):step])      # member by member
    places = {str(m): k for k, m in enumerate(group["members"])}
    pull, k, joint = largest(force, places, found)
    z, legs = found[joint]
    layout, rest = folder.parents[1].name.split("_", 1)
    a, b = sorted(legs)
    return dict(layout=layout, record=rest.split("_X")[0].split("_Y")[0], direction=folder.name, building="L5R40" if "L5R40" in str(folder) else "Depth650_4000",
                largest_pull_kN=pull, storey=members.LEVELS[round(z, 3)], time_s=float(data[k, 0]), brace_a=a, force_a_kN=float(force[k, places[a]]),
                brace_b=b, force_b_kN=float(force[k, places[b]]), largest_tension_kN=float(force.max()), largest_compression_kN=float(force.min()), samples=len(data), **deformation(folder.parents[1]))


def runs(outputs):
    for case in sorted((outputs / "Depth650_4000/Cases").glob("M[13456]")):
        for run in sorted((case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER").glob("M*_ULS_1*")):
            index = next(run.glob("NONLINEAR_RC/*/Member_History_Index.json"), None)
            if index and (run / "Completed.json").is_file():
                yield str(index.parent), str(case / members.MODEL)
    index = next((outputs / L5).glob("NONLINEAR_RC/*/Member_History_Index.json"), None)
    if index:
        yield str(index.parent), str(members.cases(outputs)["Present"] / members.MODEL)


if __name__ == "__main__":
    outputs, target = Path(sys.argv[1]), Path(sys.argv[2])
    with ProcessPoolExecutor(5) as pool:
        rows = sorted(filter(None, pool.map(one, runs(outputs))), key=lambda r: -r["largest_pull_kN"])
    target.mkdir(parents=True, exist_ok=True)
    members.write(target / "Recorded_Pulls.csv", rows)
    print(len(rows), "runs. Largest pull", round(rows[0]["largest_pull_kN"]), "kN in", rows[0]["layout"], rows[0]["record"], rows[0]["direction"])
