"""Check P25 wall returns, opening seats and local proportions without changing a model.

[REF docs/source/components/nbc105/p25_piers.py.md]
[REF NBC 105:2025 Annex A p.55, §§5.1–5.6 pp.76–79]
"""

import argparse
import csv
import itertools
import json
import math
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

from components.nbc105.annex_a_rc_detailing import (
    WALL_WEB_MIN_RATIO,
    rc_wall_shear_design,
)
from components.nbc105.r90_fixed_detail import pier_geometry
from components.nbc105.r90_plate_detail import cage, roof_split
from components.shared.file_hashing import sha256_file

LAYOUTS = [f"M{i}" for i in range(7)]
X_RUNS = [(6, 8), (10, 14), (16, 18)]
WEB_X = [6, 12, 18]
ARM_Y = [6, 12]
METHODS = ["Gravity", "ESM", "MRSM"]
INPUTS = ["Piers", "Proposed_boundary", "Proposed_net_shear", "Detail_Headers"]


def check(valid, message):
    """Stop with ``message`` when a condition does not hold. [REF docs/source/components/nbc105/p25_piers.py.md]"""
    if not valid:
        raise ValueError(message)


def unique(records, *fields):
    """Reject duplicate identities even where identical values are repeated. [REF docs/source/components/nbc105/p25_piers.py.md]"""
    out = {}
    for row in records:
        key = tuple(row[k] for k in fields)
        check(key not in out, f"duplicate {key}")
        out[key] = row
    return out


def option(outer, opening):
    """Plan dimensions in mm. No redistribution of the original force envelope.

    Two symmetric openings on each 12 m line. Each inner anchorage gets at
    most half the central pier. Keep P25 angles and projected cage heights.
    [REF NBC 105:2025 Annex A §§5.1(3), 5.3(2), 5.5(3), pp.76, 78–79]
    """
    centre = 12000 - 2 * (outer + opening)
    check(min(outer, centre, opening) > 0, "invalid opening geometry")
    seat = min(outer, centre / 2)
    lower = cage(False)["seat_reserve_mm"] + seat - 2000
    roof = roof_split()["seat_reserve_mm"] + seat - 2000
    # Each replacement strip takes the place of an opening and part of an
    # unplated 1.5 m header. Steel replaces concrete over the full 3.8 m.
    added_width_m = 100 * (2000 - opening) / 1000
    return {
        "outer_mm": outer,
        "opening_mm": opening,
        "centre_mm": centre,
        "min_local_ratio": min(outer, centre) / 600,
        "length_flags": 350 * (2 * int(outer < 2400) + int(centre < 2400)),
        "end_zone_mm": outer * 0.2,
        "central_end_zone_mm": centre * 0.2,
        "lower_seat_margin_mm": lower,
        "roof_seat_margin_mm": roof,
        "seat_conflict_headers": 672 * int(lower < 0) + 28 * int(roof < 0),
        "net_added_m3": round(added_width_m * 2.3 * 0.6, 6),
        "plate_added_m3": added_width_m * 3.8 * 0.025,
        "status": "REFERENCE" if (outer, opening) == (2000, 2000) else "UNSOLVED",
    }


