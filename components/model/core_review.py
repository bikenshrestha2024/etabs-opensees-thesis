"""Audit saved wall cuts directly, including partial M0 to M6 reruns.

[REF docs/source/components/model/core_review.py.md]
"""
import csv
import math
from collections import defaultdict
from pathlib import Path

from components.model import linear_layout_matrix as matrix
from components.model.outrigger_layout import CONFIG, MODEL, PRESETS
from components.model.run_all_checks import FOLDER, STATUS
from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.nbc105.linear_foundation_combinations import WALL_ACTIONS
from components.nbc105.reinforcement_design import DIAGONAL_DEG, connected_lengths, core_limits, latest_design, nbc_failure
from components.shared.file_hashing import sha256_file


def envelopes(name, entries):
    """Recover signed axial extrema before testing both faces. [REF docs/source/components/model/core_review.py.md]"""
    groups = defaultdict(list)
    inventory = None
    for entry in entries:
        case = entry["case"]
        seen = set()
        with Path(entry["file"]).with_name(WALL_ACTIONS).open(encoding="utf-8-sig", newline="") as stream:
            for r in csv.DictReader(stream):
                key = (r["kind"], r["member"], r["z_low_m"], r["z_high_m"], r["cut"],
                       r["length_m"], r["thickness_m"], r["material"])
                n, v = -float(r["P_kN"]), abs(float(r["V_in_kN"]))
                matrix.check(r["combination"] == case and key not in seen and math.isfinite(n) and math.isfinite(v),
                             f"Repeated, invalid or mismatched cut in {case}")
                seen.add(key)
                groups[key[:2]].append((v, n, case, key))
        if inventory is None:
            inventory = seen
        matrix.check(seen == inventory, f"Changed cut inventory in {case}")
    matrix.check(len(groups) == 325 and sum(k == "PIER" for k, _ in groups) == 225 and
                 sum(k == "COUPLING_BEAM" for k, _ in groups) == 100,
                 "Expected all 225 piers and 100 coupling beams.")
    whole = connected_lengths([dict(kind=kind, member=member) for kind, member in groups])
    for (kind, member), records in sorted(groups.items()):
        force, _, case, key = max(records)
        beam = kind == "COUPLING_BEAM"
        faces = {"LEFT", "RIGHT"} if beam else {"BOTTOM", "TOP"}
        cuts = {r[-1][2:5] for r in records}
        matrix.check(all((lo, hi, face) in cuts for lo, hi, _ in cuts for face in faces)
                     and {r[-1][4] for r in records} == faces and len({r[-1][5:] for r in records}) == 1,
                     "Missing face or mixed properties in " + member)
        grade = float(key[7].removeprefix("M"))
        width = float(key[6]) * 1000
        height = (float(key[3]) - float(key[2]) if beam else float(key[5])) * 1000
        wall = whole.get(member)          # None for a coupling beam, which is only the part above a door
        _, low_n, axial_case, axial_key = min(records, key=lambda r: r[1])
        minimum = None if beam else low_n
        # NBC 105:2025 Annex A §§5.1–5.2, pp. 76–77 for piers and §§5.5–5.6,
        # pp. 78–80, Fig. 5-1 for coupling details. The ceiling below is a side
        # reference only (IS 16700:2023 §8.5.8, p. 13 and IS 456 Table 20, p. 73).
        limit = core_limits(fck=grade, width=width, depth=height, force=force, axial_min=minimum, wall_length=wall)
        ceiling = limit["is_limit_MPa"] * width * height * (1. if beam else .8) / 1000
        gravity_v = max((v for v, _, label, _ in records if label == "ULS_GRAVITY"), default=None)
        excess = max(0., force - ceiling)
        yield dict(layout=name, member=member, kind=kind, z_m=float(key[2]), V_kN=force,
                   max_gravity_V_kN=gravity_v, gravity_use_vs_envelope_limit=None if gravity_v is None else gravity_v / ceiling,
                   shear_ceiling_kN=ceiling, excess_kN=excess,
                   required_drop_pct=100 * excess / force if force else 0.,
                   axial_case=None if beam else axial_case, axial_face=None if beam else axial_key[4],
                   axial_z_m=None if beam else float(axial_key[2]),
                   width_mm=width, D_or_length_mm=height, N_min_kN=minimum, **limit,
                   length_ratio=None if beam else height / width,
                   wall_length_mm=wall, wall_length_ratio=None if beam else wall / width,
                   max_width_at_ratio_4_mm=None if beam else wall / 4,
                   width_conflict_at_fixed_V=None if beam else limit["is_min_width_at_fixed_V_mm"] > wall / 4,
                   NBC_wall_limit_MPa=None if beam else .62 * math.sqrt(grade),
                   NBC_pier_over=None if beam else limit["is_shear_MPa"] > .62 * math.sqrt(grade),
                   tension_IS_over=not beam and minimum < 0 and limit["is_shear_use"] > 1,
                   case=case, face=key[4])


def by_method(name, entries, members):
    """Compare each method against one frozen ULS reference. [REF docs/source/components/model/core_review.py.md]"""
    limits = {(m["kind"], m["member"]): m["shear_ceiling_kN"] for m in members}
    for state, method, count in (("ULS", "Gravity", 1), ("ULS", "ESM", 16), ("ULS", "MRSM", 16),
                                 ("SLS", "ESM", 8), ("SLS", "MRSM", 8)):
        group = [e for e in entries if e["state"] == state and e["file"] and
                 (e["case"] == "ULS_GRAVITY" if method == "Gravity" else e["case"].startswith(method + "_"))]
        matrix.check(len(group) == len({e["case"] for e in group}) == count, f"Check {name} {method} {state}")
        result = list(envelopes(name, group))
        matrix.check({(r["kind"], r["member"]) for r in result} == limits.keys(), "Different section IDs")
        for kind in ("PIER", "COUPLING_BEAM"):
            subset = [r for r in result if r["kind"] == kind]
            for r in subset:
                r["use"] = r["V_kN"] / limits[kind, r["member"]]
            peak = max(subset, key=lambda r: r["use"])
            yield dict(layout=name, state=state, method=method, kind=kind, cases=count, members=len(subset),
                       over_reference=sum(r["use"] > 1 for r in subset), peak_ratio=peak["use"],
                       member=peak["member"], face=peak["face"], V_kN=peak["V_kN"], case=peak["case"],
                       scope="ULS envelope component" if method != "ESM" and state == "ULS" else "Diagnostic only")


def fit_check(member, widths):
    """Fixed-force redesign bounds only. [REF docs/source/components/model/core_review.py.md]"""
    if member["kind"] == "PIER":
        # For rectangular strips, b <= L/4 and d = 0.8L, hence b*d <= 0.2L².
        length = math.sqrt(5000 * member["V_kN"] / member["is_limit_MPa"])
        return dict(min_length_at_ratio_4_mm=length,
                    length_shortfall_at_ratio_4_mm=max(0., length - member["D_or_length_mm"]))
    if not widths:
        return {}
    # Each opening in this fixed grid lies between an end and a centre pier.
    seat = min(member["width_mm"], 1000 * min(widths[:2]))
    bound = 1000 * member["V_kN"] / (seat * member["D_or_length_mm"])
    return dict(no_spread_width_mm=seat, no_spread_gross_MPa=bound,
                no_spread_gross_over=bound > member["is_limit_MPa"])


def diagonal_projection(beam, shorter_pier_mm, angle_deg=None):
    """Straight-bar geometry only. [REF docs/source/components/model/core_review.py.md]"""
    angle_deg = beam.get("diagonal_angle_deg", DIAGONAL_DEG) if angle_deg is None else angle_deg
    angle = math.radians(angle_deg)
    if not 0 < angle < math.pi / 2 or not shorter_pier_mm > 0:
        raise ValueError("Check the diagonal angle and available pier length")
    offset = 500 * (beam["depth_m"] - beam["span_m"] * math.tan(angle))
    anchor = beam["anchorage_mm"]
    projection = anchor * math.cos(angle) if anchor else None
    return dict(beam=beam["beam"], diagonal_required=beam["diagonals_required"], angle_deg=angle_deg,
                bars_per_diagonal=beam["diagonal_bars"][0] if beam["diagonal_bars"] else None,
                bar_mm=beam["diagonal_bars"][1] if beam["diagonal_bars"] else None,
                centroid_from_edge_mm=offset, trial_anchor_mm=anchor, projection_mm=projection,
                short_pier_mm=shorter_pier_mm, AXIAL_ENVELOPE_kN=beam["N_kN"],
                geometric_clash=offset <= 0 or (projection >= shorter_pier_mm if projection else None),
                detail_review="Check cage fit, axial interaction, development and edge steel")


