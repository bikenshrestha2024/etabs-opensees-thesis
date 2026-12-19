"""Extract independently verified 3-D elastic modes for a prepared study in an isolated process."""

from pathlib import Path
import csv, sys, json, math
import psutil


def sample(op, case, dest, layout, k, *, refined=False, edge_beams=False):
    import modal as m
    import numpy as np
    from components.shared.eigen_solver import solve_eigen

    count = m.COUNTS[layout]
    if count:
        from components.nonlinear_time_history.taylor_case import _resolve
        from components.nonlinear_time_history.taylor_native_research import (
            _attach_devices,
        )

        plan = _resolve(case.root, m.BOOK, "nominal", layout_trial=True)
        assert plan["model_sha256"] == case.model_sha256
        _attach_devices(op, plan, expected_count=count)
        proof = m.read(m.OUT / f"{layout}_Direct_Verified.json")
        assert (
            sorted(t for t in op.getEleTags() if op.eleType(t) == "TwoNodeLink")
            == proof["tags"]
        )
    root = m.directory(layout) / ("DeviceMass_96" if count else "Mass_96")
    audit = m.read(root / "Participation.json")
    assert (
        audit["model_sha256"] == case.model_sha256
        and audit["config_sha256"] == case.config_sha256
    )
    with (root / "Modes.csv").open() as f:
        old = list(csv.DictReader(f))
    added = {}
    if refined:
        from core_patch import deploy

        added = deploy(op, case, dest)
    extra = 0.0
    if edge_beams:
        if not refined:
            raise ValueError("Use the local mesh for the edge beam trial")
        from edge_beams import install

        extra = install(op, case, dest, added)
    eig = np.array(solve_eigen(op, k))
    print("rss", psutil.Process().memory_info().rss / 2**20, flush=True)
    assert refined or np.allclose(
        np.sqrt(eig) / (2 * np.pi),
        [float(v["frequency_Hz"]) for v in old[:k]],
        rtol=2.0e-6,
        atol=1e-9,
    )
    nodes = sorted(op.getNodeTags())
    xyz = np.array([op.nodeCoord(n) for n in nodes])
    mass = np.array([op.nodeMass(n) for n in nodes])
    assert not mass[:, 3:].any() and np.isfinite(mass).all()
    mas = mass[:, :3]
    totals = np.array([audit[a]["project_mass_t"] + extra for a in "XY"])
    if not np.allclose(mas[:, :2].sum(axis=0), totals, rtol=1.0e-10):
        raise ValueError("Check modal mass ledger")
    index = {n: i for i, n in enumerate(nodes)}
    masters = [index[int(d["master_tag"])] for d in case.payload["diaphragms"]]
    panels = [r for r in case.payload["shells"] if r["category"] == "SHEAR WALL"]
    walls = {index[n] for r in panels for n in r["nodes"]}
    floor = {
        index[n]
        for r in case.payload["shells"]
        if r["category"] != "SHEAR WALL"
        for n in r["nodes"]
    }
    assert len(floor) == 549 * 25
    wallnodes = sorted(walls)
    assert (
        set(j for j in wallnodes if min(abs(xyz[j, 2] - xyz[masters, 2])) < 1.0e-6)
        <= floor
    )
    dia = {
        index[int(n)]: index[int(d["master_tag"])]
        for d in case.payload["diaphragms"]
        for n in d["slave_node_tags"]
    }
    assert set(dia) == floor
    floor.update(index[n] for n in added)
    dia.update({index[n]: index[t] for n, t in added.items()})
    sn = np.array(sorted(dia))
    mn = np.array([dia[n] for n in sn])
    shift = xyz[sn, :2] - xyz[mn, :2]
    opening = [n for n in sorted(walls & floor) if xyz[n, 1] in (6, 12)]
    results = []
    saved = {}
    for j, lam in enumerate(eig, 1):
        phi = np.array([op.nodeEigenvector(n, j) for n in nodes])
        assert np.isfinite(phi).all()
        u = phi[:, :3]
        mk = mas * u * u
        den = mk.sum()
        part = (mas * u).sum(axis=0) ** 2 / den
        assert refined or np.allclose(
            part[:2],
            [float(old[j - 1][a + "_modal_t"]) for a in "XY"],
            rtol=1.0e-4,
            atol=1.0e-4,
        )
        expected = (
            phi[mn, :2] + np.column_stack((-shift[:, 1], shift[:, 0])) * phi[mn, 5:6]
        )
        gap = np.max(abs(phi[sn, :2] - expected))
        loc = int(np.argmax(abs(u[:, 2])))
        contrib = mk.sum(axis=0) / den * 100
        row = dict(
            layout=layout,
            mode=j,
            Hz=math.sqrt(lam) / (2 * math.pi),
            X_t=part[0],
            Y_t=part[1],
            X_pct=100 * part[0] / totals[0],
            Y_pct=100 * part[1] / totals[1],
            x_kin_pct=contrib[0],
            y_kin_pct=contrib[1],
            z_kin_pct=contrib[2],
            z_slab_off_wall_pct=100 * mk[sorted(floor - walls), 2].sum() / den,
            master_Rz_peak=max(abs(phi[masters, 5])),
            max_abs_z_node=nodes[loc],
            x=xyz[loc, 0],
            y=xyz[loc, 1],
            z=xyz[loc, 2],
            diaphragm_gap_over_peak=gap / np.max(abs(u)),
            opening_Y_over_master_peak=max(abs(u[opening, 1])) / np.max(abs(u)),
        )
        results.append(row)
        if j in [1, 2, 4, 7, 14, 40, 65, 66, 70] or row["Y_pct"] > 0.1:
            saved[j] = u.copy()
        if layout == "M0":
            np.save(dest / f"phi_{j}.npy", u)
    np.savez(
        dest / "Node_Map.npz",
        nodes=nodes,
        xyz=xyz,
        mass=mas,
        masters=masters,
        wall=wallnodes,
        slab=sorted(floor),
    )
    if refined:
        if max(r["diaphragm_gap_over_peak"] for r in results) > 1.0e-7:
            raise ValueError("Floor motion mismatch")
        if min(eig) <= 0 or not np.isfinite(eig).all():
            raise ValueError("Eigenvalues")
    m.write_rows(dest / "Mode_Shapes.csv", results)
    print("completed vectors", layout, len(opening), len(walls & floor), flush=True)
    m.atomic_json(
        dest / "Shapes.json",
        dict(
            layout=layout,
            model_sha256=case.model_sha256,
            config_sha256=case.config_sha256,
            wall_floor=len(walls & floor),
            opening_plane_floor=len(opening),
            diaphragm=len(dia),
            modes=k,
            devices=count,
            mesh="edge_beams" if edge_beams else "refined_core" if refined else "1m",
            added_beam_mass_t=extra,
            project_mass_t=totals.tolist(),
            source_modes=m.digest(root / "Modes.csv"),
        ),
    )
    if refined:
        op.wipe()
        return
    from y_cuts import verify

    verify(op, case, dest, nodes, xyz, mas, eig, saved, masters, panels)
    op.wipe()