def tables(folder):
    """Recheck all saved shear envelopes using net shear area and gross minimum mesh.

    The original cut label and elevation fields are left untouched. The
    member name supplies the storey range, keeping both action ends together.
    [REF NBC 105:2025 Annex A §§5.1(4), 5.2, 5.6(1), printed pp. 76–79]
    """

    def read(stem, *keys):
        with (folder / (stem + ".csv")).open(encoding="utf-8-sig") as f:
            return unique(csv.DictReader(f), "layout", *keys)

    piers = read("Piers", "member")
    boundary = read("Proposed_boundary", "pier")
    shear = read("Proposed_net_shear", "member", "method")
    headers = read("Detail_Headers", "member")
    check(
        len(piers) == 1575
        and piers.keys() == boundary.keys()
        and len(shear) == 4725
        and len(headers) == 700,
        "P25 inventory",
    )
    for name in LAYOUTS:
        for floor in range(25):
            for y in ARM_Y:
                for gap in ("8-10", "14-16"):
                    h = headers[name, f"X{y}_Z{(38 * floor + 23) / 10:g}_gap{gap}"]
                    design = roof_split() if floor == 24 else cage(False)
                    check(
                        all(
                            math.isclose(float(h[k]), design[k])
                            for k in (
                                "seat_reserve_mm",
                                "anchor_mm",
                                "angle_deg",
                                "height_mm",
                            )
                        ),
                        "opening seat or development changed",
                    )

    result = {}
    for key, row in piers.items():
        length = float(row["length_mm"])
        b = boundary[key]
        check(
            float(b["net_mm"]) == 575
            and float(row["thickness_mm"]) == 600
            and row["cuts"] == "BOTTOM + TOP",
            "P25 geometry or cuts",
        )
        geometry = pier_geometry(
            {
                "pier": key[1],
                "length_mm": length,
                "thickness_mm": 600,
                "wall_length_mm": float(row["line_length_mm"]),
            }
        )
        check(geometry["local_screen"] == row["local_screen"], "stale local check")
        item = {"length_mm": length, "gross_lifts": 0, "steel_flags": 0}
        for method in METHODS:
            r = shear[*key, method]
            spacing = float(r["spacing_mm"])
            d = float(r["diameter_mm"])
            force = float(r["V_kN"])
            design = rc_wall_shear_design(
                thickness_mm=575,
                wall_length_mm=length,
                fck_mpa=45,
                fy_mpa=500,
                vertical_ratio=float(b["vertical_mm2"]) / (575 * length),
                horizontal_spacing_mm=spacing,
                factored_shear_kn=force,
                rectangular=True,
            )
            need = design["required_horizontal_mm2"]
            floor = WALL_WEB_MIN_RATIO * 600 * spacing
            # Replay the unchanged signed archive as well as new gross-floor reports.

            check(
                need is not None
                and any(
                    math.isclose(value, float(r["required_mm2"]))
                    for value in (need, max(need, floor))
                )
                and math.isclose(design["shear_stress_mpa"], float(r["tau_MPa"]))
                and math.isclose(math.pi * d * d / 2, float(r["provided_mm2"]))
                and (
                    r["case"] == "ULS_GRAVITY"
                    if method == "Gravity"
                    else r["case"].startswith(method + "_ULS_")
                ),
                "P25 action mismatch",
            )
            item["gross_lifts"] += int(need < floor)
            item["steel_flags"] += int(
                max(floor, need) > float(r["provided_mm2"])
                or d > 60
                or spacing > min(length / 5, 450)
            )
            item[method + "_MPa"] = design["shear_stress_mpa"]
        result[key] = item
    return result


def edge_error(u, bottom, top, tip):
    """Translation difference in mm at a 2.3 m intermediate node on a 3.8 m edge.

    [REF OpenSees ASDEmbeddedNodeElement, command documentation, linked guide]
    """
    expected = (15 * u[bottom, :3] + 23 * u[top, :3]) / 38
    return 1000 * np.linalg.norm(u[tip, :3] - expected, axis=1)


