"""Frozen M6 preload sensitivity to upper middle arm bending. [REF phase_release.py.md]"""

from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, diags, load_npz
from scipy.sparse.linalg import splu

from components.model import lintel_beam_hinge as builder

from . import condition_trace, phase_incidence, phase_tangent
from .inverted_design import check, read, sha, write

PHASES = Path("Joint_Review/Consistency/NodePhases")
IN_PLANE = [0, 4, 6, 10]


def bending(ei, h):
    """Global UX, RY at i and j for an unloaded +Z Euler-Bernoulli arm."""
    return (
        ei
        / h**3
        * np.array(
            [
                [12, 6 * h, -12, 6 * h],
                [6 * h, 4 * h * h, -6 * h, 2 * h * h],
                [-12, -6 * h, 12, -6 * h],
                [6 * h, 2 * h * h, -6 * h, 4 * h * h],
            ]
        )
    )


def projection(dy):
    """Upper UX = master UX - dy master RZ. Both RY components remain local."""
    return np.array(
        [[1, 0, 0, 0, 0], [0, 1, 0, 0, 0], [0, 0, 1, -dy, 0], [0, 0, 0, 0, 1]]
    )


def verify_actions(e, nu, h, area, inertia, disp, end):
    """Replay both bending planes, torsion and axial action at the two arm ends."""
    k = bending(e * inertia, h)
    full = np.zeros((12, 12))
    full[np.ix_(IN_PLANE, IN_PLANE)] = k
    side = [1, 3, 7, 9]
    sign = [1, -1, 1, -1]
    full[np.ix_(side, side)] = k * np.outer(sign, sign)
    g = e / (2 * (1 + nu))
    for ids, scale in (([2, 8], e * area / h), ([5, 11], g * inertia / h)):
        full[np.ix_(ids, ids)] = scale * np.array([[1, -1], [-1, 1]])
    errors = abs(full @ disp - end).reshape(2, 6)
    check(errors.max() < 1e-7, "Unexpected unloaded arm actions")
    return k, errors


def contribution(cells, tie, native, rows, k, state):
    a, b, m = (tie[z] for z in ("node_i", "node_j", "master"))
    ends = {n for cell in cells for n in cell["nodes"]}
    xyz = np.array([native["nodes"][str(n)]["xyz"] for n in ends])
    check(
        len(cells) == 4
        and len(ends) == 9
        and a in ends
        and b in ends
        and all(s["properties"] == cells[0]["properties"] for s in cells)
        and np.allclose(np.ptp(xyz, axis=0), [2, 0, 1.5], rtol=0, atol=1e-10)
        and np.allclose(
            native["nodes"][str(a)]["xyz"], xyz.mean(axis=0), rtol=0, atol=1e-10
        )
        and rows[a]["role"] == "FREE"
        and rows[b]["role"] == "FLOOR_SLAVE"
        and int(rows[b]["retained"]) == m
        and rows[m]["role"] == "MASTER"
        and tie["height_m"] == 0.75,
        "Expected X header and vertical upper middle arm",
    )
    prop = cells[0]["properties"]
    disp = np.array([u for n in (a, b) for u in native["nodes"][str(n)]["u"]])
    target = np.array(native["elements"][str(tie["tag"])]["actions"])
    bend, errors = verify_actions(
        prop["E"],
        prop["nu"],
        tie["height_m"],
        builder.RIGID_AREA_M2,
        builder.RIGID_INERTIA_M4,
        disp,
        target,
    )
    eq = [
        int(rows[n]["eq_" + d])
        for n, d in ((a, "UX"), (a, "RY"), (m, "UX"), (m, "RZ"), (b, "RY"))
    ]
    dy = float(rows[b]["y_m"]) - float(rows[m]["y_m"])
    t = projection(dy)
    j = t.T @ bend @ t
    load = t.T @ target[IN_PLANE]
    # The six i-to-upper entries isolate the projected arm before subtraction.
    cross = k[eq[:2], :][:, eq[2:]].toarray()
    check(
        abs(dy) == 3
        and np.max(abs(t @ state[eq] - disp[IN_PLANE])) < 1e-12
        and np.max(abs(j @ state[eq] - load)) < 1e-7
        and np.allclose(cross, j[:2, 2:], rtol=1e-10, atol=0),
        "Arm projection mismatch",
    )
    return (
        eq,
        j,
        load,
        {
            "tag": tie["tag"],
            "node_i": a,
            "node_j": b,
            "master": m,
            "dy_m": dy,
            "max_force_error_kN": float(errors[:, :3].max()),
            "max_moment_error_kNm": float(errors[:, 3:].max()),
            "max_cross_relative_error": float(
                abs((cross - j[:2, 2:]) / j[:2, 2:]).max()
            ),
        },
    )


