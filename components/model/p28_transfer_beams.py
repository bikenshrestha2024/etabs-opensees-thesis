"""P28 beam tracks at configurable levels, using actual physical beam incidence.
[REF docs/source/components/model/p28_transfer_beams.py.md]
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from math import isfinite
from numbers import Integral

# P28 saved M1 shear/torsion study, RC/Selective.csv and RC/Spans.csv.
# X and low Y in metres. The asymmetry is intentional. No sixth beam was flagged.
TRACKS = ((6, 0), (12, 0), (18, 0), (12, 12), (18, 12))
SWEEP_LEVELS = (*range(3, 24, 2), 25)


def _levels(levels):
    requested = tuple(levels)
    if (
        not requested
        or any(
            isinstance(n, bool) or not isinstance(n, Integral) or not 1 <= n <= 25
            for n in requested
        )
        or len(set(requested)) != len(requested)
    ):
        raise ValueError("Use distinct P28 storeys from 1 through 25")
    return tuple(sorted(map(int, requested)))


def _tracks(payload, levels):
    """Order each matching physical beam by increasing Y, independent of tag order."""
    wanted = _levels(levels)
    heights = sorted(round(float(d["master_xyz"][2]), 6) for d in payload["diaphragms"])
    if (
        len(set(heights)) != len(heights)
        or len(heights) != 25
        or not all(map(isfinite, heights))
    ):
        raise ValueError("Expected 25 distinct P28 floor elevations")
    keys = {(x, y, heights[level - 1]): level for level in wanted for x, y in TRACKS}
    xyz = payload["nodes"]
    segments = defaultdict(list)
    for f in payload["frames"]:
        if f["category"] == "BEAM":
            segments[str(f["object"])].append(f)
    found = {}

    def point(n):
        return tuple(round(float(q), 6) for q in xyz[str(n)])

    for beam, parts in segments.items():
        ends = [sorted((point(n), n) for n in part["nodes"]) for part in parts]
        ends.sort()
        first, last = ends[0][0], ends[-1][-1]
        if first[0] not in keys:
            continue
        x, y, z = first[0]
        if last[0] != (x, y + 6, z):
            continue  # e.g. transverse beam sharing this joint
        level = keys[first[0]]
        if (
            (level, x, y) in found
            or any(
                len(pair) != 2
                or pair[0][0][1] >= pair[1][0][1]
                or any(
                    px != x or pz != z or not y <= py <= y + 6
                    for (px, py, pz), _ in pair
                )
                for pair in ends
            )
            or any(a[1] != b[0] for a, b in itertools.pairwise(ends))
        ):
            raise ValueError(f"Ambiguous or disconnected beam {beam}")
        sections = {(f["physical_width_m"], f["physical_depth_m"]) for f in parts}
        if sections not in ({(0.48, 1.0)}, {(0.48, 1.2)}):
            raise ValueError(f"Inconsistent P28 beam section on {beam}")
        found[level, x, y] = (beam, first[1], last[1], z, len(parts))
    if len(found) != len(keys):
        missing = [
            (level, x, y)
            for (x, y, z), level in keys.items()
            if (level, x, y) not in found
        ]
        raise ValueError(f"Missing P28 transfer beams at (level, X, Y) {missing}")
    return dict(sorted(found.items()))


def select(payload, levels) -> set[str]:
    """Return physical object IDs, five per one-based storey. Never mutate the model. [REF docs/source/components/model/p28_transfer_beams.py.md]"""
    return {row[0] for row in _tracks(payload, levels).values()}


def _write_ifc(folder, model, gids, extension=False):
    import re

    path = folder / (model.layout + ".ifc")
    content = model.finish().replace(f"R90_{model.layout}_P25.ifc", path.name)
    if extension:
        content = content.replace(",'STUD',", ",'TRIAL_BEAM_EXTENSION',")
    if len(gids) != len(set(gids)) or set(re.findall(r"#\d+", content)) != set(
        re.findall(r"#\d+(?==)", content)
    ):
        raise ValueError("Invalid trial IFC identities")
    path.write_text(content, encoding="ascii")


def _layer(out, label, selected):
    """Write clear-span replacement beams and separate exterior end envelopes."""
    from components.ui import r90_revit as rev

    model = rev.Ifc(label)
    parts = []
    for r in selected:
        x, y0, y1, z = (r[k] for k in ("x_m", "y_low_m", "y_high_m", "top_m"))
        beam, level = r["beam"], r["level"]
        a = y0 + r["low_inset_mm"] / 1000
        b = y1 - r["high_inset_mm"] / 1000
        length = r["stub_mm"] / 1000
        col = r["column_mm"] / 2000
        if r["outward"] == "-Y":
            c, d = y0 - col - length, y0 - col
        elif r["outward"] == "+Y":
            c, d = y1 + col, y1 + col + length
        else:
            raise ValueError("Wrong trial extension orientation")
        for kind, role, start, end in (("BEAM", "CLEAR", a, b), ("STUD", "STUB", c, d)):
            box = rev.box((x, (start + end) / 2, z - 0.6), (0.48, end - start, 1.2))
            tag = f"TRIAL-F{beam}-{role}"
            gid = model.add(
                rev.Part(
                    kind, tag, level, "Trial 480x1200 for coordination only", (box,)
                )
            )
            parts.append(
                {
                    "file": label + ".ifc",
                    "tag": tag,
                    "global_id": gid,
                    "beam": beam,
                    "level": level,
                    "x_min_m": x - 0.24,
                    "x_max_m": x + 0.24,
                    "y_min_m": start,
                    "y_max_m": end,
                    "z_min_m": round(z - 1.2, 6),
                    "z_max_m": z,
                }
            )
    _write_ifc(out, model, [p["global_id"] for p in parts], True)
    return parts


def _chs(out, name, payload, count):
    """One uniform annulus on each actual pin axis. Never convert damper placeholders."""
    from math import isclose

    import numpy as np

    from components.ui import r90_revit as rev

    label = "CHS35_" + name
    model = rev.Ifc(label)
    records = []
    for frame in payload["frames"]:
        if frame["category"] != "BRACE" or not frame["properties"].get("ribs_m"):
            continue
        i, j = frame["nodes"]
        a, b = (np.asarray(payload["nodes"][str(n)], dtype=float) for n in (i, j))
        length = float(np.linalg.norm(b - a))
        level = round(b[2] / 3.8)
        if not (
            isclose(length, frame["length"], abs_tol=1e-7)
            and isclose(a[2], 3.8 * (level - 1), abs_tol=1e-7)
            and isclose(b[2], 3.8 * level, abs_tol=1e-7)
            and isclose(np.linalg.norm((b - a)[:2]), 3.0, abs_tol=1e-7)
            and 1 <= level <= 25
        ):
            raise ValueError("Invalid P28 pin axis")
        axis = (b - a) / length
        across = np.cross(rev.Z, axis)
        across /= np.linalg.norm(across)
        point = a - [0, 0, 3.8 * (level - 1)]
        profile = model.entity(
            "IFCCIRCLEHOLLOWPROFILEDEF",
            ".AREA.",
            "$",
            model.profile_axis,
            rev.real(0.3239 / 2),
            rev.real(0.035),
        )
        solid = model.entity(
            "IFCEXTRUDEDAREASOLID",
            profile,
            model.axis(point, axis, across),
            model.up,
            rev.real(length),
        )
        model.entity("IFCSTYLEDITEM", solid, model.styles["BRACE"], "$")
        brace = str(frame["object"])
        gid = model.product(
            rev.Part(
                "BRACE", "TRIAL-F" + brace, level, "CHS 323.9x35 uniform pin axis", ()
            ),
            [solid],
        )
        records.append(
            {
                "layout": name,
                "file": label + ".ifc",
                "global_id": gid,
                "brace": brace,
                "level": level,
                "node_i": i,
                "node_j": j,
                "OD_mm": 323.9,
                "t_mm": 35,
                "length_m": length,
                **{
                    k + "_" + end + "_m": round(float(v), 7)
                    for end, pt in (("i", a), ("j", b))
                    for k, v in zip("xyz", pt, strict=True)
                },
                "scope": "AXIS STUDY ONLY - host overlaps expected",
            }
        )
    if len(records) != count:
        raise ValueError("Wrong steel leg count")
    if count:
        _write_ifc(out, model, [r["global_id"] for r in records])
    return records


def _locations(name, payload, schedule):
    from components.nbc105.p28_detailing import clear_spans
    from components.ui.p28_stub_ifc import ends, stub

    tracks = _tracks(payload, range(1, 26))
    ids = {v[0] for v in tracks.values()}
    spans = {r["beam"]: r for r in clear_spans(name, payload, ids)}
    exterior = ends(payload)
    rows = []
    for (level, x, y), (beam, i, j, z, segments) in tracks.items():
        s = spans[beam]
        key = (beam, "START" if y == 0 else "END")
        if (
            (s["i"], s["j"]) != (i, j)
            or s["depth_limit"] is not True
            or key not in schedule
        ):
            raise ValueError("Unverified beam faces or schedule")
        end = stub(exterior, schedule[key])
        if (end["node"], end["direction"]) != (
            (i, "-Y") if y == 0 else (j, "+Y")
        ) or end["level"] != level:
            raise ValueError("Wrong exterior")
        rows.append(
            {
                "level": level,
                "beam": beam,
                "node_i": i,
                "node_j": j,
                "x_m": x,
                "y_low_m": y,
                "y_high_m": y + 6,
                "top_m": z,
                "segments": segments,
                "low_inset_mm": s["start_deduction_mm"],
                "high_inset_mm": s["end_deduction_mm"],
                "clear_mm": s["clear_mm"],
                "quarter_mm": s["quarter_mm"],
                "column_mm": end["column_mm"],
                "outward": end["direction"],
                "stub_mm": end["stub_mm"],
                "width_mm": 480,
                "reference_mm": 1000,
                "trial_mm": 1200,
                "scope": "RECHECK JOINT AND ANCHORAGE",
            }
        )
    return rows


def build(root, out, levels=(13, 25)):
    """Generate coordinated alternatives and a verified map of the 125 potential spans. [REF docs/source/components/model/p28_transfer_beams.py.md]"""
    import json
    from pathlib import Path

    from components.nbc105.p28_brace_path import NLEGS
    from components.nbc105.p28_linear import rows, save, sha256_file
    from components.ui import r90_plated_ifc as plated
    from components.ui.opensees_studio_case import load_case
    from components.validation.report_folder import TOGETHER, reports_root

    levels = _levels(levels)
    root = Path(root).resolve()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    detail = reports_root(root / "M0") / TOGETHER / "P28_detail"
    evidence = json.loads((detail / "Evidence.json").read_bytes())["files"]
    path = detail / "Beam/Reserve_Beams.csv"
    for key in ("Beam/Reserve_Beams.csv", "RC/Selective.csv"):
        if sha256_file(detail / key) != evidence[key]:
            raise ValueError("Changed reference schedule")
    plan = [r for r in rows(path) if r["stub_mm"]]
    schedule = {(r["beam"], r["zone"]): r for r in plan}
    seed = {
        r["beam"] for r in rows(detail / "RC/Selective.csv") if r["depth_mm"] == "1200"
    }
    if len(plan) != len(schedule) or len(plan) != 550:
        raise ValueError("Wrong reserve schedule")
    shared = None
    legs = []
    sources = []
    for name, count in NLEGS.items():
        case = load_case(root / name)
        if not plated._matches(case):
            raise ValueError("Changed P28 source")
        locations = _locations(name, case.payload, schedule)
        if shared is None:
            shared = locations
        if (
            shared != locations
            or {r["beam"] for r in locations if r["level"] == 13} != seed
        ):
            raise ValueError("Unmatched transfer track")
        legs.extend(_chs(out, name, case.payload, count))
        sources.append(
            {
                "layout": name,
                "model": case.model_sha256,
                "config": case.config_sha256,
                "reference": evidence["Beam/Reserve_Beams.csv"],
                "plain_chs": count,
                "selected_beams": len(levels) * 5,
            }
        )
    save(out / "Mapping.csv", shared)
    save(out / "Pins.csv", legs)
    save(out / "Sources.csv", sources)
    schedule_options = []
    files = {}
    for label, positions in (
        ("Selected", levels),
        ("Level13", (13,)),
        ("Level13_cap", (13, 25)),
        ("Sweep", SWEEP_LEVELS),
    ):
        selected = [r for r in shared if r["level"] in positions]
        if positions not in files:
            save(out / (label + ".csv"), _layer(out, label, selected))
            files[positions] = label
        schedule_options.append(
            {
                "option": label,
                "levels": " ".join(map(str, positions)),
                "beams": len(selected),
                "extensions": len(selected),
                "file": files[positions] + ".ifc",
                "section_mm": "480 x 1200",
                "scope": "ALTERNATIVES - LINK ONE ONLY",
            }
        )
    save(out / "Schedules.csv", schedule_options)
    layers = sorted(set(files.values()) | {Path(r["file"]).stem for r in legs})
    index = [
        {"file": label + ".ifc", "sha256": sha256_file(out / (label + ".ifc"))}
        for label in layers
    ]
    save(out / "Index.csv", index)
    return index
