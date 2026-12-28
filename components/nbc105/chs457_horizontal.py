"""Demand-derived wall web and interrupted-bar schedule.
[REF NBC105-2025 Annex A §§5.1–5.2 and 5.6, printed pp. 76–79]
[REF docs/validation/CHS457_RECHECK.md]
"""

from collections import defaultdict
from math import ceil, isclose, pi

from components.nbc105.annex_a_rc_detailing import rc_wall_shear_design
from components.nbc105.p28_linear import NAMES, require, rows, save

# No boundary credit. A 0.25% lower bound applies even if a web has more steel.
MIN_RATIO = 0.0025
DESIGN = ("ULS_gravity", "MRSM_ULS")
CHECK = (*DESIGN, "ESM_ULS")
STATES = (*CHECK, "gravity", "ESM_SLS", "MRSM_SLS", "IS_INITIAL")
NET = 572
GROSS = 600
BANDS = range(1, 26, 5)
LENGTHS = (2000, 4000, 6000)
SPACINGS = range(100, 301, 25)


def _required(length, v, width, grade=60):
    """Horizontal steel in both curtains per metre, or no solution at the ceiling."""
    calc = rc_wall_shear_design(
        thickness_mm=width,
        wall_length_mm=length,
        fck_mpa=grade,
        fy_mpa=500,
        vertical_ratio=MIN_RATIO,
        horizontal_spacing_mm=1000,
        factored_shear_kn=v,
        rectangular=True,
    )
    area = calc["required_horizontal_mm2"]
    return None if area is None else max(area, MIN_RATIO * GROSS * 1000)


def _diameter(maximum):
    for diameter in (12, 16, 20, 25):
        if pi * diameter**2 / 2 * 1000 / min(SPACINGS) >= maximum:
            return diameter
    raise ValueError("no common horizontal diameter")


def _bar(area, diameter):
    # One diameter for all storeys to facilitate a common curtain and edge detail.
    # Project pitch menu is deliberately tighter than the §5.1 maximum.
    for pitch in reversed(SPACINGS):
        provided = 2 * pi * diameter**2 / 4 * 1000 / pitch
        if provided >= area:
            return pitch, provided
    raise ValueError("horizontal steel outside candidate range")


def _design_rows(study):
    import json

    from components.nbc105.chs457_net import wall_card

    records = rows(study / "Modes/WallChecks.csv")
    require(
        len(records)
        == len({(r["layout"], r["pier"], r["action"]) for r in records})
        == 11025,
        "duplicate wall actions",
    )
    for name in NAMES:
        require(
            json.loads((study / "Run" / name / "Trial.json").read_bytes())["wall_trial"]
            == wall_card(),
            "wrong wall grade",
        )
    for r in records:
        length = float(r["L_mm"])
        base = float(r["pier"].split("_Z")[1].split("-")[0])
        level = round(base / 3.8) + 1
        v = float(r["V_total_kN"])
        require(
            length in LENGTHS
            and 1 <= level <= 25
            and isclose(base, (level - 1) * 3.8, abs_tol=0.0001)
            and base - 0.0001 <= float(r["V_z_m"]) <= base + 3.8001
            and r["V_face"] in ("bottom", "top")
            and isclose(
                v, float(r["gross_MPa"]) * GROSS * 0.8 * length / 1000, abs_tol=1e-6
            )
            and isclose(float(r["saved_limit_MPa"]), 0.62 * 60**0.5),
            "wall force units or assignment",
        )
        gross = _required(length, v, GROSS)
        net = _required(length, v, NET)
        bonded = _required(
            length, float(r["rc_net_MPa"]) * NET * 0.8 * length / 1000, NET
        )
        yield {
            "pier": r["pier"],
            "storey": level,
            "length_mm": int(length),
            "layout": r["layout"],
            "action": r["action"],
            "case": r["V_case"],
            "face": r["V_face"],
            "z_m": r["V_z_m"],
            "V_kN": v,
            "gross_mm2_m": gross,
            "net_mm2_m": net,
            "bonded_mm2_m": bonded,
            "section": "GROSS LIMIT"
            if gross is None
            else "TRANSFER REQUIRED"
            if net is None
            else "BELOW LIMIT",
        }


