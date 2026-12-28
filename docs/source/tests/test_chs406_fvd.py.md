# Regression checks for the CHS406 fluid viscous dampers

[Tests](../../../tests/test_chs406_fvd.py) · [Implementation](../../../components/nbc105/chs406_fvd.py) · [Validation](../../validation/CHS406_FVD.md)

Run `python -m pytest tests/test_chs406_fvd.py -q`. These synthetic cases check the layout and card, required pair count, synchronized samples, one known single-point tail, changed source content, independent governing force and travel and the M0/M1/M3/M5 comparison order. The seven-domain modal and time-step checks run during the actual study build.
