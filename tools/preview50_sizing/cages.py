"""Build an isolated Trial F frame-only schedule. No solver or force replay.

Run python -B -m tools.preview50_sizing.cages ../outputs from the checkout.
The optional second argument is an unused folder name under Study33.
All coordinates and clear gaps are in mm. A straight line projection to the
joint centre is a detailing screen, not a fabrication or anchorage model.
[REF tools/preview50_sizing/README.md]
"""

import gc
import gzip
import hashlib
import json
import math
import os
import sys
from collections import defaultdict
from itertools import combinations, pairwise
from pathlib import Path
from types import SimpleNamespace

from . import replay
from .replay import read, require, save, sha


def _json(path):
    return json.loads(path.read_bytes())


def _bytes(data):
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def _digest(data):
    return hashlib.sha256(_bytes(data)).hexdigest()


def _frames(detail):
    return {
        "beams": detail["beams"],
        "columns": detail["columns"],
        "steel_fy_MPa": detail["steel_fy_MPa"],
        "cover_mm": {k: detail["cover_mm"][k] for k in ("BEAM", "COLUMN")},
    }


TRIAL = replay.REPORTS / "REVIEW_32/TrialF.csv"


def _schedule():
    key = TRIAL.relative_to(replay.ROOT / "REPORTS").as_posix()
    indexed = [
        r["sha256"] for r in read(replay.ROOT / "REPORTS/INDEX.csv") if r["file"] == key
    ]
    require(indexed == [sha(TRIAL)], "Trial F index integrity")
    table = read(TRIAL)
    rows = {(r["beam"], r["zone"]): r for r in table}
    require(
        len(table) == len(rows) == 184 and all(r["trial"] == "F" for r in table),
        "Published schedule",
    )
    return rows


def _bars(section):
    _, w, h, _, bars, cover, link = section[:7]
    points = [(x, y, round(math.sqrt(4 * a / math.pi), 8)) for x, y, a in bars]
    for x, y, d in points:
        require(
            0 < d <= 40
            and min(w / 2 - abs(x), h / 2 - abs(y)) - d / 2 >= cover + link - 1.0e-7,
            "Bar or link cover",
        )
    gap = math.inf
    for a, b in combinations(points, 2):
        clear = math.dist(a[:2], b[:2]) - (a[2] + b[2]) / 2
        require(clear + 1.0e-7 >= max(25, a[2], b[2]), "Section clearance")
        gap = min(clear, gap)
    return points, gap


def _cross(first, other, axis, side, second_side):
    """Signed minimum surface gap. Straight longitudinal bars end at the node.

    First and perpendicular second beam points are (global transverse, z, dia).
    Vertical column points are (global X, global Y, dia), all relative to a node.
    """
    best = math.inf
    for offset, z, d in first:
        for b in other:
            if second_side is None:
                distance = math.hypot(min(side * b[axis], 0), offset - b[1 - axis])
            else:
                distance = math.hypot(
                    min(side * b[0], 0), min(second_side * offset, 0), z - b[1]
                )
            best = min(best, distance - (d + b[2]) / 2)
    return best


def _joint_screen(p, sections, positions, changed):
    """Project centreline and top-aligned scenarios separately at revised beam ends."""
    columns, beams = {}, defaultdict(list)
    for r in sections["columns"]:
        f = p["frames"][r["segment"]]
        require(f["basis"] == [[0, 0, 1], [0, -1, 0], [1, 0, 0]], "Column axes")
        node = f["nodes"][1]
        require(node not in columns, "Duplicate column")
        columns[node] = (
            r["column"],
            [(y, -x, d) for x, y, d in r["section_bar_centres_mm"]],
        )
    for r in sections["beams"]:
        k = r["beam"], r["zone"]
        if k[1] == "MIDDLE":
            continue
        side = 1 if k[1] == "START" else -1
        index = 0 if side == 1 else -1
        f = p["frames"][r["segments"][index]]
        u, v, w = f["basis"]
        require(w == [0, 0, 1] and u in ([1, 0, 0], [0, 1, 0]), "Beam axes")
        axis = u.index(1)
        bars = [(a * v[1 - axis], z, d) for a, z, d in positions[k]]
        beams[f["nodes"][index]].append((k, axis, side, bars, r["depth_mm"]))
    records = []
    for node, ends in beams.items():
        for k, axis, side, bars, h in ends:
            if k not in changed:
                continue

            def note(kind, member, gap=None, top=None, *, node=node, k=k):
                records.append(
                    {
                        "node": node,
                        "beam": k[0],
                        "zone": k[1],
                        "other": kind,
                        "object": member,
                        "centre_gap_mm": gap,
                        "top_flush_gap_mm": top,
                        "review": "Anchorage unresolved"
                        if gap is None
                        else "Projected overlap"
                        if min(gap, top) < 0
                        else "Check development and spacing",
                    }
                )

            if node in columns:
                column, tracks = columns[node]
                gap = _cross(bars, tracks, axis, side, None)
                note("Column below", column, gap, gap)
            else:
                note("No column below", "")
            for key, other_axis, second, pts, depth in ends:
                if other_axis == axis or (key in changed and key < k):
                    continue
                flush = [(a, z + (h - depth) / 2, d) for a, z, d in pts]
                note(
                    "Crossing beam",
                    key[0] + " " + key[1],
                    _cross(bars, pts, axis, side, second),
                    _cross(bars, flush, axis, side, second),
                )
    return records


