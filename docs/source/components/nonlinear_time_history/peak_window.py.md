# Short trial around the ground peak

[Source](../../../../components/nonlinear_time_history/peak_window.py) · [Run](damped_outrigger.py.md) · [Solver](building_exploratory.py.md) · [Run form](../ui/studio_damped_nltha.py.md) · [Run all checks](../model/run_all_checks.py.md) · [Tests](../../tests/test_peak_window.py.md)

A sizing trial does not need the whole record. `peak_window` finds the largest ground acceleration of both components and returns a piece that starts about 2 s before the first of the two peaks and ends 3 s after the later one.

```powershell
python -m components.nonlinear_time_history.damped_outrigger "<case folder>" --event Kobe --orientation XY --level NONLINEAR_RC --peak-window
python -m components.ui.studio_damped_nltha "<folder with M0 to M6>" --event Kobe --event Landers --orientation XY --peak-window
python -m components.model.run_all_checks "<export>" --stages NLTHA_RC --orientation XY --peak-window
```

In both Studios and the main window choose `ground peak` under Seconds in the damped NLTHA form, or tick "Nonlinear building only around the ground peak" in Run all checks. `--start` with `--duration` picks any other piece.

| Rule | Why |
|---|---|
| Start at the smallest ground acceleration between 2.5 and 2 s before the first peak | A start on a large acceleration would jolt the building |
| End 3 s after the later peak | One swing of this building takes 2 to 2.6 s, so forces and drifts grow after the ground peak |
| Both components keep the same clock | The two directions act together as recorded |
| Samples that only one component has after the piece are left out | One Loma Prieta component is one sample longer. No sample is added |

## What the piece shows and what it leaves out

Linear one-mass oscillators at 2.5 % damping, 16 matched components, response in the piece divided by the response over the whole record, both starting at rest:

| Seconds after the later peak | T = 2.6 s, median (lowest) | 2.0 s | 0.6 s | 0.3 s |
|---|---|---|---|---|
| 0 | 0.33 (0.09) | 0.39 (0.09) | 0.51 (0.29) | 0.58 (0.31) |
| 2 | 0.58 (0.30) | 0.79 (0.47) | 0.95 (0.58) | 0.93 (0.45) |
| 3 | 0.68 (0.30) | 0.83 (0.52) | 0.98 (0.58) | 0.97 (0.45) |
| 5 | 0.71 (0.36) | 0.94 (0.52) | 0.99 (0.79) | 1.00 (0.68) |

Stopping at the peak itself would show about a third of the response of the first mode. The piece used here shows most of the response of the higher modes, which govern storey shear, and about two thirds of the first mode, which governs drift and column axial force.

A piece is a sizing trial. It begins from rest in the middle of the record and never reaches the end, so the run is saved as a truncated trial, has no residual drift and never counts as one of the full records that NBC 105:2025 §9.3 (printed pp. 45–48) asks for. Time zero in its results is `start_s` of the record.
