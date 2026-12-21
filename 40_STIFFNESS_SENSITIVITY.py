"""Stiffness modifier sensitivity of the assembled OpenSees model.

Workflow ID: stiffness_sensitivity
Diagnostic only, not acceptance. Changes wall, column, beam and slab stiffness one group at a
time to NBC 105:2025 Table 3-1 and IS 16700:2023 Table 5 targets (or user variants such as
coupling beams or FVD stiffness) and reports the change in periods, storey drifts, storey
stiffness and each element family's share of the base shear.
[REF docs/programs/STIFFNESS_SENSITIVITY.md]
"""

import argparse
import json
import sys
from pathlib import Path


def main(argv=None):
    """Run Module 40 on an assembled export. [REF docs/source/40_STIFFNESS_SENSITIVITY.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", required=True, help="Assembled ETABS export folder (main building model)")
    parser.add_argument("--variants", help="JSON list of variants; replaces the NBC/IS default set")
    parser.add_argument("--groups", help="Optional JSON {element tag: family name}, e.g. coupling beams or FVDs")
    parser.add_argument("--mode", choices=("elastic", "nonlinear"), default="elastic")
    parser.add_argument("--research-profile", help="Research profile passed to the model builder")
    parser.add_argument("--limit-state", default="ULS", choices=("ULS", "SLS"))
    parser.add_argument("--modes", type=int, default=6, help="Modes per case (0 skips eigen)")
    parser.add_argument("--solver", default="PythonSparse", help="Eigen solver passed to solve_eigen")
    parser.add_argument("--out", help="Output folder (default: 09_SOFTWARE_DIAGNOSTICS run)")
    args = parser.parse_args(argv)

    import openseespy.opensees as ops
    from components.model.assembly import build_complete_model
    from components.validation import stiffness_sensitivity as ss
    from components.validation.stiffness_sensitivity_report import publish

    folder = Path(args.export).resolve()
    built = build_complete_model(folder, mode=args.mode, preload=False, limit_state=args.limit_state,
                                 research_profile=args.research_profile)
    groups = json.loads(Path(args.groups).read_text(encoding="utf-8-sig")) if args.groups else None
    if args.variants:
        variants = json.loads(Path(args.variants).read_text(encoding="utf-8-sig"))
        as_built = None
    else:
        cfg = json.loads((folder / "OpenSees_Complete_Model_Config_V118.json").read_text(encoding="utf-8-sig"))
        as_built = ss.as_built_from_config(cfg, args.limit_state, args.mode, args.research_profile)
        variants = ss.default_variants(as_built, args.limit_state)
        if not variants:
            parser.error("No default variant applies to this model (nonlinear mode or tabulated shells); "
                         "supply --variants")
    result = ss.run(ops, variants, modes=args.modes, solver=args.solver, families=groups)
    state = f"unloaded, {args.mode}, {args.limit_state}; reference lateral load only"
    source = dict(label=str(folder), state=state, as_built_modifiers=as_built, nodes=built.get("nodes"),
                  input_identity=str(built.get("input_identity", "")), solver=args.solver)
    run = None
    if args.out:
        out = Path(args.out)
    else:
        from components.inputs.output_contract import create_case_run
        run = create_case_run(folder, "SOFTWARE_DIAGNOSTICS", "STIFFNESS_SENSITIVITY", state="UNLOADED")
        out = run / "02_RESULTS"
    for path in publish(result, source, out):
        print(path)
    if run is not None:
        from components.inputs.output_contract import record_case_status
        record_case_status(run, "COMPLETED_SOLVER_ONLY", message="Diagnostic sensitivity study; not acceptance")
    print(f"[40] {len(result['cases']) - 1} variants, {len(result['unsupported'])} unsupported element properties")
    return 0


if __name__ == "__main__":
    sys.exit(main())
