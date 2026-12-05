"""Stage 06 M0-M6 outrigger comparison, research evidence only.

python 33_COMPARE_OUTRIGGERS.py "D:/Thesis/M0_M6_Comparison_Manifest.json"

Workflow ID: outrigger_comparison
[REF docs/programs/27_M0_M6_OUTRIGGER_COMPARISON.md] Launcher usage and engineering scope.
"""
import argparse
import json
from pathlib import Path
from components.nonlinear_time_history.variant_comparison import load_case_manifest
from components.inputs.output_contract import atomic_json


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
             "device": p.family("ozkaya2026.device"),
             "cases": [p.ozkaya2026_reference_comparison(case)
                       for case in ("CSS", *(f"ESS{i}" for i in range(1, 8)))]},
            {"source": "L024", "locator": "Tables 1, 7, 8; Section 2.1",
             "scope": "Scaled steel frame; means over seven different records",
             "device": p.family("zhou2013.device"),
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
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--literature-context", action="store_true",
                        help="append published reference cases separately from project results")
    opts=parser.parse_args(argv)
    target=opts.output or opts.manifest.parent/"M0_M6_Research_Comparison.json"
    result=load_case_manifest(opts.manifest,output=target)
    if opts.literature_context:
        result={**result,"literature_context":literature_context()}
    # Publish the validated derived result via the canonical atomic writer.
    # [REF docs/source/components/inputs/output_contract.py.md]
    atomic_json(target,result)
    print(json.dumps({"status":result["status"],"cases":result["paired_case_keys"],
                      "output":str(target)},indent=2))
    return result
if __name__=="__main__":main()
