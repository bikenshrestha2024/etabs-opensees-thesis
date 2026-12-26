"""P25 common coupling-beam proposal on saved paired actions, without changing the model.

[REF docs/source/components/nbc105/p25_coupling.py.md]
[REF NBC 105:2025 Annex A §§4.3, 4.4.3, 5.5–5.6, pp. 67–69, 74, 78–80]
"""

import math

import numpy as np

from components.nbc105 import r90_plate_detail as detail
from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd
from components.nbc105.r90_checks import longitudinal_limit, opening_requirements


def _forces(names, total, beam, cage):
    """Use the same magnitude envelope and flag tolerance as combination_checks.

    At each end compare the retained and proposed cages against the same vector.
    Split retained flags into direct shear, additional moment and added axial action.
    [REF NBC 105:2025 Annex A Eq. 5.5.2(b), p. 79]
    """
    if total.shape != (len(names), 2, 6) or not np.isfinite(total).all():
        raise ValueError("Missing or invalid coupling actions")
    v, n = rd.diagonal_forces(total, beam["span_m"])
    provided = beam["diagonal_provided_mm2"]
    count, db = beam["diagonal_bars"]
    if not math.isclose(provided, count * rc.bar_area(db)) or provided <= 0:
        raise ValueError("Retained diagonal steel does not match bar list")

    def required(shear, axial, angle):
        if not 0 < angle < 90:
            raise ValueError("Invalid diagonal angle")
        return rc.diagonal_steel_mm2(shear, axial, fy=500, angle_deg=angle)

    angle = beam["diagonal_angle_deg"]
    old = required(v, n, angle) / provided
    area = cage["diagonal_count"] * rc.bar_area(cage["db_mm"])
    need = required(v, n, cage["angle_deg"])
    new = need / area
    i, j = np.unravel_index(new.argmax(), new.shape)
    bound = 1 + 1e-9

    def flags(values):
        return values.max(axis=1) > bound

    direct = flags(required(total[..., 1], 0, angle) / provided)
    vm = flags(required(v, 0, angle) / provided)
    retained = flags(old)
    changed = flags(new)
    row = {
        "pairs": len(names),
        "saved_count": count,
        "saved_db_mm": db,
        "saved_angle_deg": angle,
        "saved_use": float(old.max()),
        "saved_case": names[int(old.argmax() // 2)],
        "saved_flags": int(retained.sum()),
        "saved_shear_flags": int(direct.sum()),
        "saved_moment_added": int((vm & ~direct).sum()),
        "saved_axial_added": int((retained & ~vm).sum()),
        "proposed_flags": int(changed.sum()),
        "introduced_flags": int((changed & ~retained).sum()),
        "use": float(new[i, j]),
        "case": names[i],
        "end": ("LEFT", "RIGHT")[j],
        "axial_kN": float(n[i, j]),
        "shear_kN": float(total[i, j, 1]),
        "moment_kNm": float(total[i, j, 4]),
        "equivalent_shear_kN": float(v[i, j]),
        "needed_mm2": float(need[i, j]),
        "provided_mm2": area,
    }
    groups = [
        "gravity" if key == "ULS_GRAVITY" else "_".join(key.lower().split("_")[:2])
        for key in names
    ]
    expected = {"gravity": 1, "esm_uls": 8, "esm_sls": 4, "mrsm_uls": 8, "mrsm_sls": 4}
    if (
        len(names) != len(set(names))
        or {k: groups.count(k) for k in set(groups)} != expected
    ):
        raise ValueError("Expected gravity and 24 unique ESM/MRSM pairs")
    for group in expected:
        at = np.asarray(groups) == group
        row[group + "_saved_flags"] = int(retained[at].sum())
        row[group + "_flags"] = int(changed[at].sum())
        row[group + "_use"] = float(new[at].max())
    return row


def _detail(beam, walls, roof, cage):
    """Check projected envelopes and trim areas separately from diagonal steel.

    The lower trim changes sides in the clear span. The split roof bars use
    straight runs. No allowance here demonstrates a coordinated 3D detail.
    [REF docs/validation/R90_PLATE_DETAIL.md]
    """
    if (
        not all(
            math.isclose(beam[k], v)
            for k, v in (
                ("span_m", 2),
                ("depth_m", 1.5),
                ("thickness_m", 0.6),
                ("fck_MPa", 45),
            )
        )
        or len(beam["seat_lengths_mm"]) != 2
        or not all(
            math.isfinite(v) and v >= 2000 - 1e-6 for v in beam["seat_lengths_mm"]
        )
        or not beam["width_matches_wall"]
    ):
        raise ValueError("Review P25 coupling geometry or seat")
    face = beam["wall_bar_face_mm"]
    if not math.isfinite(face) or face <= 0:
        raise ValueError("Missing wall bar envelope")
    trim = opening_requirements(beam, walls)
    offset = (
        None
        if roof
        else detail.offset_trim(
            dict(
                cage,
                member=beam["beam"],
                roof=False,
                trim_need_mm2=trim["horizontal_each_edge_mm2"],
            ),
            face,
        )
    )
    area = 8 * rc.bar_area(36)
    jamb = 8 * rc.bar_area(detail.JAMB)
    side = detail.side_margin(face, cage["width_mm"])
    trim_side = detail.side_margin(face, 3 * 36)
    trim_vertical = cage["roof_reserve_mm"] if roof else offset["vertical_reserve_mm"]
    trim_ld = rd.diagonal_anchorage_mm(45, 36) / 1.5
    trim_seat = 2000 - detail.COVER - detail.TIE - 36 / 2 - trim_ld
    hoop_use = cage["ash_required_mm2"] / rc.bar_area(cage["hoop_mm"])
    margins = (
        side,
        trim_side,
        trim_vertical,
        trim_seat,
        cage["face_reserve_mm"],
        cage["seat_reserve_mm"],
    )
    within = (
        min(margins) >= 0
        and hoop_use <= 1
        and cage["leg_mm"] <= 300
        and cage["hoop_pitch_mm"] <= 100
        and (not roof or not cage["crosses_trim_zone"])
        and trim["horizontal_each_edge_mm2"] <= area
        and trim["vertical_each_jamb_mm2"] <= jamb
    )
    return {
        "count": cage["diagonal_count"],
        "db_mm": cage["db_mm"],
        "angle_deg": cage["angle_deg"],
        "across": cage["across"],
        "deep": cage["deep"],
        "hoop_mm": cage["hoop_mm"],
        "hoop_sets": cage["sets"],
        "hoop_pitch_mm": cage["hoop_pitch_mm"],
        "hoop_use": hoop_use,
        "anchor_mm": cage["anchor_mm"],
        "seat_margin_mm": cage["seat_reserve_mm"],
        "side_margin_mm": side,
        "face_margin_mm": cage["face_reserve_mm"],
        "roof_margin_mm": cage["roof_reserve_mm"] if roof else None,
        "trim": "8 D36 two rows" if roof else "8 D36 offset",
        "shift_mm": 0 if roof else offset["transverse_shift_mm"],
        "trim_vertical_margin_mm": trim_vertical,
        "trim_side_margin_mm": trim_side,
        "trim_ld_mm": trim_ld,
        "trim_need_mm2": trim["horizontal_each_edge_mm2"],
        "trim_mm2": area,
        "jamb_need_mm2": trim["vertical_each_jamb_mm2"],
        "jamb_mm2": jamb,
        "is_face_limit_mm2": longitudinal_limit(beam)["limit_per_face_mm2"],
        "dimension_area_screen": "WITHIN" if within else "REVIEW",
    }


def trial(name, a, m, *, rise_offset_mm=None):
    """Return one audit row per beam. Always retain the original case flags.

    [REF docs/source/components/nbc105/p25_coupling.py.md]
    """
    beams = m["coupling_beams"]
    places = {
        w["member"]: i for i, w in enumerate(a.walls) if w["kind"] == "COUPLING_BEAM"
    }
    if (
        len(places) != 100
        or len(beams) != 100
        or set(places) != {b["beam"] for b in beams}
        or sum(w["kind"] == "COUPLING_BEAM" for w in a.walls) != 100
        or sum(math.isclose(b["z_m"], 93.5) for b in beams) != 4
        or m["steel_fy_MPa"] != 500
    ):
        raise ValueError("Unexpected P25 coupling schedule or action inventory")
    result = []
    for beam in beams:
        at = places[beam["beam"]]
        source = a.walls[at]
        if (
            source["cut"] != "LEFT"
            or source["material"] != "M45"
            or not math.isclose(float(source["z_low_m"]), beam["z_m"])
            or not math.isclose(
                float(source["z_high_m"]), beam["z_m"] + beam["depth_m"]
            )
            or not math.isclose(float(source["length_m"]), beam["span_m"])
            or not math.isclose(float(source["thickness_m"]), beam["thickness_m"])
        ):
            raise ValueError("Coupling cut does not match retained design")
        roof = math.isclose(beam["z_m"], 93.5)
        if rise_offset_mm is None:
            cage = detail.roof_split() if roof else detail.cage(False)
        else:
            # Separate boundary trial. Rise is between cage centres at opposing jamb faces.
            if rise_offset_mm not in (-2, 0, 2):
                raise ValueError("Unsupported rise offset")
            rise = (294 if roof else 694) + rise_offset_mm
            cage = detail.roof_split(rise_mm=rise) if roof else detail.cage(False, rise_mm=rise)
        total = np.abs(a.wall_g[:, at]) + np.abs(a.wall_e[:, at])
        row = dict(
            layout=name,
            member=beam["beam"],
            roof=roof,
            **_forces(a.names, total, beam, cage),
            **_detail(beam, m["walls"], roof, cage),
        )
        row["status"] = (
            "FORCE REVIEW"
            if row["proposed_flags"]
            else "DIMENSION REVIEW"
            if row["dimension_area_screen"] != "WITHIN"
            else "FORCE WITHIN - DETAIL OPEN"
        )
        result.append(row)
    return result
