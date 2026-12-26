"""Fixed-size R90 research proposals. No change to the solver or approved bars.
[REF docs/source/components/nbc105/r90_fixed_detail.py.md]
"""

import math
from collections import defaultdict
from types import SimpleNamespace

import numpy as np

from components.model import core_review as core
from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE


def pier_geometry(w):
    """Show both wall-line and local interpretations. [REF NBC105-2025 Annex A §5.1.3 p.76]"""
    length, t, line = w["length_mm"], w["thickness_mm"], w["wall_length_mm"]
    if not 0 < t or not 0 < length <= line:
        raise ValueError("Invalid pier geometry")
    return {
        "member": w["pier"],
        "length_mm": length,
        "thickness_mm": t,
        "line_length_mm": line,
        "line_ratio": line / t,
        "local_ratio": length / t,
        "length_deficit_mm": max(0, 4 * t - length),
        "local_screen": "SHORT" if length < 4 * t else "WITHIN",
        "line_screen": "SHORT" if line < 4 * t else "WITHIN",
    }


def shear_bound(item, width, depth, trial_depth):
    """Bound V/(bd) even with d=D. kN, mm and MPa. [REF IS 16700:2023 §8.5.8 p.13]"""
    v, limit = item["V_kN"], item["any_combination_limit_MPa"]
    if not (
        math.isfinite(v)
        and v >= 0
        and width > 0
        and limit > 0
        and 0 < trial_depth <= depth
        and 0 < item["d_mm"] <= depth
    ):
        raise ValueError("Invalid fixed section shear inputs")
    need = v * 1000 / (limit * width)
    gross, trial = need / depth, need / trial_depth
    return {
        "method": item["method"],
        "state": item["state"],
        "kind": item["kind"],
        "member": item["member"],
        "V_kN": v,
        "limit_MPa": limit,
        "width_mm": width,
        "depth_mm": depth,
        "depth_needed_mm": need,
        "original_use": need / item["d_mm"],
        "trial_d_mm": trial_depth,
        "trial_use": trial,
        "gross_lower_bound": gross,
        "min_drop_pct": 100 * (1 - 1 / gross) if gross > 1 else 0.0,
        "classification": "ABOVE GROSS BOUND"
        if gross > 1
        else "DEPTH REVIEW"
        if trial > 1
        else "WITHIN",
    }


