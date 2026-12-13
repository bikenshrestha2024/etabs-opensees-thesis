"""Open the standalone case-linked OpenSees Studio workbench.

Workflow ID: opensees_studio
[REF docs/programs/OPENSEES_STUDIO.md]
"""

import argparse


def main(argv=None):
    """Open Module 37 with an optional saved export. [REF docs/source/37_OPENSEES_STUDIO.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", help="Saved ETABS export or assembled model directory")
    parser.add_argument("--model-sha256", help="Require this assembled model fingerprint")
    parser.add_argument("--operations", action="store_true", help="Open the numbered operations tab")
    args = parser.parse_args(argv)
    if args.model_sha256 and not args.export:
        parser.error("--model-sha256 requires --export")

    from components.ui.opensees_studio_module import launch

    options = {"show_operations": True} if args.operations else {}
    launch(folder=args.export, expected_model_sha256=args.model_sha256, **options)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
