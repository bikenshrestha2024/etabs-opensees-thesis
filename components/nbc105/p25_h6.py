"""Conditional AISC 341-22 §H6 panel study. N, mm, MPa internally.
[REF docs/validation/P25_H6.md] No modification to any building domain.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.sparse.linalg import LinearOperator, eigs
from threadpoolctl import threadpool_limits

from components.model import p25_connector_grid as grid
from components.nbc105.p25 import STEEL, require

ES = 200000.0
FY = 345.0  # assumed A572 Gr 50 plate, Table A3.2
RY = 1.1
FU = 450.0  # proposed certified minimum for studs, subject to procurement
HEIGHT = grid.HEIGHT_MM
WIDTHS = (2000, 4000, 6000)


def flexure(t, e=ES, poisson=0.3):
    """Kirchhoff plate rigidity D in N mm. [REF docs/source/components/nbc105/p25_h6.py.md]"""
    return e * t**3 / (12 * (1 - poisson**2))


def steel_limits(d):
    """Steel-only ceilings per stud in kN. AISC 341 D2.8 and Specification I8.3. [REF docs/source/components/nbc105/p25_h6.py.md]"""
    require(0 < d <= 19, "AISC 341-22 D2.8 stud diameter limit")
    cyclic = 0.75 * math.pi * d * d / 4 * FU / 1000
    return 0.65 * cyclic, 0.75 * cyclic


def transfer(width, t):
    """Web and stud screens. Use the full expected steel web as an upper target for H6.6d(2). [REF docs/source/components/nbc105/p25_h6.py.md]"""
    require(width in WIDTHS and t in (20, 25, 28, 30, 36), "unreviewed panel")
    x, z = grid.stud_grid(width, plate_mm=t)
    d, h = grid.STEM_MM, grid.LENGTH_MM
    v, p = steel_limits(d)
    n = 2 * len(x) * len(z)
    edge = min(x[0], width - x[-1], z[0], HEIGHT - z[-1])
    pitches = [*np.diff(x), *np.diff(z)]
    isolated = bool(edge >= 1.5 * h and min(pitches) >= 3 * h)
    leaf = (600 - t) / 2
    require(
        leaf >= 100
        and t >= 10
        and d <= 2.5 * t
        and h >= 8 * d
        and grid.HEAD_MM >= 1.6 * d
        and min(pitches) >= 4 * d
        and max(pitches) <= 32 * d,
        "stud or web dimensions",
    )
    nominal = 0.6 * FY * t * width / 1000
    force = nominal * RY
    demand = force / n
    # Conditional steel-only capacity available for tension after average shear.
    margin = p * max(0, 1 - (demand / v) ** (5 / 3)) ** (3 / 5)
    sv = (
        math.pi
        / 4
        * (
            d**2 * (h - grid.HEAD_THICKNESS_MM)
            + grid.HEAD_MM**2 * grid.HEAD_THICKNESS_MM
        )
        / 1e9
    )
    # F5.4a uses boundary centrelines. These are placeholders pending an actual
    # perimeter frame. A solid 600-wide steel strip is a geometric upper bound.
    ic = 0.0031 * t * HEIGHT**4 / width
    ib = 0.0031 * t * width**4 / HEIGHT
    return {
        "width_mm": width,
        "t_mm": t,
        "leaf_mm": leaf,
        "proxy_vbe_I_mm4": ic,
        "proxy_termination_hbe_I_mm4": ib,
        "solid_strip_depth_mm": (12 * ic / 600) ** (1 / 3),
        "nominal_double_fillet_leg_mm": (nominal * 1000 / width)
        / (0.75 * 0.60 * 490 * 2 / math.sqrt(2)),
        "shear_rupture_min_Fu_MPa": FY / 0.75,
        # I8.3 conditional resistance. Developed steel must match nominal
        # Fu*As, with neither response allocated twice to one hairpin.
        "breakout_bar_area_at_500_mm2": math.pi * d * d / 4 * FU / 500,
        "Vn_kN": nominal,
        "conditional_phi_Vn_kN": 0.9 * nominal,
        "expected_plate_kN": force,
        "edge_nominal_kN_m": nominal * 1000 / width,
        "expected_web_kN_m": force * 1000 / width,
        "total_studs": n,
        "per_stud_shear_steel_kN": v,
        "per_stud_tension_steel_kN": p,
        "sum_stud_shear_steel_kN": n * v,
        "average_shear_kN": demand,
        "steel_shear_use": demand / v,
        "min_steel_count": math.ceil(force / v),
        "conditional_tension_left_kN": margin,
        "end_clear_mm": leaf - h,
        "min_edge_mm": edge,
        "min_pitch_mm": min(pitches),
        "max_pitch_mm": max(pitches),
        "isolated_stud": isolated,
        "net_stud_kN": n * sv * (STEEL - 24.992618),
        "release": "OPEN",
    }


def _derivative(m):
    """Integral of sin(iπx/a) times d sin(jπx/a)/dx. Zero for like parities."""
    i, j = m[:, None], m[None, :]
    return np.divide(
        2 * i * j, i * i - j * j, out=np.zeros((len(m), len(m))), where=(i + j) % 2 == 1
    )


def mode(width, t, order, *, restraint=1.0, rc_factor=0.5, stations=None, leaves=2):
    """Sine-series elastic bifurcation of a simply supported full-height pier strip.

    Steel alone carries the trial membrane shear flow. Discrete transverse springs
    attach it to RC leaves with their own flexure. No membrane composite leverage
    credited between leaves. 'inf' imposes zero relative deflection at stud points.
    The free test accepts other widths for square-plate verification.
    [REF docs/source/components/nbc105/p25_h6.py.md]
    """
    require(
        width > 0
        and 0 < t < 600
        and order >= 6
        and restraint >= 0
        and 0 < rc_factor <= 1,
        "buckling inputs",
    )
    nx = round(order * width / HEIGHT)
    require(nx >= 3, "increase order")
    x, z = np.arange(1, nx + 1), np.arange(1, order + 1)
    dx, dz = _derivative(x), _derivative(z)
    wave = (
        (x[:, None] * math.pi / width) ** 2 + (z[None, :] * math.pi / HEIGHT) ** 2
    ).ravel()
    fs = 4 / (width * HEIGHT * flexure(t) * wave**2)
    if restraint:
        a, b = grid.stud_grid(width)
        require(leaves in (1, 2), "RC leaves")
        if stations is not None:
            require(
                len(set(stations)) == len(stations)
                and len(stations) >= len(a) * len(b),
                "roof face points",
            )
            u, v = np.asarray(stations).T
            require(
                np.all((u > 0) & (u < width) & (v > 0) & (v < HEIGHT)),
                "point coordinates",
            )
            basis_x = np.sin(np.outer(u, x) * math.pi / width)
            basis_z = np.sin(np.outer(v, z) * math.pi / HEIGHT)
            points = (basis_x[:, :, None] * basis_z[:, None, :]).reshape(len(u), -1)
        else:
            points = np.kron(
                np.sin(np.outer(a, x) * math.pi / width),
                np.sin(np.outer(b, z) * math.pi / HEIGHT),
            )
        # Unit reaction at stud stations. The two concrete skins contribute their
        # individual bending stiffnesses in parallel. Use one active tension shank.
        fc = (
            fs
            * flexure(t)
            / (leaves * flexure((600 - t) / 2, 33541.02 * rc_factor, 0.2))
        )
        k = restraint * ES * (math.pi * grid.STEM_MM**2 / 4) / grid.LENGTH_MM
        if math.isinf(k):
            require(
                nx >= len(a) and order >= len(b),
                "insufficient terms for point constraints",
            )
        system = (points * (fs + fc)) @ points.T
        system.flat[:: len(system) + 1] += 1 / k
        factor = cho_factor(system)

    def response(vector):
        g = (-2 * dx @ vector.reshape(nx, order) @ dz.T).ravel()
        free = fs * g
        if not restraint:
            return free, None
        reactions = cho_solve(factor, points @ free, check_finite=False)
        return free - fs * (points.T @ reactions), reactions

    # Largest positive real eigenvalue of K^-1 G is reciprocal shear flow.
    size = nx * order
    op = LinearOperator((size, size), matvec=lambda v: response(v)[0], dtype=float)
    vals, vecs = eigs(
        op, k=1, which="LR", tol=1e-10, v0=np.random.default_rng(42).normal(size=size)
    )
    lam = vals[0].real
    require(abs(vals[0].imag) < 1e-9 * lam and lam > 0, "invalid shear eigenvalue")
    vec = vecs[:, 0].real
    w, r = response(vec)
    error = np.linalg.norm(w / lam - vec) / np.linalg.norm(vec)
    require(error < 1e-6, "high eigen residual")
    # Imperfection sensitivity only. Normalise first mode to a 1 mm peak.
    ax = np.linspace(0, math.pi, 4 * nx + 1)
    az = np.linspace(0, math.pi, 4 * order + 1)
    peak = np.max(
        np.abs(
            np.sin(np.outer(ax, x)) @ vec.reshape(nx, order) @ np.sin(np.outer(z, az))
        )
    )
    critical = 1 / (lam * t)
    ratio = critical / (0.6 * FY)
    per_mm = None
    if r is not None and ratio > RY:
        # Initial shape taken stress-free in both surfaces. Additional
        # reaction at expected steel shear, no inelastic tension credit.
        per_mm = max(abs(r)) / (lam * peak * 1000) * RY / (ratio - RY)
    return {
        "width_mm": width,
        "t_mm": t,
        "terms_x": nx,
        "terms_z": order,
        "restraint": "fixed points" if math.isinf(restraint) else restraint,
        "leaves": leaves,
        "RC_factor": rc_factor,
        "tau_cr_MPa": critical,
        "elastic_lba_over_Vn": ratio,
        "reaction_kN_per_mm": per_mm,
        "residual": error,
        "release": "OPEN",
    }


def _read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _write(folder, key, rows):
    path = folder / (key + ".csv")
    folder.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def bucket(layout, cuts, expected, sizes):
    """All cuts, two ends and all signs. Group by physical panel, never sum cuts. [REF docs/source/components/nbc105/p25_h6.py.md]"""
    from collections import Counter

    from components.nbc105.p25_review import yield_screen

    require(
        len(cuts) == 49
        and Counter(p.parent.name for p in cuts) == Counter(expected.keys()),
        "signed cases",
    )
    peaks = {}
    for path in cuts:
        case = path.parent.name
        with np.load(path) as arrays:
            labels = arrays["members"].tolist()
            force = np.abs(arrays["static"]) + np.abs(arrays["spectrum"])
        members = Counter(labels)
        require(
            len(members) == 325
            and all(members[n] == (1 if n.startswith("Y") else 2) for n in sizes),
            "cut inventory",
        )
        pier = np.array([m in sizes for m in labels])
        require(
            force.shape == (475, 12)
            and np.isfinite(force).all()
            and not force[~pier].any(),
            "invalid cut",
        )
        block = force[pier].reshape(-1, 2, 6)
        ids = np.array(labels)[pier]
        widths = np.array([sizes[k] for k in ids])
        proxy = yield_screen(block, widths[:, None] / 1000)
        require(
            math.isclose(float(proxy.max()), float(expected[case]), abs_tol=1e-8),
            "steel envelope mismatch",
        )
        for i, member in enumerate(ids):
            row = peaks.setdefault(
                str(member),
                dict(
                    layout=layout,
                    member=str(member),
                    width_mm=widths[i],
                    max_steel_V_kN=-1,
                    case="",
                    end="",
                    RC_limit_separate=True,
                    **{
                        key: 0.0
                        for key in (
                            "ESM_ULS",
                            "MRSM_ULS",
                            "ESM_SLS",
                            "MRSM_SLS",
                            "ULS_GRAVITY",
                        )
                    },
                ),
            )
            j = block[i, :, 1].argmax()
            v = block[i, j, 1]
            key = "_".join(case.split("_")[:2])
            row[key] = max(row[key], v)
            if v > row["max_steel_V_kN"]:
                row.update(max_steel_V_kN=v, case=case, end=("bottom", "top")[j])
    require(len(peaks) == 225, "missing physical pier")
    for row in peaks.values():
        s = transfer(row["width_mm"], 25)
        row["conditional_phi_Vn_kN"] = s["conditional_phi_Vn_kN"]
        row["conditional_steel_V_use"] = (
            row["max_steel_V_kN"] / row["conditional_phi_Vn_kN"]
        )
        row["studs_both_faces"] = s["total_studs"]
        row["release"] = "OPEN"
        yield row


def buckling(moves=(), bridge=()):
    """Convergence at two or more truncations. Expected shear is a supplemental target. [REF docs/source/components/nbc105/p25_h6.py.md]"""
    with threadpool_limits(1):
        for w in WIDTHS:
            for t in (20, 25, 30):
                for k in (0, 0.01, 0.1, 1.0, math.inf):
                    for order in (32, 48, 64):
                        yield dict(
                            panel="regular",
                            face="both",
                            **mode(w, t, order, restraint=k),
                        )
            for k in (0.01, 0.1, 1.0):
                yield dict(
                    panel="regular",
                    face="both",
                    **mode(w, 25, 48, restraint=k, rc_factor=0.1),
                )
        if moves:
            # Opposite faces need not align. Give no credit to the opposite leaf
            # when testing either roof-face arrangement on its own.
            for y in (6, 12):
                for x, w in zip((6, 10, 16), (2000, 4000, 2000), strict=True):
                    plate = f"P25-X{y}-{x}"
                    for side in ("+Y", "-Y"):
                        points = grid.roof_grid(plate, side, moves)
                        for k in (0.01, 1.0):
                            for order in (32, 48, 64):
                                yield dict(
                                    panel=plate,
                                    face=side,
                                    **mode(
                                        w,
                                        25,
                                        order,
                                        restraint=k,
                                        stations=points,
                                        leaves=1,
                                    ),
                                )

        if bridge:
            require(len(bridge) == 2080, "bridge coordinate inventory")
            for y in (6, 12):
                for x, w in zip((6, 10, 16), (2000, 4000, 2000), strict=True):
                    tag = f"P25-X{y}-{x}"
                    pts = grid.bridge_grid(tag)
                    for face in ("+Y", "-Y"):
                        checked = sorted(
                            (float(row["u_mm"]), float(row["z_mm"]))
                            for row in bridge
                            if row["plate"] == tag and row["face"] == face
                        )
                        require(
                            len(checked) == len(pts)
                            and np.allclose(checked, sorted(pts), atol=1e-6, rtol=0),
                            "Revit grid mismatch",
                        )
                    for k in (0.01, 0.1, 1.0):
                        for order in (32, 48, 64):
                            yield dict(
                                panel=tag,
                                face="bridge",
                                **mode(w, 25, order, restraint=k, stations=pts),
                            )


def interaction(modes):
    """Elastic warning envelope only. AISC H6.6d inelastic anchor tension stays open.

    Hold the entire expected web shear target, shared by both faces. Allow
    the first-mode transverse reaction to act on a single tension shank.
    [REF docs/source/components/nbc105/p25_h6.py.md]
    """
    for mode_row in modes:
        if (
            int(mode_row["terms_z"]) != 64
            or int(mode_row["t_mm"]) != 25
            or mode_row["face"] not in ("both", "bridge")
            or mode_row["restraint"] == "fixed points"
            or mode_row["reaction_kN_per_mm"] in ("", None)
        ):
            continue
        width = int(mode_row["width_mm"])
        values = transfer(width, 25)
        tag = mode_row["panel"]
        count = (
            2 * len(grid.bridge_grid(tag))
            if mode_row["face"] == "bridge"
            else values["total_studs"]
        )
        v = values["expected_plate_kN"] / count
        vr = values["per_stud_shear_steel_kN"]
        tr = values["per_stud_tension_steel_kN"]
        rate = float(mode_row["reaction_kN_per_mm"])
        require(rate > 0 and math.isfinite(rate), "invalid stud reaction")
        remaining = tr * max(0, 1 - (v / vr) ** (5 / 3)) ** (3 / 5)
        for imperfection in (1, 2, 3):
            tension = rate * imperfection
            index = (v / vr) ** (5 / 3) + (tension / tr) ** (5 / 3)
            yield {
                "panel": tag,
                "width_mm": width,
                "face": mode_row["face"],
                "restraint": mode_row["restraint"],
                "total_studs": count,
                "first_mode_mm": imperfection,
                "shear_kN": v,
                "elastic_tension_kN": tension,
                "steel_interaction": index,
                "elastic_threshold_mm": remaining / rate,
                "steel_screen": "EXCEEDS" if index > 1 else "BELOW CEILING",
                "inelastic_tension": "OPEN",
                "group_breakout": "OPEN",
            }


def write(batch):
    """Read private, signed cuts. Save tables without physical source exports. [REF docs/source/components/nbc105/p25_h6.py.md]"""
    import json

    from components.shared.file_hashing import sha256_file

    review = batch / "review"
    out = review / "Details" / "H6"
    manifest = json.loads((review / "Snapshot.json").read_bytes())
    for file in ("Piers.csv", "Plate.csv"):
        require(sha256_file(review / file) == manifest["files"][file], "stale report")
    cases = _read(review / "Plate.csv")
    piers = _read(review / "Piers.csv")
    panels = []
    for i in range(7):
        layout = f"M{i}"
        sizes = {
            r["member"]: int(float(r["length_mm"]))
            for r in piers
            if r["layout"] == layout
        }
        require(
            len(sizes) == 225
            and all(
                list(sizes.values()).count(w) == n
                for w, n in zip(WIDTHS, (100, 50, 75), strict=True)
            ),
            "layout sizes",
        )
        expected = {
            r["case"]: r["peak_proxy_MPa"] for r in cases if r["layout"] == layout
        }
        panels.extend(
            bucket(
                layout,
                sorted(batch.glob(f"matched/{layout}_*/*/*/Plate_cuts.npz")),
                expected,
                sizes,
            )
        )
    _write(out, "Panel_actions", panels)
    _write(out, "Studs", [transfer(w, t) for w in WIDTHS for t in (20, 25, 30)])
    path = batch.parent / "Revit25" / "Roof_stud_moves.csv"
    moves = _read(path) if path.exists() else []
    if moves:
        _write(out, "Roof_stud_moves", moves)
    coords = path.with_name("Bridge_studs.csv")
    bridge = _read(coords) if coords.exists() else []
    if bridge:
        _write(out, "Bridge_studs", bridge)
    modes = list(buckling(moves, bridge))
    _write(out, "Buckling", modes)
    _write(out, "Interaction", list(interaction(modes)))
    print(out, flush=True)


if __name__ == "__main__":
    import sys

    write(Path(sys.argv[1]).resolve())
