# Tests for the M2, M4 and M6 damper view

[Test source](../../../tests/test_damper_review.py) · [Damper comparison](../components/ui/damper_review.py.md)

Temporary indexed files exercise layout and floor ordering, separate force and travel events, missing values and exact screen thresholds. The tests reject changed files, duplicate identities, invalid values and differing M6 coefficients. A temporary queue verifies that a held start can coexist with an active interval. These checks use no building solver.

```powershell
python -m pytest -q tests/test_damper_review.py
```

The dated Trial 1 checks cover separate M6 levels, different peak force and speed drivers, missing M4 and M6 nonlinear runs, margin consistency and the distinction between the plate reference and shear screen.

Review 51 tests the refined M6 cap force and rejects inconsistent original and refined margins independently.
