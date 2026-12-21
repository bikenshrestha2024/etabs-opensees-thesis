"""Check omitted local flexibility at all inverted V work lines. [REF interface_ritz.py.md]"""

import json

import numpy as np
from scipy.linalg import eigh
from scipy.sparse import load_npz
from scipy.sparse.linalg import splu

from . import condition_trace as trace
from . import layout_screen as screen
from .interface_shapes import ROOT
from .inverted_design import COMMON, check, read, sha


def augment(k, m, old, forces, solve):
    """Remove retained motion twice, reject dependent vectors, diagonalize projected K/M."""
    v = np.column_stack([solve(f) for f in forces.T])
    for _ in range(2):
        v -= old @ (old.T @ (m @ v))
    scale = np.sqrt(np.maximum(np.sum(v * (m @ v), axis=0), 0.0))
    check(np.all(scale > 0), "Zero mass load shape")
    v /= scale
    d, u = eigh(v.T @ (m @ v))
    keep = d > 1e-10 * d[-1]
    check(keep.any(), "No new deformation")
    add = v @ (u[:, keep] / np.sqrt(d[keep]))
    space = np.column_stack([old, add])
    stiffness = space.T @ (k @ space)
    values, transform = eigh((stiffness + stiffness.T) / 2, space.T @ (m @ space))
    modes = space @ transform
    check(values.min() > 0 and np.isfinite(modes).all(), "Invalid reduced dynamics")
    return modes, np.sqrt(values), add


def inputs_with_map(root):
    folder = root / "InvertedCommon"
    result = read(root / "Condition_trace.json")
    check(
        sha(root / "PreloadModes.npz") == result["preload_modes_sha256"],
        "Changed preload modes",
    )
    with np.load(root / "PreloadModes.npz") as basis:
        for key, name in (
            ("matrix_sha256", "K.npz"),
            ("mass_sha256", "M.npz"),
            ("selection", "Schedule.json"),
            ("node_map_sha256", "3_Building.csv"),
        ):
            check(sha(folder / name) == result[key] == str(basis[key]), "Input changed")
        phi, omega = basis["phi"], basis["omega"]
    k, m = (load_npz(folder / (name + ".npz")).tocsc() for name in ("K", "M"))
    check(
        np.linalg.norm((k - k.T).data) < 1e-12 * np.linalg.norm(k.data), "Unsymmetric K"
    )
    k = (k + k.T) * 0.5
    check(
        phi.shape == (74100, 96)
        and omega.shape == (96,)
        and np.min(omega) > 0
        and np.allclose(phi.T @ (m @ phi), np.eye(96), atol=1e-7),
        "Modal mass",
    )
    res = np.linalg.norm(k @ phi - (m @ phi) * omega**2, axis=0)
    check(
        np.max(res / np.linalg.norm((m @ phi) * omega**2, axis=0)) < 1e-5, "Eigenpair"
    )
    owners, _, nodes = trace.equation_map(folder / "3_Building.csv", k.diagonal())
    links = read(folder / "Schedule.json")["links"]
    check(
        len(links) == 40
        and all(
            r["parameters"] == {"K": screen.K, "Cd": COMMON, "alpha": 0.4}
            for r in links
        ),
        "Damper schedule",
    )
    # leg_load acts on the structure under unit tension. Extension has opposite sign.
    b = np.column_stack([-trace.leg_load(nodes, r, k.shape[0]) for r in links])
    inputs = m @ np.array([[float(d == a) for a in ("UX", "UY")] for _, d in owners])
    masters = sorted(
        [r for r in nodes.values() if r["role"] == "MASTER"],
        key=lambda r: float(r["z_m"]),
    )
    floor = np.array([[int(row["eq_" + a]) for a in ("UX", "UY")] for row in masters])
    check(floor.shape == (25, 2), "Floor count")
    points = np.array([int(nodes[n]["eq_UZ"]) for n in (1204, 1208, 4860)])
    legs = [j for j, r in enumerate(links) if r["node_j"] == 4860]
    check(len(legs) == 2, "Midpoint pair")
    return k, m, phi, omega, b, inputs, floor, points, legs


