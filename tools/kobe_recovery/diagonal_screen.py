"""Noncrossing FVD alternatives on frozen device-free modes. [REF diagonal_screen.py.md]"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import layout_screen as s
from .layout_screen import require

ROOT = s.ROOT / "Diagonal"
PATTERNS = {"In": ("X", "Y"), "Out": (), "XY": ("X",), "YX": ("Y",)}
TYPES = ["Crossed"] + [
    prefix + key for prefix in ("Single", "Twin") for key in PATTERNS
]
LIMIT = 3000.0
STROKE = 125.0
SIZES = (4500, 5000, 5471)


def schedule(links, nodes, name, cd):
    """Reference the true work points. Never infer orientation from tag order."""
    require(name in TYPES and 0 < cd <= 7000, "Unknown candidate")
    grouped = defaultdict(list)
    for j, r in enumerate(links):
        a, b = (nodes[str(n)] for n in r["nodes"])
        axis = r["axis"]
        k = "XY".index(axis)
        require(
            r["nodes"] == [r["node_i"], r["node_j"]]
            and abs(a[2] + 3.8 - b[2]) < 1e-7
            and abs(b[2] - r["storey"] * 3.8) < 1e-7
            and abs(abs(b[k] - a[k]) - 6) < 1e-7
            and a[1 - k] == b[1 - k],
            "Changed work points",
        )
        centre = (12.0, 9.0)[k]
        inward = abs(b[k] - centre) < abs(a[k] - centre)
        grouped[r["storey"], axis, r["bay"]].append((j, inward))
    require(len(grouped) in (10, 20), "Unexpected layout")
    chosen = []
    for pair in grouped.values():
        require(
            len(pair) == 2 and {z for j, z in pair} == {True, False},
            "Expected one of each slope",
        )
        a, b = [links[j]["nodes"] for j, _ in pair]
        require(
            nodes[str(a[0])][:2] == nodes[str(b[1])][:2]
            and nodes[str(a[1])][:2] == nodes[str(b[0])][:2],
            "Not the same bay",
        )
        for j, inward in pair:
            r = links[j]
            if name != "Crossed" and inward != (
                r["axis"] in PATTERNS[name.removeprefix("Single").removeprefix("Twin")]
            ):
                continue
            unit = dict(r, parameters=dict(r["parameters"], Cd=cd))
            chosen.append((j, unit))
            if name.startswith("Twin"):
                chosen.append((j, dict(unit, tag=r["tag"] + 800000)))
    indices = [j for j, _ in chosen]
    units = [u for _, u in chosen]
    require(len({u["tag"] for u in units}) == len(units), "Duplicate tag")
    return indices, units


def inputs(layout, root=s.ROOT):
    modal, links = s.basis(root, layout)
    plan = s.read(root / "Bases" / layout / "Plan.json")
    home = root.parent
    model = (
        home / "Joint_Review/Consistency/NodePhases/Audit/Domain"
        if layout == "M6"
        else home / "Fitted_Kobe/Inputs" / layout / "Gravity"
    ) / "model/OpenSees_Complete_Model_Data_V118.json"
    require(s.sha(model) == plan["model_sha256"], "Mismatched model")
    return modal, links, s.read(model)["nodes"], plan


def run(modal, indices, motion, cd, *, refine=False):
    modes = dict(modal, axial=np.ascontiguousarray(modal["axial"][indices]))
    ag = np.column_stack(
        (
            motion.x_m_s2[: round(motion.duration_s / motion.dt_s) + 1],
            motion.y_m_s2[: round(motion.duration_s / motion.dt_s) + 1],
        )
    )
    c = np.full(len(indices), float(cd))
    require(
        len(ag) == round(motion.duration_s / motion.dt_s) + 1 and np.isfinite(ag).all(),
        "Motion",
    )
    peak, res = s.solve(modes, ag, motion.dt_s, c, 0.0025)
    diff = None
    if refine:
        fine, res = s.solve(modes, ag, motion.dt_s, c, 0.00125)
        diff = float(np.max(abs(peak - fine) / np.maximum(fine, 1e-12)))
        require(diff <= 0.005, "Refine integration")
    _, u, d, b, a, f, p, v, e, _, _, err = res
    return (
        {
            "event": motion.event,
            "axis": motion.orientation,
            "cd": cd,
            "force": float(f.max()),
            "stroke": float(1000 * p.max()),
            "speed": float(v.max()),
            "work": float(e.sum()),
            "roof": float(abs(u[:, -1]).max()),
            "drift": float(abs(d).max()),
            "base": float(abs(b).max()),
            "accel": float(abs(a).max()),
            "balance_pct": 100 * err,
            "refinement": diff,
        },
        res,
        modes,
    )


def explore(layout, names, dest):
    modes, links, nodes, plan = inputs(layout)
    suite = s.load_suite(s.DEFAULT_RECORDS)
    for name in names:
        folder = dest / "Search" / layout
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (name + ".json")
        require(not path.exists(), "Occupied search")
        rows = []
        for cd in (5471,) if name == "Crossed" else SIZES:
            indices, units = schedule(links, nodes, name, cd)
            for m in suite.values():
                row, _, _ = run(modes, indices, m, cd)
                rows.append(row)
        with path.open("x") as stream:
            json.dump(
                {
                    "layout": layout,
                    "name": name,
                    "model": plan["model_sha256"],
                    "size": len(units),
                    "rows": rows,
                    "inputs": [s.identity(s.ROOT, layout, m) for m in suite.values()],
                    "driver": s.sha(Path(__file__)),
                },
                stream,
                allow_nan=False,
            )
        print(layout, name, len(rows), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("layout", choices=s.LINKS)
    p.add_argument("names", choices=TYPES, nargs="+")
    a = p.parse_args()
    explore(a.layout, a.names, ROOT)


if __name__ == "__main__":
    main()
