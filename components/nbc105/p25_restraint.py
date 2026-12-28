"""Elastic screens for embedded boundary trial panels. Units N, mm, MPa.
[REF docs/source/components/nbc105/p25_restraint.py.md]
"""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.sparse.linalg import LinearOperator, eigsh
from threadpoolctl import threadpool_limits

from components.model import p25_boundary as boundary
from components.model import p25_connector_grid as studs
from components.nbc105 import p25_h6 as h
from components.nbc105.p25 import require

COLUMNS = {1250: 10, 1550: 13}
ROWS = {1180: 10, 1480: 12}
T = studs.PLATE_MM


@lru_cache(maxsize=4)
def grid(width, height) -> tuple[tuple[float, float], ...]:
    """Two faces share these local shank centre coordinates above the plate origin, mm. [REF docs/source/components/nbc105/p25_restraint.py.md]"""
    require(
        width in COLUMNS and height in ROWS, "Unknown clear panel in embedded frame"
    )
    nx, nz = COLUMNS[width], ROWS[height]
    return tuple(
        ((i + 0.5) * width / nx, (j + 0.5) * height / nz)
        for i in range(nx)
        for j in range(nz)
    )


def transformed(rc_factor):
    """Full compatibility, common midplane. Remove the steel strip from the RC integral. [REF docs/source/components/nbc105/p25_restraint.py.md]"""
    require(0 <= rc_factor <= 1, "RC factor")
    ec = 33541.02 * rc_factor
    return 1 + (h.flexure(600, ec, 0.2) - h.flexure(T, ec, 0.2)) / h.flexure(T)


def transfer(width, height):
    """H6.6d(2) upper transfer target for unknown expected RC contribution. [REF docs/source/components/nbc105/p25_restraint.py.md]"""
    sites = grid(width, height)
    d, length = studs.STEM_MM, studs.LENGTH_MM
    v, p = h.steel_limits(d)
    px, pz = width / COLUMNS[width], height / ROWS[height]
    pitch = min(px, pz)
    require(
        d <= 2.5 * T
        and length >= 8 * d
        and studs.HEAD_MM >= 1.6 * d
        and pitch >= 4 * d
        and max(px, pz) <= 32 * d,
        "stud geometry",
    )
    n = 2 * len(sites)
    vn = 0.6 * h.FY * T * width / 1000
    expected = vn * h.RY
    shear = expected / n
    margin = p * max(0, 1 - (shear / v) ** (5 / 3)) ** (3 / 5)
    return {
        "width_mm": width,
        "height_mm": height,
        "studs": n,
        "pitch_x_mm": px,
        "pitch_z_mm": pz,
        "min_setback_mm": pitch / 2,
        "head_to_flange_mm": pitch / 2 - studs.HEAD_MM / 2,
        "head_to_wall_face_mm": (600 - T) / 2 - length,
        "isolated": bool(pitch >= 3 * length),
        "Vn_kN": vn,
        "expected_plate_kN": expected,
        "expected_RC_kN": "UNKNOWN",
        "H6_6d2_target": "min(expected_plate,expected_RC)",
        "upper_target_kN": expected,
        "steel_shear_kN": v,
        "steel_tension_kN": p,
        "sum_steel_kN": n * v,
        "shear_kN": shear,
        "shear_use": shear / v,
        "one_face_use": 2 * shear / v,
        "conditional_tension_kN": margin,
        "release": "OPEN",
    }


def kink(row, bow):
    """Conditional two-strip end reaction in kN for a prescribed buckled shape. [REF docs/source/components/nbc105/p25_restraint.py.md]"""
    require(bow >= 0 and math.isfinite(bow), "local amplitude")
    a, b = row["pitch_x_mm"], row["pitch_z_mm"]
    axial = 0.6 * h.RY * h.FY * T * math.hypot(a, b) / 1000
    return 2 * axial * math.sin(math.atan(math.pi * bow / min(a, b)))