def vertical_screen(payload):
    """Flag potential NBC §4.3 triggers without inferring omitted data. [REF docs/source/components/model/core_review.py.md]"""
    beams = defaultdict(list)
    above, below, ends = set(), set(), set()
    xyz = payload["nodes"]
    for member in payload["frames"]:
        i, j = member["nodes"]
        if member["category"] == "COLUMN":
            low, high = sorted((i, j), key=lambda n: xyz[str(n)][2])
            above.add(low)
            below.add(high)
        elif member["category"] == "BEAM":
            beams[member["object"]].append(member)
            ends.update((i, j))
    vertical = below | {n for panel in payload["shells"] if panel["category"] == "SHEAR WALL"
                        for n in panel["nodes"]}
    spans = {k: sum(r["length"] for r in rows) for k, rows in beams.items()}
    free = [k for k, rows in beams.items() if spans[k] > 5 and
            (min(rows, key=lambda r: r["start"])["nodes"][0] not in vertical or
             max(rows, key=lambda r: r["end"])["nodes"][1] not in vertical)]
    return dict(max_beam_object_m=max(spans.values(), default=None), long_objects=sum(v >= 20 for v in spans.values()),
                possible_cantilevers=len(free), possible_transfer_nodes=len((above & ends) - vertical))


def compare_members(previous, current, *, resized=False):
    """Match cuts by member even when the critical face changes. [REF docs/source/components/model/core_review.py.md]"""
    def index(items):
        result = {(r["layout"], r["kind"], r["member"]): r for r in items}
        matrix.check(len(result) == len(items), "Duplicate wall member in comparison")
        return result

    old, new = index(previous), index(current)
    matrix.check(old.keys() == new.keys(), "Different wall member inventory")
    rows = []
    for key, b in new.items():
        a = old[key]
        matrix.check(a["D_or_length_mm"] == b["D_or_length_mm"] and
                     (resized or a["width_mm"] == b["width_mm"]), "Changed wall section")
        before, after = a["is_shear_use"] > 1, b["is_shear_use"] > 1
        rows.append(dict(layout=key[0], kind=key[1], member=key[2],
                         old_width_mm=a["width_mm"], new_width_mm=b["width_mm"],
                         change=("STILL OVER" if after else "BELOW AFTER") if before else
                                ("NEW EXCESS" if after else "WITHIN SCREEN"),
                         old_V_kN=a["V_kN"], new_V_kN=b["V_kN"], delta_kN=b["V_kN"]-a["V_kN"],
                         old_limit_MPa=a["is_limit_MPa"], new_limit_MPa=b["is_limit_MPa"],
                         old_use=a["is_shear_use"], new_use=b["is_shear_use"],
                         drop_needed_pct=b["required_drop_pct"], old_case=a["case"], new_case=b["case"]))
    return rows


def shear_summary(pairs):
    """Count new and cleared flags separately. [REF docs/source/components/model/core_review.py.md]"""
    groups = defaultdict(list)
    for row in pairs:
        groups[row["layout"], row["kind"]].append(row)
    for (layout, kind), group in sorted(groups.items()):
        worst = max(group, key=lambda r: r["new_use"])
        yield dict(layout=layout, kind=kind, members=len(group),
                   old_over=sum(r["old_use"] > 1 for r in group),
                   new_over=sum(r["new_use"] > 1 for r in group),
                   new_excess=sum(r["change"] == "NEW EXCESS" for r in group),
                   below_after=sum(r["change"] == "BELOW AFTER" for r in group),
                   governing_member=worst["member"], max_use=worst["new_use"],
                   drop_needed_pct=worst["drop_needed_pct"], case=worst["new_case"])


def location_summary(pairs):
    """Keep repeated failures at one location together. [REF docs/source/components/model/core_review.py.md]"""
    groups = defaultdict(list)
    for row in pairs:
        groups[row["kind"], row["member"]].append(row)
    for (kind, member), group in sorted(groups.items()):
        by_layout = {r["layout"]: r for r in group}
        matrix.check(len(group) == len(PRESETS) and set(by_layout) == set(PRESETS),
                     "Missing or repeated layout at " + member)
        worst = max(group, key=lambda r: r["new_use"])
        over = sorted(r["layout"] for r in group if r["new_use"] > 1)
        yield dict(kind=kind, member=member, old_over=sum(r["old_use"] > 1 for r in group),
                   new_over=len(over), over_layouts=" ".join(over), governing_layout=worst["layout"],
                   peak_use=worst["new_use"], drop_needed_pct=worst["drop_needed_pct"],
                   governing_case=worst["new_case"],
                   **{name: by_layout[name]["new_use"] for name in sorted(PRESETS)})


def check_nodal_change(original, revised, change):
    """Check the rectangular mesh by node. [REF docs/source/components/model/core_review.py.md]"""
    masses = original["nodal_mass"]
    matrix.check(masses.keys() == revised["nodal_mass"].keys() and change.keys() <= masses.keys(),
                 "Changed mass node inventory")
    peak = max(abs((revised["nodal_mass"][k] - mass) * 9.81 - change.get(k, 0.))
               for k, mass in masses.items())
    matrix.check(math.isfinite(peak) and peak < 1.e-6, "Nodal mass change disagrees with shell weight")
    for field in ("gravity", "unfactored_patterns"):
        a, b = (m[field]["Self Weight"] for m in (original, revised))
        matrix.check(a.keys() == b.keys() == masses.keys(), "Missing self-weight nodes")
        for node in a:
            matrix.check(math.isclose(a[node][2] - b[node][2], change.get(node, 0.), abs_tol=1.e-6),
                         "Nodal load change disagrees with shell weight")
    return peak


def check_resize(models, configs):
    """Audit permitted section and weight changes only. [REF docs/source/components/model/core_review.py.md]"""
    from components.model.core_trial import _same_frame, beam_name, resize_plan
    from components.model.wall_effective_stiffness import torsion_trial
    original, revised = models
    base, new = [cfg["core_trial"] for cfg in configs]
    plan = new["resize"]
    deep = plan["beam_m"] if plan["beam_m"] != [.6, .8] else False
    changed_widths = dict(zip((.5, .75, .7, 1.), [*new["widths_m"][:3], new["transfer_y_m"]], strict=True))
    matrix.check("resize" not in base and base["widths_m"] == [.5, .75, .7, .5] and base["transfer_y_m"] == 1.
                 and plan == resize_plan(new["widths_m"], new["transfer_y_m"], plan["slab_m"], deep),
                 "Choose the matching Fixed G reference")
    for cfg, model in zip(configs, models):
        matrix.check(len(torsion_trial(cfg, model)) == 42, "Unexpected torsion candidates")
    if deep:
        matrix.check(configs[1]["section_overrides"].pop("Beam 600*800") == dict(
            assigned_section=beam_name(deep), width_m=deep[0], depth_m=deep[1]), "Unexpected beam override")
    for field in ("aw_m2", "widths_m", "transfer_y_m", "resize"):
        new.pop(field)
        base.pop(field, None)
    matrix.check(configs[0] == configs[1], "Changed settings beyond the section study")
    matrix.check(all(_same_frame(a, b, False, deep) for a, b in zip(
        original.pop("frames"), revised.pop("frames"), strict=True)), "Frame layout or material changed")
    delta = 0.
    change = defaultdict(float)
    for a, b in zip(original.pop("shells"), revised.pop("shells"), strict=True):
        pa, pb = a["properties"], b["properties"]
        matrix.check(b == dict(a, properties=dict(pa, property=pb["property"], thickness=pb["thickness"])),
                     "Changed panel connectivity or material")
        if b["category"] == "FLOOR":
            matrix.check(pa["thickness"] == .15 and pb["thickness"] == plan["slab_m"], "Unexpected slab")
        else:
            matrix.check(b["category"] == "SHEAR WALL" and
                         pb["thickness"] == changed_widths.get(pa["thickness"]), "Unexpected wall thickness")
        weight = a["area"] * pa["weight"] * (pb["thickness"] - pa["thickness"])
        delta += weight
        for node in a["nodes"]:
            change[str(node)] += weight / len(a["nodes"])
    residual = check_nodal_change(original, revised, change)
    for m in models:
        for field in ("joint_volume_weight_audit", "slab_self_weight_audit", "load_provenance"):
            m.pop(field)
        for field in ("gravity", "unfactored_patterns"):
            m[field].pop("Self Weight")
    for field in ("gravity_by_pattern_kN", "nodal_mass", "total_downward_load_kN"):
        def value(m):
            if field == "gravity_by_pattern_kN":
                return m[field].pop("Self Weight")
            if field == "nodal_mass":
                return math.fsum(m.pop(field).values()) * 9.81
            return m.pop(field)
        matrix.check(math.isclose(value(revised) - value(original), delta, abs_tol=1.e-5),
                     f"Section weights do not reconcile with {field}")
    matrix.check(original == revised, "Changed model beyond the section study")
    return delta, residual