def perturbation(folder, arms, rows, k, state):
    raw = read(folder / "Domain" / phase_incidence.MODEL)
    native = read(folder / "Native.json")
    cells = {o: [] for o in arms}
    for cell in raw["shells"]:
        if cell["object"] in cells:
            cells[cell["object"]].append(cell)
            for n in cell["nodes"]:
                check(
                    raw["nodes"][str(n)] == native["nodes"][str(n)]["xyz"],
                    "Header offset",
                )
    entries, observations = [], {}
    removed = np.zeros(len(state))
    for obj, tie in arms.items():
        eq, block, load, observations[obj] = contribution(
            cells[obj], tie, native, rows, k, state
        )
        entries.extend(
            (i, j, block[a, b]) for a, i in enumerate(eq) for b, j in enumerate(eq)
        )
        removed[eq] += load
    i, j, values = zip(*entries, strict=True)
    sub = coo_matrix((values, (i, j)), shape=k.shape).tocsc()
    check(np.max(abs(sub @ state - removed)) < 1e-7, "Work-point assembly")
    return (k - sub).tocsc(), removed, observations


def response(k, force, translations):
    out = phase_tangent.diagnose(k)
    check(out["energy"]["status"] == "positive", "Inconclusive gravity energy")
    scale = diags(1 / np.sqrt(k.diagonal()))
    lu = splu((scale @ k @ scale).tocsc())
    x = scale @ lu.solve(scale @ force)
    err = abs(k @ x - force)
    ans = 1000 * (force.T @ x)
    check(
        err.max() < 1e-6 and np.allclose(ans, ans.T, rtol=1e-6, atol=1e-10),
        "Unit load balance or reciprocity",
    )
    out.update(
        roof_X_mm_per_kN=float(ans[0, 0]),
        balanced_4860_mm_per_kN=float(ans[1, 1]),
        force_residual_kN=float(err[translations].max()),
        moment_residual_kNm=float(err[~translations].max()),
    )
    return out


def audit(root):
    """Reproduce 100 upper arms in kN, m, radians. Never change the native model."""
    f = root / "InvertedCommon"
    report = read(f / "Report.json")
    cap = read(f / "Capture.json")
    ref = read(root / "Condition_trace.json")
    raw = f / "Domain" / phase_incidence.MODEL
    check(
        sha(raw)
        == cap["scope"]["model_sha256"]
        == report["inputs_sha256"][phase_incidence.MODEL]
        and sha(Path(builder.__file__))
        == report["inputs_sha256"]["header_builder_checked"]
        and sha(f / "K.npz") == cap["files"]["K.npz"] == ref["matrix_sha256"]
        and sha(f / "3_Building.csv")
        == report["phases"][-1]["csv_sha256"]
        == ref["node_map_sha256"]
        and sha(f / "Capture.json") == ref["capture_sha256"]
        and sha(f / "Schedule.json") == ref["selection"],
        "Changed source or preload",
    )
    arms = phase_incidence.ties(root)
    k = load_npz(f / "K.npz").tocsc()
    owners, masters, rows = condition_trace.equation_map(
        f / "3_Building.csv", k.diagonal()
    )
    check(
        k.shape == (74100, 74100) and len(masters) == 75 and len(arms) == 100,
        "Wrong M6 phase",
    )
    state = np.array([float(rows[t][name]) for t, name in owners])
    check(np.isfinite(state).all(), "Invalid gravity displacements")
    released, removed, obs = perturbation(f, arms, rows, k, state)
    roof = max(
        (r for r in rows.values() if r["role"] == "MASTER"),
        key=lambda r: float(r["z_m"]),
    )
    force = np.zeros((k.shape[0], 2))
    force[int(roof["eq_UX"]), 0] = 1
    for n, pz in condition_trace.POINTS.items():
        force[int(rows[n]["eq_UZ"]), 1] = pz
    translation = np.array([name.startswith("U") for _, name in owners])
    before = response(k, force, translation)
    check(
        abs(before["balanced_4860_mm_per_kN"] / ref["compliance"]["full_mm_per_kN"] - 1)
        < 1e-6,
        "Control compliance",
    )
    after = response(released, force, translation)
    pct = {
        key: 100 * (after[key] / before[key] - 1.0)
        for key in ("roof_X_mm_per_kN", "balanced_4860_mm_per_kN")
    }
    pct["scaled_condition_estimate"] = 100 * (
        after["scaled"]["condition_1_lower"] / before["scaled"]["condition_1_lower"]
        - 1.0
    )
    return {
        "scope": "Frozen seismic gravity tangent only. No re-equilibration or release approval.",
        "capture_sha256": ref["capture_sha256"],
        "selection": ref["selection"],
        "matrix_sha256": ref["matrix_sha256"],
        "builder_sha256": report["inputs_sha256"]["header_builder_checked"],
        "control": before,
        "released": after,
        "change_pct": pct,
        "roof_master": int(roof["node"]),
        "removed_at_gravity": {
            "max_force_kN": float(abs(removed[translation]).max()),
            "max_moment_kNm": float(abs(removed[~translation]).max()),
        },
        "arms": obs,
    }


if __name__ == "__main__":
    folder = Path.cwd() / PHASES
    data = audit(folder)
    write(folder / "UpperArmSensitivity.json", data)
    print(data["change_pct"])