def _paths(payload, beams, changed):
    """Check the beam-zone order, station lengths and receiver node midpoints."""
    members = defaultdict(list)
    touched = set()
    ends = []
    frames = payload["frames"]
    for row in beams:
        tag, zone = row["beam"], row["zone"]
        parts = [frames[i] for i in row["segments"]]
        members[tag].append((zone, parts))
        if zone != "MIDDLE":
            end = 0 if zone == "START" else -1
            point = parts[end]["nodes"][end]
            ends.append((point, sum(f["length"] for f in parts)))
            if (tag, zone) in changed:
                touched.add(point)
            station = "start" if end == 0 else "end"
            require(
                math.isclose(parts[end][station], 0.0 if end == 0 else row["span_m"]),
                "End station",
            )
        if "apex_node" in row:
            stations = [
                f[station]
                for f in parts
                for n, station in zip(f["nodes"], ("start", "end"), strict=True)
                if n == row["apex_node"]
            ]
            require(
                zone == "MIDDLE"
                and len(stations) == 2
                and all(math.isclose(s, row["span_m"] / 2) for s in stations),
                "Receiver midpoint",
            )
    for zones in members.values():
        require(
            [z for z, _ in zones] in (["START", "END"], ["START", "MIDDLE", "END"]),
            "Zone order",
        )
        parts = [f for _, segments in zones for f in segments]
        for a, b in pairwise(parts):
            require(
                a["nodes"][1] == b["nodes"][0] and math.isclose(a["end"], b["start"]),
                "Segment continuity",
            )
    require(
        all(length >= 0.65 for node, length in ends if node in touched),
        "Projection exceeds beam end zone",
    )


def _check_schedule(original, revised, expected):
    changes = []
    for before, r in zip(original["beams"], revised["beams"], strict=True):
        if before == r:
            continue
        key = r["beam"], r["zone"]
        require(key in expected, "Unexpected zone change")
        values = dict(
            level_m=r["z_m"],
            b_mm=r["width_mm"],
            h_mm=r["depth_mm"],
            top_n=r["top"][0],
            top_mm=r["top"][1],
            bottom_n=r["bottom"][0],
            bottom_mm=r["bottom"][1],
            inward_mm=r["inward_mm"],
            **r["hoops"],
        )
        require(
            all(float(expected[key][field]) == n for field, n in values.items()),
            "Trial F detail mismatch",
        )
        changes.append(
            dict(
                beam=key[0],
                zone=key[1],
                **values,
                side_n=r["side"][0],
                side_mm=r["side"][1],
                previous_top_n=before["top"][0],
                previous_top_mm=before["top"][1],
                previous_bottom_n=before["bottom"][0],
                previous_bottom_mm=before["bottom"][1],
                previous_b_mm=before["width_mm"],
                previous_h_mm=before["depth_mm"],
                face_change=any(r[a] != before[a] for a in ("top", "bottom")),
                side_change=r["side"] != before["side"],
                links_change=r["hoops"] != before["hoops"],
            )
        )
    require(
        len(changes) == len(expected)
        and {(r["beam"], r["zone"]) for r in changes} == set(expected),
        "Changed zones",
    )
    require(original["columns"] == revised["columns"], "Columns changed")
    return changes