def _profile(block, walls):
    """Read generated source as data. Validate the wall elements and common node IDs."""
    nodes = {
        int(n): tuple(round(float(x) * 1000) for x in xyz)
        for n, *xyz in re.findall(
            r"^ +\[(\d+), ([\d.eE+-]+), ([\d.eE+-]+), ([\d.eE+-]+)\],?$",
            block,
            re.MULTILINE,
        )
    }
    fixed = set(map(int, re.findall(r"ops\.fix\((\d+), 1, 1, 1, 1, 1, 1\)", block)))
    check(len(fixed) == 32, "physical supports")
    plate = {}
    for line in re.findall(r"ops\.element\('ShellMITC4', ([\d, ]+)\)", block):
        tag, *ns, section = map(int, line.split(", "))
        if section == 8700000:
            check(tag not in plate, "duplicate plate")
            plate[tag] = ns
    check(
        len(plate) == len(walls) == 3400
        and all(plate[int(t) + 8000000] == ns for t, ns in walls.items()),
        "plate map",
    )
    edges = defaultdict(list)
    points = {}
    for ns in walls.values():
        for n in ns:
            check(
                points.setdefault(nodes[n], n) == n, "split corner or coincident tags"
            )
        x, y, z = (sorted(set(v)) for v in zip(*(nodes[n] for n in ns)))
        check(
            len(x) * len(y) == 2 and len(z) == 2 and len(set(ns)) == 4,
            "nonrectangular plate",
        )
        axis, at, segment = ("X", y[0], x) if len(x) == 2 else ("Y", x[0], y)
        edges[axis, at, *z].append(segment)
    tied = defaultdict(list)
    for line in re.findall(
        r"ops\.element\('ASDEmbeddedNodeElement', ([^\n]+)\)", block
    ):
        data, stiffness = line.split(", '-K', ")
        if float(stiffness) > 0:
            tag, n, *host = map(int, data.replace("'", "").split(", "))
            tied[n].append((tag, set(host)))
    return edges, points, fixed, tied


def _runs(segments):
    runs = []
    for a, b in sorted(segments):
        if runs and runs[-1][1] == a:
            runs[-1][1] = b
        else:
            runs.append([a, b])
    return runs


def _corners(profile):
    """Validate the three return groups for 25 storeys. Use each Y web once."""
    edges, points, fixed, tied = profile
    result = []
    for level in range(25):
        low = 3800 * level
        mid, high = low + 2300, low + 3800
        for y in ARM_Y:
            for start, end in [(low, mid), (mid, high)]:
                check(
                    _runs(edges.pop(("X", y * 1000, start, end)))
                    == [[a * 1000, b * 1000] for a, b in X_RUNS],
                    "X arm gap or overlap",
                )
        for x in WEB_X:
            bands = [(low, mid), (mid, high)] if x == 12 else [(low, high)]
            for start, end in bands:
                check(
                    _runs(edges.pop(("Y", x * 1000, start, end))) == [[6000, 12000]],
                    "Y web gap or overlap",
                )
            for y in ARM_Y:
                bottom, tip, top = (
                    points[x * 1000, y * 1000, z] for z in (low, mid, high)
                )
                check(level or bottom in fixed, "unrestrained return foot")
                if x == 12:
                    continue  # common IDs at the middle web on all three levels
                links = [
                    (tag, host) for tag, host in tied[tip] if {bottom, top} <= host
                ]
                check(len(links) == 1, "missing or repeated intermediate edge tie")
                result.append((level + 1, x, y, bottom, top, tip, links[0][0]))
    check(not edges and len({r[-1] for r in result}) == 100, "extra panels or links")
    return result


def mesh(root, name, identity):
    """Check both stiffness branches, then measure edge interpolation in static samples. [REF docs/source/components/nbc105/p25_piers.py.md]"""
    model = root / name
    path = model / (name + ".py")
    spec = model / "Plate.json"
    check(
        sha256_file(path) == identity["python"]
        and sha256_file(spec) == identity["spec"],
        "source no longer matches review",
    )
    data = json.loads(spec.read_bytes())
    analysis = model / "analysis"
    complete = json.loads((analysis / "complete.json").read_bytes())
    check(
        data["model"] == identity["model"] == complete["model_sha256"]
        and data["layout"] == complete["layout"] == name,
        "wrong model",
    )
    script = path.read_text(encoding="utf8")
    a, b = (
        _corners(
            _profile(
                script.split("def _structure_" + case + "(")[1].split("\ndef ")[0],
                data["wall_nodes"],
            )
        )
        for case in ("gravity", "sls")
    )
    check(a == b, "mismatched SLS mesh")
    files = sorted(analysis.glob("*_domain.npz"))
    expected = {"gravity", "ULS_gravity", "uls_preload", "sls_preload"}
    for state in ("uls", "sls"):
        with (analysis / (state + "_static.csv")).open(encoding="utf-8-sig") as f:
            expected.update(r["case"] for r in csv.DictReader(f))
    cases = [f.stem.removesuffix("_domain") for f in files]
    check(len(cases) == 36 and set(cases) == expected, "incomplete P25 static set")
    errors = []
    required = np.array([r[3:6] for r in a])
    for file in files:
        with np.load(file, allow_pickle=False) as response:
            nodes, u = response["nodes"], response["displacements"]
            order = np.argsort(nodes)
            ix = order[np.searchsorted(nodes[order], required)]
            check(
                len(np.unique(nodes)) == len(nodes)
                and np.array_equal(nodes[ix], required)
                and u.shape == (len(nodes), 6)
                and np.isfinite(u).all(),
                "nodal response",
            )
            errors.append(edge_error(u, *ix.T))
    for i, (storey, x, y, *_) in enumerate(a):
        k = max(range(len(errors)), key=lambda j: errors[j][i])
        yield storey, x, y, cases[k], float(errors[k][i])


