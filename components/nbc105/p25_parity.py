"""Compare Tcl gravity records to the paired Python domain. [REF docs/validation/P25.md]"""

import csv
from pathlib import Path

import numpy as np

from components.nbc105.p25 import require


def check(folder):
    """Compare the gravity result of the Tcl script with the Python run of the same layout. [REF docs/source/components/nbc105/p25_parity.py.md]"""
    name = folder.name
    runs = [
        p.parent
        for p in folder.glob(name + "_tcl_*/complete.txt")
        if p.read_text("utf8").strip() in ("gravity", "all")
    ]
    require(
        len(runs) == 1,
        "Select one complete native gravity solution per comparison folder",
    )
    native = runs[0]
    py = folder / "analysis"

    def read(path):
        return np.loadtxt(path, delimiter=",", skiprows=1, dtype=np.int64)

    tags, width = np.atleast_2d(read(native / "gravity_elements.csv")).T
    nodes = np.atleast_1d(read(native / "gravity_nodes.csv"))
    data = np.fromfile(native / "gravity_domain.bin", dtype=np.float64)
    start = len(nodes) * 6
    require(
        len(data) == start + width.sum()
        and len(np.unique(tags)) == len(tags)
        and len(np.unique(nodes)) == len(nodes),
        "native domain length or duplicate tag",
    )
    with np.load(py / "gravity_domain.npz") as ref:
        for key, v in zip(
            ("nodes", "tags", "sizes"), (nodes, tags, width), strict=True
        ):
            require(np.array_equal(v, ref[key]), f"{name} {key} disagree")
        motion = np.max(abs(data[:start] - ref["displacements"].ravel()))
        force = np.max(abs(data[start:] - ref["global_end_forces"]))
    a, b = (np.loadtxt(p / "gravity_supports.csv", delimiter=",") for p in (py, native))
    require(
        a.shape == b.shape == (32, 7)
        and len(set(a[:, 0])) == 32
        and np.array_equal(a[:, 0], b[:, 0]),
        "support tags",
    )
    support = np.max(abs(a[:, 1:] - b[:, 1:]))
    require(motion < 1.0e-7 and force < 0.005 and support < 0.005, "gravity parity")
    return {
        "layout": name,
        "nodes": len(nodes),
        "elements": len(tags),
        "supports": len(a),
        "python_gravity_kN": a[:, 3].sum(),
        "Tcl_gravity_kN": b[:, 3].sum(),
        "max_translation_or_rotation_diff_m_rad": motion,
        "max_action_diff_kN_kNm": force,
        "max_reaction_diff_kN_kNm": support,
    }


if __name__ == "__main__":
    import sys

    root = Path(sys.argv[1]).resolve()
    table = [check(root / f"M{i}") for i in range(7)]
    with (root / "Native_gravity.csv").open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    print(root / "Native_gravity.csv")
