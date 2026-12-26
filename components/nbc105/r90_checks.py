"""Retained R90 reinforcement and independent linear sensitivities.
[REF docs/validation/R90_FIXED_SECTIONS.md]
"""

import collections
import csv
import math
from functools import lru_cache
from types import SimpleNamespace

import numpy as np

from components.model import core_review as core
from components.nbc105 import r90_fixed_detail as fixed
from components.nbc105 import rc_section_design as rc
from components.nbc105.r90_fixed_detail import yielding_length_mm
from components.sections import retained_fvd
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE


@lru_cache(None)
def options(size, fy):
    """Generate column trial curves. [REF docs/validation/R90_FIXED_SECTIONS.md]"""
    from components.nbc105.size480_cages import transfer_options

    return [
        (
            area,
            label,
            rc.interaction(
                size,
                size,
                [(size / 2 + y, rc.bar_area(2 * r)) for x, y, r in pts],
                45,
                fy,
            ),
            gap,
        )
        for area, label, pts, curve, gap in transfer_options(size)
    ]


def attempts(a, payload, *, factor=core.AMPLIFICATION, faces=None):
    """Replay flagged elements. Only the default 2.75 represents the full screen. [REF NBC 105:2025 Annex B §6.2 p.94]"""
    from components.nonlinear_time_history.designed_reinforcement import beam_bars

    ids = [i for i, k in enumerate(a.names) if k.startswith("ESM_ULS_") or i == 0]
    act = SimpleNamespace(
        frame_g=a.frame_g[ids],
        frame_e=a.frame_e[ids] * (factor / core.AMPLIFICATION),
        signed=np.array(a.signed)[ids],
    )
    if faces is None:
        faces = core._beam_cuts(payload)
    groups = collections.defaultdict(list)
    for i, b in enumerate(a.frames):
        j = int(b["tag"]) - FRAME_SOLVER_TAG_BASE
        if b["category"] == "BEAM" and j not in faces:
            continue
        if (b["category"] == "BEAM" and b["section"] != "Beam 480*1000") or (
            b["category"] == "COLUMN"
            and b["section"] not in {"Col 1100*1100", "Col 1250*1250"}
        ):
            raise ValueError("Check the retained sections")
        v, _, _ = core.amplified_vectors(act, i, faces.get(j, (0.0, 1.0)))
        groups[b["category"], b["object"], b["section"]].extend(v)
    result = []
    for (family, member, section), vs in groups.items():
        v = np.array(vs)
        row = {
            "layout": a.selection["layout"],
            "family": family,
            "member": member,
            "section": section,
            "tension_kN": round(v[:, 0].max(), 3),
        }
        for fy in (500, 550):
            if family == "COLUMN":
                size = int(section.split("*")[-1])
                checks = []
                for area, label, curve, gap in options(size, fy):
                    u = rc.column_use(
                        SimpleNamespace(area=area),
                        -v[:, 0],
                        v[:, 1],
                        v[:, 2],
                        size=size,
                        edge=56,
                        fck=45,
                        fy=fy,
                        height_mm=3800,
                        curve=curve,
                    )
                    checks.append((max(u), label))
            else:
                checks = []
                for n, db in [(12, 32), (14, 32), (10, 36), (12, 36)]:
                    if (
                        n * rc.bar_area(db) > 0.025 * 480 * 1000
                        or (480 - 82 - n / 2 * db) / (n / 2 - 1) < db
                    ):
                        continue
                    bar = rc.Face(n, db, 2)
                    bars = beam_bars(480, 1000, [n, db, 2], [n, db, 2], [2, 16], 41)
                    weak = rc.interaction(
                        1000, 480, [(240 + y, w) for y, _, w in bars], 45, fy
                    )
                    strong = rc.beam_curve(480, 1000, bar, bar, 41, 45, fy)
                    u = rc.use(
                        abs(v[:, 1]), rc.moment_capacity(strong, -v[:, 0])
                    ) + rc.use(abs(v[:, 2]), rc.moment_capacity(weak, -v[:, 0]))
                    checks.append((max(u), f"{n} D{db} each face"))
            use, label = min(checks)
            row[f"trial_{fy}"] = label
            row[f"use_{fy}"] = float(use)
        result.append(row)
    return result