def shifted_lower(review):
    """Isolate the unchanged 2 m span and 19° angle with shorter development.

    The design remains open for joints, hooks, congestion and redistribution.
    [REF NBC 105:2025 Annex A §§4.3, 4.4.3, 5.5, 5.6, printed pp. 67–80]
    """
    from components.nbc105 import p25_roof
    from components.nbc105.r90_plate_detail import side_margin
    from components.nbc105.rc_section_design import bar_area, link_area
    from components.nbc105.reinforcement_design import diagonal_anchorage_mm

    with (review / "Diagonal_trial.csv").open(encoding="utf-8-sig") as f:
        headers = unique(csv.DictReader(f), "layout", "member")
    lower = [r for r in headers.values() if r["roof"] == "False"]
    check(
        len(lower) == 672
        and all(
            int(r["pairs"]) == 25
            and float(r["angle"]) == 19
            and math.isclose(float(r["provided_mm2"]), 14 * bar_area(36))
            for r in lower
        ),
        "lower trial changed",
    )
    anchor = diagonal_anchorage_mm(45, 25)
    area = 30 * bar_area(25)
    peak = max(float(r["needed_mm2"]) for r in lower) / area
    rad = math.radians(19)
    roof = p25_roof.shifted_dimensions()
    # Three overlapped links with rows 1–4, 4–7, 7–10 or five with
    # 1–3, 3–5, 5–7, 7–9, 8–10. Adjacent cells stagger by half a pitch.
    for hoop, pitch, cells, rows in ((10, 30, 3, 4), (8, 25, 5, 3)):
        width, height = 125 + 2 * hoop, 475 + 2 * hoop
        leg = 25 + 2 * hoop + (rows - 1) * 50
        ash = link_area(
            pitch, leg, (width + 80) * (height + 80), width * height, 45, 500
        )
        check(leg <= 300 and pitch <= min(100, 8 * 25, width / 4), "tie arrangement")
        yield {
            "status": "UNSOLVED",
            "diagonal": "30D25",
            "angle_deg": 19,
            "steel_mm2": area,
            "old_headers": len(lower),
            "old_peak_scaled": peak,
            "anchor_mm": anchor,
            "width_mm": width,
            "single_leaf_width_gap_mm": width - 600 / 2,
            "height_mm": height,
            "seat_mm": 1500
            - 40
            - 16
            - anchor * math.cos(rad)
            - height * math.sin(rad) / 2,
            "side_extra_mm": side_margin(92, width),
            "face_mm": 750 - 1000 * math.tan(rad) - height / (2 * math.cos(rad)) - 136,
            "link_mm": hoop,
            "cells": cells,
            "spacing_mm": pitch,
            "leg_mm": leg,
            "stagger_clear_mm": pitch / 2 - hoop,
            "link_use": ash / bar_area(hoop),
            "shifted_roof_seat_mm": roof["seat_mm"],
            "shifted_roof_spare_mm": roof["roof_mm"],
        }


