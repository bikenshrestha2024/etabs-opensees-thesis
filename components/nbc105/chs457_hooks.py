"""CHS457 exterior projection and joint routing trials. [REF docs/validation/CHS457_HOOKS.md]"""

import json
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from itertools import permutations, product
from math import ceil, hypot, sqrt
from pathlib import Path

from components.nbc105.chs457_frame import EDGE, rc
from components.nbc105.p28_linear import NAMES, require, rows, save
from components.nbc105.size480_cages import column_points, source_hook

# The baseline of the detailing study is the common revised cage, not an
# arbitrary recent force table. Public CSVs have normalized line endings.
RECEIPTS = {
    "Ends": "c2e4a761817ce66e7b029a7a3a936e23821b495f20ae907995310c643276ef62",
    "Joints": "d645d7cc5f335b66cc2b3a0b31b9a52865f05dc6b25c6e1a74105445042eb28b",
}
CAGES = "392a315c7a8f2878055b7f1d443d61dcfb0ffd5c41ceb847d7dcf6a122f373c5"
REBAR = "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_114843/Reinforcement_Design.json"


def _checked(folder, name, frame_tables=None):
    p = folder / (name + ".csv")
    if frame_tables is not None:
        # The optional net-wall study must supply the just-produced
        # chs457_frame.build return value, including both table populations.
        actual = rows(p)
        expected = [
            {k: "" if v is None else str(v) for k, v in r.items()}
            for r in frame_tables[name]
        ]
        require(actual == expected, "different frame receipt")
        return actual
    require(
        sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == RECEIPTS[name],
        "changed frame receipt",
    )
    return rows(p)


def _cages(source):
    for name in NAMES:
        columns = json.loads((source / name / REBAR).read_bytes())["columns"]
        keys = sorted(
            (
                r["x_m"],
                r["y_m"],
                r["storey"],
                r["size_mm"],
                r["bar_mm"],
                r["bars_per_side"],
                r["bundle"],
                r["corner_bars"],
                r["bars"],
            )
            for r in columns
        )
        require(
            sha256(json.dumps(keys).encode()).hexdigest() == CAGES,
            "column geometry or reinforcement changed",
        )
    return {(x, y, z): tuple(properties) for x, y, z, *properties in keys}


def _face(s):
    count, db, n = map(float, s.split("/"))
    f = rc.Face(int(count), db, int(n))
    require(
        f.count == count and f.layers == n and f in rc.beam_faces(480, EDGE),
        "beam face menu",
    )
    return f


def _shape(face):
    return [face.count, face.diameter, face.layers]


def _shift(above, below):
    # The outer edge of the second face starts 25 mm inside the last bar
    # of the first. This is a sensitivity to clashes, never strength credit.
    return above.positions(EDGE)[-1][0] + above.diameter / 2 + 25 - EDGE


