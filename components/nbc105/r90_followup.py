"""R90 supplementary checks on common proposals, without modifying the design.
[REF docs/source/components/nbc105/r90_followup.py.md]
"""

import math
from collections import defaultdict

import numpy as np

from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd
from components.nonlinear_time_history.designed_reinforcement import beam_bars


def tension_bound(tension, my, mz, size, fy=500):
    """Necessary equilibrium bound for symmetric bars. [REF NBC105-2025 Annex A §4.2.2 p.65]"""
    if (
        not all(math.isfinite(x) for x in (tension, my, mz, size, fy))
        or min(size, fy) <= 0
    ):
        raise ValueError("Invalid column bound inputs")
    # Begin with every bar yielding in tension. Any compressive resultant
    # and any reduction in steel tension act at most size/2 from the centre.
    force = tension + 2000 * max(abs(my), abs(mz)) / size
    return max(force, 0) * 1000 / (rc.STEEL_FACTOR * fy * 0.04 * size**2)


def side_trial():
    """One symmetric trial. Rebuild both axes from the same individual bars.
    [REF docs/source/components/nbc105/r90_followup.py.md]
    """
    bars = beam_bars(480, 1000, [10, 36, 2], [10, 36, 2], [0, 16], 41)
    for y in (-183, 183):
        bars.extend((y, z, rc.bar_area(32)) for z in (-290, -95, 95, 290))
    strong = rc.interaction(480, 1000, [(500 + z, a) for _, z, a in bars], 45, 500)
    weak = rc.interaction(1000, 480, [(240 + y, a) for y, _, a in bars], 45, 500)
    return strong, weak


def check_interactions(bank, trials, design):
    """Replay all signed vectors for affected beam positions. Preserve earlier flags.
    [REF NBC105-2025 Annex B §6.2 p.94]
    """
    cols = {c["column"]: c["size_mm"] for c in design["columns"]}
    change = {
        x["member"]
        for x in trials
        if x["family"] == "BEAM" and x["trial_screen"] == "FLAG"
    }
    strong, weak = side_trial()
    for x in trials:
        name, method, key, family = (
            x[k] for k in ("layout", "method", "member", "family")
        )
        if family == "BEAM" and key not in change:
            continue
        v = np.concatenate(bank[family, key][name, method])
        n, my, mz = v.T
        result = {
            "layout": name,
            "method": method,
            "family": family,
            "member": key,
            "previous": x["trial_screen"],
            "previous_use": x["trial_use"],
        }
        if family == "BEAM":
            if x["trial"] != "10 D36 per face, two layers":
                raise ValueError("Review changed beam trial")
            use = rc.use(abs(my), rc.moment_capacity(strong, -n)) + rc.use(
                abs(mz), rc.moment_capacity(weak, -n)
            )
            at = int(np.argmax(use))
            peak = float(use[at])
            result.update(
                trial="10 D36 each face plus 4 D32 each side",
                bound_500="",
                bound_550="",
                interaction=peak,
                result="FLAG" if peak > 1 else "WITHIN",
            )
        else:
            use = np.maximum(abs(my), abs(mz)) * 2000 / cols[key] + n
            at = int(np.argmax(use))
            args = (*v[at], cols[key])
            result.update(
                trial=x["trial"],
                bound_500=tension_bound(*args),
                bound_550=tension_bound(*args, 550),
                interaction=x["trial_use"],
                result=x["trial_screen"],
            )
        # For columns the vector identifies the maximum bound, not the peak interaction.
        yield dict(
            **result, P_kN=n[at], My_kNm=my[at], Mz_kNm=mz[at], signed_vectors=len(v)
        )


def beam_inputs(payload, actions, place):
    """Collect gravity and the actual end widths for every span. [REF NBC105-2025 Annex A §4.1.3 pp.61–64]"""
    rows = {}
    for span in rd.beam_zones(payload):
        length = span["end_m"] - span["start_m"]
        clear = length - sum(h or 0 for h in span["half_width_m"])
        indices = [place[i] for i in span["segments"]]
        (g,) = actions.gravity_shear(indices)
        turn = (g[-1, 1, 4] - g[0, 0, 4]) / length
        simple = float(np.max(abs(g[:, :, 2] - turn)))
        rows[tuple(span["segments"])] = (
            span["beam"],
            clear,
            simple,
            span["half_width_m"],
        )
    return rows


