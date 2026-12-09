"""Run a complete offline 4-case EQX/EQY comparison matrix from a JSON index.

Index layout:
{"cases":[{"axis":"X","role":"dependent_positive","etabs_case":...,
"opensees_case":...,"native_case_definition":{...},
"initial_source_case":"EQX+ P Delta Initial",
"etabs_story_csv":"...","opensees_story_csv":"...",
"comparison_metadata":{...}}, ...]}
The script NEVER launches ETABS or OpenSees; no inferred input data.
[REF docs/source/tools/verify_eq_pdelta_4case_matrix.py.md]
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
from pathlib import Path
# Works when run as a single Spyder script or 'python tools/...' on Windows.
_REPO_ROOT=Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0,str(_REPO_ROOT))

from components.validation.eq_pdelta_case_contract import check_etabs_case_contract
from components.validation.eq_pdelta_comparison import compare_saved_case
from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import (
    atomic_json, create_case_run, record_case_status, stage_new_report_bundle, style_workbook,
)


def execute_matrix(config_path, out_dir=None, *, output_root=None):
    """Run the offline matrix in a fresh standalone or managed report directory.

    [REF docs/source/tools/verify_eq_pdelta_4case_matrix.py.md]
    """
    if out_dir is not None and output_root is not None:
        raise ValueError("Choose either out_dir or output_root")
    source = Path(config_path).resolve()
    index_bytes = source.read_bytes()
    cfg = json.loads(index_bytes.decode("utf-8-sig"))
    if not isinstance(cfg, dict) or not isinstance(cfg.get("cases"), list):
        raise ValueError("Index requires list 'cases'")

    run = None
    if output_root is not None:
        owner = require_unlinked_export_path(output_root)
        if not owner.is_dir():
            raise NotADirectoryError(f"Select an existing export root: {owner}")
        run = create_case_run(owner, "ETABS_COMPARISONS", "EQ_PDELTA_MATRIX", state="AS_CONFIGURED")
        results, excel, comparisons = (run / folder for folder in ("02_RESULTS", "03_EXCEL", "05_COMPARISONS"))
        record_case_status(run, "RUNNING")
    else:
        out = require_unlinked_export_path(out_dir if out_dir is not None else "EQ_PDelta_Comparison")
        out.mkdir(parents=True, exist_ok=True)
        if any(out.iterdir()):
            raise FileExistsError(f"Use a fresh output directory for the EQ P-Delta matrix: {out}")
        # Preserve the one-run reservation even after a failed report.
        marker = require_unlinked_export_path(out / ".eq-pdelta-matrix-run")
        with marker.open("x", encoding="utf-8") as stream:
            stream.write("Reserved EQ P-Delta matrix run\n")
        results = excel = comparisons = out

    try:
        if run is not None:
            input_name = "Matrix_Input.json"
            with stage_new_report_bundle(run / "00_INPUT_SOURCE", (input_name,)) as (_, staged):
                (staged / input_name).write_bytes(index_bytes)
        result = _compare_matrix(source, cfg["cases"], comparisons)
        if run is not None:
            result.update(managed_run=str(run), index_sha256=hashlib.sha256(index_bytes).hexdigest())
        _write_matrix_reports(result, results=results, excel=excel)
    except (Exception, KeyboardInterrupt) as exc:
        if run is not None:
            status = "INTERRUPTED" if isinstance(exc, KeyboardInterrupt) else "FAILED"
            record_case_status(run, status, message=f"{type(exc).__name__}: {exc}")
        raise
    if run is not None:
        record_case_status(run, "PREFLIGHT_ONLY_NO_SOLVER_RUN",
                           message="Offline matrix published. Review the per-case gates.")
    return result


def _compare_matrix(source, entries, comparisons):
    rows=[]
    used=set()
    for entry in entries:
        axis=str(entry.get("axis","")).upper()
        role=entry.get("role")
        key=(axis,role)
        if key in used:raise ValueError("Duplicate earthquake case axis and role: "+str(key))
        used.add(key)
        issues=check_etabs_case_contract(
            entry.get("native_case_definition"),axis=axis,role=role,
            initial_case=entry.get("initial_source_case"))
        # Cases that cannot be compared still get a gate report; these are
        # not zero-valued measurements or implicit success.
        raw_files=(entry.get("etabs_story_csv"),entry.get("opensees_story_csv"))
        if any(not p or not Path(p).is_file() for p in raw_files):
            rows.append(dict(axis=axis,role=role,
                status="BLOCKED_MISSING_SAVED_RESPONSE",
                blockers=issues+["MISSING_ETABS_OR_OPENSEES_STORY_CSV"],
                etabs_case=entry.get("etabs_case"),
                opensees_case=entry.get("opensees_case")))
            continue
        result=compare_saved_case(
            etabs_csv=raw_files[0],opensees_csv=raw_files[1],
            output_dir=require_unlinked_export_path(comparisons / f"{axis}_{role}"), axis=axis,
            etabs_case=str(entry.get("etabs_case","")),
            opensees_case=str(entry.get("opensees_case","")),
            contract_issues=issues,
            metadata=entry.get("comparison_metadata") or {})
        rows.append(dict(axis=axis,role=role,
                         status=result["status"],blockers=result["blockers"],
                         checked_rows=result["checked_rows"],
                         screen_failures=result["scanned_failures"],
                         etabs_case=entry.get("etabs_case"),
                         opensees_case=entry.get("opensees_case")))
    required={(axis,role) for axis in ("X","Y")
                        for role in ("plain","dependent_positive")}
    missing=sorted(required-used)
    return dict(schema="eqx-eqy-pdelta-static-four-case-matrix-v1",
                index_source=str(source),
                matrix=rows,missing_required_cases=missing,
                overall="REVIEW_ONLY_NOT_CODE_ACCEPTANCE",
                caution="Raw signed response comparisons are gated by source identity, "
                        "PDelta stiffness case, eccentricity, selected step and drift definition. "
                        "Unmatched cases are not filled with zero.")


def _write_matrix_reports(result, *, results, excel):
    json_name = "EQ_PDelta_4Case_Matrix.json"
    workbook_name = "EQ_PDelta_4Case_Matrix.xlsx"
    try:
        from openpyxl import Workbook
    except ImportError:
        workbook = None
    else:
        workbook = Workbook()
    # Close the workbook publication first, even when both paths share a folder.
    with stage_new_report_bundle(results, (json_name,)) as (_, staged_json):
        atomic_json(staged_json / json_name, result)
        if workbook is not None:
            sheet = workbook.active
            sheet.title = "Case matrix"
            sheet.append(["Axis", "Role", "ETABS case", "OpenSees case", "Status",
                          "Blockers", "Compared rows", "Screen failures"])
            for row in result["matrix"]:
                sheet.append([row.get("axis"), row.get("role"), row.get("etabs_case"),
                              row.get("opensees_case"), row["status"], "; ".join(row["blockers"]),
                              row.get("checked_rows"), row.get("screen_failures")])
            sheet.append(["MISSING REQUIRED", "; ".join(map(str, result["missing_required_cases"]))])
            style_workbook(workbook)
            sheet.column_dimensions["F"].width = 85
            with stage_new_report_bundle(excel, (workbook_name,)) as (_, staged_excel):
                workbook.save(staged_excel / workbook_name)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("matrix_json")
    destination = parser.add_mutually_exclusive_group()
    destination.add_argument("--out", help="Fresh standalone directory (default: EQ_PDelta_Comparison)")
    destination.add_argument("--output-root", type=Path, help="Existing export root for a fresh managed run")
    args=parser.parse_args()
    report = execute_matrix(args.matrix_json, args.out, output_root=args.output_root)
    if "managed_run" in report:
        print("Managed run:", report["managed_run"])
    for row in report["matrix"]:
        print(row["axis"],row["role"],row["status"],row["blockers"])
    print("MISSING:",report["missing_required_cases"])
