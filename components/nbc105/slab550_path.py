"""First-order signed floor transfer from the active CHS406/P36 runtime.
[REF docs/validation/SLAB550_PATH.md]
"""

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

CASES = ("Combined", "Slab", "Finish", "Partition", "Live")
NAMES = ("M1", "M0", "M3", "M5", "M2", "M4", "M6")
MODEL = "OpenSees_Complete_Model_Data_V118.json"
CONFIG = "OpenSees_Complete_Model_Config_V118.json"


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _transfer(down, slab):
    return down + slab


def _classify(counts):
    result = np.full(len(counts["beam"]), "interior", dtype="<U16")
    for label in ("brace", "beam", "column", "wall"):
        result[counts[label] > 0] = label
    beam_brace = (counts["beam"] > 0) & (counts["brace"] > 0)
    result[beam_brace & (result == "beam")] = "beam_brace"
    result[(counts["wall"] > 0) & (counts["column"] > 0)] = "column_wall"
    return result


def _loads(path, name, ops, nodes):
    values = np.zeros((5, max(nodes) + 1))
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            node = int(r["node"])
            xyz = [float(r[k + "_m"]) for k in "xyz"]
            _check(
                r["layout"] == name
                and np.allclose(ops.nodeCoord(node), xyz, atol=1.0e-7, rtol=0),
                "load coordinates",
            )
            for i, case in enumerate(CASES[1:], 1):
                values[i, node] += float(r[case.lower() + "_kN"])
    values[0] = values.sum(axis=0)
    _check(
        np.isfinite(values).all() and values.min() >= 0 and min(values.sum(axis=1)) > 0,
        "invalid load",
    )
    return values


def _solve(source, out, scratch):
    sys.dont_write_bytecode = True
    runtime = source / "OpenSees_Runtime_V118"
    sys.path.insert(0, str(runtime))
    import openseespy.opensees as ops

    from components.shared.shell_actions import FLOOR_SHELL
    from OpenSees_Complete_Export_V118 import build_complete_model

    _check(FLOOR_SHELL == "ShellDKGQ", "unexpected floor")
    scratch.mkdir()
    os.chdir(scratch)
    for f in source.glob("OpenSees*.json"):
        shutil.copyfile(f, scratch / f.name)
    for f in (source / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio").glob(
        "*/Inverted_V_Review.json"
    ):
        dest = scratch / f.relative_to(source)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, dest)
    os.environ.update(
        OPENSEES_SUPPORT_CASE="PHYSICAL_32",
        OPENSEES_GRAVITY_PROFILE="GRAVITY_1.0D_1.0L",
    )
    report = build_complete_model(
        scratch, mode="elastic", preload=False, first_order=True, limit_state="ULS"
    )
    base = np.array(report["gravity_base_support_tags"])
    _check(
        len(base) == 32 and report["geometric_transformation"] == "Linear",
        "unexpected boundary or geometric stiffness",
    )
    _check(
        len(report["damper_hosts"]["frames"])
        == {"M2": 20, "M4": 20, "M6": 40}.get(source.name, 0),
        "FVD host count",
    )
    nodes = np.array(ops.getNodeTags())
    tags = np.array(ops.getEleTags())
    xyz = np.array([ops.nodeCoord(int(n)) for n in nodes])
    cells = [ops.eleNodes(int(k)) for k in tags]
    sizes = np.array([len(c) * 6 for c in cells])
    types = np.array([ops.eleType(int(k)) for k in tags])
    path = out.parent.parent / "Loads" / (source.name + ".csv")
    loads = _loads(path, source.name, ops, nodes)
    out.mkdir(exist_ok=True, parents=True)
    np.savez(
        out / "Geometry.npz",
        nodes=nodes,
        xyz=xyz,
        tags=tags,
        types=types,
        sizes=sizes,
        conn=np.concatenate(cells),
        base=base,
        loads=loads,
    )
    for tag in ops.getPatterns():
        ops.remove("loadPattern", tag)
    _check(not ops.getPatterns(), "uncleared background loads")
    for i, values in enumerate(loads):
        key = 970001 + i
        steps = [0.0] * (len(loads) + 2)
        steps[i + 1] = 1.0
        ops.timeSeries("Path", key, "-dt", 1.0, "-values", *steps)
        ops.pattern("Plain", key, key)
        for n in np.flatnonzero(values):
            ops.load(int(n), 0.0, 0.0, -float(values[n]), 0.0, 0.0, 0.0)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("SparseGeneral", "-piv")
    ops.algorithm("Linear", "-factorOnce")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    for i, case in enumerate(CASES):
        _check(ops.analyze(1) == 0, "linear failure " + case)
        factors = np.array([ops.getLoadFactor(970001 + j) for j in range(len(loads))])
        _check(
            np.array_equal(factors, np.eye(len(loads))[i]), "overlap in load patterns"
        )
        ops.reactions()
        reactions = np.array([ops.nodeReaction(int(n)) for n in base])
        disp = np.array([ops.nodeDisp(int(n)) for n in nodes])
        forces = np.concatenate([ops.eleForce(int(k)) for k in tags])
        error = reactions[:, 2].sum() - loads[i].sum()
        print(source.name, case, loads[i].sum(), "residual", error, flush=True)
        _check(
            abs(error) < 0.001
            and np.isfinite(forces).all()
            and len(forces) == sum(sizes),
            "response mismatch",
        )
        np.savez(
            out / (case + ".npz"),
            nodes=nodes,
            displacements=disp,
            tags=tags,
            sizes=sizes,
            global_end_forces=forces,
            reactions=reactions,
            supports=base,
            factors=factors,
        )
    ops.wipe()
    identity = {
        f.name: _digest(f)
        for f in [
            scratch / MODEL,
            scratch / CONFIG,
            path,
            runtime / "components/model/assembly.py",
            runtime / "components/shared/shell_actions.py",
        ]
    }
    identity.update(
        layout=source.name, solver=ops.version(), floor=FLOOR_SHELL, report=report
    )
    (out / "Identity.json").write_text(json.dumps(identity, indent=2), encoding="utf-8")


