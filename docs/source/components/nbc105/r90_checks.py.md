# Checks of the ribbed-brace study with fixed sections

[Source](../../../../components/nbc105/r90_checks.py) · [Results and method](../../../validation/R90_FIXED_SECTIONS.md) · [Test](../../../../tests/test_r90_checks.py)

Repeats the design of the coupling-beam diagonals from the saved forces of the linear study and compares it with the shared bar schedule. It also makes two separate comparisons that decide nothing: the full 2.75 multiplier of NBC 105:2025 Annex B §6.2, printed p. 94, on the beams and columns beside braces, and the shear stress limits of IS 16700:2023 §8.5.8, printed p. 13.

```powershell
python -m components.nbc105.r90_checks "<study folder>" "<linear review folder>" "<new output folder>"
```

No building model is solved and no live run is changed.

Use [the common schedule workflow](../../../validation/R90_FIXED_SECTIONS.md#recheck-the-common-r90-bars-from-the-gui) for the current seven-layout member checks, assumptions, limits and file descriptions. The older two-input replay remains available for comparison.

## Common R90 bars

Run **More tools → M0–M6 member checks** and **Open bar schedule and flags** in the direct controls. Save both Studio projects again to include the matching report paths in the materials files and the project index. See [opening reinforcement and separate sensitivities](../nbc105/r90_fixed_detail.py.md). Proposed bars stay outside the active solver models.

The GUI already uses sequential MKL for its member worker. For combined OpenSeesPy and NumPy tests in the Windows conda environment, set `$env:MKL_THREADING_LAYER="SEQUENTIAL"` before starting Python. Setting the thread count alone did not prevent a native abort in the mixed-process test suite.

See the [follow-up on the 46 ESM flags](r90_followup.py.md) for revised beam, column, joint and anchorage checks.
