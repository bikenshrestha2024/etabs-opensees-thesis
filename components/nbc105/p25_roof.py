"""P25 roof anchorage alternative. Static post-processing only, mm and MPa.

[REF docs/source/components/nbc105/p25_roof.py.md]
[REF NBC 105:2025 Annex A §§4.3, 4.4.3, 5.3, 5.5 and 5.6, printed pp. 67–80]
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd

ANGLE = 7.75
RAD = math.radians(ANGLE)
ANCHOR = 1750
HOOP = 16
WIDTH = 2 * HOOP + 32 + 64
HEIGHT = 2 * HOOP + 32 + 7 * 64
# End both D32 bars sooner than the longer, outer D36 bars.
# Diameter, vertical offset from centre, extension past each opening edge.
TRIM = ((36, 676, 1320), (32, 606, 1160))
SHIFT_TRIM = ((28, 676, 1020), (28, 620, 1020))
SHIFT_ANGLE = 8.9
OPENINGS = {
    f"X{y}_Z93.5_gap{x}-{x + 2}": (1000 * y, 1000 * x) for x in (8, 14) for y in (6, 12)
}


def paths(wall_y, left_x):
    """Return absolute 3D bar axes for one opening. No hoops or unmodelled hooks.

    Input is wall centreline Y and left jamb X in millimetres. The half-seat
    on the centre pier has two 400 mm zones instead of one. Jamb and boundary
    bars represent the occupied height, excluding continuation beyond the storey.
    [REF docs/source/components/nbc105/p25_roof.py.md]
    """
    if (wall_y, left_x) not in OPENINGS.values():
        raise ValueError("Expected a retained P25 roof opening in mm")
    return _paths(wall_y, left_x, shifted=False)


def shifted_paths(wall_y, left_x):
    """Alternative 2.5/3/2.5 m piers, same opening width. Unsolved geometry. [REF docs/source/components/nbc105/p25_roof.py.md]"""
    if wall_y not in (6000, 12000) or left_x not in (8500, 13500):
        raise ValueError("Expected a shifted opening in mm")
    return _paths(wall_y, left_x, shifted=True)


def bridge_paths(wall_y, left_x, *, shifted=False):
    """Two-leaf concept for Fig. 5-1. The plate remains continuous in the piers.

    Opposite inclinations use different Y lanes on both sides of the plate.
    Transverse links spanning these lanes can only be considered within the
    opening. No through-plate holes, hooks or link continuity are inferred.
    [REF docs/source/components/nbc105/p25_roof.py.md]
    """
    if shifted:
        if wall_y not in (6000, 12000) or left_x not in (8500, 13500):
            raise ValueError("Expected a shifted opening in mm")
    elif (wall_y, left_x) not in OPENINGS.values():
        raise ValueError("Expected a retained P25 roof opening in mm")
    return _paths(wall_y, left_x, shifted=shifted, bridge=True)


def _paths(wall_y, left_x, *, shifted, bridge=False):
    rad = math.radians(SHIFT_ANGLE) if shifted else RAD
    anchor, db, deep, pitch = (1100, 20, 12, 41) if shifted else (ANCHOR, 32, 8, 64)
    columns = (65, 110, 155) if shifted else (75, 139)
    if bridge:
        columns = (60.5, -105.5, 150.5) if shifted else (86, -150)
    trim_offsets = (54, 110, 166) if shifted else (71, 143)
    rows = []

    def add(kind, diameter, a, b):
        rows.append(
            {
                "id": ("BRIDGE_" if bridge else "")
                + f"X{wall_y}_gap{left_x}_{kind}_{len(rows):03d}",
                "kind": kind,
                "diameter": diameter,
                "a": a,
                "b": b,
            }
        )

    for sign in (-1, 1):
        for offset in columns:
            for i in range(deep):
                run = 1000 + anchor * math.cos(rad)
                z = 94250 + (i - (deep - 1) / 2) * pitch / math.cos(rad)
                rise = sign * run * math.tan(rad)
                y = wall_y + sign * offset
                add(
                    "diagonal",
                    db,
                    (left_x + 1000 - run, y, z - rise),
                    (left_x + 1000 + run, y, z + rise),
                )
        for d, dz, reach in SHIFT_TRIM if shifted else TRIM:
            for dy in trim_offsets:
                y = wall_y + sign * dy
                for z in (94250 - dz, 94250 + dz):
                    add(
                        "trim", d, (left_x - reach, y, z), (left_x + 2000 + reach, y, z)
                    )
        for way, edge in [(-1, left_x), (1, left_x + 2000)]:
            if bridge and not shifted:
                # One vertical layer on each face. Distinct extra jamb steel,
                # plus three D28 in each 400 mm boundary strip on each face.
                y = wall_y + sign * 226
                for dx in (134, 254, 374, 434, 494, 554):
                    x = edge + way * dx
                    add("jamb", 28, (x, y, 91200), (x, y, 94940))
                distances = [74, 194, 314]
                if edge in (10000, 14000):
                    distances.extend([614, 674, 734])
                for dx in distances:
                    x = edge + way * dx
                    add("boundary", 28, (x, y, 91200), (x, y, 94940))
                continue
            for x in (136, 260, 384, 512 if shifted else 448):
                xy = (edge + way * x, wall_y + sign * 224)
                add("jamb", 32, (*xy, 91200), (*xy, 94940))
            distances = [74, 198, 322]
            if shifted:
                distances.append(448)
                if edge in (10500, 13500):
                    distances.append(574)
            if edge in (10000, 14000):
                distances.extend([510, 638, 766])
            for x in distances:
                xy = (edge + way * x, wall_y + sign * 226)
                add("boundary", 28, (*xy, 91200), (*xy, 94940))
    return rows


def clearance(rows):
    """Minimum capsule clearance for all finite straight segments, in mm. [REF docs/source/components/nbc105/p25_roof.py.md]"""
    import numpy as np

    axes = np.array([[r["a"], r["b"]] for r in rows], dtype=float)
    d = np.array([r["diameter"] for r in rows], dtype=float)
    if (
        len(rows) < 2
        or len({r["id"] for r in rows}) != len(rows)
        or not np.isfinite(axes).all()
        or not np.isfinite(d).all()
        or np.any(d <= 0)
    ):
        raise ValueError("Expected unique finite bar paths")
    i, j = np.triu_indices(len(rows), 1)
    start, finish = axes[:, 0], axes[:, 1]
    a, b, w = (finish - start)[i], (finish - start)[j], start[i] - start[j]

    def dot(x, y):
        return np.einsum("ij,ij->i", x, y)

    aa, ab, bb, aw, bw = dot(a, a), dot(a, b), dot(b, b), dot(a, w), dot(b, w)
    if np.any(aa * bb <= 0):
        raise ValueError("Zero length bar")

    def dist(s, t):
        vec = w + np.clip(s, 0, 1)[:, None] * a - np.clip(t, 0, 1)[:, None] * b
        return np.sqrt(dot(vec, vec))

    # Closest point on an interior common perpendicular or one of four edges.
    det = aa * bb - ab**2
    den = np.where(det > 1e-12 * aa * bb, det, 1.0)
    gap = (
        np.minimum.reduce(
            [
                dist((ab * bw - bb * aw) / den, (aa * bw - ab * aw) / den),
                dist(0 * aw, bw / bb),
                dist(0 * aw + 1, (bw + ab) / bb),
                dist(-aw / aa, 0 * bw),
                dist((ab - aw) / aa, 0 * bw + 1),
            ]
        )
        - (d[i] + d[j]) / 2
    )
    return float(gap.min())


def dimensions():
    """Check the two finite trim lengths and each inclined envelope separately.

    [REF NBC 105:2025 Annex A Eq. 4.3.3, p. 68, Table 4.3, p. 74, and §§5.5–5.6, pp. 78–80]
    The linkage envelope is perpendicular to the bars. Trim separation is
    measured normal to the incline. It accounts for rounded bar ends.
    """
    sin, cos = math.sin(RAD), math.cos(RAD)
    ash = rc.link_area(50, 256, (WIDTH + 80) * (HEIGHT + 80), WIDTH * HEIGHT, 45, 500)
    # D16 ties enclose rows 1–4, 3–6 and 5–8 (4 rows × 64 mm).
    # A per-link area screen does not prove nested hooks or corner radii.
    trim = min(
        dz * cos - (1000 + reach) * sin - HEIGHT / 2 - d / 2 - d
        for d, dz, reach in TRIM
    )
    return {
        "area_mm2": 16 * rc.bar_area(32),
        "angle_deg": ANGLE,
        "anchor_extra_mm": ANCHOR - rd.diagonal_anchorage_mm(45, 32),
        "seat_mm": 2000 - 40 - HOOP - ANCHOR * cos - HEIGHT * sin / 2,
        "roof_mm": 750 - 1000 * math.tan(RAD) - ANCHOR * sin - HEIGHT / (2 * cos) - 40,
        "side_mm": min(75 - 32 - 12.5, 224 - 16 - 139 - 32) - 25,
        "trim_mm": trim,
        "trim_extra_mm": min(
            reach - rd.diagonal_anchorage_mm(45, d) / 1.5 for d, _, reach in TRIM
        ),
        "trim_area_mm2": 4 * sum(rc.bar_area(d) for d, _, _ in TRIM),
        "jamb_area_mm2": 8 * rc.bar_area(32),
        "net_boundary_pct": (6 * rc.bar_area(28) + 6 * rc.bar_area(32))
        * 100
        / (575 * 400),
        "hoop_use": ash / rc.bar_area(HOOP),
    }


def shifted_dimensions():
    """1500 mm half-seat, 36 D20. No reuse of retained demand as design approval.

    [REF IS 456:2000 §26.3.2(a,c) pp.45–46 supplement for aligned layers,
    nominal aggregate at most 20 mm. NBC 105 Annex A §§4.3, 5.5, 5.6.]
    """
    rad = math.radians(SHIFT_ANGLE)
    sin, cos = math.sin(rad), math.cos(rad)
    width, high = 134, 495
    ash = rc.link_area(30, 208, (width + 80) * (high + 80), width * high, 45, 500)
    return {
        "area_mm2": 36 * rc.bar_area(20),
        "angle_deg": SHIFT_ANGLE,
        "anchor_extra_mm": 1100 - rd.diagonal_anchorage_mm(45, 20),
        "seat_mm": 1500 - 40 - 16 - 1100 * cos - high * sin / 2,
        "roof_mm": 750 - 1000 * math.tan(rad) - 1100 * sin - high / (2 * cos) - 40,
        "side_mm": min(
            65 - 22 - 12.5, 224 - 16 - 155 - 22, 54 - 14 - 12.5, 224 - 16 - 166 - 14
        )
        - 25,
        "trim_mm": min(
            dz * cos - (1000 + reach) * sin - high / 2 - d / 2 - d
            for d, dz, reach in SHIFT_TRIM
        ),
        "trim_extra_mm": 1020 - rd.diagonal_anchorage_mm(45, 28) / 1.5,
        "trim_area_mm2": 12 * rc.bar_area(28),
        "jamb_area_mm2": 8 * rc.bar_area(32),
        "hoop_use": ash / rc.bar_area(12),
    }


def bridge_dimensions(*, shifted=False):
    """Width projected to outside of hoops, as drawn in Annex A Fig. 5-1.

    The previous 128/134 mm one-leaf envelopes are narrower than b_w/2.
    A 300 mm hoop is also the maximum single leg in §4.3. This is only an
    arithmetic width screen since crossed links and end zones remain open.
    [REF docs/source/components/nbc105/p25_roof.py.md]
    """
    axes = bridge_paths(6000, 8500 if shifted else 8000, shifted=shifted)
    bars = [
        bar for bar in axes if bar["kind"] == "diagonal" and bar["a"][2] < bar["b"][2]
    ]
    y = [bar["a"][1] - 6000 for bar in bars]
    hoop, height, spacing = (12, 495, 30) if shifted else (16, 512, 50)
    outer = bars[0]["diameter"] / 2 + hoop
    width = max(y) - min(y) + 2 * outer
    ah = rc.link_area(
        spacing,
        max(width, 208 if shifted else 256),
        (width + 80) * (height + 80),
        width * height,
        45,
        500,
    )
    return dict(
        shifted_dimensions() if shifted else dimensions(),
        width_mm=width,
        group_offset_mm=sum(y) / len(y),
        jamb_area_mm2=8 * rc.bar_area(32) if shifted else 12 * rc.bar_area(28),
        net_boundary_pct=None if shifted else 100 * 12 * rc.bar_area(28) / (575 * 400),
        side_mm=min(
            min(abs(v) for v in y) - outer - 12.5,
            (208 if shifted else 212) - max(abs(v) for v in y) - outer,
        )
        - 25,
        hoop_use=ah / rc.bar_area(hoop),
    )


def link_windows():
    """Blocked straight cross-leg intervals in the two-leaf D32 trial.

    Row 1 needs an upper cross leg between rows 1/2 through 4/5. A
    300 mm link cannot reach the next gap (4 pitches + 2 bar radii
    + 2 link diameters already exceed 300 for D8). At least one
    opposite inclined bar lane passes through the width of every such leg.
    [REF docs/source/components/nbc105/p25_roof.py.md, geometric derivation]
    """
    s, c = math.sin(2 * RAD), math.cos(2 * RAD)
    result = []
    for d in (8, 10, 12, 14, 16):
        radius = (32 + d) / 2
        windows = []
        for i in range(4):
            lower = (i - 3.5) * 64
            upper = lower + 64
            windows.append(
                (
                    (upper - radius - (lower + radius) * c) / s,
                    (upper + radius - (upper - radius) * c) / s,
                )
            )
        start = max(lo for lo, _ in windows)
        stop = min(hi for _, hi in windows)
        height = 7 * 64 + 32 + 2 * d
        per_mm = rc.link_area(1, 300, 380 * (height + 80), 300 * height, 45, 500)
        pitch = min(380 / 4, 100, rc.bar_area(d) / per_mm)
        result.append(
            {
                "link_mm": d,
                "start_mm": start,
                "stop_mm": stop,
                "blocked_mm": stop - start,
                "pitch_limit_mm": pitch,
                "screen": "BLOCKED" if stop - start > pitch else "REVIEW",
            }
        )
    return result


def read(path):
    """Rows of one CSV file. [REF docs/source/components/nbc105/p25_roof.py.md]"""
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    """Save rows as one CSV file. [REF docs/source/components/nbc105/p25_roof.py.md]"""
    with path.open("w", encoding="utf-8", newline="") as f:
        out = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def replay(batch):
    """Recover both ends from all 49 signed cases per layout. No solver or model writes. [REF docs/source/components/nbc105/p25_roof.py.md]"""
    import json

    import numpy as np

    from components.nbc105.r90_beam_review import verified_cases
    from components.shared.file_hashing import sha256_file
    from components.ui.opensees_studio_case import load_case

    snap = json.loads((batch / "review" / "Snapshot.json").read_bytes())
    for file in (
        "Diagonal_trial.csv",
        "Detail_Roof_split.csv",
        "Proposed_boundary.csv",
    ):
        if sha256_file(batch / "review" / file) != snap["files"][file]:
            raise ValueError("Changed P25 review " + file)
    for name in (f"M{k}" for k in range(7)):
        case = load_case(batch.parents[2] / name)
        model = snap["study"][name]
        if model["model"] != case.model_sha256 or model["spec"] != sha256_file(
            batch / name / "Plate.json"
        ):
            raise ValueError("Stale plated source")
        a = rd.Actions(verified_cases(case, batch, {"Response": []}, plate=True))
        for at, section in enumerate(a.walls):
            key = section["member"]
            if key not in OPENINGS:
                continue
            if (
                section["kind"] != "COUPLING_BEAM"
                or section["material"] != "M45"
                or section["cut"] != "LEFT"
                or not np.allclose(
                    [
                        float(section[k])
                        for k in ("z_low_m", "z_high_m", "length_m", "thickness_m")
                    ],
                    [93.5, 95.0, 2.0, 0.6],
                    rtol=0,
                    atol=1e-9,
                )
            ):
                raise ValueError("Unexpected roof section")
            forces = np.abs(a.wall_g[:, at]) + np.abs(a.wall_e[:, at])
            for pair, ends in zip(a.names, forces, strict=True):
                for end, vector in zip(("LEFT", "RIGHT"), ends, strict=True):
                    yield {
                        "layout": name,
                        "member": key,
                        "end": end,
                        "pair": pair,
                        "N_kN": vector[0],
                        "V_kN": vector[1],
                        "M_kNm": vector[4],
                    }


def check_cases(forces):
    """Require every paired combination exactly once per opening and end. [REF docs/source/components/nbc105/p25_roof.py.md]"""
    expected = {"ULS_GRAVITY"} | {
        f"{m}_{load}_{axis}_PM_PARALLEL_{axis}E{sign}"
        for m in ("ESM", "MRSM")
        for load in ("SLS_E", "ULS_E", "ULS_STABILITY")
        for axis in "XY"
        for sign in ("plus", "minus")
    }
    grouped = {
        (f"M{i}", k, e): {}
        for i in range(7)
        for k in OPENINGS
        for e in ("LEFT", "RIGHT")
    }
    for r in forces:
        key = r["layout"], r["member"], r["end"]
        case = r["pair"]
        if key not in grouped or case not in expected or case in grouped[key]:
            raise ValueError("Unexpected or duplicate roof end pair")
        axial, shear, moment = (float(r[k]) for k in ("N_kN", "V_kN", "M_kNm"))
        if not all(math.isfinite(v) and v >= 0 for v in (axial, shear, moment)):
            raise ValueError("Expected finite absolute component envelope")
        grouped[key][case] = (axial, max(shear, 2 * moment / 2.0))
    if any(set(g) != expected for g in grouped.values()):
        raise ValueError("Incomplete roof demands")
    return grouped


def end_rows(review: Path, forces=None):
    """One row per end, regrouped from 25 matched pairs and reconciled to prior maxima. [REF docs/source/components/nbc105/p25_roof.py.md]"""
    import numpy as np

    if forces is None:
        forces = read(review / "Details" / "Roof" / "Forces.csv")
    grouped = check_cases(forces)
    old = [r for r in read(review / "Diagonal_trial.csv") if r["roof"] == "True"]
    previous = {(r["layout"], r["member"]): r for r in old}
    if len(old) != 28 or set(previous) != {key[:2] for key in grouped}:
        raise ValueError("Unexpected archived roof schedule")
    boundary = [
        r
        for r in read(review / "Proposed_boundary.csv")
        if r["pier"].startswith("X") and "_Z91.2-93.5_" in r["pier"]
    ]
    expected = {
        (f"M{i}", f"X{y}_Z91.2-93.5_X{x}")
        for i in range(7)
        for y in (6, 12)
        for x in ("6-8", "10-14", "16-18")
    }
    if (
        len(boundary) != len(expected)
        or {(r["layout"], r["pier"]) for r in boundary} != expected
        or any(
            r["bars"] != ("36D16" if r["pier"].endswith("X10-14") else "18D16")
            for r in boundary
        )
    ):
        raise ValueError("Recheck roof boundary bar substitution")
    spec = bridge_dimensions()
    base = {}
    results = []
    for (layout, member, end), pairs in grouped.items():
        row = previous[layout, member]
        if (
            int(row["pairs"]) != 25
            or int(row["count"]) != 24
            or float(row["db_mm"]) != 25
            or float(row["angle"]) != 8.25
            or not 0 < float(row["trim_need_mm2"]) <= spec["trim_area_mm2"]
            or not 0 < float(row["jamb_need_mm2"]) <= spec["jamb_area_mm2"]
        ):
            raise ValueError("Changed roof bars or opening area requirement")
        n, v = np.asarray(list(pairs.values())).T

        def uses(angle, area, n=n, v=v):
            return rc.diagonal_steel_mm2(v, n, fy=500, angle_deg=angle) / area

        reference = uses(8.25, 24 * rc.bar_area(25))
        base[layout, member] = max(
            base.get((layout, member), 0.0), float(reference.max())
        )
        new = uses(ANGLE, spec["area_mm2"])
        values = {case: float(value) for case, value in zip(pairs, new, strict=True)}
        result = {
            "layout": layout,
            "member": member,
            "end": end,
            "pairs": len(pairs),
            "case": max(values, key=values.get),
            "use": max(values.values()),
            "baseline_use": float(reference.max()),
            "over": sum(v > 1.0 for v in values.values()),
        }
        for key in ("ULS_GRAVITY", "ESM_ULS", "MRSM_ULS", "ESM_SLS", "MRSM_SLS"):
            result[key] = max(v for c, v in values.items() if c.startswith(key))
        results.append(result)
    if any(
        not math.isclose(use, float(previous[k]["use"]), abs_tol=1e-9)
        for k, use in base.items()
    ):
        raise ValueError("Replayed demands differ from P25 diagonal envelope")
    return results


def axis_rows(shifted=False, *, bridge=False):
    """Coordinates are layout-invariant. One file per geometry avoids coincident objects. [REF docs/source/components/nbc105/p25_roof.py.md]"""
    rows = []
    for y, x in OPENINGS.values():
        if shifted:
            x += 500 if x == 8000 else -500
        bars = (
            bridge_paths(y, x, shifted=shifted)
            if bridge
            else (shifted_paths(y, x) if shifted else paths(y, x))
        )
        for bar in bars:
            rows.append(
                dict(
                    geometry=("UNSOLVED SHIFT" if shifted else "P25 ROOF")
                    + (
                        " TWO LEAVES - LINK REVIEW"
                        if bridge
                        else " ONE LEAF - WIDTH SHORT"
                    ),
                    bar=bar["id"],
                    family=bar["kind"],
                    diameter_mm=bar["diameter"],
                    **{
                        f"{axis}{i}_mm": v
                        for i, k in enumerate(("a", "b"), 1)
                        for axis, v in zip("xyz", bar[k], strict=True)
                    },
                )
            )
    return rows


def geometry_rows():
    """Fit of each detailing option in the wall, in mm. [REF docs/source/components/nbc105/p25_roof.py.md]"""
    rows = []
    for shift, bridge in ((False, True), (False, False), (True, True), (True, False)):
        bars = []
        for y, x in OPENINGS.values():
            if shift:
                x += 500 if x == 8000 else -500
            bars.extend(
                bridge_paths(y, x, shifted=shift)
                if bridge
                else (shifted_paths(y, x) if shift else paths(y, x))
            )
        spec = (
            bridge_dimensions(shifted=shift)
            if bridge
            else dict(
                shifted_dimensions() if shift else dimensions(),
                width_mm=134 if shift else WIDTH,
                group_offset_mm=110 if shift else 107,
            )
        )
        rows.append(
            dict(
                geometry="UNSOLVED SHIFT" if shift else "P25 ROOF",
                leaves=2 if bridge else 1,
                fig_5_1=(
                    "WIDTH ONLY - TIES OPEN"
                    if shift
                    else "WIDTH ONLY - RECTANGULAR LINKS BLOCKED"
                )
                if spec["width_mm"] >= 300
                else "WIDTH SHORT",
                paths=len(bars),
                minimum_bar_gap_mm=clearance(bars),
                **spec,
            )
        )
    return rows


def html(rows, dimensions_row):
    """Standalone dashboard with the same path geometry used by the IFC coordination check. [REF docs/source/components/nbc105/p25_roof.py.md]"""
    lines = []
    for bar in bridge_paths(6000, 8000):
        x, y, z = bar["a"]
        xx, _yy, zz = bar["b"]
        if y < 6000 and bar["kind"] != "diagonal":
            continue
        shade = (
            ("#146881" if zz > z else "#bd5b17")
            if bar["kind"] == "diagonal"
            else "#526676"
        )
        lines.append(
            f'<line x1="{x - 6000:.2f}" x2="{xx - 6000:.2f}" y1="{95000 - z:.2f}" '
            f'y2="{95000 - zz:.2f}" stroke="{shade}" stroke-width="{bar["diameter"]}">'
            f"<title>{bar['id']}</title></line>"
        )
    table = []
    for name in sorted({r["layout"] for r in rows}):
        group = [r for r in rows if r["layout"] == name]
        values = "".join(
            f"<td>{max(r[k] for r in group):.4f}</td>"
            for k in ("ULS_GRAVITY", "ESM_ULS", "MRSM_ULS", "ESM_SLS", "MRSM_SLS")
        )
        table.append(
            f"<tr><th>{name}</th>{values}<td>{sum(r['over'] for r in group)}</td></tr>"
        )
    d = dimensions_row
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>P25 · Roof anchorage</title>
<style>
body {{font:16px/1.55 system-ui,sans-serif;color:#12324a;max-width:980px;margin:2rem auto;padding:0 1rem}}
h1,h2 {{line-height:1.18}} svg {{width:100%;max-height:340px}}
aside {{padding:1rem;background:#fff1d9;border-left:4px solid #bc5916}} a{{color:#005d79}}
td,th {{padding:.5rem;text-align:right;border-bottom:1px solid #d3dee6}} th:first-child{{text-align:left}}
table {{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}} thead{{background:#eaf3f5}}
</style><body><a href="../../P25.html">P25 dashboard</a> &nbsp; / &nbsp; Roof study
<h1>Roof anchorage · M0–M6</h1>
<p>28 coupling beams · 56 ends · 1,400 paired force checks · M45 / Fe500 · 25 mm central plate in a 600 mm wall</p>
<aside><b>56 ends still require detailing review.</b> Straight development and diagonal demand checked on the retained geometry.
The single-leaf 128 mm cage falls short of the 300 mm width in NBC Annex A Fig. 5-1.
The two-leaf alternative reaches 300 mm between outside hoop faces with zero width reserve.
<b>Full-width rectangular links clash.</b> A 95.79 mm blocked band exceeds the calculated 89.05 mm maximum pitch for D16 links.
<a href="Link_windows.csv">See the five link sizes tested.</a> <a href="Hoop_sweep.csv">Review D16 angles and row pitches.</a> The best crossing clearance bound stays below 1 mm.
An alternative confinement scheme, plate transition, slab and wall bars, stud positions, eccentricity and capacity design need engineering review.</aside>
<h2>How the bars reach the piers</h2>
<p>Each diagonal uses 16 D32 bars at 7.75°. The rising group splits into eight bars at +86 mm and eight at −150 mm from the wall centre. The falling group mirrors these lanes.
Grey bars show jamb, boundary and opening trim. The D36 outer trim ends 1,320 mm into each seat.
The inner D32 row ends at 1,160 mm, before the diagonal reaches the roof edge.</p>
<svg viewBox="0 -20 6000 2000" role="img" aria-label="Elevation of the roof header at Y 6 m spanning X 8 to 10 m">
<path fill="#edf3f5" d="M0 0H6000V1950H4000V1500H2000V1950H0Z"/>
<path stroke="#607489" fill="none" stroke-width="8" stroke-dasharray="45 30" d="M2000 0V1500H4000V0"/>
{"".join(lines)}
<text x="3000" y="1830" text-anchor="middle" fill="#12324a" font-size="135">2,000 mm opening</text></svg>
<p>True-scale elevation near the roof, cropped below the lintel. The central plate stops at each jamb.
The {d["paths"]} straight axes have {d["minimum_bar_gap_mm"]:.1f} mm minimum nominal clearance.
Hoop centrelines, studs and slab steel are omitted from this view.</p>
<p>1,750 mm provided along each diagonal beyond the support face. The nominal reserves are
{d["anchor_extra_mm"]:.0f} mm for development, {d["seat_mm"]:.1f} mm in the shared seat,
{d["roof_mm"]:.1f} mm at the roof, {d["side_mm"]:.1f} mm on the tighter side after the two 25 mm allowances
and {d["trim_mm"]:.1f} mm at the trim after one clear diameter. These margins exclude construction tolerances.</p>
<h2>Peak diagonal demand divided by provided area</h2>
<div style="overflow:auto"><table><thead><tr><th>Layout</th><th>Gravity</th><th>ESM ULS</th><th>MRSM ULS</th>
<th>ESM SLS</th><th>MRSM SLS</th><th>Over 1</th></tr></thead><tbody>{"".join(table)}</tbody></table></div>
<p>ULS ESM is a comparison. MRSM governs ULS. SLS ratios are diagnostic.
The shifted openings have separate unsolved geometry and no results in this table.</p>
<p><a href="Ends.csv">56 ends</a> · <a href="Forces.csv">Action pairs</a> ·
<a href="Bridge_axes.csv">Two-leaf axes</a> · <a href="Dimensions.csv">All geometry trials</a> ·
<a href="Shifted_bridge_axes.csv">Shifted two-leaf concept</a></p>
<p>Single-leaf comparisons with inadequate width &nbsp; <a href="Axes.csv">Original openings</a> ·
<a href="Shifted_axes.csv">Shifted openings</a></p>
<p><a href="https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/main/docs/source/components/nbc105/p25_roof.py.md">
Assumptions, limitations and code references</a></p></body></html>"""