def mode(width, height, order, stations=()):
    """Rectangular simply supported plate. Enforce w=0 exactly at discrete restraints.

    The projected symmetric operator is P K^(-1/2) G K^(-1/2) P, where
    P projects onto the nullspace of the whitened point evaluation matrix.
    [REF docs/source/components/nbc105/p25_restraint.py.md]"""
    require(
        width > 0 and height > 0 and order >= 8 and len(set(stations)) == len(stations),
        "Ritz inputs",
    )
    nx = max(4, round(order * width / height))
    x, z = np.arange(1, nx + 1), np.arange(1, order + 1)
    dx, dz = h._derivative(x), h._derivative(z)
    wave = (
        (x[:, None] * math.pi / width) ** 2 + (z[None, :] * math.pi / height) ** 2
    ).ravel()
    q = 2 / math.sqrt(width * height * h.flexure(T)) / wave

    def load(w):
        return (-2 * dx @ w.reshape(nx, order) @ dz.T).ravel()

    def solve(project, q=q):
        def op(v):
            return project(q * load(q * project(v)))

        size = nx * order
        a = LinearOperator((size, size), matvec=op, dtype=float)
        vals, vecs = eigsh(
            a, k=1, which="LA", tol=1e-9, v0=np.random.default_rng(42).normal(size=size)
        )
        lam = vals[0]
        vec = vecs[:, 0]
        residual = np.linalg.norm(op(vec) / lam - vec)
        require(lam > 0 and residual < 1e-6, "elastic buckling residual")
        return 1 / lam, q * project(vec), residual

    bare, _, err = solve(lambda v: v)
    result = {
        "width_mm": width,
        "height_mm": height,
        "terms_x": nx,
        "terms_z": order,
        "bare_tau_MPa": bare / T,
        "bare_over_Vn": bare / (0.6 * h.FY * T),
        "residual": err,
    }
    if not stations:
        return result
    # Overall composite bending with and without transverse shear compliance.
    # Shear is a sensitivity for a thick panel, not calibrated sandwich theory.
    for frac in (0.25, 0.5, 1):
        ridge = transformed(frac)
        shear = (5 / 6) * (h.ES * T / 2.6 + 33541.02 * frac * (600 - T) / 2.4)
        shear_q = np.sqrt(q**2 / ridge + 4 / (width * height * shear * wave))
        composite, _, e = solve(lambda v: v, shear_q)
        result[f"overall_RC{int(100 * frac)}_over_Vn"] = result["bare_over_Vn"] * ridge
        result[f"shear_flexible_RC{int(100 * frac)}_over_Vn"] = composite / (
            0.6 * h.FY * T
        )
        result["residual"] = max(result["residual"], e)
    u, v = np.asarray(stations).T
    require(
        len(stations) < len(q)
        and np.all((0 < u) & (u < width) & (0 < v) & (v < height)),
        "restraint grid",
    )
    terms_x = np.sin(np.outer(u, x) * math.pi / width)
    terms_z = np.sin(np.outer(v, z) * math.pi / height)
    points = (terms_x[:, :, None] * terms_z[:, None, :]).reshape(len(u), -1)
    b = points * q
    factor = cho_factor(b @ b.T)

    def multipliers(vec):
        return cho_solve(factor, b @ vec, check_finite=False)

    def project(vec):
        return vec - b.T @ multipliers(vec)

    flow, w, err = solve(project)
    sx = np.sin(np.outer(np.linspace(0, math.pi, 8 * nx + 1), x))
    sz = np.sin(np.outer(z, np.linspace(0, math.pi, 8 * order + 1)))
    peak = np.max(np.abs(sx @ w.reshape(nx, order) @ sz))
    point_error = np.max(np.abs(points @ w)) / peak
    require(point_error < 1e-8, "restraint residual")
    per_mm = flow * np.max(np.abs(multipliers(q * load(w)))) / peak / 1000
    target = 0.6 * h.FY * h.RY * T
    result.update(
        fixed_tau_MPa=flow / T,
        fixed_over_Vn=flow / (0.6 * h.FY * T),
        reaction_kN_per_mm=per_mm * target / (flow - target) if flow > target else None,
        point_error=point_error,
        residual=max(err, result["residual"]),
    )
    return result


