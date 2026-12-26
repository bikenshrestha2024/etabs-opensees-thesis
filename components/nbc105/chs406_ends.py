"""CHS406 M45 common frame anchorage envelopes. [REF docs/validation/CHS406_ENDS.md]"""

from collections import Counter, defaultdict
from functools import lru_cache
from math import isclose, sqrt
from pathlib import Path

from components.nbc105.chs457_beam_bars import EDGE, FACES, _staggered_returns, rc
from components.nbc105.p28_linear import require, rows, save


def _faces(r):
    require(
        float(r["fy_MPa"]) == 500
        and float(r["fck_MPa"]) == 45
        and float(r["depth_mm"]) == 1000
        and float(r["width_mm"]) == 480
        and float(r["cover_to_link_mm"]) + float(r["hoop_mm"]) == EDGE,
        "changed beam",
    )
    faces = tuple(
        rc.Face(int(r[k + "_n"]), float(r[k + "_db_mm"]), int(r[k + "_layers"]))
        for k in FACES
    )
    require(
        all(
            36 * f.diameter == float(r[k + "_Ld_mm"])
            for k, f in zip(FACES, faces, strict=True)
        ),
        "changed straight length",
    )
    return faces


def _hooks(e, faces):
    # NBC 105:2025 Annex A §4.4.2, pp. 72–73. D-c is treated as a minimum.
    # Reserve 40 cover plus 16 for the hoop beyond the last return.
    db = max(f.diameter for f in faces)
    width = int(e["width_mm"])
    ld = max(500 * db / (4.85 * sqrt(45)), width - 40)
    projection, planes, gap = _staggered_returns(*faces)
    bars = [f.diameter for f in faces for _ in range(f.layers)]
    pairs = list(zip(planes, bars, strict=True))
    tangent = width + min(x - 4.5 * d for x, d in pairs)
    outer = max(x + d / 2 for x, d in pairs) + 56
    require(
        width >= 20 * db
        and isclose(ld, float(e["hook_ldh_mm"]))
        and isclose(tangent - ld, float(e["tangent_margin_mm"]))
        and int(e["trial_stub_mm"]) == projection
        and [float(v) for v in e["trial_return_planes_mm"].split("/")] == list(planes)
        and 12 * db == float(e["longest_tail_mm"])
        and tangent >= ld
        and outer <= projection <= 400
        and gap >= 25,
        "unmatched hook path",
    )
    stub = 350 if outer <= 350 else 400
    return {
        "stub_mm": stub,
        "margin_at_350_mm": 350 - outer,
        "return_planes_mm": e["trial_return_planes_mm"],
        "Ldh_mm": ld,
        "tangent_mm": tangent,
        "hook_gap_bound_mm": gap,
        "tail_top_mm": 12 * faces[0].diameter,
        "tail_bottom_mm": 12 * faces[1].diameter,
        "radius_top_mm": 4.5 * faces[0].diameter,
        "radius_bottom_mm": 4.5 * faces[1].diameter,
    }


def _layers(faces):
    # Nominal distances below the top. Include the two Ø16 side bars.
    return {
        (z if i == 0 else 1000 - z, f.diameter)
        for i, f in enumerate(faces)
        for z, _ in f.positions(EDGE)
    } | {(350, 16), (650, 16)}


@lru_cache(None)
def _tie_route(layers, roof):
    # Ten Ø16 hoop planes per 1 m joint as in ColumnBars/Joints. Find free heights
    # for perimeter crossings only. Keep >=5 mm surface reserve as a trial option.
    levels = [
        z
        for z in range(91 if roof else 8, 993)
        if min(abs(z - y) - 8 - db / 2 for y, db in layers) >= 5
    ]
    # End gaps <=100 and trial centre spacings from 60 to 100 mm. Propagate
    # reachable positions so a local first fit cannot hide an available route.
    allowed = set(levels)
    paths = {z: [z] for z in levels if z <= 100}
    for _ in range(9):
        nxt = {}
        for z, path in paths.items():
            for pt in range(z + 100, z + 59, -1):
                if pt in allowed and pt not in nxt:
                    nxt[pt] = path + [pt]
        paths = nxt
    return next((p for z, p in paths.items() if z >= 900), [])


