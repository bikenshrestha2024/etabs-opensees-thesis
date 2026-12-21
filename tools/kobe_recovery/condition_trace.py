"""Recover all M6 preload equations after a diaphragm Schur solve. [REF condition_trace.py.md]"""

import csv
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import scipy.sparse.linalg as spla
from scipy.sparse import load_npz
from scipy.sparse.linalg import splu

from components.validation import stiffness_conditioning as sc

from . import phase_tangent as phase
from .inverted_design import check, read, sha
from .nodal_phases import project


def diaphragm_split(k, retained):
    """Factor all interior equations, preserving both off-diagonal blocks."""
    n = k.shape[0]
    j = np.asarray(retained)
    check(
        k.shape == (n, n)
        and j.ndim == 1
        and np.issubdtype(j.dtype, np.integer)
        and 0 < j.size < n
        and j.size == np.unique(j).size
        and j.min() >= 0
        and j.max() < n,
        "Invalid retained equations",
    )
    check(np.isfinite(k.data).all() and np.all(k.diagonal() > 0), "Invalid tangent")
    i = np.setdiff1d(np.arange(n), j)
    scale = 1 / np.sqrt(k.diagonal())
    a = sc.scaled(k)
    interior = a[i, :][:, i].tocsc()
    b = a[i, :][:, j]
    c = a[j, :][:, i]
    lu = splu(interior)
    # One column at a time bounds the workspace for the sparse triangular solves.
    y = np.column_stack([lu.solve(b[:, h].toarray().ravel()) for h in range(j.size)])
    s = a[j, :][:, j].toarray() - c @ y
    check(
        np.all(np.diag(s) > 0) and np.isfinite(s).all(), "Invalid diaphragm Schur block"
    )
    d = 1 / np.sqrt(np.diag(s))
    reduced = sc.scaled(s)
    check(np.linalg.matrix_rank(reduced) == j.size, "Singular Schur block")
    info = {
        "interior_count": int(i.size),
        "retained_count": int(j.size),
        "interior_condition_1_lower": phase.estimate(interior, lu, np.ones(i.size))[
            "condition_1_lower"
        ],
        "retained_condition_1": float(np.linalg.cond(reduced, 1)),
    }

    def solve(rhs):
        check(rhs.shape == (n,) and np.isfinite(rhs).all(), "Invalid right hand side")
        g = rhs * scale
        x = lu.solve(g[i])
        z = d * np.linalg.solve(reduced, d * (g[j] - c @ x))
        g[j] = z
        g[i] = x - y @ z
        return scale * g

    return info, solve


def equation_map(path, diagonal):
    """Check physical owners and separate the actual in-plane master equations."""
    ids, _ = phase.owners(path, diagonal)
    check(ids == list(range(len(diagonal))), "Incomplete equation map")
    owners = [None] * len(ids)
    retained = []
    nodes = {}
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            n = int(row["node"])
            check(n not in nodes, "Duplicate node")
            nodes[n] = row
            equations = {
                key: int(row["eq_" + key]) for key in phase.AXES if row["eq_" + key]
            }
            if row["role"] == "MASTER":
                check(set(equations) == {"UX", "UY", "RZ"}, "Unexpected master")
                retained.extend(equations.values())
            for name, index in equations.items():
                owners[index] = (n, name)
    return owners, retained, nodes


