"""Independent directional participation and residual influence checks on each assembled model."""

import sys, math
from modal import derive, directory, BOOK, COUNTS
from paths import OUT
from Build_Regular import atomic_json, read
from components.shared.response_recorders import write_rows
import numpy as np
import psutil
from components.shared.eigen_solver import solve_eigen


def check_mass(op, case, dest, layout, k):
    count = 0
    if dest.name.startswith("DeviceMass_"):
        from components.nonlinear_time_history.taylor_case import _resolve
        from components.nonlinear_time_history.taylor_native_research import (
            _attach_devices,
        )

        plan = _resolve(case.root, BOOK, "nominal", layout_trial=True)
        proof = read(OUT / f"{layout}_Direct_Verified.json")
        count = COUNTS[layout]
        assert count and plan["model_sha256"] == proof["model_sha256"]
        records = _attach_devices(op, plan, expected_count=count)
        assert (
            sorted(t for t in op.getEleTags() if op.eleType(t) == "TwoNodeLink")
            == proof["tags"]
        )
        assert all(
            list(op.eleNodes(l["solver_tag"])) == [l["node_i"], l["node_j"]]
            for l in proof["links"]
        )
        atomic_json(
            dest / "Device_Inventory.json",
            dict(devices=records, model_sha256=case.model_sha256),
        )
    eig = np.array(solve_eigen(op, k))
    assert len(eig) == k and np.all(eig > 0) and np.all(np.diff(eig) >= 0)
    base_info = read(dest / "Base_Transfer.json")
    fixed = set(base_info["anchors"]) | set(map(int, base_info["stations"]))
    assert len(fixed) == 55
    nodes = sorted(int(n) for n in op.getNodeTags() if any(op.nodeMass(n)))
    m = np.array([op.nodeMass(n) for n in nodes])
    assert np.isfinite(m).all() and (m >= 0).all() and not m[:, 3:].any()
    mask = np.array([n in fixed for n in nodes])
    assert all(
        bool(mask[i]) == (abs(op.nodeCoord(n)[2]) < 1e-8) for i, n in enumerate(nodes)
    )
    all_mass = m[:, :2].sum(0)
    free = m[~mask, :2].sum(0)
    tied = m[mask, :2].sum(0)
    assert np.allclose(free + tied, all_mass)
    mass = m[:, :3].reshape(-1)
    # Independent check of the residual through a projection of the two unit translations.
    residual = np.zeros((len(nodes), 3, 2))
    residual[~mask, :2, :] = np.eye(2)
    residual = residual.reshape(-1, 2)
    rows = []
    total = np.zeros(2)
    for mode, lam in enumerate(eig, 1):
        p = np.array([op.nodeEigenvector(n, mode)[:3] for n in nodes])
        assert np.isfinite(p).all() and np.max(abs(p[mask])) < 1.0e-10
        v = p.reshape(-1)
        den = (v * mass) @ v
        assert den > 0
        num = (m[:, :2] * p[:, :2]).sum(0)
        part = num * num / den
        total += part
        residual -= v[:, None] * (num / den)
        row = dict(
            layout=layout,
            mode=mode,
            period_s=2 * math.pi / math.sqrt(lam),
            frequency_Hz=math.sqrt(lam) / (2 * math.pi),
        )
        for i, a in enumerate("XY"):
            row.update(
                {
                    a + "_modal_t": part[i],
                    a + "_cum_t": total[i],
                    a + "_project_pct": 100 * total[i] / all_mass[i],
                    a + "_free_pct": 100 * total[i] / free[i],
                    a + "_remaining_free_t": free[i] - total[i],
                }
            )
        rows.append(row)
    gap = (mass[:, None] * residual**2).sum(0)
    assert np.max(abs(gap + total - free) / free) < 1.0e-6
    check = dict(
        layout=layout,
        nmodes=k,
        model_sha256=case.model_sha256,
        config_sha256=case.config_sha256,
        period_1_s=rows[0]["period_s"],
        highest_hz=rows[-1]["frequency_Hz"],
        basis="elastic unpreloaded first order, steel diagonals before FVD replacement, distributed nodal mass, rigid floors, 32 supports",
        frequencies_below_33=rows[-1]["frequency_Hz"] < 33,
    )
    check["device_count"] = count
    if count:
        check["basis"] = (
            "Elastic frame and shell reference, actual Maxwell links, undamped real K-M eigenproblem. No velocity-dependent modal damping credit."
        )
    for i, a in enumerate("XY"):

        def first(key, threshold):
            return next((r["mode"] for r in rows if r[a + key] >= threshold), None)

        check[a] = dict(
            project_mass_t=all_mass[i],
            fixed_edge_mass_t=tied[i],
            free_mass_t=free[i],
            captured_t=total[i],
            residual_free_t=gap[i],
            projection_balance_t=total[i] + gap[i] - free[i],
            project_pct=100 * total[i] / all_mass[i],
            free_pct=100 * total[i] / free[i],
            project_ceiling_pct=100 * free[i] / all_mass[i],
            first_project_90=first("_project_pct", 90),
            first_free_90=first("_free_pct", 90),
            project_40_pct=rows[39][a + "_project_pct"],
            free_40_pct=rows[39][a + "_free_pct"],
            free_100=bool(gap[i] <= 1.0e-10 * free[i]),
            project_100=bool(tied[i] + gap[i] <= 1.0e-10 * all_mass[i]),
        )
    check["pass_90"] = all(check[a]["first_project_90"] is not None for a in "XY")
    write_rows(dest / "Modes.csv", rows)
    atomic_json(dest / "Participation.json", check)
    print(
        layout,
        "participation",
        check["X"]["project_pct"],
        check["Y"]["project_pct"],
        flush=True,
    )
    op.wipe()
    return check


if __name__ == "__main__":
    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    layout = sys.argv[1]
    count = int(sys.argv[2])
    dest = directory(layout) / f"Mass_{count}"
    dest.mkdir(exist_ok=False, parents=True)
    derive(dest, layout, count, audit_only=True)