def _joint(node, dirs, col):
    layers = {
        axis: set().union(*(_layers(faces) for _, faces in dirs[axis])) for axis in "XY"
    }
    gap = min(abs(z - w) - (d + e) / 2 for z, d in layers["X"] for w, e in layers["Y"])
    # Shift Y top and bottom layers inward. The 40 mm trial gap leaves
    # 24 mm around one Ø16 link if the planes line up. No capacity credit.
    clearance = 40
    offsets = []
    for i in (0, 1):
        edge = max(
            f[i].positions(EDGE)[-1][0] + f[i].diameter / 2 for _, f in dirs["X"]
        )
        offsets.append(edge + clearance - EDGE)
    path = _tie_route(tuple(sorted(layers["X"] | layers["Y"])), col["storey"] == "25")
    shifted = {
        (
            z
            + (1 if z < 500 else -1)
            * (clearance + 16 if db == 16 else offsets[int(z > 500)]),
            db,
        )
        for z, db in layers["Y"]
    }
    trial_gap = min(
        abs(z - w) - (d + e) / 2 for z, d in layers["X"] for w, e in shifted
    )
    trial_path = _tie_route(tuple(sorted(layers["X"] | shifted)), col["storey"] == "25")
    return {
        "node": node,
        "storey": col["storey"],
        "column": col["column"],
        "mark": col["mark"],
        "nominal_crossing_gap_mm": gap,
        "Y_top_drop_trial_mm": offsets[0],
        "Y_bottom_raise_trial_mm": offsets[1],
        "side_bar_offset_trial_mm": clearance + 16,
        "nominal_hoop_planes_mm": " / ".join(map(str, path)),
        "trial_crossing_gap_mm": trial_gap,
        "shifted_hoop_planes_mm": " / ".join(map(str, trial_path)),
        "extra_X": col["top_joint_extra_X_positions"],
        "extra_Y": col["top_joint_extra_Y_positions"],
        "release": "OPEN - recheck strength, full cage, tie hooks and shifted depths",
    }


def _column(c, detail):
    # NBC 105:2025 Annex A Table 4.3 (Fe500, M40+) and Fig. 4-9.
    roof = c["storey"] == "25"
    db = 25 if roof else 32
    length = 36 * db
    trial = 925 if roof else 1200
    require(
        int(c["bars"]) == int(detail["bars"]) == 40
        and int(c["bar_mm"]) == int(detail["bar_mm"]) == db
        and int(detail["fy_MPa"]) == 500
        and int(detail["fck_MPa"]) == 45
        and int(detail["straight_Ld_mm"]) == length
        and int(detail["footing_confine_min_mm"]) == 300
        and int(detail["pitch_mm"]) == 100
        and int(detail["hoop_mm"]) == 16
        and int(detail["legs"]) == 6,
        "changed column",
    )
    if roof:
        require(
            float(c["roof_straight_available_mm"]) == 960
            and 1000 - trial >= float(detail["cover_mm"]),
            "roof depth",
        )
    else:
        require(float(c["base_straight_required_mm"]) == length, "base Ld")
    return {
        "column": c["column"],
        "mark": c["mark"],
        "end": "ROOF" if roof else "BASE",
        "node": c["upper_node" if roof else "lower_node"],
        "x_m": c["x_m"],
        "y_m": c["y_m"],
        "bars": 40,
        "db_mm": db,
        "Ld_mm": length,
        "straight_trial_mm": trial,
        "Ld_margin_mm": trial - length,
        "roof_available_as_scheduled_mm": 960 if roof else "",
        "roof_available_at_cage_cover_mm": 1000 - float(detail["cover_mm"])
        if roof
        else "",
        "roof_tip_below_top_mm": 75 if roof else "",
        "base_trial_depth_before_mat_bars_mm": "" if roof else trial + 75,
        "base_hoop_centres_mm": "" if roof else "50 / 150 / 250 / 350",
        "release": "OPEN - roof cage and joint interference"
        if roof
        else "OPEN - mat depth, cover, mesh, load transfer",
    }


