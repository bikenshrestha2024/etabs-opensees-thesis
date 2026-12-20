# M6 direct time-step comparison

This standard-library tool reads two nonlinear OpenSees histories. It performs no integration. Use Python 3.11 or later from the checkout root and substitute the prepared path for `One_Metre`.

```text
python -B -m tools.kobe_recovery.m6_step_compare --reference One_Metre/M6_Edge_Kobe/Load_Path/SharedPair/XY --trial One_Metre/M6_Edge_Kobe/Load_Path/Step_Trials/Direct/XY --end 2.80 --out comparison.json
```

Omit `--out` to print JSON. A named output must be new. Replace `--trial` and its path with `--self-check` to exercise the reference against itself. A zero self-difference checks reader consistency only.

## Identity and clock

Both records must be M6 Kobe XY with shared headers, frozen gravity and the original confined wall formulation. The tool compares the model, excitation, coupling input digest, slab audit, grid, supports, wall panels and device assignments. A peak-fit wall control is excluded. The reference uses the historical 1e−8 displacement tolerance and 48-iteration ceiling. The trial must declare `step_trial` in `Progress.json`, including `dt_s`, `tolerance` and `max_iterations`. Each positive accepted increment is checked against its recorded settings.

Choose an endpoint on the 0.01 s input grid that both histories have committed. The reader streams from zero through that endpoint and ignores later data. It verifies each run's accepted clocks and recorder inventories, including smaller steps, before matching the 10 ms samples. It checks the actual ground acceleration at each matched time. It never interpolates a missing point. If live files have not yet flushed a requested state, rerun the comparison after they catch up. The selected interval may be a short prefix of a failed or unfinished run.

## Reading the report

* `aligned` gives separate absolute peaks, signed values, times and locations. `peak_change_pct` is the change in magnitude divided by the reference peak. `peak_time_shift_s` is the trial peak time minus the reference peak time. Peaks can occur at different locations.
* `difference` finds the largest absolute signed difference, trial minus reference, at the **same** time and location. `max_difference_pct_of_reference_peak` normalizes that difference by the reference peak magnitude across the channel. Percentages with a zero denominator are null.
* Drift locations are storeys 1–25, with dimensionless centre drifts from the accepted `STORY_CENTRE` gauges. Roof movement is in metres. Wall 405 includes all six signed bottom-cut resultants and seven vertical strain gauges. Damper locations are native element tags. For each of the 40 links, piston travel in mm is 1,000 times the recorded relative displacement in m minus the series spring extension in m. The latter is signed force in kN divided by that group's stiffness in kN/m. The calculation requires a zero baseline and uses the same recorded sign convention in both runs. It excludes design travel allowances.
* `reference` and `trial` include all accepted substeps in the residual maxima, minimum step, accepted iteration count, end energy terms and peak energy error divided by peak input magnitude. Force and moment residuals have separate units. Iteration totals exclude rejected attempts. Retry counters end at the selected committed state.

These comparisons provide numerical sensitivity evidence only. Changes in timing, load path and device demand require separate review. No result certifies accuracy, stability, a completed full record or engineering acceptance.

Run the focused tests with `python -B -m pytest -q -p no:cacheprovider tests/test_m6_step_compare.py`.