def schedule(b, trim, limit):
    """Fit an additional face row and reserve its clearance before designing diagonals.
    [REF NBC105-2025 Annex A §§5.5–5.6 pp.78–79, IS 16700:2023 §§8.5.2,8.5.11 pp.13–14]
    """
    width, depth, span = (
        round(b[k] * 1000, 6) for k in ("thickness_m", "depth_m", "span_m")
    )
    if (width, depth, span, b["fck_MPa"], rd.FY) != (600, 1500, 2000, 45, 500):
        raise ValueError("Review geometry or material outside R90")
    # Reserve each layer plus one clear diameter before refitting the diagonals.
    # Both options are proposals only. Retain the single layer where it suffices.
    db, layers, per_row = (36, 1, 6) if trim["horizontal_each_edge_mm2"] <= 6 * rc.bar_area(36) else (32, 2, 5)
    area = rc.bar_area(db)
    per_curtain = math.ceil(trim["vertical_each_jamb_mm2"] / (2 * area))
    face_count = layers * per_row
    face_area = face_count * area
    cover = rd.COVER["WALL"]
    hoop = rd.HOOP_ALLOWANCE
    clear = (width - 2 * (cover + hoop) - per_row * db) / (per_row - 1)
    inner_face = cover + hoop + (2 * layers - 1) * db
    reserve = inner_face + db
    seat = min(b["seat_lengths_mm"])
    # Reducing the search envelope affects geometry only. The concrete depth
    # and all recorded forces stay fixed. No credit for horizontal bars.
    group = rc.coupling_beam_bars(
        b["design_shear_kN"],
        b["N_kN"],
        thickness=width,
        depth=depth - 2 * (reserve - cover),
        span=span,
        fck=45,
        fy=rd.FY,
        wall_face=max(b["wall_bar_face_mm"], cover + hoop + db),
        bars=(16, 20, 25, 28, 32),
    )
    if not group:
        raise ValueError("No diagonal group in the reserved envelope for " + b["beam"])
    angle = math.radians(group["angle_deg"])
    diagonal_depth = (depth + span * math.tan(angle)) / 2
    gap = (
        depth
        - diagonal_depth
        - group["cage_mm"][1] / (2 * math.cos(angle))
        - inner_face
    )
    diagonal_area = group["count"] * rc.bar_area(group["db"])
    anchor = rd.diagonal_anchorage_mm(45, group["db"])
    # 1.25 Ld at fy for uncoated Fe500. Also cover NBC tension length.
    extension = math.ceil(
        max(yielding_length_mm(45, 500, db), rd.diagonal_anchorage_mm(45, db) / 1.5)
    )
    within = (
        trim["horizontal_each_edge_mm2"] <= face_area <= limit
        and clear >= db
        and gap >= db - 1e-6
        and group["needed_mm2"] <= diagonal_area
        and max(extension + db / 2, anchor + group["db"] / 2) + cover + hoop <= seat
    )
    return {
        "member": b["beam"],
        "sill": "BASE" if abs(b["z_m"] - 2.3) < 0.001 else "HEADER BELOW",
        "bar_mm": db,
        "jamb_bars_per_curtain": per_curtain,
        "jamb_provided_mm2": 2 * per_curtain * area,
        "jamb_run_mm": (2 * per_curtain - 1) * db,
        "jamb_height_mm": 3800,
        "face_bars_each": face_count,
        "face_layers": layers,
        "bars_per_layer": per_row,
        "clear_between_layers_mm": db if layers > 1 else None,
        "face_provided_mm2": face_area,
        "face_limit_mm2": limit,
        "face_clear_mm": clear,
        "extension_each_end_mm": extension,
        "seat_mm": seat,
        "diagonal_clear_mm": gap,
        "diagonal_count_each": group["count"],
        "diagonal_db_mm": group["db"],
        "across": group["across"],
        "deep": group["deep"],
        "angle_deg": group["angle_deg"],
        "diagonal_d_mm": diagonal_depth,
        "diagonal_anchor_mm": anchor,
        "diagonal_provided_mm2": diagonal_area,
        "diagonal_required_mm2": group["needed_mm2"],
        "diagonal_use": group["needed_mm2"] / diagonal_area,
        "hoop_mm": group["hoops_mm"][0],
        "hoop_pitch_mm": group["hoops_mm"][1],
        "sets": group["hoops_mm"][2],
        "status": "PROPOSAL" if within else "REVIEW",
    }


def wall_review(name, design, actions, checks, tables):
    """Tie the schedule, cut evidence and fixed-area limits to one layout.
    [REF docs/source/components/nbc105/r90_fixed_detail.py.md]
    """
    trim = {x["member"]: x for x in tables["Openings"] if x["layout"] == name}
    limits = {x["member"]: x for x in tables["IS_faces"] if x["layout"] == name}
    proposals = {}
    for b in design["coupling_beams"]:
        key = b["beam"]
        proposal = schedule(b, trim[key], limits[key]["limit_per_face_mm2"])
        for db in (32, 36, 40):
            count = math.ceil(trim[key]["horizontal_each_edge_mm2"] / rc.bar_area(db))
            gap = (600 - 112 - count * db) / (count - 1)
            length = math.ceil(yielding_length_mm(45, 500, db))
            available = min(b["seat_lengths_mm"]) - 56 - db / 2
            tables["Bar_options"].append(
                {
                    "layout": name,
                    "member": key,
                    "db_mm": db,
                    "face_count": count,
                    "face_clear_mm": gap,
                    "available_mm": available,
                    "face_extension_mm": length,
                    "straight_face_margin_mm": available - length,
                    "diagonal_length_mm": 54 * db,
                    "straight_diagonal_margin_mm": available - 54 * db,
                }
            )
        proposals[key] = proposal
        tables["Schedule"].append(dict(layout=name, **proposal))
        trim[key].update(
            status=proposal["status"]
            + " - verify interrupted grid, edge path and base sill",
            jamb_provided_mm2=proposal["jamb_provided_mm2"],
            horizontal_provided_mm2=proposal["face_provided_mm2"],
        )
        limits[key].update(
            status=proposal["status"] + " - horizontal bars only",
            top_mm2=proposal["face_provided_mm2"],
            bottom_mm2=proposal["face_provided_mm2"],
        )
    walls = {w["pier"]: w for w in design["walls"]}
    # rd.Actions validates the ordered pair, keeps its first label and both value vectors.
    cuts = defaultdict(set)
    for a in actions.walls:
        cuts[a["member"]].add(a["cut"])
    if (
        len(proposals) != 100
        or len(walls) != 225
        or actions.wall_g.shape[2:] != (2, 6)
        or any(cuts[k] != {"BOTTOM"} for k in walls)
    ):
        raise ValueError("Incomplete header or pier records")
    for w in walls.values():
        tables["Piers"].append(
            dict(
                layout=name,
                **pier_geometry(w),
                cuts="BOTTOM + TOP",
                nbc_shear_limit_MPa=w["shear_stress_limit_MPa"],
            )
        )
    for item in checks:
        key = item["member"]
        if item["kind"] == "PIER":
            wall = walls[key]
            dims = (wall["thickness_mm"], wall["length_mm"], item["d_mm"])
            if wall["length_mm"] < 4 * wall["thickness_mm"]:
                stress = item["V_kN"] * 1000 / (dims[0] * dims[2])
                tables["Short_piers"].append(
                    {
                        "layout": name,
                        "member": key,
                        "method": item["method"],
                        "state": item["state"],
                        "pair": item["pair"],
                        "stress_MPa": stress,
                        "nbc_shear_use": stress / wall["shear_stress_limit_MPa"],
                        "local_geometry": "SHORT",
                    }
                )
        else:
            dims = (600.0, 1500.0, proposals[key]["diagonal_d_mm"])
        tables["IS_bounds"].append(
            dict(layout=name, pair=item["pair"], **shear_bound(item, *dims))
        )