def build(study):
    """Read the shared frame schedules and write conditional end paths. [REF docs/validation/CHS406_ENDS.md]"""
    study = Path(study)
    base = study / "BeamBars"
    out = study / "Ends"
    members = {i["beam"]: i for i in rows(base / "Members.csv")}
    bars = {
        (i["beam"], i["zone"]): i
        for i in rows(base / "Schedule.csv")
        if i["zone"] != "MIDDLE"
    }
    ends = rows(base / "Ends.csv")
    cols = rows(study / "ColumnBars/Schedule.csv")
    types = {i["mark"]: i for i in rows(study / "ColumnBars/Types.csv")}
    nodes = {c["upper_node"]: c for c in cols}
    require(
        len(nodes) == len(cols) == 450
        and len(members) == 750
        and len(ends) == len(bars) == 1500
        and {(e["beam"], e["zone"]) for e in ends}
        == set(bars)
        == {(k, z) for k in members for z in ("START", "END")},
        "incomplete schedules",
    )
    by_node = defaultdict(lambda: defaultdict(list))
    for e in ends:
        key = e["beam"], e["zone"]
        m = members[e["beam"]]
        require(
            m[e["zone"].lower()] == bars[key]["mark"]
            and m["level"] == e["level"] == bars[key]["level"],
            "beam mark or storey",
        )
        by_node[e["node"]][e["axis"]].append((e, _faces(bars[key])))
    joints = []
    beams = []
    for node, dirs in by_node.items():
        col = nodes.get(node)
        if col:
            require(set(dirs) == {"X", "Y"}, "column directions")
            joints.append(_joint(node, dirs, col))
        for axis, ends_at_axis in dirs.items():
            kind = (
                ("EXTERIOR" if len(ends_at_axis) == 1 else "INTERIOR")
                if col
                else "WALL"
            )
            for e, faces in ends_at_axis:
                require(e["support"] == kind, "support mismatch")
                m = members[e["beam"]]
                ld = 36 * max(f.diameter for f in faces)
                row = {
                    k: e[k]
                    for k in (
                        "beam",
                        "zone",
                        "level",
                        "node",
                        "axis",
                        "support",
                        "trial_lane_gap_mm",
                    )
                }
                row.update(
                    Ld_mm=ld,
                    stub_mm="",
                    margin_at_350_mm="",
                    return_planes_mm="",
                    Ldh_mm="",
                    tangent_mm="",
                    hook_gap_bound_mm="",
                    tail_top_mm="",
                    tail_bottom_mm="",
                    radius_top_mm="",
                    radius_bottom_mm="",
                    through_match="",
                    straight_beyond_far_face_mm="",
                    plate_near_face_mm="",
                    full_span_mark=m["full_span"],
                )
                if col:
                    require(
                        col["size_mm"] == e["width_mm"] and col["storey"] == e["level"],
                        "column at end",
                    )
                if kind == "EXTERIOR":
                    row.update(_hooks(e, faces))
                    reason = "confined projection, mass and joint"
                elif kind == "INTERIOR":
                    same = ends_at_axis[0][1] == ends_at_axis[1][1]
                    require(str(same) == e["through_pair_matches"], "interior pair")
                    row.update(
                        through_match=same,
                        straight_beyond_far_face_mm=max(0, ld - int(col["size_mm"])),
                    )
                    reason = (
                        "through bar lanes and stock"
                        if same
                        else "different faces, redesign continuity"
                    )
                else:
                    # The perpendicular central plate intersects the beam envelope.
                    # No credit for holes or passing outside its edge at corners.
                    idx = "1" if e["zone"] == "START" else "2"
                    x, y = (float(m[k + idx + "_m"]) for k in ("x", "y"))
                    require(
                        x in (6, 12, 18) and y in (6, 12) and (axis == "Y" or x != 12),
                        "unknown wall intersection",
                    )
                    row["plate_near_face_mm"] = 300 - 14
                    reason = "P28 junction, boundary cage and steel transfer"
                row["release"] = "OPEN - " + reason
                beams.append(row)
    columns = [_column(c, types[c["mark"]]) for c in cols if c["storey"] in ("1", "25")]
    require(
        len(joints) == 450
        and Counter(c["end"] for c in columns) == Counter(ROOF=18, BASE=18)
        and len({(c["x_m"], c["y_m"]) for c in columns}) == 18
        and Counter(e["support"] for e in beams)
        == Counter(EXTERIOR=550, INTERIOR=700, WALL=250),
        "joint coverage",
    )
    summary = {
        "beam_ends": len(beams),
        "exterior": 550,
        "stub350_fit": sum(r["stub_mm"] == 350 for r in beams),
        "stub400_needed": sum(r["stub_mm"] == 400 for r in beams),
        "stub_dead_kN": round(
            sum(r["stub_mm"] or 0 for r in beams) * 0.001 * 0.48 * 1.0 * 25, 3
        ),
        "original_stub_dead_kN": round(
            sum(float(e["trial_stub_mm"] or 0) for e in ends) * 0.001 * 0.48 * 25, 3
        ),
        "through_matches": sum(r["through_match"] is True for r in beams),
        "through_mismatch": sum(r["through_match"] is False for r in beams),
        "wall_ends": 250,
        "base_paths": 18,
        "roof_paths": 18,
        "roof_Ld_margin_mm": 25,
        "crossings": sum(j["nominal_crossing_gap_mm"] < 0 for j in joints),
        "tie_routes": sum(bool(j["nominal_hoop_planes_mm"]) for j in joints),
        "shifted_crossings": sum(j["trial_crossing_gap_mm"] < 0 for j in joints),
        "shifted_tie_routes": sum(bool(j["shifted_hoop_planes_mm"]) for j in joints),
        "release": "OPEN - dimensional trials only",
    }
    for title, records in (
        ("Beams", beams),
        ("Joints", joints),
        ("Columns", columns),
        ("Summary", [summary]),
    ):
        save(out / f"{title}.csv", records)
    return summary


if __name__ == "__main__":
    import sys

    print(build(sys.argv[1]))
