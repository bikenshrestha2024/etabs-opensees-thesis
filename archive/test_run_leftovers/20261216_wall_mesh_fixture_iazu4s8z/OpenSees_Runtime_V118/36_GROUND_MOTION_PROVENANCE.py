"""Compare original PEER and matched Soil C motion files against their registers.

Workflow ID: ground_motion_provenance
[REF docs/programs/36_GROUND_MOTION_PROVENANCE.md]

The verifier checks file identity and pair timing and writes a separate report.
"""
from tools.verify_original_matched_pairs import main


if __name__ == "__main__":
    raise SystemExit(main())