def beam_detail(face, mr, clear, simple, shear, torque, side):
    """Check capacity shear, top and bottom steel, and the hooked horizontal run.
    [REF NBC105-2025 Annex A §§4.1,4.4.2–3 pp.60–64,72–74]
    """
    db = face.diameter
    d = rc.effective_depth(1000, face, 41)
    sway = rc.OVERSTRENGTH * 2 * mr / clear
    hoops = rc.select_beam_hoops(
        max(shear, simple + sway),
        torque,
        width=480,
        depth=1000,
        edge=41,
        tension=face,
        fck=45,
        fy=500,
        hinge=True,
        smallest_bar=min(db, side),
        tie_centre=33,
    )
    return {
        "face_bars": face.count,
        "db_mm": db,
        "side_db_mm": side,
        "area_fraction": face.area / (480 * d),
        "d_mm": d,
        "Mr_kNm": mr,
        "clear_m": clear,
        "gravity_kN": simple,
        "sway_kN": sway,
        "shear_kN": max(shear, simple + sway),
        "torsion_kNm": torque,
        "stress_MPa": hoops["stress_MPa"],
        "limit_MPa": hoops["stress_limit_MPa"],
        "capacity_shear": "FLAG"
        if hoops["reason"] or hoops["stress_MPa"] > hoops["stress_limit_MPa"]
        else "WITHIN",
        "link_mm": hoops["hoop_mm"],
        "legs": hoops["legs"],
        "pitch_mm": hoops["spacing_mm"],
        "straight_mm": 36 * db,
        "hook_formula_mm": math.ceil(500 * db / (4.85 * math.sqrt(45))),
        "tail_mm": 12 * db,
    }