def _load_pair(before, after):
    models, configs = [], []
    for path in (before, after):
        data, cfg = matrix.read(path / MODEL), matrix.read(path / CONFIG)
        matrix.check(data.pop("config_sha256") == sha256_file(path / CONFIG), "Model and configuration mismatch")
        models.append(data)
        for field in ("source_export", "source_sha256"):
            cfg["outrigger_layout"].pop(field)
        configs.append(cfg)
    return models, configs


def _sizing_row(folder, book):
    members = [r for r in book["Core"] if r["layout"] == "M5"]
    matrix.check(len(members) == 325, f"Incomplete M5 ULS results at {folder}")
    trial = matrix.read(folder / "M5" / CONFIG)["core_trial"]
    plan = trial.get("resize", dict(slab_m=.15, beam_m=[.6, .8]))
    def mm(values):
        return " / ".join(str(round(x*1000)) for x in values)
    row = dict(study=folder.name, beam_mm=mm(plan["beam_m"]), slab_mm=round(plan["slab_m"]*1000),
               wall_mm=mm(trial["widths_m"]), transfer_mm=round(trial["transfer_y_m"]*1000),
               short_piers=sum("THICKNESS" in r["core_flags"] for r in members))
    for kind, key in (("PIER", "pier"), ("COUPLING_BEAM", "coupling")):
        subset = [r for r in members if r["kind"] == kind]
        peak = max(subset, key=lambda r: r["is_shear_use"])
        row[key + "_over"] = sum(r["is_shear_use"] > 1 for r in subset)
        row[key + "_peak"] = peak["is_shear_use"]
        row[key + "_governing"] = peak["member"]
    row["model"] = sha256_file(folder / "M5" / MODEL)
    row["config"] = sha256_file(folder / "M5" / CONFIG)
    return row


def compare_shell_trial(root, baseline, tables, pilots=()):
    """Require the same physical model and source settings on each side. [REF docs/source/components/model/core_review.py.md]"""
    baseline = Path(baseline).resolve()
    other = collect(baseline)
    pairs = []
    for name in PRESETS:
        before, after = baseline / name, root / name
        models, configs = _load_pair(before, after)
        current = configs[1]["core_trial"]
        resized = "resize" in current
        if resized:
            delta, residual = check_resize(models, configs)
            row = next(r for r in tables["Progress"] if r["layout"] == name)
            row["shell_weight_change_kN"] = delta
            row["max_mass_delta_residual_kN"] = residual
            ids = current.get("beam_shell_objects", [])
        elif "compatibility_candidates" in current:
            from components.model.wall_effective_stiffness import torsion_trial
            matrix.check(len(torsion_trial(configs[1], models[1])) == 42, "Unexpected torsion screen")
            current.pop("compatibility_candidates")
            ids = current.get("beam_shell_objects", [])
        elif current.pop("guided_header", False):
            ids = current.get("beam_shell_objects", [])
        else:
            ids = current.pop("beam_shell_objects", [])
        matrix.check(len(set(ids)) == 100 and configs[0] == configs[1] and models[0] == models[1],
                     f"{name} requires matched wall and header trials, including loads, nodes and members")
        sides = []
        for book, path in ((other, before), (tables, after)):
            members = [r for r in book["Core"] if r["layout"] == name]
            matrix.check(len(members) == 325, f"Incomplete wall actions for {path}")
            sides.append(members)
        pairs.extend(compare_members(*sides, resized=resized))
    tables["ShearSummary"] = list(shear_summary(pairs))
    tables["Locations"] = sorted(location_summary(pairs),
                                 key=lambda r: (-r["new_over"], -r["peak_use"]))
    tables["ShearChanges"] = pairs
    if pilots:
        matrix.check(all("shell_weight_change_kN" in r for r in tables["Progress"]),
                     "Sizing pilots require a resized study and Fixed G")
        results = [_sizing_row(baseline, other), _sizing_row(root, tables)]
        for pilot in dict.fromkeys(Path(p).resolve() for p in pilots):
            if pilot in (root, baseline):
                continue
            check_resize(*_load_pair(baseline / "M5", pilot / "M5"))
            results.append(_sizing_row(pilot, collect(pilot)))
        matrix.check(len({r["study"] for r in results}) == len(results), "Duplicate study names")
        tables["Sizing"] = results


def brace_screen(slenderness, fy, e=200000., *, pattern="X"):
    """Use the actual leg geometry. [REF NBC 105:2025 Annex B §6.1.1, p. 93, Eqs. 6.1.1–2]"""
    from components.nbc105.annex_b_steel_detailing import concentric_brace_slenderness
    # Pass the already computed K L/r normalised to a unit radius.
    if pattern not in ("X", "V", "Inverted V"):
        raise ValueError("Unverified brace geometry")
    result = concentric_brace_slenderness(brace_type=pattern, brace_length_mm=slenderness,
                                         effective_length_factor=1., radius_gyration_mm=1., E_mpa=e, fy_mpa=fy)
    status = "WITHIN" if result["slenderness_pass"] else "OUTSIDE"
    return dict(pattern=pattern, equation="6.1.1" if pattern == "X" else "6.1.2",
                K=1., E_MPa=e, fy_MPa=fy, KL_r=slenderness,
                lower_exclusive=result["lower_exclusive"], upper_inclusive=result["upper_inclusive"],
                screen=status, X_screen=status if pattern == "X" else "")


AMPLIFICATION = 1.1 * 1.25 * 2.  # NBC 105:2025 Annex B §6.2, p. 94


def amplified_vectors(actions, index, cuts=(0., 1.)):
    """Both cuts, correlated ESM signs and all MRSM signs. [REF NBC 105:2025 Annex B §6.2, p. 94]"""
    import numpy as np
    from components.nbc105.reinforcement_design import SIGNS3
    g, e = (a[1:, index][:, :, [0, 4, 5]] for a in (actions.frame_g, actions.frame_e))
    if cuts != (0., 1.):
        weights = np.column_stack((1. - np.array(cuts), cuts))
        g, e = weights @ g, weights @ e
    signed = np.asarray(actions.signed[1:], dtype=bool)
    allowed = ~signed[:, None] | (np.abs(SIGNS3.sum(1)) == 3)
    cases, ends, signs = np.nonzero(np.broadcast_to(allowed[:, None, :], (len(g), len(cuts), len(SIGNS3))))
    values = g[cases, ends] + AMPLIFICATION * e[cases, ends] * SIGNS3[signs]
    matrix.check(len(values) and np.isfinite(values).all(), "Invalid amplified force vectors")
    return values, cases + 1, ends


def _beam_interaction(row, vectors):
    """Linear biaxial envelope using the saved bar layout. [REF docs/source/components/model/core_review.py.md]"""
    import numpy as np
    from components.nbc105 import rc_section_design as rc
    from components.nbc105.reinforcement_design import COVER, FY, HOOP_ALLOWANCE
    from components.nonlinear_time_history.designed_reinforcement import beam_bars
    width, depth, fck = row["width_mm"], row["depth_mm"], row["fck_MPa"]
    edge = COVER["BEAM"] + HOOP_ALLOWANCE
    top, bottom = rc.Face(*row["top"]), rc.Face(*row["bottom"])
    axial, my, mz = vectors.T
    bars = beam_bars(width, depth, row["top"], row["bottom"], row["side"], edge)
    weak = rc.interaction(depth, width, [(width / 2 + y, a) for y, _, a in bars], fck, FY)
    hog, sag = [rc.moment_capacity(rc.beam_curve(width, depth, a, b, edge, fck, FY), -axial)
                for a, b in ((top, bottom), (bottom, top))]
    return (rc.use(np.abs(my), np.where(my >= 0, hog, sag))
            + rc.use(np.abs(mz), rc.moment_capacity(weak, -axial)))


