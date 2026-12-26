"""Prescribed-interface convergence check for the current M1 floor.
[REF docs/validation/FLOOR_TRANSFER.md]
"""

import itertools
import json
from collections import defaultdict

import numpy as np

from components.model.wall_effective_stiffness import torsion_trial
from components.nbc105.p28_linear import require, rows, save, sha256_file


def _interpolate(a, b, m):
    return [(1 - k / m) * a + k / m * b for k in range(m + 1)]


def _grid(p, floor, beams, m):
    """Subdivide only, sharing all original and generated edge nodes."""
    require(type(m) is int and m >= 1, "refinement")
    original = {t for e in floor for t in e["nodes"]}
    xyz = {t: np.asarray(p["nodes"][str(t)][:2]) for t in original}
    by_xy = {tuple(x.round(7)): t for t, x in xyz.items()}
    require(len(by_xy) == len(xyz), "multiple nodes at one location")
    start = max(map(int, p["nodes"])) + 1

    def get(x):
        key = tuple(x.round(7))
        if key not in by_xy:
            by_xy[key] = start + len(xyz)
            xyz[by_xy[key]] = x
        return by_xy[key]

    cells, load, pieces = [], defaultdict(float), []
    for e in floor:
        a, b, c, d = (xyz[n] for n in e["nodes"])
        require(
            np.allclose(a + c, b + d)
            and np.isclose(np.linalg.det([b - a, d - a]), e["area"]),
            "cell shape",
        )
        grid = [
            [get(pt) for pt in _interpolate(u, v, m)]
            for u, v in zip(_interpolate(a, d, m), _interpolate(b, c, m), strict=True)
        ]
        prop = e["properties"]
        q = prop["weight"] * prop["thickness"] + 1.5 + 1.5 + 4.0
        for j in range(m):
            for k in range(m):
                ids = [grid[j][k], grid[j][k + 1], grid[j + 1][k + 1], grid[j + 1][k]]
                cells.append(ids)
                for t in ids:
                    load[t] += q * e["area"] / (4 * m * m)
    for tag, e in beams.items():
        a, b = (xyz[n] for n in e["nodes"])
        path = [get(x) for x in _interpolate(a, b, m)]
        require(all(x in load for x in path), "beam not aligned with slab")
        for k in range(m):
            pieces.append((tag, k, path[k : k + 2]))
    return xyz, cells, load, pieces


