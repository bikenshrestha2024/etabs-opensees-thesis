# M6 local wall timing sensitivity

The read-only summary reconstructs the six rows in `Load_Path/Step_Trials/Wall_Sensitivity.csv` from the paired CSV and JSON traces under `Wall_12684_YX` and `Wall_324_XY`. It uses only the standard library and the adjacent [dynamic pier module](m6_pier_dynamic.py). From the checkout root in PowerShell, set `$study` to the staged One_Metre directory.

```powershell
$study = '../outputs/Export5_Full_Core_5s/SoilC_20261219_5s/One_Metre'
python -B tools/kobe_recovery/m6_wall_clock.py summarize "$study/M6_Edge_Kobe/Load_Path/Step_Trials"
python -B -m pytest -q -p no:cacheprovider tests/test_m6_wall_clock.py
```

Use `--out new.csv` on the summary command to create a new file. The reader checks the original target and trial settings, accepted increments, prescribed motion error, finite responses, peak free force, retry counts and matching model, motion and native version within each orientation. An incomplete cut cannot enter the aggregate.

## Recorded measurements

These are local OpenSees 3.8.0 wall-clock measurements. The two 10 ms settings vary both the NormDispIncr tolerance and the iteration limit. Elapsed seconds include local assembly, preload, transient replay and domain cleanup. Timings exclude reading the source histories and writing the traces.

| Joint | Orientation | Cut | Target (s) | Step (ms) | Tolerance | Limit | Seconds | Retries | Max free (kN) | Common points | Joint displacement difference (%) | Joint residual difference (kN) | Max support component difference (%) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 12684 | YX | Storey 1 west U | 3.445 | 10 | 1e-08 | 48 | 4.11 | 0 | 55.48 | 345 | 2e-06 | 6.1e-05 | 0.00011 |
| 12684 | YX | Storey 1 west U | 3.445 | 10 | 1e-07 | 24 | 3.705 | 0 | 55.48 | 345 | 0.0 | 0.0 | 0.0 |
| 12684 | YX | Storey 1 west U | 3.445 | 5 | 1e-07 | 24 | 7.407 | 3 | 56.77 | 345 | 0.167593 | 5.822385 | 0.31377 |
| 324 | XY | Storey 3 central H | 3.191875 | 10 | 1e-08 | 48 | 7.924 | 8 | 92.05 | 321 | 0.00821 | 0.000168 | 0.03343 |
| 324 | XY | Storey 3 central H | 3.191875 | 10 | 1e-07 | 24 | 6.007 | 5 | 92.05 | 321 | 0.0 | 0.0 | 0.0 |
| 324 | XY | Storey 3 central H | 3.191875 | 5 | 1e-07 | 24 | 10.347 | 6 | 118.05 | 321 | 0.07629 | 0.120086 | 0.26771 |

The comparison uses the 10 ms, 1e-7, 24 iteration trace in each cut. At common accepted times rounded to a nanosecond, each difference is the maximum absolute pointwise difference. Percentages divide by the displayed row's own absolute peak on those same times. The support column takes the largest percentage across the three summed lower-cut reaction components. The joint channels are Y at 12684 and X at 324. Max free covers every recorded free translational component and accepted step, including subdivisions. The YX source is the original assembly. XY uses SharedPair.

## Optional isolated replay

Only run these commands in the corresponding staged native environment, with NumPy, psutil, OpenSeesPy and the original builders, gravity ledger and case receipts. Each process needs a fresh axis folder under the output path. Replays preserve the staged inputs and use a single thread. Choose an output directory outside the original evidence.

```powershell
python -B tools/kobe_recovery/m6_wall_clock.py replay YX --study "$study" --out local_wall_trials
python -B tools/kobe_recovery/m6_wall_clock.py replay XY --study "$study" --out local_wall_trials
python -B tools/kobe_recovery/m6_wall_clock.py summarize local_wall_trials
```

The [local cut assumptions](m6_pier_dynamic.py.md) apply. The prescribed Path retains all accepted storey motion knots and interpolates between them. The solver targets the requested regular grid plus the exact fractional endpoint. Both cuts use a fixed lower boundary, tributary axial proxy, wall mass, original sections and Rayleigh coefficients. Adjacent frames, slabs, dampers and common base acceleration are absent. A 100,000 kN gross free force stops the diagnostic. Recorded residuals up to 118.05 kN remain unresolved. These measurements cannot establish whole-building speed, accuracy, force equilibrium or engineering acceptance.
