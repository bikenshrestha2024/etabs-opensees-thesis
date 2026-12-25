"""Storey stiffness against height with the NBC 105:2025 §5.4.1.2 soft-storey screen.

Workflow ID: storey_stiffness
Diagnostic screen, not acceptance. Runs the existing irregularity model review (centred 1% W
reference load about the seismic gravity state, SLS and ULS, X and Y) or reads a storey table
(launcher 40 Storey_Response.csv, M6 cuts), then reports the storey stiffness profile, the
ratios to the storey above and to the mean of the three above, and the soft storeys.
[REF docs/programs/STOREY_STIFFNESS.md]
"""

import argparse
import sys
from pathlib import Path


def main(argv=None):
    """Run Module 41 on an assembled export or a storey table. [REF docs/source/41_STOREY_STIFFNESS.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--export", help="Assembled ETABS export folder (runs the existing model review)")
    source.add_argument("--table", help="Storey table CSV (e.g. launcher 40 Storey_Response.csv)")
    parser.add_argument("--states", nargs="+", default=["SLS", "ULS"], choices=("SLS", "ULS"))
    parser.add_argument("--out", help="Output folder (required with --table; default for --export: "
                                      "09_SOFTWARE_DIAGNOSTICS run)")
    args = parser.parse_args(argv)
    if args.table and not args.out:
        parser.error("--table requires --out")

    from components.validation import storey_stiffness_profile as sp
    from components.validation.storey_stiffness_report import publish

    run = None
    if args.table:
        profiles = sp.read_table(args.table)
        info = dict(label=Path(args.table).name, route="storey table", table=str(Path(args.table).resolve()))
        out = Path(args.out)
    else:
        from components.validation.irregularity_review import run_model_review
        folder = Path(args.export).resolve()
        if args.out:
            out = Path(args.out)
        else:
            from components.inputs.output_contract import create_case_run
            run = create_case_run(folder, "SOFTWARE_DIAGNOSTICS", "STOREY_STIFFNESS", state="PRELOADED")
            out = run / "02_RESULTS"
        review = run_model_review(folder, out / "irregularity_review", states=tuple(args.states))
        profiles = sp.profiles_from_review(review)
        info = dict(label=str(folder), route="irregularity_review.run_model_review", states=args.states,
                    model_sha256=review.get("model_sha256"))
    result = sp.screen(profiles)
    for path in publish(result, info, out):
        print(path)
    if args.export:
        # Excel and Word file with the hand calculation, clauses and sources. [REF docs/source/components/validation/stiffness_basis_report.py.md]
        from components.validation import stiffness_basis_report as basis
        case = basis.read_case(folder.name, folder, [out / "irregularity_review"])
        for path in basis.publish([case], out):
            print(path)
    if run is not None:
        from components.inputs.output_contract import record_case_status
        record_case_status(run, "COMPLETED_SOLVER_ONLY", message="Diagnostic stiffness screen; not acceptance")
    print(f"[41] {result['overall']}: {len(result['soft_storeys'])} soft storey rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
