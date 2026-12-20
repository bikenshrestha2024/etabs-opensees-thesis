# M6 modal truncation sensitivity

This reproduces the two Kobe [coupled Maxwell sizing screens](m6_screen.py.md) using the original and shared-header replacement modes. It reads previously extracted 96-mode bases. No new building assembly, eigenanalysis or nonlinear building run is involved. The separate steel-reference CQC calculation supplies coupling-beam demands and has its own participation checks.

## Inputs and invocation

Run from the repository root using Python 3.11 or newer with the project dependencies, including NumPy, SciPy, Numba, openpyxl and psutil. Use a dedicated process. The command limits numerical library threads to one and checks for more than 2 GiB of available RAM before loading the archived solver for a calculation.

* `M6_Edge_Kobe` must contain the source model in `Layouts/M6`, the original `Sizing` directory and `Load_Path/SharedPair/Sizing`. Both need `Plan.json`, `Modes.npz`, `Selected/Sizing.json` and `Selected/Link_Screen.csv`. Shared sizing also needs `Basis.json` and `Comparison.json`.
* Supply the archived `run_coupled_sizing.py` from the Export 5 Taylor screen. Both sizing receipts and the module's pinned SHA256 must agree with its bytes. It is a private input. The calculation calls its `history` function directly and never runs its workbook or batch entry point.
* The matched-file directory must contain both Kobe components under the filenames in the [Soil C register](../../docs/ground_motions/seismomatch_20261104/matched_component_register.csv). The source hashes must match the register and shared screen. The input is 4,095 samples per component at 0.01 s, converted from g using 9.81 m/s² with spectral multiplier 1. The solver receives A and B once and swaps them internally for YX.

Replace the example paths with the prepared directories. Use `--check` to verify the inputs without importing the archived solver, performing an integration or writing output.

```text
python -B -m tools.kobe_recovery.m6_mode_sensitivity "path/to/M6_Edge_Kobe" --solver "path/to/FVD_Taylor_Export5/run_coupled_sizing.py" --motions "path/to/matched" --check
```

Remove `--check` to calculate. The default destination is `Load_Path/Mode_Sensitivity.csv` under the supplied study. For an independent reproduction add `--output "path/to/fresh.csv"` in an existing directory. The file is created exclusively after all checks and calculations succeed.

## Reading the comparison

For each model, XY and YX orientation, and coefficient multiplier 0.85, 1.00 or 1.15, the script compares 96, 13, 40 and 64 modes. This gives 48 rows. The saved selection already includes the scale. Each row uses all 40 devices and 40.94 s of shaking. The solver requests a 1.25 ms internal step and may refine it. Each 96-mode replay must reproduce the three device metrics to less than 0.00001% difference before the shorter bases are tried.

The script computes `100 × |test − reference| / max(reference, 1e-8)` for each corresponding device, separately for peak force in kN, peak piston travel in mm and energy in kN·m. Each reference is that device's saved 96-mode response at the same orientation and coefficient. The tag identifies the greatest percentage change, which may occur on a different device from the largest absolute demand. Roof displacement is in metres and drift is a dimensionless ratio.

The historical CSV contained the following largest absolute percentage changes across both models, both orientations and all three coefficients. These are recorded values. The read-only validation checked its 48-row order and all 12 baseline rows against the saved screens without repeating the integrations.

| Modes | Force | Piston travel | Energy |
| ---: | ---: | ---: | ---: |
| 13 | 1.91650% | 2.14028% | 4.22438% |
| 40 | 0.00981% | 0.00689% | 0.00800% |
| 64 | 0.00468% | 0.00393% | 0.00496% |

These changes quantify truncation relative to the archived basis. They do not establish accuracy beyond 96 modes, full-building convergence, equipment qualification or design acceptance.

Run focused tests with `python -B -m pytest -q -p no:cacheprovider tests/test_m6_mode_sensitivity.py`.