@lru_cache(None)
def _planes(top, bottom, tshift, bshift):
    # Axial coordinates start on the far face of the column. Quarter-circle
    # centre-line radius = (8db mandrel + db)/2. Keep the full bend beyond
    # the face. Return tips are flat. Capped centre lines bound their solids.
    bars = []
    for sign, face, delta in ((1, top, tshift), (-1, bottom, bshift)):
        for z, _ in face.positions(EDGE + delta):
            db = face.diameter
            bars.append((sign, db, z))
    # Bound the horizontal leg and quarter-circle by a rectangle ending
    # at the return plane. If a tip reaches that rectangle it must occupy
    # a more distant plane. The opposite straight tail is checked separately.
    pairs = {}
    after = set()
    for i, (a, d, z) in enumerate(bars):
        for j, (b, e, w) in enumerate(bars[:i]):
            pitch = (d + e) / 2 + max(25, d, e)
            if a == b:
                require(d == e and z - w >= pitch, "same-face layer pitch")
                pairs[i, j] = (pitch, 0)
            else:
                if 1000 - z - w - 4.5 * (d + e) < pitch:
                    return None
                if 1000 - z - w - 16.5 * d - 4.5 * e < pitch:
                    after.add((i, j))
                if 1000 - z - w - 16.5 * e - 4.5 * d < pitch:
                    after.add((j, i))
                gap = max(0, 1000 - z - w - 16.5 * (d + e))
                pairs[i, j] = (pitch if gap < pitch else 0, gap)
    # Enumerate the layer orders. Inner layer always turns nearest the column
    # on its face, so the horizontal bars cannot cross a nearer return.
    best = None
    for order in permutations(range(len(bars))):
        if any(order.index(i) < order.index(j) for i, j in after):
            continue
        run = [0.0] * len(bars)
        for i in order:
            a, d, _ = bars[i]
            if any(a == bars[j][0] and run[j] for j in range(i)):
                break
            run[i] = max(
                [5 * d + 10]
                + [r + pairs[max(i, j), min(i, j)][0] for j, r in enumerate(run) if r]
            )
        else:
            outer = max(r + bar[1] / 2 for r, bar in zip(run, bars, strict=True))
            extension = 25 * ceil((outer + 56) / 25)
            minimum = min(
                hypot(run[i] - run[j], gap) - (bars[i][1] + bars[j][1]) / 2
                for (i, j), (_, gap) in pairs.items()
            )
            # The smallest clearance bound is capped at the adopted parallel
            # clearance. Bends on adjacent layers do not diverge everywhere.
            minimum = min(minimum, 25.0)
            candidate = (extension, run, minimum)
            if best is None or (extension, sum(run)) < (best[0], sum(best[1])):
                best = candidate
    return best


@lru_cache(None)
def _lanes(face, obstacles):
    # A horizontal bar crosses every vertical bar on its width coordinate.
    # Both concentric rings are projected. Independent lanes never bundle.
    db = face.diameter
    n = face.count // face.layers
    limit = 240 - EDGE - db / 2
    pitch = db + max(25, db)
    for goal in range(25, -41, -1):
        x = -limit
        lanes = []
        for _ in range(n):
            for y, r in obstacles:
                need = r + db / 2 + goal
                if y - need < x < y + need:
                    x = y + need
            if x > limit:
                break
            lanes.append(x)
            x += pitch
        if len(lanes) == n:
            gap = min(abs(u - y) - r - db / 2 for u in lanes for y, r in obstacles)
            require(gap >= goal - 1e-7, "transverse lane clearance")
            return lanes, gap
    raise ValueError("no route inside beam width")


def _points(prop):
    points = column_points(*prop[:-1])
    require(len(points) == prop[-1], "cage steel count")
    return points


def _fmt(vals):
    return " / ".join(f"{v:.2f}" for v in vals)


def _corner(faces):
    if len(faces) != 2:
        return None
    options = []
    for top_axis, bot_axis in product("XY", repeat=2):
        offsets = {}
        trials = {}
        for axis, face in faces.items():
            other = faces["X" if axis == "Y" else "Y"]
            shift = tuple(
                0 if start == axis else _shift(other[i], face[i])
                for i, start in enumerate((top_axis, bot_axis))
            )
            offsets[axis] = shift
            trials[axis] = _planes(*face, *shift)
        if all(trials.values()):
            score = (
                sum(v[0] for v in trials.values()),
                sum(sum(v) for v in offsets.values()),
            )
            options.append((score, offsets, trials))
    return min(options, key=lambda v: v[0]) if options else None


def _split(face, obstacles, goal):
    # Only reserve enough simultaneous lanes for the busiest row. The Face
    # instance below describes the trial rectangle. It is never used for
    # reinforcement area. The per-layer counts retain the actual bar total.
    for layers in range(face.layers, min(face.count, 4) + 1):
        n = ceil(face.count / layers)
        trial = rc.Face(layers * n, face.diameter, layers)
        lanes, clear = _lanes(trial, obstacles)
        if clear >= goal:
            count, rem = divmod(face.count, layers)
            numbers = [count + (r < rem) for r in range(layers)]
            require(sum(numbers) == face.count, "lost bars")
            return trial, numbers, lanes, clear
    raise ValueError("no route within four layers")


