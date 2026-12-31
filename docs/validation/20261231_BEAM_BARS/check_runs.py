"""Beam forces of the finished short runs against the bars that run through every grid line. No earthquake run starts here.

    python -B docs/validation/20261231_BEAM_BARS/check_runs.py <outputs folder>

Only runs with the earlier bars count. Their moments and shears are compared with the real strength of the earlier and of the new bars, without safety
factors. A stronger beam also takes more shear before it yields, so ``shear_grown`` multiplies the shear of each beam by the growth of its end strength. This
is an estimate. Only a new run with the new bars gives the forces. Writes Tables/Runs.csv.
[REF ACI 318-25 §A.11.3.2, printed p. 630, and §18.6.5.2, printed p. 333; README.md beside this file]
"""
from __future__ import annotations

import collections
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import numpy as np

PLACES = "OutriggerBeams/T3/Critical", "OutriggerBeams/T3/Nonlinear_M0_M6"
REAL = .87                                      # design strength over the strength at the full yield stress, IS 456:2000 §38.1


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def with_new_bars(pack):
    """The bar pack of a run with the beam and column sections of the new tables. [REF README.md beside this file]"""
    sections = {r["id"]: r for r in _rows(HERE / "Tables/Sections.csv")}
    new = {(p["member"], p["zone"], p["indices"].replace(" ", "")): p["matched_id"] for p in _rows(HERE / "Tables/Map.csv")}
    return dict(pack, sections=sections, frame_map=[dict(p, matched_id=new[p["member"], p["zone"] or "", json.dumps(p["indices"], separators=(",", ":"))]) for p in pack["frame_map"]])


def compare(folder):
    """The largest beam values of one run."""
    from components.nonlinear_time_history import record_demands as rd, result_book
    from components.nonlinear_time_history.bar_pack import design_rows

    run, pack = result_book.load_run(folder), json.loads((folder / "Reinforcement_Design.json").read_bytes())
    old, new = design_rows(pack), design_rows(with_new_bars(pack))
    names, channels, values = run["members"].group("BEAM")
    tags = next(g["tags"] for g in run["members"].index["groups"] if g["category"] == "BEAM")
    ends = {}
    for k, design in enumerate((old, new)):
        for b in design["beams"]:
            ends.setdefault(b["beam"], ({}, {}))[k][b["zone"]] = b["Mr_hogging_kNm"], b["Mr_sagging_kNm"]
    growth = {}
    for beam, both in ends.items():
        sway = [max(z["START"][0] + z["END"][1], z["START"][1] + z["END"][0]) for z in both]
        growth[beam] = max(1., sway[1] / sway[0])
    moment = {t: np.asarray(values[:, i, :], float)[:, [channels.index("MY_I"), channels.index("MY_J")]] for i, t in enumerate(tags)}
    # Gravity gives hogging at both ends of a beam. Its sign is found from the first state of all beams.
    signs = np.sign([sum(moment[rd.FRAME_TAG + b["segments"][at]][0, at] for b in old["beams"] if b["zone"] == zone) for at, zone in ((0, "START"), (-1, "END"))])
    out = dict(run=folder.name, beams=len(ends))
    for name, design in (("before", old), ("new", new)):
        worst, yields = (0., ""), 0
        for b in design["beams"]:
            own = np.concatenate([moment[rd.FRAME_TAG + s] * signs for s in b["segments"] if rd.FRAME_TAG + s in moment])
            use = max(own.max() / b["Mr_hogging_kNm"], -own.min() / b["Mr_sagging_kNm"]) * REAL
            worst, yields = max(worst, (float(use), b["beam"])), yields + (use >= 1)
        shear = rd.beam_shear_torsion(run, design, rd.expected_shear_strengths(design))
        top = max(((s / limit, beam) for _, _, beam, s, limit in shear), default=(0., ""))
        out |= {f"moment_{name}": round(worst[0], 3), f"moment_{name}_beam": worst[1], f"zones_at_yield_{name}": int(yields), f"shear_{name}": round(top[0], 3), f"shear_{name}_beam": top[1]}
        if name == "new":
            grown = max(((s * growth[beam] / limit, beam) for _, _, beam, s, limit in shear), default=(0., ""))
            out |= dict(shear_grown=round(grown[0], 3), shear_grown_beam=grown[1])
    return out


def main(outputs):
    from components.nonlinear_time_history.bar_pack import bar_set

    runs = [f.parent / json.loads(f.read_bytes())["run"] for place in PLACES for f in sorted((Path(outputs) / place / "Runs").glob("*/Finished.json"))]
    runs = [r for r in runs if bar_set(r) == "first"]
    with ProcessPoolExecutor(6) as pool:
        found = list(pool.map(compare, runs))
    with (HERE / "Tables/Runs.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, list(found[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(found)
    for r in found:
        print(r["run"], *(f"{k}={r[k]}" for k in ("moment_before", "moment_new", "zones_at_yield_before", "zones_at_yield_new", "shear_before", "shear_new", "shear_grown", "shear_grown_beam")))


if __name__ == "__main__":
    main(sys.argv[1])