def _bands(data):
    grouped = defaultdict(list)
    for r in data:
        grouped[r["length_mm"], 1 + 5 * ((r["storey"] - 1) // 5)].append(r)
    require(
        set(grouped) == {(L, b) for L in LENGTHS for b in BANDS}, "missing pier band"
    )
    area_ceiling = max(
        val
        for r in data
        if r["action"] in CHECK
        for val in [r["gross_mm2_m"], r["net_mm2_m"], r["bonded_mm2_m"]]
        if val is not None
    )
    diameter = _diameter(area_ceiling)
    schedule = []
    for (length, lo), cases in sorted(grouped.items()):

        def critical(actions, cases=cases):
            # The net limit may prevent an area solution even if the gross area
            # can be computed. The separate section flag survives bar selection.
            selected = [r for r in cases if r["action"] in actions]
            require(
                all(r["gross_mm2_m"] is not None for r in selected),
                "redesign wall before sizing",
            )

            def needed(r):
                return max(
                    r["gross_mm2_m"], r["net_mm2_m"] or 0, r["bonded_mm2_m"] or 0
                )

            govern = max(selected, key=lambda r: (needed(r), r["V_kN"]))
            return govern, needed(govern)

        primary, area = critical(DESIGN)
        envelope, envelope_area = critical(CHECK)
        pitch, provided = _bar(envelope_area, diameter)
        require(pitch <= min(450, 3 * NET, length / 5), "wall spacing")
        over = sum(r["net_mm2_m"] is None and r["action"] in CHECK for r in cases)
        schedule.append(
            {
                "length_mm": length,
                "first": lo,
                "last": lo + 4,
                "design_layout": primary["layout"],
                "design_pier": primary["pier"],
                "design_case": primary["case"],
                "design_V_kN": primary["V_kN"],
                "design_Ah_mm2_m": area,
                "design_pitch_mm": _bar(area, diameter)[0],
                "envelope_layout": envelope["layout"],
                "envelope_pier": envelope["pier"],
                "envelope_case": envelope["case"],
                "envelope_V_kN": envelope["V_kN"],
                "envelope_Ah_mm2_m": envelope_area,
                "each_face_mm": diameter,
                "pitch_mm": pitch,
                "both_faces_mm2_m": provided,
                "area_ratio": envelope_area / provided,
                "net_section_flags": over,
                "short_pier": length < 4 * GROSS,
                "release": "OPEN",
            }
        )
        for r in cases:
            r["pitch_mm"] = pitch
            r["each_face_mm"] = diameter
            r["both_faces_mm2_m"] = provided
            for basis in ("gross", "net", "bonded"):
                need = r[basis + "_mm2_m"]
                r[basis + "_index"] = "SECTION" if need is None else need / provided
    return schedule


def _trim(span, diameter, pitch):
    # Closed interval includes a possible bar on both edge lines. No offset or
    # favourable bar phasing is assumed. Replace at each of two edges per face.
    interrupted = int(span // pitch) + 1
    area = interrupted * pi * diameter**2 / 8
    count = ceil(area / (pi * 25**2 / 4))
    return interrupted, area, count


def _openings(piers):
    # [REF NBC105-2025 Annex A §5.6 printed p.79] Use the denser adjoining
    # web for the missing strip. No credit for the original boundary steel.
    index = {
        (r["storey"], r["pier"].split("_")[0], r["pier"].split("_")[-1]): r
        for r in piers
    }
    require(len(index) == 225, "pier identifier")
    for level in range(1, 26):
        for line in ("X6", "X12"):
            for left, right, opening in (
                ("X6-8", "X10-14", "8-10"),
                ("X10-14", "X16-18", "14-16"),
            ):
                pair = [index[level, line, axis] for axis in (left, right)]
                require(
                    all(
                        isclose(
                            float(r["pier"].split("_")[1].split("-")[1])
                            - (level - 1) * 3.8,
                            2.3,
                            abs_tol=0.0001,
                        )
                        for r in pair
                    ),
                    "opening height",
                )
                detail = {
                    "storey": level,
                    "line": line,
                    "opening_m": opening,
                    "width_mm": 2000,
                    "height_mm": 2300,
                }
                for direction, extent in (("vertical", 2000), ("horizontal", 2300)):
                    candidates = [
                        _trim(extent, r[direction + "_mm"], r[direction + "_pitch_mm"])
                        for r in pair
                    ]
                    lines, area, count = max(candidates, key=lambda x: x[1])
                    detail[direction + "_lost_per_face"] = lines
                    detail[direction + "_required_per_edge_face_mm2"] = area
                    detail[direction + "_extra_25_per_edge_face"] = count
                yield {
                    **detail,
                    "release": "OPEN - verify routing, sill, anchorage and boundary cage",
                }


def build(study, out):
    """Select a layout-independent schedule and retain the origin of each demand.
    [REF docs/validation/CHS457_RECHECK.md]
    """
    data = list(_design_rows(study))
    bands = _bands(data)
    vertical = rows(study / "Vertical/Schedule.csv")
    by_pier = {r["pier"]: r for r in vertical}
    require(len(vertical) == len(by_pier) == 225, "vertical inventory")
    grouped = defaultdict(list)
    for r in data:
        grouped[r["pier"]].append(r)
    require(set(grouped) == set(by_pier), "different pier inventory")
    piers = []
    for pier, actions in sorted(grouped.items()):
        require(
            {(r["layout"], r["action"]) for r in actions}
            == {(n, a) for n in NAMES for a in STATES},
            "missing action",
        )
        w = by_pier[pier]
        db, sv = float(w["web_mm"]), float(w["spacing_mm"])
        rho = 2 * pi * db**2 / 4 / (sv * GROSS)
        require(
            rho >= MIN_RATIO and float(w["web_ratio"]) >= MIN_RATIO,
            "vertical assumption invalid",
        )
        gov = max((r for r in actions if r["action"] in CHECK), key=lambda x: x["V_kN"])
        piers.append(
            {
                "pier": pier,
                "storey": gov["storey"],
                "length_mm": gov["length_mm"],
                "vertical_mm": db,
                "vertical_pitch_mm": sv,
                "horizontal_mm": gov["each_face_mm"],
                "horizontal_pitch_mm": gov["pitch_mm"],
                "zone_mm": w["zone_mm"],
                "end_bars": w["bars_each_end"],
                "end_diameter_mm": w["end_mm"],
                "end_ratio": w["end_ratio"],
                "over_practical_4pct": w["over_practical_4pct"],
                "hoop_mm": w["hoop_mm"],
                "hoop_pitch_mm": w["hoop_pitch_mm"],
                "Ah_both_mm2_m": gov["both_faces_mm2_m"],
                "governing_layout": gov["layout"],
                "governing_case": gov["case"],
                "V_kN": gov["V_kN"],
                "cut_z_m": gov["z_m"],
                "face": gov["face"],
                "net_status": gov["section"],
                "short_pier": gov["length_mm"] < 4 * GROSS,
                "release": "OPEN",
            }
        )
    trim = list(_openings(piers))
    require(len(trim) == 100, "opening inventory")
    for name, items in (
        ("Bands", bands),
        ("Piers", piers),
        ("Actions", data),
        ("Openings", trim),
    ):
        save(out / (name + ".csv"), items)
    return bands
