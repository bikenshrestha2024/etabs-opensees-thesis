"""Independent signed nodal and member audit of the NET20 campaign.
[REF docs/validation/NET20_EQUILIBRIUM.md]
"""

import argparse
import itertools
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from components.nbc105.constants import NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as SHARE
from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file


def _sum(nodes, end, count):
    return np.column_stack(
        [np.bincount(nodes, weights=f, minlength=count) for f in end.T]
    )


def _condense(residual, xyz, diaphragms):
    # Rigid floor: ux_s = ux_m - dy * rz_m, uy_s = uy_m + dx * rz_m.
    for master, slaves in diaphragms:
        dx, dy = (xyz[slaves] - xyz[master]).T[:2]
        fx, fy, rz = residual[slaves][:, [0, 1, 5]].T
        residual[master, [0, 1, 5]] += [
            fx.sum(),
            fy.sum(),
            (rz + dx * fy - dy * fx).sum(),
        ]
        residual[np.ix_(slaves, [0, 1, 5])] = 0.0


def _intrinsic(end, x, u=None):
    """Resultants about end I. For PDelta include the translated axial force line."""
    balance = end.sum(axis=1)
    arm = x - x[:, :1]
    balance[:, 3:] += np.cross(arm, end[:, :, :3]).sum(axis=1)
    if u is not None:
        axis = arm[:, 1] / np.linalg.norm(arm[:, 1], axis=1)[:, None]
        axial = np.sum(axis * end[:, 1, :3], axis=1)[:, None]
        balance[:, 3:] += np.cross(u[:, 1] - u[:, 0], axial * axis)
    return balance


def _lateral(applied, inputs, ref, axis, factor, ecc):
    i = "XY".index(axis)
    exp = min(2.0, max(1.0, 0.75 + 0.5 * ref["period_s"]))
    terms = np.array(inputs["weights"]) * np.power(inputs["z"], exp)
    loads = factor * ref["esm_kN"] * terms / terms.sum()
    applied[inputs["masters"], i] += loads
    applied[inputs["masters"], 5] += (
        loads * (2 * i - 1) * ecc * 0.05 * inputs["width"][i]
    )
    return loads


def _script(text, proc):
    for line in text.split("proc " + proc + " ", 1)[1].split("\n}", 1)[0].splitlines():
        if line.strip():
            yield line.split()


def _patterns(text, model, count):
    # Compare the solver-export and physical model at each node including nodal moments.
    source = np.zeros((2, count, 6))
    for label, pattern in model["unfactored_patterns"].items():
        for n, vector in pattern.items():
            source[int(label == "Live"), int(n)] += vector
    errors = {}
    for key, live in (("gravity", 1.0), ("uls", 0.3)):
        actual = np.zeros_like(source)
        for a in _script(text, "_loads_" + key):
            if a[0] == "pattern":
                index = int(a[2] == "700002")
            if a[0] == "load":
                actual[index, int(a[1])] += np.asarray(a[2:], float)
        errors[key] = np.max(
            np.abs(actual - source * np.array([1.0, live])[:, None, None])
        )
    return source, errors


def _cases(complete, source, folder):
    dead, live = source
    inputs = complete["inputs"]
    d, l = inputs["strengthGravity"]
    yield "gravity", dead + live, 0.0
    yield "ULS_gravity", d * dead + l * live, 0.0
    for state in ("uls", "sls"):
        recorded = defaultdict(list)
        for row in rows(folder / f"{state}_static.csv"):
            recorded[row["case"]].append(float(row["Fi_kN"]))
        yield state + "_preload", dead + SHARE["other_live"] * live, 0.0
        for case, axis, factor, ecc, d, l in inputs["schedule"][state]:
            applied = d * dead + l * live
            ref = complete[state]["reference"][axis]
            fx = _lateral(applied, inputs, ref, axis, factor, ecc)
            yield case, applied, np.max(np.abs(fx - recorded[case]))


