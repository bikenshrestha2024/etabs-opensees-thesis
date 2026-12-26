"""Shared CHS457 M45 beam bars. [REF docs/validation/CHS457_BEAM_BARS.md]"""

from collections import defaultdict
from copy import deepcopy
from functools import lru_cache
from math import isclose

import numpy as np

from components.nbc105 import chs457_frame as frame
from components.nbc105 import chs457_hooks as hooks
from components.nbc105.chs457_frame import EDGE, FACES, joint, rc, rd
from components.nbc105.p28_linear import NAMES, require, save


def _staggered_returns(top, bottom):
    """Single opposing Ø40 layers, separated in the beam-axis direction.
    [REF docs/validation/CHS457_BEAM_BARS.md]
    """
    planes = hooks._planes(top, bottom, 0, 0)
    if planes or top != bottom or top != rc.Face(4, 40, 1):
        return planes
    d = top.diameter
    radius = 4.5 * d
    tail = 12 * d
    near, far = 210, 305
    # Down from beam top. Nearest return ends at z=721. Far bend starts
    # at z=759 on its vertical leg. The quarter circle is beyond its chord.
    # x+z <= near+721 for every point of the near hook. For the far
    # bend x+z >= far+759. Bound the two straight segments separately.
    axis = top.positions(EDGE)[0][0]
    dz = 1000 - 2 * (axis + radius) - tail
    pitch = min(far - near, (far - near + dz) / 2**0.5, dz + radius)
    if pitch < 2 * d or near - radius < d / 2 or far + d / 2 + 56 > 400:
        return None
    return 400, [near, far], pitch - d


def apply_schedule(beams, rows):
    """Restore joint inputs by physical member and end. Do not use stale design uses.
    [REF docs/validation/CHS457_BEAM_BARS.md]
    """
    index = {(str(r["beam"]), r["zone"]): r for r in rows}
    updated = deepcopy(beams)
    require(len(index) == len(rows) == len(beams), "beam zone coverage")
    for row in updated:
        r = index.pop((str(row["beam"]), row["zone"]))
        require(int(r["level"]) == round(row["z_m"] / 3.8), "beam level")
        for k in FACES:
            face = rc.Face(
                int(r[k + "_n"]), float(r[k + "_db_mm"]), int(r[k + "_layers"])
            )
            require(
                (
                    face in _menu(False)
                    or row["zone"] == "MIDDLE"
                    and face in _menu(True)
                )
                and isclose(face.area, float(r["As_" + k + "_mm2"])),
                "beam face area",
            )
            row[k] = [face.count, face.diameter, face.layers]
        moments = _moments(*(rc.Face(*row[k]) for k in FACES))
        for k, m in zip(("Mr_hogging_kNm", "Mr_sagging_kNm"), moments, strict=True):
            require(isclose(m, float(r[k])), "beam resistance")
            row[k] = m
    return updated


MOMENTS = ("Mr_hogging_kNm", "Mr_sagging_kNm")


def _stack(p, span):
    nodes = [p["frames"][span["segments"][i]]["nodes"][i] for i in (0, -1)]
    return tuple(round(v, 4) for n in nodes for v in p["nodes"][str(n)][:2])


@lru_cache(None)
def _menu(middle):
    if middle:
        return tuple(f for f in rc.beam_faces(480, EDGE) if f.diameter >= 20)
    # Four lanes clear the column verticals at both column sizes. Wider
    # midspan rows do not pass through the column face.
    return tuple(
        rc.Face(n * l, db, l)
        for n in (3, 4)
        for db in (20.0, 25.0, 32.0, 36.0, 40.0)
        for l in (1, 2)
    )


@lru_cache(None)
def _moments(top, bottom):
    # Two Ø16 per web face at depths 350 and 650 mm give <=300 mm centres.
    # Use these actual positions instead of the generic section's depth thirds.
    def strength(t, c):
        bars = [(1000 - y, a) for y, a in t.positions(EDGE)] + c.positions(EDGE)
        bars.extend((y, 2 * rc.bar_area(16)) for y in (350, 650))
        return float(rc.moment_capacity(rc.interaction(480, 1000, bars, 45, 500), 0))

    return strength(top, bottom), strength(bottom, top)


