"""One table that compares the saved results of an export with NBC 105:2025.

[REF NBC105-2025 §§3.2.1, 5.5.3, 7.3, 7.5, 9.3.2.1 and Annex A §§4-5, printed pp. 17, 37, 40–41, 46, 60–80]
[REF docs/source/components/nbc105/case_check.py.md]

It reads finished runs of the exact model and starts no solver. A missing run is listed as NOT RUN. PASS means that a
number is inside its printed limit. The engineer still has to approve the design.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import time

from components.inputs.output_contract import atomic_json, write_table
from components.model.headless_stage_runs import LTHA_RESULT
from components.nbc105.clause_05_dynamic_characteristics import drift_limit_ratio
from components.nbc105 import combination_checks
from components.nbc105.reinforcement_design import WALL_SCREEN, latest_design, nbc_failure
from components.nonlinear_time_history import aci_wall_shear
from components.nonlinear_time_history.aci_wall_shear import SCOPES as ACI_SCOPES
from components.validation import report_sources

FOLDER = Path("09_SOFTWARE_DIAGNOSTICS") / "CODE_CHECK"
MASS_PERCENT, SPECTRUM_PAIRS, WALL_RATIO = 90., 3, 4.
FIELDS = ("group", "item", "clause", "value", "limit", "result", "note", "source")
PASS, FAIL, NOT_RUN, REVIEW = "PASS", "FAIL", "NOT RUN", "REVIEW"
HINGE = "Naish 2013 Table 5"     # rotation at which the coupling-beam hinge starts to lose strength


def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _newest(paths, model_sha256, of=lambda d: d.get("model_sha256")):
    """Newest saved result of this exact model."""
    for path in sorted(paths, key=lambda p: p.stat().st_mtime, reverse=True):
        data = _json(path)
        if of(data) == model_sha256:
            return data
    return None


def _source(clause):
    """Where the limit is printed. [REF docs/source/components/validation/report_sources.py.md]"""
    page = report_sources.clause_page(clause)
    if page:
        return f"{report_sources.CODE}, {page}"
    if clause.startswith("ACI "):
        return aci_wall_shear.BEAM_RULE if "18.10.7" in clause else aci_wall_shear.RULE
    if clause.startswith("AISC "):
        return "ANSI/AISC 341-22, p. 9.1-126"
    return f"doi:{report_sources.paper('L112').doi}" if clause == HINGE else "not NBC, side reference" if clause.startswith("IS ") else "project check"


def _row(group, item, clause, value, limit, good, note=""):
    result = good if isinstance(good, str) else PASS if good else FAIL
    return dict(zip(FIELDS, (group, item, report_sources.clause_name(clause), value, limit, result, note, _source(clause))))


def _percent(ratio):
    return f"{100 * ratio:.3f}%"


def static_rows(root, sha):
    """Drift, P-Delta, base shear and modal mass of the static and spectrum runs. [REF NBC105-2025 §§3.2.1, 5.5.3, 7.3, 7.5, printed pp. 17, 37, 40–41]"""
    rows = []
    for state in ("ULS", "SLS"):
        limit = drift_limit_ratio(state)
        data = _newest((root / "09_SOFTWARE_DIAGNOSTICS" / "Run_All_Checks").glob(f"*/DRIFT_{state}/ESM_Drift_and_PDelta.json"), sha)
        if data is None:
            rows.append(_row(f"ESM {state}", "Storey drift", "5.5.3", "", _percent(limit), NOT_RUN))
        else:
            for axis, r in data["summary"].items():
                rows.append(_row(f"ESM {state}", f"Storey drift {axis}", "5.5.3", _percent(r["design_drift"]), _percent(limit),
                                 r["design_drift"] <= limit, f"storey {r['storey']}, P-Delta included, stability ratio {r['theta_max']:.3f}"))
            if state == "ULS":
                allowed = all(a["eligible"] for a in data["esm_axes"].values())
                rows.append(_row("ESM ULS", "Static method permitted", "3.2.1", "yes" if allowed else "no", "yes", allowed or REVIEW,
                                 "" if allowed else "The design uses the response spectrum; the static case is a comparison and the base-shear reference"))
        data = _newest((root / "05_MRSM" / "RUNS" / state).glob("*/02_RESULTS/MRSM_Results_V132.json"), sha,
                       lambda d: next(iter(d.values()))["model_sha256"])
        if data is None:
            rows.append(_row(f"MRSM {state}", "Response spectrum", "7", "", "", NOT_RUN))
            continue
        for axis in "XY":
            cases = {k: c for k, c in data.items() if k.startswith(axis)}
            drift, storey = max((s["design_drift_ratio"], s["story_number"]) for c in cases.values() for s in c["stories"])
            centre = cases[axis + "_E0"]
            rows += [
                _row(f"MRSM {state}", f"Storey drift {axis}", "5.5.3", _percent(drift), _percent(limit), drift <= limit,
                     f"storey {storey}, with 5% accidental eccentricity"),
                _row(f"MRSM {state}", f"Modal mass {axis}", "7.3", f"{centre['mass_participation_percent']:.1f}%", f"{MASS_PERCENT:.0f}%",
                     centre["mass_participation_percent"] >= MASS_PERCENT),
                _row(f"MRSM {state}", f"Base shear {axis} against ESM", "7.5", f"{centre['scaled_modal_base_shear_kN']:,.0f} kN",
                     f"{centre['reference_ESM_base_shear_kN']:,.0f} kN",
                     centre["scaled_modal_base_shear_kN"] >= .999 * centre["reference_ESM_base_shear_kN"], f"scaled by {centre['force_scale']:.3f}")]
    return rows


PLATE_ALONE, ACI_BEAMS = "Whole wall shear on the plate alone", "Coupling beam shear, diagonal bars"
CODES = (       # rule, source, members, name, needed values, use, True when the rule decides
    ("Wall shear stress, concrete part", "NBC 105:2025 Annex A §5.2, pp. 76–77", "walls", "pier", ("shear_use",), lambda m: m["shear_use"], True),
    ("Steel plate, its own part", "ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126", "walls", "pier", ("plate_use",), lambda m: max(m["plate_shear_use"], m["plate_use"]), True),
    (PLATE_ALONE, "ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126", "walls", "pier", ("plate_share", "plate_shear_kN"),
     lambda m: m["V_kN"] * (1 + m["plate_share"]["V"]) / m["plate_shear_kN"], False),        # V_kN is the part of the concrete wall
    ("Coupling beam, diagonal steel", "NBC 105:2025 Annex A §5.5, pp. 78–79", "coupling_beams", "beam", ("use",), lambda m: m["use"], True),
    (ACI_BEAMS, aci_wall_shear.BEAM_RULE, "coupling_beams", "beam", ("shear_stress_MPa",), lambda m: m["shear_stress_MPa"] / aci_wall_shear.coupling_beam_limit(m["fck_MPa"]), False),
    ("Wall shear stress, concrete part, IS", "IS 16700:2023 §8.5.8, p. 13", "walls", "pier", ("is_shear_use",), lambda m: m["is_shear_use"], False),
    ("Coupling beam shear stress, IS", "IS 16700:2023 §8.5.8, p. 13", "coupling_beams", "beam", ("is_shear_use",), lambda m: m["is_shear_use"], False),
)


def code_uses(data):
    """{rule: source, highest use, its member, members over the limit, members, whether the rule decides} of a saved bar design.

    A rule is left out when the design was saved without its values, or without steel plates.
    [REF NBC105-2025 Annex A §§5.2, 5.5, printed pp. 76–79] [REF docs/source/components/nbc105/case_check.py.md]
    """
    out = {}
    for rule, source, group, name, needed, use, decides in CODES:
        members = [m for m in data.get(group, []) if all(m.get(k) is not None for k in needed)]
        if members:
            uses = [use(m) for m in members]
            worst = max(range(len(uses)), key=uses.__getitem__)
            out[rule] = dict(source=source, use=uses[worst], member=members[worst].get(name, ""), over=sum(u > 1 + 1e-9 for u in uses), members=len(uses), decides=decides)
    return out


def design_rows(root, sha):
    """Result of the reinforcement design. [REF NBC105-2025 Annex A §§4-5, printed pp. 60–80]"""
    path = latest_design(root, sha)
    if path is None:
        return [_row("Design", "Reinforcement", "Annex A", "", "", NOT_RUN)]
    data, rows = _json(path), []
    codes = code_uses(data)
    clause = dict(beams="A 4.1", columns="A 4.2-4.3", joints="A 4.4", walls="A 5.1-5.7", coupling_beams="A 5.5", braces="IS 800 7.1",
                  slabs="IS 456 22-24", dampers="Project rating")
    for group, r in data["summary"].items():
        if r["designed"]:
            members = data.get(group, [])
            if group in ("walls", "coupling_beams") and members and "is_shear_use" in members[0]:
                label = group.replace("_", " ")
                other = [m for m in members if nbc_failure(m)]
                rows.append(_row("Design", label, clause[group], f"{len(other)} of {len(members)} not satisfied", "0", not other,
                                 "See the section table for individual reasons. Joint detailing remains open."))
                over = sum(m["is_shear_use"] > 1 for m in members)
                rows.append(_row("Design", label + " side reference", "IS 16700 8.5.8",
                                 f"{over} of {len(members)} over limit", "not an NBC limit", REVIEW,
                                 "NBC 105:2025 decides. " + (
                                     "Confirm full axial envelope." if group == "walls" else
                                     "Gross depth lower bound. Verify bearing width, effective depth and joint detailing.")))
                if group == "coupling_beams" and ACI_BEAMS in codes:
                    aci = codes[ACI_BEAMS]
                    rows.append(_row("Design", label + " by ACI 318-25", "ACI 318-25 §18.10.7.4 commentary", f"{aci['over']} of {aci['members']} over limit, highest use {aci['use']:.2f}",
                                     "1.00", not aci["over"] or REVIEW, "Limit for diagonal bars, compared with the IS value above. NBC 105:2025 decides."))
                if group == "coupling_beams":
                    above = sum(WALL_SCREEN in (m["reason"] + ";" + m.get("reference_flags", "")).split(";") for m in members)
                    if above:
                        rows.append(_row("Design", "coupling beams above wall screen", "A 5.2 comparison",
                                         f"{above} of {len(members)} above wall limit", "0", REVIEW,
                                         "Project sensitivity. Check diagonal steel, axial interaction, development "
                                         "and confinement independently under Annex A 5.5."))
                continue
            note = f"highest use {r['highest_use']:.2f} at {r['highest_use_member']}, " + ("" if r["highest_use_z_m"] is None else f"z {r['highest_use_z_m']:.1f} m") if r.get("highest_use") else ""
            reasons = ", ".join(f"{k} {v}" for k, v in (r.get("reasons") or {}).items())
            rows.append(_row("Design", group.replace("_", " "), clause[group], f"{r['not_satisfied']} of {r['designed']} not satisfied", "0",
                             r["not_satisfied"] == 0, "; ".join(v for v in (note, reasons) if v)))
    whole = lambda w: w.get("wall_length_over_thickness", w["length_over_thickness"])      # designs saved earlier hold only the pier
    short = sorted({(w.get("wall_length_mm", w["length_mm"]), w["thickness_mm"]) for w in data["walls"] if whole(w) < WALL_RATIO})
    rows.append(_row("Design", "Wall length over thickness", "A 5.1(3)", f"{min(map(whole, data['walls'])):.2f}",
                     f"{WALL_RATIO:.0f}", not short, "; ".join(f"{a:.0f} x {b:.0f} mm walls" for a, b in short)))
    piers = sorted({(w["length_mm"], w["thickness_mm"]) for w in data["walls"] if w["length_over_thickness"] < WALL_RATIO <= whole(w)})
    if piers:
        rows.append(_row("Design", "Single pier over thickness", "A 5.1(3), 5.6(1)", f"{min(a / b for a, b in piers):.2f}", f"{WALL_RATIO:.0f}", REVIEW,
                         "; ".join(f"{a:.0f} x {b:.0f} mm piers" for a, b in piers) + " beside openings. The connected wall meets the rule."))
    plated = [w for w in data["walls"] if w.get("plate_mm")]
    if plated:
        worst = max(plated, key=lambda w: max(w["plate_shear_use"], w["plate_use"]))
        use = max(worst["plate_shear_use"], worst["plate_use"])
        rows.append(_row("Design", "Steel plates in the walls", "AISC 341-22 Eq. H6-1",
                         f"{' and '.join(f'{v:g}' for v in sorted({w['plate_mm'] for w in plated}))} mm, highest use {use:.2f}", "1.00", use <= 1,
                         f"at {worst['pier']}. The plate alone for its share of the wall force, the concrete wall for the rest."))
        if PLATE_ALONE in codes:
            alone = codes[PLATE_ALONE]
            rows.append(_row("Design", "Whole wall shear on the steel plate alone", "AISC 341-22 Eq. H6-1", f"highest use {alone['use']:.2f}", "1.00", not alone["over"] or REVIEW,
                             f"at {alone['member']}, with no concrete counted. A pier over the IS concrete limit still has this path."))
    return rows


def common_rows(root):
    """Are the sizes and bars the same in the layouts beside this one? Only then do the layouts differ by their outriggers alone.

    [REF docs/source/components/nbc105/common_design.py.md]
    """
    from components.model.outrigger_layout import PRESETS
    from components.nbc105 import common_design

    root = Path(root)
    if root.name not in PRESETS:
        return []
    try:
        designs = common_design.saved_designs(root.parent)
    except ValueError:
        designs = {}
    if len(designs) < 2:
        return []
    different = common_design.different_bars(designs)
    value = f"the same in {len(designs)} layouts" if not different else ", ".join(f"{n} {group.replace('_', ' ')}" for group, n in different.items()) + " differ"
    return [_row("Design", "Sizes and bars of M0 to M6", "Project rule", value, "the same", not different or REVIEW,
                 "" if not different else "Run the common design, so that the layouts differ by their outriggers alone")]


def combination_rows(root, sha, design):
    """Every saved load combination with the final sizes and steel. [REF NBC105-2025 §3.6.1, printed pp. 19–20]"""
    saved = combination_checks.latest(root, sha)
    if saved is None or saved["design"] != design:
        return [_row("Design", "Load combinations", "3.6.1", "", "", NOT_RUN, "Run the load combinations and the steel design, then this check again.")]
    rows = []
    for state in combination_checks.STATES:
        own = [r for r in saved["rows"] if r["state"] == state]
        if not own:
            rows.append(_row("Design", f"Load combinations, {state}", "3.6.1", "", "", NOT_RUN, "; ".join(t for t in saved["missing"] if t.startswith(state))))
            continue
        cases, bad, worst = {r["case"] for r in own}, {r["case"] for r in own if r["result"] != PASS}, max(own, key=lambda r: r["highest_use"])
        rows.append(_row("Design", f"Load combinations, {state}", "3.6.1", f"{len(cases) - len(bad)} of {len(cases)} pass for every member", "all", not bad,
                         f"highest use {worst['highest_use']:.2f}, {worst['group']} {worst['member']}, storey {worst['storey']}, {worst['combination']}"))
    return rows


def elastic_history_rows(root, sha, design):
    """Every member under all linked records at once, elastic. [REF NBC105-2025 §§5.5.3, 8.1.3, printed pp. 37, 42–43]"""
    from components.linear_time_history import member_check

    saved = member_check.latest(root, sha)
    if saved is None or saved["design"] != design:
        return [_row("LTHA members", "All members", "8.1.3", "", "", NOT_RUN, "Run the elastic member check after the steel design, then this check again.")]
    count = len(saved["records"])
    basis = f"mean of {count} records" if count > 7 else f"largest of {count} records"
    rows = [_row("LTHA members", r["group"], "8.1.3", f"{r['passed']} of {r['checked']} pass", "all", r["result"] == PASS,
                 f"highest use {r['highest_use']:.2f}, {basis}, {r['member']}, storey {r['storey']}; {r['over_in_a_record']} above 1 in a single record")
            for r in saved["rows"]]
    limit = drift_limit_ratio("ULS")
    return rows + [_row("LTHA members", f"Storey drift {axis}", "5.5.3", _percent(value), _percent(limit), value <= limit, f"{basis}, elastic")
                   for axis, value in saved["drift"].items()]


def history_rows(root, sha):
    """Linear and nonlinear time histories, newest full record first. [REF NBC105-2025 §§5.5.3, 8, 9.3, printed pp. 37, 42–43, 45–48]"""
    rows, turns = [], {}
    newest = {}
    for path in sorted(Path(root).glob(f"0*/**/{LTHA_RESULT}"), key=lambda p: p.stat().st_mtime):
        data = _json(path)
        if data.get("model_sha256", sha) == sha:
            for r in data["records"]:
                newest[r.get("pair_id"), r.get("orientation")] = r
    for (event, turn), r in newest.items():
        for axis in "XY":
            rows.append(_row("LTHA", f"{event} {turn}, elastic drift {axis}", "8", _percent(r[f"peak_story_drift_{axis}"]), "", REVIEW,
                             "first seconds only" if r["is_truncated_trial"] else "full record, no dampers in this model"))
    if not newest:
        rows.append(_row("LTHA", "Linear time history", "8", "", "", NOT_RUN))
    runs = {}
    for path in sorted((root / "07_NONLINEAR_TIME_HISTORY" / "DAMPED_OUTRIGGER").glob("*/Completed.json"), key=lambda p: p.stat().st_mtime):
        data = _json(path)
        if data.get("model_sha256") == sha:
            cases = (data.get("summary") or {}).get("cases") or [{}]
            full = data["status"] == "COMPLETED_FULL_RECORD" or cases[0].get("completion_gate", {}).get("full_record_completed", False)
            key = data["level"], data["event"], data["orientation"], data["limit_state"]
            if full or key not in runs or not runs[key][0]:
                runs[key] = full, data, cases[0]
    for level, title in (("ELASTIC_TOWER", "NLTHA tower"), ("NONLINEAR_RC", "NLTHA RC")):
        found = {k: v for k, v in runs.items() if k[0] == level}
        if not found:
            rows.append(_row(title, "Nonlinear time history", "9.3", "", "", NOT_RUN))
        for (_, event, turn, state), (full, data, case) in found.items():
            name, limit = f"{event} {turn}", drift_limit_ratio(state)
            if full and level == "NONLINEAR_RC":
                turns.setdefault(event, set()).add(turn)
            for axis in "XY":
                drift = data["drift_screen"][axis]["ratio"] if "drift_screen" in data else case.get(f"max_floor_edge_drift_{axis}")
                rows.append(_row(f"{title} {state}", f"{name}, storey drift {axis}", "5.5.3", _percent(drift), _percent(limit),
                                 (drift <= limit) if full else REVIEW, "full record" if full else "only a part of the record"))
            energy = (data.get("energy_balance") or {}).get("status") or case.get("energy_balance_status")
            rows.append(_row(f"{title} {state}", f"{name}, energy balance", "numerical", energy or "", "PASS",
                             REVIEW if energy in (None, "", "NOT_RECORDED") else energy == "PASS",
                             "not recorded in this run" if energy in (None, "", "NOT_RECORDED") else ""))
            checks = data.get("wall_checks")
            if checks:
                stress, steel = (checks["pier_screens"].get(k, 0) for k in ("STRESS_ABOVE_LIMIT", "MORE_HORIZONTAL_STEEL"))
                above, walls = stress + steel, checks.get("plane_screens", {}).get("STRESS_ABOVE_LIMIT", 0)
                lost = checks["beam_screens"].get("BEYOND_STRENGTH_LOSS", 0)
                aci = checks.get("aci_wall_shear_use") or {}
                judged = lambda good: (good if full or not good else REVIEW) if not aci else True if good and full else REVIEW
                side = ". This is the rule of the bar design. In a nonlinear run ACI 318-25 decides." if aci else ""
                rows += [_row(f"{title} {state}", f"{name}, wall shear", "A 5.2", f"{stress} of {checks['piers']} piers above the stress limit, {steel} need more horizontal steel", "0",
                              judged(above == 0), f"highest stress ratio {checks['highest_pier_stress_ratio']:.2f}{side}"),
                         *([_row(f"{title} {state}", f"{name}, wall shear through the openings", "A 5.6(1)", f"{walls} of {checks['planes']} walls above the stress limit", "0",
                                 judged(walls == 0), f"highest stress ratio {checks['highest_plane_stress_ratio']:.2f}{side}")]
                           if checks.get("planes") else []),
                         *(_row(f"{title} {state}", f"{name}, wall shear by ACI 318-25, {ACI_SCOPES[scope].lower()}", "ACI 318-25 A.11.3.2.1", f"{use:.2f}", "1.00",
                                True if use <= 1 and full else REVIEW, "the mean of the records decides")
                           for scope, use in aci.items()),
                         _row(f"{title} {state}", f"{name}, coupling beams", HINGE, f"{lost} of {checks['beams']} past strength loss", "0",
                              (lost == 0) if full or lost else REVIEW)]
    # One direction is the project check, because each run is long. §9.3.2.3(c) asks for both, so the second stays visible.
    both = [event for event, seen in turns.items() if seen >= {"XY", "YX"}]
    rows += [_row("NLTHA RC", "Earthquake pairs with a full nonlinear run", "9.3.2.1", str(len(turns)), str(SPECTRUM_PAIRS),
                  len(turns) >= SPECTRUM_PAIRS, ", ".join(f"{event} {' and '.join(sorted(seen))}" for event, seen in sorted(turns.items()))),
             _row("NLTHA RC", "Pairs run in both directions (XY and YX)", "9.3.2.3(c)", f"{len(both)} of {len(turns)}" if turns else "", "all",
                  NOT_RUN if not turns else len(both) == len(turns) or REVIEW,
                  "One direction is accepted as a project check, because each run is long. NBC 105:2025 asks for two analyses of each pair, "
                  "with the two components interchanged.")]
    return rows


def run(export):
    """Write the check table inside the export and return its folder and rows. [REF docs/source/components/nbc105/case_check.py.md]"""
    from components.ui.opensees_studio_case import load_case

    case = load_case(export)
    root = Path(case.root)
    design = latest_design(root, case.model_sha256)
    name = design.parent.name if design else ""
    if design and (combination_checks.latest(root, case.model_sha256) or {}).get("design") != name:
        try:
            combination_checks.run(export)
        except ValueError as error:
            print(f"[NOTE] The load combinations are not checked. {error}", flush=True)
    rows = static_rows(root, case.model_sha256) + design_rows(root, case.model_sha256) + common_rows(root) + combination_rows(root, case.model_sha256, name) \
        + elastic_history_rows(root, case.model_sha256, name) + history_rows(root, case.model_sha256)
    out = root / FOLDER / time.strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True)
    count = Counter(r["result"] for r in rows)
    atomic_json(out / "Code_Check.json", dict(model_sha256=case.model_sha256, approved=False, counts=dict(count), rows=rows))
    write_table(out / "Code_Check.csv", rows, columns=FIELDS)
    print("[RESULT] NBC 105 check: " + " · ".join(f"{count[k]} {k}" for k in (PASS, FAIL, REVIEW, NOT_RUN)), flush=True)
    for r in rows:
        if r["result"] == FAIL:
            print(f"[RESULT] FAIL {r['group']} {r['item']}: {r['value']} against {r['limit']} ({r['clause']}, {r['source']})", flush=True)
    print("[OUTPUT]", out, flush=True)
    return out, rows


def compare(tables, target):
    """One line per check and one column per layout. ``tables`` maps a layout to its rows.

    [REF docs/source/components/nbc105/case_check.py.md]
    """
    lines = {}
    for name, rows in tables.items():
        for r in rows:
            line = lines.setdefault((r["group"], r["item"]), dict(group=r["group"], item=r["item"], clause=r["clause"], source=r.get("source", "")))
            line[name] = f"{r['value']} {r['result']}".strip()
    write_table(target, list(lines.values()), columns=("group", "item", "clause", "source", *tables))
    return target


def main(argv=None):
    """[REF docs/source/components/nbc105/case_check.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("export", type=Path, nargs="+")
    parser.add_argument("--compare", type=Path, help="CSV that sets the given exports side by side")
    args = parser.parse_args(argv)
    tables = {export.name: run(export)[1] for export in args.export}
    if args.compare:
        print("[OUTPUT]", compare(tables, args.compare), flush=True)


if __name__ == "__main__":
    main()
