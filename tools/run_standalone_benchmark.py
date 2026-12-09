# -*- coding: utf-8 -*-
"""Windows/Spyder-compatible no-ETABS minimal OpenSees example.

From project root: python tools/run_standalone_benchmark.py --out OUTPUT_FOLDER
Only validates a 2-node elastic benchmark, NOT any M0–M6 thesis model.
[REF docs/source/tools/run_standalone_benchmark.py.md]
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, create_case_run, record_case_status
from src.thesis_core.neutral_model import cantilever_example, model_sha256
from src.opensees_engine.standalone import run_standalone,axial_cantilever_check
from tools.audit_report_publication import stage_audit_refresh

INPUT_NAME = "standalone_input.json"
RESULT_NAME = "standalone_results.json"


def _evaluate_benchmark(model):
    report = run_standalone(model)
    analytic = axial_cantilever_check(model, report)
    report["independent_analytic_check"] = analytic
    report["overall"] = "BENCHMARK_PASS_ONLY" if analytic["pass"] else "BENCHMARK_FAIL"
    return report


def _publish_managed(model, output_root):
    if output_root == "":
        raise ValueError("--output-root requires a nonempty export path")
    owner = require_unlinked_export_path(output_root)
    if not owner.is_dir():
        raise NotADirectoryError(f"Select an existing export root: {owner}")
    run = create_case_run(owner, "SOFTWARE_DIAGNOSTICS", "STANDALONE_ELASTIC_BENCHMARK",
                          state="SOURCE_ONLY", model_sha256=model_sha256(model))
    print(f"Managed standalone benchmark run: {run}", file=sys.stderr, flush=True)
    try:
        atomic_json(run / "00_INPUT_SOURCE" / INPUT_NAME, model)
        record_case_status(run, "RUNNING", message="Solving the standalone elastic benchmark")
        report = _evaluate_benchmark(model)
        atomic_json(run / "02_RESULTS" / RESULT_NAME, report)
    except (Exception, KeyboardInterrupt) as exc:
        status = "INTERRUPTED" if isinstance(exc, KeyboardInterrupt) else "FAILED"
        try:
            record_case_status(run, status, message=f"{type(exc).__name__}: {exc}")
        except (OSError, ValueError) as status_error:
            print(f"Cannot finalize standalone benchmark manifest in {run}: {status_error}", file=sys.stderr)
        raise
    status = "COMPLETED_SOLVER_ONLY" if report["independent_analytic_check"]["pass"] else "FAILED"
    record_case_status(run, status, message=report["overall"])
    return run, report


def main(out=None, *, output_root=None):
    if out is not None and output_root is not None:
        raise ValueError("Choose either --out or --output-root")
    model = cantilever_example()
    if output_root is None:
        folder = Path("standalone_benchmark_output" if out is None else out).expanduser().absolute()
        with stage_audit_refresh(folder, overview=RESULT_NAME) as stage_path:
            report = _evaluate_benchmark(model)
            atomic_json(stage_path(INPUT_NAME), model)
            atomic_json(stage_path(RESULT_NAME), report)
    else:
        folder, report = _publish_managed(model, output_root)
    print(report["overall"], "outputs", folder)
    if not report["independent_analytic_check"]["pass"]:
        raise RuntimeError("Analytical cantilever check failed")
    return report

if __name__=="__main__":
    parser = argparse.ArgumentParser()
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--out", help="Write a standalone input and result pair (default: standalone_benchmark_output)")
    output.add_argument("--output-root", help="Save a managed benchmark run under an existing export root")
    args = parser.parse_args()
    main(args.out, output_root=args.output_root)