def _options(group, middle, exterior=False, *, review=False):
    """Small menu of feasible pairs. Preserve both areas and reference end resistances."""
    row = group[0]
    w, d = row["width_mm"], row["depth_mm"]
    areas = np.max([joint._areas(r) for r in group], axis=0)
    req = [max(r[k] for r in group) for k in MOMENTS]
    menu = _menu(middle)
    min_d = (
        max(rc.hoop_shear(x) + 1.6 * x["T_kNm"] / 0.48 for x in group)
        * 1000
        / (w * rc.table_20(45))
    )
    good = [
        f
        for f in menu
        if rc.beam_minimum_ratio(row["fck_MPa"], rd.FY)
        <= f.area / (w * rc.effective_depth(d, f, EDGE))
        <= rc.BEAM_MAX_RATIO
        and (review or rc.effective_depth(d, f, EDGE) >= min_d)
    ]
    pairs = [
        (x, y)
        for x in good
        for y in good
        if x.area >= areas[0]
        and y.area >= areas[1]
        and (middle or y.area >= 0.5 * x.area)
    ]
    pairs.sort(key=lambda p: (p[0].area + p[1].area, p[0].layers + p[1].layers))
    for x, y in pairs:
        moments = _moments(x, y)
        if all(v >= t - 1e-7 for v, t in zip(moments, req, strict=True)) and (
            not exterior or hooks._planes(x, y, 0, 0) is not None
        ):
            return dict(
                top=[x.count, x.diameter, x.layers],
                bottom=[y.count, y.diameter, y.layers],
                **dict(zip(MOMENTS, moments, strict=True)),
            )
    return None


def _trial(indices, spans, baseline, full, exterior, *, review=False):
    """Try one full-span cage, or separate ends and midspan for this repeating location."""
    zones = defaultdict(list)
    revised = {i: deepcopy(baseline[i]) for i in indices}
    for i, row in revised.items():
        zones["ALL" if full else row["zone"]].append(row)
    for kind, rows in zones.items():
        choice = _options(
            rows,
            kind == "MIDDLE",
            any((r["beam"], r["zone"]) in exterior for r in rows), review=review,
        )
        if not choice:
            # Keep any unresolved return geometry visible in Ends.csv.
            choice = _options(rows, kind == "MIDDLE", review=review)
        if not choice:
            return None
        for row in rows:
            row.update(choice)
    ends = defaultdict(dict)
    for i, row in revised.items():
        ends[row["beam"]][row["zone"]] = i
    for beam, kinds in ends.items():
        orig = {k: baseline[i] for k, i in kinds.items()}
        current = {k: revised[i] for k, i in kinds.items()}
        floor = 0.25 * max(joint._areas(current[k])[0] for k in ("START", "END"))
        if any(min(joint._areas(row)) < floor for row in current.values()):
            return None
        increase = max(
            0, frame._sway(current, spans[beam]) - frame._sway(orig, spans[beam])
        )
        for row in current.values():
            row["V_capacity_kN"] += increase
            # The links will be standardized, so screen the concrete ceiling before choosing steel.
            row["hoops"] = joint._hoops(row, rc.hoop_shear(row), row, row["hoops"])
            if not review and (row["hoops"]["reason"] or row["hoops"]["use"] > 1):
                return None
    return revised


TRANSFER = {12, 13, 24, 25}


def band(level):
    """Do not propagate outrigger and cap demands to ordinary floors.
    [REF docs/validation/CHS457_BEAM_BARS.md]
    """
    require(1 <= level <= 25, "unrecognized beam level")
    if level in TRANSFER:
        return str(level)
    return "01-11" if level < 12 else ("14-18" if level <= 18 else "19-23")


