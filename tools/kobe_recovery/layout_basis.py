"""Extract M0–M6 gravity-loaded modal projections in a private, standalone worker.

[REF layout_basis.py.md] Run in One_Metre. Input is a five-case gravity audit.
This worker never enters a running OpenSees process.
"""

import hashlib
import json
import os
import sys
import time
from pathlib import Path

if not __debug__:
    raise RuntimeError("Model integrity checks require assertions")


def configure():
    for var in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ[var] = "1"
    sys.path.insert(0, str(Path.cwd()))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(root, layout, *, chevron=False):
    start = time.monotonic()
    configure()
    import edge_modal as m
    import numpy as np
    import psutil
    from edge_report import checked

    from components.gravity.solver_stack import run_gravity_stage
    from components.model.lintel_beam_hinge import HINGE_RIGID_STIFFNESS
    from components.shared.eigen_solver import solve_eigen

    if psutil.virtual_memory().available < 3 * 2**30:
        raise RuntimeError("Wait for free RAM before extracting the next basis")
    if os.name == "nt":
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    src = Path("Edge_Beams/Gravity") / layout
    verified = checked(src.parent, layout, m.COUNTS[layout])
    case = m.load_case((src / "model").resolve())
    count_expected = {"M2": 20, "M4": 20, "M6": 40}.get(layout, 0)
    assert (
        verified["model_sha256"] == case.model_sha256
        and verified["config_sha256"] == case.config_sha256
    )
    assert verified["supports"] == len(m.PROJECT_PRIMARY_32) == 32 and set(
        map(int, case.payload["supports"])
    ) == set(m.PROJECT_PRIMARY_32)
    assert (
        verified["devices"] == count_expected and len(case.payload["diaphragms"]) == 25
    )
    print(layout, case.model_sha256, flush=True)
    root.mkdir(exist_ok=False, parents=True)
    op = m.ops
    os.environ.update(
        OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE",
        OPENSEES_SUPPORT_CASE="PHYSICAL_32",
        OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
        OPENSEES_LINTEL_BEAM_HINGE="TBI",
        OPENSEES_LINTEL_ELASTIC_FACTOR="",
    )
    folder = root / "model"
    m.stage_existing_model_sources(
        case.root, folder, expected_fingerprints=m.source_file_fingerprints(case.root)
    )
    result = m.build_complete_model(
        folder,
        mode="elastic",
        preload=False,
        first_order=False,
        limit_state="ULS",
        lintel_top_edge_fractions=None,
    )
    edges = m.base(case, root)
    assert (
        len(edges) == 23
        and len(result["lintel_hinge_tags"]) == 100
        and not result["lintel_top_edge_tags"]
    )
    plan = m.read(src / "Devices.json")
    assert (
        plan["model_sha256"] == case.model_sha256
        and len(plan["links"]) == count_expected
    )
    assert len({l["tag"] for l in plan["links"]}) == count_expected
    for l in plan["links"]:
        assert l["host"] in ("CT", "CO") and l["parameters"]["alpha"] == 0.4
        l["nodes"] = [l["node_i"], l["node_j"]]
        assert l["parameters"]["K"] > 0 and l["parameters"]["Cd"] in (5471, 6283)
        assert list(op.eleNodes(l["tag"])) == l["nodes"]
        op.remove("element", l["tag"])
    m.atomic_json(root / "Plan.json", plan)
    legs = {}
    if chevron:
        from .apex_projection import axes

        legs = axes(case.payload, plan["links"])
        m.atomic_json(root / "Midpoints.json", legs)
    projections = {name: [] for name in legs}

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
        diagnostic_path=root / "Gravity_Failure.json",
    )
    m.atomic_json(root / "Gravity.json", gravity)
    assert (
        gravity["gravity_frozen"]
        and abs(
            gravity["support_vertical_reaction_kN"] - verified["seismic_preload_kN"]
        )
        < 1e-4
    )
    print(layout, "preloaded", time.monotonic() - start, flush=True)
    count = 96
    e = np.asarray(solve_eigen(op, count))
    assert np.all(e > 0)
    tags = op.getNodeTags()
    masses = np.array([op.nodeMass(n)[:3] for n in tags])
    ix = {n: i for i, n in enumerate(tags)}
    masters = sorted(case.payload["diaphragms"], key=lambda g: g["storey_number"])
    ids = [ix[g["master_tag"]] for g in masters]
    openings = sorted(result["lintel_hinge_tags"].items(), key=lambda x: int(x[0]))
    hinges = [op.eleNodes(t) for _, t in openings]
    assert len({t for _, t in openings}) == 100 and all(len(h) == 2 for h in hinges)
    slip = np.array([[ix[i], ix[j]] for i, j in hinges])
    initial = [
        HINGE_RIGID_STIFFNESS * (op.nodeDisp(j, 3) - op.nodeDisp(i, 3))
        for i, j in hinges
    ]
    shear = []
    ax = []
    part = []
    floors = []
    for k in range(1, count + 1):
        phi = np.array([op.nodeEigenvector(n, k)[:3] for n in tags])
        phi /= np.sqrt(np.sum(masses * phi * phi))
        part.append((masses * phi).sum(axis=0)[:2])
        floors.append(phi[ids])
        shear.append(HINGE_RIGID_STIFFNESS * (phi[slip[:, 1], 2] - phi[slip[:, 0], 2]))
        projection = []
        for l in plan["links"]:
            i, j = l["nodes"]
            axis = np.array(op.nodeCoord(j)) - op.nodeCoord(i)
            projection.append((phi[ix[j]] - phi[ix[i]]) @ (axis / np.linalg.norm(axis)))
        ax.append(projection)
        for name, pairs in legs.items():
            work = []
            for i, j in pairs:
                axis = np.array(op.nodeCoord(j)) - op.nodeCoord(i)
                work.append((phi[ix[j]] - phi[ix[i]]) @ (axis / np.linalg.norm(axis)))
            projections[name].append(work)
    pct = 100 * np.sum(np.square(part), axis=0) / np.sum(masses, axis=0)[:2]
    print("participation", pct, flush=True)
    assert np.all((pct >= 90) & (pct <= 100.00001))
    np.savez(
        root / "Modes.npz",
        periods=2 * np.pi / np.sqrt(e),
        gammas=part,
        axial=np.array(ax).T,
        stories=np.array(floors).transpose(1, 0, 2),
        z_m=[g["master_xyz"][2] for g in masters],
        pct=pct,
        hinge_force=np.array(shear).T,
        hinge_initial=initial,
        opening_id=[int(n) for n, _ in openings],
        structural_mass=masses.sum(axis=0)[:2],
        **{k: np.array(v).T for k, v in projections.items()},
    )
    assert np.all(np.isfinite(floors)) and np.all(np.isfinite(ax))
    artifacts = {
        f: digest(root / f)
        for f in ("Modes.npz", "Gravity.json", "Base_Transfer.json", "Plan.json")
    }
    if chevron:
        artifacts["Midpoints.json"] = digest(root / "Midpoints.json")
    (root / "Basis.json").write_text(
        json.dumps(
            {
                "layout": layout,
                "elapsed_s": time.monotonic() - start,
                "solver": op.version(),
                "extractor": digest(Path(__file__)),
                "model": case.model_sha256,
                "source": digest(src / "Verified.json"),
                "devices": count_expected,
                "artifacts": artifacts,
                "mode_count": count,
                "shared": True,
            },
            indent=2,
        )
    )
    op.wipe()
    print(layout, "finished", time.monotonic() - start, flush=True)


if __name__ == "__main__":
    layout = sys.argv[1]
    if layout not in {f"M{i}" for i in range(7)}:
        raise ValueError(layout)
    run(
        Path(sys.argv[2]).resolve() / layout,
        layout,
        chevron=sys.argv[3:] == ["--chevron"],
    )
