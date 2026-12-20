"""Trace accepted wall-panel changes near the peak free force in the M6 storey 13 test.

[REF m6_joint_trial.py.md]
"""

import argparse
import csv
import math
from pathlib import Path

from . import m6_joint_trial as j
from .m6_wall_audit import require

NODE = 18544
ADJACENT = (118353, 118354, 118358, 118359)


def trace(op, d, variant, dt):
    """Read the solver vector after each successful analyze call, before reassembling reactions."""
    try:
        _, top, _, _ = j.assemble(op, d, variant, 1.0)
        j.setup(op, top, dt, 0.0002)
        adjacent = {
            k: op.eleNodes(k).index(NODE) * 6 + 2
            for k in op.getEleTags()
            if NODE in op.eleNodes(k)
        }
        require(
            set(adjacent) == set(ADJACENT)
            and all(d["shells"][k]["object"] == "392" for k in adjacent),
            "Pier 392 changed",
        )
        boundary = sorted(d["panels"].keys() & adjacent.keys())
        require(boundary == [118358, 118359], "Boundary assignment changed")
        rows = []
        for i in range(1, round(0.65 / dt) + 1):
            require(
                op.analyze(1, dt) == 0, "Trace did not reach the instrumented window"
            )
            eq = op.nodeDOFs(NODE)[2]
            require(eq >= 0, "Expected a free vertical DOF")
            rhs = op.printB("-ret")[eq]
            norm = op.testNorm()[op.testIter() - 1]
            require(
                norm <= 1e-8 and abs(op.getTime() - i * dt) < 1.0e-9,
                "Clock or test changed",
            )
            op.reactions("-dynamic")
            net = (
                math.fsum(op.eleForce(k)[idx] for k, idx in adjacent.items())
                - j.gravity(d, NODE)[2]
            )
            require(
                abs(net - op.nodeReaction(NODE, 3)) < 1e-7, "Reconstructed UZ mismatch"
            )
            for k in boundary:
                for gp in range(1, 5):
                    args = (k, "material", gp, "fiber", 4)
                    sigma = op.eleResponse(*args, "panel_stress")
                    strain = op.eleResponse(*args, "panel_strain")
                    angles = op.eleResponse(*args, "cracking_angles")
                    current = op.eleResponse(*args, "stress")[:3]
                    require(
                        len(angles) == 2
                        and len(sigma) == len(strain) == len(current) == 3,
                        "FSAM panel outputs unavailable",
                    )
                    change = max(
                        abs(a - b) for a, b in zip(current, sigma, strict=True)
                    )
                    row = [
                        variant,
                        dt,
                        op.getTime(),
                        k,
                        gp,
                        eq,
                        norm,
                        rhs,
                        net,
                        *angles,
                        *strain,
                        *sigma,
                        change,
                    ]
                    require(all(map(math.isfinite, row[1:])), "Nonfinite panel receipt")
                    rows.append(row)
        return rows
    finally:
        op.wipe()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("direct", type=Path)
    ap.add_argument("--worker-repo", required=True, type=Path)
    ap.add_argument("--run-name", required=True)
    args = ap.parse_args()
    require(
        args.run_name.isalnum() and len(args.run_name) <= 20,
        "Use a short alphanumeric name",
    )
    op = j.walls.native()
    d = j.source(args.direct, args.worker_repo)
    folder = args.direct / "Window_245_345" / "JointTrial" / args.run_name
    folder.mkdir(parents=True, exist_ok=False)
    with (folder / "Panels.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            (
                "case",
                "dt",
                "t",
                "tag",
                "gp",
                "eq",
                "norm",
                "rhs_kN",
                "free_z_kN",
                "angle1",
                "angle2",
                "eps_x",
                "eps_y",
                "gamma",
                "sx_kPa",
                "sy_kPa",
                "txy_kPa",
                "refresh_diff_kPa",
            )
        )
        for v in ("direct", "matched"):
            for dt in (0.01, 0.005):
                rows = trace(op, d, v, dt)
                writer.writerows(rows)
                print(v, dt, len(rows), max(abs(row[8]) for row in rows), flush=True)


if __name__ == "__main__":
    main()