def _scheme(p, spans, baseline, *, report_unresolved=False):
    by_group = defaultdict(list)
    exterior = {
        (r["beam"], r["zone"])
        for pairs in rd._joints(p, baseline).values()
        for sides in pairs.values()
        if len(sides) == 1
        for r in sides.values()
    }
    for i, row in enumerate(baseline):
        level = round(row["z_m"] / 3.8)
        by_group[_stack(p, spans[row["beam"]]), band(level)].append(i)
    result = deepcopy(baseline)
    require(len(by_group) == 210, "30 stacks × 7 schedule bands")
    for (_, tag), indices in by_group.items():
        replacement = _trial(indices, spans, baseline, "-" in tag, exterior)
        if replacement is None and report_unresolved:
            # Retain a physically fitted longitudinal trial for an unresolved
            # shear check. _links independently recomputes the full demand
            # including brace pull. No capacity or demand is waived.
            replacement = _trial(indices, spans, baseline, "-" in tag, exterior, review=True)
        require(
            replacement is not None,
            "no shared beam cage for " + tag + " beam " + baseline[indices[0]]["beam"],
        )
        for i, row in replacement.items():
            result[i] = row
    return result


def _gravity(a, labels):
    # [REF NBC 105:2025 Annex A §4.1.3(e), Fig. 4-3, pp. 62–64]
    # Two independent linear reconstructions. Tiny residuals are possible after
    # equilibrium iterations, so include the larger simple-span end shear.
    def block(case):
        ix = [j for j, t in enumerate(labels) if t[2] == case]
        require([labels[j][0] for j in ix] == list(NAMES), "gravity layout order")
        return a.frame_g[ix]

    full, strength, preload = map(block, ("gravity", "ULS_gravity", "uls_X_E0"))
    return np.stack(((2 * full + 5 * preload) / 7, 3 * full - 5 / 3 * strength))


def _simple(gravity, span, zones):
    """Release end moments at the support faces, envelope both ends and interior cuts."""
    left, right = [h or 0.3 for h in span["half_width_m"]]
    clear = span["end_m"] - span["start_m"] - left - right
    i, j = span["segments"][0], span["segments"][-1]
    require(clear >= 4 and left > 0 and right > 0, "beam clear span")
    g = gravity.reshape((-1, *gravity.shape[2:]))
    # For the current source each end segment extends beyond the support face.
    ma = g[:, i, 0, 4] + left * g[:, i, 0, 2]
    mb = g[:, j, 1, 4] - right * g[:, j, 1, 2]
    turn = (mb - ma) / clear
    simple = abs(g[:, span["segments"]][:, :, :, 2] - turn[:, None, None])
    cut = int(np.argmax(simple.max(axis=(1, 2))))
    v = float(simple[cut].max())
    adjusted = dict(span, half_width_m=[left, right])
    return clear, v, NAMES[cut % len(NAMES)], frame._sway(zones, adjusted)