def tension(row, mode_row):
    """One tensile shank per point. Compare alternate hypotheses independently. [REF docs/source/components/nbc105/p25_restraint.py.md]"""
    v, t = row["steel_shear_kN"], row["steel_tension_kN"]
    coef = mode_row["reaction_kN_per_mm"]
    for bow in (0.5, 1, 2, 3, 5):
        for assumption, force in (
            ("elastic first mode", coef * bow if coef is not None else None),
            ("prescribed diagonal kink", kink(row, bow)),
        ):
            interaction = (
                None
                if force is None
                else (row["shear_kN"] / v) ** (5 / 3) + (force / t) ** (5 / 3)
            )
            yield {
                "width_mm": row["width_mm"],
                "height_mm": row["height_mm"],
                "assumption": assumption,
                "bow_mm": bow,
                "tension_kN": force,
                "steel_interaction": interaction,
                "conditional_steel": "WITHIN"
                if interaction is not None and interaction <= 1
                else "FLAG",
                "group_breakout": "OPEN",
                "inelastic_tension": "OPEN",
                "release": "OPEN",
            }


def alternative_grids():
    """Compare shank demands only. No change to grid(), the mass or the geometry.

    An unqualified rigid load distributor would be needed to allocate one
    station force among four shanks. The head coordinates alone cannot do so.
    [REF docs/source/components/nbc105/p25_restraint.py.md]"""
    from collections import Counter

    counts = Counter((p["width"], p["height"]) for p in boundary.panels())
    for (w, z), count in sorted(counts.items()):
        a = transfer(w, z)
        for name in ("reference", "denser_short_tiers", "rigid_square_trial"):
            square = name == "rigid_square_trial"
            dense = name == "denser_short_tiers" and z == 1180
            group = 4 if square else 1
            side = 78 if square else 0
            if square:
                nx, nz = {1250: 6, 1550: 7}[w], 6
            elif dense:
                nx, nz = {1250: 12, 1550: 15}[w], 11
            else:
                nx, nz = COLUMNS[w], ROWS[z]
            if dense:
                ex = ez = 59
                dx, dz = (w - 2 * ex) / (nx - 1), (z - 2 * ez) / (nz - 1)
            else:
                dx, dz = w / nx, z / nz
                ex, ez = dx / 2, dz / 2
            edge = min(ex, ez) - side / 2
            pitches = [dx - side, dz - side] + ([side] if square else [])
            require(
                edge >= 59
                and min(pitches) >= 4 * studs.STEM_MM
                and max(pitches) <= 32 * studs.STEM_MM,
                "sensitivity spacing",
            )
            # For non-centred cells the outside tributary width can exceed pitch.
            tx, tz = max(dx, ex + dx / 2), max(dz, ez + dz / 2)
            v = a["expected_plate_kN"] * tx * tz / (w * z * group)
            u = v / a["steel_shear_kN"]
            t = a["steel_tension_kN"]
            station = kink({"pitch_x_mm": dx, "pitch_z_mm": dz}, 2)
            # Keep the shorter pitch for the assumed interior buckle half-wave.
            station *= math.hypot(tx, tz) / math.hypot(dx, dz)

            def interaction(shear, fraction, ratio=station / t):
                return shear ** (5 / 3) + (ratio * fraction) ** (5 / 3)

            limit = t * max(0, 1 - u ** (5 / 3)) ** (3 / 5) / station
            yield {
                "trial": name,
                "width_mm": w,
                "height_mm": z,
                "panels": count,
                "shanks": 2 * group * nx * nz,
                "stations_x": nx,
                "stations_z": nz,
                "shanks_per_station_face": group,
                "square_side_mm": side,
                "pitch_x_mm": dx,
                "pitch_z_mm": dz,
                "min_pitch_mm": min(pitches),
                "min_edge_mm": edge,
                "peak_tributary_mm2": tx * tz,
                "one_face_shear_kN": v,
                "one_face_shear_use": u,
                "station_2mm_kN": station,
                "both_faces_2mm": interaction(u / 2, 1 / group),
                "one_face_2mm": interaction(u, 1 / group),
                "one_face_2mm_at_30pct": interaction(u, 0.30) if square else None,
                "one_face_2mm_no_sharing": interaction(u, 1),
                "one_face_max_tension_fraction": limit,
                "load_distribution": "UNVERIFIED" if square else "SINGLE",
                "group_breakout": "OPEN",
                "inelastic_tension": "OPEN",
                "release": "OPEN",
            }


