"""Bind an offline Taylor workbook to reviewed, immutable model scenarios.

[REF docs/source/components/nonlinear_time_history/taylor_case.py.md]
"""
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import shutil
import tempfile

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.inputs.project_output_layout import (
    IMPORT_COMPLETION, has_incomplete_import, verify_import_completion)
from components.nonlinear_time_history.device_recording import active_device_catalog
from components.nonlinear_time_history.source_model_handoff import (
    REQUIRED_SOURCE_FILES, source_file_fingerprints, stage_existing_model_sources)
from components.sections.fvd_placement import LEGACY_TAYLOR_BAYS, bind_pairs, bind_schedule
from components.sections.mapping_audit import ASSEMBLED_MODEL_DATA, OVERRIDES
from components.shared.file_hashing import sha256_file

BOOK = "Taylor_FVD_Input.xlsx"
REVIEW = "Taylor_FVD_Review.json"
CONFIG = "OpenSees_Complete_Model_Config_V118.json"
CONNECT = "OpenSees_Element_Connectivity.json"
REPORT = "OpenSees_Complete_Export_Report_V118.json"
BOUNDS = {"nominal": "Cd", "lower": "Cd_lower", "upper": "Cd_upper"}
CHECKS = ("chords_and_clearances", "parameters_and_bounds_calibrated", "weights_and_load_path",
          "independent_parallel_assemblies", "force_stroke_thermal_and_connections")


def _read(path):
    from components.sections.taylor_workbook import read_design
    return read_design(path, require_complete=True, resolve_ids=True)


def _json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _placement_tags(payload):
    from openpyxl import load_workbook

    tags = {}
    bay = None
    with BytesIO(payload) as stream:
        book = load_workbook(stream, read_only=True, keep_links=False)
        try:
            matches = [sheet for sheet in book.worksheets
                       if str(sheet["B2"].value).strip().casefold() == "opensees tag"]
            if len(matches) != 1:
                raise ValueError("Expected one placement sheet with an OpenSees tag header in B2")
            sheet = matches[0]
            for index, (tag, _, label) in enumerate(sheet.iter_rows(
                    min_row=3, max_col=4, min_col=2, values_only=True), 3):
                if label is not None:
                    bay = "".join(str(label).upper().split())
                    if not bay or bay in tags:
                        raise ValueError(f"Invalid or duplicate bay in {sheet.title}!D{index}")
                    tags[bay] = []
                if tag is None:
                    continue
                if type(tag) is not int or tag <= 0 or bay is None or len(tags[bay]) == 2:
                    raise ValueError(f"Invalid paired export tag in {sheet.title}!B{index}")
                tags[bay].append((tag, f"{sheet.title}!B{index}"))
        finally:
            book.close()
    if len(tags) != 10 or any(len(pair) != 2 for pair in tags.values()):
        raise ValueError("Expected 10 bays with two Storey 13 export tags per bay")
    if len({tag for pair in tags.values() for tag, _ in pair}) != 20:
        raise ValueError("Duplicate Storey 13 export tags in the placement workbook")
    return tags