def _links(row, pitch):
    """Check both bending senses with the same closed links for the entire span."""
    # [REF NBC 105:2025 Annex A §4.1.3(d–h), pp. 62–64; IS 456 §§40–41]
    # Keep the analysis EDGE of 41 mm via 29 mm clear cover plus Ø12.
    db, legs = 12, 4
    shear, torque = rc.hoop_shear(row), row["T_kNm"]
    provided = legs * rc.bar_area(db) * 1000 / pitch
    checks = []
    for k in FACES:
        face = rc.Face(*row[k])
        h = rc.select_beam_hoops(
            shear,
            torque,
            width=480,
            depth=1000,
            edge=EDGE,
            tension=face,
            fck=45,
            fy=rd.FY,
            hinge=True,
            smallest_bar=min(row[t][1] for t in FACES),
            tie_centre=EDGE - db / 2,
        )
        inset = 2 * EDGE + face.diameter
        fy = rc.STEEL_FACTOR * min(rd.FY, rc.STIRRUP_FY_LIMIT)
        outer = torque * 1e6 / ((480 - inset) * (1000 - inset) * fy)
        checks.append((h, outer * pitch / (2 * rc.bar_area(db))))
    peak = max(t["stress_MPa"] / t["stress_limit_MPa"] for t, _ in checks)
    needed = max(t["needed_mm2_per_m"] for t, _ in checks)
    outer_use = max(v for _, v in checks)
    # Additional full equivalent shear on the links alone, no Vc credit.
    steel_only = max(t["stress_MPa"] for t, _ in checks) * 480 * 1000 / (fy * provided)
    ratio = max(peak, needed / provided, outer_use, steel_only)
    return {
        "hoop_mm": db,
        "legs": legs,
        "spacing_mm": pitch,
        "provided_mm2_per_m": provided,
        "needed_mm2_per_m": needed,
        "outer_torsion_use": outer_use,
        "steel_only_use": steel_only,
        "stress_MPa": max(t["stress_MPa"] for t, _ in checks),
        "stress_limit_MPa": rc.table_20(45),
        "use": ratio,
        "reason": "" if ratio <= 1 else "SHEAR OR TORSION",
    }


def _details(row):
    """Detail a single section. Bar positions are the section model, before joint routing."""
    require(
        (row["width_mm"], row["depth_mm"], row["fck_MPa"], EDGE, rd.FY)
        == (480, 1000, 45, 41, 500)
        and tuple(row["side"]) == rc.side_bars(480, 1000),
        "beam section and side steel",
    )
    fields = {k: row[k] for k in MOMENTS}
    for k in FACES:
        f = rc.Face(*row[k])
        d = rc.effective_depth(1000, f, EDGE)
        rho = f.area / (480 * d)
        n = f.count // f.layers
        gap = (480 - 2 * EDGE - n * f.diameter) / (n - 1)
        require(
            f.count >= 2
            and f.diameter >= 12
            and f.count == n * f.layers
            and gap >= max(25, f.diameter)
            and rc.beam_minimum_ratio(45, 500) <= rho <= 0.025,
            "longitudinal limits or cover",
        )
        fields.update(
            {
                k + "_n": f.count,
                k + "_db_mm": f.diameter,
                k + "_layers": f.layers,
                "As_" + k + "_mm2": f.area,
                k + "_d_mm": d,
                k + "_rho_pct": 100 * rho,
                k + "_clear_mm": gap,
                k + "_Ld_mm": 36 * f.diameter,
            }
        )
    h = row["hoops"]
    return dict(
        fields,
        width_mm=480,
        depth_mm=1000,
        fck_MPa=45,
        fy_MPa=500,
        side_each_face="2 × 16 at 350 and 650 mm from top",
        cover_to_link_mm=EDGE - h["hoop_mm"],
        first_link_mm=50,
        hook_deg=135,
        link_return_mm=max(65, 6 * h["hoop_mm"]),
        **{k: v for k, v in h.items() if k not in ("use", "reason")},
    )


def _demand(p, a, row, span, labels, place):
    """Use concurrent N,M,T at each station. V and T for transverse checks are separate peaks."""
    cut, where = rd.zone_actions(p, a, place, span, row["zone"])
    axial, m, t = -cut[:, 0], cut[:, 1], cut[:, 2]
    # No axial extrapolation. A diaphragm change requires new interaction curves.
    require(
        np.max(abs(axial)) < 1e-6, "beam axial force changed, recheck axial interaction"
    )
    extra = rc.torsion_moment(t, 480, 1000)
    util = np.maximum((m + extra) / row[MOMENTS[0]], (extra - m) / row[MOMENTS[1]])
    envelope = np.zeros(len(labels))
    np.maximum.at(envelope, where, util)
    peak = int(np.argmax(util))
    model, action, name = labels[where[peak]]
    fields = {
        "governing_layout": model,
        "governing_action": action,
        "governing_case": name,
        "concurrent_N_kN": axial[peak],
        "concurrent_M_kNm": m[peak],
        "concurrent_T_kNm": t[peak],
        "N_abs_max_kN": np.max(abs(axial)),
        "M_hog_plus_T_kNm": max(0, float((m + extra).max())),
        "M_sag_plus_T_kNm": max(0, float((extra - m).max())),
        "flexure_use": util[peak],
    }
    ij = row["segments"]
    f = abs(a.frame_g[:, ij]) + abs(a.frame_e[:, ij])
    for tag, j in (("V_kN", 2), ("T_kNm", 3)):
        v = f[..., j].max(axis=(1, 2))
        i = int(v.argmax())
        fields["measured_" + tag] = v[i]
        fields["source_" + tag] = " / ".join(labels[i])
    return fields, envelope


