"""Compare symmetric X damper bays on the private OpenSees shared-joint tower.

Run from One_Metre. Each candidate gets its own gravity preload and modal basis.
The coupled Maxwell screen is for ranking, separate from nonlinear tower runs.
"""

import argparse
import csv
import os
import sys
from pathlib import Path

if __package__:
    from . import m6_shared_sizing as sizing
else:
    import m6_shared_sizing as sizing
require, read, digest = sizing.require, sizing.read, sizing.digest

# X endpoints are 6 m apart. A pair has both rising diagonals in elevation.
GRIDS = {-6: "A", 0: "B", 6: "C", 12: "D", 18: "F", 24: "G", 30: "H"}
ROWS = {0: 2, 6: 3, 12: 4, 18: 5}
BAYS = {
    "photo": ((0, 18), (6, 12)),
    "outer": ((-6, 24), (6, 12)),
    "flank": ((0, 18), (0, 18)),
    "middle": ((6, 12), (0, 18)),
}
LAYOUTS = {name: (name, name) for name in BAYS}
LAYOUTS.update(low=("outer", "photo"), high=("photo", "outer"))


def select(model, mapping, baseline, name):
    """Resolve each end by coordinates and require the two opposite diagonals."""
    by_coord = {}
    for e in model["frames"]:
        if e["category"] != "BRACE":
            continue
        a, b = sorted(
            (tuple(round(x, 6) for x in model["nodes"][str(i)]) for i in e["nodes"]),
            key=lambda p: p[2],
        )
        require((a, b) not in by_coord, "Duplicate host")
        by_coord[a, b] = e
    require(len(by_coord) == 112, "Brace count")
    result = []
    for level, choice in zip((13, 25), LAYOUTS[name], strict=True):
        xs, ys = BAYS[choice]
        for y in ys:
            for x in xs:
                for i, j in [(x, x + 6), (x + 6, x)]:
                    e = by_coord[
                        (
                            (i, y, round((level - 1) * 3.8, 6)),
                            (j, y, round(level * 3.8, 6)),
                        )
                    ]
                    (tag,) = mapping["FRAME:" + e["object"]]
                    result.append(
                        {
                            "axis": "X",
                            "level": level,
                            "group": "C" if level == 13 else "E",
                            "bay": f"{ROWS[y]}-{GRIDS[x]}{GRIDS[x + 6]}",
                            "nodes": e["nodes"],
                            "tag": tag,
                            "source_frame": e["object"],
                        }
                    )
        for link in baseline:
            if link["axis"] == "Y" and link["level"] == level:
                result.append({k: link[k] for k in result[0]})

    def y_links(ls):
        return {(r["tag"], tuple(r["nodes"])) for r in ls if r["axis"] == "Y"}

    require(
        len(result) == len({r["tag"] for r in result}) == 40
        and y_links(baseline) == y_links(result)
        and len(y_links(result)) == 24,
        "Device inventory",
    )
    return result


def setup():
    here = Path.cwd().resolve()
    root = here / "M6_Edge_Kobe/Load_Path"
    reference = root / "SharedPair/Sizing"
    sizing.HOME = here
    sizing.CASE = root.parent
    sizing.GRAVITY = root / "SharedGravity/M6"
    require(
        not sys.flags.optimize and (here / "edge_modal.py").exists(),
        "Use the prepared private One_Metre runtime",
    )
    os.environ.update(
        KOBE_REVIEW_WORKER="1",
        KOBE_WORKER_REPO=str(here.parents[3] / "edge-gravity-main"),
        NUMBA_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        MKL_THREADING_LAYER="SEQUENTIAL",
    )
    sys.path.insert(0, str(here))
    import psutil

    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    audit = sizing.evidence()
    basis = read(reference / "Basis.json")
    require(
        basis["source"] == digest(sizing.GRAVITY / "Verified.json")
        and all(
            digest(reference / f) == value for f, value in basis["artifacts"].items()
        ),
        "Check reference archive",
    )
    plan = read(reference / "Plan.json")
    require(plan["model_sha256"] == audit["model_sha256"], "Model mismatch")
    return root, reference, audit, plan