def _beam_cuts(data):
    """Limit beam checks to the clear span. [REF docs/source/components/model/core_review.py.md]"""
    from components.nbc105.reinforcement_design import beam_zones
    cuts = {}
    for span in beam_zones(data):
        a, b = span["half_width_m"]
        start, end = span["start_m"] + (a or 0.), span["end_m"] - (b or 0.)
        for i in span["segments"]:
            frame = data["frames"][i]
            if frame["end"] <= start or frame["start"] >= end:
                continue
            cuts[i] = (max(0., (start - frame["start"]) / frame["length"]),
                       min(1., (end - frame["start"]) / frame["length"]))
    return cuts


def amplify_adjacent(actions, required):
    """Scale only ULS seismic P, My, Mz in a private trial. [REF NBC 105:2025 Annex B §6.2, p. 94]"""
    for i, row in enumerate(actions.frames):
        if (row["category"], row["object"]) in required:
            for k, name in enumerate(actions.names):
                if name.startswith(("ESM_ULS_", "MRSM_ULS_")):
                    actions.frame_e[k, i, :, [0, 4, 5]] *= AMPLIFICATION


def _trial_cages(folder, digest, data, neighbours):
    """Re-select bars inside unchanged sections without altering the saved design.

    [REF docs/source/components/model/core_review.py.md]
    """
    from components.nbc105.reinforcement_design import Actions, design_beams, design_columns, design_folders
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
    files = design_folders(folder, digest)
    matrix.check(len(files) == 49, "Need both states and both methods for the cage trial")
    actions = Actions(files)
    place = {int(r["tag"]) - FRAME_SOLVER_TAG_BASE: at for at, r in enumerate(actions.frames)}
    required = {(r["family"], r["member"]) for r in neighbours}
    amplify_adjacent(actions, required)
    beams = design_beams(data, actions, place)
    columns, joints = design_columns(data, actions, place, beams)
    return dict(beams=beams, columns=columns, joints=joints)


def adjacent_capacity(layout, method, data, actions, saved, neighbours):
    """Check one saved cage for both methods. [REF docs/source/components/model/core_review.py.md]"""
    import numpy as np
    from components.nbc105 import rc_section_design as rc
    from components.nbc105.reinforcement_design import COVER, FY, HOOP_ALLOWANCE
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
    required = {(r["family"], r["member"]) for r in neighbours}
    beams = {i: row for row in saved["beams"] for i in row["segments"]}
    faces = _beam_cuts(data)
    columns = {r["segment"]: r for r in saved["columns"]}
    peaks = {}
    for at, label in enumerate(actions.frames):
        key = label["category"], label["object"]
        if key not in required:
            continue
        index = int(label["tag"]) - FRAME_SOLVER_TAG_BASE
        if key[0] == "BEAM" and index not in faces:
            continue
        cuts = faces.get(index, (0., 1.))
        vectors, cases, ends = amplified_vectors(actions, at, cuts)
        if key[0] == "BEAM":
            row = beams[index]
            matrix.check(row["beam"] == key[1], "Wrong beam design")
            use = _beam_interaction(row, vectors)
            bars = " / ".join(f"{n}x{dia:g} ({layers} layers)" for n, dia, layers in (row["top"], row["bottom"]))
        else:
            row = columns[index]
            matrix.check(row["column"] == key[1], "Wrong column design")
            p, my, mz = vectors.T
            height = 1e3 * data["frames"][index]["length"]
            if "linear_cage" in row:
                from components.nbc105.r90_columns import interaction, LABEL
                matrix.check(row["linear_cage"] == LABEL and layout == "M5", "Unknown linear cage")
                use, bars = interaction(vectors, height), LABEL
            else:
                use = rc.column_use(rc.saved_cage(row), -p, my, mz,
                                    size=row["size_mm"], edge=COVER["COLUMN"] + HOOP_ALLOWANCE,
                                    fck=row["fck_MPa"], fy=FY, height_mm=height)
                bars = f"{row['bars']}x{row['bar_mm']:g}"
        k = int(np.argmax(use))
        ratio = float(use[k]) if np.isfinite(use[k]) else math.inf
        if key not in peaks or ratio > peaks[key][0]:
            n, my, mz = map(float, vectors[k])
            peaks[key] = ratio, dict(layout=layout, method=method, family=key[0], member=key[1],
                                     result="FLAG" if ratio > 1 else "WITHIN",
                                     interaction=ratio if math.isfinite(ratio) else "OUTSIDE N-M CURVE",
                                     case_pair=actions.names[cases[k]], tag=label["tag"], fraction_from_i=cuts[ends[k]],
                                     zone=row.get("zone", ""), bars_mm=bars, P_kN=n, My_kNm=my, Mz_kNm=mz,
                                     factor=AMPLIFICATION, scope="ULS axial and biaxial sensitivity")
    matrix.check(set(peaks) == required, "Incomplete brace neighbour check")
    return [r for _, r in peaks.values()]


def brace_neighbours(layout, method, data, actions):
    """Conditional joint demand under NBC 105:2025 Annex B §6.2, equations 6.2.1–2.

    [REF docs/source/components/model/core_review.py.md]
    """
    import numpy as np
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

    # The recorder inventory omits the proposed damper hosts. Geometry alone
    # would include those inactive steel diagonals and overstate the scope.
    joints = defaultdict(set)
    active = []
    for i, row in enumerate(actions.frames):
        index = int(row["tag"]) - FRAME_SOLVER_TAG_BASE
        matrix.check(0 <= index < len(data["frames"]), "Invalid frame recorder tag")
        segment = data["frames"][index]
        obj, category = str(segment["object"]), segment["category"]
        matrix.check(obj == row["object"] and category == row["category"], "Mismatched brace adjacency record")
        if category == "BRACE":
            for node in segment["nodes"]:
                joints[node].add(obj)
        elif category in ("BEAM", "COLUMN"):
            active.append((i, segment))
    incoming = defaultdict(set)
    for _, segment in active:
        for node in segment["nodes"]:
            incoming[segment["category"], str(segment["object"])].update(joints.get(node, ()))
    factor = AMPLIFICATION
    # Retain every segment of an adjoining member, including its far end.
    # Report one controlling value per component. Maxima are nonconcurrent.
    peaks = {}
    for i, segment in active:
        key = segment["category"], str(segment["object"])
        if not incoming[key]:
            continue
        for component, channel in ((0, "P_kN"), (4, "My_kNm"), (5, "Mz_kNm")):
            # First entry is the separate gravity-only check.
            g = actions.frame_g[1:, i, :, component]
            e = actions.frame_e[1:, i, :, component]
            envelope = abs(g) + factor * abs(e)
            matrix.check(np.isfinite(envelope).all(), "Nonfinite adjacent frame action")
            case, end = np.unravel_index(envelope.argmax(), envelope.shape)
            peak = float(envelope[case, end])
            if peak > peaks.get((*key, channel), {}).get("peak_abs", -1):
                peaks[(*key, channel)] = dict(
                    layout=layout, method=method, family=key[0], member=key[1], channel=channel,
                    peak_abs=peak, case_pair=actions.names[case + 1], tag=actions.frames[i]["tag"],
                    cut="J-" if end else "I+", G=float(g[case, end]), E_abs=abs(float(e[case, end])),
                    factor=factor, adjoining_braces=" ".join(sorted(incoming[key])),
                    scope="Conditional demand only")
    return list(peaks.values())


def _physical_members(design, family):
    """[REF docs/source/components/model/core_review.py.md] Group beam zones and joint directions by object."""
    key = dict(beams="beam", columns="column", braces="brace", walls="pier", coupling_beams="beam", joints="node")[family]
    members = {}
    for row in design[family]:
        member = str(row[key])
        # Only normalize the horizontal extent. Elevations can contain the same numbers.
        if family in ("walls", "coupling_beams"):
            left, suffix = member.rsplit("_", 1)
            member = left + "_" + {"X9.5-14.5": "X10-14", "gap8-9.5": "gap8-10",
                                   "gap14.5-16": "gap14-16"}.get(suffix, suffix)
        flag = (row["strong_column"] == "FAIL" or row["joint_shear"] == "FAIL"
                if family == "joints" else bool(row.get("reason")))
        members[member] = members.get(member, False) or flag
    return members


