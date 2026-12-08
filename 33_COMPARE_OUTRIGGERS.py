"""Compare M0–M6 research cases or completed conventional, FVD and BRB lots.

python 33_COMPARE_OUTRIGGERS.py "D:/Thesis/M0_M6_Comparison_Manifest.json"

Workflow ID: outrigger_comparison
[REF docs/programs/27_M0_M6_OUTRIGGER_COMPARISON.md] Launcher usage and engineering scope.
"""
import argparse
import json
from pathlib import Path
from components.nonlinear_time_history.variant_comparison import load_case_manifest
from components.inputs.output_contract import atomic_json, stage_new_report_bundle


def literature_context():
    """Published response benchmarks, separately labelled from the project.

    [REF L011 Tables 6-9; L024 Tables 1, 7-8; L015 Table 6]
    Values come from the canonical accessors. Never rank a project model
    against these non-equivalent source cases or use them as acceptance limits.
    """
    from components.sections import literature_parameter_sets as p
    return {
        "status": "REFERENCE_ONLY_NOT_PROJECT_ACCEPTANCE",
        "project_transfer_approved": False,
        "units": {"roof_disp": "m", "drift": "ratio", "base_shear": "kN",
                  "period": "s", "frequency": "Hz", "pga": "g",
                  "reduction": "ratio", "extra_damping": "ratio"},
        "studies": [
            {"source": "L011", "locator": "Tables 6, 7, 9",
             "scope": "20-storey irregular composite model; different spectrum and devices",
             "device": p.ozkaya2026_device(),
             "cases": [p.ozkaya2026_reference_comparison(case)
                       for case in ("CSS", *(f"ESS{i}" for i in range(1, 8)))]},
            {"source": "L024", "locator": "Tables 1, 7, 8; Section 2.1",
             "scope": "Scaled steel frame; means over seven different records",
             "device": p.zhou2013_device(),
             "periods": p.zhou2013_reference_periods(),
             "cases": [p.zhou2013_reference_comparison(case)
                       for case in ("p035", "p100", "p220", "p400")]},
            {"source": "L015", "locator": "Table 6",
             "scope": "Coupled-wall specimen modal frequencies; no mode-shape equivalence",
             "cases": [p.rezapour2026_frequency_comparison(case)
                       for case in ("SSW", "ASW")]},
        ],
    }


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, nargs="?", help="M0–M6 comparison manifest")
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--lots", nargs=3, metavar=("CONVENTIONAL", "FVD", "BRB"),
                        help="Compare three completed Stage 38 run directories")
    inputs.add_argument("--lot", nargs=2, metavar=("ROLE", "RESULTS"),
                        help="Export one checked Stage 38 lot")
    parser.add_argument("--table", help="Output table for --lots or --lot")
    parser.add_argument("--include-histories", action="store_true", help="Include time series in the three-lot XLSX bundle")
    parser.add_argument("--include-wall-base-cut", action="store_true", help="Include the common-origin wall base cut")
    roles = parser.add_mutually_exclusive_group()
    roles.add_argument("--study-role-review", type=Path, help="Require reviewed ETABS roles and complete response histories")
    roles.add_argument("--brace-role-candidates", type=Path, help="Group source-bound topology candidates in the report")
    parser.add_argument("--short-trial", action="store_true",
                        help="Read explicitly truncated diagnostics with --lot or --lots")
    parser.add_argument("--output", type=Path, help="Comparison path; use .zip for all checked Stage 38 tables")
    parser.add_argument("--literature-context", action="store_true",
                        help="append published reference cases separately from project results")
    opts=parser.parse_args(argv)
    if opts.lots or opts.lot:
        if opts.manifest or opts.literature_context or opts.output is None:
            parser.error("--lots or --lot requires --output and no M0–M6 manifest or literature context")
        from components.nonlinear_time_history.lot_comparison import main as lot_main

        lot_args = [*(opts.lots or ["--lot", *opts.lot]), "--output", str(opts.output)]
        if opts.table:
            lot_args.extend(("--table", opts.table))
        if opts.short_trial:
            lot_args.append("--short-trial")
        if opts.include_histories:
            lot_args.append("--include-histories")
        if opts.include_wall_base_cut:
            lot_args.append("--include-wall-base-cut")
        if opts.study_role_review:
            lot_args.extend(("--study-role-review", str(opts.study_role_review)))
        if opts.brace_role_candidates:
            lot_args.extend(("--brace-role-candidates", str(opts.brace_role_candidates)))
        return lot_main(lot_args)
    if (opts.manifest is None or opts.table or opts.short_trial or opts.include_histories
            or opts.include_wall_base_cut or opts.study_role_review or opts.brace_role_candidates):
        parser.error("Supply a manifest, --lots for three result directories or --lot for one result directory")
    target = (opts.output or opts.manifest.parent / "M0_M6_Research_Comparison.json").expanduser()
    result=load_case_manifest(opts.manifest,output=target)
    if opts.literature_context:
        result={**result,"literature_context":literature_context()}
    # Preserve existing comparisons and publish only complete new reports.
    # [REF docs/source/components/inputs/output_contract.py.md]
    with stage_new_report_bundle(target.parent, (target.name,)) as (_, staged):
        atomic_json(staged / target.name, result)
    print(json.dumps({"status":result["status"],"cases":result["paired_case_keys"],
                      "output":str(target)},indent=2))
    return result
if __name__=="__main__":main()
