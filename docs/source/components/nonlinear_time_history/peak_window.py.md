# Short trials around the largest demands

[Source](../../../../components/nonlinear_time_history/peak_window.py) · [Run](damped_outrigger.py.md) · [Solver](building_exploratory.py.md) · [Run form](../ui/studio_damped_nltha.py.md) · [Run all checks](../model/run_all_checks.py.md) · [Tests](../../tests/test_peak_window.py.md)

A sizing trial does not need the whole record. The eight registered pairs have intervals of their own for each order of the two components. They come from the [member study](member_windows_report.py.md), which follows every beam, column, wall, coupling beam, brace and damper of M0 to M6 through the full records. See the [tables and figures](../../../../REPORTS/STUDIES/Peak_Times_8_Earthquakes/Peak_Times_and_Intervals.docx).

| Pair | Ground peaks of A and B (s) | XY, seconds of the record | YX, seconds of the record |
|---|---|---|---|
| Gorkha | 45.19 and 46.62 | 41.785 to 49.285 | 42.38 to 48.38 |
| Landers | 10.13 and 10.20 | 7.025 to 12.025 | 8.44 to 13.94 |
| Northridge | 4.08 and 3.94 | 2.52 to 8.52 | 2.52 to 9.02 |
| Kobe | 4.68 and 3.72 | 1.28 to 8.78 and 26.53 to 39.03 | 2.86 to 9.86 |
| Kocaeli | 3.71 and 3.40 | 2.125 to 9.625 | 2.125 to 7.625 |
| Chi-Chi | 35.18 and 35.23 | 34.875 to 38.875 | 34.875 to 38.875 |
| Hector Mine | 5.98 and 8.05 | 5.43 to 8.43 and 11.18 to 17.18 | 5.43 to 15.43 and 27.87 to 32.87 |
| Loma Prieta | 6.43 and 4.71 | 4.355 to 9.855 | 4.355 to 11.855 |

One layout needs 64.5 s for XY and 57 s for YX. Two intervals are two runs, `--peak-part 1` and `--peak-part 2`. **These intervals are the standard quick check of the project** (user decision, 27 December 2026).

`RUN_ORDER` starts with the piece that shows most. The first six pieces have 38 s of shaking for one layout and show at least 93% of the largest demand of every member type over all records, by the study. The queue follows this order for all layouts.

The intervals were also tried on a building with 650 × 1,050 mm beams that are wider only at levels 12, 13 and 25 (`Selective650_4000`). It had no part in the choice. There they show 99% of the full records on average and at least 73%, in the storey drift Y of M0 with Gorkha YX.

The pairs are known by the time and size of both ground peaks. Any other pair, also one that was scaled again, gets the general rule: `peak_window` finds the largest ground acceleration of both components and returns a piece that starts about 2 s before the first of the two peaks and ends 3 s after the later one.

```powershell
python -m components.nonlinear_time_history.damped_outrigger "<case folder>" --event Kobe --orientation XY --level NONLINEAR_RC --peak-window --peak-part 1
python -m components.ui.studio_damped_nltha "<folder with M0 to M6>" --event Kobe --event Landers --orientation XY --orientation YX --peak-window
python -m components.model.run_all_checks "<export>" --stages NLTHA_RC --orientation XY --peak-window
```

Without `--peak-part` all intervals of the pair run one after the other. In both Studios and the main window press **Quick check M0–M6** in the damped NLTHA form, or tick the box for the largest member demands in Run all checks. The queue then makes one run for each interval. `--start` with `--duration` picks any other piece.

| General rule | Why |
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

Stopping at the peak itself would show about a third of the response of the first mode. The general rule shows most of the response of the higher modes, which govern storey shear, and about two thirds of the first mode, which governs drift and column axial force.

A piece is a sizing trial. It begins from rest in the middle of the record and never reaches the end, so the run is saved as a truncated trial, has no residual drift and never counts as one of the full records that NBC 105:2025 §9.3 (printed pp. 45–48) asks for. Time zero in its results is `start_s` of the record.

The M0–M6 quick queue uses the exact 19 published intervals in rank order. Both components are verified in A/B order against Intervals.json before assigning XY or YX. The CLI for the Studio queue defaults to all eight events in quick mode. A changed record, missing part or a different time window requires a new review. A startup diagnostic cannot complete a quick interval.