def split_envelope():
    """Project the same 30 D25 bars across both leaves. No closed link claim.

    [REF NBC 105:2025 Annex A Fig. 5-1 section A–A p.80, §4.3 Eq. 4.3.3]
    """
    from components.nbc105.rc_section_design import bar_area, link_area

    lanes = [-110, 60, 160]
    both = sorted(lanes + [-v for v in lanes])
    radius = 25 / 2 + 8
    clear = min(b - a for a, b in itertools.pairwise(both)) - 25
    width = max(lanes) - min(lanes) + 2 * radius
    # Two overlapping cells on paper, each using the shared 60 mm lane.
    # The longer cell intersects the other diagonal's lanes near midspan.
    leg = 60 - (-110) + 2 * radius
    height = 491
    ash = link_area(25, leg, (width + 80) * (height + 80), width * height, 45, 500)
    return {
        "status": "SCHEMATIC ONLY",
        "rising_lanes_mm": " / ".join(map(str, lanes)),
        "falling_lanes_mm": " / ".join(str(-v) for v in lanes),
        "bars_per_lane": 10,
        "db_mm": 25,
        "link_mm": 8,
        "projected_width_mm": width,
        "figure_half_width_mm": 600 / 2,
        "centroid_offset_mm": sum(lanes) / len(lanes),
        "minimum_bar_clear_mm": clear,
        "plate_face_spare_mm": min(abs(v) for v in lanes) - radius - 12.5 - 25,
        "outer_spare_mm": 300 - 92 - max(abs(v) for v in lanes) - radius - 25,
        "longest_cell_mm": leg,
        "nominal_link_use": ash / bar_area(8),
        "link_closure": "OPEN",
        "stud_clashes": "UNCHECKED",
    }


def alternatives(review):
    """Estimate the isolated 2M/L change for the recorded governing end only.

    No assumption of unchanged design actions is carried into an analysis.
    [REF NBC 105:2025 Annex A §5.5, printed pp. 78–80, and docs/source/components/nbc105/p25_coupling.py.md]
    """
    from components.nbc105 import p25_roof
    from components.nbc105.rc_section_design import diagonal_steel_mm2

    with (review / "Diagonal_trial.csv").open(encoding="utf-8-sig") as f:
        beams = unique(csv.DictReader(f), "layout", "member")
    check(len(beams) == 700, "missing governing header actions")
    for outer, span in [(2000, 2000), (2500, 2000), (2400, 1600), (2500, 1500)]:
        row = option(outer, span)
        available = min(outer, row["centre_mm"] / 2)
        row["roof_D32_seat_mm"] = p25_roof.dimensions()["seat_mm"] + available - 2000
        row["width_change_per_opening_mm"] = span - 2000
        row["trim_development_spare_mm"] = available - 40 - 16 - 18 - 1296
        row["lower_face_margin_mm"] = cage(False)["face_reserve_mm"] + (
            2000 - span
        ) / 2 * math.tan(math.radians(19))
        row["roof_D32_height_spare_mm"] = p25_roof.dimensions()["roof_mm"] + (
            2000 - span
        ) / 2 * math.tan(p25_roof.RAD)
        uses = []
        for b in beams.values():
            equivalent = max(float(b["shear_kN"]), 2000 * float(b["moment_kNm"]) / span)
            area = diagonal_steel_mm2(
                equivalent, float(b["axial_kN"]), fy=500, angle_deg=float(b["angle"])
            )
            use = float(area / float(b["provided_mm2"]))
            check(
                math.isfinite(use)
                and (span != 2000 or math.isclose(use, float(b["use"]))),
                "governing header use",
            )
            uses.append(use)
        yield dict(
            row,
            frozen_governing_flags=sum(v > 1 for v in uses),
            frozen_governing_peak=max(uses),
        )