def leg_load(nodes, link, size):
    """Unit tension applied to the two floor nodes with work-conjugate moments."""
    points = [nodes[tag] for tag in link["nodes"]]
    low, high = [np.array([float(r[a + "_m"]) for a in "xyz"]) for r in points]
    delta = high - low
    check(
        delta[2] > 0
        and np.isclose(np.linalg.norm(delta), link["length_m"], rtol=1e-10, atol=0),
        "Leg geometry",
    )
    out = np.zeros(size)
    for row, sign in zip(points, (1, -1), strict=True):
        check(
            row["role"] == "FLOOR_SLAVE" and str(link["tag"]) in row["FVD"].split(),
            "Incorrect attachment",
        )
        master = nodes[int(row["retained"])]
        check(master["role"] == "MASTER", "Invalid master")
        dx, dy = [float(row[a + "_m"]) - float(master[a + "_m"]) for a in "xy"]
        force = sign * delta / np.linalg.norm(delta)
        action = project([*force, 0, 0, 0], dx, dy)
        for key, value in zip(phase.AXES, action, strict=True):
            if value:
                out[int(master["eq_" + key])] += value
        out[int(row["eq_UZ"])] += force[2]
    return out


def probes(nodes, links, size):
    """Structural unit loads, separate from any recorded or predicted FVD forces."""
    roof = max(
        (r for r in nodes.values() if r["role"] == "MASTER"),
        key=lambda r: float(r["z_m"]),
    )
    for row, axis in [(roof, "UX"), (roof, "UY"), (nodes[4860], "UZ")]:
        load = np.zeros(size)
        load[int(row["eq_" + axis])] = 1
        yield f"{row['node']}_{axis}", load
    pair = []
    for link in links:
        load = leg_load(nodes, link, size)
        yield f"leg_{link['tag']}", load
        if link["node_j"] == 4860:
            pair.append(load)
    check(len(pair) == 2, "Expected two legs at 4860")
    yield "4860_sum", pair[0] + pair[1]
    yield "4860_difference", pair[0] - pair[1]
    load = np.zeros(size)
    for n, force in POINTS.items():
        load[int(nodes[n]["eq_UZ"])] = force
    yield "4860_balanced", load


def recovery(k, owners, retained, nodes, links):
    """Compare recovered solutions to direct sparse LU in original units."""
    info, solve = diaphragm_split(k, retained)
    ref = splu(k.tocsc())
    rotation = np.array([key.startswith("R") for _, key in owners])
    apex = int(nodes[4860]["eq_UZ"])
    checks = {}
    solution = None
    for name, load in probes(nodes, links, len(owners)):
        x = solve(load)
        if name == "4860_balanced":
            solution = x
        expected = ref.solve(load)
        residual = abs(k @ x - load)
        values = {}
        for key, mask in (("translation", ~rotation), ("rotation", rotation)):
            reference = float(max(abs(expected[mask])))
            check(reference > 0, "Empty reference")
            values[key + "_relative"] = (
                float(max(abs((x - expected)[mask]))) / reference
            )
        checks[name] = {
            **values,
            "residual_force_kN": float(max(residual[~rotation])),
            "residual_moment_kNm": float(max(residual[rotation])),
            "apex_UZ_m": float(x[apex]),
            "apex_delta_m": float(abs(x[apex] - expected[apex])),
        }
    info["probes"] = checks
    info["recovered_error_relative_max"] = max(
        max(v["translation_relative"], v["rotation_relative"]) for v in checks.values()
    )
    for key in ("residual_force_kN", "residual_moment_kNm", "apex_delta_m"):
        info[key + "_max"] = max(v[key] for v in checks.values())
    return info, solution


def preload_modes(k, m, count=96, *, saved=None):
    """Mass-normalized symmetric preload modes. Retain all massless coordinates."""
    check(sc.asymmetry(k) < 1e-12 and sc.asymmetry(m) < 1e-12, "Asymmetric matrix")
    h = (k + k.T) * 0.5
    if saved is None:
        eig, phi = spla.eigsh(
            h,
            k=count,
            M=m,
            sigma=0,
            which="LM",
            v0=np.cos(np.arange(k.shape[0])),
            tol=1e-11,
        )
    else:
        phi, omega = saved["phi"], saved["omega"]
        check(
            phi.shape == (k.shape[0], count)
            and omega.shape == (count,)
            and np.all(omega > 0)
            and np.all(np.diff(omega) >= 0),
            "Invalid basis",
        )
        eig = omega**2
    inertia = m @ phi
    orthogonality = float(np.max(abs(phi.T @ inertia - np.eye(count))))
    rel = float(
        np.max(
            np.linalg.norm(h @ phi - inertia * eig, axis=0)
            / np.linalg.norm(inertia * eig, axis=0)
        )
    )
    check(np.all(eig > 0) and orthogonality < 1e-8 and rel < 1e-5, "Eigenpairs")
    return {
        "phi": phi,
        "omega": np.sqrt(eig),
        "relative_residual": rel,
        "mass_orthogonality_error": orthogonality,
    }