def frame_details(tables, design, inputs, payload):
    """Trace actual beam ends, adjacent joints and changed column stacks.
    [REF docs/source/components/nbc105/r90_followup.py.md]
    """

    props = {}
    for x in tables["Trial"]:
        key = x["family"], x["member"]
        if props.setdefault(key, x)["trial"] != x["trial"]:
            raise ValueError("Different trials for one object")
    side = {x["member"] for x in tables["Equilibrium"] if x["family"] == "BEAM"}
    beams = defaultdict(list)
    for b in design["beams"]:
        beams[b["beam"]].append(b)
    replacements = {}
    affected = {key for family, key in props if family == "BEAM"}
    strong, _ = side_trial()
    for key in sorted(affected):
        x = props["BEAM", key]
        count, diameter = x["trial"].split()[:2]
        face = rc.Face(int(count), float(diameter[1:]), 2)
        if any(b["side"] != [2, 16] for b in beams[key]):
            raise ValueError("Changed side schedule")
        curve = (
            strong if key in side else rc.beam_curve(480, 1000, face, face, 41, 45, 500)
        )
        mr = float(rc.moment_capacity(curve, 0))
        replacements[key] = (face, mr)
    for name, spans in inputs.items():
        seen = set()
        for segments, (key, clear, simple, widths) in spans.items():
            if key not in replacements:
                continue
            seen.add(key)
            face, mr = replacements[key]
            zones = [b for b in beams[key] if set(b["segments"]) & set(segments)]
            if {i for b in zones for i in b["segments"]} != set(segments):
                raise ValueError("Beam trial spans differ")
            info = beam_detail(
                face,
                mr,
                clear,
                simple,
                max(b["V_analysis_kN"] for b in zones),
                max(b["T_kNm"] for b in zones),
                32 if key in side else 16,
            )
            tables["Beam_detail"].append(
                dict(
                    layout=name,
                    member=key,
                    first_segment=segments[0],
                    side_per_web=4 if key in side else 2,
                    face_clear_mm=props["BEAM", key]["min_clear_mm"],
                    **info,
                )
            )
            for end, width in zip(("START", "END"), widths, strict=True):
                # Zero half width denotes a wall support in this model, not a column seat.
                is_column = bool(width)
                run = 2000 * width - rd.COVER["COLUMN"] if is_column else None
                tables["Beam_ends"].append(
                    {
                        "layout": name,
                        "member": key,
                        "first_segment": segments[0],
                        "end": end,
                        "support": "COLUMN" if is_column else "CHECK WALL PATH",
                        "db_mm": face.diameter,
                        "formula_mm": info["hook_formula_mm"],
                        "cover_line_mm": run,
                        "tail_mm": info["tail_mm"],
                        "straight_mm": info["straight_mm"],
                        "min_column_mm": 20 * face.diameter,
                        "screen": (
                            "COLUMN RUN ONLY"
                            if run >= info["hook_formula_mm"]
                            and 2000 * width >= 20 * face.diameter
                            else "FLAG"
                        )
                        if is_column
                        else "REVIEW",
                        "scope": "Confirm continuity or hook inside core, bends, layers and cross bars",
                    }
                )
        if seen != affected:
            raise ValueError("Missing affected beam")
    # The joint screen holds the saved column resistance fixed. Recompute
    # simultaneous opposing beam capacities for each affected direction.
    joints = rd._joints(payload, design["beams"])
    for j in design["joints"]:
        sides = joints[j["node"]]["XY".index(j["direction"])]
        if not any(b["beam"] in affected for b in sides.values()):
            continue
        revised = {}
        for k, b in sides.items():
            if b["beam"] in replacements:
                f, mr = replacements[b["beam"]]
                bars = [f.count, f.diameter, 2]
                b = dict(b, top=bars, bottom=bars, Mr_hogging_kNm=mr, Mr_sagging_kNm=mr)
            revised[k] = b
        need = rd._beam_sum(revised)
        tension = max(
            sum(
                rc.Face(*b["top" if k == sign else "bottom"]).area
                for k, b in revised.items()
            )
            for sign in (-1, 1)
        )
        # Conservative screen with zero credit for beneficial column shear.
        shear = 1.25 * 500 * tension / 1000
        required = max(0, shear - j["joint_strength_kN"]) * 1000 / 500
        ratio = j["column_moment_kNm"] / need
        tables["Joint_detail"].append(
            {
                "node": j["node"],
                "direction": j["direction"],
                "elevation_m": j["z_m"],
                "beam_sum_kNm": need,
                "saved_column_sum_kNm": j["column_moment_kNm"],
                "ratio": ratio,
                "hierarchy": "ROOF"
                if j["roof"]
                else "WITHIN"
                if ratio > 1.2
                else "FLAG",
                "zero_credit_joint_kN": shear,
                "required_mm2": required,
                "saved_mm2": j["joint_steel_provided_mm2"],
                "steel_screen": "REVIEW"
                if required > j["joint_steel_provided_mm2"]
                else "WITHIN",
                "scope": "Common saved column and ties. Face steel only. Recheck developed side bars.",
            }
        )
    areas = {}
    columns = sorted(design["columns"], key=lambda c: c["storey"])
    for c in columns:
        size = c["size_mm"]
        pos = c["x_m"], c["y_m"]
        below = areas.get(pos)
        x = props.get(("COLUMN", c["column"]))
        area = x["area_mm2"] if x else rc.saved_cage(c).area
        areas[pos] = (area, bool(x))
        if not x and not (below and below[1]):
            continue
        ties = c["hoops"]
        label = x["trial"] if x else "SAVED"
        dbs = [int(s[1:]) for s in label.split() if s.startswith("D")] or [c["bar_mm"]]
        db = max(dbs)
        gap = x["min_clear_mm"] if x else None
        tables["Column_detail"].append(
            {
                "member": c["column"],
                "storey": c["storey"],
                "size_mm": size,
                "cage": label,
                "ratio": area / size**2,
                "min_clear_mm": gap,
                "largest_mm": db,
                "ld_mm": 36 * db,
                "central_half_mm": (3800 - 1000) / 2,
                "straight_lap_screen": "REVIEW" if 36 * db > 1400 else "LENGTH ONLY",
                "increase_above": bool(below and area > below[0] + 1e-6),
                "area_screen": "WITHIN" if 0.01 <= area / size**2 <= 0.04 else "FLAG",
                "saved_pitch_mm": ties["spacing_mm"],
                "pitch_limit_mm": min(size / 4, 8 * min(dbs), 100),
                "scope": "Review tie engagement, staggered splices and confinement for revised coordinates.",
            }
        )