def _geometry(text, model, nodes, tags, sizes):
    lookup = {100001 + i: frame for i, frame in enumerate(model["frames"])}
    xyz = np.full((int(max(nodes)) + 1, 3), np.nan)
    elements, diaphragms, support, transformed = {}, [], [], set()
    for a in _script(text, "_structure_gravity"):
        if a[0] == "node":
            xyz[int(a[1])] = a[2:5]
        elif a[0] == "element":
            elements[int(a[2])] = a
        elif a[0] == "remove":
            del elements[int(a[2])]
        elif a[0] == "rigidDiaphragm":
            require(a[1] == "3", "unexpected diaphragm normal")
            diaphragms.append((int(a[2]), np.array(a[3:], int)))
        elif a[0] == "fix":
            flag = "".join(a[2:])
            if flag == "111111":
                support.append(int(a[1]))
            else:
                require(flag == "001110", "unexpected restraint")
        elif a[0] == "geomTransf" and "PDelta" in " ".join(a):
            require(
                "-jntOffset" not in a, "offset requires a separate balance formulation"
            )
            transformed.add(int(a[-4]))
    require(
        set(elements) == set(tags) and np.isfinite(xyz[nodes]).all(), "domain mismatch"
    )
    conn, families, beams = [], defaultdict(list), defaultdict(list)
    for tag, size in zip(tags, sizes):
        a = elements[tag]
        n = np.asarray(a[3 : 3 + size // 6], int)
        family = a[1]
        start = len(conn)
        if tag in lookup:
            frame = lookup[tag]
            family = frame["category"]
            require(
                frame["nodes"] == n.tolist() and int(a[11]) in transformed,
                "frame mismatch",
            )
            if family == "BEAM":
                beams[frame["object"]].append((frame["start"], start, start + 1))
        elif family == "ShellMITC4":
            family = {"500001": "slab", "500060": "wall", "8001280": "plate"}[a[-1]]
        if family == "ASDEmbeddedNodeElement":
            family += str(len(n))
        families[family].append(list(range(start, start + len(n))))
        conn.extend(n)
    return (
        xyz,
        np.asarray(conn),
        diaphragms,
        np.array(support),
        {k: np.asarray(r) for k, r in families.items()},
        beams,
    )


def _peak(out, prefix, vectors, labels):
    for suffix, data in (("kN", vectors[:, :3]), ("kNm", vectors[:, 3:])):
        i, j = np.unravel_index(np.abs(data).argmax(), data.shape)
        out[prefix + "_" + suffix] = abs(data[i, j])
        out[prefix + "_" + suffix + "_at"] = f"{labels[i]} {'XYZ'[j]}"


def _pairs(beams, conn, xyz):
    pairs = []
    for obj, segments in beams.items():
        segments.sort()
        for (_, i, j), (station, k, _) in itertools.pairwise(segments):
            require(conn[j] == conn[k], "missing beam station " + obj)
            # Compare global X bending on Y beams and global Y bending on X beams.
            m = 3 + int(np.argmax(np.abs(xyz[conn[j]] - xyz[conn[i]])) == 0)
            pairs.append((int(obj), station, j, k, m))
    return np.array(pairs).T


def _trace(out, pairs, end, merged, loads, conn, tag_at, xyz, shear, bending):
    obj, station, j, k, m = pairs
    j, k, m = j.astype(int), k.astype(int), m.astype(int)
    nodes = conn[j]
    # The numerical jump is minus the sum of the two resisting end vectors.
    jump = -(end[j, m] + end[k, m])
    slab = merged["slab"][nodes, m]
    other = sum(v[nodes, m] for v in merged.values()) + jump - slab
    mismatch = jump - (slab + other - loads[nodes, m])
    peak = int(np.argmax(abs(jump)))
    out.update(
        stations=len(j),
        peak_obj=int(obj[peak]),
        peak_node=nodes[peak],
        peak_jump_kNm=jump[peak],
        peak_slab_kNm=slab[peak],
        peak_other_kNm=other[peak],
        peak_loaded_kNm=loads[nodes[peak], m[peak]],
        max_unbalanced_jump_kNm=max(abs(mismatch)),
    )
    for i in np.flatnonzero((obj == 287) | (obj == 331) | (np.arange(len(j)) == peak)):
        n, moment, left, right = nodes[i], m[i], j[i], k[i]
        rec = {
            "layout": out["layout"],
            "case": out["case"],
            "beam": int(obj[i]),
            "node": n,
            "x_m": xyz[n, 0],
            "y_m": xyz[n, 1],
            "z_m": xyz[n, 2],
            "station_m": station[i],
            "left": tag_at[left],
            "right": tag_at[right],
            "moment_axis": "XYZ"[moment - 3],
            "jump_kNm": jump[i],
            "mismatch_kNm": mismatch[i],
            "slab_shear_kNm": shear[n, moment - 2],
            "slab_bending_kNm": bending[n, moment - 2],
        }
        for suffix, component in (("kNm", moment), ("kN", 2)):
            a, b = end[left, component], end[right, component]
            parts = {label: v[n, component] for label, v in merged.items()}
            parts["BEAM"] -= a + b
            rec["left_" + suffix], rec["right_" + suffix] = a, b
            for label in ("slab", "BRACE", "BEAM", "COLUMN", "wall", "plate"):
                rec[label + "_" + suffix] = parts.pop(label, 0.0)
            rec["other_" + suffix] = sum(parts.values())
            rec["load_" + suffix] = loads[n, component]
        yield rec


def _panel(dx, dy, e, nu, h):
    """Two 12-DOF stiffness matrices, ordered by (y, x) corner then Z, RX, RY."""
    # MITC4 on a rectangle ties tangential shear at each edge midpoint.
    # Each pair of parallel edge values interpolates linearly across the panel.
    shear, bending = np.zeros((2, 12, 12))
    w, rx, ry = np.eye(12).reshape(4, 3, 12).transpose(1, 0, 2)
    for a, b, length, rot in (([0, 2], [1, 3], dx, ry), ([0, 1], [2, 3], dy, -rx)):
        g = (w[b] - w[a]) / length + 0.5 * (rot[a] + rot[b])
        shear += g.T @ np.array([[2.0, 1.0], [1.0, 2.0]]) @ g / 6.0
    shear *= dx * dy * (5 / 6) * e * h / (2 * (1 + nu))
    flex = np.array([[1.0, nu, 0.0], [nu, 1.0, 0.0], [0.0, 0.0, (1.0 - nu) / 2.0]])
    sign_x = np.array([-1.0, 1.0, -1.0, 1.0])
    sign_y = np.array([-1.0, -1.0, 1.0, 1.0])
    for xi, eta in zip(sign_x / np.sqrt(3.0), sign_y / np.sqrt(3.0)):
        nx = sign_x * (1.0 + sign_y * eta) / (2 * dx)
        ny = sign_y * (1.0 + sign_x * xi) / (2 * dy)
        curve = np.array([nx @ ry, -ny @ rx, ny @ ry - nx @ rx])
        bending += curve.T @ flex @ curve
    bending *= dx * dy / 4.0 * e * h**3 / (12.0 * (1 - nu**2))
    return shear, bending


def _panels(text, ix, xyz, conn):
    x = xyz[conn[ix]]
    span = np.ptp(x, axis=1).round(6)
    rel = (x - x.min(axis=1)[:, None]).round(6)
    require(
        np.all((rel == 0.0) | (rel == span[:, None])) and not span[:, 2].any(),
        "nonrectangular or sloping slab",
    )
    corner = (rel[:, :, 0] > 0.0) + 2 * (rel[:, :, 1] > 0.0)
    require(np.all(np.sort(corner) == np.arange(4)), "irregular panel")
    ends = np.take_along_axis(ix, corner.argsort(axis=1), axis=1)
    for kind in ("gravity", "sls"):
        section = next(
            a
            for a in _script(text, "_structure_" + kind)
            if a[:3] == ["section", "ElasticMembranePlateSection", "500001"]
        )
        require(len(section) == 7, "unexpected shell section")
        for dx, dy, _ in np.unique(span, axis=0):
            group = ends[(span[:, 0] == dx) & (span[:, 1] == dy)]
            yield kind, group, _panel(dx, dy, *map(float, section[3:6]))


def _resolve_panels(panels, case, conn, disp, end):
    kind = "sls" if "sls" in case.lower() else "gravity"
    shear, bending = np.zeros((2, len(disp), 3))
    error = np.zeros(3)
    for state, ends, (ks, kb) in panels:
        if kind == state:
            nodes = conn[ends]
            u = disp[nodes, 2:5].reshape(-1, 12)
            vs = (u @ ks.T).reshape(-1, 3)
            vb = (u @ kb.T).reshape(-1, 3)
            shear += _sum(nodes.ravel(), vs, len(disp))
            bending += _sum(nodes.ravel(), vb, len(disp))
            discrepancy = vs + vb - end[ends.ravel(), 2:5]
            error = np.maximum(error, np.abs(discrepancy).max(axis=0))
    return shear, bending, error


def _targets(beams, conn, families, tag_at, model):
    objects = {i + 100001: frame["object"] for i, frame in enumerate(model["frames"])}
    node_map = {}
    for obj in ("287", "331"):
        for _, start, stop in beams[obj]:
            node_map[conn[start]] = node_map[conn[stop]] = obj
    family = np.empty(len(conn), object)
    for kind, ix in families.items():
        family[ix] = kind
    for n, beam in node_map.items():
        for ix in np.flatnonzero(conn == n):
            tag = int(tag_at[ix])
            yield (
                ix,
                {
                    "beam": beam,
                    "node": n,
                    "tag": tag,
                    "family": family[ix],
                    "object": objects.get(tag, ""),
                },
            )


def _incidents(name, case, targets, end, loads):
    """All branches, including wall and column interfaces at both physical ends."""
    keys = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
    seen = set()
    for ix, info in targets:
        n = info["node"]
        if n not in seen:
            seen.add(n)
            yield dict(
                layout=name,
                case=case,
                beam=info["beam"],
                node=n,
                tag="",
                family="applied",
                object="",
                **dict(zip(keys, loads[n])),
            )
        yield dict(layout=name, case=case, **info, **dict(zip(keys, end[ix])))


def _edge_terms(panels, beams, xyz, conn):
    """Coefficients for MITC4 shear transferred along the target beam edges."""
    for kind, ends, (ks, _) in panels:
        corners = conn[ends]
        for beam in ("287", "331"):
            for _, i, j in beams[beam]:
                a, b = conn[i], conn[j]
                length = xyz[b, 1] - xyz[a, 1]
                require(
                    length > 0.0 and np.allclose(xyz[a, [0, 2]], xyz[b, [0, 2]]),
                    "target beam axis changed",
                )
                for edge, other in ((0, 1), (1, 0)):
                    same = (corners[:, edge] == a) & (corners[:, edge + 2] == b)
                    for c, d in corners[same][:, [other, other + 2]]:
                        # Use rotation X at c to isolate Y shear from the perpendicular edge.
                        cross = -2.0 * ks[3 * (edge + 2), 3 * other + 1]
                        yield kind, beam, j, (a, b, c, d), length, cross


def _edges(name, case, edges, end, disp, tag_at):
    kind = "sls" if "sls" in case.lower() else "gravity"
    for state, beam, j, nodes, length, cross in edges:
        if state != kind:
            continue
        a, b, c, d = nodes
        g = (disp[b, 2] - disp[a, 2]) / length - (disp[b, 3] + disp[a, 3]) / 2.0
        h = (disp[d, 2] - disp[c, 2]) / length - (disp[d, 3] + disp[c, 3]) / 2.0
        yield {
            "layout": name,
            "case": case,
            "beam": beam,
            "segment": tag_at[j],
            "i": a,
            "j": b,
            "opposite_i": c,
            "opposite_j": d,
            "length_m": length,
            "gamma": g,
            "opposite_gamma": h,
            "beam_j_kN": end[j, 2],
            "direct_kN": 2 * g * cross,
            "adjacent_kN": h * cross,
            "panel_j_kN": (2 * g + h) * cross,
        }


def _paths(edges):
    """Summed slab-edge Y shear versus signed beam shear at the positive-Y end."""
    groups = defaultdict(list)
    for r in edges:
        groups[r["segment"]].append(r)
    require(len(groups) == 8, "incomplete target beam edges")
    for group in groups.values():
        first = group[0]
        rec = {
            k: first[k]
            for k in (
                "layout",
                "case",
                "beam",
                "segment",
                "i",
                "j",
                "length_m",
                "gamma",
                "beam_j_kN",
            )
        }
        panel = sum(r["panel_j_kN"] for r in group)
        beam = first["beam_j_kN"]
        aligned = "same" if beam * panel > 0 else "opposite or zero"
        yield dict(
            **rec,
            adjacent_panels=len(group),
            aligned_slab_j_kN=panel,
            sum_j_kN=panel + beam,
            direction=aligned,
            slab_fraction=panel / (panel + beam) if aligned == "same" else "",
        )


def _layout(root, study, name):
    folder = study / "Run" / name
    hashes = json.loads((folder / "Verified.json").read_bytes())
    tcl = study / "Tcl20" / f"{name}.tcl"
    receipt = next(r for r in rows(tcl.parent / "Audit.csv") if r["layout"] == name)
    require(receipt["tcl"] == sha256_file(tcl), "changed Tcl input")

    def checked(filename):
        path = folder / filename
        require(sha256_file(path) == hashes[filename], f"changed input {path}")
        return path

    model = json.loads(
        (root / name / "OpenSees_Complete_Model_Data_V118.json").read_bytes()
    )
    complete = json.loads(checked("complete.json").read_bytes())
    with np.load(checked("gravity_domain.npz")) as d:
        nodes, tags, sizes = d["nodes"], d["tags"], d["sizes"]
    text = tcl.read_text(encoding="utf-8-sig")
    xyz, conn, diaphragms, support, families, beams = _geometry(
        text, model, nodes, tags, sizes
    )
    masters = np.array([i for i, _ in diaphragms])
    require(
        masters.tolist() == complete["inputs"]["masters"] and len(support) == 32, name
    )
    source, err = _patterns(text, model, len(xyz))
    tag_at = np.repeat(tags, sizes // 6)
    pairs = _pairs(beams, conn, xyz)
    panels = list(_panels(text, families["slab"], xyz, conn))
    targets = list(_targets(beams, conn, families, tag_at, model))
    edges = list(_edge_terms(panels, beams, xyz, conn))
    audit, trace, members, incidents, shares, paths = [], [], [], [], [], []
    for case, loads, force_err in _cases(complete, source, folder):
        out = {
            "layout": name,
            "case": case,
            "nodes": len(nodes),
            "elements": len(tags),
            "gravity_input_error": err["gravity"],
            "preload_input_error": err["uls"],
            "Fi_error_kN": force_err,
        }
        with np.load(checked(case + "_domain.npz")) as d:
            for key, expected in (("nodes", nodes), ("tags", tags), ("sizes", sizes)):
                require(
                    np.array_equal(d[key], expected),
                    name + " " + case + " changed " + key,
                )
            end = d["global_end_forces"].reshape(-1, 6)
            disp = np.zeros((len(xyz), 6))
            disp[nodes] = d["displacements"]
        require(np.isfinite(end).all() and np.isfinite(disp).all(), "nonfinite archive")
        merged = {}
        for kind, ix in families.items():
            n = conn[ix]
            merged[kind] = _sum(n.ravel(), end[ix.ravel()], len(xyz))
            u = disp[n, :3] if kind in ("COLUMN", "BEAM", "BRACE") else None
            v = _intrinsic(end[ix], xyz[n], u)
            result = {"layout": name, "case": case, "family": kind, "elements": len(ix)}
            _peak(result, "element", v, tag_at[ix[:, 0]])
            members.append(result)
        residual = _sum(conn, end, len(xyz)) - loads
        _condense(residual, xyz, diaphragms)
        _peak(out, "diaphragm", residual[masters], masters)
        if not case.endswith("_preload"):
            reactions = np.loadtxt(checked(case + "_supports.csv"), delimiter=",")
            ids = reactions[:, 0].astype(int)
            require(
                set(ids) == set(support) and len(ids) == len(support),
                "reaction mismatch",
            )
            _peak(out, "reaction", residual[ids] - reactions[:, 1:], ids)
        residual[support] = 0.0
        _peak(out, "free", residual[nodes], nodes)
        shear, bending, error = _resolve_panels(panels, case, conn, disp, end)
        out.update(panel_error_kN=error[0], panel_error_kNm=max(error[1:]))
        trace.extend(
            _trace(out, pairs, end, merged, loads, conn, tag_at, xyz, shear, bending)
        )
        incidents.extend(_incidents(name, case, targets, end, loads))
        adjacent = list(_edges(name, case, edges, end, disp, tag_at))
        paths.extend(_paths(adjacent))
        shares.extend(adjacent)
        audit.append(out)
    require(len(audit) == len(list(folder.glob("*_domain.npz"))) == 36, "case coverage")
    return audit, trace, members, incidents, shares, paths


def main():
    """Trace the signed cases. [REF docs/validation/NET20_EQUILIBRIUM.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("study", type=Path)
    parser.add_argument("--layouts", nargs="+", choices=NAMES, default=NAMES)
    args = parser.parse_args()
    tables = {
        "Audit": [],
        "Trace": [],
        "Members": [],
        "Incidents": [],
        "Edges": [],
        "Paths": [],
    }
    for name in args.layouts:
        for dst, records in zip(tables.values(), _layout(args.root, args.study, name)):
            dst.extend(records)
        print(name, "audited", flush=True)
    dest = args.study / "Equilibrium"
    if tuple(args.layouts) != NAMES:
        dest /= "_".join(args.layouts)
    for title, data in tables.items():
        save(dest / (title + ".csv"), data)


if __name__ == "__main__":
    main()
