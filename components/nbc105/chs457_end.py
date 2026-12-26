"""Recover simultaneous brace forces at the chevron work point. No history solve.
[REF docs/validation/CHS457_END.md]
"""

from collections import defaultdict
from math import hypot, isclose, isfinite, pi, sqrt
from pathlib import Path

import numpy as np

from components.nbc105 import chs457_brace as b
from components.nbc105 import chs457_connections as c
from components.nbc105 import chs457_forces as ff
from components.nbc105.p28_linear import NAMES, require, rows, save

GUARD = c.brace("CHS457")["connection_kN"]
COUNTS = {
    "gravity": 1,
    "ULS_gravity": 1,
    "ESM_ULS": 16,
    "IS_INITIAL": 8,
    "MRSM_ULS": 6,
    "ESM_SLS": 8,
    "MRSM_SLS": 6,
}


def detail(force):
    """AISC 360 D5 lug limits and independent elastic indices, kN and mm.
    [REF docs/validation/CHS457_END.md]
    """
    require(isfinite(force) and force >= 0, "pin force")
    # One central eye between symmetric cheeks. Each cheek resists half the load.
    d, t, side, w, a, gap = 330, 160, 80, 590, 180, 5
    middle = c.eye(d, d + 1, t, w, a)
    outer = c.eye(d, d + 1, side, w, a)
    span = t + side + 2 * gap
    moment = force * span / 4000
    sigma = moment * 1e6 / (pi * d**3 / 32)
    tau = 4 / 3 * force * 1000 / (2 * pi * d**2 / 4)
    area = pi * b.T * (b.D - b.T)
    shoulder = pi * 40 * (b.D - 40)
    return {
        "load_kN": force,
        "pin_mm": d,
        "bore_mm": d + 1,
        "eye_mm": t,
        "cheek_mm": side,
        "width_mm": w,
        "end_mm": a,
        "side_gap_mm": gap,
        "stack_mm": t + 2 * (gap + side),
        "bearing_span_mm": span,
        "eye_index": force / min(middle.values()),
        "cheeks_index": force / (2 * min(outer.values())),
        "pin_M_kNm": moment,
        "pin_index": hypot(sigma, sqrt(3) * tau) / (0.9 * c.FY),
        "neck_index": force * 1000 / (0.9 * c.FY * area),
        "shoulder_index": force * 1000 / (0.9 * c.FY * shoulder),
        "shoulder_mm": 40,
        "neck_mm": b.T,
        "release": "OPEN",
    }


def _resultant(g, e):
    require(
        g.shape == e.shape == (2, 3)
        and np.all(np.isfinite(g))
        and np.all(np.isfinite(e))
        and np.all(e >= 0),
        "pair",
    )
    return abs(g.sum(axis=0)) + e.sum(axis=0)


def _read(folder, key, files, tags, modal=False):
    path = key + ("_elements.npz" if modal else "_domain.npz")
    require(path in files, "missing recorded actions")
    with np.load(folder / path, allow_pickle=False) as arc:
        ids, sizes, all_ends = [arc[k] for k in ("tags", "sizes", "global_end_forces")]
    at = {int(t): i for i, t in enumerate(ids)}
    index = np.array([at[tag] for tag in tags])
    require(
        len(ids) == len(at) == len(sizes)
        and np.all(sizes[index] == 12)
        and len(all_ends) == sum(sizes),
        "end width",
    )
    offset = (np.cumsum(sizes) - sizes)[index]
    data = all_ends[offset[:, None] + np.arange(12)].reshape(-1, 2, 6)
    require(
        np.isfinite(data).all() and np.max(np.abs(data[:, :, 3:])) < 1e-6,
        "released end moment",
    )
    if modal:
        require(np.all(data >= 0), "spectrum sign")
    return data[:, :, :3]