def run_case(phi, omega, b, inputs, floor, points, legs, motion, divisions):
    n = len(omega)
    shape = {
        "axial": np.ascontiguousarray(b.T @ phi),
        "periods": 2 * np.pi / omega,
        "gammas": np.ascontiguousarray(phi.T @ inputs),
        "stories": phi[floor].transpose(0, 2, 1),
        "z_m": np.arange(1, 26) * 3.8,
    }
    ag = np.column_stack((motion.x_m_s2[:4095], motion.y_m_s2[:4095]))
    check(
        ag.shape == (4095, 2) and motion.dt_s == 0.01 and motion.duration_s == 40.94,
        "Kobe input",
    )
    _, response = screen.solve(
        shape, ag, 0.01, np.full(40, float(COMMON)), 0.01 / divisions
    )
    hist, roof, drift, base, _, peak = response[:6]
    v = hist[:, :n] @ phi[points].T
    rel = 1000 * (v[:, 2] - np.mean(v[:, :2], axis=1))
    f = hist[:, 2 * n :]
    z = -3.8 / np.hypot(3, 3.8) * f[:, legs].sum(axis=1)
    return (
        {
            "assignment": motion.orientation,
            "modes": n,
            "divisions": divisions,
            "peak_device_kN": float(peak.max()),
            "roof_mm": float(abs(roof[:, -1]).max()),
            "drift_pct": float(abs(drift).max()),
            "shear_kN": float(abs(base).max()),
            "peak_apex_kN": float(abs(z).max()),
            "first7_apex_kN": float(abs(z[:701]).max()),
            "relative_mm": float(abs(rel).max()),
            "energy_ratio": float(response[-1]),
        },
        z,
        f,
    )


def evaluate(root):
    k, m, phi, w, b, inputs, floor, points, legs = inputs_with_map(root)
    motions = [
        v
        for v in screen.load_suite(screen.DEFAULT_RECORDS).values()
        if v.event == "Kobe"
    ]
    check(
        {v.orientation for v in motions} == {"XY", "YX"} and len(motions) == 2,
        "Orientations",
    )
    load = np.zeros(len(phi))
    load[points] = [-0.5, -0.5, 1.0]
    lu = splu(k.tocsc())
    full = float(load @ lu.solve(load)) * 1000
    forces = np.column_stack([b, inputs])
    rows = []
    histories = {}
    for order in range(3):
        if order:
            phi, w, add = augment(k, m, phi, forces, lu.solve)
            forces = m @ add
        flex = float(np.sum(((load @ phi) / w) ** 2) * 1000)
        print(order, len(w), w[-1], full, flex, flush=True)
        if order:
            check(abs(1 - flex / full) < 1e-5, "Unresolved static compliance")
        # Limit omega*h for the high-frequency Ritz modes and test halving.
        div = 8
        while w[-1] * 0.01 / div > 1:
            div *= 2
        check(div <= 128, "Excessive explicit step")
        for motion in motions:
            prev = None
            for step in (div, 2 * div):
                result, z, f = run_case(
                    phi, w, b, inputs, floor, points, legs, motion, step
                )
                result.update(
                    order=order,
                    flexibility_mm_per_kN=flex,
                    max_omega_rad_s=float(w[-1]),
                )
                if prev is not None:
                    result["refinement_apex_kN"] = float(abs(z - prev[0]).max())
                    result["refinement_device_kN"] = float(abs(f - prev[1]).max())
                if order:
                    result["basis_apex_kN"] = float(
                        abs(z - histories[order - 1, motion.orientation]).max()
                    )
                prev = z, f
                rows.append(result)
            histories[order, motion.orientation] = z
            print(result, flush=True)
    return {
        "scope": "Frozen M6 gravity tangent with 40 nonlinear Maxwell links and 2.5% modal damping",
        "duration_s": 40.94,
        "static_mm_per_kN": full,
        "rows": rows,
        "inputs": {v.orientation: [v.x_sha256, v.y_sha256] for v in motions},
        "modes_sha256": sha(root / "PreloadModes.npz"),
        "selection": sha(root / "InvertedCommon/Schedule.json"),
    }


if __name__ == "__main__":
    report = evaluate(ROOT.parent)
    with (ROOT.parent / "Interface_ritz.json").open("x") as stream:
        json.dump(report, stream, allow_nan=False, indent=2)