def yielding_length_mm(fck, fy, db):
    """Conditional single uncoated deformed bar in tension, M40 or higher.
    [REF IS 456:2000 §26.2.1 pp.42–43, IS 16700:2023 §8.5.10 p.13]
    """
    if not all(math.isfinite(x) and x > 0 for x in (fck, fy, db)) or fck < 40:
        raise ValueError("Check bar and concrete properties for bond strength")
    return 1.25 * db * fy / (4 * 1.9 * 1.6)


def collect_vectors(bank, name, method, act, payload, adjacent):
    """Keep every signed axial and biaxial demand including both clear cuts.
    [REF NBC105-2025 Annex B §6.2 p.94]
    """
    required = {(x["family"], x["member"]) for x in adjacent}
    faces = core._beam_cuts(payload)
    seen = set()
    for at, label in enumerate(act.frames):
        key = label["category"], label["object"]
        if key not in required:
            continue
        index = int(label["tag"]) - FRAME_SOLVER_TAG_BASE
        if key[0] == "BEAM" and index not in faces:
            continue
        values, _, _ = core.amplified_vectors(act, at, faces.get(index, (0.0, 1.0)))
        bank.setdefault(key, {}).setdefault((name, method), []).append(values)
        seen.add(key)
    if seen != required:
        raise ValueError("Incomplete Annex B force vectors")


def candidates(family, members, values, options):
    """Common uncapped G + 2.75 E sensitivity, Fe500 only, unchanged concrete.
    [REF docs/source/components/nbc105/r90_fixed_detail.py.md]
    """
    if family == "COLUMN":
        (c,) = members
        size = c["size_mm"]
        axial, my, mz = values.T
        for area, label, curve, clear in options(size, 500):
            if area + 1e-6 < rc.saved_cage(c).area or clear < 25 - 1e-6:
                continue
            use = rc.column_use(
                SimpleNamespace(area=area),
                -axial,
                my,
                mz,
                size=size,
                edge=56,
                fck=45,
                fy=500,
                height_mm=3800,
                curve=curve,
            )
            yield area, label, clear, use
        # Check the two extra single-perimeter sizes in the supplier range.
        for db in (28, 40):
            for k in range(4, 16):
                cage = rc.Cage(k, db)
                pitch = (size - 112 - db) / (k - 1)
                if not (
                    0.01 <= cage.area / size**2 <= 0.04
                    and cage.area >= rc.saved_cage(c).area
                    and db + max(1.5 * db, 40) <= pitch <= 300 - db - 32
                ):
                    continue
                use = rc.column_use(
                    cage,
                    -axial,
                    my,
                    mz,
                    size=size,
                    edge=56,
                    fck=45,
                    fy=500,
                    height_mm=3800,
                )
                yield cage.area, f"{cage.count} D{db}", pitch - db, use
    else:
        floor = max(rc.Face(*r[k]).area for r in members for k in ("top", "bottom"))
        for dia in (20, 25, 28, 32, 36, 40):
            for n in range(4, 21, 2):
                face = rc.Face(n, dia, 2)
                area = face.area
                d = rc.effective_depth(1000, face, 41)
                clear = (480 - 82 - n / 2 * dia) / (n / 2 - 1)
                if (
                    area < floor
                    or area > 0.025 * 480 * d
                    or clear < max(dia, 25)
                    or area < rc.beam_minimum_ratio(45, 500) * 480 * d
                ):
                    continue
                bars = [n, dia, 2]
                trial = dict(members[0], top=bars, bottom=bars)
                yield (
                    area,
                    f"{n} D{dia} per face, two layers",
                    clear,
                    core._beam_interaction(trial, values),
                )


