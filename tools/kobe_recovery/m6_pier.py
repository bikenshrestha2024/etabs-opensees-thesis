"""Probe individual U-shaped wall sections using measured floor-to-floor kinematics."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np


def kinematics(path, level, end):
    with path.open(encoding="utf-8-sig") as f:
        samples = [
            r
            for r in csv.DictReader(f)
            if int(r["storey"]) == level and float(r["time_s"]) <= end + 1e-9
        ]
    values = np.array(
        [
            [
                float(r[k])
                for k in ("time_s", "drift_X", "drift_Y", "interstorey_RZ_rad")
            ]
            for r in samples
        ]
    )
    if (
        len(values) < 2
        or not np.isfinite(values).all()
        or values[0, 0] != 0
        or not np.all(np.diff(values[:, 0]) > 0)
        or abs(values[-1, 0] - end) > 1e-8
    ):
        raise ValueError("Need complete, ordered accepted motion to this clock")
    return values


def displacement(values, x, y, height):
    return np.broadcast_arrays(
        height * values[:, 1] - (y - 9) * values[:, 3],
        height * values[:, 2] + (x - 12) * values[:, 3],
        values[:, 3],
    )


def cross_section(model, level, east):
    """An outer U or the continuous central H. Excludes header and slab panels."""
    zs = [0.0] + sorted(p["master_xyz"][2] for p in model["diaphragms"])
    low, high = zs[level - 1 : level + 1]
    panels = []
    for row in model["shells"]:
        if row["category"] != "SHEAR WALL":
            continue
        pts = [model["nodes"][str(n)] for n in row["nodes"]]
        if min(p[2] for p in pts) < low - 1e-7 or max(p[2] for p in pts) > high + 1e-7:
            continue
        if east == "centre":
            selected = all(10 - 1e-7 <= p[0] <= 14 + 1e-7 for p in pts)
        else:
            selected = all(
                (p[0] >= 16 - 1e-7 if east else p[0] <= 8 + 1e-7) for p in pts
            )
        if selected:
            panels.append(row)
    if (len(panels), len({r["object"] for r in panels})) != (
        (70, 5) if east == "centre" else (50, 3)
    ):
        raise ValueError("Check U-wall geometry or mesh")
    return low, high, panels


def section_load(panels, xyz, z, forces):
    loads = defaultdict(float)
    for r in panels:
        _, _, a, b = r["nodes"]
        if abs(xyz[a][2] - z) > 1e-7:
            continue
        span = xyz[b] - xyz[a]
        axis = "X" if abs(span[0]) > abs(span[1]) else "Y"
        # 8 two-metre piers in X, three six-metre webs in Y. A proxy, not a measured pier force.
        w = float(forces["wall_" + axis + "_kN"]) / (16 if axis == "X" else 18)
        for n in (a, b):
            loads[n] += np.linalg.norm(span) * w / 2
    if len(loads) != (15 if len(panels) == 70 else 11) or min(loads.values()) <= 0:
        raise ValueError("Missing positive axial proxy loads")
    return dict(loads)


def impose(api, top, coords, motion, height):
    for i, n in enumerate(top):
        x, y, _ = coords[n]
        for dof, series in zip((1, 2, 6), displacement(motion, x, y, height)):
            tag = 100 + 10 * i + dof
            api.timeSeries(
                "Path", tag, "-dt", 1.0, "-values", *series.tolist(), "-useLast"
            )
            api.pattern("Plain", tag, tag)
            api.sp(n, dof, 1.0)


def setup(api, test, tol, algorithm):
    api.wipeAnalysis()
    api.constraints("Transformation")
    api.numberer("RCM")
    api.system("UmfPack")
    api.test(test, tol, 48)
    api.algorithm(algorithm)
    api.integrator("LoadControl", 1.0)
    api.analysis("Static")


def pier(h, m, cages, zones, forces, level, east, motion, variant):
    api = h.ops
    api.wipe()
    api.model("basic", "-ndm", 3, "-ndf", 6)
    low, high, panels = cross_section(m, level, east)
    xyz = {
        n: np.array(m["nodes"][str(n)])
        for n in sorted({n for p in panels for n in p["nodes"]})
    }
    base = [n for n in xyz if abs(xyz[n][2] - low) < 1e-7]
    top = [n for n in xyz if abs(xyz[n][2] - high) < 1e-7]
    if len(top) != 11 or len(base) != 11:
        raise ValueError("Unexpected pier cut")
    for n, p in xyz.items():
        api.node(n, *p)
    for n in base:
        api.fix(n, 1, 1, 1, 1, 1, 1)
    peer = h.layered.core.peer_single_source()

    class ShellTags(h.layered.LayeredSectionTags):
        def nDMaterial(self, kind, tag, *args):
            if (
                variant in ("elastic_web", "elastic_both")
                and kind == "PlasticDamageConcretePlaneStress"
            ):
                return super().nDMaterial("ElasticIsotropic", tag, *args[:2])
            return super().nDMaterial(kind, tag, *args)

    class Core:
        def __getattr__(self, key):
            return getattr(api, key)

        def nDMaterial(self, kind, tag, *args):
            if variant.startswith("damage") and kind == "FSAM":
                web = peer["wall_concrete"]
                return api.nDMaterial(
                    "PlasticDamageConcretePlaneStress",
                    tag,
                    r["properties"]["E"],
                    r["properties"]["nu"],
                    1000 * abs(web["ft"]),
                    1000 * float(cages[r["object"]]["confined_fcc_mpa"]),
                )
            if variant in ("elastic_core", "elastic_both") and kind == "FSAM":
                return api.nDMaterial(
                    "ElasticIsotropic", tag, r["properties"]["E"], r["properties"]["nu"]
                )
            return api.nDMaterial(kind, tag, *args)

    h.layered.core._define_layered_wall(ShellTags(), panels[0]["properties"], peer)
    count = 0
    for i, r in enumerate(panels, 1):
        nodes = tuple(r["nodes"])
        section = h.layered.WALL_SECTION
        if zone := zones.get(nodes):
            section = h.confined.OFFSET + 2 * i
            h.confined.section(
                Core(), section, r["properties"], cages[r["object"]], zone, peer
            )
            count += 1
        api.element("ShellMITC4", i, *nodes, section)
    loads = section_load(panels, xyz, high, forces)
    api.timeSeries("Path", 1, "-dt", 1.0, "-values", 0.0, 1.0, "-useLast")
    impose(api, top, xyz, np.vstack([motion[0], motion]), high - low)
    api.pattern("Plain", 1, 1)
    for n, w in loads.items():
        api.load(n, 0.0, 0.0, -w, 0.0, 0.0, 0.0)
    setup(api, "NormDispIncr", 1e-8, "Newton")
    api.integrator("LoadControl", 0.2)
    if api.analyze(5):
        raise ValueError("Axial proxy did not converge")
    correct = variant in ("polish", "polish_half")
    stricter = variant == "residual" or correct or variant.startswith("damage")
    test, tol = ("NormUnbalance", 1e-4) if stricter else ("NormDispIncr", 1e-8)
    setup(api, test, tol, "Newton")
    rows = []
    rejected = []
    allnodes = list(xyz)
    origin = np.array([12.0, 9.0, low])
    radii = np.array([xyz[n] - origin for n in allnodes])
    free = np.array(
        [
            [n not in base and (n not in top or j not in (0, 1, 5)) for j in range(6)]
            for n in allnodes
        ]
    )
    weights = np.array([loads.get(n, 0.0) for n in allnodes])
    constrained = ~free
    means = np.array([xyz[n] for n in top])
    peak_at = (0.0, 0.0, 0, 0)
    while api.getTime() < len(motion) - 1e-9:
        start = api.getTime() - 1
        t0 = int(start)
        dt = min((0.5 if variant.endswith("half") else 1.0), t0 + 1 - start)
        for b in range(8):
            method = "NewtonLineSearch" if b else "Newton"
            api.algorithm(method)
            api.integrator("LoadControl", dt)
            if api.analyze(1) == 0:
                break
            if abs(api.getTime() - 1 - start) > 1e-9:
                raise ValueError("Failed rollback")
            rejected.append(
                [
                    float(np.interp(start, np.arange(len(motion)), motion[:, 0])),
                    dt * (motion[t0 + 1, 0] - motion[t0, 0]),
                    method,
                ]
            )
            if b:
                dt /= 2
        else:
            break
        step = api.getTime() - 1
        real = float(np.interp(step, np.arange(len(motion)), motion[:, 0]))
        last_test = api.testNorms()[api.testIter() - 1]
        rhs = np.max(np.abs(api.printB("-ret")))
        initial_rhs = rhs
        correction = 0
        if correct:
            # Static submodel only. Hold prescribed displacements, re-solve after a state switch.
            while rhs > tol and correction < 8:
                api.integrator("LoadControl", 0.0)
                if api.analyze(1) != 0:
                    correction = -1
                    break
                correction += 1
                rhs = np.max(np.abs(api.printB("-ret")))
                if abs(api.getTime() - 1 - step) > 1e-10:
                    raise ValueError("Clock advanced")
        api.reactions()
        r = np.array([api.nodeReaction(n) for n in allnodes])
        unbalanced = np.where(free, r, 0.0)
        idx = np.unravel_index(np.argmax(abs(unbalanced)), unbalanced.shape)
        if abs(unbalanced[idx]) > peak_at[0]:
            peak_at = (
                float(abs(unbalanced[idx])),
                real,
                allnodes[idx[0]],
                int(idx[1]) + 1,
            )
        applied = np.where(constrained, r, 0.0)
        applied[:, 2] -= weights
        base_r = applied[[allnodes.index(n) for n in base]].sum(axis=0)
        balance = applied.sum(axis=0)
        balance[3:] += np.cross(radii, applied[:, :3]).sum(axis=0)
        disps = np.array([api.nodeDisp(n) for n in top])
        target = np.array(
            [np.interp(step, np.arange(len(motion)), v) for v in motion.T]
        ).reshape(1, -1)
        expected = np.column_stack(
            displacement(target, means[:, 0], means[:, 1], high - low)
        )
        if (
            np.max(abs(disps[:, [0, 1, 5]] - expected)) > 1e-9
            or not np.isfinite(r).all()
        ):
            raise ValueError("Inconsistent prescribed displacements or forces")
        rows.append(
            [
                real,
                *base_r[:3],
                np.max(abs(unbalanced[:, :3])),
                np.max(abs(unbalanced[:, 3:])),
                np.max(abs(balance[:3])),
                np.max(abs(balance[3:])),
                api.testIter(),
                rhs,
                last_test,
                initial_rhs,
                correction,
            ]
        )
        if correct and (correction < 0 or rhs > tol):
            break
    api.wipe()
    if not rows:
        raise ValueError("No converged step")
    data = np.array(rows)
    return dict(
        objects=sorted({p["object"] for p in panels}),
        confined=count,
        proxy_kN=sum(loads.values()),
        target_s=float(motion[-1, 0]),
        accepted_s=rows[-1][0],
        steps=len(rows),
        rejected=rejected,
        peak_free_residual=peak_at,
        peaks=np.max(abs(data[:, 1:]), axis=0).tolist(),
    ), data


def run(study, folder, end, level, east, variants):
    if Path("edge_history.py").exists():
        import edge_history as h
    else:
        import history as h
    case = study / folder
    d = study / "Load_Path"
    d.mkdir(exist_ok=True)
    m = json.loads((case / "model/OpenSees_Complete_Model_Data_V118.json").read_bytes())
    if json.loads((case / "Native_Device_Assignment.json").read_bytes())[
        "model_sha256"
    ] != h.digest(case / "model/OpenSees_Complete_Model_Data_V118.json"):
        raise ValueError("Check source digest")
    cages, zones = h.remap(SimpleNamespace(payload=m))
    with (study.parent / "Edge_Beams/Gravity/M6/Seismic_Storeys.csv").open(
        encoding="utf-8-sig"
    ) as f:
        force = next(r for r in csv.DictReader(f) if int(r["storey"]) == level)
    motion = kinematics(case / "Storey_Centre_History.csv", level, end)
    for v in variants:
        result, rows = pier(h, m, cages, zones, force, level, east, motion, v)
        file = d / f"Pier_{folder}_{level}_{'E' if east else 'W'}_{v}"
        header = "history_s,Fx_kN,Fy_kN,Fz_kN,free_force_kN,free_moment_kNm,net_force_kN,net_moment_kNm,iterations,max_rhs_mixed,test_norm,initial_rhs_mixed,corrections"
        np.savetxt(
            file.with_suffix(".csv"), rows, delimiter=",", header=header, comments=""
        )
        result.update(
            model=h.digest(case / "model/OpenSees_Complete_Model_Data_V118.json"),
            version=h.ops.version(),
            method=v,
            columns=header.split(",")[1:],
            case=folder,
            storey=level,
            east=east,
        )
        file.with_suffix(".json").write_text(
            json.dumps(result, indent=2, allow_nan=False)
        )
        print(
            file.name, rows[-1][0], len(result["rejected"]), result["peaks"], flush=True
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder")
    p.add_argument("end_s", type=float)
    p.add_argument("level", type=int)
    p.add_argument("side", choices=["E", "W"])
    p.add_argument(
        "variants",
        nargs="+",
        choices=[
            "regular",
            "half",
            "residual",
            "elastic_core",
            "elastic_web",
            "elastic_both",
            "polish",
            "polish_half",
            "damage",
            "damage_half",
        ],
    )
    a = p.parse_args()
    run(Path("M6_Edge_Kobe"), a.folder, a.end_s, a.level, a.side == "E", a.variants)