def import_placement_workbook(source, sizing, placement, destination):
    """Write a new Taylor workbook with 20 Storey 13 IDs and 20 matching cap IDs.

    [REF docs/source/components/nonlinear_time_history/taylor_case.py.md]
    """
    from openpyxl import load_workbook
    from openpyxl.styles import Font
    from components.sections.taylor_workbook import read_design

    source = Path(source).resolve(strict=True)
    sizing = require_unlinked_export_path(Path(sizing).absolute())
    placement = require_unlinked_export_path(Path(placement).absolute())
    destination = require_unlinked_export_path(Path(destination).absolute())
    if destination.suffix.casefold() != ".xlsx" or destination.exists():
        raise ValueError("Choose a new .xlsx file for the verified Taylor schedule")
    design = read_design(sizing)
    sizing_bytes = sizing.read_bytes()
    if sha256(sizing_bytes).hexdigest() != design["workbook_sha256"]:
        raise ValueError("The Taylor sizing workbook changed during the import")
    placement_bytes = placement.read_bytes()
    slots = design["placement"]
    tags = _placement_tags(placement_bytes)
    schedule_bays = {row["bay"] for row in slots[:20]}
    legacy_bays = set(LEGACY_TAYLOR_BAYS)
    etabs_bays = set(LEGACY_TAYLOR_BAYS.values())
    if tags.keys() == legacy_bays and schedule_bays == etabs_bays:
        tags = {LEGACY_TAYLOR_BAYS[bay]: pair for bay, pair in tags.items()}
    elif tags.keys() == etabs_bays and schedule_bays == legacy_bays:
        tags = {bay: tags[label] for bay, label in LEGACY_TAYLOR_BAYS.items()}
    if tags.keys() != schedule_bays:
        raise ValueError("The placement workbook bays differ from the Taylor schedule")
    rows = []
    for slot in slots[:20]:
        tag, cell = tags[slot["bay"]]["AB".index(slot["pair"])]
        rows.append({**slot, "export_tag": tag, "cell": cell})
    binding = bind_pairs(rows, source)

    with BytesIO(sizing_bytes) as stream:
        book = load_workbook(stream, keep_links=False)
        try:
            schedule = book["Locations"]
            if "Placement evidence" in book:
                del book["Placement evidence"]
            trace = book.create_sheet("Placement evidence")
            trace.append(["Placement workbook SHA-256", sha256(placement_bytes).hexdigest()])
            trace.append(["Assembled model SHA-256", binding["files"][ASSEMBLED_MODEL_DATA]])
            trace.append(["Assembly connectivity SHA-256", binding["files"][CONNECT]])
            trace.append(["Geometry verified. Enter the sizing inputs separately for each level and axis."])
            trace.append(["Storey", "Axis", "Bay", "Placement cell", "Export tag", "Solver tag",
                          "ETABS object", "Node i", "Node j", "Chord length (mm)"])
            for row in trace[5]:
                row.font = Font(bold=True)
            trace.freeze_panes = "A6"
            for i, slot in enumerate(slots):
                pair = binding["placement"][i % 20]
                member = pair["storey13" if i < 20 else "cap25"]
                if (slot["level"] != (13 if i < 20 else 25)
                        or any(slot[key] != pair[key] for key in ("bay", "axis", "pair"))
                        or any(slot[key] not in (None, member[key]) for key in ("export_tag", "solver_tag"))):
                    raise ValueError(f"Existing Taylor schedule conflicts with verified geometry at {slot['cell']}")
                schedule[f"G{i + 5}"] = member["export_tag"]
                schedule[f"H{i + 5}"] = member["solver_tag"]
                trace.append([slot["level"], slot["axis"], slot["bay"], pair["cell"],
                              member["export_tag"], member["solver_tag"], member["object"],
                              *member["nodes"], member["length_mm"]])
            trace.auto_filter.ref = "A5:J45"
            for column, width in zip("ABCDEFGHIJ", (12, 10, 14, 22, 14, 14, 17, 13, 13, 20)):
                trace.column_dimensions[column].width = width
            with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".taylor-placement-") as temp:
                candidate = Path(temp) / "Taylor_FVD.xlsx"
                book.save(candidate)
                verified = read_design(candidate)
                with candidate.open("rb") as content, destination.open("xb") as target:
                    try:
                        shutil.copyfileobj(content, target)
                    except OSError:
                        target.close()
                        destination.unlink()
                        raise
        finally:
            book.close()
    return verified


def _resolve(folder, path, bound, *, layout_trial=False):
    if bound not in BOUNDS:
        raise ValueError("Unknown Taylor property bound")
    design = _read(path)
    if design["workbook_sha256"] != sha256_file(path):
        raise ValueError("Taylor workbook changed during review")
    source = design["placement"]
    if [row["level"] for row in source] != [13]*20 + [25]*20:
        raise ValueError("Expected 20 Storey 13 and 20 cap rows in schedule order")
    hashes = {name: sha256_file(folder/name) for name in REQUIRED_SOURCE_FILES}
    members = bind_schedule(source, folder, layout_trial=layout_trial)
    for i, row in enumerate(source):
        expected = ("C" if row["axis"] == "X" else "D") if i < 20 else ("E" if row["axis"] == "X" else "F")
        if row["group"] != expected:
            raise ValueError(f"Taylor placement mismatch at {row['cell']}")
    links = []
    for row, member in zip(source[:len(members)], members, strict=True):
        pin = design["groups"][row["group"]]["pin_length_mm"]
        if pin > member["length_mm"] + 1.e-6:
            raise ValueError(f"Pin length exceeds the brace chord at {row['cell']}")
        link = dict(row, chord_mm=member["length_mm"], residual_mm=member["length_mm"]-pin,
                    tag=member["solver_tag"], source_frame=member["object"],
                    nodes=member["nodes"], plan_chord=member["chord"])
        link.update({key: member[key] for key in ("level", "bay", "export_tag", "solver_tag",
                                                 "workbook_bay", "workbook_source_frame") if key in member})
        links.append(link)
    if any(sha256_file(folder / k) != value for k, value in hashes.items()):
        raise ValueError("Taylor trial source changed during preflight.")
    return dict(workbook_sha256=design["workbook_sha256"], groups=design["groups"], bound=bound,
                links=links, source_sha256=hashes, model_sha256=hashes[ASSEMBLED_MODEL_DATA],
                connectivity_sha256=hashes[CONNECT], engineering_acceptance=False)


