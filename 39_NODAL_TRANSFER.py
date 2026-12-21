"""Check node-to-node and element-to-element force transfer in an assembled OpenSees model.

Workflow ID: nodal_transfer
Diagnostic only, not acceptance. After the builder's gravity preload, checks every node's
balance, moves diaphragm constraint actions to their master node and checks that they close,
and reports the force each element family (wall, coupling beam, column, FVD, slab...) delivers
at shared nodes and supports.
[REF docs/programs/NODAL_TRANSFER.md]
"""

import argparse
import sys
from pathlib import Path


def main(argv=None):
    """Run Module 39 on an assembled export or a saved snapshot. [REF docs/source/39_NODAL_TRANSFER.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--export", help="Assembled ETABS export folder (main building model)")
    source.add_argument("--snapshot", help="Snapshot .json written by nodal_transfer_report.save_snapshot")
    parser.add_argument("--groups", help="Optional JSON {element tag: family name}, e.g. coupling beams or FVDs")
    parser.add_argument("--mode", choices=("elastic", "nonlinear"), default="elastic")
    parser.add_argument("--research-profile", help="Nonlinear research profile passed to the model builder")
    parser.add_argument("--limit-state", default="ULS")
    parser.add_argument("--out", help="Output folder (required with --snapshot; default for --export: "
                                      "09_SOFTWARE_DIAGNOSTICS run)")
    args = parser.parse_args(argv)
    if args.snapshot and not args.out:
        parser.error("--snapshot requires --out")

    from components.validation import nodal_transfer as nt
    from components.validation.nodal_transfer_report import load_snapshot, publish

    run = None
    if args.snapshot:
        snap = load_snapshot(args.snapshot, args.groups)
        info = dict(label=snap.get("label") or Path(args.snapshot).name, state=snap.get("state", "as saved"),
                    route="saved snapshot file", snapshot_file=str(Path(args.snapshot).resolve()))
        out, keep = Path(args.out), None
    else:
        import json
        import openseespy.opensees as ops
        from components.model.assembly import build_complete_model

        folder = Path(args.export).resolve()
        built = build_complete_model(folder, mode=args.mode, preload=True,
                                     limit_state=args.limit_state, research_profile=args.research_profile)
        groups = json.loads(Path(args.groups).read_text(encoding="utf-8-sig")) if args.groups else None
        state = f"after builder gravity preload, {args.mode}, {args.limit_state}"
        snap = nt.snapshot_from_domain(ops, label=str(folder), state=state, families=groups)
        info = dict(label=str(folder), state=state, route="live OpenSees domain", nodes=built.get("nodes"),
                    input_identity=str(built.get("input_identity", "")))
        keep = snap
        if args.out:
            out = Path(args.out)
        else:
            from components.inputs.output_contract import create_case_run
            run = create_case_run(folder, "SOFTWARE_DIAGNOSTICS", "NODAL_TRANSFER", state="PRELOADED")
            out = run / "02_RESULTS"
    result = nt.analyse(snap)
    for path in publish(result, info, out, snapshot=keep):
        print(path)
    if run is not None:
        from components.inputs.output_contract import record_case_status
        record_case_status(run, "COMPLETED_SOLVER_ONLY", message="Diagnostic transfer review; not acceptance")
    print(f"[39] {result['status']}: {result['counts']['nodes']} nodes, {result['counts']['elements']} elements")
    return 0


if __name__ == "__main__":
    sys.exit(main())