def _pairs(source, study, name, reference, forces, geometry):
    info, _, _, case, current, files = ff.verify(source, study, name, geometry=geometry)
    require(
        all(info[k] == reference[k] for k in ("model", "config", "manifest")),
        "model identity",
    )
    frames = case.payload["frames"]
    by_node = defaultdict(list)
    for tag, r in forces.items():
        f = frames[tag - ff.BASE]
        require(
            f["category"] == "BRACE"
            and f["object"] == r["brace"]
            and isclose(f["length"], c.L),
            "leg identity",
        )
        by_node[f["nodes"][1]].append(tag)
    pairs = [sorted(v) for v in by_node.values()]
    require(
        len(forces) == c.COUNTS[name] and all(len(p) == 2 for p in pairs), "apex count"
    )
    tags = np.ravel(pairs)
    basis = np.array([frames[t - ff.BASE]["basis"][0] for t in tags])
    require(
        np.allclose(basis[:, 2], c.RISE / c.L)
        and np.allclose(basis[::2, :2] + basis[1::2, :2], 0, atol=1e-8),
        "chevron geometry",
    )
    folder = study / "Run" / name
    for group, keys in ff.members._cases(current["inputs"]).items():
        label = group.removesuffix("_bound")
        modal = label.startswith("MRSM")
        if modal:
            pre = _read(folder, keys[0][:3] + "_preload", files, tags)
        cmax = np.zeros(len(tags))
        tmax = cmax.copy()
        for key in keys:
            raw = _read(folder, key, files, tags, modal)
            g = pre if modal else raw
            e = raw if modal else np.zeros_like(raw)
            axial = np.einsum("ijk,ik->ij", g, basis) * np.array([-1.0, 1.0])
            radius = np.einsum("ijk,ik->ij", e, abs(basis))
            cmax = np.maximum(cmax, np.max(radius - axial, axis=1))
            tmax = np.maximum(tmax, np.max(radius + axial, axis=1))
            for i, (node, (left, right)) in enumerate(zip(by_node, pairs, strict=True)):
                sl = slice(i * 2, i * 2 + 2)
                # Brace action on the support is the negative of element J response.
                centre = -g[sl, 1, :]
                bound = e[sl, 1, :]
                h = np.argmax(abs(basis[2 * i, :2]))
                xyz = _resultant(centre, bound)
                line = centre.sum(axis=0)
                span = bound.sum(axis=0)
                yield {
                    "layout": name,
                    "action": label,
                    "case": key,
                    "apex": node,
                    "first_tag": left,
                    "second_tag": right,
                    "plane": "XY"[h],
                    "signed": not modal,
                    "first_N_kN": axial[2 * i, 1],
                    "second_N_kN": axial[2 * i + 1, 1],
                    "first_bound_kN": radius[2 * i, 1],
                    "second_bound_kN": radius[2 * i + 1, 1],
                    "leg_kN": np.max(abs(axial[sl]) + radius[sl]),
                    "H_centre_kN": line[h],
                    "V_centre_kN": line[2],
                    "cross_centre_kN": line[1 - h],
                    "H_radius_kN": span[h],
                    "V_radius_kN": span[2],
                    "cross_radius_kN": span[1 - h],
                    "H_kN": xyz[h],
                    "V_kN": xyz[2],
                    "cross_kN": xyz[1 - h],
                    "end_vector_kN": np.max(np.linalg.norm(abs(g[sl]) + e[sl], axis=2)),
                }
        for tag, ct, tt in zip(tags, cmax, tmax, strict=True):
            for sign, v in (("C", ct), ("T", tt)):
                require(
                    isclose(
                        v, float(forces[tag][label + "_" + sign + "_kN"]), abs_tol=1e-6
                    ),
                    "leg envelope mismatch",
                )