def inspect(review):
    """A private sealed P25 review and its batch are read only. [REF docs/source/components/nbc105/p25_piers.py.md]"""
    snapshot = json.loads((review / "Snapshot.json").read_bytes())
    for key in [*INPUTS, "Diagonal_trial"]:
        file = key + ".csv"
        check(snapshot["files"][file] == sha256_file(review / file), f"modified {file}")
    data = tables(review)
    summaries, locations = [], []
    for name in LAYOUTS:
        identity = snapshot["study"][name]
        corners = {
            (level, x, y): (case, err)
            for level, x, y, case, err in mesh(review.parent, name, identity)
        }
        for level in range(1, 26):
            bottom = (level - 1) * 38
            for x, (a, b) in zip(WEB_X, X_RUNS, strict=True):
                web = f"Y{x}_Z{bottom / 10:g}-{(bottom + 38) / 10:g}_X6-12"
                check(data[name, web]["length_mm"] == 6000, "Y return length")
                for y in ARM_Y:
                    member = f"X{y}_Z{bottom / 10:g}-{(bottom + 23) / 10:g}_X{a}-{b}"
                    arm = data[name, member]
                    check(arm["length_mm"] == 1000 * (b - a), "X length")
                    if x == 12:
                        continue
                    case, err = corners[level, x, y]
                    left, right = (8500, 10000) if x == 6 else (14000, 15500)
                    locations.append(
                        dict(
                            layout=name,
                            storey=level,
                            arm=member,
                            web=web,
                            section=f"{name}-L{level}-U{x}",
                            Y_m=y,
                            local_L_over_t=2000 / 600,
                            local_status="SHORT",
                            **arm,
                            shared_edge_peak_mm=err,
                            static_sample=case,
                            trial_opening_x0_mm=left,
                            trial_opening_x1_mm=right,
                            shifted_opening_x0_mm=8500 if x == 6 else 13500,
                            shifted_opening_x1_mm=10500 if x == 6 else 15500,
                            shifted_outer_zone_mm=500,
                            shifted_centre_zone_mm=600,
                            shifted_min_L_over_t=2500 / 600,
                            trial_bottom_mm=bottom * 100,
                            trial_head_mm=bottom * 100 + 2300,
                            trial_status="UNSOLVED",
                        )
                    )
        subset = [v for (layout, _), v in data.items() if layout == name]
        summaries.append(
            dict(
                layout=name,
                U_sections=len(corners) // 2,
                I_sections=25,
                local_short=len(corners),
                corner_samples=len(corners) * 36,
                max_edge_error_mm=max(err for _, err in corners.values()),
                gross_minimum_increases=sum(v["gross_lifts"] for v in subset),
                mesh_flags=sum(v["steel_flags"] for v in subset),
                **{
                    k + "_peak_MPa": max(v[k + "_MPa"] for v in subset) for k in METHODS
                },
                model_sha256=identity["model"],
                script_sha256=identity["python"],
            )
        )
    return summaries, locations, list(alternatives(review))


def plan_svg(outer, opening):
    """A horizontal cut through the openings in mm. Each Y web is drawn once. [REF docs/source/components/nbc105/p25_piers.py.md]"""
    start, end = 100 + outer / 20, 100 + (outer + opening) / 20
    return f"""<svg viewBox="0 0 800 415" role="img" aria-label="Plan at an opening with two U sections and a central I section">
    <g fill="none" stroke-linejoin="miter" stroke-width="30">
      <path stroke="#007672" d="M{start} 60 H100 V360 H{start} M{800 - start} 60 H700 V360 H{800 - start}"/>
      <path stroke="#214c77" d="M{end} 60 H{800 - end} M400 60 V360 M{end} 360 H{800 - end}"/>
    </g><g fill="none" stroke="#ffc365" stroke-width="2">
      <path d="M{start} 60 H100 V360 H{start} M{800 - start} 60 H700 V360 H{800 - start}"/>
      <path d="M{end} 60 H{800 - end} M400 60 V360 M{end} 360 H{800 - end}"/>
    </g>
    <g text-anchor="middle" fill="#16344a" font-family="Arial" font-size="23">
    <text x="{(start + 100) / 2}" y="30">{outer}</text><text x="400" y="30">{12000 - 2 * (outer + opening)}</text>
    <text x="{(1500 - start) / 2}" y="30">{outer}</text>
    <text x="{(start + end) / 2}" y="67">{opening}</text><text x="{800 - (start + end) / 2}" y="67">{opening}</text>
    <text x="240" y="213">U · X6</text><text x="550" y="213">U · X18</text>
    <text x="400" y="401">I · X12</text><text x="48" y="213" transform="rotate(-90 48 213)">6000</text>
    </g></svg>"""