def sweep(forces):
    """Necessary geometry conditions with original D16 width, D32 bars and trim.

    For each inclination use the most demanding of 1,400 end-pair actions.
    Allow free placement within each of four row gaps. Cross-leg obstruction
    is a lower bound. An unblocked interval alone cannot qualify a cage.
    [REF docs/source/components/nbc105/p25_roof.py.md]
    """
    import numpy as np

    n, v = np.array([f for end in check_cases(forces).values() for f in end.values()]).T
    for angle in (i / 40 for i in range(260, 381)):
        rad = math.radians(angle)
        sin, cos = math.sin(rad), math.cos(rad)
        s, c = math.sin(2 * rad), math.cos(2 * rad)
        use = float(max(rc.diagonal_steel_mm2(v, n, fy=500, angle_deg=angle))) / (
            16 * rc.bar_area(32)
        )
        for spacing in (i / 2 for i in range(128, 161)):
            h = 7 * spacing + 64
            trim = min(
                dz * cos - (1000 + reach) * sin - h / 2 - bar_mm * 1.5
                for bar_mm, dz, reach in TRIM
            )
            roof = 750 - 1000 * math.tan(rad) - ANCHOR * sin - h / (2 * cos) - 40
            seat = 2000 - 40 - 16 - ANCHOR * cos - h * sin / 2
            if min(trim, roof, seat) < 0 or use > 1:
                continue
            # For gaps near row 1 the opposite row bars obstruct all four
            # corridors simultaneously. Extra gap to crossing bars shrinks
            # their allowable window. Contact with the enclosed bars is allowed.
            pitch = min(
                95.0,
                rc.bar_area(16)
                / rc.link_area(1, 300, 380 * (h + 80), 300 * h, 45, 500),
            )
            starts = []
            stops = []
            for j in range(4):
                lo = (j - 3.5) * spacing
                hi = lo + spacing
                starts.append((hi - 24 - (lo + 24) * c) / s)
                stops.append((hi + 24 - (hi - 24) * c) / s)
            blocked = min(stops) - max(starts)
            yield {
                "angle_deg": angle,
                "row_pitch_mm": spacing,
                "max_use": use,
                "roof_mm": roof,
                "seat_mm": seat,
                "trim_mm": trim,
                "hoop_pitch_limit_mm": pitch,
                "blocked_mm": blocked,
                "crossing_margin_upper_mm": (pitch - blocked) * s / 2,
                "release": "OPEN",
            }