def anchor_limits():
    """AISC 360-22 I8.3c(a) paired bars per action and per stud, assumed developed.

    Independent steel for each action. This is a nominal force sensitivity,
    without a developed bar path or any claim of breakout suppression.
    [REF docs/source/components/nbc105/p25_restraint.py.md]"""
    fu_as = h.FU * math.pi * studs.STEM_MM**2 / 4000
    v, t = h.steel_limits(studs.STEM_MM)
    for row in alternative_grids():
        for d in (10, 12, 16):
            # 500 MPa is a project bar hypothesis, never an AISC default.
            area = 2 * math.pi * d**2 / 4
            nominal = min(fu_as, area * 500 / 1000)
            shear, tension = v * nominal / fu_as, t * nominal / fu_as
            u = row["one_face_shear_kN"] / shear
            ratio = row["station_2mm_kN"] / (row["shanks_per_station_face"] * tension)
            yield {
                "trial": row["trial"],
                "width_mm": row["width_mm"],
                "height_mm": row["height_mm"],
                "pair_d_mm": d,
                "separate_area_each_action_mm2": area,
                "FuAs_kN": fu_as,
                "nominal_cap_kN": nominal,
                "shear_kN": shear,
                "tension_kN": tension,
                "both_faces_2mm": (u / 2) ** (5 / 3) + ratio ** (5 / 3),
                "one_face_2mm": u ** (5 / 3) + ratio ** (5 / 3),
                "developed": "UNVERIFIED",
                "release": "OPEN",
            }


def write(out: Path):
    """No building results are reused or changed. Expand only the inventory by panel. [REF docs/source/components/nbc105/p25_restraint.py.md]"""
    from collections import Counter

    panels = boundary.panels()
    counts = Counter((p["width"], p["height"]) for p in panels)
    require(
        len({p["tag"] for p in panels}) == len(panels) == 850 and len(counts) == 4,
        "boundary panel inventory",
    )
    connectors, modes, tensions = [], [], []
    with threadpool_limits(limits=1):
        for (width, height), n in sorted(counts.items()):
            c = transfer(width, height)
            c["panels_per_tower"] = n
            connectors.append(c)
            sites = grid(width, height)
            prev = None
            for order in (30, 48, 66, 88):
                m = mode(width, height, order, sites)
                m["fixed_change_percent"] = (
                    None if prev is None else 100 * (m["fixed_over_Vn"] / prev - 1)
                )
                m["release"] = "OPEN"
                modes.append(m)
                prev = m["fixed_over_Vn"]
            tensions.extend(tension(c, modes[-1]))
    inventory = []
    for p in panels:
        w, z = p["width"], p["height"]
        x0, y0, z0 = p["origin"]
        inventory.append(
            {
                "tag": p["tag"],
                "axis": p["axis"],
                "level": p["level"],
                "x0_mm": x0,
                "y0_mm": y0,
                "z0_mm": z0,
                "width_mm": w,
                "height_mm": z,
                "studs": 2 * len(grid(w, z)),
                "release": "OPEN",
            }
        )
    for name, rows in (
        ("Panels", inventory),
        ("Buckling", modes),
        ("Connectors", connectors),
        ("Tension", tensions),
        ("Grid_sensitivity", list(alternative_grids())),
        ("Anchor_limits", list(anchor_limits())),
    ):
        h._write(out, name, rows)