def _review_template(plan):
    fields = {k: plan[k] for k in ("workbook_sha256","model_sha256","connectivity_sha256","source_sha256","bound")}
    if any("workbook_bay" in link for link in plan["links"]):
        # Identical workbook and assembly hashes can still describe a retired belt assignment.
        fields["resolved_positions"] = [[row["level"], row["bay"], row["tag"], row["nodes"]]
                                        for row in plan["links"]]
    return dict(**fields, reviewer="", evidence="", checks=dict.fromkeys(CHECKS, False))


def _require_review(plan, review):
    template = _review_template(plan)
    if (not isinstance(review, dict)
            or any(review.get(k) != template[k] for k in ("workbook_sha256","model_sha256","connectivity_sha256","source_sha256","bound"))
            or review.get("resolved_positions") != template.get("resolved_positions")
            or any(not isinstance(review.get(k),str) or not review[k].strip() for k in ("reviewer","evidence"))
            or not isinstance(review.get("checks"),dict)
            or any(review["checks"].get(k) is not True for k in CHECKS)):
        raise ValueError("Missing, incomplete or stale Taylor engineering review for this model, workbook and bound")


def _parameters(plan, link):
    group = plan["groups"][link["group"]]
    return dict(K=group["K"], Cd=group[BOUNDS[plan["bound"]]], alpha=group["alpha"])


def _assignments(plan, model, review):
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
    result = {}
    for link in plan["links"]:
        tag = link["tag"]
        frame = model["frames"][tag-FRAME_SOLVER_TAG_BASE]
        locator = f"Sizing {link['group']}, {plan['bound']}, {link['cell']}"
        params = _parameters(plan, link)
        params["weight_reviewed"] = review is not None
        params["source_provenance"] = dict(reviewed_on=date.today().isoformat(), groups=[dict(
            source="Taylor workbook SHA256 "+plan["workbook_sha256"], setup=locator,
            locator="Taylor manual Tables 4.1, 7.1.1 and Eq. 7.1.6 plus project extender inputs",
            use="Equivalent group per diagonal", parameters=["K","Cd","alpha"])])
        result[f"SOLVER:{tag}"] = dict(target="FVD_MAXWELL", parameters=params,
            citation=locator + (" | "+review["evidence"] if review else " | inactive candidate"),
            source_frame=link["source_frame"], source_nodes=link["nodes"],
            source_property=frame["properties"]["section"], source_model_sha256=plan["model_sha256"])
    return result


