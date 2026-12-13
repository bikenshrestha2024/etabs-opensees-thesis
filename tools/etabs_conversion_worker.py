"""Isolated ETABS-to-OpenSees source export worker.

Run from the main GUI in a fresh Python process. ETABS COM is created and used
only inside this process; do not invoke Tk operations from this worker.
Source EDB must not be edited by this diagnostic runner.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))



def _report_signature(path):
    """A complete report must be rewritten by THIS converter invocation."""
    path = Path(path)
    if not path.is_file():
        return None
    st = path.stat()
    return (st.st_mtime_ns, st.st_size)


def validate_converter_report(report_file, *, old_signature=None):
    """Fail closed on stale or numerically incomplete assembly reports.

    This is a worker completion contract, not an ETABS equivalence decision.
    """
    document, _ = _validated_report(report_file, old_signature=old_signature)
    return document


def _validated_report(report_file, *, old_signature=None):
    from components.inputs.export_mirror import require_unlinked_export_path

    path = require_unlinked_export_path(report_file)
    signature = _report_signature(path)
    if signature is None or signature == old_signature:
        raise RuntimeError(
            "Conversion did not create a fresh OpenSees complete-export report. "
            "An old report must not be accepted as proof of this run."
        )
    content = path.read_bytes()
    document = json.loads(content.decode("utf-8-sig"))
    if not isinstance(document, dict):
        raise ValueError("Complete-export report must be a JSON object")
    errors = document.get("assembly_errors")
    if not isinstance(errors, list):
        raise ValueError("Complete-export report lacks the assembly_errors list")
    if errors:
        raise RuntimeError(
            "OpenSees model assembly reported failures; not marking export "
            "successful. Inspect the private report for complete diagnostics. "
            f"Recorded assembly error count: {len(errors)}"
        )
    if document.get("elastic_assembled") is not True:
        raise RuntimeError("The complete-export report must confirm elastic_assembled=true.")
    return document, hashlib.sha256(content).hexdigest()


def _check_model_identity(output, report, expected, expected_cap):
    from components.model.input_identity import verify_assembly_identity

    path = output / "OpenSees_Complete_Model_Data_V118.json"
    raw = path.read_bytes()
    return verify_assembly_identity(json.loads(raw.decode("utf-8-sig")), report,
                                    expected=expected, expected_cap=expected_cap)


def run(edb: Path, output: Path, include_live: bool, categorize: bool, *,
        expected=None, expected_cap=None) -> dict:
    """Run one import writer in the selected export through completion or interruption.

    [REF docs/source/tools/etabs_conversion_worker.py.md]
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import exclusive_output_lock
    from components.inputs.project_output_layout import IMPORT_INCOMPLETE, require_import_root

    output = require_import_root(output)
    lock = require_unlinked_export_path((output / IMPORT_INCOMPLETE).with_name(".etabs-import.lock"))
    lock.parent.mkdir(parents=True, exist_ok=True)
    with exclusive_output_lock(lock, purpose="ETABS import"):
        return _run_import(edb, output, include_live, categorize, expected=expected, expected_cap=expected_cap)