def common_trial(bank, design, adjacent, options):
    """One proposal per object, rechecked across every applicable layout and method.
    [REF docs/source/components/nbc105/r90_fixed_detail.py.md]
    """
    members = defaultdict(list)
    for group, key in (("beams", "beam"), ("columns", "column")):
        for b in design[group]:
            members[key.upper(), b[key]].append(b)
    original = {
        (r["family"], r["member"], r["layout"], r["method"]): r for r in adjacent
    }
    if len(original) != len(adjacent) or set(original) != {
        (f, k, n, m) for (f, k), group in bank.items() for n, m in group
    }:
        raise ValueError("Unmatched Annex B results")
    for (family, key), cases in sorted(bank.items()):
        prior = [original[family, key, n, m] for n, m in cases]
        if all(r["result"] == "WITHIN" for r in prior):
            continue
        parts = [np.concatenate(v) for v in cases.values()]
        values = np.concatenate(parts)
        bounds = np.r_[0, np.cumsum([len(v) for v in parts])]

        def rank(c, bounds=bounds, cases=cases):
            area, _, _, u = c
            peaks = np.maximum.reduceat(u, bounds[:-1])
            # Keep both methods visible. Prefer a common pass, then minimise
            # unresolved governing MRSM cases before comparison-only ESM.
            return (
                sum(v > 1 for (_, m), v in zip(cases, peaks) if m == "MRSM"),
                sum(peaks > 1),
                max(1, max(peaks)),
                area,
            )

        menu = list(candidates(family, members[family, key], values, options))
        if not menu:
            raise ValueError(f"Empty fixed cage menu for {family} {key}")
        area, label, gap, uses = min(menu, key=rank)
        if np.isnan(uses).any():
            raise ValueError("Undefined interaction")
        for i, row in enumerate(prior):
            section = slice(bounds[i], bounds[i + 1])
            use = uses[section]
            worst = int(use.argmax())
            axial, my, mz = values[section][worst]
            peak = float(use[worst])
            yield {
                "layout": row["layout"],
                "method": row["method"],
                "family": family,
                "member": key,
                "saved": row["result"],
                "saved_peak": row["interaction"],
                "trial": label,
                "area_mm2": area,
                "area_basis": "each face" if family == "BEAM" else "total",
                "min_clear_mm": gap,
                "options": len(menu),
                "trial_use": peak if math.isfinite(peak) else "OUTSIDE N-M CURVE",
                "trial_screen": "WITHIN" if peak <= 1 else "FLAG",
                "P_kN": axial,
                "My_kNm": my,
                "Mz_kNm": mz,
                "scope": "Fe500 N-M sensitivity only. Check joints, shear, ties and anchorage before adoption.",
            }


def outcome_rows(tables):
    """Separate recorded and proposed checks without counting unchanged rows twice.
    [REF docs/source/components/nbc105/r90_fixed_detail.py.md]
    """
    changes = {
        (r["layout"], r["method"], r["family"], r["member"]): r for r in tables["Trial"]
    }
    for name in (f"M{i}" for i in range(7)):
        for method in ("ESM", "MRSM"):
            base = [
                r
                for r in tables["Annex_B"]
                if r["layout"] == name and r["method"] == method
            ]
            trials = [
                changes.get((name, method, r["family"], r["member"]), {}) for r in base
            ]
            new = [
                x.get("trial_screen", y["result"])
                for x, y in zip(trials, base, strict=True)
            ]
            shear = [
                r
                for r in tables["IS_bounds"]
                if r["layout"] == name and r["method"] == method and r["state"] == "ULS"
            ]
            if len(shear) != 325:
                raise ValueError("Incomplete IS ULS comparison")
            yield {
                "layout": name,
                "method": method,
                "adjacent": len(base),
                "saved_flags": sum(r["result"] == "FLAG" for r in base),
                "steel_trial_flags": new.count("FLAG"),
                "new_flags": sum(
                    x == "FLAG" and y["result"] == "WITHIN"
                    for x, y in zip(new, base, strict=True)
                ),
                "IS_pier_flags": sum(
                    r["original_use"] > 1 for r in shear if r["kind"] == "PIER"
                ),
                "IS_header_flags": sum(
                    r["original_use"] > 1 for r in shear if r["kind"] == "COUPLING_BEAM"
                ),
                "IS_proposed_header_flags": sum(
                    r["trial_use"] > 1 for r in shear if r["kind"] == "COUPLING_BEAM"
                ),
                "IS_above_gross_bound": sum(r["gross_lower_bound"] > 1 for r in shear),
            }