def opening_paths(tables, design):
    """Check seat, top termination, and adjacent wall proportions for each opening.
    [REF NBC105-2025 Annex A §§5.1,5.5–6 pp.76–79, ACI CODE-318-25 pp.53,371–372]
    """
    headers = {b["beam"]: b for b in design["coupling_beams"]}
    roof = max(b["z_m"] + b["depth_m"] for b in headers.values())
    walls = {}
    for w in design["walls"]:
        line, z, r = w["pier"].split("_")
        bottom, top = map(float, z[1:].split("-"))
        for edge, end in zip(
            map(float, r[1:].split("-")), ("RIGHT", "LEFT"), strict=True
        ):
            walls[line, round(top, 4), edge, end] = w, round(1000 * (top - bottom), 4)
    for x in tables["Schedule"]:
        b = headers[x["member"]]
        db = x["diagonal_db_mm"]
        rise = x["diagonal_anchor_mm"] * math.sin(math.radians(x["angle_deg"]))
        above = round((roof - b["z_m"] - b["depth_m"]) * 1000, 4)
        # At the top storey even the centre of the group may miss the roof.
        margin = above + 1500 - x["diagonal_d_mm"] - rise - 56 - db / 2
        for end, edge, seat in zip(
            ("LEFT", "RIGHT"), b["opening_m"], b["seat_lengths_mm"], strict=True
        ):
            w, h = walls[b["wall_line"], round(b["z_m"], 4), edge, end]
            length = w["length_mm"]
            ratio = length / w["thickness_mm"]
            trim_diameter = x.get("bar_mm", 36)
            free = seat - 56 - trim_diameter / 2 - x["extension_each_end_mm"]
            run = length / 2 - w["end_zone_mm"] - x["jamb_run_mm"] - trim_diameter
            tables["Opening_paths"].append(
                {
                    "layout": x["layout"],
                    "member": x["member"],
                    "end": end,
                    "pier": w["pier"],
                    "length_over_t": ratio,
                    "clear_height_mm": h,
                    "height_over_length": h / length,
                    "local_NBC": "SHORT" if ratio < 4 else "WITHIN",
                    "ACI_pier_proportions": ratio <= 6 and h / length >= 2,
                    "face_margin_mm": free,
                    "jamb_half_web_reserve_mm": run,
                    "straight_rise_mm": rise,
                    "roof_centre_margin_mm": margin,
                    "straight_screen": "REVIEW"
                    if min(free, run, margin) < 0
                    else "ENVELOPE ONLY",
                    "scope": "No credit for bends. Confirm uninterrupted concrete, tie paths, web grid and base sill.",
                }
            )


def followup(tables, bank, design, inputs, payload):
    """Review all proposals and record changes by layout. [REF docs/source/components/nbc105/r90_followup.py.md]"""
    tables["Equilibrium"].extend(check_interactions(bank, tables["Trial"], design))
    frame_details(tables, design, inputs, payload)
    opening_paths(tables, design)
    for name in inputs:
        records = [r for r in tables["Equilibrium"] if r["layout"] == name]
        e = [r for r in records if r["method"] == "ESM"]
        d = [r for r in tables["Beam_detail"] if r["layout"] == name]
        paths = [r for r in tables["Opening_paths"] if r["layout"] == name]
        if (
            len(paths) != 200
            or len({r["pier"] for r in paths if r["local_NBC"] == "SHORT"}) != 100
        ):
            raise ValueError("Unexpected opening geometry")
        tables["Followup"].append(
            {
                "layout": name,
                "prior_ESM": sum(r["previous"] == "FLAG" for r in e),
                "column_ESM": sum(
                    r["family"] == "COLUMN" and r["result"] == "FLAG" for r in e
                ),
                "above_tension_bound": sum(
                    r["family"] == "COLUMN" and r["bound_500"] > 1 for r in e
                ),
                "beam_ESM": sum(
                    r["family"] == "BEAM" and r["result"] == "FLAG" for r in e
                ),
                "MRSM": sum(
                    r["method"] == "MRSM" and r["result"] == "FLAG" for r in records
                ),
                "revised_spans": len(d),
                "capacity_shear_flags": sum(r["capacity_shear"] == "FLAG" for r in d),
                "short_piers": len(
                    {r["pier"] for r in paths if r["local_NBC"] == "SHORT"}
                ),
                "roof_ends_outside": sum(r["roof_centre_margin_mm"] < 0 for r in paths),
            }
        )