def _route(ends, spec):
    for goal in (5, 3):
        packs = {
            axis: [_split(f, obs, goal) for f in fs] for axis, (fs, obs) in spec.items()
        }
        faces = {a: tuple(r[0] for r in pair) for a, pair in packs.items()}
        if len(faces) == 2:
            corner = _corner(faces)
            if not corner:
                continue
            _, offset, trials = corner
        else:
            key = next(iter(faces))
            trial = _planes(*faces[key], 0, 0)
            if not trial:
                continue
            offset, trials = {key: (0, 0)}, {key: trial}
        for row in ends:
            a = row["axis"]
            extension, run, _ = trials[a]
            changes = []
            for i, face in enumerate(("top", "bottom")):
                trial, numbers, lanes, _ = packs[a][i]
                row["split_" + face + "_bars"] = "/".join(map(str, numbers))
                row["split_" + face + "_lanes_mm"] = _fmt(lanes)
                z = [d for d, _ in trial.positions(EDGE + offset[a][i])]
                before = _face(row[face]).positions(EDGE)
                changes.append(
                    sum(d * n for d, n in zip(z, numbers, strict=True)) / sum(numbers)
                    - sum(v[0] for v in before) / len(before)
                )
            row.update(
                split_clear_mm=min(item[3] for item in packs[a]),
                split_extension_mm=extension,
                split_planes_mm=_fmt(run),
                split_shift_top_bottom_mm=_fmt(offset[a]),
                split_centroid_loss_mm=_fmt(changes),
                max_loss_mm=max(changes),
                split_D_kN=0.012 * extension,
            )
        return
    raise ValueError("no hook fit in split trial")


