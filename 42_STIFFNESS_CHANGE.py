"""Stiffness change during completed time histories, cycle by cycle, from the recorded files.

Workflow ID: stiffness_change
Diagnostic, not acceptance. Reads the NBC105_NLTHA_<case>_Base_Shear_Roof.csv and
_Device_Force_Stroke.csv files under a results folder (searched recursively, so run matrices and M6
sets work) and reports the peak-to-peak secant stiffness of every half cycle: global base shear
against roof displacement in X and Y, and each FVD or BRB.
[REF docs/programs/STIFFNESS_CHANGE.md]
"""

import argparse
import sys
from pathlib import Path


def main(argv=None):
    """Run Module 42 on a folder of NLTHA results. [REF docs/source/42_STIFFNESS_CHANGE.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", required=True, help="Folder holding NLTHA case outputs (searched recursively)")
    parser.add_argument("--out", required=True, help="Output folder (kept apart from the run's own evidence)")
    parser.add_argument("--reference-x", type=float, help="Reference base-shear/roof stiffness in X (kN/m)")
    parser.add_argument("--reference-y", type=float, help="Reference base-shear/roof stiffness in Y (kN/m)")
    parser.add_argument("--reversal-fraction", type=float, default=0.10,
                        help="A turning point counts once the response reverses by this fraction of its range")
    parser.add_argument("--no-devices", action="store_true", help="Skip the device force-stroke files")
    args = parser.parse_args(argv)
    for value in (args.reference_x, args.reference_y):
        if value is not None and not value > 0:
            parser.error("A reference stiffness must be positive.")
    results, out = Path(args.results).resolve(), Path(args.out).resolve()
    if out == results or results in out.parents:
        parser.error("--out must be outside --results so the run's evidence folder is not changed")

    from components.validation.stiffness_history import run
    from components.validation.stiffness_history_report import publish
    references = {k: v for k, v in (("X", args.reference_x), ("Y", args.reference_y)) if v is not None}
    result = run(results, references=references, reversal_fraction=args.reversal_fraction,
                 devices=not args.no_devices)
    for path in publish(result, out):
        print(path)
    channels = sum(len(c["channels"]) for c in result["cases"])
    print(f"[42] {len(result['cases'])} cases, {channels} channels analysed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
