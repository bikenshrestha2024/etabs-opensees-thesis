"""Checks on the proposed shared-node M6 revision and native free equations."""

from hashlib import sha256
import json
from pathlib import Path

import numpy as np


def locate_rhs(rhs, owners, metrics):
    """Use the transformed independent owners. Do not compare forces with moments."""
    v = np.asarray(rhs, dtype=float)
    if not len(v) or not np.isfinite(v).all() or len(owners) != len(v):
        raise ValueError("Missing or nonfinite RHS")
    out = {}
    for k, units in ((3, "force_kN"), (6, "moment_kNm")):
        # Only resolve equations at the previously computed absolute maximum.
        peak = metrics["max_" + units]
        for eq in np.flatnonzero(np.abs(v) == peak):
            n, dof = owners[int(eq)]
            if k - 3 < dof <= k:
                out.update(
                    {
                        units + "_owner": int(n),
                        units + "_dof": int(dof),
                        units + "_signed": float(v[eq]),
                    }
                )
                break
        else:
            raise ValueError("Free residual peak or equation ownership changed")
    return out


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def verify_revision(demand_path, model):
    """Check dependencies even though both choices keep identical original node tags."""
    home = demand_path.parent.parent
    source = home.parent
    gravity = source / "SharedGravity" / "M6"
    receipt = gravity / "Verified.json"
    g = read(receipt)
    d = read(demand_path)
    verified = read(demand_path.parent / "Verified.json")
    screen = home / "Sizing"
    basis = read(screen / "Basis.json")
    comparison = read(screen / "Comparison.json")
    selected = screen / "Selected" / "Sizing.json"
    if not (
        model == d["model_data_sha256"] == g["model_sha256"] == read(selected)["model"]
        and g["header_attachment"] == d["header_attachment"] == "SHARED_NODES"
        and "top_edge_transfer" not in d
        and len({r["object"] for r in d["lintels"]}) == 100
        and verified == dict(layout="M6", demand=digest(demand_path))
        and digest(receipt) == d["shared_gravity_sha256"] == basis["source"]
        and g["supports"] == 32
        and g["mapped"] == 23
        and set(g["states"]) == {"Full", "Self", "Edge", "Slab", "Seismic"}
        and all(
            abs(r["applied_kN"] - r["reaction_kN"]) < 1e-4 for r in g["states"].values()
        )
        and all(digest(gravity / f) == v for f, v in g["artifacts"].items())
        and all(digest(screen / f) == v for f, v in basis["artifacts"].items())
        and digest(screen / "Basis.json") == comparison["basis"]
        and digest(screen / "Step_Check.csv") == comparison["checks"]
        and digest(selected)
        == comparison["cases"]["Selected"]["screen"]
        == read(home / "Maxwell_Check.json")["screen"]
        and comparison["duration_s"] == 40.94
        and comparison["cases"]["Selected"]["max_relative_step_error"] <= 0.005
    ):
        raise ValueError("Inconsistent M6 shared-node inputs")


def stage(root):
    """Stage only checked modal and sizing evidence, in a new case tree."""
    from shutil import copytree
    from m6_benchmark import verify
    from m6_checks import selected

    parent = root / "Load_Path"
    dest = parent / "SharedPair"
    modal = parent / "SharedModal"
    sizing = parent / "SharedSizing"
    verified = read(modal / "Verified.json")
    screen = selected(sizing, read(sizing / "Plan.json"), digest)
    if verified != {"layout": "M6", "demand": digest(modal / "Demand.json")} or read(
        sizing / "Comparison.json"
    )["cases"]["Selected"]["screen"] != digest(sizing / "Selected/Sizing.json"):
        raise ValueError("Missing shared attachment verification")
    dest.mkdir(exist_ok=False)
    copytree(modal, dest / "Modal_96")
    copytree(sizing, dest / "Sizing")
    verify(dest)
    verify_revision(dest / "Modal_96" / "Demand.json", screen["model"])
    print("Verified separate shared-node assembly", dest)


if __name__ == "__main__":
    import sys

    stage(Path(sys.argv[1]).resolve())

WATCH_NODES = {
    10770,
    10730,
    23408,
    24721,
    12591,
    19106,
    14466,
    14634,
    3909,
    2434,
    4311,
    12028,
    4278,
    16879,
    16827,
    16871,
}


class JointActions:
    """Six global resisting components at the joints selected from the baseline."""

    def __init__(self, op, case, mapping, nodes=WATCH_NODES):
        self.op = op
        self.file = case / "Joint_Actions.csv"
        self.tags = {}
        owners = {tag: k for k, tags in mapping.items() for tag in tags}
        found = set()
        for t in op.getEleTags():
            ns = op.eleNodes(t)
            seen = nodes.intersection(ns)
            if seen:
                self.tags[t] = (
                    owners[t],
                    len(ns),
                    [(n, 6 * ns.index(n)) for n in sorted(seen)],
                )
                found.update(seen)
        if found != nodes:
            raise ValueError(f"Unattached monitoring nodes {nodes - found}")
        with self.file.open("x") as f:
            f.write(
                "time_s,node,element,source,Fx_kN,Fy_kN,Fz_kN,Mx_kNm,My_kNm,Mz_kNm\n"
            )

    def record(self, t):
        import csv
        import math

        rows = []
        for tag, (source, width, points) in self.tags.items():
            values = self.op.eleForce(tag)
            if len(values) != 6 * width or not all(map(math.isfinite, values)):
                raise ValueError(f"Missing joint force on {source}, element {tag}")
            for n, off in points:
                rows.append([t, n, tag, source, *values[off : off + 6]])
        with self.file.open("a", newline="") as f:
            csv.writer(f).writerows(rows)
