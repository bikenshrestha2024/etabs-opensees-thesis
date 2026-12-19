"""Section resultants under proportional effective inertia forces, no design scaling."""

import numpy as np
from components.shared.response_recorders import write_rows


def verify(op, case, dest, nodes, xyz, mas, eig, saved, masters, panels):
    idx = {n: i for i, n in enumerate(nodes)}
    cuts = []
    for tag in op.getEleTags():
        ns = op.eleNodes(tag)
        points = xyz[[idx[n] for n in ns]]
        if points[:, 2].min() > 1.0e-7 or points[:, 2].max() < 1.0e-7:
            continue
        if len(ns) == 4 and op.eleType(tag) == "ShellMITC4":
            group = "X_opening" if np.ptp(points[:, 0]) > 1.0e-6 else "Y_solid"
        elif len(ns) == 2:
            group = "frame"
        else:
            raise ValueError((tag, op.eleType(tag)))
        cuts.append((tag, group, [i for i, p in enumerate(points) if abs(p[2]) < 1e-7]))
    print("cut", len(cuts), flush=True)
    results = []
    profiles = []
    for j, u in saved.items():
        target = u * (0.001 / np.max(abs(u)))
        forces = eig[j - 1] * mas * target
        op.timeSeries("Constant", 800 + j)
        op.pattern("Plain", 800 + j, 800 + j)
        for i, n in enumerate(nodes):
            if np.any(forces[i]):
                op.load(n, *forces[i], 0.0, 0.0, 0.0)
        assert op.analyze(1) == 0
        actual = np.array([op.nodeDisp(n)[:3] for n in nodes])
        error = np.max(abs(actual - target)) / 0.001
        for ax in (0, 1):
            parts = {key: [] for key in ("X_opening", "Y_solid", "frame")}
            for tag, group, ends in cuts:
                f = op.eleForce(tag)
                parts[group].append(-sum(f[i * 6 + ax] for i in ends))
            resultant = {key: sum(v) for key, v in parts.items()}
            load = forces[:, ax].sum()
            check = abs(sum(resultant.values()) - load) / np.abs(forces).sum()
            results.append(
                dict(
                    mode=j,
                    axis="XY"[ax],
                    input_kN=load,
                    **resultant,
                    error_fraction=check,
                    shape_error=error,
                )
            )
        for n in masters:
            profiles.append(
                dict(
                    mode=j,
                    z=xyz[n, 2],
                    ux_mm=target[n, 0] * 1000,
                    uy_mm=target[n, 1] * 1000,
                )
            )
        op.remove("loadPattern", 800 + j)
        op.remove("timeSeries", 800 + j)
        print(
            j,
            "shape",
            error,
            "balance",
            max(x["error_fraction"] for x in results[-2:]),
            flush=True,
        )
        write_rows(dest / "Modal_Section.csv", results)
        write_rows(dest / "Modal_Profiles.csv", profiles)
    if (
        max(x["error_fraction"] for x in results) > 1.0e-5
        or max(x["shape_error"] for x in results) > 1.0e-3
    ):
        raise RuntimeError("Review static reconstruction")
