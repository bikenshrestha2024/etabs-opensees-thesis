# Tests for local Trial 3 reports

[Tests](../../../tests/test_trial_t3_reports.py) · [Reader](../components/ui/trial_t3_reports.py.md)

A temporary M2 Kocaeli XY fixture checks that the selected controller job, final receipts, report card and CSV agree. Tests separate exceedances, references, missing coverage, absent braces and ratios rounded to 1.000. Mock Office packages exercise layout and drift checks without opening an application. The suite rejects swapped documents, changed inputs, a failed run and unrelated report data. It also checks that missing files remain visible and local summaries stay separate from indexed reviews.

## Review 61

Regression fixtures cover both report generations, incompatible and duplicate plate checks, and historical residual wording. These checks require no solver.