def _run_import(edb: Path, output: Path, include_live: bool, categorize: bool, *, expected, expected_cap) -> dict:
    """Publish this writer's completion receipt after its assembly report verifies.

    [REF docs/source/tools/etabs_conversion_worker.py.md]
    """
    from components.inputs.project_output_layout import (
        IMPORT_COMPLETED_STATUS, IMPORT_COMPLETION, IMPORT_INCOMPLETE, LEGACY_IMPORT_INCOMPLETE,
        create_project_layout,
    )
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import atomic_json
    from components.inputs.lfs_workbook_recovery import audit_optional_gui_workbooks
    from components.shared.timing import operation_timing
    from components.ui.application import convert_model

    report_file = require_unlinked_export_path(output / "OpenSees_Complete_Export_Report_V118.json")
    completion_manifest = require_unlinked_export_path(output / IMPORT_COMPLETION)
    incomplete_marker = require_unlinked_export_path(output / IMPORT_INCOMPLETE)
    legacy_marker = require_unlinked_export_path(output / LEGACY_IMPORT_INCOMPLETE)

    def log(line):
        print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {line}", flush=True)

    stage_clock = time.perf_counter()
    log("[WORKER STAGE START] Source EDB digest and project layout")
    with operation_timing(output, "ETABS source fingerprint and project layout"):
        context = create_project_layout(str(edb), output)
    log(f"[WORKER STAGE OK] Source EDB digest and project layout: {time.perf_counter()-stage_clock:.2f}s")
    log("[PROJECT_SOURCE] EDB SHA256: " + context["source_edb_sha256"])
    log("[PROJECT_OUTPUT] Root: " + str(context["output_root"]))
    stage_clock = time.perf_counter()
    log("[WORKER STAGE START] Optional workbook verification")
    with operation_timing(output, "Optional ETABS workbook verification"):
        optional = audit_optional_gui_workbooks(
            REPO_ROOT, output, str(edb), log=log
        )
    log(f"[WORKER STAGE OK] Optional workbook verification: {time.perf_counter()-stage_clock:.2f}s")
    log("[SOURCE_GATE] Optional gravity workbook status: " +
        str(optional.get("evidence_status")))
    previous_signature = _report_signature(report_file)
    # The converter writes in place. Leave a durable warning if it exits or is
    # terminated before publishing a fresh, error-free assembly report.
    atomic_json(incomplete_marker, {
        "status": "IMPORT_INCOMPLETE",
        "source_edb_sha256": context["source_edb_sha256"],
    })
    stage_clock = time.perf_counter()
    log("[WORKER STAGE START] ETABS import, source viewer export, model assembly")
    with operation_timing(output, "ETABS import and model assembly"):
        convert_model(str(edb), str(output), log, include_live,
                      expected_edb_sha256=context["source_edb_sha256"])
    log(f"[WORKER STAGE OK] ETABS import and assembly: {time.perf_counter()-stage_clock:.2f}s")
    with operation_timing(output, "Verify ETABS conversion evidence"):
        report, report_sha256 = _validated_report(report_file, old_signature=previous_signature)
        identity = None
        if "model_geometry_sha256" in report or expected is not None or expected_cap is not None:
            identity = _check_model_identity(output, report, expected, expected_cap)
            log(f"[INPUT IDENTITY] {identity['label']} | cap {identity['cap_truss_storeys']}")
        status = {
            "status": IMPORT_COMPLETED_STATUS,
            "source_edb_sha256": context["source_edb_sha256"],
            "assembly_report": report_file.name,
            "assembly_report_sha256": report_sha256,
            "completed_utc": datetime.now(timezone.utc).isoformat(),
            "elastic_assembled": True,
            "analysis_ready_reported": report.get("analysis_ready") is True,
            "nonlinear_ready_reported": report.get("nonlinear_ready") is True,
            "model_equivalence": "NOT_VERIFIED",
        }
        if identity is not None:
            status["input_identity"] = identity
        atomic_json(completion_manifest, status)
        legacy_marker.unlink(missing_ok=True)
        incomplete_marker.unlink()
    mirror = {"status": "not_requested"}
    if categorize:
        log("[WORKER STAGE START] Optional SHA-verified categorized export mirror")
        mirror_clock=time.perf_counter()
        try:
            from components.inputs.export_mirror import export_mirror
            from components.inputs.output_layout import write_stage_index
            with operation_timing(output, "Publish categorized ETABS export"):
                manifest = export_mirror(output, exclude_live_conversion_log=True)
                write_stage_index(output)
            mirror = {"status": "completed", "manifest": str(manifest)}
            log(f"[WORKER STAGE OK] Optional categorized mirror: {time.perf_counter()-mirror_clock:.2f}s")
            log("[EXPORT_ORGANIZED] Categorized mirror generated; legacy outputs retained")
        except Exception as exc:
            # Do not label a successfully completed export as failed for a mirror issue.
            mirror = {"status": "needs_review", "error": str(exc)}
            log("[EXPORT_ORGANIZATION_NEEDS_REVIEW] " + repr(exc))
    errors = report.get("assembly_errors") or []
    log("[WORKER COMPLETED] Assembly errors recorded: " + str(len(errors)))
    return {
        "status": status["status"],
        "report": str(report_file),
        "completion_manifest": str(completion_manifest),
        "assembly_errors": errors[:25],
        "input_identity": identity,
        "analysis_ready_reported": status["analysis_ready_reported"],
        "nonlinear_ready_reported": status["nonlinear_ready_reported"],
        "frame_segments": report.get("frame_segments"),
        "shell_mesh_cells": report.get("shell_mesh_cells"),
        "categorized_mirror": mirror,
        "model_equivalence": status["model_equivalence"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--edb", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--include-live", action="store_true")
    parser.add_argument("--categorize", action="store_true")
    parser.add_argument("--expect-outrigger-storey", nargs="+", type=int)
    parser.add_argument("--expect-cap-storey", nargs="+", type=int)
    args = parser.parse_args()
    try:
        if not args.edb.is_file():
            raise FileNotFoundError("ETABS EDB not found: " + str(args.edb))
        response = run(args.edb.resolve(), args.output,
                       args.include_live, args.categorize,
                       expected=args.expect_outrigger_storey, expected_cap=args.expect_cap_storey)
        print("[WORKER_RESULT] " + json.dumps(response), flush=True)
        return 0
    except Exception:
        print("[WORKER_ERROR]\n" + traceback.format_exc(), flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
