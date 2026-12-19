"""Recover the gravity-loaded M6 replacement modes for a coupled Maxwell sizing screen."""

from pathlib import Path
import os
import modal as m
import numpy as np
from components.shared.eigen_solver import solve_eigen
from components.gravity.solver_stack import run_gravity_stage
from components.nonlinear_time_history.taylor_case import _resolve


def run(root):
    case = m.edge_case("M6")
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
        lintel_top_edge_fractions=m.FRACTIONS,
    )
    edges = m.base(case, root)
    plan = _resolve(case.root, m.BOOK, "nominal", layout_trial=True)
    proof = m.read(m.OUT / "M6_Direct_Verified.json")
    assert (
        sorted(l["tag"] for l in plan["links"]) == proof["tags"]
        and len(plan["links"]) == 40
    )
    for l in plan["links"]:
        assert list(op.eleNodes(l["tag"])) == l["nodes"]
        op.remove("element", l["tag"])
    m.atomic_json(root / "Plan.json", plan)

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
        for l in plan["links"]:
            i, j = l["nodes"]
            axis = np.array(op.nodeCoord(j)) - op.nodeCoord(i)
            projection.append((phi[ix[j]] - phi[ix[i]]) @ (axis / np.linalg.norm(axis)))
        ax.append(projection)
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
    )
    op.wipe()


if __name__ == "__main__":
    run(Path("M6_Edge_Kobe/Sizing"))