def basis(name, out):
    root, reference, audit, plan = setup()
    dest = root / "XBayCheck" / out / name
    sizing.DEST = dest
    import edge_modal as m
    import numpy as np

    from components.gravity.solver_stack import run_gravity_stage
    from components.shared.eigen_solver import solve_eigen

    local = sizing.SharedModel(m, audit)
    case = local.edge_case("M6")
    mapping = read(reference / "model" / sizing.MAP)
    links = select(case.payload, mapping, plan["links"], name)
    expected = {(l["tag"], tuple(l["nodes"])) for l in plan["links"]}
    require(
        {
            (l["tag"], tuple(l["nodes"]))
            for l in select(case.payload, mapping, plan["links"], "photo")
        }
        == expected,
        "Photo mapping",
    )
    dest.mkdir(exist_ok=False, parents=True)
    op = m.ops
    os.environ.update(
        OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE",
        OPENSEES_SUPPORT_CASE="PHYSICAL_32",
        OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
        OPENSEES_LINTEL_BEAM_HINGE="TBI",
        OPENSEES_LINTEL_ELASTIC_FACTOR="",
    )
    folder = dest / "model"
    m.stage_existing_model_sources(
        case.root, folder, expected_fingerprints=m.source_file_fingerprints(case.root)
    )
    result = local.build_complete_model(
        folder,
        mode="elastic",
        preload=False,
        first_order=False,
        limit_state="ULS",
        lintel_top_edge_fractions=None,
    )
    edges = m.base(case, dest)
    require(
        digest(dest / "Base_Transfer.json") == digest(reference / "Base_Transfer.json"),
        "Base transfer",
    )
    for l in links:
        i, j = l["nodes"]
        require(
            list(op.eleNodes(l["tag"])) == [i, j]
            and abs(
                np.linalg.norm(np.subtract(op.nodeCoord(j), op.nodeCoord(i)))
                - 7.10211236
            )
            < 1.0e-6,
            "Host mismatch",
        )
        op.remove("element", l["tag"])
    require(len(op.getEleTags()) == 25572, "Expected 40 removals")
    m.atomic_json(
        dest / "Plan.json", {"links": links, "model_sha256": case.model_sha256}
    )

    def support(n, dof=None):
        v = np.asarray(op.nodeReaction(n))
        for node, row in edges.items():
            if n in row["supports"]:
                w = row["operators"][row["supports"].index(n)]
                v += np.asarray(w).T @ np.asarray(op.nodeReaction(node))
        return v.tolist() if dof is None else float(v[dof - 1])

    gravity = run_gravity_stage(
        op,
        sorted(m.PROJECT_PRIMARY_32),
        result["applied_vertical_load_kN"],
        model_nodes=op.getNodeTags(),
        nsteps=5,
        adaptive=True,
        support_reaction=support,
        diagnostic_path=dest / "Gravity_Failure.json",
    )
    require(
        gravity["gravity_frozen"]
        and abs(gravity["support_vertical_reaction_kN"] - audit["seismic_preload_kN"])
        < 1e-4,
        "Gravity check",
    )
    m.atomic_json(dest / "Gravity.json", gravity)
    count = 96
    e = np.asarray(solve_eigen(op, count))
    assert np.all(e > 0)
    tags = op.getNodeTags()
    masses = np.array([op.nodeMass(n)[:3] for n in tags])
    ix = {n: i for i, n in enumerate(tags)}
    masters = sorted(case.payload["diaphragms"], key=lambda g: g["storey_number"])
    ids = [ix[g["master_tag"]] for g in masters]
    ax = []
    part = []
    floors = []
    for k in range(1, count + 1):
        phi = np.array([op.nodeEigenvector(n, k)[:3] for n in tags])
        phi /= np.sqrt(np.sum(masses * phi * phi))
        part.append((masses * phi).sum(axis=0)[:2])
        floors.append(phi[ids])
        projection = []
        for l in links:
            i, j = l["nodes"]
            axis = np.array(op.nodeCoord(j)) - op.nodeCoord(i)
            projection.append((phi[ix[j]] - phi[ix[i]]) @ (axis / np.linalg.norm(axis)))
        ax.append(projection)
    pct = 100 * np.sum(np.square(part), axis=0) / np.sum(masses, axis=0)[:2]
    print("participation", pct, flush=True)
    assert np.all((pct >= 90) & (pct <= 100.00001))
    np.savez(
        dest / "Modes.npz",
        periods=2 * np.pi / np.sqrt(e),
        gammas=part,
        axial=np.array(ax).T,
        stories=np.array(floors).transpose(1, 0, 2),
        z_m=[g["master_xyz"][2] for g in masters],
        pct=pct,
    )
    op.wipe()

    m.atomic_json(
        dest / "Basis.json",
        {
            "name": name,
            "T1_s": 2 * np.pi / np.sqrt(e[0]),
            "pct": pct.tolist(),
            "source": digest(sizing.GRAVITY / "Verified.json"),
            "artifacts": {
                f: digest(dest / f)
                for f in (
                    "Modes.npz",
                    "Plan.json",
                    "Gravity.json",
                    "Base_Transfer.json",
                )
            },
        },
    )


