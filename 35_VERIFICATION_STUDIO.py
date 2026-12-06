"""Open the independent B01–B12 OpenSeesPy Verification Studio.

Workflow ID: verification_studio
[REF docs/programs/35_VERIFICATION_STUDIO.md]

The standalone Studio owns the models, solvers, tolerances and reports.
"""
from tools.verification_studio.ETABS_OpenSees_Verification_Studio_ALL_IN_ONE import main


if __name__ == "__main__":
    raise SystemExit(main())