POINTS = {4860: 1.0, 1204: -0.5, 1208: -0.5}


def flexibility(phi, omega):
    """Compliance conjugate to the balanced vertical forces in mm/kN."""
    check(np.isfinite(omega).all() and np.all(omega > 0), "Frequency")
    relative = sum(f * phi[n] for n, f in POINTS.items())
    check(relative.shape == omega.shape and np.isfinite(relative).all(), "Mode shape")
    return 1000 * np.cumsum((relative / omega) ** 2)


def compliance(root, owners, solution, modes, model_sha):
    folder = root / "Interface"
    basis = read(folder / "Basis.json")
    verified = read(folder / "Verified.json")
    check(
        basis["layout"] == "M6"
        and basis["model"] == model_sha
        and sha(folder / "Shapes.npz") == verified["shape_sha256"]
        and sha(folder / "Modes.npz") == basis["artifacts"]["Modes.npz"],
        "Elastic basis",
    )
    with (
        np.load(folder / "Shapes.npz") as shapes,
        np.load(folder / "Modes.npz") as modal,
    ):
        tags = shapes["node_id"].tolist()
        xyz = shapes["xyz"]
        check(
            all(tags.count(n) == 1 for n in POINTS)
            and np.allclose(
                [xyz[tags.index(n)] for n in POINTS],
                [[3, 6, 49.4], [0, 6, 45.6], [6, 6, 45.6]],
            ),
            "Wrong work points",
        )
        phi = shapes["phi"]
        elastic = flexibility(
            {n: phi[tags.index(n), :, 2] for n in POINTS}, 2 * np.pi / modal["periods"]
        )
    check(len(elastic) == len(modes["omega"]) == 96, "Mode count")
    idx = {n: owners.index((n, "UZ")) for n in POINTS}
    approx = flexibility({n: modes["phi"][i] for n, i in idx.items()}, modes["omega"])
    full = 1000 * sum(POINTS[n] * solution[i] for n, i in idx.items())
    check(full > 0 and np.isfinite(full), "Invalid work")
    return {
        "load_kN": POINTS,
        "full_mm_per_kN": float(full),
        "elastic96_mm_per_kN": float(elastic[-1]),
        "preload96_mm_per_kN": float(approx[-1]),
        "preload96_fraction": float(approx[-1] / full),
        "preload_cumulative_mm_per_kN": {
            str(n): float(approx[n - 1]) for n in (8, 24, 48, 96)
        },
        "elastic_modal_sha256": basis["artifacts"]["Modes.npz"],
        "elastic_shapes_sha256": verified["shape_sha256"],
        "mass_orthogonality_error": float(modes["mass_orthogonality_error"]),
        "relative_residual": float(modes["relative_residual"]),
    }


