"""Show and check FVD device overrides next to an assembled case in OpenSees Studio.

[REF docs/source/components/ui/opensees_studio_fvd.py.md]
Read-only. The Studio viewport draws a device diagonal as an ordinary line; this module only adds the saved device law
(Cd, K, alpha, review/active flags) to the assignment inspector and verifies that every override names a real BRACE
diagonal of the assembled model. It runs no solver and creates no device.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.shared.file_hashing import sha256_file

OVERRIDES_FILE = "OpenSees_Element_Overrides_V125.json"
FVD_TARGET = "FVD_MAXWELL"


def _preview_path(case):
    return require_unlinked_export_path(
        case.root / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio" /
        case.model_sha256 / "FVD_Review.json")


def _placement_path(case):
    return _preview_path(case).with_name("FVD_Placement_Review.json")


def _placement_identity(case):
    return dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                source_edb_sha256=case.source_edb_sha256)


def _bound_locations(case, rows):
    from components.sections.fvd_placement import bind_schedule

    if sha256_file(case.model_path) != case.model_sha256:
        raise ValueError("The FVD locations refer to a different assembled model.")
    return bind_schedule(rows, case.root, layout_trial=True)


def link_fvd_placement(case, workbook):
    """Link a Taylor workbook's checked brace locations without assigning a device law.

    [REF docs/source/components/ui/opensees_studio_fvd.py.md]
    """
    from components.sections.taylor_workbook import read_design

    workbook = require_unlinked_export_path(Path(workbook).absolute())
    design = read_design(workbook)
    if sha256_file(workbook) != design["workbook_sha256"]:
        raise ValueError("The Taylor workbook changed during the placement check.")
    rows = design["placement"]
    if any(row["export_tag"] is None for row in rows[:20]):
        raise ValueError("Import the Storey 13 locations into the Taylor workbook first.")
    _bound_locations(case, rows)
    path = require_unlinked_export_path(_placement_path(case))
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(path, dict(**_placement_identity(case), schema=1,
                          workbook_sha256=design["workbook_sha256"], rows=rows))
    return path


def studio_fvd_locations(case):
    """Return the linked geometry for the currently verified Studio project.

    [REF docs/source/components/ui/opensees_studio_fvd.py.md]
    """
    profile = studio_fvd_scenario(case)
    if profile.get("studio_review_only") and "taylor_locations" in profile:
        return profile["taylor_locations"]
    path = require_unlinked_export_path(_placement_path(case))
    if not path.is_file():
        return []
    record = json.loads(path.read_bytes())
    if (not isinstance(record, dict) or record.get("schema") != 1
            or any(record.get(key) != value for key, value in _placement_identity(case).items())):
        raise ValueError("The FVD location link refers to a different version of the export.")
    return _bound_locations(case, record["rows"])


def _scenario(path):
    path = require_unlinked_export_path(path)
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not isinstance(data.get("assignments", {}), dict):
        raise ValueError("Invalid FVD assignment document")
    return data


def studio_fvd_scenario(case):
    """Use native assignments first, then the explicitly linked Studio review.

    [REF docs/source/components/ui/opensees_studio_fvd.py.md]
    """
    scenario = _scenario(case.root / OVERRIDES_FILE)
    if any(isinstance(item, dict) and item.get("target") == FVD_TARGET
           for item in scenario.get("assignments", {}).values()):
        return scenario
    review = _scenario(_preview_path(case))
    if review and (review.get("studio_review_only") is not True or review.get("active") is not False):
        raise ValueError("Studio-only FVD review must be inactive")
    if "taylor_workbook_sha256" in review and review.get("display_case") != _placement_identity(case):
        raise ValueError("The Taylor FVD review refers to a different version of the export.")
    if "taylor_workbook_sha256" in review:
        from components.nonlinear_time_history.taylor_case import CONFIG

        path = require_unlinked_export_path(case.root / CONFIG)
        layout = json.loads(path.read_bytes()).get("outrigger_layout", {}) if path.is_file() else {}
        if layout and layout.get("variant") in ("M4", "M6"):
            levels = [*layout["storeys"], *([25] if layout["cap"] else [])]
            expected = {(level, f"{grid}-{span}") for level in levels
                        for grid in ("3", "4") for span in ("BC", "FG")}
            actual = [(r["level"], r["bay"]) for r in review.get("taylor_locations", []) if r["axis"] == "X"]
            if set(actual) != expected or any(actual.count(pos) != 2 for pos in expected):
                raise ValueError("Stale Taylor placement. Relink the outrigger and aligned cap diagonals.")
    return review


def link_taylor_fvd_review(case, workbook):
    """Bind nominal Taylor Maxwell parameters and placements to a Studio review.

    [REF docs/source/components/ui/opensees_studio_fvd.py.md]
    The solver override at the assembly root belongs to the activation workflow.
    """
    from components.nonlinear_time_history.device_recording import active_device_catalog
    from components.nonlinear_time_history.taylor_case import _assignments, _resolve

    native = _scenario(case.root / OVERRIDES_FILE)
    if any(isinstance(item, dict) and item.get("target") == FVD_TARGET
           for item in native.get("assignments", {}).values()):
        raise ValueError("The selected case already provides its own FVD assignments")
    workbook = require_unlinked_export_path(Path(workbook).absolute())
    plan = _resolve(case.root, workbook, "nominal", layout_trial=True)
    if plan["model_sha256"] != case.model_sha256:
        raise ValueError("The Taylor workbook was bound to a different assembled model.")
    assignments = _assignments(plan, case.payload, review=None)
    locations = [{key: row[key] for key in ("level", "axis", "bay", "nodes", "solver_tag")}
                 for row in plan["links"]]
    profile = dict(schema_version=125, active=False, studio_review_only=True,
                   source_model_sha256=case.model_sha256, source_edb_sha256=case.source_edb_sha256,
                   display_edb_sha256=case.source_edb_sha256, display_case=_placement_identity(case),
                   taylor_workbook_sha256=plan["workbook_sha256"], taylor_bound=plan["bound"],
                   taylor_locations=locations, assignments=assignments)
    devices = active_device_catalog(case.root, case.payload["frames"],
                                    scenario=profile, include_inactive=True)
    if len(devices) != len(locations) or len(assignments) != len(locations):
        raise ValueError("The Taylor review requires distinct verified assignments for every selected diagonal.")
    target = _preview_path(case)
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(target, profile)
    return target


def _comparable_assembly(data):
    # ETABS may enumerate the audit's pattern rows in a different order.
    # Compare every row and every other assembly value, including all loads.
    audit = data.get("single_count_self_weight_audit")
    if not isinstance(audit, dict) or "etabs_pattern_rows" not in audit:
        return data
    rows = sorted(audit["etabs_pattern_rows"], key=lambda row: json.dumps(row, sort_keys=True))
    return {**data, "single_count_self_weight_audit": {**audit, "etabs_pattern_rows": rows}}


def link_fvd_review(case, source_case):
    """Link verified device assignments as a Studio-only, inactive review.

    [REF docs/source/components/ui/opensees_studio_fvd.py.md]
    """
    from components.nonlinear_time_history.device_recording import active_device_catalog

    if (case.config_sha256 != source_case.config_sha256
            or _comparable_assembly(case.payload) != _comparable_assembly(source_case.payload)):
        raise ValueError("The FVD review source has different assembly or input values")
    source = _scenario(source_case.root / OVERRIDES_FILE)
    assignments = {key: item for key, item in source.get("assignments", {}).items()
                   if isinstance(item, dict) and item.get("target") == FVD_TARGET}
    if not assignments or any(
        not key.startswith("SOLVER:") or item.get("source_model_sha256") != source_case.model_sha256
        for key, item in assignments.items()
    ):
        raise ValueError("Select a saved FVD case with solver tags bound to that assembly")
    native = _scenario(case.root / OVERRIDES_FILE)
    if any(isinstance(item, dict) and item.get("target") == FVD_TARGET
           for item in native.get("assignments", {}).values()):
        raise ValueError("The selected case already provides its own FVD assignments")
    scenario = {
        "schema_version": 125, "active": False, "studio_review_only": True,
        "source_model_sha256": source_case.model_sha256,
        "source_edb_sha256": source_case.source_edb_sha256,
        "display_edb_sha256": case.source_edb_sha256,
        "source_was_active": bool(source.get("active")),
        "assignments": {key: {**item, "source_model_sha256": case.model_sha256}
                        for key, item in assignments.items()},
    }
    devices = active_device_catalog(case.root, case.payload["frames"],
                                    scenario=scenario, include_inactive=True)
    if len(devices) != len(assignments):
        raise ValueError("Some FVD assignments did not resolve to selected brace segments")
    target = _preview_path(case)
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(target, scenario)
    return target


def _object_id(key):
    kind, _, ident = str(key).partition(":")
    return (kind, ident)


def load_fvd_overrides(root):
    """Return {source object id: parameter dict} for FVD entries, or {} when no override file is present.

    [REF docs/source/components/ui/opensees_studio_fvd.py.md]
    """
    path = Path(root) / OVERRIDES_FILE
    if path.is_symlink():
        raise ValueError("Linked device override file refused")
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    result = {}
    for key, item in (data.get("assignments") or {}).items():
        kind, ident = _object_id(key)
        if kind == "FRAME" and isinstance(item, dict) and item.get("target") == FVD_TARGET:
            p = dict(item.get("parameters") or {})
            p["_citation"] = item.get("citation")
            p["_status"] = item.get("status")
            p["_active_file"] = bool(data.get("active"))
            result[ident] = p
    return result


def describe_fvd(record, overrides):
    """Inspector block for one frame record; None when the element has no FVD override.

    [REF docs/source/components/ui/opensees_studio_fvd.py.md]
    """
    p = overrides.get(str(record.get("object")))
    if p is None:
        return None
    return {
        "Device law": "Maxwell: spring K in series with dashpot F = Cd*|v|^alpha*sgn(v) (OpenSees ViscousDamper in twoNodeLink)",
        "Cd (kN s/m)": p.get("Cd"), "K (kN/m)": p.get("K"), "alpha": p.get("alpha"),
        "weight_reviewed": p.get("weight_reviewed"), "override file active": p.get("_active_file"),
        "citation": p.get("_citation"), "status": p.get("_status"),
        "note": "Display only. Studio draws this as a line; check force-velocity in the thesis analysis windows.",
    }


def check_fvd_integration(payload, overrides):
    """Verify overrides against the assembled model. Returns {'ok': bool, 'problems': [...], 'devices': n}.

    [REF docs/source/components/ui/opensees_studio_fvd.py.md]
    """
    problems = []
    braces = {str(f.get("object")): f for f in payload.get("frames", []) if f.get("category") == "BRACE"}
    for ident, p in overrides.items():
        if ident not in braces:
            problems.append(f"FRAME:{ident} is not a BRACE diagonal of the assembled model")
        for key in ("Cd", "K", "alpha"):
            v = p.get(key)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
                problems.append(f"FRAME:{ident} parameter {key} is missing or not a positive finite number")
        if p.get("alpha") is not None and isinstance(p.get("alpha"), (int, float)) and p["alpha"] > 1.0 + 1e-12:
            problems.append(f"FRAME:{ident} alpha {p['alpha']} is above the literature bracket 1.0")
        if p.get("_active_file") and p.get("weight_reviewed") is not True:
            problems.append(f"FRAME:{ident} is active but weight_reviewed is not True")
    return {"ok": not problems, "problems": problems, "devices": len(overrides)}
