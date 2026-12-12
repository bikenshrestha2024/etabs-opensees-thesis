"""Read-only, model-bound readiness evidence assessment for thesis NLTHA.

Source files are not modified. Presence of a file provides evidence availability,
NEVER a physical calibration pass. Requires explicit reviewed evidence linked to
an unchanged model source. NBC 105:2025 is the seismic context; IS 16700 checks
are separately identified as project-adopted supplemental requirements.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from components.model.readiness import READINESS_CHECK_KEYS
from components.model.readiness_gui import _is_reviewed_evidence_reference

REPORT_JSON = "Nonlinear_Readiness_Audit.json"
REPORT_MARKDOWN = "Nonlinear_Readiness_Audit.md"

GROUPS = (
    ("model", "ETABS geometry and topology",
     "Independent comparison of source geometry, story groups, floor/core openings, coupling beams and node mapping",
     ("OpenSees_Complete_Model_Data_V118.json", "OpenSees_Area_Section_Assignment_Audit.json")),
    ("loads", "Loads, mass and diaphragm",
     "Gravity and source mass reconciliation, support conditions, source dead/live load accounting",
     ("OpenSees_Load_Conversion_Audit.json", "OpenSees_Complete_Story_Masters_V118.csv")),
    ("frames", "RC fiber sections and actual reinforcement",
     "Verified frame bar locations/cover/core and validated P-M section response; nominal templates are not enough",
     ("Approved_ETABS_Frame_Reinforcement.csv", "OpenSees_Nonlinear_Fiber_Section_Input_Template.csv")),
    ("walls", "Nonlinear core walls and openings",
     "E-SFI wall panels, openings, boundary confinement and cyclic specimen reproduction",
     ("NLTHA_Wall_Geometry_Preflight.json", "NLTHA_Wall_Opening_Preflight.json")),
    ("materials", "Concrete and steel calibration",
     "Measured cyclic comparisons for ConcreteCM/Concrete01/SteelMPF/Steel02 with source and fit report",
     ("Research_Material_Assignment_V161.json",)),
    ("devices", "FVD / BRB source and demand",
     "Native recorder format, force sign, dissipated energy and manufacturer/experimental device calibration",
     ("Native_Device_Benchmark_Report.json", "Device_Demand_Summary.json")),
    ("gravity_modal", "Gravity, modal and P-Delta",
     "Actual gravity result, model-bound modal evidence, signed P-Delta cases and dynamic initial state",
     ("OpenSees_Complete_Gravity_Check_V118.json", "NBC105_Modal_V111.json")),
    ("transient", "Nonlinear step stability",
     "ZERO/X/Y/XY first-step diagnostics and finite accepted state, including X-only failure",
     ("Accepted_History_Completion_Gate.json", "NLTHA_Wall_Geometry_Preflight.json")),
    ("vertical", "NBC 105:2025 vertical acceleration applicability",
     "Clause 4.3: >=20m spans, >5m cantilevers, prestressed horizontal members, beams supporting columns and base isolation",
     ("NBC105_Vertical_Applicability.json",)),
    ("nbc105", "NBC 105:2025 nonlinear motion compliance screening",
     "Site spectrum C(T)/Omega_u, 0.33..3 component factors, common lower pair factor, Tn90/T1 timestep, XY/YX and reviewed period evidence",
     ("NBC105_2025_NLTHA_Input_Screen.json", "Kobe_Pair_NBC105.json")),
    ("seismomatch", "Eight matched SeismoMatch earthquake pairs",
     "All sixteen matched source fingerprints and conditional PSA matching report; Gorkha duration and Loma Prieta end-time review, original X/Y scaling logs missing",
     ("Matched_Source_Integrity.json", "SeismoMatch_Source_Provenance.json")),
    ("motions", "Paired ground motions and full-duration cases",
     "Record pairing, dt, units, source SHA, ULS/SLS XY/YX and complete duration",
     ("Accepted_History_Completion_Gate.json",)),
)

# Human-approved checklist keys defined by the existing, separately audited
# model-bound readiness form (the single authoritative approval source).
REVIEW_KEYS = {
    "model": ("etabs_topology_and_story_mapping_reviewed",
              "wall_opening_and_coupling_beam_mesh_reviewed"),
    "loads": ("area_and_frame_gravity_loads_reconciled_to_etabs",
              "seismic_mass_reconciled_to_etabs_by_storey",
              "slab_and_diaphragm_idealization_compatible",
              "support_conditions_and_foundation_assumptions_reviewed"),
    "frames": ("frame_concrete_and_rebar_materials_reviewed",),
    "walls": ("wall_nonlinear_materials_and_reinforcement_cited_calibrated",),
    "materials": ("frame_concrete_and_rebar_materials_reviewed",
                  "wall_nonlinear_materials_and_reinforcement_cited_calibrated"),
    "devices": ("brace_fvd_brb_case_matches_selected_scenario",
                "device_properties_cited_calibrated_or_devices_disabled",
                "rayleigh_damping_and_device_damping_not_double_counted"),
    "gravity_modal": ("p_delta_and_gravity_preload_completed",
                      "modal_periods_modes_and_mass_participation_reviewed",
                      "is16700_initial_pdelta_plus_minus_cases_completed"),
    "transient": ("single_element_and_wall_benchmark_checks_passed",),
    "vertical": ("etabs_topology_and_story_mapping_reviewed",),
    "nbc105": ("record_pair_units_scales_and_nbc_limits_reviewed",),
    "seismomatch": ("record_pair_units_scales_and_nbc_limits_reviewed",),
    "motions": ("record_pair_units_scales_and_nbc_limits_reviewed",),
}


PLACEHOLDER_MAX_LEN = 3

def _sha256(path):
    from components.shared.file_hashing import sha256_file
    return sha256_file(path)


def _model_sha256(model):
    return _sha256(model) if model is not None and model.is_file() else None


def _candidates(root, name):
    """Search only known project output locations, not unrelated user folders."""
    base = [root / name, root / "OpenSees_Analysis_Results" / name]
    results = root / "OpenSees_Analysis_Results"
    if results.is_dir():
        # Limit work and never traverse archived project copies or other roots.
        for item in sorted(results.glob("*/*/" + name))[:25]:
            base.append(item)
        for item in sorted(results.glob("*/" + name))[:25]:
            base.append(item)
    # The source-identified stage owners are canonical after output migration.
    # Read both legacy and new paths; never treat file presence as sign-off.
    from components.inputs.output_layout import ALL_STAGE_FOLDERS
    patterns=(
        name,
        "RUNS/*/"+name,
        "RUNS/*/*/"+name,
        "RUNS/*/*/02_RESULTS/"+name,
        "RUNS/*/*/03_EXCEL/"+name,
        "RUNS/*/*/*/02_RESULTS/"+name,
        "RUNS/*/*/*/03_EXCEL/"+name,
        "REVIEW_SNAPSHOTS/*/"+name,
    )
    for stage in ALL_STAGE_FOLDERS.values():
        root_stage=root/stage
        if not root_stage.is_dir() or root_stage.is_symlink():
            continue
        for pattern in patterns:
            base.extend(list(root_stage.glob(pattern))[:25])
    seen=set()
    found=[]
    for p in base:
        if p.is_file() and not p.is_symlink() and p not in seen:
            seen.add(p)
            found.append(p)
    return found


def discover_project_model(folder):
    """Find a unique, conventional nonlinear builder inside the selected project.

    [REF docs/programs/02_NONLINEAR_READINESS_EVIDENCE_DASHBOARD.md]
    Local builder discovery is a UI convenience and confers no approval.

    Selection is for *inspection only*, never an approval. Do not recursively
    search output folders or choose among multiple candidates automatically.
    A caller must ask the user to select explicitly when more than one exists.
    """
    root = Path(folder).expanduser().resolve()
    names = (
        "OpenSees_Complete_Nonlinear_Model.py",
        "OpenSees_Complete_Gravity_Model.py",
    )
    # Gravity-only model is not a nonlinear builder. It is intentionally not
    # selected or returned as a substitute, even when it exists.
    candidates = [root / names[0]]
    found = [p for p in candidates if p.is_file() and p.parent == root]
    if len(found) == 1:
        return found[0], "UNIQUE_PROJECT_BUILDER_DETECTED_UNREVIEWED"
    return None, "NO_PROJECT_NONLINEAR_BUILDER_FOUND"


def _load_draft(model, model_sha256):
    if model_sha256 is None:
        return None, "NO_MODEL_SELECTED"
    draft = model.with_name("OpenSees_Model_Readiness_Draft_" + model.stem + "_V134.json")
    if not draft.is_file():
        return None, "NO_REVIEW_DRAFT"
    try:
        data = json.loads(draft.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            return None, "INVALID_DRAFT"
        if Path(data.get("model_script", "")).resolve() != model.resolve():
            return None, "MODEL_PATH_MISMATCH"
        if data.get("model_script_sha256") != model_sha256:
            return None, "MODEL_SHA_MISMATCH"
        # The production NLTHA gate also binds config/material/FSAM inputs.
        # A review claim cannot outlive changes to those same inputs merely
        # because the builder Python script itself has not changed.
        if data.get("approved_for_nltha") is True:
            from components.model.readiness import (
                BINDING_FIELDS, BindingUnreadableError,
                current_binding, approval_binding_problems,
            )
            if any(key not in data for key in BINDING_FIELDS):
                return None, "INPUT_BINDING_NOT_RECORDED"
            try:
                # Use the production binding hash calculation directly:
                # binding_mismatches() intentionally filters unreadable
                # inputs out of its mismatch-only result for run-gate use.
                # A dashboard must instead report unreadable inputs clearly.
                now = current_binding(model)
                if any(data[key] != now[key] for key in BINDING_FIELDS):
                    return None, "INPUT_BINDING_MISMATCH"
                if approval_binding_problems(model):
                    return None, "INPUT_BINDING_INCOMPLETE"
            except BindingUnreadableError:
                return None, "INPUT_BINDING_UNREADABLE"
        return data, "MODEL_BOUND_DRAFT_LOADED"
    except (OSError, ValueError, TypeError, KeyError):
        return None, "INVALID_DRAFT"


def audit(folder, model_script=None, *, reference_index=None, reference_beam_paths=None):
    """Run the readiness audit and return its results. [REF docs/source/components/model/readiness_dashboard.py.md (software rule; no external source)]"""
    root = Path(folder).expanduser().resolve()
    model = Path(model_script).expanduser().resolve() if model_script else None
    model_sha256 = _model_sha256(model)
    draft, draft_state = _load_draft(model, model_sha256)
    # A signed draft must belong to the current project's exact model.
    # A manually selected file from another project can be inspected, but
    # may not assert readiness using unrelated project evidence.
    model_within_project = bool(
        model_sha256 is not None and model.is_relative_to(root)
    )
    if model is not None and not model_within_project:
        draft = None
        draft_state = "MODEL_OUTSIDE_PROJECT_OR_MISSING"
    # One SHA-256 read per distinct evidence path per audit. Repeated
    # workstreams share source files; caching a digest within this immutable
    # report avoids redundant disk IO without reusing hashes across refreshes.
    hashes = {}
    def evidence_sha(path):
        resolved = Path(path).resolve()
        if resolved not in hashes:
            hashes[resolved] = _sha256(resolved)
        return hashes[resolved]

    report = {
        "schema": "NLTHA_READINESS_EVIDENCE_V1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "project_folder": str(root),
        "model_script": str(model) if model else None,
        "model_sha256": model_sha256,
        "draft_state": draft_state,
        "approved_for_nltha": False,
        "readiness_level": "DIAGNOSTIC_ONLY",
        "groups": [],
        "limitations": [
            "The presence of a file is not proof that its contents passed engineering validation.",
            "Paper specimen parameters and native smoke tests do not certify project materials.",
            "Reviewer sign-off does not replace physical model convergence or experimental reproduction.",
            "The X-only first-step instability remains unresolved until native solver evidence confirms a fix."
        ],
    }
    if reference_index is not None:
        from components.inputs.etabs_table_bundle import CombinedReference
        reference = CombinedReference(reference_index, beam_paths=reference_beam_paths)
        report["etabs_workbook_reference"] = reference.coverage()
    checks = draft.get("checks") if draft else None
    evidence = draft.get("evidence") if draft else None
    checks = checks if isinstance(checks, dict) else {}
    evidence = evidence if isinstance(evidence, dict) else {}
    metadata = draft.get("review_metadata") if draft else None
    metadata = metadata if isinstance(metadata, dict) else {}

    def reviewer(key):
        item = metadata.get(key)
        return item.get("reviewer") if isinstance(item, dict) else None

    def has_signed_reviews(keys):
        return bool(keys) and all(
            checks.get(key) is True and _is_reviewed_evidence_reference(evidence.get(key))
            and (key not in metadata or len(str(reviewer(key) or "").strip()) > PLACEHOLDER_MAX_LEN)
            for key in keys
        )

    all_signed = bool(
        model_within_project
        and draft and draft.get("approved_for_nltha") is True
        and has_signed_reviews(READINESS_CHECK_KEYS)
        and all(value is True for value in checks.values())
    )
    # A human sign-off is reported as a claim, never as verified solver readiness.
    report["approved_for_nltha"] = all_signed
    if all_signed:
        report["readiness_level"] = "MODEL_BOUND_SIGNOFF_RECORDED_NOT_AUTOMATICALLY_VERIFIED"
    for key, label, description, filenames in GROUPS:
        found = []
        for filename in filenames:
            for path in _candidates(root, filename):
                found.append({
                    "path": str(path),
                    "sha256": evidence_sha(path),
                    "bytes": path.stat().st_size,
                    "meaning": "AVAILABLE_FOR_REVIEW_ONLY"
                })
        keys = REVIEW_KEYS.get(key, ())
        signed = has_signed_reviews(keys)
        placeholder_keys = [k for k in keys if checks.get(k) is True
                            and str(evidence.get(k) or "").strip() and any(
                                len(str(v or "").strip()) <= PLACEHOLDER_MAX_LEN
                                for v in (evidence.get(k), reviewer(k)))]
        # A claim is only a REVIEWED claim when it is backed by discovered files and real entries, not "a".
        state = ("SIGNOFF_CLAIM_PLACEHOLDER_ENTRY" if placeholder_keys else
                 "SIGNOFF_CLAIM_WITHOUT_EVIDENCE" if signed and not found else
                 "REVIEWED_SIGNOFF_CLAIM" if signed else
                 "EVIDENCE_FOUND_REVIEW_REQUIRED" if found else "MISSING_EVIDENCE")
        report["groups"].append({
            "id": key, "title": label, "description": description,
            "status": state, "evidence": found,
            "required_review_keys": list(keys),
            "review_claim_present": signed,
            "claim_problem": ("reference or reviewer is a placeholder of 3 characters or fewer: " + ", ".join(placeholder_keys)
                              if placeholder_keys else "sign-off claimed but no evidence file was discovered for this workstream"
                              if signed and not found else ""),
            "next_action": ("Review and record independent test/source evidence in the model-bound form"
                            if found else "Generate and inspect source/model-specific evidence")
        })
    report["counts"] = {state: sum(g["status"] == state for g in report["groups"])
                        for state in ("REVIEWED_SIGNOFF_CLAIM", "SIGNOFF_CLAIM_WITHOUT_EVIDENCE", "SIGNOFF_CLAIM_PLACEHOLDER_ENTRY",
                                      "EVIDENCE_FOUND_REVIEW_REQUIRED", "MISSING_EVIDENCE")}
    return report


def export_report(report, output_folder):
    """Write audit only to requested project output folder. Never edit the draft. [REF docs/source/components/model/readiness_dashboard.py.md (software rule; no external source)]"""
    destination = Path(output_folder).expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    json_path = destination / REPORT_JSON
    md_path = destination / REPORT_MARKDOWN
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False),
                         encoding="utf-8")
    lines = [
        "# Nonlinear analysis readiness — evidence review",
        "",
        "Model: `" + str(report["model_script"] or "NOT SELECTED") + "`",
        "",
        "Model SHA256: `" + str(report["model_sha256"] or "NOT AVAILABLE") + "`",
        "",
        "**Status:** " + report["readiness_level"],
        "",
        "Draft state: " + report["draft_state"],
        "",
        "| Workstream | Evidence status | Evidence files |",
        "|---|---|---:|",
    ]
    for group in report["groups"]:
        lines.append("| " + group["title"] + " | " + group["status"] +
                     " | " + str(len(group["evidence"])) + " |")
    lines += ["", "## Evidence detail", ""]
    for group in report["groups"]:
        lines += ["### " + group["title"], "",
                  group["description"], "",
                  "Status: **" + group["status"] + "**", ""]
        lines += ["- `" + e["path"] + "` (SHA256 `" + e["sha256"] + "`)"
                  for e in group["evidence"]]
        if not group["evidence"]:
            lines.append("- No matching source evidence found")
        lines.append("")
    if "etabs_workbook_reference" in report:
        lines += ["## ETABS workbook reference coverage", "",
                  "Reference bytes checked; no native EDB or solver equivalence inferred.", "",
                  "| Module | Available tables | Missing tables |", "|---|---|---|"]
        for module, item in report["etabs_workbook_reference"]["modules"].items():
            lines.append("| " + module + " | " + ", ".join(item["available"]) +
                         " | " + ", ".join(item["missing"]) + " |")
        lines.append("")
    lines += ["## Important limitations", ""]
    lines += ["- " + item for item in report["limitations"]]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path


def publish_readiness_audit(report, project_folder, *, model_script=None):
    """Publish one assessment to a fresh source-only diagnostics run.

    [REF docs/source/components/model/readiness_dashboard.py.md]
    The project, model selection and model fingerprint must match the assessment.
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import (
        create_case_run, record_case_status, stage_new_report_bundle,
    )

    project = require_unlinked_export_path(project_folder).resolve()
    selected_path = Path(model_script).expanduser().absolute() if model_script else None
    assessed_model = Path(report["model_script"]) if report["model_script"] else None
    refresh_message = "Refresh and assess the selected project and model before exporting"
    if project != Path(report["project_folder"]):
        raise ValueError(refresh_message)
    expected_sha = report["model_sha256"]

    def require_current_model():
        selected_model = selected_path.resolve() if selected_path is not None else None
        if selected_model != assessed_model or _model_sha256(selected_model) != expected_sha:
            raise ValueError(refresh_message)

    require_current_model()
    run = create_case_run(project, "SOFTWARE_DIAGNOSTICS", "READINESS_AUDIT",
                          state="SOURCE_ONLY", source_script_sha256=expected_sha)
    try:
        with stage_new_report_bundle(run / "02_RESULTS", (REPORT_MARKDOWN, REPORT_JSON)) as (output, staged):
            export_report(report, staged)
            require_current_model()
    except (OSError, TypeError, ValueError):
        record_case_status(run, "FAILED", message="Readiness audit publication failed")
        raise
    record_case_status(run, "INCOMPLETE", message="Readiness audit published without a native analysis run")
    return output / REPORT_JSON, output / REPORT_MARKDOWN