def _build(out, layout, expected):
    from components.nbc105 import rc_section_design as rc
    from components.nonlinear_time_history import depth650_sections as dp

    old = out / "Cage17" / layout
    source = old / "CandidateSections.json.gz"
    (ref,) = read(old / "FrameChecks.csv")
    require(sha(source) == ref["section_sha256"], "Cage17 digest")
    raw = json.loads(gzip.decompress(source.read_bytes()))
    base = out / "Taper17/Cases" / layout
    model = "OpenSees_Complete_Model_Data_V118.json"
    config = "OpenSees_Complete_Model_Config_V118.json"
    require(
        raw["model_sha256"] == ref["model_sha256"] == sha(base / model)
        and raw["config_sha256"] == sha(base / config),
        "Parent cage identity",
    )
    require(
        raw["layout"] == ref["layout"] == layout
        and raw["steel_fy_MPa"] == 550
        and not raw["approved"],
        "Cage17 basis",
    )
    original = _frames(raw)
    del raw
    trial = out / "Study28/Preview50"
    case = trial / "Cases" / layout
    build = _json(trial / "Build" / ("Built" + layout + ".json"))
    require(
        build["layout"] == layout
        and sha(case / model) == build["model_sha256"]
        and sha(case / config) == build["config"],
        "Preview50 identity",
    )
    cfg = _json(case / config)
    require(
        cfg["core_trial"]["plate_schedule_mm"] == replay.PLATES
        and cfg["storey_heights_mm"]
        == [3800 if i in (13, 25) else 4000 for i in range(1, 26)],
        "Profile",
    )
    p = _json(case / model)
    require(p["config_sha256"] == build["config"], "Preview50 configuration")
    require(original["cover_mm"] == {"BEAM": 25, "COLUMN": 40}, "Cover")
    dp._validate_frames(p, original["beams"], original["columns"])
    receivers = {
        r["beam"]: r["apex_node"] for r in original["beams"] if "apex_node" in r
    }
    require(len(receivers) == 56, "Apex map")
    _paths(p, original["beams"], expected)
    revised = replay.revise(
        SimpleNamespace(rc=rc),
        original,
        replay.TRIALS["F"],
        set(receivers.values()),
        "F",
    )
    changes = _check_schedule(original, revised, expected)
    # The in-memory copy changes only the two size labels checked by _validate_frames.
    # It is not an analysis model and is never written to any case directory.
    overlay = dict(p, frames=list(p["frames"]))
    positions, beam_gap, column_gap = {}, {}, {}
    for r in revised["beams"]:
        k = r["beam"], r["zone"]
        positions[k], beam_gap[k] = _bars(dp._beam(r, 25))
        if r["beam"] in receivers:
            for index in r["segments"]:
                overlay["frames"][index] = dict(
                    p["frames"][index], physical_width_m=1.25, physical_depth_m=1.25
                )
    for r in revised["columns"]:
        _, column_gap[r["column"]] = _bars(dp._column(r, 40))
    require(len(positions) == 1778 and len(column_gap) == 450, "Frame coverage")
    dp._validate_frames(overlay, revised["beams"], revised["columns"])
    conflicts = _joint_screen(p, revised, positions, set(expected))
    for r in changes:
        r["min_clear_mm"] = beam_gap[r["beam"], r["zone"]]
    points = {beam + "_" + zone: bars for (beam, zone), bars in positions.items()}
    schedule_sha = _digest(revised)
    origins = {
        "cage17_sha256": ref["section_sha256"],
        "parent_model_sha256": ref["model_sha256"],
        "preview50_model_sha256": build["model_sha256"],
        "preview50_config_sha256": build["config"],
        "trial_sha256": sha(TRIAL),
        "schedule_sha256": schedule_sha,
    }
    result = dict(
        layout=layout,
        trial="F",
        approved=False,
        **origins,
        **revised,
        beam_bar_centres_mm=points,
        scope="Frame geometry only. No walls or coupling beams. Rebuild and verify all clear lengths, joints, anchorage and forces.",
    )
    summary = dict(
        layout=layout,
        beams=len({k[0] for k in positions}),
        beam_zones=len(positions),
        columns=len(column_gap),
        receivers=len(receivers),
        changed=len(changes),
        face_changes=sum(i["face_change"] for i in changes),
        side_changes=sum(i["side_change"] for i in changes),
        link_changes=sum(i["links_change"] for i in changes),
        min_beam_clear_mm=min(beam_gap.values()),
        min_column_clear_mm=min(column_gap.values()),
        column_projections=sum(
            r["other"] == "Column below" and r["centre_gap_mm"] < 0 for r in conflicts
        ),
        crossing_projections=sum(
            r["other"] == "Crossing beam" and r["review"] == "Projected overlap"
            for r in conflicts
        ),
        no_column_ends=sum(r["other"] == "No column below" for r in conflicts),
        joint_status="REVIEW",
        approved=False,
        **origins,
    )
    return result, summary, changes, conflicts


def build(out, name="Cages"):
    """Produce verified frame inputs in a fresh Study33 folder. [REF tools/preview50_sizing/README.md]"""
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    replay.guard()
    require(name.isalnum(), "Invalid destination name")
    dest = out / "Study33" / name
    require(not dest.exists(), "Output already exists")
    expected = _schedule()
    rows, archives = [], []
    common = None
    for i in range(7):
        replay.guard()
        layout = f"M{i}"
        result, summary, changes, conflicts = _build(out, layout, expected)
        check = _digest(
            [_frames(result), result["beam_bar_centres_mm"], changes, conflicts]
        )
        require(
            common in (None, check), "Frame schedule or joint audit differs by layout"
        )
        common = check
        data = gzip.compress(_bytes(result), compresslevel=5, mtime=0)
        rows.append(summary)
        archives.append((layout, data))
        print(layout, summary["schedule_sha256"], len(conflicts), flush=True)
        del result
        gc.collect()
    dest.mkdir(parents=True)
    for (layout, data), summary in zip(archives, rows, strict=True):
        folder = dest / layout
        folder.mkdir()
        file = folder / "FrameSections.json.gz"
        with file.open("xb") as stream:
            stream.write(data)
        back = json.loads(gzip.decompress(file.read_bytes()))
        require(
            back["layout"] == layout
            and _digest(_frames(back)) == summary["schedule_sha256"],
            "Archive readback",
        )
        summary["frame_sha256"] = sha(file)
    save(dest / "Changes.csv", changes)
    save(dest / "Conflicts.csv", conflicts)
    save(dest / "Summary.csv", rows)
    return dest


if __name__ == "__main__":
    print(build(Path(sys.argv[1]).resolve(), *sys.argv[2:]))