def audit(root, selected, archive_hash=None):
    folder = root / "InvertedCommon"
    phases = read(root / "Condition.json")
    receipt = read(folder / "Report.json")
    cap = read(folder / "Capture.json")
    building = folder / "3_Building.csv"
    check(
        receipt["status"] == "SCREEN_COMPLETE"
        and cap["scope"]["layout"] == "M6"
        and sha(folder / "Capture.json")
        == phases["capture_sha256"]
        == receipt["capture_sha256"]
        and selected
        == phases["selection"]
        == cap["selection"]["schedule_sha256"]
        == receipt["schedule_sha256"]
        == sha(folder / "Schedule.json")
        and sha(building)
        == phases["phases"][-1]["csv_sha256"]
        == receipt["phases"][-1]["csv_sha256"]
        and sha(folder / "K.npz") == phases["matrix_sha256"] == cap["files"]["K.npz"]
        and sha(folder / "M.npz") == cap["files"]["M.npz"],
        "Preload or schedule mismatch",
    )
    links = read(folder / "Schedule.json")["links"]
    check(
        len(links) == 40
        and sorted(x["tag"] for x in links)
        == sorted(cap["selection"]["active_fvd_tags"]),
        "Unexpected device set",
    )
    k, m = [load_npz(folder / file).tocsc() for file in ("K.npz", "M.npz")]
    check(
        k.shape == m.shape and np.isfinite(m.data).all() and np.all(m.diagonal() >= 0),
        "Invalid mass matrix",
    )
    owners, retained, nodes = equation_map(building, k.diagonal())
    check(
        len(retained) == 75 and len(nodes) == phases["phases"][-1]["nodes"],
        "M6 node count",
    )
    report = sc.analyse(k, owners)
    check(report["status"] == "COMPUTED", "Launcher 38 singularity")
    static, solution = recovery(k, owners, retained, nodes, links)
    node_hash = phases["phases"][-1]["csv_sha256"]
    archive = root / "PreloadModes.npz"
    identities = {
        "matrix_sha256": cap["files"]["K.npz"],
        "mass_sha256": cap["files"]["M.npz"],
        "selection": selected,
        "node_map_sha256": node_hash,
    }
    if archive_hash is None:
        modes = preload_modes(k, m)
    else:
        check(sha(archive) == archive_hash, "Changed preload archive")
        with np.load(archive) as saved:
            check(
                all(str(saved[key]) == value for key, value in identities.items()),
                "Changed inputs",
            )
            modes = preload_modes(k, m, saved=saved)
    check(
        np.isclose(modes["omega"][0] ** 2, cap["eigenvalue_rad2_s2"], rtol=1e-5),
        "Mode 1",
    )
    comp = compliance(root, owners, solution, modes, cap["scope"]["model_sha256"])
    if archive_hash is None:
        with NamedTemporaryFile("wb", dir=root, delete=False) as stream:
            np.savez(stream, **modes, **identities)
        Path(stream.name).replace(archive)
    frozen = []
    for step_ms in (10.0, 2.5, 0.625):
        effective = k + (4 / (step_ms / 1000) ** 2) * m
        info = phase.diagnose(effective)
        frozen.append(
            {
                "step_ms": step_ms,
                "scaled_condition_1_lower": info["scaled"]["condition_1_lower"],
                "raw_condition_1_lower": info["raw"]["condition_1_lower"],
            }
        )
    return {
        "status": "DIAGNOSTIC_ONLY",
        "selection": selected,
        "matrix_sha256": cap["files"]["K.npz"],
        "mass_sha256": cap["files"]["M.npz"],
        "capture_sha256": phases["capture_sha256"],
        "node_map_sha256": phases["phases"][-1]["csv_sha256"],
        "launcher38": report,
        "static": static,
        "compliance": comp,
        "preload_modes_sha256": sha(root / "PreloadModes.npz"),
        "frozen": frozen,
        "scope": "Preload tangent only. Unit loads and frozen K+4M/h^2 exclude regional damping and nonlinear updates.",
    }


def publish(home, archive_hash=None):
    root = home / "Joint_Review/Consistency/NodePhases"
    result = audit(
        root, sha(home / "Layouts_Study/Common/Selected/M6.json"), archive_hash
    )
    with NamedTemporaryFile("w", encoding="utf8", dir=root, delete=False) as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    Path(stream.name).replace(root / "Condition_trace.json")
    return result


if __name__ == "__main__":
    print(publish(Path.cwd())["status"])