def _anchors(p, beams, columns):
    """Report route bounds in the common column trial and keep wall and joint work open."""
    # [REF NBC 105:2025 Annex A §§4.2.1, 4.4.2, Figs. 4-11/12, pp. 64,72–73]
    joints = rd._joints(p, beams)
    exterior = {
        (r["beam"], r["zone"])
        for pairs in joints.values()
        for sides in pairs.values()
        if len(sides) == 1
        for r in sides.values()
    }
    widths = {
        p["frames"][r["segment"]]["nodes"][1]: round(r["size_mm"]) for r in columns
    }
    require(len(widths) == 450 and len(exterior) == 550, "exterior coverage")
    for row in beams:
        if row["zone"] == "MIDDLE":
            continue
        idx = 0 if row["zone"] == "START" else -1
        f = p["frames"][row["segments"][idx]]
        node = f["nodes"][idx]
        axis = int(np.argmax(np.abs(f["basis"][0][:2])))
        h = (row["beam"], row["zone"]) in exterior
        level = round(row["z_m"] / 3.8)
        width = widths.get(node)
        faces = [rc.Face(*row[k]) for k in FACES]
        crossing, ld, gap, projection, margin, tail = "", "", "", "", "", ""
        lanes = ["", ""]
        paths = ""
        if width is None:
            kind = "WALL"
        else:
            sides = joints[node][axis]
            require(len(sides) == (1 if h else 2), "support topology")
            kind = "EXTERIOR" if h else "INTERIOR"
            db = max(face.diameter for face in faces)
            require(width >= 20 * db, "column width for beam bars")
            # ColumnBars trial. Project the near and far rows onto one transverse axis.
            # These are independent optimistic lanes. Joint orthogonal bars and ties
            # may reduce the clearance further. No bundle or contact credit.
            radius = (32 if level <= 13 else 25) / 2
            edge = width / 2 - 72
            obstacles = tuple((x, radius) for x in np.linspace(-edge, edge, 11))
            locations = [hooks._lanes(face, obstacles) for face in faces]
            gap = min(t[1] for t in locations)
            lanes = [hooks._fmt(t[0]) for t in locations]
            if h:
                ld = max(500 * db / (4.85 * 45**0.5), width - 40)
                tail = 12 * db
                planes = _staggered_returns(*faces)
                if planes:
                    projection, runs, _ = planes
                    paths = hooks._fmt(runs)
                    diameters = [
                        face.diameter for face in faces for _ in range(face.layers)
                    ]
                    margin = (
                        width
                        + min(x - 4.5 * d for x, d in zip(runs, diameters, strict=True))
                        - ld
                    )
            else:
                crossing = all(sides[1][k] == sides[-1][k] for k in FACES)
        yield {
            "beam": row["beam"],
            "zone": row["zone"],
            "level": level,
            "node": node,
            "axis": "XY"[axis],
            "support": kind,
            "width_mm": width,
            "through_pair_matches": crossing,
            "trial_lane_gap_mm": gap,
            "hook_ldh_mm": ld,
            "longest_tail_mm": tail,
            "top_lanes_mm": lanes[0],
            "bottom_lanes_mm": lanes[1],
            "trial_return_planes_mm": paths,
            "trial_stub_mm": projection,
            "tangent_margin_mm": margin,
            "release": "OPEN - wall development"
            if not width
            else "OPEN - opposing hook tails"
            if h and not projection
            else "OPEN - confined projection and 3D routing"
            if h
            else "OPEN - continuity and 3D routing",
        }