def shear_rows(layout, actions, beams, *, excluded_mm=0):
    """ULS tension in any combination fixes the pier limit across methods.
    [REF IS 16700:2023 §8.5.8 p.13, IS 456 Table 20; docs/validation/R90_FIXED_SECTIONS.md]
    """
    from components.nbc105.reinforcement_design import core_limits

    spans = {b["beam"]: b for b in beams}
    members = collections.defaultdict(list)
    for at, w in enumerate(actions.walls):
        members[w["kind"], w["member"]].append(at)
    if len(members) != 325 or len(spans) != 100:
        raise ValueError("Incomplete R90 wall cut set")
    names = actions.names
    uls = [
        i
        for i, n in enumerate(names)
        if n == "ULS_GRAVITY" or n.startswith("MRSM_ULS_")
    ]
    full = [i for i, n in enumerate(names) if "_SLS_" not in n]
    for (kind, key), indices in members.items():
        w = actions.walls[indices[0]]
        beam = kind == "COUPLING_BEAM"
        g, e = actions.wall_g[:, indices], actions.wall_e[:, indices]
        axial = (
            None if beam else float((-g[uls, ..., 0] - np.abs(e[uls, ..., 0])).min())
        )
        shear = (np.abs(g[..., 1]) + np.abs(e[..., 1])).max(axis=(1, 2))
        width = 1000 * float(w["thickness_m"]) - (0 if beam else excluded_mm)
        height = 1000 * (
            float(w["z_high_m"]) - float(w["z_low_m"]) if beam else float(w["length_m"])
        )
        depth = 0.8 * height
        if beam:
            angle = math.radians(spans[key]["diagonal_angle_deg"])
            depth = (height + 1000 * float(w["length_m"]) * math.tan(angle)) / 2
        limit = core_limits(
            fck=float(w["material"].removeprefix("M")),
            width=width,
            depth=height,
            force=float(shear.max()),
            axial_min=axial,
            wall_length=None if beam else height,
        )["is_limit_MPa"]
        # Keep the governing selection distinct from a comparison including ESM.
        all_tension = (
            not beam and (-g[full, ..., 0] - np.abs(e[full, ..., 0])).min() < 0
        )
        strict = limit / 2 if all_tension and axial >= 0 else limit
        any_limit = limit
        if not beam and axial >= 0 and (-g[..., 0] - np.abs(e[..., 0])).min() < 0:
            any_limit = limit / 2
        ceiling = limit * width * depth / 1000
        for method, state, count in (
            ("Gravity", "ULS", 1),
            ("ESM", "ULS", 8),
            ("MRSM", "ULS", 8),
            ("ESM", "SLS", 4),
            ("MRSM", "SLS", 4),
        ):
            picks = [
                i
                for i, n in enumerate(names)
                if (
                    n == "ULS_GRAVITY"
                    if method == "Gravity"
                    else n.startswith(f"{method}_{state}_")
                )
            ]
            if len(picks) != count or not np.isfinite(shear).all():
                raise ValueError("Incomplete or invalid shear records")
            i = max(picks, key=shear.__getitem__)
            ratio = shear[i] / ceiling
            yield {
                "layout": layout,
                "state": state,
                "method": method,
                "kind": kind,
                "member": key,
                "pair": names[i],
                "V_kN": shear[i],
                "d_mm": depth,
                "limit_MPa": limit,
                "gross_beam_or_pier_use": ratio * depth / height if beam else ratio,
                "all_uls_tension_use": ratio * limit / strict,
                "any_combination_limit_MPa": any_limit,
                "any_combination_use": ratio * limit / any_limit,
                "depth_use": ratio,
                "drop_pct": 100 * (1 - 1 / ratio) if ratio > 1 else 0.0,
            }


def at_same_end(actions, beam, angle, area):
    """Match shear, equivalent moment and axial envelopes at one end in one load pair.
    [REF NBC 105:2025 Annex A §5.5(2), printed pp. 78–79] [REF docs/validation/R90_FIXED_SECTIONS.md]
    """
    from components.nbc105.reinforcement_design import diagonal_forces

    at = next(i for i, v in enumerate(actions.walls) if v["member"] == beam["beam"])
    total = np.abs(actions.wall_g[:, at]) + np.abs(actions.wall_e[:, at])
    return float(
        rc.diagonal_steel_mm2(*diagonal_forces(total, beam["span_m"]), fy=500, angle_deg=angle).max()
        / area
    )


