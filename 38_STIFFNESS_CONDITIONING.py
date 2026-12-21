"""Check the stiffness matrix of an assembled OpenSees model for ill-conditioning.

Workflow ID: stiffness_conditioning
Diagnostic only, not acceptance. Reports zero or negative diagonals, stiffness
contrast per DOF type, asymmetry, raw and scaled condition numbers and the nodes
that control the weakest direction.
[REF docs/programs/STIFFNESS_CONDITIONING.md]
"""

import argparse
import sys
from pathlib import Path


def main(argv=None):
    """Run Module 38 on an assembled export or a saved matrix. [REF docs/source/38_STIFFNESS_CONDITIONING.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--export", help="Assembled ETABS export folder (main building model)")
    source.add_argument("--matrix", help="Matrix .npz written by stiffness_conditioning_report.save_matrix")
    parser.add_argument("--mode", choices=("elastic", "nonlinear"), default="elastic")
    parser.add_argument("--research-profile", help="Nonlinear research profile passed to the model builder")
    parser.add_argument("--limit-state", default="ULS")
    parser.add_argument("--preload", action="store_true",
                        help="Analyse the tangent after the builder's gravity preload (else unloaded)")
    parser.add_argument("--out", help="Output folder (required with --matrix; default for --export: "
                                      "09_SOFTWARE_DIAGNOSTICS run)")
    parser.add_argument("--dense-limit", type=int, default=None,
                        help="Largest system checked by full SVD (default 2500); larger uses sparse LU")
    args = parser.parse_args(argv)
    if args.matrix and not args.out:
        parser.error("--matrix requires --out")

    from components.validation import stiffness_conditioning as sc
    from components.validation.stiffness_conditioning_report import load_matrix, publish

    limit = args.dense_limit or sc.DENSE_LIMIT
    run = None
    if args.matrix:
        k, owners, label = load_matrix(args.matrix)
        info = dict(label=label or Path(args.matrix).name, state="as saved", route="saved matrix file",
                    matrix_file=str(Path(args.matrix).resolve()))
        out = Path(args.out)
    else:
        import openseespy.opensees as ops
        from components.model.assembly import build_complete_model

        folder = Path(args.export).resolve()
        built = build_complete_model(folder, mode=args.mode, preload=args.preload,
                                     limit_state=args.limit_state, research_profile=args.research_profile)
        k, owners, route = sc.tangent_from_domain(ops, dense_limit=limit)
        state = ("after builder gravity preload" if args.preload else "unloaded") + f", {args.mode}, {args.limit_state}"
        info = dict(label=str(folder), state=state, **route,
                    nodes=built.get("nodes"), input_identity=str(built.get("input_identity", "")))
        if args.out:
            out = Path(args.out)
        else:
            from components.inputs.output_contract import create_case_run
            run = create_case_run(folder, "SOFTWARE_DIAGNOSTICS", "STIFFNESS_CONDITIONING",
                                  state=("PRELOADED" if args.preload else "UNLOADED"))
            out = run / "02_RESULTS"
    result = sc.analyse(k, owners, dense_limit=limit)
    for path in publish(result, info, out):
        print(path)
    if run is not None:
        from components.inputs.output_contract import record_case_status
        record_case_status(run, "COMPLETED_SOLVER_ONLY", message="Diagnostic conditioning review; not acceptance")
    print(f"[38] {result['status']}: {result['equations']} equations")
    return 0


if __name__ == "__main__":
    sys.exit(main())