def _member(p, span, zones, level, clear, v, who, sway):
    """One physical span schedule with a conservative clear lap window."""
    x1, y1, x2, y2 = _stack(p, span)
    ends = ("START", "END")
    d = max(
        rc.effective_depth(1000, rc.Face(*r[k]), EDGE)
        for r in zones.values()
        for k in FACES
    )
    window = max(0, 1000 * clear - 2 * max(2 * d, 250 * clear))
    if "apex_node" in zones.get("MIDDLE", {}):
        window = 0.0
    ld = max(36 * r[k][1] for r in zones.values() for k in FACES)
    require(all(z in zones for z in ends), "missing end zone")
    return {
        "beam": span["beam"],
        "level": level,
        "band": band(level),
        "x1_m": x1,
        "y1_m": y1,
        "x2_m": x2,
        "y2_m": y2,
        "clear_span_mm": 1000 * clear,
        "start": zones["START"]["mark"],
        "middle": zones["MIDDLE"]["mark"] if "MIDDLE" in zones else "",
        "end": zones["END"]["mark"],
        "full_span": len({r["mark"] for r in zones.values()}) == 1,
        "link_schedule": frame._links(zones["START"]["hoops"]),
        "simple_gravity_kN": v,
        "gravity_layout": who,
        "sway_kN": sway,
        "lap_window_mm": window,
        "largest_Ld_mm": ld,
        "lap_length_fits": window >= ld,
        "splice": "No beam lap proposed. Check stock, continuity and qualified couplers.",
        "envelope": max(
            max(r["hoops"]["use"], r["analysis_use"]) for r in zones.values()
        ),
    }


def _summary(rev, use, labels):
    """Per-case flexure includes torque. Report shared transverse bound separately."""
    transverse = max(row["hoops"]["use"] for row in rev)
    for name in NAMES:
        for action in frame.ACTIONS:
            ix = [j for j, t in enumerate(labels) if t[:2] == (name, action)]
            block = use[:, ix]
            i, j = np.unravel_index(block.argmax(), block.shape)
            yield {
                "model": name,
                "group": action,
                "cases": len(ix),
                "checked": len(rev),
                "flags": int((block.max(axis=1) > 1).sum()),
                "peak": block[i, j],
                "beam": rev[i]["beam"],
                "zone": rev[i]["zone"],
                "case": labels[ix[j]][2],
                "shared_link_peak": transverse,
                "shared_link_flags": sum(row["hoops"]["use"] > 1 for row in rev),
            }


