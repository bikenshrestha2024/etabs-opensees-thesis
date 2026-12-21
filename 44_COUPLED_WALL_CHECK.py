"""Coupled shear walls with openings: pier forces, coupling beams and degree of coupling (elastic NBC 105:2025).

Workflow ID: coupled_wall_check
Elastic screen, earthquake load only, not acceptance. Each export is built elastic and unloaded with the
lintels as wall shells and/or as the existing TBI or Naish beam-plus-hinge candidate. The walls are cut at
every floor level (piers P1, P2, ... from wall_sets) and at mid-span of every lintel (S1..S4). The NBC
equivalent static load case gives the degree of coupling, the walls' share of storey shear and overturning,
and the beam-to-pier axial transfer; the response spectrum (CQC, section 7.5 force scale) gives the design
pier forces and coupling-beam shear, the Annex A section 5.5.2(a) diagonal-reinforcement trigger, and the
coupling-beam rotation (x R_mu, section 5.5.1.1) against Naish 2013 Table 5.
[REF docs/programs/COUPLED_WALL_CHECK.md]
"""

import argparse
import json
import sys
from pathlib import Path


def main(argv=None):
    """Run Module 44. [REF docs/source/44_COUPLED_WALL_CHECK.py.md]"""
    from components.validation import coupled_wall as cw
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exports", nargs="+", required=True, help="Assembled exports (main building, M6, ...)")
    parser.add_argument("--spectrum", required=True,
                        help="Spectrum JSON: limit_state, soil, Z, I, rmu, omegau, omegas, damping, T1_X, T1_Y")
    parser.add_argument("--lintel-models", nargs="+", choices=cw.LINTEL_MODELS, default=["SHELL", "TBI"],
                        help="Lintel models to run and compare (default: SHELL TBI)")
    parser.add_argument("--modes", type=int, default=30, help="Modes for the response spectrum")
    parser.add_argument("--fck", type=float, help="Concrete characteristic strength (MPa); default: lintel material grade")
    parser.add_argument("--fy", type=float, help="Diagonal bar yield strength (MPa); default: lintel_beam_hinge (Fe500)")
    parser.add_argument("--alpha", type=float, help="Diagonal angle (degrees); default: lintel_beam_hinge (33)")
    parser.add_argument("--out", required=True, help="Output folder (outside every export)")
    args = parser.parse_args(argv)
    out = Path(args.out).resolve()
    exports = [Path(p).resolve() for p in args.exports]
    if any(out == e or e in out.parents for e in exports):
        parser.error("--out must be outside every export so the source folders are not changed")
    if len(set(args.lintel_models)) != len(args.lintel_models):
        parser.error("Each lintel model once")
    for name, value in (("--fck", args.fck), ("--fy", args.fy), ("--alpha", args.alpha)):
        if value is not None and not value > 0:
            parser.error(f"{name} must be positive")
    try:
        cfg = cw.spectrum_config(json.loads(Path(args.spectrum).read_text(encoding="utf-8-sig")))
    except (OSError, ValueError) as exc:
        parser.error(f"--spectrum: {exc}")

    from components.model.lintel_beam_hinge import ALPHA_DEG_DEFAULT, FY_MPA_DEFAULT
    from components.validation.coupled_wall_report import publish
    runs = []
    for folder in exports:
        for model in args.lintel_models:
            print(f"[44] {folder.name}: lintels as {model}", flush=True)
            runs.append(cw.run_export(folder, cfg, lintel_model=model, nmodes=args.modes, fck=args.fck,
                                      fy=args.fy, alpha=args.alpha))
    result = dict(spectrum=cfg, lintel_models=args.lintel_models, modes=args.modes,
                  fy_mpa=FY_MPA_DEFAULT if args.fy is None else args.fy,
                  alpha_deg=ALPHA_DEG_DEFAULT if args.alpha is None else args.alpha, runs=runs, status=cw.STATUS)
    written = publish(result, out)
    print(f"[44] {len(runs)} runs; {len(written)} files in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