def _matched_openings(base, trial, name):
    """[REF docs/source/components/model/core_review.py.md] Reject unlike studies before comparing member counts."""
    from components.model.core_trial import inner_jamb_x
    from components.nbc105 import combination_checks

    folders = (base / name, trial / name)
    cards = [matrix.read(f / CONFIG) for f in folders]
    results = []
    for path, cfg, width in zip(folders, cards, (2., 1.5)):
        spec = cfg["core_trial"]
        matrix.check(spec.pop("inner_jamb_opening_m", 2.) == width, f"Wrong opening width in {path}")
        spec.pop("aw_m2")
        for field in ("source_export", "source_sha256"):
            cfg["outrigger_layout"].pop(field)
        cfg["elastic_wall_edge_plan"].pop("geometry_sha256")
        digest = sha256_file(path / MODEL)
        check = combination_checks.latest(path, digest)
        design = latest_design(path, digest)
        matrix.check(check and not check["missing"] and design and design.parent.name == check["design"],
                     f"Run design and combination checks together on {name}")
        results.append((check, matrix.read(design)))
    matrix.check(cards[0] == cards[1], f"Unmatched settings in {name}")
    left, right = [matrix.read(f / MODEL) for f in folders]
    matrix.check(left["supports"] == right["supports"] and left["diaphragms"] == right["diaphragms"]
                 and left["nodes"].keys() == right["nodes"].keys()
                 and all(right["nodes"][i] == [inner_jamb_x(x), y, z] for i, (x, y, z) in left["nodes"].items()),
                 f"Different node mapping in {name}")
    for kind in ("shells", "frames"):
        matrix.check(all(all(a[k] == b[k] for k in ("object", "category", "nodes", "properties"))
                         for a, b in zip(left[kind], right[kind], strict=True)), f"Unmatched {kind} in {name}")
    return results


def _opening_flags(rows, name, family):
    """[REF docs/source/components/model/core_review.py.md] Count one physical member once across methods."""
    methods = {"ESM": {}, "MRSM": {}}
    for row in rows:
        if row["layout"] == name and row["family"] == family:
            values = methods[row["method"]]
            key = str(row["member"])
            matrix.check(key not in values and row["result"] in ("FLAG", "WITHIN"), "Invalid member interaction")
            values[key] = row["result"] == "FLAG"
    first, second = methods.values()
    matrix.check(first.keys() == second.keys(), "Unmatched ESM and MRSM members")
    return {key for key in first if first[key] or second[key]}, set(first)