def replay(data):
    """Audit paired signed and bounded actions, return 35 active summaries.
    [REF docs/validation/CHS457_END.md]
    """
    groups = defaultdict(list)
    for row in data:
        key = row["layout"], row["action"]
        require(key[0] in c.COUNTS and key[1] in COUNTS, "unknown pair")
        groups[key].append(row)
    require(len(groups) == len(c.COUNTS) * len(COUNTS), "missing combinations")
    checks = []
    for (name, label), group in sorted(groups.items()):
        pairs = defaultdict(set)
        for r in group:
            pairs[r["apex"]].add(r["case"])
            require(
                str(r["signed"]) == str(not label.startswith("MRSM")), "sign metadata"
            )
            for axis in ("H", "V", "cross"):
                core = float(r[axis + "_centre_kN"])
                radius = float(r[axis + "_radius_kN"])
                require(
                    isfinite(core)
                    and isfinite(radius)
                    and radius >= 0
                    and (label.startswith("MRSM") or radius == 0)
                    and isclose(abs(core) + radius, float(r[axis + "_kN"])),
                    "pair components",
                )
            require(
                0 <= float(r["leg_kN"]) <= float(r["end_vector_kN"]) + 1e-6
                and isfinite(float(r["end_vector_kN"])),
                "leg resultant",
            )
        require(
            len(pairs) * 2 == c.COUNTS[name]
            and len(group) == len(pairs) * COUNTS[label]
            and all(
                len(v) == COUNTS[label] and v == next(iter(pairs.values()))
                for v in pairs.values()
            ),
            "coverage",
        )
        check = {
            "layout": name,
            "action": label,
            "pairs": len(pairs),
            "rows": len(group),
            "type": "COMPONENT BOUND" if label.startswith("MRSM") else "SIGNED CASES",
        }
        for quantity in ("leg", "end_vector", "H", "V", "cross"):
            key = quantity + "_kN"
            peak = max(group, key=lambda r: float(r[key]))
            check[key] = float(peak[key])
            check[quantity + "_apex"] = peak["apex"]
            check[quantity + "_case"] = peak["case"]
        design = detail(check["end_vector_kN"])
        checks.append(
            check
            | {
                k: design[k]
                for k in (
                    "eye_index",
                    "cheeks_index",
                    "pin_index",
                    "neck_index",
                    "shoulder_index",
                    "release",
                )
            }
        )
    return checks


def _emit(out, data):
    checks = replay(data)
    summary = []
    result = {}
    for name in NAMES:
        r = {"layout": name, "braces": c.COUNTS.get(name, 0)}
        group = {item["action"]: item for item in checks if item["layout"] == name}
        for label in COUNTS:
            for col in ("leg_kN", "neck_index", "pin_index", "H_kN", "V_kN"):
                r[label + "_" + col] = group.get(label, {}).get(col, "")
        r["release"] = "OPEN" if group else "NO STEEL LEGS"
        summary.append(r)
    section = b.section("A1085_A")
    result["Detail"] = [
        {"action": key, **detail(value)}
        for key, value in [
            ("Upper target", GUARD),
            ("AISC expected tension", section["F2_T_kN"]),
            ("AISC expected compression", section["F2_C_kN"]),
        ]
    ]
    result.update(Summary=summary, Actions=data, Checks=checks)
    for key, table in result.items():
        save(out / (key + ".csv"), table)
    return summary


def build(study, out, *, geometry=None):
    """Read the original signed CHS457 force receipts and write four CSVs.
    [REF docs/validation/CHS457_END.md]
    """
    study, out = Path(study), Path(out)
    source = study.with_name("Common480_SHS350x16_R84x15_P28")
    data = []
    ref = rows(study / "Forces/Braces.csv")
    layouts = rows(study / "Forces/Layouts.csv")
    require(
        len(ref) == sum(c.COUNTS.values())
        and tuple(r["layout"] for r in layouts) == tuple(NAMES),
        "layout counts",
    )
    for r in layouts:
        name = r["layout"]
        require(
            int(r["steel"]) == c.COUNTS.get(name, 0) and int(r["supports"]) == 32,
            "layout change",
        )
        if name in c.COUNTS:
            forces = {int(row["tag"]): row for row in ref if row["layout"] == name}
            data.extend(_pairs(source, study, name, r, forces, geometry))
    return _emit(out, data)