def build(root, output, name="M1", level=13, refinements=(1, 2, 4, 8)):
    """Keep interface displacement fixed and change only the interior mesh.
    [REF docs/validation/FLOOR_TRANSFER.md]
    """
    import openseespy.opensees as ops

    path = root / name / "OpenSees_Complete_Model_Data_V118.json"
    p = json.loads(path.read_bytes())
    cfg = json.loads(
        (path.parent / "OpenSees_Complete_Model_Config_V118.json").read_bytes()
    )
    js = torsion_trial(cfg, p)
    on = {int(t) for t, x in p["nodes"].items() if abs(x[2] - level * 3.8) < 1.0e-6}
    floor = [
        s for s in p["shells"] if s["category"] == "FLOOR" and set(s["nodes"]) <= on
    ]
    beams = {
        100001 + i: e
        for i, e in enumerate(p["frames"])
        if e["category"] == "BEAM" and set(e["nodes"]) <= on
    }
    anchors = {
        n
        for e in p["frames"]
        if e["category"] in ("BRACE", "COLUMN")
        for n in e["nodes"]
        if n in on
    }
    anchors.update(
        n
        for s in p["shells"]
        if s["category"] == "SHEAR WALL"
        for n in s["nodes"]
        if n in on
    )
    require(
        len(floor) == 280
        and len(beams) == 132
        and all(np.isclose(e["properties"]["A"], 0.55) for e in beams.values()),
        "unexpected floor",
    )
    source = output / "Path" / name / "Combined.npz"
    identity = json.loads(source.with_name("Identity.json").read_bytes())
    require(
        identity["layout"] == name and identity["floor"] == "ShellDKGQ",
        "parent identity",
    )
    for item in (
        path,
        path.parent / "OpenSees_Complete_Model_Config_V118.json",
        output / "Loads" / (name + ".csv"),
        *(
            path.parent / "OpenSees_Runtime_V118/components" / a
            for a in ("model/assembly.py", "shared/shell_actions.py")
        ),
    ):
        require(
            identity[item.name] == sha256_file(item), "parent changed: " + item.name
        )
    require(
        refinements
        and refinements[0] == 1
        and list(refinements) == sorted(set(refinements)),
        "include baseline first",
    )
    with np.load(source, allow_pickle=False) as data:
        u = dict(zip(data["nodes"], data["displacements"], strict=True))
        force = dict(
            zip(
                data["tags"],
                np.split(data["global_end_forces"], data["sizes"].cumsum()[:-1]),
                strict=True,
            )
        )
    original = {
        int(r["node"]): sum(
            float(r[k + "_kN"]) for k in ("slab", "finish", "partition", "live")
        )
        for r in rows(output / "Loads" / (name + ".csv"))
        if int(r["storey"]) == level
    }
    expected = set(original) & anchors
    summary, detail = [], []
    for m in refinements:
        xyz, cells, loads, pieces = _grid(p, floor, beams, m)
        require(anchors & xyz.keys() == expected, "changed floor boundary node IDs")

        def resultant(a, xyz=xyz):
            return sum(v * np.r_[1.0, xyz[t]] for t, v in a.items())

        require(
            np.allclose(resultant(loads), resultant(original), atol=1e-6, rtol=1e-9),
            "load projection",
        )
        if m == 1:
            require(
                loads.keys() == original.keys()
                and max(abs(loads[t] - w) for t, w in original.items()) < 1e-6,
                "nodal projection",
            )
        for form in ("ShellDKGQ", "ShellMITC4"):
            ops.wipe()
            ops.model("basic", "-ndm", 3, "-ndf", 6)
            ops.timeSeries("Linear", 1)
            ops.pattern("Plain", 1, 1)
            for t, (x, y) in xyz.items():
                ops.node(t, x, y, 0.0)
                ops.fix(t, 1, 1, 0, 0, 0, 1)
                if t in anchors:
                    for dof in (3, 4, 5):
                        ops.sp(t, dof, float(u[t][dof - 1]))
                ops.load(t, 0.0, 0.0, -loads[t], 0.0, 0.0, 0.0)
            ops.geomTransf("Linear", 1, 0.0, 0.0, 1.0)
            ops.section(
                "ElasticMembranePlateSection", 1, 2 * 33541020.0, 0.2, 0.070, 0.0
            )
            for i, cell in enumerate(cells):
                ops.element(form, i + 1, *cell, 1)
            for i, (tag, k, pair) in enumerate(pieces):
                e = beams[tag]
                q = e["properties"]
                ops.element(
                    "elasticBeamColumn",
                    100001 + i,
                    *pair,
                    q["A"],
                    q["E"],
                    q["G"],
                    q["J"] * js.get(e["object"], 1.0),
                    0.35 * q["Iy"],
                    0.35 * q["Iz"],
                    1,
                )
            ops.constraints("Transformation")
            ops.numberer("RCM")
            ops.system("UmfPack")
            ops.test("NormUnbalance", 1e-5, 8)
            ops.algorithm("ModifiedNewton", "-factorOnce")
            ops.integrator("LoadControl", 1.0)
            ops.analysis("Static")
            require(ops.analyze(1) == 0, "floor did not converge")
            ops.reactions()
            boundary = set(xyz) & anchors
            support = sum(ops.nodeReaction(t, 3) for t in boundary)
            require(abs(support - sum(loads.values())) < 1.0e-4, "floor equilibrium")
            err = max(abs(ops.nodeDisp(t, 3) - u[t][2]) for t in original)
            f_err = m_err = 0.0
            for i, (tag, k, pair) in enumerate(pieces):
                for j in (0, 1):
                    if k != j * (m - 1):
                        continue
                    a = np.asarray(ops.eleForce(100001 + i))[6 * j : 6 * j + 6]
                    b = force[tag][6 * j : 6 * j + 6]
                    f_err = max(f_err, abs(a[2] - b[2]))
                    m_err = max(m_err, max(abs(a[3:5] - b[3:5])))
                    detail.append(
                        {
                            "layout": name,
                            "storey": level,
                            "form": form,
                            "mesh": m,
                            "tag": tag,
                            "member": beams[tag]["object"],
                            "node": pair[j],
                            "Fz_kN": a[2],
                            "Mx_kNm": a[3],
                            "My_kNm": a[4],
                        }
                    )
            summary.append(
                {
                    "layout": name,
                    "storey": level,
                    "form": form,
                    "mesh": m,
                    "cells": len(cells),
                    "beam_parts": len(pieces),
                    "anchors": len(boundary),
                    "gravity_kN": sum(loads.values()),
                    "support_kN": support,
                    "change_at_original_nodes_mm": err * 1000,
                    "max_change_kN": f_err,
                    "max_change_kNm": m_err,
                    "model": sha256_file(path),
                    "domain": sha256_file(source),
                }
            )
            print(form, m, support, err * 1e3, f_err, m_err, flush=True)
            ops.wipe()
            if form == "ShellDKGQ" and m == 1:
                require(
                    err < 1.0e-7 and max(f_err, m_err) < 1.0e-3,
                    "inconsistent parent displacement or beam action",
                )
    target = output / "FloorMesh" / name / str(level)
    save(target / "Mesh.csv", summary)
    save(target / "Stations.csv", detail)
    if len(refinements) > 1:
        save(target / "Differences.csv", differences(detail))
    return summary


def differences(detail):
    """Compare identical piece ends. Opposite sides of a shared node are distinct. [REF docs/source/components/nbc105/net550_floor.py.md]"""
    by_form = defaultdict(lambda: defaultdict(dict))
    for row in detail:
        vals = by_form[row["form"]][int(row["mesh"])]
        key = (row["tag"], row["node"], row["member"])
        require(key not in vals, "duplicate end station")
        vals[key] = row
    output = []
    for form, meshes in by_form.items():
        sequence = sorted(meshes)
        for i, j in itertools.pairwise(sequence):
            a, b = meshes[i], meshes[j]
            require(a.keys() == b.keys(), "missing end station")
            for quantity in ("Fz_kN", "Mx_kNm", "My_kNm"):

                def delta(key, a=a, b=b, quantity=quantity):
                    return abs(float(a[key][quantity]) - float(b[key][quantity]))

                key = max(a, key=delta)
                output.append(
                    {
                        "form": form,
                        "coarse": i,
                        "fine": j,
                        "quantity": quantity,
                        "tag": key[0],
                        "node": key[1],
                        "member": key[2],
                        "start": a[key][quantity],
                        "end": b[key][quantity],
                        "max_abs_difference": delta(key),
                    }
                )
    return output
