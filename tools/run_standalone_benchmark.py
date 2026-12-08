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
from components.inputs.output_contract import atomic_json
from src.thesis_core.neutral_model import cantilever_example
from src.opensees_engine.standalone import run_standalone,axial_cantilever_check
from tools.audit_report_publication import stage_audit_refresh

def main(out):
    folder = Path(out).expanduser().absolute()
    result_name = "standalone_results.json"
    with stage_audit_refresh(folder, overview=result_name) as stage_path:
        model = cantilever_example()
        report = run_standalone(model)
        analytic = axial_cantilever_check(model, report)
        report["independent_analytic_check"] = analytic
        report["overall"] = "BENCHMARK_PASS_ONLY" if analytic["pass"] else "BENCHMARK_FAIL"
        atomic_json(stage_path("standalone_input.json"), model)
        atomic_json(stage_path(result_name), report)
    print(report["overall"], "outputs", folder)
    if not analytic["pass"]:
        raise RuntimeError("Analytical cantilever check failed")
    return report

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",default="standalone_benchmark_output")
    args=parser.parse_args();main(args.out)
