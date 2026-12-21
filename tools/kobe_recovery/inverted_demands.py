"""Verify selected inverted V properties and simultaneous apex forces. [REF inverted_demands.py.md]"""

import argparse
import math
from pathlib import Path

import numpy as np

from . import diagonal_screen as ds
from .inverted_design import GRID, check, choose, read, schedule, sha, write
from .inverted_design import study as active_study
from .layout_sizing import ALLOWANCE

s = ds.s


def tips(links, nodes, forces, dt):
    """Retain signed components at both independent maxima for each physical upper joint."""
    pairs = {}
    for j, unit in enumerate(links):
        i, k = unit["nodes"]
        vector = np.subtract(nodes[str(i)], nodes[str(k)])
        pairs.setdefault(k, []).append((j, vector / unit["length_m"]))
    for k, ends in pairs.items():
        (i, a), (j, b) = ends
        v = forces[:, i, None] * a + forces[:, j, None] * b
        for quantity, values in (
            ("vertical", abs(v[:, 2])),
            ("horizontal", np.hypot(v[:, 0], v[:, 1])),
        ):
            index = values.argmax()
            yield {
                "node": k,
                "controlling": quantity,
                "t_s": index * dt,
                "fx_kN": v[index, 0],
                "fy_kN": v[index, 1],
                "fz_kN": v[index, 2],
                "leg_a": links[i]["tag"],
                "leg_b": links[j]["tag"],
            }


def run(layout):
    home = Path.cwd()
    doc = schedule(layout, home)
    nominal = doc["nominal"]
    links = doc["links"]
    study = active_study(home, layout)
    folder = study / layout
    models = ds.ROOT / "Apex"
    modes, _ = s.basis(models, layout)
    modes["axial"] = modes["Inverted"]
    nodes = read(
        models / "Bases" / layout / "model/OpenSees_Complete_Model_Data_V118.json"
    )["nodes"]
    suite = s.load_suite(s.DEFAULT_RECORDS)
    states = []
    ends = []
    for config in choose(doc["trials"], layout=layout)["checks"]:
        factor = config["factor"]
        cd = nominal * factor
        events = []
        for m in suite.values():
            row, res, _ = ds.run(modes, list(range(len(links))), m, cd, refine=True)
            events.append(row)
            label = {
                "event": m.event,
                "axis": m.orientation,
                "factor": factor,
                "cd": cd,
            }
            for j, u in enumerate(links):
                states.append(
                    dict(
                        **label,
                        tag=u["tag"],
                        force_kN=res[5][j],
                        stroke_mm=res[6][j] * 1000,
                        speed_mps=res[7][j],
                        work_kJ=res[8][j],
                    )
                )
            ends.extend(
                dict(**label, **x) for x in tips(links, nodes, res[0][:, 192:], m.dt_s)
            )
        for key in ("drift", "force", "stroke", "speed", "base", "roof"):
            check(
                math.isclose(max(r[key] for r in events), config[key], rel_tol=1e-7),
                f"Envelope differs for {key}",
            )
        print(layout, factor, len(events), flush=True)
    rows = []
    for u in links:
        group = [r for r in states if r["tag"] == u["tag"]]
        check(len(group) == 48, "Missing device history")
        force = max(r["force_kN"] for r in group)
        velocity = max(r["speed_mps"] for r in group)
        demand = max(force, nominal * 1.15 * velocity**0.4)
        stroke = max(r["stroke_mm"] for r in group) + ALLOWANCE
        check(demand <= ds.LIMIT and stroke <= ds.STROKE, "Device rating exceeded")
        rows.append(
            dict(
                layout=layout,
                tag=u["tag"],
                storey=u["storey"],
                axis=u["axis"],
                bay=u["bay"],
                foot=u["node_i"],
                apex=u["node_j"],
                length_m=u["length_m"],
                **u["parameters"],
                force_kN=force,
                bound_kN=demand,
                travel_mm=stroke,
                speed_mps=velocity,
                work_kJ=max(r["work_kJ"] for r in group),
            )
        )
    files = {}
    for f, x in (("Schedule.csv", rows), ("Apex.csv", ends), ("Devices.csv", states)):
        s.csv_table(folder / f, x)
        files[f] = sha(folder / f)
    write(
        folder / "Demands.json",
        {
            "artifacts": files,
            "schedule": sha(study / "Selected" / (layout + ".json")),
            "units": len(rows),
            "maximum_foot_force_kN": max(r["bound_kN"] for r in rows),
            "maximum_apex_vertical_kN": max(abs(r["fz_kN"]) for r in ends),
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("layout", choices=GRID)
    run(p.parse_args().layout)