def write_csv(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def screen(out, *, suite=False):
    root, reference, audit, plan = setup()
    import edge_screen
    import numpy as np

    m = edge_screen.m
    case = sizing.SharedModel(m, audit, motion=True).edge_case("M6")
    motions = edge_screen.linked_gui_pairs(case)
    series = {}
    hashes = {}
    for motion in motions:
        event = (
            motion["pair_id"]
            .replace("Hector-Mine", "Hector Mine")
            .replace("Loma-Prieta", "Loma Prieta")
        )
        if not suite and event != "Kobe":
            continue
        paths = [Path(motion[k]) for k in ("x_path", "y_path")]
        hashes[event] = [digest(p) for p in paths]
        if event in ("Loma Prieta", "Gorkha"):
            # Report these separately as sensitivities. Do not approve them for the tower runner.
            if __package__:
                from .suite_inputs import load_pair
            else:
                from suite_inputs import load_pair
            data = load_pair(paths[0].parent, event, "XY")
            require([data.x_sha256, data.y_sha256] == hashes[event], "Input hashes")
            steps = min(len(data.x_m_s2), len(data.y_m_s2)) - 1
            require(
                steps == (7995 if event == "Loma Prieta" else 64588),
                "Review sample count",
            )
            series[event] = (
                {
                    key: (data.dt_s, np.asarray(v[: steps + 1]))
                    for key, v in zip("AB", (data.x_m_s2, data.y_m_s2), strict=True)
                },
                data.dt_s * steps,
            )
        else:
            pair, values, steps = edge_screen._trial_motion(*paths, None, "XY")
            require(
                (event != "Kobe" or steps == 4094)
                and all(len(v) == steps + 1 for v in values)
                and pair["additional_spectral_scale"] == 1
                and pair["opensees_path_unit_factor"] == 9.81,
                "Motion",
            )
            dt = pair["runtime_dt_s"]
            series[event] = (
                {
                    key: (dt, np.array(v) * 9.81)
                    for key, v in zip("AB", values, strict=True)
                },
                dt * steps,
            )
    require(len(series) == (8 if suite else 1) and "Kobe" in series, "Motion count")
    sys.path.append(str(m.BOOK.parent))
    import run_coupled_sizing as solver

    require(solver.ALPHA == 0.4 and solver.ZETA == 0.025, "Damping")
    active = read(root / "Step_Trials/Direct/XY/Native_Device_Assignment.json")
    require(
        active == read(root / "Step_Trials/Direct/YX/Native_Device_Assignment.json")
        and active["links"] == plan["links"]
        and all(
            g["Cd"] == 5471 and g["alpha"] == 0.4 and g["K"] == 362478.46104403114
            for g in active["selected"].values()
        ),
        "Live assignment mismatch",
    )
    with (reference / "Selected/Link_Screen.csv").open() as f:
        saved = {
            (r["direction"], float(r["coefficient_scale"]), int(r["tag"])): float(
                r["force_kN"]
            )
            for r in csv.DictReader(f)
        }
    dest = root / "XBayCheck" / out
    rows = []
    devices = []
    bases = {}
    for name in LAYOUTS:
        folder = reference if name == "photo" else dest / name
        if not (folder / "Basis.json").is_file():
            continue
        meta = read(folder / "Basis.json")
        require(
            meta["source"] == digest(sizing.GRAVITY / "Verified.json")
            and all(
                digest(folder / f) == value for f, value in meta["artifacts"].items()
            ),
            "Changed basis",
        )
        links = read(folder / "Plan.json")["links"]
        expected = select(
            case.payload, read(reference / "model" / sizing.MAP), plan["links"], name
        )

        def key(r):
            return (r["axis"], r["bay"], r["level"], tuple(r["nodes"]), r["tag"])

        require(
            sorted(map(key, expected)) == sorted(map(key, links))
            and (name == "photo" or links == expected),
            "Host identity",
        )
        with np.load(folder / "Modes.npz") as f:
            modal = dict(f)
        require(
            modal["axial"].shape == (40, 96)
            and modal["stories"].shape == (25, 96, 3)
            and all(np.isfinite(v).all() for v in modal.values())
            and np.min(modal["pct"]) >= 90
            and np.max(modal["pct"]) <= 100.00001,
            "Modal data",
        )
        bases[name] = digest(folder / "Basis.json")
        x = np.array([l["axis"] == "X" for l in links])
        from itertools import product

        for axis, event in product(("XY", "YX"), series):
            record, duration = series[event]
            for scale in (1.0,) if suite else (1.0, 0.85, 1.15):
                k = [active["selected"][r["group"]]["K"] for r in links]
                c = [scale * 5471] * 40
                a, b = [
                    solver.history(modal, record, axis, k, c, True, step=t)
                    for t in (0.0025, 0.00125)
                ]
                require(
                    a["dt_internal"] == 0.0025
                    and b["dt_internal"] == 0.00125
                    and b["duration"] == duration,
                    "Duration or internal step",
                )
                for metric in (
                    "force",
                    "piston_travel",
                    "piston_speed",
                    "peak_drift",
                    "peak_roof",
                    "energy",
                ):
                    require(
                        np.all(np.isfinite(b[metric])) and np.all(b[metric] >= 0),
                        metric,
                    )

                def change(key, a=a, b=b):
                    return float(
                        np.max(abs(a[key] - b[key]) / np.maximum(b[key], 1e-12))
                    )

                delta = max(
                    change(t)
                    for t in (
                        "force",
                        "peak_drift",
                        "peak_roof",
                        "piston_travel",
                        "energy",
                    )
                )
                require(delta <= 0.005, "Refine steps before comparison")
                for i, l in enumerate(links):
                    if name == "photo" and event == "Kobe":
                        require(
                            abs(b["force"][i] - saved[axis, scale, l["tag"]]) < 0.001,
                            "Photo reference force",
                        )
                    devices.append(
                        dict(
                            layout=name,
                            axis=axis,
                            **(
                                {"event": event, "duration_s": duration}
                                if suite
                                else {}
                            ),
                            C_scale=scale,
                            level=l["level"],
                            bay=l["bay"],
                            tag=l["tag"],
                            force_kN=b["force"][i],
                            piston_mm=1000 * b["piston_travel"][i],
                            velocity_m_s=b["piston_speed"][i],
                            energy_kJ=b["energy"][i],
                        )
                    )
                rows.append(
                    dict(
                        layout=name,
                        axis=axis,
                        **({"event": event, "duration_s": duration} if suite else {}),
                        C_scale=scale,
                        T1_s=modal["periods"][0],
                        mass_X_pct=modal["pct"][0],
                        mass_Y_pct=modal["pct"][1],
                        drift_X_pct=100 * b["peak_drift"][0],
                        drift_Y_pct=100 * b["peak_drift"][1],
                        roof_X_mm=1000 * b["peak_roof"][0],
                        roof_Y_mm=1000 * b["peak_roof"][1],
                        X_energy_kJ=b["energy"][x].sum(),
                        all_energy_kJ=b["energy"].sum(),
                        X_force_kN=max(b["force"][x]),
                        all_force_kN=max(b["force"]),
                        X_piston_mm=max(b["piston_travel"][x]) * 1000,
                        all_piston_mm=max(b["piston_travel"]) * 1000,
                        max_step_change_pct=delta * 100,
                    )
                )
                print(
                    name,
                    event,
                    axis,
                    scale,
                    b["peak_drift"],
                    max(b["force"]),
                    flush=True,
                )
    require("outer" in bases and "photo" in bases, "Incomplete comparison")
    comp = dest / (("Suite" if suite else "Screen") + str(len(bases)))
    comp.mkdir(exist_ok=False)
    write_csv(comp / "Summary.csv", rows)
    write_csv(comp / "Devices.csv", devices)
    m.atomic_json(
        comp / "Receipt.json",
        {
            "bases": bases,
            "solver": digest(Path(solver.__file__)),
            "driver": digest(Path(__file__)),
            "motion": hashes,
            "scope": "ELASTIC_TOWER_NONLINEAR_MAXWELL_SCREEN",
            "summary": digest(comp / "Summary.csv"),
            "devices": digest(comp / "Devices.csv"),
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case", choices=tuple(LAYOUTS) + ("screen", "suite"))
    p.add_argument("--out", default="Bays")
    args = p.parse_args()
    require(args.out.isalnum(), "Use a new folder name")
    if args.case in ("screen", "suite"):
        screen(args.out, suite=args.case == "suite")
    else:
        basis(args.case, args.out)
