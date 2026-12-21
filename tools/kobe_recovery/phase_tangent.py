"""Check the inverted-V preload matrix and same-state samples. [REF phase_tangent.py.md]"""

import csv
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from scipy.sparse import diags, load_npz
from scipy.sparse.linalg import LinearOperator, norm, onenormest, splu

from .inverted_design import check, read, sha
from .nodal_refresh import CHANNELS
from .nodal_review import unchanged

AXES = ("UX", "UY", "UZ", "RX", "RY", "RZ")


def estimate(matrix, lu, weights):
    """Estimate cond_1 and check one solve. The inverse is applied through sparse LU."""
    size = matrix.shape[0]

    def solve(x, trans="N"):
        v = weights * x.reshape(-1)
        return (weights * lu.solve(v, trans=trans)).reshape(x.shape)

    inverse = LinearOperator(
        matrix.shape,
        matvec=solve,
        rmatvec=lambda x: solve(x, trans="T"),
        dtype=float,
    )
    lower = float(norm(matrix, 1) * onenormest(inverse, t=1))
    rhs = np.cos(np.arange(size, dtype=float))
    x = solve(rhs)

    def length(v):
        return float(np.linalg.norm(v, np.inf))

    error = length(matrix @ x - rhs) / (
        float(norm(matrix, np.inf)) * length(x) + length(rhs)
    )
    check(np.isfinite([lower, error]).all(), "Nonfinite LU check")
    return {"condition_1_lower": lower, "backward_error_inf": error}


def diagnose(matrix):
    matrix = matrix.astype(float).tocsc()
    d = matrix.diagonal()
    check(
        matrix.shape == (len(d), len(d))
        and len(d) > 1
        and np.isfinite(matrix.data).all()
        and (d > 0).all(),
        "Invalid tangent",
    )
    scale = diags(1 / np.sqrt(d))
    a = (scale @ matrix @ scale).tocsc()
    lu = splu(a)
    return {
        "relative_asymmetry_1": float(norm(matrix - matrix.T, 1) / norm(matrix, 1)),
        "raw": estimate(matrix, lu, 1 / np.sqrt(d)),
        "scaled": estimate(a, lu, np.ones_like(d)),
    }


def samples(path, prefix=""):
    fields = {k: set() for k in CHANNELS}
    tags = set()
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            tag = int(row["node"])
            check(tag not in tags, "Duplicate node")
            tags.add(tag)
            for k in CHANNELS:
                value = row[prefix + k]
                if value != "":
                    check(float(value) == 0, "Same-state change or invalid value")
                    fields[k].add(tag)
    check(tags == fields["reaction_kN"] == fields["reaction_kNm"], "Missing reaction")
    return fields


def owners(path, diagonal):
    ids = []
    spreads = {}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            for key in AXES:
                if row["eq_" + key] == "":
                    continue
                i = int(row["eq_" + key])
                k = float(row["K_" + key])
                check(
                    0 <= i < len(diagonal)
                    and k > 0
                    and np.isclose(k, diagonal[i], rtol=1.0e-10, atol=0),
                    "Diagonal mismatch",
                )
                ids.append(i)
                lo, hi = spreads.get(key, (k, k))
                spreads[key] = (min(k, lo), max(k, hi))
    check(len(set(ids)) == len(ids), "Repeated equation")
    return sorted(ids), {k: hi / lo for k, (lo, hi) in spreads.items()}


def audit(root, selected):
    folder = root / "InvertedCommon"
    r = read(folder / "Report.json")
    check(
        r["schedule_sha256"] == selected
        and r["status"] == "SCREEN_COMPLETE"
        and unchanged(r["refresh"])
        and sha(folder / "Capture.json") == r["capture_sha256"],
        "Preload receipt",
    )
    cap = read(folder / "Capture.json")
    check(sha(folder / "K.npz") == cap["files"]["K.npz"], "Wrong matrix")
    mat = load_npz(folder / "K.npz").tocsr()
    result = {
        "selection": selected,
        "matrix_sha256": cap["files"]["K.npz"],
        "capture_sha256": r["capture_sha256"],
        "dynamic": {},
        "phases": [],
    }
    groups = []
    for p, name in zip(r["phases"], ("Openings", "Walls", "Building"), strict=True):
        path = folder / p["csv"]
        check(
            name == p["name"] and not p["failures"] and sha(path) == p["csv_sha256"],
            "Preload phase",
        )
        current = samples(path, "delta_")
        tags = current["reaction_kN"]
        check(len(tags) == p["nodes"], "Node coverage")
        groups.append(current)
        ids, spread = owners(path, mat.diagonal())
        check(len(ids) == p["equations"], "Equation count")
        print("Factorizing", name, len(ids), flush=True)
        result["phases"].append(
            {
                "phase": name,
                "nodes": len(tags),
                "equations": len(ids),
                "coverage": {k: len(s) for k, s in current.items()},
                "spread": spread,
                "csv_sha256": p["csv_sha256"],
                **diagnose(mat[ids, :][:, ids]),
            }
        )
    check(
        len(ids) == mat.shape[0]
        and all(
            len(current[k]) == r["refresh"]["channels"][k]["nodes"] for k in CHANNELS
        ),
        "Incomplete global check",
    )
    openings, walls, building = groups
    check(
        walls["reaction_kN"] == building["wall_kPa"]
        and all(
            g[k] == building[k] & g["reaction_kN"]
            for g in (openings, walls)
            for k in CHANNELS
        ),
        "Phase channel mismatch",
    )
    for axis in ("XY", "YX"):
        folder = root / "InvertedCommonDynamic1" / axis
        doc = read(folder / "Report.json")
        check(
            doc["axis"] == axis
            and doc["selection"]["schedule_sha256"] == selected
            and not doc["changed"]
            and unchanged(doc["refresh"])
            and [x["t"] for x in doc["rows"]] == [0.01, 0.02, 0.03]
            and sha(folder / "Nodes.csv") == doc["nodes_sha256"],
            "Tower receipt",
        )
        check(current == samples(folder / "Nodes.csv"), "Channel coverage differs")
        result["dynamic"][axis] = {
            "through_s": doc["rows"][-1]["t"],
            "nodes_sha256": doc["nodes_sha256"],
        }
    return result


def publish(root, selected):
    result = audit(root, selected)
    with NamedTemporaryFile("w", encoding="utf8", dir=root, delete=False) as f:
        json.dump(result, f, indent=2, allow_nan=False)
    Path(f.name).replace(root / "Condition.json")
    return result["phases"]


if __name__ == "__main__":
    home = Path.cwd()
    print(
        publish(
            home / "Joint_Review/Consistency/NodePhases",
            sha(home / "Layouts_Study/Common/Selected/M6.json"),
        )
    )
