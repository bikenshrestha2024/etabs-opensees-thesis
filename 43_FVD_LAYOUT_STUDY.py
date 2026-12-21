"""FVD layout study: screen damper layouts by added damping, then write inactive override files for NLTHA.

Workflow ID: fvd_layout_study
Research screen, not acceptance. Layouts: the damped outrigger storey (one export per storey, built with the
existing outrigger layout builder), the braces that carry dampers (CO, CO+BT, CO+CT, CO+BT+CT) and the
direction (X, Y, both). Every layout uses one common device set (the sized Storey 13 lot), on two bases:
SAME_DEVICE and EQUAL_TOTAL. Each layout is ranked by its added damping ratio from an elastic modal energy
screen; the chosen layouts get inactive, unreviewed override files and a study file for the existing
fvd_study ledger, ready for the existing NLTHA runner, launcher 42 and the lot comparison.
[REF docs/programs/FVD_LAYOUT_STUDY.md]
"""

import argparse
import json
import sys
from pathlib import Path


def _selected(ranked, enumerations, write):
    """(export index, layout, basis) to write: all, the top N per direction and basis, or named layouts."""
    keys = [(i, lay["layout"], basis) for i, e in enumerate(enumerations) for lay in e["layouts"] for basis in e["bases"]]
    if write == "all" or not ranked:
        return keys
    if write.isdigit():
        top = {(r["export_index"], r["layout"], r["basis"]) for r in ranked if r["rank"] <= int(write)}
        return [k for k in keys if k in top]
    names = {n.strip() for n in write.split(",") if n.strip()}
    unknown = names - {k[1] for k in keys} - {f"{k[1]}_{k[2]}" for k in keys}
    if unknown:
        raise ValueError(f"Unknown layouts in --write: {sorted(unknown)}")
    return [k for k in keys if k[1] in names or f"{k[1]}_{k[2]}" in names]


def main(argv=None):
    """Run Module 43. [REF docs/source/43_FVD_LAYOUT_STUDY.py.md]"""
    from components.sections import fvd_layout_study as fl
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device-set", required=True, help="Folder of the sized lot (e.g. the staged Storey 13 case)")
    parser.add_argument("--exports", nargs="+", required=True,
                        help="Assembled exports, one per damped outrigger storey (height scan)")
    parser.add_argument("--roof-amplitude", nargs=2, type=float, metavar=("X_M", "Y_M"),
                        help="Roof displacement amplitude for the screen, X and Y (m); required unless --no-screen")
    parser.add_argument("--roles", nargs="+", choices=tuple(fl.ROLE_SETS), default=list(fl.ROLE_SETS))
    parser.add_argument("--directions", nargs="+", choices=fl.DIRECTIONS, default=list(fl.DIRECTIONS))
    parser.add_argument("--bases", nargs="+", choices=fl.BASES, default=list(fl.BASES))
    parser.add_argument("--limit-state", default="ULS", choices=("ULS", "SLS"))
    parser.add_argument("--research-profile", help="Research profile passed to the model builder")
    parser.add_argument("--modes", type=int, default=12, help="Modes per layout eigen analysis")
    parser.add_argument("--solver", default="PythonSparse", help="Eigen solver passed to solve_eigen")
    parser.add_argument("--write", default="3",
                        help="Override files to write: N (top N per direction and basis), 'all', or layout names")
    parser.add_argument("--no-screen", action="store_true", help="Skip the screen; write every override file")
    parser.add_argument("--out", required=True, help="Output folder (outside every export)")
    args = parser.parse_args(argv)
    if not args.no_screen and not args.roof_amplitude:
        parser.error("--roof-amplitude X_M Y_M is required for the screen (or use --no-screen)")
    if args.roof_amplitude and min(args.roof_amplitude) <= 0:
        parser.error("Roof amplitudes must be positive.")
    out = Path(args.out).resolve()
    exports = [Path(p).resolve() for p in args.exports]
    if any(out == e or e in out.parents for e in exports):
        parser.error("--out must be outside every export so the source folders are not changed")

    devices = fl.device_set(args.device_set)
    enumerations, layout_rows = [], []
    for index, folder in enumerate(exports):
        model = json.loads((folder / fl.MODEL).read_bytes())
        e = fl.enumerate_layouts(model, role_sets=tuple(args.roles), directions=tuple(args.directions))
        e.update(folder=folder, index=index, sha256=fl._sha256(folder / fl.MODEL), bases=tuple(args.bases))
        enumerations.append(e)
        layout_rows += [dict(export=str(folder), layout=lay["layout"], roles=lay["roles"], direction=lay["direction"],
                             storeys=lay["outrigger_storeys"], counts=json.dumps(lay["counts"]), skipped_reason="")
                        for lay in e["layouts"]]
        layout_rows += [dict(export=str(folder), layout=s["layout"], skipped_reason=s["reason"]) for s in e["skipped"]]
    names = [lay["layout"] for e in enumerations for lay in e["layouts"]]
    if len(names) != len(set(names)):
        parser.error("Two exports give the same layout name (same outrigger storey); give one export per storey")

    ranked, demand, unsupported = [], [], []
    if not args.no_screen:
        import openseespy.opensees as ops
        from components.model.assembly import build_complete_model
        from components.sections import fvd_layout_screen as fs
        amplitude = dict(zip("XY", args.roof_amplitude))
        rows = []
        for e in enumerations:
            if not e["layouts"]:
                continue
            build_complete_model(e["folder"], mode="elastic", preload=False, limit_state=args.limit_state,
                                 research_profile=args.research_profile)
            res = fs.screen(ops, e, devices, roof_amplitude=amplitude, modes=args.modes, solver=args.solver,
                            bases=args.bases)
            rows += [dict(r, export=str(e["folder"]), export_index=e["index"]) for r in res["rows"]]
            demand += [dict(r, export=str(e["folder"])) for r in res["devices"]]
            unsupported += res["unsupported"]
            ops.wipe()
        ranked = fs.rank(rows)

    from components.sections import fvd_study
    overrides = []
    by_name = {(e["index"], lay["layout"]): (e, lay) for e in enumerations for lay in e["layouts"]}
    for index, name, basis in _selected(ranked, enumerations, args.write):
        e, lay = by_name[index, name]
        overrides.append(fl.overrides(lay, fl.size(lay, devices, basis), devices, basis, e["sha256"]))
    study = dict(study_id="FVD_LAYOUT_STUDY", status="PLANNED_NOT_RUN",
                 purpose="Damper layout comparison with one common device set; see Layout_Ranking.csv.",
                 device_set=devices["folder"], runs=[fl.study_entry(o) for o in overrides],
                 acceptance="None. Numerical comparison only; not engineering acceptance.")
    result = dict(device_set=devices, layouts=layout_rows, ranked=ranked, devices=demand, unsupported=unsupported,
                  overrides=overrides, study=study, exports=[str(e) for e in exports],
                  settings=dict(roof_amplitude=args.roof_amplitude, limit_state=args.limit_state, modes=args.modes,
                                solver=args.solver, bases=args.bases, write=args.write, screened=not args.no_screen))
    from components.sections.fvd_layout_report import publish
    for path in publish(result, out):
        print(path)
    fvd_study.load_study(out / "FVD_LAYOUT_STUDY.json")  # the ledger tool must accept the study file
    screened = f"{len(ranked)} screened rows, " if ranked else "not screened, "
    print(f"[43] {len(names)} layouts, {screened}{len(overrides)} inactive override files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