def _run(source, out):
    env = {k: v for k, v in os.environ.items() if not k.startswith("OPENSEES_")}
    env.update(
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
    )
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        cmd = [
            sys.executable,
            "-B",
            "-X",
            "utf8",
            str(Path(__file__).resolve()),
            str(source),
            str(out),
            "--worker",
            str(Path(tmp) / source.name),
        ]
        with (out / "Solve.log").open("w", encoding="utf-8") as log:
            subprocess.run(
                cmd, env=env, stdout=log, stderr=subprocess.STDOUT, check=True
            )


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _save(path, records):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def _active_frames(frames, active_tags, host_objects):
    """Never query the solver for an omitted damper host or silently lose a CHS."""
    active = set(active_tags)
    omitted = {str(n) for n in host_objects}
    confirmed = set()
    result = []
    for tag, frame in enumerate(frames, 100001):
        label = str(frame["object"])
        if label in omitted:
            _check(
                frame["category"] == "BRACE" and tag not in active,
                f"damper host {label} is not an omitted brace",
            )
            confirmed.add(label)
        else:
            _check(tag in active, f"missing physical frame {label} at tag {tag}")
            result.append((tag, frame))
    _check(confirmed == omitted, "unmatched damper host")
    return result


def _domain(model, geometry, host_objects):
    tags, types, conn, sizes = (geometry[k] for k in ("tags", "types", "conn", "sizes"))
    family = np.full(len(tags), "auxiliary", dtype="<U16")
    family[types == "ShellDKGQ"] = "slab"
    family[types == "ShellMITC4"] = "wall"
    family[(types == "ElasticBeam3d") & (tags >= 9500000)] = "coupling"
    family[types == "ASDEmbeddedNodeElement"] = "tie"
    _check(np.all(np.diff(tags) > 0), "unsorted or duplicate solver IDs")
    for tag, fr in _active_frames(model["frames"], tags, host_objects):
        k = np.searchsorted(tags, tag)
        _check(types[k] == "ElasticBeam3d", "frame type mismatch")
        family[k] = fr["category"].lower()
    _check(
        np.count_nonzero(family == "slab") == 7000
        and np.count_nonzero(family == "beam") == 3300,
        "unexpected topology",
    )
    _check(
        np.count_nonzero(family == "wall") == 6800
        and np.count_nonzero(family == "coupling") == 600,
        "unexpected wall topology",
    )
    kinds = np.repeat(family, sizes // 6)
    total = geometry["loads"].shape[1]
    frame = {label: np.flatnonzero(kinds == label) for label in np.unique(kinds)}
    for label in ("brace",):
        frame.setdefault(label, np.array([], dtype=int))
    counts = {
        key: np.bincount(conn[index], minlength=total) for key, index in frame.items()
    }
    return frame, counts


def _balance(model, nodes, xyz, base, total, loads, forces, conn, reactions):
    residual = np.column_stack(
        [np.bincount(conn, weights=v, minlength=total) for v in forces.T]
    )
    residual[:, 2] += loads
    residual[base] -= reactions
    support = np.abs(residual[base]).max(axis=0)
    residual[base] = 0.0
    for g in model["diaphragms"]:
        m = g["master_tag"]
        sl = g["slave_node_tags"]
        x, y = (xyz[sl] - xyz[m]).T[:2]
        fx, fy, rz = residual[sl][:, [0, 1, 5]].T
        residual[m, [0, 1, 5]] += [fx.sum(), fy.sum(), (rz + x * fy - y * fx).sum()]
        residual[np.ix_(sl, [0, 1, 5])] = 0.0
    err = np.abs(residual[nodes]).max(axis=0)
    return {
        "vertical_kN": err[2],
        "free_kN": max(err[:3]),
        "free_kNm": max(err[3:]),
        "support_kN": max(support[:3]),
        "support_kNm": max(support[3:]),
    }


def _split(mask, kind, applied, transfer):
    out = {"applied_kN": applied[mask].sum()}
    for label in ("beam", "beam_brace", "column", "wall", "coupling", "interior"):
        value = transfer[mask & (kind == label)].sum()
        out[label + "_kN"] = value
        out[label + "_pct"] = value * 100 / out["applied_kN"]
    return out


def _report(source, out):
    identity = json.loads((out / "Identity.json").read_bytes())
    load_file = out.parent.parent / "Loads" / (source.name + ".csv")
    for f in (source / MODEL, source / CONFIG, load_file):
        _check(_digest(f) == identity[f.name], "source changed " + f.name)
    diagnostics = (
        source / "09_SOFTWARE_DIAGNOSTICS" / "LOAD_PATH" / "Gravity_Load_Path.csv"
    )
    reference = (
        {r["pattern"]: r for r in _rows(diagnostics)} if diagnostics.exists() else {}
    )
    model = json.loads((source / MODEL).read_bytes())
    with np.load(out / "Geometry.npz") as data:
        geom = dict(data)
    conn, nodes, base, loads = (geom[k] for k in ("conn", "nodes", "base", "loads"))
    frame, counts = _domain(model, geom, identity["report"]["damper_hosts"]["frames"])
    total = loads.shape[1]
    xyz = np.zeros((total, 3))
    xyz[nodes] = geom["xyz"]
    kind = _classify(counts)
    kind[(counts["coupling"] > 0) & (kind == "interior")] = "coupling"
    floor = counts["slab"] > 0
    interface = floor & np.isin(kind, ["column", "wall", "coupling"])
    _check(
        set(kind[base]) == {"column", "wall"}
        and np.count_nonzero(kind[base] == "column") == 18,
        "unexpected support assignments",
    )
    _check(not np.any(loads[:, ~floor]), "load outside slab domain")
    rows, story, supports = [], [], []
    name = source.name
    cases = {"Finish": "Floor Finish", "Partition": "Partition", "Live": "Live"}
    differences = {}
    for i, case in enumerate(CASES):
        with np.load(out / (case + ".npz")) as d:
            for key, expected in (
                ("nodes", nodes),
                ("sizes", geom["sizes"]),
                ("tags", geom["tags"]),
                ("supports", base),
                ("factors", np.eye(5)[i]),
            ):
                _check(np.array_equal(d[key], expected), "case identity")
            for key in ("displacements", "global_end_forces", "reactions"):
                if i == 0:
                    differences[key] = d[key].copy()
                else:
                    differences[key] -= d[key]
            f = d["global_end_forces"].reshape(-1, 6)
            rx = d["reactions"]
        down = loads[i]
        response = {
            k: np.bincount(conn[ix], weights=f[ix, 2], minlength=total)
            for k, ix in frame.items()
        }
        transfer = _transfer(down, response["slab"])
        error = _balance(model, nodes, xyz, base, total, down, f, conn, rx)
        face = {
            key: response[key][interface].sum() for key in ("beam", "brace", "slab")
        }
        direct = down[interface].sum()
        denominator = down.sum() - direct
        row = {"layout": name, "case": case, **_split(floor, kind, down, transfer)}
        row.update(
            reaction_kN=rx[:, 2].sum(),
            residual_kN=rx[:, 2].sum() - down.sum(),
            column_base_pct=rx[kind[base] == "column", 2].sum() * 100 / down.sum(),
            max_interior_transfer_kN=np.max(
                abs(transfer[floor & (kind == "interior")])
            ),
            max_tie_at_beam_only_kN=np.max(
                abs(response["tie"][floor & (kind == "beam")])
            ),
            **error,
        )
        row.update(
            at_interface_applied_kN=direct,
            arriving_kN=denominator,
            beam_arrival_kN=face["beam"],
            brace_arrival_kN=face["brace"],
            slab_arrival_kN=face["slab"],
            arrival_error_kN=sum(face.values()) - denominator,
        )
        for key, value in face.items():
            row[key + "_arrival_pct"] = 100 * value / denominator
        ref = reference.get(cases.get(case, ""))
        row["claude_beams_pct"] = float(ref["beams_bring_percent"]) if ref else ""
        row["delta_pp"] = (
            row["beam_arrival_pct"] - row["claude_beams_pct"] if ref else ""
        )
        row["base_delta_pp"] = (
            row["column_base_pct"] - float(ref["base_columns_percent"]) if ref else ""
        )
        rows.append(row)
        for diaphragm in model["diaphragms"]:
            number = diaphragm["storey_number"]
            mask = floor & np.isclose(
                xyz[:, 2], diaphragm["master_xyz"][2], rtol=0, atol=1.0e-6
            )
            story.append(
                {
                    "layout": name,
                    "case": case,
                    "storey": number,
                    **_split(mask, kind, down, transfer),
                }
            )
        for n, vec in zip(base, rx):
            supports.append(
                {
                    "layout": name,
                    "case": case,
                    "node": n,
                    "base": kind[n],
                    **dict(
                        zip(
                            ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"),
                            vec,
                        )
                    ),
                }
            )
    check = {"layout": name}
    for key, data in differences.items():
        v = np.abs(data.reshape(-1, 6))
        check[key + "_translation"] = v[:, :3].max()
        check[key + "_rotation"] = v[:, 3:].max()
    return rows, story, supports, check


def _tables(source, out, layouts):
    records, storeys, base, checks = [], [], [], []
    for name in sorted(layouts):
        rows, supports, reactions, check = _report(source / name, out / name)
        records.extend(rows)
        storeys.extend(supports)
        base.extend(reactions)
        checks.append(check)
    dest = out if set(layouts) == set(NAMES) else out / ("_".join(layouts) + "_tables")
    dest.mkdir(parents=True, exist_ok=True)
    for title, table in (
        ("Transfers", records),
        ("Storeys", storeys),
        ("Supports", base),
        ("Superposition", checks),
    ):
        _save(dest / (title + ".csv"), table)


def main():
    """Run in separate interpreters. [REF docs/validation/SLAB550_PATH.md]"""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--worker", type=Path)
    p.add_argument("--tables-only", action="store_true")
    p.add_argument("--layouts", nargs="+", choices=NAMES, default=NAMES)
    args = p.parse_args()
    if args.worker:
        _solve(args.source, args.out, args.worker)
        return
    for name in () if args.tables_only else args.layouts:
        _run(args.source.resolve() / name, args.out.resolve() / name)
        print(name, "complete", flush=True)
    _tables(args.source, args.out, args.layouts)


if __name__ == "__main__":
    main()