if __name__ == "__main__":
    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    layout = sys.argv[1]
    if sys.argv[2:] not in ([], ["--refined"], ["--edge-beams"]):
        raise SystemExit("Select --refined or --edge-beams")
    edge_beams = sys.argv[2:] == ["--edge-beams"]
    refined = edge_beams or sys.argv[2:] == ["--refined"]
    live = json.loads(Path("Live.json").read_bytes())
    if (
        live["resources"]["commit"] < 4
        or live["resources"]["ram"] < 1.0
        or any(r["status"].startswith("CQC · 96") for r in live["rows"])
    ):
        raise SystemExit("Insufficient reserve for independent mode reconstruction")
    if sys.platform == "win32":
        import ctypes

        low = ctypes.c_ulong(1)
        ctypes.windll.kernel32.SetProcessInformation(
            ctypes.c_void_p(-1), 0, ctypes.byref(low), ctypes.sizeof(low)
        )
    dest = (
        Path(__file__).resolve().parent
        / ("Edge_Beams" if edge_beams else "Refined_Core" if refined else "Mode_Review")
        / layout
    )
    dest.mkdir(parents=True, exist_ok=False)
    import modal, participation

    from functools import partial

    participation.check_mass = partial(sample, refined=refined, edge_beams=edge_beams)
    modal.derive(dest, layout, 70, audit_only=True)