def _build(p, design, a, place, labels, baseline, out):
    b = design["beams"]
    spans = frame._layout(p, b)
    require(
        len(spans) == 750
        and len(b) == 1786
        and all(
            p["frames"][v["segments"][j]]["length"] > (v["half_width_m"][j] or 0.3)
            for v in spans.values()
            for j in (0, -1)
        ),
        "span geometry",
    )
    rev = _scheme(p, spans, baseline, report_unresolved=out.parent.name == "NET20_406")
    groups = defaultdict(dict)
    marks = {}
    for row in rev:
        row["level"] = round(row["z_m"] / 3.8)
        pitch = 75 if row["level"] in TRANSFER else 100
        key = tuple(row["top"] + row["bottom"] + [pitch])
        row["mark"] = marks.setdefault(key, f"B{len(marks) + 1:03d}")
        groups[row["beam"]][row["zone"]] = row
    gravity = _gravity(a, labels)
    caps = {}
    for beam, zones in groups.items():
        span = spans[beam]
        _clear, v, _who, sway = caps[beam] = _simple(gravity, span, zones)
        for row in zones.values():
            row["V_capacity_kN"] = max(row["V_capacity_kN"], v + sway)
            row["hoops"] = _links(row, 75 if row["level"] in TRANSFER else 100)
    use = np.zeros((len(rev), len(labels)))
    schedule = []
    unique = {}
    for i, (row, base) in enumerate(zip(rev, frame._schedule(b, rev), strict=True)):
        trace, use[i] = _demand(p, a, row, spans[row["beam"]], labels, place)
        j = int(use[i].argmax())
        row["analysis_use"] = use[i, j]
        details = _details(row)
        require(
            trace["flexure_use"] <= use[i, j] + 1e-7
            and trace["measured_V_kN"] <= row["V_analysis_kN"] + 1e-7
            and trace["measured_T_kNm"] <= row["T_kNm"] + 1e-7,
            "demand reconstruction",
        )
        details.update(
            mark=row["mark"],
            top=base["top"],
            bottom=base["bottom"],
            links=base["links"],
        )
        unique.setdefault(
            row["mark"],
            {
                k: v
                for k, v in details.items()
                if k
                not in (
                    "stress_MPa",
                    "outer_torsion_use",
                    "needed_mm2_per_m",
                    "steel_only_use",
                )
            },
        )
        segments = [p["frames"][j] for j in row["segments"]]
        span = spans[row["beam"]]
        require(
            row["segments"]
            == [
                idx
                for idx, kind in zip(span["segments"], span["zones"], strict=True)
                if row["zone"] == kind
            ],
            "zone identity",
        )
        schedule.append(
            dict(
                base,
                **{k: v for k, v in details.items() if k not in base},
                **trace,
                model_station_from_mm=1000 * (segments[0]["start"] - span["start_m"]),
                model_station_to_mm=1000 * (segments[-1]["end"] - span["start_m"]),
                band=band(row["level"]),
                analysis_use=use[i, j],
                analysis_case=" / ".join(labels[j]),
                screen="REVIEW"
                if max(use[i, j], row["hoops"]["use"]) > 1
                else "SECTION ONLY",
            )
        )
    members = [
        _member(p, spans[k], zones, zones["START"]["level"], *caps[k])
        for k, zones in groups.items()
    ]
    tables = {
        "Schedule": schedule,
        "Members": members,
        "Marks": list(unique.values()),
        "Ends": list(_anchors(p, rev, design["columns"])),
        "Summary": list(_summary(rev, use, labels)),
    }
    require(
        len(tables["Ends"]) == 1500
        and len(members) == 750
        and len(tables["Summary"]) == 42
        and len(apply_schedule(b, schedule)) == 1786,
        "incomplete beam schedules",
    )
    # Keep the per-layout flexure envelope behind each colour. Link demand
    # uses the common transverse design. IS initial is displayed separately.
    if out.parent.name == "NET20_406":
        checks = []
        for layout in NAMES:
            selected = [j for j, t in enumerate(labels) if t[0] == layout and t[1] != "IS_INITIAL"]
            ratios = use[:, selected]
            for i, zone in enumerate(schedule):
                j = selected[int(ratios[i].argmax())]
                bound = rev[i]["hoops"]["use"]
                checks.append(dict(layout=layout, beam=zone["beam"], zone=zone["zone"],
                                   mark=zone["mark"], case="Common shear and torsion envelope"
                                   if bound > use[i, j] else " / ".join(labels[j]),
                                   use=max(bound, use[i, j])))
        tables["ByLayout"] = checks
    for name, data in tables.items():
        save(out / (name + ".csv"), data)
    return tables


def build(source, study, out, *,net45=False):
    """Read verified M45 force domains. Do not substitute a wall or section sensitivity.
    [REF docs/validation/CHS457_BEAM_BARS.md]
    """
    p, d, a, place, labels = frame._load(source, study,net45=net45)
    b = d["beams"]
    baseline = frame._propose(p, b, a, place, frame._check(p, b, a, place))
    return _build(p, d, a, place, labels, baseline, out)