def opening_study(base, root, tables):
    """[REF docs/source/components/model/core_review.py.md] Reconcile direct models and saved reports."""
    def saved(name):
        with (report / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    report = matrix.latest(base / "Linear_review", "*/Review.html").parent
    old = {key: saved(key) for key in ("Sources", "Direct", "Devices", "AdjacentCapacity", "TrialBars", "PinActions")}
    for path, records in ((base, old), (root, tables)):
        ids = {(name, sha256_file(path / name / MODEL), sha256_file(path / name / CONFIG)) for name in PRESETS}
        matrix.check({(r["layout"], r["model"], r["config"]) for r in records["Sources"]} == ids,
                     "Rebuild the recorder dashboard for this model")
    def pins(rows):
        return sorted(tuple(str(r[k]) for k in ("layout", "i", "j", "Cd_kN_per_m_s_alpha", "alpha", "K_kN_m"))
                      for r in rows)
    matrix.check(pins(old["Devices"]) == pins(tables["Devices"]), "Different FVD schedule")
    members, transfer, response, forces, groups, demands, details = [], [], [], [], [], [], []
    for name in PRESETS:
        pair = _matched_openings(base, root, name)
        (a, original), (b, revised) = pair
        before, after = original["summary"], revised["summary"]
        for width, design in ((2., original), (1.5, revised)):
            links = design["coupling_beams"]
            matrix.check(len(links) == 100 and all(abs(r["span_m"] - width) < 1e-6 for r in links),
                         "Check the opening dimensions")
            def shear_flags(family):
                return sum("IS_16700_8_5_8_SHEAR" in r["reference_flags"].split(";") for r in design[family])
            details.append(dict(layout=name, opening_m=width, IS_piers=shear_flags("walls"),
                                IS_coupling=shear_flags("coupling_beams"),
                                NBC_diagonals=sum(r["diagonals_required"] for r in links),
                                trial_angle_deg=min(r.get("diagonal_angle_deg", DIAGONAL_DEG) for r in links),
                                max_coupling_V_kN=max(r["V_kN"] for r in links),
                                max_diagonal_mm2=max(r["diagonal_needed_mm2"] for r in links),
                                max_trial_anchor_mm=max((r["anchorage_mm"] or 0) for r in links)))
        matrix.check(original["combinations"] == revised["combinations"] and len(original["combinations"]) == 49,
                     "Different numerical load cases")
        matrix.check(before.keys() == after.keys(), "Member families do not match")
        for family, item in before.items():
            other = after[family]
            first, last = [_physical_members(design, family) for design in (original, revised)]
            matrix.check(first.keys() == last.keys(), f"Changed {family} members in {name}")
            if item["designed"]:
                members.append(dict(layout=name, family=family, checked=len(first),
                                    flags_2m=sum(first.values()), flags_1p5m=sum(last.values()),
                                    zones_2m=item["designed"], zones_1p5m=other["designed"],
                                    peak_use_2m=item.get("highest_use", ""), peak_use_1p5m=other.get("highest_use", ""),
                                    scope="Reinforcement selected per geometry"))
                for channel in ("V_kN", "V_analysis_kN", "T_kNm", "M_kNm", "My_kNm", "Mz_kNm",
                                "N_kN", "tension_kN", "compression_kN", "joint_shear_kN"):
                    if channel in original[family][0]:
                        x, y = [max(abs(r[channel]) for r in design[family]) for design in (original, revised)]
                        demands.append(dict(layout=name, family=family, channel=channel, peak_2m=x, peak_1p5m=y,
                                            change_pct=100*(y/x-1) if x else ""))
        count = sum(r["layout"] == name for r in tables["Devices"])
        if count:
            members.append(dict(layout=name, family="FVD", checked=count, flags_2m="", flags_1p5m="", zones_2m="", zones_1p5m="",
                                peak_use_2m="", peak_use_1p5m="", scope="Pins only. Device acceptance untested."))
        def grouped(rows):
            result = {(r["state"], r["case"], r["group"]): r for r in rows}
            matrix.check(len(result) == len(rows) and len(rows) in (100, 125), "Incomplete load comparison")
            return result
        lhs, rhs = grouped(a["rows"]), grouped(b["rows"])
        matrix.check(lhs.keys() == rhs.keys(), "Load combinations do not match")
        for (state, case, group), r in lhs.items():
            s = rhs[state, case, group]
            groups.append(dict(layout=name, state=state, case=case, family=group,
                               zones_2m=r["checked"], zones_1p5m=s["checked"],
                               passed_2m=r["passed"], passed_1p5m=s["passed"], peak_2m=r["highest_use"],
                               peak_1p5m=s["highest_use"], member_2m=r["member"], member_1p5m=s["member"]))
        for source in ("AdjacentCapacity", "TrialBars"):
            for family in ("BEAM", "COLUMN"):
                (x, ids), (y, new_ids) = [_opening_flags(d[source], name, family) for d in (old, tables)]
                matrix.check(ids == new_ids, f"Different adjoining {family} set in {name}")
                if ids:
                    transfer.append(dict(layout=name, bars=source, family=family, checked=len(ids),
                                         flags_2m=len(x), flags_1p5m=len(y), cleared=len(x-y), new=len(y-x),
                                         cleared_ids=" ".join(sorted(x-y)), new_ids=" ".join(sorted(y-x))))
        for row in (r for r in tables["Direct"] if r["layout"] == name):
            state, axis = row["state"], row["axis"]
            ref, = [r for r in old["Direct"] if (r["layout"], r["state"], r["axis"]) == (name, state, axis)]
            for key in ("T1_s", "W_kN", "ESM_kN", "MRSM_kN", "ESM_pct", "MRSM_pct"):
                x, y = float(ref[key]), float(row[key])
                response.append(dict(layout=name, state=state, axis=axis, metric=key, value_2m=x, value_1p5m=y,
                                     relative_change_pct=100*(y/x-1) if x else ""))
        if count:
            for records, width in ((old, 2.), (tables, 1.5)):
                peaks = defaultdict(float)
                for row in records["PinActions"]:
                    if row["layout"] != name:
                        continue
                    for channel in ("P_kN", "Vy_kN", "Vz_kN", "T_kNm", "My_kNm", "Mz_kNm"):
                        key = row["state"], row["method"], channel
                        peaks[key] = max(peaks[key], *(abs(float(row[channel+"_"+end])) for end in ("min", "max")))
                matrix.check(bool(peaks), "No pin actions")
                for (state, method, channel), peak in peaks.items():
                    forces.append(dict(layout=name, opening_m=width, state=state, method=method,
                                       host_channel=channel, absolute_peak=peak, scope="Frame end at proposed FVD pin"))
    tables.update(OpeningMembers=members, OpeningDetail=details, OpeningTransfer=transfer, OpeningResponse=response,
                  OpeningGroups=groups, OpeningPins=forces, OpeningDemands=demands)


def _transfer_case(folder, digest):
    """Only prescribe R90 bars for the retained M5 assembly, configuration and loads."""
    if folder.name != "M5":
        return False
    from components.ui.opensees_studio_case import load_case
    from components.sections.retained_fvd import selection
    case = load_case(folder)
    return case.model_sha256 == digest and bool(selection(case))


def screen_members(root, out, tables):
    """Report separate envelopes. Never transfer ESM reinforcement into the MRSM design.

    [REF docs/source/components/model/core_review.py.md]
    """
    from components.nbc105.reinforcement_design import Actions, design, BRACE_FY
    from components.inputs.output_contract import write_table
    keys = {"beams": "beam", "columns": "column", "walls": "pier", "coupling_beams": "beam",
            "braces": "brace", "joints": "node"}
    envelopes, steel, adjacent, resistance, alternatives = [], [], [], [], []
    for name in PRESETS:
        folder = root / name
        data = matrix.read(folder / MODEL)
        digest = sha256_file(folder / MODEL)
        reviewed = latest_design(folder, digest)
        if reviewed is None:
            raise ValueError(f"Run design for {name} before requesting member checks")
        saved = matrix.read(reviewed)
        transfer = _transfer_case(folder, digest)
        trial = None
        for method in ("MRSM", "ESM"):
            files = {r["case"]: Path(r["file"]).parent for r in tables["Combinations"] if r["layout"] == name
                     and r["status"] == "SOLVER_OUTPUT" and r["state"] == "ULS"
                     and r["case"].startswith(("ULS_GRAVITY", method + "_ULS"))}
            matrix.check(len(files) == 17 and "ULS_GRAVITY" in files, f"Incomplete {method} load set on {name}")
            if not transfer and method == "MRSM" and saved["combinations"] == sorted(files):
                result = saved
                actions = Actions(files) if result["braces"] else None
            else:
                result, actions, _ = design(data, digest, files)
            if transfer:
                from components.nbc105.r90_columns import replay
                columns, joints = replay(data, result, actions, method)
                tables.setdefault("R90Columns", []).extend(columns)
                tables.setdefault("R90Joints", []).extend(joints)
            if result["braces"]:
                neighbours = brace_neighbours(name, method, data, actions)
                adjacent.extend(neighbours)
                resistance.extend(adjacent_capacity(name, method, data, actions, saved, neighbours))
                if trial is None:
                    trial = _trial_cages(folder, digest, data, neighbours)
                if transfer:
                    revised = {row["column"] for row in columns}
                    for member in trial["columns"]:
                        if member["column"] in revised:
                            member["linear_cage"] = columns[0]["proposed"]
                alternatives.extend(adjacent_capacity(name, method, data, actions, trial, neighbours))
            del actions
            details = []
            path = out / f"{name}_{method}_Checks.csv"
            for group, key in keys.items():
                items = result[group]
                failures = 0
                for index, row in enumerate(items, 1):
                    joint = group == "joints"
                    reason = row.get("reason", "")
                    if joint:
                        reason = " ".join(k for k in ("strong_column", "joint_shear") if row[k] == "FAIL")
                    failures += bool(reason)
                    ratio = row.get("use")
                    details.append(dict(layout=name, method=method, group=group, row=index, member=str(row[key]),
                                        station=row.get("direction", ""), elevation_m=row["z_m"],
                                        check="FLAG" if reason else "NO FLAG", reason=reason,
                                        reported_case=row.get("case", ""), peak_use=ratio if ratio is not None and math.isfinite(ratio) else "",
                                        strong_column=row.get("strong_column", ""), joint_shear=row.get("joint_shear", "")))
                    if group == "braces" and method == "MRSM":
                        steel.append(dict(layout=name, brace=row["brace"], section=row["section"], length_m=row["length_m"],
                                          **brace_screen(row["slenderness"], BRACE_FY, pattern=row.get("brace_layout", "X"))))
                matrix.check(failures == result["summary"][group]["not_satisfied"], "Inconsistent design summary")
                envelopes.append(dict(layout=name, method=method, state="ULS", cases=len(files), family=group,
                                      checks=len(items), flagged=failures, no_flag=len(items) - failures,
                                      interpretation="Comparison only" if method == "ESM" else "Preliminary sizing",
                                      file=str(path)))
            write_table(path, details, columns=tuple(details[0]))
        for row in tables["Combinations"]:
            if row["layout"] != name:
                continue
            if row["status"] != "SOLVER_OUTPUT":
                scope = row["status"]
            elif row["state"] == "SLS":
                scope = "SLS response only"
            elif row["case"] == "ULS_GRAVITY":
                scope = "Both ULS envelopes"
            elif row["case"].startswith("MRSM_ULS"):
                scope = "MRSM preliminary sizing"
            else:
                scope = "ESM comparison"
            row["member_check_scope"] = scope
    for row in steel:
        row.pop("X_screen")
    tables.update(MemberChecks=envelopes, SteelBraces=steel, BraceNeighbours=adjacent,
                  AdjacentCapacity=resistance, TrialBars=alternatives)


def size_register(root, tables):
    """Group the exact physical assignments once for both states.

    [REF docs/source/components/model/core_review.py.md]
    """
    from bisect import bisect_left
    from collections import Counter
    from components.model.damper_hosts import review_path, trial_hosts
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

    schedule, objects, devices = [], [], []
    common = {}
    for layout in PRESETS:
        folder = root / layout
        sources = [s for s in tables["Sources"] if s["layout"] == layout]
        if {(s["state"], s["axis"]) for s in sources} != {("ULS", "X"), ("ULS", "Y"), ("SLS", "X"), ("SLS", "Y")}:
            continue
        model, config = sha256_file(folder / MODEL), sha256_file(folder / CONFIG)
        matrix.check(all(s["model"] == model and s["config"] == config for s in sources), "Stale size register")
        data, cfg = matrix.read(folder / MODEL), matrix.read(folder / CONFIG)
        trial = cfg.get("core_trial", {})
        headers = set(map(str, trial.get("beam_shell_objects", [])))
        if not headers:
            continue
        levels = sorted(g["master_xyz"][2] for g in data["diaphragms"])
        matrix.check(len(set(levels)) == len(levels) == 25, "Expected 25 elevations")
        hosts = set(trial_hosts(folder, model, config, cfg))
        proposed = matrix.read(review_path(folder, model))["proposed"] if hosts else []
        matrix.check(len(proposed) == len(hosts), "Repeated FVD host")
        assigned = defaultdict(dict)
        for kind in ("frames", "shells"):
            for i, member in enumerate(data[kind]):
                obj, family = str(member["object"]), member["category"]
                if family == "BRACE" and obj in hosts:
                    continue
                z = max(data["nodes"][str(n)][2] for n in member["nodes"])
                level = bisect_left(levels, z - 1.e-6) + 1
                matrix.check(1 <= level <= 25 and z > data["base_z_m"], "Member outside floor range")
                p = member["properties"]
                if kind == "frames":
                    size = p["section"]
                    tag = FRAME_SOLVER_TAG_BASE + i
                else:
                    if obj in headers and family == "SHEAR WALL":
                        family = "COUPLING"
                    size = round(1000 * p["thickness"], 3)
                    tag = None
                group = assigned[level].setdefault((family, obj), dict(size=size, tags=[], nodes=set()))
                group["nodes"].update(member["nodes"])
                matrix.check(group["size"] == size, f"Multiple sizes on {obj}")
                if tag is not None:
                    group["tags"].append(str(tag))
        for leg in proposed:
            key = (leg["storey"], leg["axis"], leg["bay"], leg["node_i"], leg["node_j"])
            params = leg["parameters"]
            matrix.check(common.setdefault(key, params) == params, f"FVD properties differ at {key}")
            devices.append(dict(layout=layout, storey=leg["storey"], bay=leg["bay"], axis=leg["axis"],
                                i=leg["node_i"], j=leg["node_j"], omitted_host=leg["source_frame"],
                                K_kN_m=params["K"], Cd_kN_per_m_s_alpha=params["Cd"], alpha=params["alpha"],
                                scope="Proposed inverted V only. No linear viscous credit."))
        for level, elevation in enumerate(levels, 1):
            families = defaultdict(Counter)
            for (family, obj), info in sorted(assigned[level].items()):
                families[family][info["size"]] += 1
                xyz = [data["nodes"][str(n)] for n in info["nodes"]]
                bounds = {f"{axis}_{side}_m": round(func(p[j] for p in xyz), 6)
                          for j, axis in enumerate("xyz") for side, func in (("min", min), ("max", max))}
                objects.append(dict(layout=layout, storey=level, family=family, source_object=obj,
                                    section_or_thickness_mm=info["size"], frame_tags=" ".join(info["tags"]), **bounds))
            def describe(family):
                return " | ".join(f"{size} ({n})" for size, n in sorted(families[family].items())) or "—"
            matrix.check(all(families[k] for k in ("COLUMN", "BEAM", "FLOOR", "SHEAR WALL", "COUPLING")),
                         f"Missing RC assignments at {layout} storey {level}")
            schedule.append(dict(layout=layout, storey=level, z_m=round(elevation, 6), states="ULS + SLS",
                                 columns=describe("COLUMN"), beams=describe("BEAM"), slab_mm=describe("FLOOR"),
                                 wall_mm=describe("SHEAR WALL"), coupling_width_mm=describe("COUPLING"),
                                 braces=describe("BRACE"), proposed_FVDs=sum(d["storey"] == level for d in proposed)))
    if schedule:
        tables.update(StoreySizes=schedule, MemberSizes=objects, Devices=devices)


def transfer_study(root, book, folders):
    """Compare M3 transfer demand only within the matched load convention.

    [REF docs/source/components/model/core_review.py.md]
    """
    rows = []
    original = matrix.read(root / "M3" / CONFIG)
    for parent in [root, *dict.fromkeys(p.resolve() for p in folders)]:
        path = parent / "M3"
        cfg = matrix.read(path / CONFIG)
        trial = cfg["core_trial"]
        matrix.check(trial["hashes"] == original["core_trial"]["hashes"] and
                     cfg["nbc105_linear_combinations"] == original["nbc105_linear_combinations"] and
                     trial["compatibility_candidates"] == original["core_trial"]["compatibility_candidates"] and
                     trial["aw_m2"] == original["core_trial"]["aw_m2"], "Different M3 inputs")
        data = book if parent == root else collect(parent)
        members = [m for m in data["Core"] if m["layout"] == "M3"]
        progress = next(p for p in data["Progress"] if p["layout"] == "M3")
        matrix.check(len(members) == 325 and progress.get("braces") == 56, f"Check M3 design in {parent}")
        a = next(m for m in members if m["member"] == "Y12_Z45.6-49.4_X6-12")
        factor = trial.get("m3_factor", "Common" if trial.get("common_shs") else "Reference")
        if factor == "Reference":
            deep = trial["resize"]["beam_m"] != [.6, .8]
            thin = trial["resize"]["slab_m"] < .15
            factor = "Beam + slab" if deep and thin else "Beam" if deep else "Slab" if thin else factor
        rows.append(dict(study=factor, transfer_mm=a["width_mm"], shear_kN=a["V_kN"], stress_MPa=a["is_shear_MPa"],
                         NBC_limit_MPa=a["NBC_wall_limit_MPa"], NBC_ratio=a["is_shear_MPa"] / a["NBC_wall_limit_MPa"],
                         case=a["case"], weight=progress["beam_weight_policy"], geometry=progress["geometry_flags"],
                         NBC_piers_over=progress["NBC_pier_over"], IS_piers_over=progress["PIER_IS_over"],
                         IS_coupling_over=progress["COUPLING_BEAM_IS_over"], brace_flags=progress["brace_flags"],
                         column_flags=progress["column_flags"], joint_flags=progress["joint_flags"],
                         model=sha256_file(path / MODEL), config=sha256_file(path / CONFIG)))
    index = {r["study"]: r for r in rows}
    matrix.check(len(rows) == len(index), "Repeated M3 study")
    for row in rows:
        ref = "column-control" if row["study"] in ("columns", "column-control") else "Reference"
        matrix.check(ref in index and index[ref]["weight"] == row["weight"], "Include the matched M3 control")
        row["baseline"] = ref
        row["change_pct"] = 100 * (row["NBC_ratio"] / index[ref]["NBC_ratio"] - 1)
    book["Transfer"] = rows


def collect(root):
    """Display verified parts of incomplete campaigns. [REF docs/source/components/model/core_review.py.md]"""
    tables = dict(Progress=[], Core=[], Anchorage=[], Braces=[], Direct=[], Gravity=[], Combinations=[], Sources=[], Initial=[])
    for name in PRESETS:
        folder = root / name
        row = dict(layout=name, batch="No batch", stages="", ULS="", SLS="", reactions=0, pending="", core="")
        tables["Progress"].append(row)
        if not (folder / MODEL).is_file():
            row["batch"] = "No export"
            continue
        model, config = sha256_file(folder / MODEL), sha256_file(folder / CONFIG)
        cfg = matrix.read(folder / CONFIG)
        row.update(vertical_screen(matrix.read(folder / MODEL)))
        layout = cfg["outrigger_layout"]
        matrix.check(layout["variant"] == name and layout["storeys"] == ([] if name == "M0" else [13]),
                     f"Unexpected variant or level in {folder}")
        trial = cfg.get("core_trial", {})
        if "resize" in trial:
            plan = trial["resize"]
            row.update(slab_mm=round(plan["slab_m"]*1000), beam_mm=" × ".join(str(round(x*1000)) for x in plan["beam_m"]),
                       section_review=plan["review"])
        if trial.get("compatibility_candidates"):
            from components.model.wall_effective_stiffness import torsion_trial
            factors = torsion_trial(cfg, matrix.read(folder / MODEL))
            row.update(compatibility_beams=len(factors), J_factor=next(iter(factors.values())))
        from components.model.lintel_beam_hinge import coupling_beam_basis
        row["header_basis"] = ("Beam elements, PEER Table 4-3" if coupling_beam_basis(cfg, "elastic")
                               else "Beam shell E sensitivity" if "beam_shell_objects" in trial else "Wall model")
        if trial.get("guided_header"):
            from components.model.wall_effective_stiffness import guided_factor
            row["header_basis"] = "PEER guided shell sensitivity"
            row["guided_E_multiplier"] = guided_factor()
        row["sections_m"] = str(trial.get("widths_m", "Source"))
        row["transfer_Y_m"] = trial.get("transfer_y_m")
        if "centre_y_m" in trial:
            row["sections_m"] = (f"X and headers {trial['widths_m'][0]} / outer Y {trial['widths_m'][2]} / centre Y {trial['centre_y_m']}")
            row["transfer_Y_m"] = f"{trial['widths_m'][2]} / {trial['centre_y_m']} / {trial['widths_m'][2]}"
        row["beam_weight_policy"] = cfg.get("etabs_beam_weight_policy")
        row["gross_frame_trial"] = trial.get("gross_frame_trial", "")
        row["brace_trial"] = trial.get("brace_assumption", "")
        if trial:
            end, centre, _, header = trial["widths_m"]
            row["header_projection_each_side_mm"] = max(0., header - min(end, centre)) * 500
            row["joint_review"] = "Verify beam seat, load spreading and reinforcement"
        if list((folder / FOLDER).glob("*/" + STATUS)):
            status = matrix.read(matrix.latest(folder / FOLDER, "*/" + STATUS))
            matrix.bound(status, model, config)
            row["batch"] = status["status"]
            row["stages"] = " · ".join(j["key"] + " " + j["status"] for j in status["jobs"]
                                       if j["status"] not in ("WAITING", "DONE"))
        for state in ("ULS", "SLS"):
            try:
                tags = []
                direct = list(matrix.direct(folder, state, model, config, tags))
                tables["Direct"].extend(direct)
                tables["Sources"].extend(tags)
                row[state] = "ESM + MRSM"
            except (FileNotFoundError, ValueError, KeyError) as exc:
                row[state] = "Awaiting direct outputs" if str(exc).startswith("Missing ") else str(exc)[:95]
        supports = set(map(int, PROJECT_PRIMARY_32))
        try:
            tags = matrix.gravity_check(folder, model, config, tables)
            matrix.check(tags == supports, "Gravity restraints differ from the physical supports")
            row["gravity"] = "Reconciled"
        except (OSError, ValueError, KeyError) as exc:
            row["gravity"] = "Awaiting gravity" if str(exc).startswith("Missing ") else str(exc)[:95]
        try:
            before = len(tables["Initial"])
            matrix.initial_check(folder, model, config, tables)
            row["initial"] = "Awaiting IS initial"
            if len(tables["Initial"]) == before + 2:
                row["initial"] = ("8 cases and ESM basis checked" if tables["Initial"][-1]["ULS_basis_checked"]
                                  else "8 cases, compare with ULS drift")
        except (OSError, ValueError, KeyError) as exc:
            del tables["Initial"][before:]
            row["initial"] = str(exc)[:120]
        try:
            cases = list(matrix.combinations(folder, cfg, model, config, supports, allow_missing=True))
            tables["Combinations"].extend(cases)
            row["reactions"] = sum(bool(e["file"]) for e in cases)
            row["pending"] = sum(e["status"] not in ("SOLVER_OUTPUT", "NOT_APPLICABLE") for e in cases)
            selected = [e for e in cases if e["state"] == "ULS" and
                        (e["case"].startswith("MRSM_") or e["case"].startswith("ULS_GRAVITY")) and e["file"]]
            if not any(e["case"] == "ULS_GRAVITY" for e in selected) or sum(
                    e["case"].startswith("MRSM_") for e in selected) != 16:
                row["core"] = "Awaiting gravity + 16 MRSM cases"
                continue
            members = list(envelopes(name, selected))
            for member in members:
                member.update(fit_check(member, trial.get("widths_m")))
            if trial:
                row["headers_over_if_no_spread"] = sum(m.get("no_spread_gross_over", False) for m in members)
            tables["Core"].extend(members)
            if row["reactions"] == 49:
                results = list(by_method(name, cases, members))
                tables.setdefault("ShearByMethod", []).extend(results)
            row["core"] = "325 members screened"
            row["geometry_flags"] = sum("THICKNESS" in m["core_flags"] for m in members)
            if "resize" in trial:
                schedule = defaultdict(list)
                for member in members:
                    # Group nominally equal dimensions despite subtraction of floor elevations.
                    schedule[member["kind"], round(member["D_or_length_mm"], 6), member["width_mm"]].append(member)
                for (kind, size, width), group in sorted(schedule.items()):
                    pier = kind == "PIER"
                    tables.setdefault("Sections", []).append(dict(
                        layout=name, kind=kind, length_or_depth_mm=round(size, 3), width_mm=width,
                        members=len(group), pier_L_over_t=size / width if pier else None,
                        short_piers=sum("THICKNESS" in m["core_flags"] for m in group),
                        shear_flags=sum(m["is_shear_use"] > 1 for m in group),
                        tension_shear_flags=sum(m["tension_IS_over"] for m in group) if pier else None,
                        non_tension_shear_flags=sum(m["is_shear_use"] > 1 and not m["tension_IS_over"]
                                                    for m in group) if pier else None,
                        peak_use=max(m["is_shear_use"] for m in group),
                        beam_mm=row["beam_mm"], slab_mm=row["slab_mm"]))
            row["NBC_pier_over"] = sum(bool(m["NBC_pier_over"]) for m in members)
            row["tension_IS_over"] = sum(m["tension_IS_over"] for m in members)
            row["fixed_V_width_conflicts"] = sum(bool(m["width_conflict_at_fixed_V"]) for m in members)
            for kind in ("PIER", "COUPLING_BEAM"):
                subset = [m for m in members if m["kind"] == kind]
                row[kind + "_IS_over"] = sum(m["is_shear_use"] > 1 for m in subset)
                row[kind + "_max_MPa"] = max(m["is_shear_MPa"] for m in subset)
        except (OSError, ValueError, KeyError) as exc:
            row["core"] = "Check inputs " + str(exc)
            continue
        try:
            design = latest_design(folder, model)
            row["braces"] = "Awaiting matching design"
            if design is not None:
                data = matrix.read(design)
                # Keep the joint ULS/SLS design separate from the MRSM sensitivity.
                matched = data["combinations"] == sorted(e["case"] for e in selected)
                transfer = _transfer_case(folder, model)
                if (transfer or not matched) and set(data["combinations"]).issuperset(e["case"] for e in selected):
                    from components.nbc105.reinforcement_design import design as calculate
                    payload = matrix.read(folder / MODEL)
                    data, actions, _ = calculate(payload, model, {e["case"]: Path(e["file"]).parent for e in selected})
                    if transfer:
                        from components.nbc105.r90_columns import replay
                        replay(payload, data, actions, "MRSM")
                        matched = False
                    del actions
                if data["combinations"] == sorted(e["case"] for e in selected):
                    items = data["braces"]
                    available = ["Beam_Design", "Column_Design", "Joint_Checks", "Wall_Pier_Design",
                                 "Coupling_Beam_Design"] + (["Brace_Checks"] if items else [])
                    captured = matched and all(design.with_name(stem + ".csv").is_file() for stem in available)
                    row["design_tables"] = design.parent.name if captured else (
                        "Incomplete design tables" if matched else "Recomputed MRSM sensitivity")
                    row["column_flags"] = data["summary"]["columns"]["not_satisfied"]
                    row["joint_flags"] = sum("FAIL" in (j["strong_column"], j["joint_shear"]) for j in data["joints"])
                    if captured:
                        tables.setdefault("DesignFiles", []).extend(
                            dict(layout=name, table=stem, file=str(design.with_name(stem + ".csv")))
                            for stem in available)
                    beams = data["coupling_beams"]
                    matrix.check(len(beams) == 100, "Expected 100 coupling beam designs")
                    row["header_wall_screen_over"] = sum(
                        b["shear_stress_MPa"] > b["wall_shear_stress_limit_MPa"] for b in beams)
                    row["diagonal_sets_required"] = sum(bool(b["diagonals_required"]) for b in beams)
                    short = min(m["D_or_length_mm"] for m in members if m["kind"] == "PIER")
                    anchors = [dict(layout=name, **diagonal_projection(b, short)) for b in beams]
                    tables["Anchorage"].extend(anchors)
                    row["anchor_clashes"] = sum(a["geometric_clash"] is True for a in anchors)
                    row["unknown_anchors"] = sum(a["trial_anchor_mm"] is None for a in anchors)
                    # Legacy design summaries included IS reference ratios in acceptance.
                    walls = data.get("walls", [])
                    if (captured or not matched) and len(walls) == 225 and all("reference_flags" in m for m in walls + beams):
                        tables.setdefault("NBCDesign", []).append(dict(
                            layout=name, pier_geometry=row["geometry_flags"], pier_shear=row["NBC_pier_over"],
                            walls_flagged=data["summary"]["walls"]["not_satisfied"],
                            coupling_flagged=data["summary"]["coupling_beams"]["not_satisfied"],
                            diagonals_required=row["diagonal_sets_required"],
                            governing_shear_pier=max(walls, key=lambda w: w["shear_use"])["pier"],
                            peak_pier_shear_ratio=max(w["shear_use"] for w in walls),
                            peak_diagonal_ratio=max((b["use"] for b in beams if b["use"] is not None), default=None)))
                    row["header_other_flags"] = sum(nbc_failure(b) for b in beams)
                    if trial:
                        hosts = matrix.trial_hosts(folder, model, config, cfg)
                        row["omitted_hosts"] = len(hosts)
                        matrix.check(not set(hosts).intersection(str(b["brace"]) for b in items),
                                     "Design includes replaced braces")
                    tables["Braces"].extend(dict(layout=name, **b, file=str(design) if matched else "") for b in items)
                    row["braces"] = len(items)
                    row["brace_flags"] = sum(bool(b["reason"]) for b in items)
                    row["brace_max_use"] = max((b["use"] for b in items), default=None)
        except (OSError, ValueError, KeyError) as exc:
            row["braces"] = "Check inputs " + str(exc)
    return tables