def stage_case(source, workbook, destination, *, bound="nominal", review_path=None):
    """Publish a new local case. Only an explicitly supplied matching review enables devices.

    [REF docs/source/components/nonlinear_time_history/taylor_case.py.md]
    """
    source = Path(source).resolve(strict=True)
    dest = require_unlinked_export_path(Path(destination)).resolve()
    if dest.exists() or source in dest.parents:
        raise ValueError("Choose a fresh Taylor scenario folder outside the source export")
    hashes = source_file_fingerprints(source)
    if has_incomplete_import(source) or _json(source / REPORT).get("assembly_errors"):
        raise ValueError("Cannot use an incomplete or failed export")
    receipt = verify_import_completion(source, report_name=REPORT, report_sha256=hashes[REPORT])
    prior = _json(source/OVERRIDES) if OVERRIDES in hashes else {}
    if prior.get("active") or prior.get("assignments") or BOOK in hashes or REVIEW in hashes:
        raise ValueError("Select a clean source case without device or other overrides")
    plan = _resolve(source, workbook, bound)
    review = None
    if review_path:
        review = _json(Path(review_path))
        _require_review(plan, review)
    model = _json(source / ASSEMBLED_MODEL_DATA)
    settings = dict(schema_version=125, active=review is not None, taylor_workbook_sha256=plan["workbook_sha256"],
                    assignments=_assignments(plan, model, review))
    devices = active_device_catalog(source, model["frames"], scenario=settings,
                                    validate=review is not None, include_inactive=review is None)
    if len(devices) != 40:
        raise ValueError("Taylor device catalog is incomplete")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".taylor-") as tmp:
        stage = Path(tmp)/"case"
        stage_existing_model_sources(source, stage, expected_fingerprints=hashes)
        extras = ["OpenSees_Complete_Nonlinear_Model.py"]
        material = _json(source/CONFIG).get("nonlinear_materials_file")
        if material and Path(material).name == material:
            extras.append(material)
        if receipt:
            extras.append(IMPORT_COMPLETION)
        for name in extras:
            if (source/name).is_file():
                (stage/name).parent.mkdir(exist_ok=True, parents=True)
                shutil.copy2(source/name, stage/name)
        shutil.copyfile(workbook, stage/BOOK)
        if sha256_file(stage/BOOK) != plan["workbook_sha256"] or hashes != source_file_fingerprints(source):
            raise ValueError("Taylor source changed during staging")
        atomic_json(stage/REVIEW, review or _review_template(plan))
        atomic_json(stage/"Taylor_FVD_Layout.json", plan)
        atomic_json(stage/OVERRIDES, settings)
        if dest.exists():
            raise FileExistsError(dest)
        stage.rename(dest)
    return dict(status="REVIEWED_INPUTS" if review else "INACTIVE_CANDIDATE", links=len(devices),
                bound=bound, destination=str(dest), engineering_acceptance=False)


def preflight(folder, config):
    """Resolve an optional staged case and check approved parameters and immutable sources.

    [REF docs/source/components/nonlinear_time_history/taylor_case.py.md]
    """
    folder = Path(folder)
    path = config.get("taylor_workbook")
    book = folder / BOOK
    scenario = _json(folder/OVERRIDES) if (folder/OVERRIDES).is_file() else {}
    if not (path or config.get("expected_taylor_review") or book.exists() or (folder/REVIEW).exists() or scenario.get("taylor_workbook_sha256")):
        return None
    if config.get("require_storey13_fvd") or config.get("model_length_unit","m") != "m":
        raise ValueError("Taylor uses the 40-link kN–m case. Clear the 20-link option and use metres.")
    if not book.is_file() or not (folder/REVIEW).is_file():
        raise ValueError("Stage the Taylor workbook as a separate reviewed case before analysis")
    if scenario.get("active") is not True:
        raise ValueError("Taylor case is inactive. Complete the separate engineering review before analysis.")
    if path and sha256_file(path) != sha256_file(book):
        raise ValueError("Selected Taylor workbook differs from the staged copy")
    review = _json(folder/REVIEW)
    plan = _resolve(folder, book, review["bound"])
    _require_review(plan, review)
    if config.get("analysis_intent") == "THESIS_NLTHA" and any(
            g["status"] == "Trial only" for g in plan["groups"].values()):
        raise ValueError("Taylor trial only. Review coupled force envelopes with the research runner first.")
    if plan["workbook_sha256"] != scenario.get("taylor_workbook_sha256"):
        raise ValueError("Taylor workbook and assignments differ")
    model = _json(folder/ASSEMBLED_MODEL_DATA)
    if set(scenario["assignments"]) != {f"SOLVER:{r['tag']}" for r in plan["links"]}:
        raise ValueError("Taylor assignment set differs from reviewed geometry")
    actual = active_device_catalog(folder, model["frames"], scenario=scenario, validate=True)
    by_tag = {item["tag"]:item for item in actual if item["kind"]=="FVD"}
    if len(actual)!=40 or set(by_tag)!={r["tag"] for r in plan["links"]}:
        raise ValueError("Taylor solver tags differ from reviewed geometry")
    for link in plan["links"]:
        item = by_tag[link["tag"]]
        if (item["source_frame"] != link["source_frame"] or
                [item["node_i"],item["node_j"]] != link["nodes"] or
                any(item["parameters"].get(k) != v for k,v in _parameters(plan, link).items())):
            raise ValueError(f"Taylor device parameters differ at {link['tag']}")
    plan["review_sha256"] = sha256_file(folder/REVIEW)
    plan["overrides_sha256"] = sha256_file(folder/OVERRIDES)
    if config.get("expected_taylor_review") not in (None, plan["review_sha256"]):
        raise ValueError("Taylor review changed since preflight")
    return plan