def seal(output, identities, *, beam=False):
    """Publish last so the GUI cannot link an incomplete report.
    [REF docs/source/components/nbc105/r90_fixed_detail.py.md]
    """
    import json

    from components.shared.file_hashing import sha256_file

    paths = [
        output / file
        for file in (
            "Members.html",
            "Outcome.csv",
            "Schedule.csv",
            "Piers.csv",
            "Short_piers.csv",
            "Trial.csv",
            "IS_bounds.csv",
            "Bar_options.csv",
            "Followup.csv",
            "Equilibrium.csv",
            "Beam_detail.csv",
            "Column_detail.csv",
            "Beam_ends.csv",
            "Opening_paths.csv",
            "Joint_detail.csv",
        )
    ]
    if beam:
        paths = sorted(output.glob("*.csv")) + [output / "Members.html"]
    data = {"study": identities, "files": {p.name: sha256_file(p) for p in paths}}
    (output / "Snapshot.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


def snapshot(case, *, beam=False, plate=False):
    """Find the latest sealed study for this layout. Never auto-apply a trial.
    [REF docs/source/components/nbc105/r90_fixed_detail.py.md]
    """
    import json

    from components.model.outrigger_layout import LOADS
    from components.shared.file_hashing import sha256_file
    from components.validation.report_folder import TOGETHER, reports_root

    root = reports_root(case.root) / TOGETHER / ("Beam_review" if beam else "Member_review")
    if plate:
        root = root.parent
    stamp = max(
        root.glob("P25_*/review/Snapshot.json" if plate else "*/Snapshot.json"), key=lambda p: p.stat().st_mtime_ns, default=None
    )
    if stamp is None:
        return None
    try:
        obj = json.loads(stamp.read_bytes())
        if set(obj["study"]) != {f"M{i}" for i in range(7)}:
            return None
        info = obj["study"][case.root.name]
        if plate:
            folder = stamp.parent.parent / case.root.name
            if (not beam or sha256_file(folder / "Plate.json") != info["spec"]
                    or sha256_file(folder / (case.root.name + ".py")) != info["python"]
                    or sha256_file(folder / (case.root.name + ".tcl")) != info["tcl"]
                    or not {"Plate.csv","Coverage.csv","Diagonal_trial.csv","Proposed_checks.csv",
                            "Comparison.csv","Detail_Headers.csv"} <= obj["files"].keys()
                    or any(sha256_file(stamp.parent / key) != value for key, value in obj["files"].items())):
                return None
        if info["model"] != case.model_sha256 or info["config"] != case.config_sha256:
            return None
        if sha256_file(case.root / LOADS) != info["loads"]:
            return None
        path = rd.latest_design(case.root, case.model_sha256)
        if path is None or sha256_file(path) != info["bars"]:
            return None
        if beam:
            for key in ("Response.csv", "NBC_wall_shear.csv", "Summary.csv", "Combinations.csv",
                        "Boundary_option.csv", "Roof_option.csv", "Joint_option.csv", "Beam_decision.csv"):
                if sha256_file(stamp.parent / key) != obj["files"][key]:
                    return None
        for key in (
            "Members.html",
            "Outcome.csv",
            "Schedule.csv",
            "Piers.csv",
            "Short_piers.csv",
            "Trial.csv",
            "IS_bounds.csv",
            "Bar_options.csv",
            "Followup.csv",
            "Equilibrium.csv",
            "Beam_detail.csv",
            "Column_detail.csv",
            "Beam_ends.csv",
            "Opening_paths.csv",
            "Joint_detail.csv",
        ):
            if sha256_file(stamp.parent / key) != obj["files"][key]:
                return None
        return {
            "page": str(stamp.parent / "Members.html"),
            "schedule": str(stamp.parent / "Schedule.csv"),
            "summary": str(stamp.parent / "Outcome.csv"),
            "detailing": str(stamp.parent / "Followup.csv"),
            "opening_paths": str(stamp.parent / "Opening_paths.csv"),
            "scope": "R90 saved actions and fixed-size proposals. No automatic model change.",
        }
    except (OSError, ValueError, KeyError, TypeError):
        return None