def page(summaries, locations, options, shifted):
    """Page with the plans, the proportion table and the opening options. [REF docs/source/components/nbc105/p25_piers.py.md]"""
    split = split_envelope()
    cells = "".join(
        f"""<tr><td>{r["outer_mm"]} / {r["centre_mm"]} / {r["outer_mm"]}</td>
      <td>{r["opening_mm"]}</td><td>{r["min_local_ratio"]:.3f}</td><td>{r["length_flags"]}</td>
      <td>{r["lower_seat_margin_mm"]:+.1f}</td><td>{r["roof_D32_seat_mm"]:+.1f}</td>
      <td>{r["frozen_governing_flags"]}</td></tr>"""
        for r in options
    )
    peak = max(locations, key=lambda r: r["shared_edge_peak_mm"])
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>P25 | Pier returns</title>
<style>
body{{max-width:1050px;padding:1rem;margin:auto;font:17px/1.5 Segoe UI,Arial,sans-serif;color:#16344a}}
h1,h2{{line-height:1.15}} h2{{margin-top:1.6em}} a{{color:#006a67}} nav a{{margin-right:1em}}
.plans{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(375px,100%),1fr));gap:1em}}
figure{{margin:0;padding:1em;background:#f1f6f9;border-radius:8px}}svg{{display:block;width:100%}}
table{{border-collapse:collapse;width:100%;white-space:nowrap}}th,td{{text-align:right;border-bottom:1px solid #d5e0e6;padding:.5em}}
td:first-child,th:first-child{{text-align:left}}th{{background:#143951;color:white}}tr:first-child td{{background:#ecf4f7}}
.note{{background:#fff4df;border-left:4px solid #ca7d00;padding:1em}}.wide{{overflow:auto}}</style>
<nav><a href="../../P25.html">P25 review</a><a href="Layouts.csv">Layout checks</a>
<a href="Locations.csv">700 locations</a><a href="Options.csv">Opening options</a></nav>
<h1>How to count the short wall segments</h1>
<p>At each opening level, the two outer U sections share four X arms between them.
The centre section is I-shaped. Each of the three connecting Y webs is counted once.
Amber lines mark the 25 mm plate axis. Plan dimensions are in mm.</p>
<div class="plans"><figure>{plan_svg(2000, 2000)}<figcaption><b>Analysed geometry</b> · 2,000 mm openings</figcaption></figure>
<figure>{plan_svg(2500, 1500)}<figcaption><b>Unsolved option</b> · 1,500 mm openings</figcaption></figure></div>
<p class="note"><b>Classification stays open.</b> Each outer arm gives 2,000 / 600 = 3.333 against 4.
Including 300 mm to the far web face gives only 3.833. The longer centreline dimension of each
connected section is 6,000 mm, giving 10 if the section is accepted as one nonplanar wall.
That interpretation needs independent review of the entire section and force transfer. The 12 m
line length cannot replace the local shear depth.</p>
<h2>What the model shows</h2>
<p>Across seven layouts and 25 storeys the check identified 350 U sections and 175 I sections.
The outer arms share floor nodes with their webs. The opening heads use embedded edge constraints.
In 25,200 static comparisons the largest translation difference from linear edge interpolation is
{peak["shared_edge_peak_mm"]:.4f} mm at {peak["layout"]} storey {peak["storey"]} ({peak["static_sample"]}).
This is a numerical constraint diagnostic. It cannot establish plate bond, stud capacity or monolithic behaviour.</p>
<p>The gross minimum for horizontal steel is 150 mm² at 100 mm spacing. It raises
{sum(r["gross_minimum_increases"] for r in summaries):,} of 4,725 net shear requirements.
Two D20 bars provide 628.32 mm². There are {sum(r["mesh_flags"] for r in summaries)} horizontal steel flags.
The retained shear stresses use 575 mm of concrete and 0.8 times each local length.</p>
<h2>Changing the openings</h2>
<p>Only the first row has solved forces. Seat margins include inclined cage projection, 40 mm cover and a 16 mm
link allowance. The lower cage is 14 D36 and the roof comparison uses the separate D32 proposal.
The final column isolates the change in 2M/L with original forces, original lower D36 and roof D25 cages
and one previously governing end per beam. It cannot predict the result of a new analysis.</p>
<div class="wide"><table><thead><tr><th>Piers, mm</th><th>Opening, mm</th><th>Min L/t</th><th>Short</th>
<th>Lower, mm</th><th>Roof, mm</th><th>2M/L flags</th></tr></thead><tbody>{cells}</tbody></table></div>
<p>Narrowing to 1,600 mm reaches the geometric
minimum exactly. A 1,500 mm opening leaves 100 mm of length reserve, requires 500 mm end zones where
boundaries are triggered, and adds 69 m³ of gross wall volume per layout. Steel occupies 4.75 m³ more
within the revised member volumes. Shorter spans require new diagonal and trim checks.</p>
<h2>Can the 2 m width be kept?</h2>
<div class="plans"><figure>{plan_svg(2500, 2000)}<figcaption><b>Unsolved option</b> · each opening moves inward by 500 mm</figcaption></figure>
<div><p>At X = 8.5–10.5 and 13.5–15.5 m the shortest arm is 2,500 mm.
All 700 local proportions reach 4.167, but the central pier now offers only 1,500 mm per seat.
Existing D36 lower anchors and proposed D32 roof anchors exceed that space.</p>
<p><a href="Shifted.csv">Alternative cages</a> use 30 D25 per lower diagonal at 19° and
the separate 36 D20 roof trial. Their longitudinal seat reserves are at least
{min(r["seat_mm"] for r in shifted):.1f} mm below the roof and {shifted[0]["shifted_roof_seat_mm"]:.1f} mm at the roof.</p></div></div>
<p>The lower peak would be {shifted[0]["old_peak_scaled"]:.4f} if the old forces remained unchanged.
The staggered links leave just 4.5–5 mm between adjacent crossing layers and 0.5–4.5 mm beyond the transverse
allowances. These details are congested. Verify hook fit, concrete placement, stud conflicts, collector
forces and revised 500 / 600 mm end zones before relying on the proposal.</p>
<p class="note"><b>Width and confinement remain open.</b> Section A–A of NBC Fig. 5-1 marks
half the beam width (300 mm). The 140 mm lower reference and both 141–145 mm single-leaf trials
are narrower. A <a href="Split.csv">split layout</a> projects to {split["projected_width_mm"]:g} mm
across both leaves, with a {split["centroid_offset_mm"]:.1f} mm eccentricity per diagonal.
No closed link path around the crossing bars or through the anchorage zone has been established.
Do not route a hoop through the plate or assume these separate bar rows act as one confined group.</p>
<p>
Preserve the original openings until the architecture, forces, reinforcement, plate connections,
mesh and seismic weight have been verified for a replacement.</p>
<p><a href="https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=99">NBC 105:2025</a>,
Annex A pp. 55, 74 and 76–79, §§5.1–5.6 ·
<a href="https://openseesdocumentation.readthedocs.io/en/latest/user/manual/model/elements/ASDEmbeddedNodeElement.html">OpenSees embedded node reference</a></p></html>"""


def write(review, target=None):
    """Write only the compact, derived audit below Details/Piers. Preserve the sealed review. [REF docs/source/components/nbc105/p25_piers.py.md]"""
    review = Path(review)
    summaries, locations, options = inspect(review)
    shifted = list(shifted_lower(review))
    out = (Path(target) if target else review) / "Details" / "Piers"
    out.mkdir(parents=True, exist_ok=True)
    for key, rows in [
        ("Layouts", summaries),
        ("Locations", locations),
        ("Options", options),
        ("Shifted", shifted),
        ("Split", [split_envelope()]),
    ]:
        with (out / (key + ".csv")).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    index = out / "index.html"
    index.write_text(
        page(summaries, locations, options, shifted), encoding="utf-8", newline="\n"
    )
    return index


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("--target", type=Path)
    args = parser.parse_args()
    print(write(args.review, args.target))