def build(study, out, source=None, *, frame_tables=None):
    """Read the common bar and column schedules. Write local geometry only, in mm and kN.
    [REF docs/validation/CHS457_HOOKS.md]
    """
    study, out = Path(study), Path(out)
    source = (
        Path(source)
        if source is not None
        else study.with_name("Common480_SHS350x16_R84x15_P28")
    )
    frame = study / "Frame"
    data = _checked(frame, "Ends", frame_tables)
    joints = {
        (r["node"], r["direction"]): r for r in _checked(frame, "Joints", frame_tables)
    }
    require(
        len(joints) == 900 and len(data) == 550 and EDGE == 41,
        "unexpected joints or face depth",
    )
    col = _cages(source)
    by_node = defaultdict(dict)
    for r in data:
        by_node[r["node"]][r["axis"]] = r
    ends = []
    conflicts = []
    for node, axes in sorted(by_node.items(), key=lambda p: int(p[0])):
        faces = {
            axis: tuple(_face(r[k]) for k in ("top", "bottom"))
            for axis, r in axes.items()
        }
        corner = _corner(faces)
        gaps = []
        spec = {}
        for axis, r in sorted(axes.items()):
            top, bot = faces[axis]
            j = joints[node, axis]
            x, y, z = float(j["x_m"]), float(j["y_m"]), int(r["level"])
            width = float(r["column_mm"])
            require(
                abs(float(j["z_m"]) - 3.8 * z) < 1e-6 and col[x, y, z][0] == width,
                "joint elevation or column size",
            )
            verticals = []
            for level in (z, z + 1) if z < 25 else (z,):
                for px, py, rad in _points(col[x, y, level]):
                    verticals.append((py if axis == "X" else px, rad))
            obstacles = tuple(sorted(set(verticals), key=lambda v: (v[0] - v[1], v)))
            spec[axis] = ((top, bot), obstacles)
            lanes = []
            for face in (top, bot):
                lane, gap = _lanes(face, obstacles)
                lanes.append(_fmt(lane))
                gaps.append(gap)
            before = source_hook(width, _shape(top), _shape(bot))
            require(
                before["extension_mm"] == int(r["extension_mm"]),
                "different reference projection",
            )
            extension, run, minimum = _planes(top, bot, 0, 0)
            db = max(top.diameter, bot.diameter)
            tangent = min(
                rho - 4.5 * d
                for rho, d in zip(
                    run,
                    [top.diameter] * top.layers + [bot.diameter] * bot.layers,
                    strict=True,
                )
            )
            margin = tangent + width - max(width - 40, 500 * db / (4.85 * sqrt(45)))
            require(
                margin >= 0 and minimum >= 25 and extension <= before["extension_mm"],
                "trial not within projection envelope",
            )
            alt = corner[2][axis] if corner else None
            ends.append(
                {
                    **{
                        k: r[k]
                        for k in (
                            "node",
                            "axis",
                            "beam",
                            "zone",
                            "level",
                            "column_mm",
                            "top",
                            "bottom",
                        )
                    },
                    "old_extension_mm": before["extension_mm"],
                    "extension_mm": extension,
                    "hook_planes_from_far_face_mm": _fmt(run),
                    "min_tangent_margin_mm": margin,
                    "hook_gap_mm": minimum,
                    "old_D_kN": before["extra_D_kN"],
                    "stub_D_kN": 0.012 * extension,
                    "top_lanes_mm": lanes[0],
                    "bottom_lanes_mm": lanes[1],
                    "column_clear_mm": min(gaps[-2:]),
                    "corner_extra_top_bottom_mm": _fmt(corner[1][axis])
                    if corner
                    else "",
                    "corner_extension_mm": alt[0] if alt else "",
                    "corner_planes_from_far_face_mm": _fmt(alt[1]) if alt else "",
                    "release": "OPEN - joint obstacles and confinement",
                }
            )
        _route(ends[-len(spec) :], spec)
        conflicts.append(
            {
                "node": node,
                "level": z,
                "x_m": x,
                "y_m": y,
                "exterior_axes": len(faces),
                "column_clear_mm": min(gaps),
                "same_edge_crossing": "OVERLAP"
                if len(faces) == 2
                else "THROUGH BARS REQUIRE CHECK",
                "corner_stagger": "RECHECK CAPACITY"
                if corner
                else ("UNRESOLVED" if len(faces) == 2 else "NOT TESTED"),
                "stagger_trial_total_mm": corner[0][0] if corner else "",
                "release": "OPEN",
            }
        )
    require(len(ends) == 550 and len(conflicts) == 350, "exterior end coverage")
    summary = []
    for level in [*range(1, 26), 0]:
        group = [r for r in ends if not level or int(r["level"]) == level]
        nodes = [r for r in conflicts if not level or r["level"] == level]
        summary.append(
            {
                "level": level or "ALL",
                "ends": len(group),
                "shorter": sum(
                    r["extension_mm"] < r["old_extension_mm"] for r in group
                ),
                "old_D_kN": round(sum(r["old_D_kN"] for r in group), 4),
                "stub_D_kN": round(sum(r["stub_D_kN"] for r in group), 4),
                "min_tangent_margin_mm": min(r["min_tangent_margin_mm"] for r in group),
                "min_hook_gap_mm": min(r["hook_gap_mm"] for r in group),
                "vertical_overlaps": sum(r["column_clear_mm"] < 0 for r in group),
                "vertical_contacts": sum(r["column_clear_mm"] == 0 for r in group),
                "paired_corners": sum(r["exterior_axes"] == 2 for r in nodes),
                "trial_staggers": sum(
                    r["corner_stagger"] == "RECHECK CAPACITY" for r in nodes
                ),
                "split_under_5_mm": sum(r["split_clear_mm"] < 5 for r in group),
                "changed_depth": sum(r["max_loss_mm"] > 0 for r in group),
                "largest_loss_mm": max(r["max_loss_mm"] for r in group),
                "split_D_kN": round(sum(r["split_D_kN"] for r in group), 4),
                "release": "OPEN - projections only",
            }
        )
    for name, records in (
        ("Ends", ends),
        ("Conflicts", conflicts),
        ("Summary", summary),
    ):
        save(out / (name + ".csv"), records)
    return summary