def replay(root, review, output):
    """Repeat the checks from verified linear records in a fresh folder.
    [REF docs/validation/R90_FIXED_SECTIONS.md]
    """
    from pathlib import Path

    from components.nbc105 import combination_checks as cc
    from components.nbc105 import reinforcement_design as rd
    from components.ui.opensees_studio_case import load_case

    def rows(name):
        with (review / name).open(encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file))

    cases, trials = rows("Combinations.csv"), rows("TrialBars.csv")
    totals, shear, bars, factors = [], [], [], []
    for layout in (f"M{i}" for i in range(7)):
        case = load_case(root / layout)
        sel = retained_fvd.selection(case)
        if not sel:
            raise ValueError(f"Unrecognized layout {layout}")
        folders = {
            q["case"]: Path(q["file"]).parent
            for q in cases
            if q["layout"] == layout and q["status"] == "SOLVER_OUTPUT"
        }
        if len(folders) != 49 or not all(
            path.resolve().is_relative_to(case.root.resolve())
            for path in folders.values()
        ):
            raise ValueError(f"Check the 49 source folders for {layout}")
        actions = rd.Actions(folders)
        if len(actions.names) != 25 or actions.names[0] != "ULS_GRAVITY":
            raise ValueError("Incomplete signed pairs")
        walls = rd.design_walls(actions)
        chosen = rd.design_coupling_beams(actions, walls)
        if (
            len(walls) != 225
            or len(chosen) != 100
            or any(b["reason"] or not np.isfinite(b["use"]) for b in chosen)
        ):
            raise ValueError("Missing walls or an unresolved diagonal group")
        individual = cc._coupling_beams(None, chosen, actions, None)
        for b, uses in zip(chosen, individual, strict=True):
            bars.append(
                {
                    "layout": layout,
                    "beam": b["beam"],
                    "interaction": b["use"],
                    "paired_case_max": float(max(uses)),
                    "same_end": at_same_end(
                        actions, b, b["diagonal_angle_deg"], b["diagonal_provided_mm2"]
                    ),
                    "required": int(b["diagonals_required"]),
                }
            )
        shear.extend(shear_rows(layout, actions, chosen))
        flagged = {
            (q["family"], q["member"])
            for q in trials
            if q["layout"] == layout and q["method"] == "ESM" and q["result"] == "FLAG"
        }
        indices = [
            i
            for i, q in enumerate(actions.frames)
            if (q["category"], q["object"]) in flagged
        ]
        actions.frames = [actions.frames[i] for i in indices]
        actions.frame_g, actions.frame_e = (
            actions.frame_g[:, indices],
            actions.frame_e[:, indices],
        )
        actions.selection = sel
        faces = core._beam_cuts(case.payload)
        for multiplier in (1.0, 1.375, 2.0, core.AMPLIFICATION):
            attempts_here = attempts(
                actions, case.payload, factor=multiplier, faces=faces
            )
            factors.extend(dict(factor=multiplier, **v) for v in attempts_here)
        if len(attempts_here) != len(flagged):
            raise ValueError("Unmatched Annex B members")
        totals.extend(attempts_here)
        print(layout, "checked", flush=True)
    if len(bars) != 700 or len(shear) != 11375 or len(totals) != 46:
        raise ValueError("Wrong review inventory. Use the retained R90 snapshot.")
    output.mkdir(parents=True, exist_ok=False)
    for name, values in [
        ("AnnexBTrials", totals),
        ("BraceFactors", factors),
        ("ShearBounds", list(sensitivity_bounds(shear))),
        ("ShearChecks", shear),
        ("Interactions", bars),
    ]:
        with (output / (name + ".csv")).open("x", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=values[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(values)


def sensitivity_bounds(shear):
    """Even full section depth is only an upper bound, not a design.
    [REF docs/validation/R90_HISTORY_LINKS.md]
    """
    groups = collections.defaultdict(list)
    for row in shear:
        gross = float(row["gross_beam_or_pier_use"])
        # Pier screen uses d = 0.8L. Beam gross ratio already uses full height.
        if row["kind"] == "PIER":
            gross *= 0.8
        groups[row["layout"], row["method"], row["state"], row["kind"]].append(
            (gross, row["member"], float(row["depth_use"]))
        )
    for (layout, method, state, kind), values in sorted(groups.items()):
        peak, worst, _ = max(values)
        yield {
            "layout": layout,
            "method": method,
            "state": state,
            "kind": kind,
            "checked": len(values),
            "flagged": sum(v[2] > 1 for v in values),
            "over_gross": sum(v[0] > 1 for v in values),
            "gross_peak": peak,
            "worst": worst,
            "minimum_drop_pct": 100 * max(0, 1 - 1 / peak) if peak else 0,
        }


def detailing(layout, design, payload):
    """Numerical checks of the saved common schedule. [REF docs/validation/R90_FIXED_SECTIONS.md]"""
    from components.nbc105.reinforcement_design import diagonal_anchorage_mm

    def row(scope, key, rules):
        flags = ", ".join(k for k, ok in rules.items() if not ok)
        return {
            "layout": layout,
            "check": scope,
            "member": key,
            "result": "FLAG" if flags else "WITHIN",
            "flags": flags,
        }

    # Repeat dimensional and steel checks at each physical span, since a
    # maximum of the two support faces controls both ends and midspan.
    from components.nbc105 import reinforcement_design as rd

    start = 0
    largest = max(face[1] for b in design["beams"] for face in (b["top"], b["bottom"]))
    for span in rd.beam_zones(payload):
        zones = list(dict.fromkeys(span["zones"]))
        rows = design["beams"][start : start + len(zones)]
        start += len(zones)
        if [(b["beam"], b["zone"]) for b in rows] != [(span["beam"], z) for z in zones]:
            raise ValueError("Beam schedule and spans differ")
        floor = 0.25 * max(
            (rc.Face(*b["top"]).area for b in rows if b["zone"] != "MIDDLE"),
            default=0.0,
        )
        clear = 1000 * (
            span["end_m"] - span["start_m"] - sum(v or 0 for v in span["half_width_m"])
        )
        for b in rows:
            w, h = b["width_mm"], b["depth_mm"]
            top, bot = rc.Face(*b["top"]), rc.Face(*b["bottom"])
            hoop = b["hoops"]

            def steel(face, h=h, w=w, floor=floor, b=b):
                d = rc.effective_depth(h, face, rd.COVER["BEAM"] + rd.HOOP_ALLOWANCE)
                ratio = face.area / (w * d)
                return (
                    face.count >= 2
                    and face.diameter >= 12
                    and face.area >= floor
                    and rc.beam_minimum_ratio(b["fck_MPa"], rd.FY) <= ratio <= 0.025
                )

            key = f"{b['beam']}/{b['zone']}"
            depth = min(
                rc.effective_depth(h, f, rd.COVER["BEAM"] + rd.HOOP_ALLOWANCE)
                for f in (top, bot)
            )
            pitch = (
                depth / 2
                if b["zone"] == "MIDDLE"
                else max(75, min(depth / 4, 8 * min(top.diameter, bot.diameter), 100))
            )
            yield row(
                "NBC A4.1",
                key,
                {
                    "width and clear span": w >= 200 and 4 * h <= clear + 1.0e-6,
                    "top and bottom": steel(top) and steel(bot),
                    "support steel": b["zone"] == "MIDDLE" or 2 * bot.area >= top.area,
                    "hoops": hoop["hoop_mm"] >= 8
                    and 0 < hoop["spacing_mm"] <= pitch
                    and hoop["use"] <= 1,
                },
            )
    if start != len(design["beams"]):
        raise ValueError("Unexpected beam schedule rows")
    for c in design["columns"]:
        h = c["hoops"]
        size = c["size_mm"]
        yield row(
            "NBC A4.2 and A4.3",
            c["column"],
            {
                "size": size >= max(300, 20 * largest),
                "steel": c["bars"] >= 8
                and c["bar_mm"] >= 12
                and 0.01 <= c["steel_ratio"] <= 0.04,
                "ties": h["hoop_mm"] >= 8
                and 0 < h["link_mm"] <= 300
                and 0 < h["middle_spacing_mm"] <= size / 2,
                "confinement": h["confined_length_mm"] >= max(size, 3800 / 6, 450)
                and 0 < h["spacing_mm"] <= min(size / 4, 8 * c["bar_mm"], 100)
                and h["ash_provided_mm2"] >= h["ash_needed_mm2"],
            },
        )
    for w in design["walls"]:
        t, length = w["thickness_mm"], w["length_mm"]
        # Wall line for §5.1.3. Show the separate local-pier interpretation.
        rules = {
            "coupled wall thickness": t >= 300,
            "line length/t": w["wall_length_mm"] >= 4 * t,
            "boundary trigger": w["edge_stress_MPa"] <= 0.2 * w["fck_MPa"]
            or w["end_zone_required"],
        }
        for key in ("web", "horizontal"):
            db, pitch = w[key + "_bars"]
            rules[key + " two curtains"] = (
                0 < db <= 0.1 * t
                and 0 < pitch <= min(length / 5, 3 * t, 450)
                and 2 * math.pi * db**2 / 4 / (pitch * t) >= 0.0025
            )
        if w["end_zone_required"]:
            hoops = w["end_hoops"]
            n, db = w["end_bars"]
            zone = w["end_zone_mm"]
            rules.update(
                {
                    "pier end length": math.isclose(zone, 0.2 * length),
                    "end steel": 0 < db <= 0.1 * t
                    and 0.008 <= n * math.pi * db**2 / 4 / (zone * t) <= 0.06,
                    "confinement area": hoops["ash_provided_mm2"]
                    >= hoops["ash_needed_mm2"],
                    "end compression": w["end_zone_strength_kN"]
                    >= w["end_zone_push_kN"],
                }
            )
        yield row("NBC A5.1 and A5.3", w["pier"], rules)
        yield row(
            "Local pier interpretation",
            w["pier"],
            {"local length/t below 4": length >= 4 * t},
        )
        if w["end_zone_required"]:
            yield row(
                "Practical guidance",
                w["pier"],
                {"end steel above 4%": w["end_ratio"] <= 0.04},
            )
        yield row("IS 8.5.1", w["pier"], {"wall thickness": t >= max(160, 3800 / 20)})
    for b in design["coupling_beams"]:
        n, db = b["diagonal_bars"]
        yield row(
            "IS 8.5.10 diagonal length screen",
            b["beam"],
            {
                "yield development": b["anchorage_mm"]
                >= yielding_length_mm(b["fck_MPa"], rd.FY, db)
            },
        )
        ld = diagonal_anchorage_mm(b["fck_MPa"], db)
        projection = b["anchorage_mm"]
        rules = {
            "width": b["width_matches_wall"],
            "anchorage": b["anchorage_mm"] >= ld,
            "plan seat": projection
            <= min(b["seat_lengths_mm"])
            - rd.COVER["WALL"]
            - rd.HOOP_ALLOWANCE
            - db / 2,
        }
        if b["diagonals_required"]:
            rules.update(
                {
                    "bars": n >= 4 and db >= 8,
                    "diagonal area": n * math.pi * db**2 / 4
                    >= b["diagonal_needed_mm2"],
                    "hoops": 0
                    < b["diagonal_hoops_mm"][1]
                    <= min(100, b["hoop_spacing_limit_mm"]),
                }
            )
        yield row("NBC A5.5", b["beam"], rules)
    for j in design["joints"]:
        yield row(
            "Joint schedule",
            str(j["node"]) + " " + j["direction"],
            {
                "joint shear": j["joint_shear"] == "PASS",
                "strong column": j["strong_column"] == "PASS"
                or (j["roof"] and j["strong_column"] == "WAIVED_AT_ROOF"),
            },
        )
    for s in design["slabs"]:
        yield row("Slab schedule", s["slab"], {"slab use": 0 <= s["use"] <= 1})
    for b in design["braces"]:
        yield row(
            "Annex B 6.1.1",
            b["brace"],
            {
                "inverted V": b["brace_layout"] == "Inverted V",
                "slenderness": 0
                < b["slenderness"]
                <= 6 * math.sqrt(200000 / rd.BRACE_FY),
            },
        )
    for z in design["dampers"]:
        yield row(
            "Reduced FVD only",
            z["storey"],
            {
                "sizing": z["Cd"] == 5200 and z["alpha"] == 0.4,
                "force": 0 <= z["force_use"] <= 1,
                "stroke": 0 <= z["stroke_use"] <= 1,
            },
        )


def summary_rows(tables):
    """Count failures within one scope at a time. [REF docs/validation/R90_FIXED_SECTIONS.md]"""
    bins = collections.defaultdict(list)
    for r in tables["Combinations"]:
        key = (r["layout"], "NBC force", r["method"], r["state"], r["group"])
        bins[key].append((r["checked"], r["checked"] - r["passed"], r["highest_use"]))
    for r in tables["Annex_B"]:
        value = r["interaction"]
        key = (r["layout"], "Annex B 6.2", r["method"], "ULS", r["family"])
        bins[key].append(
            (
                1,
                int(r["result"] == "FLAG"),
                value if isinstance(value, (float, int)) else math.inf,
            )
        )
    for r in tables["IS_shear"]:
        key = (r["layout"], "IS 8.5.8", r["method"], r["state"], r["kind"])
        value = r["any_combination_use"]
        bins[key].append((1, int(value > 1), value))
    for r in tables["Details"]:
        bins[r["layout"], "Schedule", "", "", r["check"]].append(
            (1, int(r["result"] == "FLAG"), 0)
        )
    for (layout, scope, method, state, group), values in sorted(bins.items()):
        yield {
            "layout": layout,
            "scope": scope,
            "method": method,
            "state": state,
            "group": group,
            "checks": sum(v[0] for v in values),
            "flags": sum(v[1] for v in values),
            "peak_use": max(v[2] for v in values) if method else "",
        }


def dashboard(output, tables):
    """Keep comparisons visible even when force checks are within limits.
    [REF docs/validation/R90_FIXED_SECTIONS.md]
    """
    from html import escape

    links = " · ".join(
        f'<a href="{key}.csv">{key.replace("_", " ")}</a>' for key in tables
    )
    note = ""
    if "Response" in tables:
        rows = tables["NBC_wall_shear"]
        note = ("<h2>Explicit line beams · ULS wall shear</h2><p>" + " · ".join(
            f"{method} peak {max(x['tau_MPa'] for x in rows if x['method']==method):.4f} MPa"
            for method in ("Gravity","ESM","MRSM")) +
            f" · {sum(x['result'] != 'CHECKED' for x in rows)} open of {len(rows)} checks.</p>"
            "<p>Response shows gravity-preloaded drift and first-order member spectra separately. "
            "Both use the same ESM reference. NBC_wall_shear checks the two curtains at both pier faces. "
            "Detail trials below are separate from the retained bars.</p>")
    if "Roof_option" in tables:
        note += ("<p>Roof_option checks straight anchorage envelopes. Joint_option checks link area. "
                 "Boundary_option screens mixed bars against the recorded actions. Beam_decision keeps "
                 "rejected alternatives separate. These are proposals. No steel plate credit in this analysis.</p>")
    if "Plate" in tables:
        from components.nbc105.p25_review import introduction
        note = introduction(output, tables) + note.replace("No steel plate credit in this analysis.", "Plate actions are extracted separately. Unchanged gross section checks are comparisons.")
    items = tables["Summary"]
    heading = "".join(f"<th>{k.replace('_', ' ').title()}</th>" for k in items[0])

    def line(item):
        cells = "".join(
            "<td>" + escape(f"{v:.6f}" if isinstance(v, float) else str(v)) + "</td>"
            for v in item.values()
        )
        return f'<tr class="{"flag" if item["flags"] else "ok"}">{cells}</tr>'

    rows = "".join(map(line, items))
    outcomes = "".join(
        "<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row.values()) + "</tr>"
        for row in tables["Outcome"]
    )
    follow = tables["Followup"]
    remaining = sum(x["column_ESM"] + x["beam_ESM"] for x in follow)
    n_shear = sum(x["capacity_shear_flags"] for x in follow)
    n_roof = sum(x["roof_ends_outside"] for x in follow)
    unresolved = sum(r["status"] != "PROPOSAL" for r in tables["Schedule"])
    local = sum(r["local_screen"] == "SHORT" for r in tables["Piers"])
    edge = sum(r["nbc_shear_use"] > 1 for r in tables["Short_piers"])
    (output / "Members.html").write_text(
        f"""<!doctype html><meta charset="utf-8">
<title>R90 | Member review</title>
<style>body{{max-width:1100px;margin:3em auto;font:16px/1.5 Segoe UI,sans-serif;color:#163550}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:5px 10px;text-align:left;border-bottom:1px solid #ddd}}
th{{position:sticky;top:0;background:#183853;color:white}}.flag{{background:#ffeddb;color:#873211}}
#only:checked ~ table .ok{{display:none}} a{{color:#095d94}}</style>
<h1>{"25 mm plate · " if "Plate" in tables else ""}R90 · M0–M6 member review{" · Explicit coupling beams" if "Response" in tables else ""}</h1>
<p>{links}</p>{note}
<p>Saved linear actions and common reinforcement. MRSM governs ULS. ESM is a comparison at ULS.
Force counts include repeated checks across combinations. SLS strength ratios are diagnostic.</p>
<p>Annex B and IS shear are separate comparisons. IS tension classification includes all saved pairs.
Schedule rows use the common envelope. Local pier proportions and 4% guidance are shown separately.
FVD values come from reduced sizing. No nonlinear or construction approval.</p>
<h2>Revised detailing · research only</h2>
<p><a href="Followup.csv">M0–M6 summary</a> · <a href="Equilibrium.csv">{remaining} ESM interaction flags after the side-bar trial</a>.
The column bound assumes symmetric reinforcement. The full 2.75 factor remains in force for this comparison.</p>
<p><a href="Beam_detail.csv">{n_shear} capacity shear flags across revised spans</a> ·
<a href="Beam_ends.csv">End runs and hooks</a> · <a href="Column_detail.csv">Columns and splice zones</a> ·
<a href="Joint_detail.csv">Joint hierarchy and ties</a>. A bending result alone cannot release a cage.</p>
<p><a href="Opening_paths.csv">{n_roof} opening ends exceed the straight roof envelope</a>.
Check the complete diagonal group, interruptions and confined terminations. Local NBC geometry stays separate from ACI terminology.</p>
<h2>Previous fixed-size trial and separate IS shear · ULS</h2>
<table><thead><tr><th>Layout</th><th>Method</th><th>Adjacent</th><th>Annex B saved flags</th><th>Trial flags</th><th>New flags</th>
<th>IS pier flags</th><th>IS header flags</th><th>Revised header flags</th><th>Above gross limit, both groups</th></tr></thead><tbody>{outcomes}</tbody></table>
<p><a href="Trial.csv">Common Fe500 trials</a> cover the affected objects in every adjacent case.
The saved bars remain active. Check shear, joint hierarchy, splices and confinement before adopting any trial.
<a href="IS_bounds.csv">IS shear</a> compares recorded demand with the original depth, proposed diagonal depth and full concrete depth.
The gross bound is an optimistic limit.</p>
<h2>Openings and short piers</h2>
<p><a href="Schedule.csv">Proposed bar schedule</a> · {len(tables["Schedule"])} headers · {unresolved} outside the section screen.
Each face uses 6 D36 or two rows of 5 D32 as listed, with separate diagonals. Jamb counts are per curtain. The face rows also serve as opening trim.
Verify full-height jambs, cut bars, anchorage paths, the base sill and congestion. See
<a href="Bar_options.csv">32, 36 and 40 mm seat checks</a>.</p>
<p><a href="Piers.csv">{local} local ratios below 4</a> across seven layouts.
<a href="Short_piers.csv">{edge} recorded short-pier shear exceedances</a>.
A wall-line ratio above 4 does not clear a short local segment.</p>
<h2>Saved schedule and original force screens</h2>
<input type="checkbox" id="only" checked> <label for="only">Show only rows with flags</label>
<table><thead><tr>{heading}</tr></thead><tbody>{rows}</tbody></table>""",
        encoding="utf-8",
    )


def opening_requirements(beam, walls):
    """Estimate interrupted web steel from the two adjoining pier grids.
    [REF NBC105-2025 Annex A §5.6 p.79, IS 16700:2023 §§8.5.2,8.5.10 p.13]
    [REF docs/validation/R90_FIXED_SECTIONS.md]
    """
    lo, hi = beam["opening_m"]
    sides = {}
    for w in walls:
        line, height, run = w["pier"].split("_")
        if line != beam["wall_line"]:
            continue
        z0, z1 = map(float, height[1:].split("-"))
        if abs(z1 - beam["z_m"]) > 0.001:
            continue
        a, b = map(float, run[1:].split("-"))
        if abs(b - lo) < 0.001 or abs(a - hi) < 0.001:
            side = "left" if abs(b - lo) < 0.001 else "right"
            if side in sides or z1 <= z0:
                raise ValueError("Ambiguous opening geometry")
            sides[side] = w, round(1000 * (z1 - z0), 3)
    if len(sides) != 2 or sides["left"][1] != sides["right"][1] or hi <= lo:
        raise ValueError("Missing or mismatched jambs for " + beam["beam"])
    height = sides["left"][1]

    def replacement(key, distance):
        # Two curtains interrupted, half the total required at each edge.
        # Enveloping both adjacent grids gives an estimate without claiming
        # to know the actual start offset of a reinforcement grid.
        candidates = []
        for wall, _ in sides.values():
            db, spacing = wall[key]
            if min(db, spacing) <= 0:
                raise ValueError("Invalid wall reinforcement")
            candidates.append(math.ceil(distance / spacing) * math.pi * db**2 / 4)
        return max(candidates)

    return {
        "member": beam["beam"],
        "opening_height_mm": height,
        "vertical_each_jamb_mm2": replacement("web_bars", round(1000 * (hi - lo), 3)),
        "horizontal_each_edge_mm2": replacement("horizontal_bars", height),
        "min_trim_bar_mm": 12,
        "status": "OPEN - confirm interrupted bars, trim, development and shear planes",
    }


def longitudinal_limit(beam):
    """IS 16700:2023 §8.5.11 Table 7, printed p.14. [REF docs/validation/R90_FIXED_SECTIONS.md]"""
    ratio = beam["span_m"] / beam["depth_m"]
    percent = 0.6 if ratio <= 1 else 1.2 if ratio < 2 else 1.5
    return {
        "member": beam["beam"],
        "span_over_depth": ratio,
        "limit_percent": percent,
        "limit_per_face_mm2": percent * 10000 * beam["depth_m"] * beam["thickness_m"],
        "status": "OPEN - longitudinal top and bottom schedule required",
    }


def common_review(root, output, *, beam_batch=None, plate=False):
    """Re-evaluate the installed common bars without selecting new steel.
    [REF docs/validation/R90_FIXED_SECTIONS.md]
    """
    import json

    from components.nbc105 import (
        combination_checks as cc,
    )
    from components.nbc105 import (
        common_design,
    )
    from components.nbc105 import (
        reinforcement_design as rd,
    )
    from components.shared.file_hashing import sha256_file
    from components.ui.opensees_studio_case import load_case

    layouts = [f"M{i}" for i in range(7)]
    from components.nbc105.r90_followup import beam_inputs, followup

    inputs = {}
    identities = {}
    bank = {}
    designs, tables = {}, collections.defaultdict(list)
    parts = {}
    if plate and not beam_batch:
        raise ValueError("P25 requires plated beam results")
    for name in layouts:
        print("Checking", name, flush=True)
        case = load_case(root / name)
        sel = retained_fvd.selection(case)
        if not sel:
            raise ValueError("Unrecognized R90 model or loads: " + name)
        path = rd.latest_design(case.root, case.model_sha256)
        if not path:
            raise ValueError("Missing common design: " + name)
        m = designs[name] = json.loads(path.read_bytes())
        identities[name] = {
            "model": case.model_sha256,
            "config": case.config_sha256,
            "loads": sel["loads"],
            "bars": sha256_file(path),
        }
        counts = {
            "beams": 1750,
            "columns": 450,
            "walls": 225,
            "coupling_beams": 100,
            "joints": 900,
            "slabs": 350,
            "braces": int(sel["braces"]),
        }
        if (
            m["model_sha256"] != case.model_sha256
            or m.get("common_bars", {}).get("layouts") != layouts
            or any(len(m[k]) != n for k, n in counts.items())
            or sum(z["legs"] for z in m["dampers"]) != int(sel["legs"])
        ):
            raise ValueError("Incomplete or inconsistent common schedule: " + name)
        if beam_batch:
            from components.nbc105.r90_beam_review import verified_cases, pier_shear
            files = verified_cases(case, beam_batch, tables, plate=plate)
        else:
            files = rd.design_folders(case.root, case.model_sha256)
        if (
            sorted(files) != sorted(m["combinations"])
            or len(files) != 49
            or any(
                not p.resolve().is_relative_to((beam_batch or case.root).resolve())
                for p in files.values()
            )
        ):
            raise ValueError("Expected 49 signed load cases: " + name)
        a = rd.Actions(files)
        if len(set(a.names)) != 25 or len(a.names) != 25 or a.names[0] != "ULS_GRAVITY":
            raise ValueError("Invalid load pairs: " + name)
        place = {
            int(row["tag"]) - FRAME_SOLVER_TAG_BASE: i for i, row in enumerate(a.frames)
        }
        if name == "M0":
            reference_payload = case.payload
        if beam_batch:
            tables["NBC_wall_shear"].extend(pier_shear(name, a, m, excluded_mm=25 if plate else 0))
            if plate:
                from components.nbc105.p25_review import extra
                extra(tables, case, a, m, files, beam_batch, identities[name])
                parts[name] = common_design.Part(case.payload, a, place)
            from components.nbc105.r90_corrective import wall_trials
            tables["Boundary_option"].extend(wall_trials(name, a, m))
        inputs[name] = beam_inputs(case.payload, a, place)
        uses = cc.member_uses(case.payload, m, a, place)
        for group, (members, values) in uses.items():
            if values.shape != (len(members), 25) or not np.isfinite(values).all():
                raise ValueError("Invalid member demands: " + name + " " + group)
        for row in cc.table(case.payload, m, a, place, state="", uses=uses):
            pair = row["case"]
            method = "Gravity" if pair == "ULS_GRAVITY" else pair.split("_")[0]
            row["state"] = "SLS" if "_SLS_" in pair else "ULS"
            tables["Combinations"].append(dict(layout=name, method=method, **row))
        checks = list(shear_rows(name, a, m["coupling_beams"]))
        tables["IS_shear"].extend(checks)
        tables["Details"].extend(detailing(name, m, case.payload))
        tables["Openings"].extend(
            dict(layout=name, **opening_requirements(b, m["walls"]))
            for b in m["coupling_beams"]
        )
        tables["IS_faces"].extend(
            dict(layout=name, **longitudinal_limit(b)) for b in m["coupling_beams"]
        )
        fixed.wall_review(name, m, a, checks, tables)
        if beam_batch:
            from components.nbc105.r90_corrective import roof_trials
            roof_trials(tables, m, a, name)
        if m["braces"]:
            for method in ("ESM", "MRSM"):
                subset = {
                    k: v
                    for k, v in files.items()
                    if k == "ULS_GRAVITY" or k.startswith(method + "_ULS_")
                }
                if len(subset) != 17:
                    raise ValueError("Incomplete Annex B input")
                act = rd.Actions(subset)
                neighbours = core.brace_neighbours(name, method, case.payload, act)
                adjacent = core.adjacent_capacity(
                    name, method, case.payload, act, m, neighbours
                )
                if not adjacent:
                    raise ValueError("Missing adjacent members: " + name)
                fixed.collect_vectors(bank, name, method, act, case.payload, adjacent)
                tables["Annex_B"].extend(adjacent)
    if common_design.different_bars(designs):
        raise ValueError("M0–M6 have different reinforcement schedules")
    tables["Trial"].extend(
        fixed.common_trial(bank, designs["M0"], tables["Annex_B"], options)
    )
    if any(
        [
            {k: v for k, v in x.items() if k != "layout"}
            for x in tables["Schedule"]
            if x["layout"] == name
        ]
        != [
            {k: v for k, v in x.items() if k != "layout"}
            for x in tables["Schedule"]
            if x["layout"] == "M0"
        ]
        for name in layouts[1:]
    ):
        raise ValueError("Proposed schedules differ across layouts")
    followup(tables, bank, designs["M0"], inputs, reference_payload)
    if beam_batch:
        from components.nbc105.r90_corrective import details
        details(tables, designs["M0"], reference_payload)
    tables["Outcome"] = list(fixed.outcome_rows(tables))
    tables["Summary"] = list(summary_rows(tables))
    if plate:
        from components.nbc105.p25_schedule import revised
        from components.nbc105.p25_review import comparison
        print("Designing common P25 bars", flush=True)
        revised(tables, parts, designs)
        tables["Comparison"] = list(comparison(tables))
    output.mkdir(parents=True, exist_ok=False)
    for title, rows in tables.items():
        with (output / (title + ".csv")).open(
            "w", encoding="utf-8-sig", newline=""
        ) as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    if plate:
        from components.nbc105.r90_plate_detail import audit
        for key, data in audit(root, output).items():
            title = "Detail_" + key
            tables[title] = data
            with (output / (title + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(data[0]))
                writer.writeheader()
                writer.writerows(data)
    dashboard(output, tables)
    fixed.seal(output, identities, beam=bool(beam_batch))
    print("[RESULT] " + str(output), flush=True)


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("review", type=Path, nargs="?")
    parser.add_argument("output", type=Path)
    parser.add_argument("--common", action="store_true")
    args = parser.parse_args()
    if args.common and args.review is None:
        common_review(args.root.resolve(), args.output.resolve())
    elif args.review and not args.common:
        replay(args.root.resolve(), args.review.resolve(), args.output.resolve())
    else:
        parser.error("Use root output --common or root review output")
