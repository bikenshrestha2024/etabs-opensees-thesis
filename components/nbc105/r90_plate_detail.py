"""R90 reference cage envelopes around a centred 25 mm plate, millimetres and MPa.

Reads plated or retained explicit-beam reports. No solver, model writes or approval.
[REF docs/validation/R90_PLATE_DETAIL.md]
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import UTC, datetime
from pathlib import Path

from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd
from components.nbc105.r90_checks import opening_requirements
from components.nbc105.r90_fixed_detail import (
    pier_geometry,
    snapshot,
    yielding_length_mm,
)
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case
from components.validation.report_folder import TOGETHER, reports_root

# The 25 mm allowance is a project sensitivity, not a code minimum or a stud length.
PLATE = 25
RESERVE = 25
HALF = (600 - PLATE) / 2
COVER = 40
TIE = 16
JAMB = 32
TRIM = 40


def side_margin(wall_face, width):
    """Residual across one concrete leaf after two stand-offs on the anchorage path. [REF docs/source/components/nbc105/r90_plate_detail.py.md]"""
    return HALF - max(wall_face, COVER + TIE + JAMB) - width - 2 * RESERVE


def cage(roof, *, rise_mm=None):
    """Two isolated diagonal groups, one on each side at the jambs, no steel over the void.

    [REF NBC 105:2025 Annex A §4.3 Eq. 4.3.3, printed p. 68, §4.4.3 Table 4.3, p. 74, §5.5 and Fig. 5-1, pp. 78–80]
    """
    db, count, angle = (20, 30, 10.25) if roof else (36, 14, 19.0)
    if rise_mm is not None:
        angle = math.degrees(math.atan(rise_mm / 2000))
    # Reserve one trim row and a full clear diameter inside it before projecting the cage.
    offset = COVER + TIE + 2 * TRIM
    width = side_margin(92, 0)
    (geometry,) = rc.diagonal_groups(
        db,
        count,
        width_limit=width,
        depth=1500 - 2 * (offset - COVER),
        span=2000,
        fck=45,
        fy=500,
        steepest=angle,
    )
    rad, across, deep, wide, high, ash, pitch, leg, sets = geometry
    length = rd.diagonal_anchorage_mm(45, db)
    if (
        not math.isclose(math.degrees(rad), angle)
        or leg > 300
        or pitch > 100
        or ash > rc.bar_area(TIE)
    ):
        raise ValueError("Review changed diagonal or confining link")
    # At a wall face use the inclined intersection depth. Include full straight
    # development in the roof projection and check against a 2 m shared seat.
    edge = 750 - 1000 * math.tan(rad) - high / (2 * math.cos(rad))
    seat = 2000 - COVER - TIE - length * math.cos(rad) - high * math.sin(rad) / 2
    extension = rd.diagonal_anchorage_mm(45, TRIM) / 1.5
    return {
        "diagonal_count": count,
        "db_mm": db,
        "angle_deg": angle,
        "across": across,
        "deep": deep,
        "width_mm": wide,
        "height_mm": high,
        "hoop_mm": TIE,
        "sets": sets,
        "hoop_pitch_mm": pitch,
        "leg_mm": leg,
        "ash_required_mm2": ash,
        "anchor_mm": length,
        "face_reserve_mm": edge - offset,
        "seat_reserve_mm": seat,
        "roof_reserve_mm": edge - offset - length * math.sin(rad),
        "crosses_trim_zone": edge
        - min(length * math.sin(rad), extension * math.tan(rad))
        < COVER + TIE + TRIM,
    }


def roof_split(*, rise_mm=None):
    """Narrow roof-only pair behind two D36 rows and the D32 jamb line.

    [REF NBC 105:2025 Annex A §4.3, printed pp. 67–70, Table 4.3, p. 74, §§5.5–5.6, pp. 78–80]
    """
    db, across, deep = 25, 3, 8
    hoop, pitch, angle = 12, 30, 8.25
    if rise_mm is not None:
        angle = math.degrees(math.atan(rise_mm / 2000))
    wide, high = (2 * hoop + db + 2 * db * (n - 1) for n in (across, deep))
    # Two links overlap at the centre. The longer one encloses five rows.
    leg = 2 * hoop + db + 2 * db * (deep // 2)
    ash = rc.link_area(pitch, leg, (wide + 80) * (high + 80), wide * high, 45, 500)
    if leg > 300 or ash > rc.bar_area(hoop):
        raise ValueError("Review roof confinement")
    length = rd.diagonal_anchorage_mm(45, db)
    reserve = COVER + TIE + 4 * 36
    rad = math.radians(angle)
    edge = 750 - 1000 * math.tan(rad) - high / (2 * math.cos(rad))
    return {
        "diagonal_count": across * deep,
        "db_mm": db,
        "angle_deg": angle,
        "across": across,
        "deep": deep,
        "width_mm": wide,
        "height_mm": high,
        "hoop_mm": hoop,
        "sets": 2,
        "hoop_pitch_mm": pitch,
        "leg_mm": leg,
        "ash_required_mm2": ash,
        "anchor_mm": length,
        "face_reserve_mm": edge - reserve,
        "seat_reserve_mm": 2000
        - COVER
        - TIE
        - length * math.cos(rad)
        - high * math.sin(rad) / 2,
        "roof_reserve_mm": edge - reserve - length * math.sin(rad),
        "crosses_trim_zone": edge - length * math.sin(rad) < reserve - 36,
    }


def opening(b, saved, walls, previous_roof, *, split=False):
    """Geometric dimensions separately from the unplated reference-force screen.

    [REF NBC 105:2025 Annex A §§5.5–5.6, pp. 78–80]
    """
    if any(
        not math.isclose(b[k], value)
        for k, value in (
            ("thickness_m", 0.6),
            ("depth_m", 1.5),
            ("span_m", 2.0),
            ("fck_MPa", 45),
        )
    ):
        raise ValueError("Unexpected header geometry or concrete")
    roof = math.isclose(b["z_m"], 93.5)
    if roof != (previous_roof is not None) or min(b["seat_lengths_mm"]) < 2000 - 1e-6:
        raise ValueError("Check roof identity and half-seat")
    if roof:
        old_width = float(previous_roof["cage_width_mm"])
    else:
        old_db = float(saved["diagonal_db_mm"])
        old_width = (
            2 * float(saved["hoop_mm"])
            + old_db
            + (int(saved["across"]) - 1) * (old_db + max(old_db, 25))
        )
    wall_face = b["wall_bar_face_mm"]
    if split and not roof:
        raise ValueError("Split row trial is restricted to roof beams")
    c = roof_split() if split else cage(roof)
    lateral = side_margin(wall_face, c["width_mm"])
    # Three adjacent D40 bars in each leaf, centre pitch 80. Keep the centreline clear.
    trim = opening_requirements(b, walls)
    bar = 36 if split else TRIM
    trim_area = (8 if split else 6) * rc.bar_area(bar)
    jamb_area = 8 * rc.bar_area(JAMB)
    free = (
        side_margin(wall_face, 3 * bar)
        if split
        else HALF - COVER - TIE - 5 * bar - RESERVE
    )
    # A D40 starting against the outer link intersects a vertical jamb
    # bar on the same line. Moving it behind the jamb leaves too little
    # width for all three bars. Two layers put two D36s per leaf per row.
    path_margin = side_margin(wall_face, (3 if split else 5) * bar)
    bypass = (
        side_margin(wall_face, c["width_mm"] + bar) if c["crosses_trim_zone"] else None
    )
    length = rd.diagonal_anchorage_mm(45, bar) / 1.5
    seat = 2000 - COVER - TIE - bar / 2
    margins = [free, lateral, c["face_reserve_mm"], c["seat_reserve_mm"], seat - length]
    if roof:
        margins.append(c["roof_reserve_mm"])
    # Full unplated common-envelope components, including abs(N), are a
    # sensitivity. They must never be relabelled as plated combination demands.
    required = float(
        rc.diagonal_steel_mm2(
            max(b["design_shear_kN"], 2 * b["M_kNm"] / b["span_m"]),
            b["N_kN"],
            fy=500,
            angle_deg=c["angle_deg"],
        )
    )
    if not math.isfinite(required) or required < 0:
        raise ValueError("Invalid reference forces")
    return dict(
        member=b["beam"],
        roof=roof,
        saved_margin_mm=side_margin(wall_face, old_width),
        trial_margin_mm=lateral,
        trim_margin_mm=free,
        trim_bar_mm=bar,
        trim_rows=2 if split else 1,
        trim_behind_jamb_margin_mm=path_margin,
        trim_bypass_margin_mm=bypass,
        isolated_strip_clear=min(margins + [path_margin]) >= 0 and bypass is None,
        trim_each_mm2=trim_area,
        trim_need_mm2=trim["horizontal_each_edge_mm2"],
        jamb_each_mm2=jamb_area,
        jamb_need_mm2=trim["vertical_each_jamb_mm2"],
        trim_ld_mm=length,
        trim_IS_extra_margin_mm=seat - yielding_length_mm(45, 500, bar),
        opening_area_screen=(
            trim["horizontal_each_edge_mm2"]
            <= trim_area
            <= float(saved["face_limit_mm2"])
            and jamb_area >= trim["vertical_each_jamb_mm2"]
        ),
        dimensions_only=min(margins) >= 0,
        unplated_reference_use=required
        / (c["diagonal_count"] * rc.bar_area(c["db_mm"])),
        **c,
    )


def offset_trim(header, wall_face):
    """Test a continuous side change inside the unplated span, without strength credit.

    [REF NBC 105:2025 Annex A §5.6, printed pp. 79–80] [REF docs/validation/R90_PLATE_DETAIL.md]
    This geometry alternative requires independent restraint and eccentricity design.
    """
    if header["roof"] or header["db_mm"] != 36:
        raise ValueError("Only for the nonroof D36 sensitivity")
    bar = 36
    # Top trim travels on the low diagonal side. Bottom trim mirrors it.
    # Two columns of four bars. Opposite-curvature bends offset inside the void span.
    width, depth = 3 * bar, 7 * bar
    radius, run = 450.0, 700.0
    shift = PLATE + 2 * RESERVE + width
    low, high = 0.0, math.asin(run / (2 * radius))
    for _ in range(48):
        bend = (low + high) / 2
        tangent = (run - 2 * radius * math.sin(bend)) / math.cos(bend)
        if 2 * radius * (1 - math.cos(bend)) + tangent * math.sin(bend) < shift:
            low = bend
        else:
            high = bend
    # Use concentric arcs with the two bar axes spaced 72 mm. Include the
    # outer bar's axial projection and half its diameter at the bend.
    half = run / 2 + bar * math.sin(bend) + bar / 2
    angle = math.radians(header["angle_deg"])
    vertical = (
        750
        - half * math.tan(angle)
        - header["height_mm"] / (2 * math.cos(angle))
        - (COVER + TIE + depth + bar)
    )
    return {
        "member": header["member"],
        "trim_bar_mm": bar,
        "trim_count": 8,
        "trim_mm2": 8 * rc.bar_area(bar),
        "trim_need_mm2": header["trim_need_mm2"],
        "side_margin_mm": side_margin(wall_face, width),
        "transverse_shift_mm": shift,
        "span_transition_mm": run,
        "min_radius_mm": radius - bar,
        "angle_deg": math.degrees(bend),
        "tangent_mm": tangent,
        "vertical_reserve_mm": vertical,
        "trim_ld_mm": rd.diagonal_anchorage_mm(45, bar) / 1.5,
        "additional_IS_margin_mm": 2000
        - COVER
        - TIE
        - bar / 2
        - yielding_length_mm(45, 500, bar),
        "review": "OPEN - asymmetric trim, bend forces, end confinement, adjacent cages and sill",
    }


def boundary(w):
    """Check both ratio conventions and split ties without claiming composite resistance.

    [REF NBC 105:2025 Annex A §4.3, printed pp. 67–70, §5.1, p. 76, §5.3, p. 78] [REF AISC 341-22 §H6.5c]
    """
    zone = w["end_zone_mm"]
    if (
        w["thickness_mm"] != 600
        or w["fck_MPa"] != 45
        or zone not in (400, 800, 1200)
        or not math.isclose(zone, 0.2 * w["length_mm"])
    ):
        raise ValueError("Review R90 end geometry")
    count, db = w["end_bars"]
    area = count * rc.bar_area(db)
    if [count, db] == [12 * zone / 400, 32]:
        mixed = (10 * rc.bar_area(32) + 2 * rc.bar_area(28)) * zone / 400
    elif [count, db] == [18 * zone / 400, 16]:
        mixed = area
    else:
        raise ValueError("Unknown retained boundary cage")
    # Two independent concrete leaves. Area enclosed by their outer links only.
    leaf = HALF - COVER - RESERVE
    gross = zone * 600
    pitch = 75
    # Proposed overlapping cells limit the long link dimension to the leaf depth.
    ash = rc.link_area(pitch, leaf, gross, 2 * leaf * (zone - 2 * COVER), 45, 500)
    mesh = True
    for key in ("web_bars", "horizontal_bars"):
        diameter, spacing = w[key]
        mesh &= (
            0 < diameter <= 60
            and 0 < spacing <= min(450, w["length_mm"] / 5)
            and 2 * rc.bar_area(diameter) / (600 * spacing) >= 0.0025
        )
    return dict(
        **pier_geometry(w),
        saved_pct=100 * area / gross,
        mixed_gross_pct=100 * mixed / gross,
        mixed_net_pct=100 * mixed / (zone * (600 - PLATE)),
        mesh_screen=mesh,
        split_ash_required_mm2=ash,
        split_outer_mm=leaf,
        split_tie_mm=TIE,
        pitch_mm=pitch,
        split_tie_area_screen=(
            leaf <= 300
            and ash <= rc.bar_area(TIE)
            and pitch <= min(100, 8 * min(db, 28), min(zone, 600) / 4)
        ),
    )


def paired_header(header, trial):
    """Match plated same-end demand to the exact cage and discard unplated force use. [REF docs/source/components/nbc105/r90_plate_detail.py.md]"""
    matches = (
        header["member"] == trial["member"]
        and str(header["roof"]) == trial["roof"]
        and int(trial["count"]) == header["diagonal_count"]
        and float(trial["db_mm"]) == header["db_mm"]
        and math.isclose(float(trial["angle"]), header["angle_deg"])
    )
    use = float(trial["use"])
    if not matches or not math.isfinite(use) or use < 0:
        raise ValueError("Invalid plated diagonal trial or cage mismatch")
    fields = {k: v for k, v in header.items() if k != "unplated_reference_use"}
    return dict(**fields, plated_pair_use=use, plated_force_only=use <= 1)


def beam_flag(row, design):
    """Compare rejected capacity-shear trial against all retained beam zones. [REF docs/source/components/nbc105/r90_plate_detail.py.md]"""
    sections = [x["hoops"] for x in design["beams"] if x["beam"] == row["member"]]
    if not sections:
        raise ValueError("Missing retained beam sections")
    ratio = max(h["use"] for h in sections)
    stress = max(h["stress_MPa"] for h in sections)
    if not math.isclose(ratio, float(row["retained_hoop_use"])):
        raise ValueError("Different retained beam schedule")
    within = all(
        not h["reason"] and h["use"] <= 1 and h["stress_MPa"] <= h["stress_limit_MPa"]
        for h in sections
    )
    return {
        "member": row["member"],
        "trial_MPa": float(row["trial_MPa"]),
        "limit_MPa": float(row["limit_MPa"]),
        "retained_peak_MPa": stress,
        "retained_hoop_use": ratio,
        "retained_shear_screen": within,
        "decision": row["decision"],
        "scope": "Capacity shear only. Separate Annex B review.",
    }


def joint(row, design, connections):
    """Rebuild retained joint tension and compare trial ties separately.

    [REF NBC 105:2025 Annex A §§4.3, 4.4.1.1–3, pp. 67–72]
    """
    node = int(row["node"])
    (j,) = [
        x
        for x in design["joints"]
        if x["node"] == node and x["direction"] == row["direction"]
    ]
    (col,) = [
        x
        for x in design["columns"]
        if all(math.isclose(x[k], j[k]) for k in ("x_m", "y_m", "z_m"))
    ]
    link = col["hoops"]
    pitch = link["spacing_mm"]
    provided = math.floor(1000 / pitch) * link["legs"] * rc.bar_area(link["hoop_mm"])
    sides = connections[node]["XY".index(j["direction"])]
    if len(sides) != 2 or set(row["beams"].split(" / ")) != {
        b["beam"] for b in sides.values()
    }:
        raise ValueError("Joint has different adjoining beams")
    # Count both beam side faces in both directions of loading. No column shear credit.
    side = sum(2 * b["side"][0] * rc.bar_area(b["side"][1]) for b in sides.values())
    steel = max(
        sum(
            rc.Face(*b["top" if k == sign else "bottom"]).area for k, b in sides.items()
        )
        for sign in (-1, 1)
    )
    req = max(0, 1.25 * (steel + side) - j["joint_strength_kN"] * 1000 / 500)
    alt_req = float(row["rejected_trial_face_mm2"]) + 1.25 * side
    alt_pitch = float(row["pitch_mm"])
    alt_area = (
        math.floor(1000 / alt_pitch)
        * int(row["legs"])
        * rc.bar_area(float(row["db_mm"]))
    )
    if not all(
        math.isclose(calc, float(row[k]))
        for k, calc in (
            ("retained_required_mm2", req),
            ("trial_incl_sides_mm2", alt_req),
            ("provided_mm2", alt_area),
        )
    ):
        raise ValueError("Different trial joint or retained steel")
    return {
        "node": node,
        "direction": j["direction"],
        "required_mm2": req,
        "provided_mm2": provided,
        "trial_required_mm2": alt_req,
        "trial_links_mm2": alt_area,
        "trial_link_area_only": alt_area >= max(req, alt_req, provided),
        "retained_hierarchy": j["ratio"] >= j["needed"],
        "scope": "Common bars, zero column shear credit. Trial steel remains separate.",
        "retained_area_screen": (
            math.isclose(provided, float(row["saved_mm2"]))
            and provided >= req
            and link["ash_provided_mm2"] >= link["ash_needed_mm2"]
            and link["link_mm"] <= 300
            and pitch <= min(100, 8 * col["bar_mm"], col["size_mm"] / 4)
        ),
    }


def audit(root, folder=None):
    """Use the caller's plated CSVs before sealing, or the sealed unplated reference. [REF docs/source/components/nbc105/r90_plate_detail.py.md]"""
    root = Path(root)
    plated = folder is not None
    source = (
        f"{Path(folder).parent.name} plated review" if plated else "Unplated reference"
    )
    tables = {
        key: []
        for key in (
            "Headers",
            "Piers",
            "Joints",
            "Roof_split",
            "Trim_offset",
            "Beam_flags",
        )
    }
    for i in range(7):
        name = f"M{i}"
        case = load_case(root / name)
        if plated:
            base = Path(folder)
        else:
            report = snapshot(case, beam=True)
            if not report:
                raise ValueError(f"Missing matching explicit beam report for {name}")
            base = Path(report["page"]).parent
        design = rd.latest_design(case.root, case.model_sha256)
        m = json.loads(design.read_bytes())
        if m["steel_fy_MPa"] != 500 or m["cover_mm"]["WALL"] != COVER:
            raise ValueError("Unexpected steel grade or cover")

        def rows(file, base=base, layout=name):
            with (base / f"{file}.csv").open(encoding="utf-8-sig") as f:
                return [
                    x for x in csv.DictReader(f) if x.get("layout", layout) == layout
                ]

        def keyed(file, count, reader=rows):
            data = reader(file)
            result = {x["member"]: x for x in data}
            if len(result) != count or len(data) != count:
                raise ValueError(f"Missing or duplicate {file} rows")
            return result

        saved = keyed("Schedule", 100)
        roofs = keyed("Roof_option", 4)
        expected = {
            (r["node"], r["direction"])
            for r in rows("Joint_detail")
            if r["steel_screen"] == "REVIEW"
        }
        joints = rows("Joint_option") if expected else []
        beam_reviews = [x for x in rows("Beam_detail") if x["capacity_shear"] == "FLAG"]
        decisions = rows("Beam_decision") if beam_reviews else []
        if sorted(x["member"] for x in decisions) != sorted(
            x["member"] for x in beam_reviews
        ):
            raise ValueError("Differing beam decision and capacity-shear flags")

        beams, walls = m["coupling_beams"], m["walls"]
        if (
            len(joints) != len(expected)
            or {(j["node"], j["direction"]) for j in joints} != expected
            or len(beams) != 100
            or len(walls) != 225
            or {b["beam"] for b in beams} != saved.keys()
            or len({w["pier"] for w in walls}) != 225
        ):
            raise ValueError("Incomplete study rows")
        if plated:
            (record,) = rows("Coverage")
            if int(record["plate_shells"]) <= 0 or int(
                record["COUPLING BEAM"]
            ) != 2 * len(beams):
                raise ValueError("Missing plate or explicit beam representation")
            trials = keyed("Diagonal_trial", 100)
        sha = sha256_file(design)
        headers = []
        roof_rows = []
        for beam in beams:
            key = beam["beam"]
            opt = roofs.get(key)
            header = opening(
                beam, saved[key], walls, opt, split=plated and opt is not None
            )
            if plated:
                header = paired_header(header, trials[key])
            headers.append(header)
            if opt:
                roof_rows.append(
                    header
                    if plated
                    else opening(beam, saved[key], walls, opt, split=True)
                )
        connections = rd._joints(case.payload, m["beams"])
        for key, items in (
            ("Headers", headers),
            (
                "Trim_offset",
                [
                    offset_trim(h, b["wall_bar_face_mm"])
                    for h, b in zip(headers, beams, strict=True)
                    if not h["roof"]
                ],
            ),
            ("Roof_split", roof_rows),
            ("Piers", [boundary(w) for w in walls]),
            ("Joints", [joint(x, m, connections) for x in joints]),
            ("Beam_flags", [beam_flag(x, m) for x in decisions]),
        ):
            tables[key].extend(
                dict(layout=name, source=source, design_sha256=sha, **x) for x in items
            )
    return {key: table for key, table in tables.items() if table}


def main():
    """Command line of the detail check. [REF docs/source/components/nbc105/r90_plate_detail.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument(
        "--plated-review", type=Path, help="Path to caller-verified P25 review CSVs"
    )
    args = parser.parse_args()
    root = args.study.resolve()
    tables = audit(root, args.plated_review)
    out = (
        reports_root(root / "M0")
        / TOGETHER
        / "Plate_detail"
        / datetime.now(UTC).strftime("%Y%m%d_%H%M%S_%f")
    )
    out.mkdir(parents=True, exist_ok=False)
    for title, table in tables.items():
        with (out / f"{title}.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=list(table[0]))
            writer.writeheader()
            writer.writerows(table)
    print(out)
    print(tables["Headers"][0]["source"], "Composite detailing review required.")


if __name__ == "__main__":
    main()
