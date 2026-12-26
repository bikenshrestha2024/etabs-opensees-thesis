"""Shell (wall and slab) stress resultants from an OpenSees domain, per element.

ShellMITC4 ``eleResponse(tag, 'stresses')`` returns, for each of its four Gauss points, the
eight section resultants of ElasticMembranePlateSection in the element's local axes:
Nxx, Nyy, Nxy (kN/m), Mxx, Myy, Mxy (kN m/m), Vxz, Vyz (kN/m). This module averages the four
points (element-centre value), records the local axes the element uses, and writes one CSV row
per shell with the element centroid, area and category (WALL for a vertical element, SLAB for a
horizontal one, else INCLINED).

Local axes follow ShellMITC4::computeBasis (OpenSees source): v1 = ½[(x2+x3)−(x1+x4)],
v2 = ½[(x3+x4)−(x1+x2)], e1 = v1/|v1|, e3 = e1×v2/|e1×v2|, e2 = e3×e1. For a wall panel,
e1 is along the panel and e2 up the panel when the nodes run counter-clockwise from the bottom left.

Use with method results (gravity, ESM, MRSM) for wall and slab force maps; frame members are in
components.shared.member_actions. Diagnostic solver output, not design or code acceptance.
[REF docs/source/components/shared/shell_actions.py.md]
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np

# Floors. On the 1.5 m mesh ShellMITC4 stays straight between two nodes and takes 37 % of the load of a cracked beam, 81 % of a yielded one.
# ShellDKGQ bends like the beam: 1 % and 9 %. [REF docs/source/components/shared/shell_actions.py.md]
FLOOR_SHELL = "ShellDKGQ"
ELASTIC_SHELLS = (FLOOR_SHELL, "ShellMITC4")
SHELL_TYPES = ("ShellMITC4", "ShellDKGQ", "ShellNLDKGQ", "ASDShellQ4")
RESULTANTS = ("Nxx_kN_m", "Nyy_kN_m", "Nxy_kN_m", "Mxx_kNm_m", "Myy_kNm_m", "Mxy_kNm_m", "Vxz_kN_m", "Vyz_kN_m")
SCHEMA = "shell-actions-v1"
VERTICAL_TOLERANCE = 0.1  # |e3_z| below this: wall; above 1 - this: slab


def _basis(xyz):
    x1, x2, x3, x4 = (np.asarray(p, float) for p in xyz)
    v1 = 0.5 * ((x2 + x3) - (x1 + x4))
    v2 = 0.5 * ((x3 + x4) - (x1 + x2))
    e1 = v1 / np.linalg.norm(v1)
    e3 = np.cross(e1, v2)
    e3 /= np.linalg.norm(e3)
    return e1, np.cross(e3, e1), e3


def _area(xyz):
    x1, x2, x3, x4 = (np.asarray(p, float) for p in xyz)
    return 0.5 * float(np.linalg.norm(np.cross(x3 - x1, x4 - x2)))


def shell_elements(ops):
    """List the four-node shells of the domain with centroid, area, local axes and category.

    [REF OpenSees 'ShellMITC4' element; local basis per ShellMITC4::computeBasis] [REF docs/source/components/shared/shell_actions.py.md]
    """
    rows = []
    for tag in ops.getEleTags():
        tag = int(tag)
        if ops.eleType(tag) not in SHELL_TYPES:
            continue
        nodes = [int(n) for n in ops.eleNodes(tag)]
        if len(nodes) != 4:
            continue
        xyz = [ops.nodeCoord(n) for n in nodes]
        e1, e2, e3 = _basis(xyz)
        nz = abs(float(e3[2]))
        category = "WALL" if nz < VERTICAL_TOLERANCE else "SLAB" if nz > 1 - VERTICAL_TOLERANCE else "INCLINED"
        c = np.mean(np.asarray(xyz, float), axis=0)
        rows.append(dict(tag=tag, type=ops.eleType(tag), nodes=nodes, category=category, area_m2=_area(xyz),
                         x_m=float(c[0]), y_m=float(c[1]), z_m=float(c[2]),
                         e1=[float(v) for v in e1], e2=[float(v) for v in e2], e3=[float(v) for v in e3]))
    return rows


def capture_resultants(ops, shells):
    """(m, 8) element-centre resultants: mean of the Gauss-point values. NaN when unavailable.

    Calls ops.reactions() first (refreshes element state after a Linear solve).

    [REF OpenSees 'eleResponse' stresses of ShellMITC4] [REF docs/source/components/shared/shell_actions.py.md]
    """
    out = np.full((len(shells), len(RESULTANTS)), np.nan)
    # A Linear algorithm does not re-form the element resisting force after solving, so the stored
    # section state can be stale. reactions() recomputes every element's resisting force first.
    ops.reactions()
    # Group the usual four-point responses in bounded blocks. Each reduction
    # still visits the same Gauss points in the same order, never across shells.
    width = len(RESULTANTS)
    for start in range(0, len(shells), 512):
        indices, values = [], []
        for i in range(start, min(start + 512, len(shells))):
            try:
                v = np.asarray(ops.eleResponse(shells[i]["tag"], "stresses"), dtype=float)
            except Exception:  # noqa: BLE001 - reported as a missing row
                continue
            if v.ndim != 1 or not v.size or v.size % width:
                continue
            if v.size == 4 * width:
                indices.append(i)
                values.append(v)
            else:
                out[i] = v.reshape(-1, width).mean(axis=0)
        if indices:
            out[indices] = np.asarray(values).reshape(-1, 4, width).mean(axis=1)
    return out


def write_shell_actions(output_dir, prefix, shells, values, *, case, state, method, basis,
                        model_sha256=None, notes=()):
    """Write <prefix>_Shell_Actions.csv and <prefix>_Shell_Actions_Index.json; return both paths.

    [REF docs/source/components/shared/shell_actions.py.md]
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    values = np.asarray(values, float)
    csv_path = out / f"{prefix}_Shell_Actions.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["method", "response_case", "limit_state", "basis", "solver_tag", "category", "type",
                    "node_1", "node_2", "node_3", "node_4", "x_m", "y_m", "z_m", "area_m2",
                    "e1_x", "e1_y", "e1_z", "e3_x", "e3_y", "e3_z", *RESULTANTS])
        for s, v in zip(shells, values):
            w.writerow([method, case, state, basis, s["tag"], s["category"], s["type"], *s["nodes"],
                        s["x_m"], s["y_m"], s["z_m"], s["area_m2"], *s["e1"], *s["e3"],
                        *[(float(x) if math.isfinite(x) else "") for x in v]])
    peaks = {}
    for cat in sorted({s["category"] for s in shells}):
        idx = [i for i, s in enumerate(shells) if s["category"] == cat]
        block = np.abs(values[idx]) if idx else np.empty((0, len(RESULTANTS)))
        peaks[cat] = {name: (float(np.nanmax(block[:, j])) if block.size and np.isfinite(block[:, j]).any() else None)
                      for j, name in enumerate(RESULTANTS)}
    index = dict(schema=SCHEMA, method=method, response_case=case, limit_state=state, basis=basis,
                 model_sha256=model_sha256, units="kN/m, kN m/m, m", resultants=list(RESULTANTS),
                 value="mean of the element's Gauss-point section resultants, element local axes",
                 shells_reported=len(shells),
                 shells_missing=[s["tag"] for s, v in zip(shells, values) if not np.isfinite(v).all()],
                 category_peak_abs=peaks, files=[csv_path.name],
                 scope="Shell resultants for wall and slab force maps. Solver output, not design or code acceptance.",
                 notes=list(notes))
    index_path = out / f"{prefix}_Shell_Actions_Index.json"
    index_path.write_text(json.dumps(index, indent=2, allow_nan=False), encoding="utf-8")
    return csv_path, index_path