def live_baseline(plan, ops, build_report):
    """Verify live geometry and parameters, record baseline signed axial forces in kN.

    [REF docs/source/components/nonlinear_time_history/taylor_case.py.md]
    """
    if not plan:
        return {}
    result = {}
    built = build_report.get("fvd_parameters", {})
    for link in plan["links"]:
        tag = link["tag"]
        if (ops.eleType(tag).lower() != "twonodelink" or list(ops.eleNodes(tag)) != link["nodes"]
                or built.get(str(tag)) != _parameters(plan,link)):
            raise ValueError(f"Live Taylor device differs at {tag}. Check the builder version and case.")
        result[tag] = float(ops.eleResponse(tag,"basicForce")[0])
        if not math.isfinite(result[tag]):
            raise ValueError(f"Nonfinite Taylor initial force at {tag}")
    return result


def demand_rows(plan, history, baseline):
    """Reconstruct incremental piston motion for gap-free series springs and equal parallel units.

    [REF Taylor manual, printed pp. 43–44, Eqs. 7.1.4 and 7.1.6]
    """
    maxima = {tag:[abs(force),0.] for tag,force in baseline.items()}
    links = {link["tag"]:link for link in plan["links"]}
    seen = set()
    for row in history:
        tag = row["element_tag"]
        group = plan["groups"][links[tag]["group"]]
        force = row["signed_force_kN"]
        piston = row["relative_displacement_m"] - (force-baseline[tag])/group["K"]
        if not all(map(math.isfinite,(piston,force))):
            raise ValueError("Nonfinite Taylor demand")
        maxima[tag] = [max(maxima[tag][0],abs(force)),max(maxima[tag][1],1000*abs(piston))]
        seen.add(tag)
    if seen != set(links):
        raise ValueError("Incomplete Taylor history")
    result = []
    for tag,link in links.items():
        group = plan["groups"][link["group"]]
        peak, travel = maxima[tag]
        ratio = peak/group["units"]/group["force_limit_kN"]
        stroke = (travel+group["allowance_mm"])/group["stroke_limit_mm"]
        result.append(dict(tag=tag,level=link["level"],bay=link["bay"],group=link["group"],
            model=group["model"],units=group["units"],bound=plan["bound"],peak_group_force_kN=peak,
            peak_unit_force_kN=peak/group["units"],piston_change_mm=travel,force_ratio=ratio,
            implied_piston_speed_m_s=(peak/group[BOUNDS[plan["bound"]]])**(1/group["alpha"]),
            travel_ratio=stroke,screen="EXCEEDS" if max(ratio,stroke)>1 else "REVIEW",
            basis="Increment from gravity state plus allowance. Check absolute stroke, offsets and sign."))
    for key in plan["groups"]:
        members = [r for r in result if r["group"] == key]
        for r in members:
            r.update(envelope_sizing_column=key,
                     envelope_row_16_kN=max(m["peak_group_force_kN"] for m in members),
                     envelope_row_9_mm=max(m["piston_change_mm"] for m in members),
                     envelope_row_8_m_s=max(m["implied_piston_speed_m_s"] for m in members))
    return result


def _main():
    import argparse
    parser = argparse.ArgumentParser(description="Inspect Taylor Excel or stage a separate two-level scenario")
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--model-folder", type=Path)
    parser.add_argument("--stage", type=Path, help="New destination outside the original export")
    parser.add_argument("--bound", choices=BOUNDS, default="nominal")
    parser.add_argument("--review", type=Path, help="Completed engineering review for this exact case")
    args = parser.parse_args()
    if args.stage and args.model_folder:
        result = stage_case(args.model_folder, args.workbook, args.stage,
                            bound=args.bound, review_path=args.review)
    elif args.stage or args.model_folder or args.review:
        parser.error("Staging requires both --model-folder and --stage")
    else:
        from components.sections.taylor_workbook import read_design
        result = read_design(args.workbook)
        result.pop("placement")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    _main()
