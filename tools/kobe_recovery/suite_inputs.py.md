# Registered Soil C motion inputs

[`suite_inputs.py`](suite_inputs.py) reads the two recorded horizontal components for each event.
It does not open a solver, modify waveforms or write results. Source verification alone gives no
approval for a full nonlinear analysis, a building model or a code compliance claim.

## Run from the repository root

```powershell
python -m tools.kobe_recovery.suite_inputs Input_Records_V141
python -m pytest -q tests/test_suite_inputs.py
```

Replace the argument with the local source directory. Supply either the tracked layout with an
event folder containing `X.txt` and `Y.txt`, or a flat folder with the [registered
filenames](../../docs/ground_motions/seismomatch_20261104/matched_component_register.csv).
Use a single layout. Symlinks that redirect a file or event directory are rejected. The command
prints a JSON array with sixteen applied orientations, hashes, counts, clocks and units.
Line-ending changes affect the SHA-256 check. Preserve the registered bytes.

```python
from tools.kobe_recovery.suite_inputs import load_pair, load_suite

suite = load_suite("Input_Records_V141")
motion = suite["Kobe", "YX"]
print(motion.dt_s, motion.end_times_s, motion.x_sha256)
single = load_pair("Input_Records_V141", "Loma Prieta", "XY")
print(len(single.x_m_s2), len(single.y_m_s2))
```

`load_suite` verifies all 16 components before returning anything. `load_pair` verifies only
the selected A/B pair against the same full register. The [register reader](../../components/nonlinear_time_history/soil_c_nltha_suite.py)
requires unique file names and digests. The [waveform reader](../verify_matched_waveforms.py)
checks the original file bytes, matched header, g units, finite samples, uniform time from zero,
time step, endpoint and PGA. A missing or inconsistent record raises an exception.

## Applied axes and clocks

XY applies A to global X and B to global Y. YX swaps those assignments without reversing signs.
`x_sha256` and `y_sha256` follow the applied axes and identify the original files.
`x_m_s2` and `y_m_s2` are immutable tuples in m/s² after multiplying signed Acc(g) by 9.81 once.
Use a unit factor of 1.0 with those arrays. Never apply the g conversion twice.
Sample index zero is time zero. `dt_s` is the source spacing, independent of the solver step.

| Event | dt (s) | Samples A / B | End A / B (s) |
| --- | ---: | ---: | ---: |
| Gorkha | 0.005 | 64589 / 64589 | 322.940 / 322.940 |
| Landers | 0.005 | 9624 / 9624 | 48.115 / 48.115 |
| Northridge | 0.020 | 1999 / 1999 | 39.960 / 39.960 |
| Kobe | 0.010 | 4095 / 4095 | 40.940 / 40.940 |
| Kocaeli | 0.005 | 5999 / 5999 | 29.990 / 29.990 |
| Chi-Chi | 0.005 | 17999 / 17999 | 89.990 / 89.990 |
| Hector Mine | 0.010 | 4530 / 4530 | 45.290 / 45.290 |
| Loma Prieta | 0.005 | 7996 / 7997 | 39.975 / 39.980 |

`end_times_s` lists both last sample times in applied X/Y order. `duration_s` is the smaller
of those times. The arrays retain every sample, including the extra Loma Prieta B sample.
Callers must specify their own diagnostic window and disclose any endpoint handling. Ordinary
`zip` silently discards the last B sample. Gorkha's long matched record requires separate
processing provenance review. The original matching session factors remain unverified.
See the [Soil C runbook](../../docs/programs/35_SOIL_C_PRIMARY_NLTHA_RUNBOOK.md) and
[ground motion review](../../docs/ground_motions/seismomatch_20261104/RUNBOOK.md).