def generate(review, forces):
    """Validate the force replay before publishing an isolated detail study. [REF docs/source/components/nbc105/p25_roof.py.md]"""
    output = review / "Details" / "Roof"
    rows = end_rows(review, forces)
    dim = geometry_rows()
    if any(
        min(
            r[k]
            for k in (
                "minimum_bar_gap_mm",
                "seat_mm",
                "roof_mm",
                "anchor_extra_mm",
                "trim_extra_mm",
                "side_mm",
                "trim_mm",
            )
        )
        < 0
        or r["hoop_use"] > 1
        for r in dim
    ):
        raise ValueError("Check the nominal roof geometry")
    output.mkdir(exist_ok=True, parents=True)
    for key, values in (
        ("Forces", forces),
        ("Ends", rows),
        ("Axes", axis_rows()),
        ("Shifted_axes", axis_rows(True)),
        ("Bridge_axes", axis_rows(bridge=True)),
        ("Shifted_bridge_axes", axis_rows(True, bridge=True)),
        ("Dimensions", dim),
        ("Link_windows", link_windows()),
        ("Hoop_sweep", list(sweep(forces))),
    ):
        write(output / (key + ".csv"), values)
    path = output / "index.html"
    path.write_text(html(rows, dim[0]), encoding="utf-8", newline="\n")
    return path


def main():
    """Command line of the roof study. [REF docs/source/components/nbc105/p25_roof.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "batch", type=Path, help="P25 batch with matched member actions and review"
    )
    args = parser.parse_args()
    batch = args.batch.resolve()
    print(generate(batch / "review", list(replay(batch))))


if __name__ == "__main__":
    main()
