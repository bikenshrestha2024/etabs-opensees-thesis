"""Stress change in every element and node: full gravity, NBC 105:2025 combinations and model variants.

Workflow ID: stress_change
Elastic first-order screen, not acceptance. Each export is built on the 32 physical supports and solved
for full gravity (1.0D + 1.0L) and the NBC section 3.6 combinations with ESM and MRSM (CQC, section 7.5
scale) through the existing combination engine. Stresses of every wall and floor shell (corners, membrane
and faces), every frame (four section corners at each end) and every pier cut (gross section, Annex A
section 5.3) are reported, with node averages, the jumps between adjacent elements, hot spots, storey
profiles and maps. With several exports, the first is the baseline and the others are compared with it
node by node and element by element. Saved runs can be compared again without solving.
[REF docs/programs/STRESS_CHANGE.md]
"""

import argparse
import sys
from pathlib import Path


def main(argv=None):
    """Run Module 45. [REF docs/source/45_STRESS_CHANGE.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--exports", nargs="+", help="Assembled exports; the first is the baseline")
    source.add_argument("--runs", nargs="+", help="Saved run folders (out/runs/<name>) to compare without solving")
    parser.add_argument("--modes", type=int, default=30, help="Modes for MRSM (90 %% mass below 33 Hz is required)")
    parser.add_argument("--esm-only", action="store_true", help="Full gravity and ESM combinations only (faster)")
    parser.add_argument("--no-floors", action="store_true", help="Leave the floor shells out")
    parser.add_argument("--top", type=int, default=50, help="Hot spots and variant changes listed per group")
    parser.add_argument("--out", required=True, help="Output folder (outside every export)")
    args = parser.parse_args(argv)
    out = Path(args.out).resolve()
    folders = [Path(p).resolve() for p in (args.exports or args.runs)]
    if args.exports and any(out == e or e in out.parents for e in folders):
        parser.error("--out must be outside every export so the source folders are not changed")
    if len({f.name for f in folders}) != len(folders):
        parser.error("Give exports or runs with different folder names; the names label the results")
    if args.modes < 1 or args.top < 1:
        parser.error("--modes and --top must be positive")

    from components.validation import stress_change as sc
    from components.validation.stress_change_report import publish
    runs = []
    for folder in folders:
        if args.exports:
            print(f"[45] {folder.name}: solving", flush=True)
            run = sc.run_export(folder, modes=args.modes, include_floors=not args.no_floors,
                                esm_only=args.esm_only)
            sc.save_run(run, out / "runs" / folder.name)
        else:
            run = sc.load_run(folder)
        runs.append(run)
    comparisons = [(runs[0], run, sc.compare_runs(runs[0], run)) for run in runs[1:]]
    written = publish(dict(runs=runs, comparisons=comparisons), out, top=args.top)
    print(f"[45] {len(runs)} runs, {len(comparisons)} comparisons; {len(written)} files in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
