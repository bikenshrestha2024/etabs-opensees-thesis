# P36 damper demand in the completed windows

All **520 device histories** met both project demand screens. The force and travel peaks occurred during different earthquakes. The histories contain 1,282,460 accepted device states, including each initial state. Each layout uses the same coefficient of 5,200 kN/(m/s)^0.4 and exponent 0.4. M6 uses these settings at both levels.

| Layout | Storey | Intervals | Peak force with margins (kN) | Force ratio | Terminal travel with margins (mm) | Travel ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M2 | 13 | 7 | 2,684.40 | 0.895 | 48.89 | 0.391 |
| M4 | 13 | 7 | 2,473.76 | 0.825 | 43.15 | 0.345 |
| M6 | 13 | 6 | 2,269.71 | 0.757 | 41.25 | 0.330 |
| M6 | 25 | 6 | 2,423.25 | 0.808 | 38.00 | 0.304 |

M2 leg 710005 at storey 13 reached 2,101.70 kN during Kocaeli XY at 3.910 s. M2 leg 710013 at the same storey reached 29.9155 mm during Gorkha XY at 47.355 s. Apply 1.15 × 1.30^0.4 to the absolute force peak and 1.30 × absolute terminal travel + 10 mm to the separate travel peak. The numerical reference values of 3,000 kN and 125 mm come from the project damper study. The recorder measures terminal movement relative to the gravity state. Actual piston stroke remains unavailable.

## Coverage

Review 45 lists 48 completed P36 baseline intervals. Twenty contain dampers. Coverage.csv maps the 133 diagnostic slots to 20 reviewed, 37 pending damped intervals and 76 slots without devices. M6 lacks Kocaeli XY and all three damped layouts lack Kocaeli YX in this baseline. Results from earlier stiffness sensitivities and the revised L5 structure are excluded. The comparison uses truncated intervals, so it cannot establish full-record performance or an optimal coefficient.

The audit checks the installed inventory against the model, the exact set of removed brace hosts, remaining braces, both ends of the 3.0 m by 3.8 m legs and the paired apex geometry. It matches every device tag, host and timestamp to the accepted solver clock. A missing response, duplicated state, inconsistent summary or failed numerical assertion stops the audit before it writes tables. Force and terminal travel governing devices agree with Review 45.

## Work and sign

The independently integrated signed terminal work uses the trapezoidal integral of force against terminal travel. Its sum matches both energy histories at every accepted state to within 5.1 × 10⁻¹² kJ. The largest device difference between this integral and force times velocity integrated over time is 0.00804 kJ when rounded up. The solver's Maxwell residual uses the latter integral. Both residuals are retained in Devices.csv.gz.

For a gap-free Maxwell model the implied displacement change is the integral of sign(F) × (|F|/Cd)^(1/α) plus (F − F₀)/K, with K = 362,478.461 kN/m. The recorded force sign fits better than the reversed sign on every history. The largest discrepancy under the recorded sign is 0.000688 mm rounded up. The opposite sign gives at least 9.10 mm error. This internal agreement leaves the native force sign and independent axis confirmation open. Terminal work includes changes in stored spring energy. Total work summed across intervals is an audit checksum only.

## Replay

Use the original project tree with Python 3.12, NumPy and psutil. From the main repository, run `python -u -B -X utf8 ../outputs/Study46/Devices/audit46.py` to verify the original inputs and reproduce the six tables. Existing tables must match byte for byte. Run `python -u -B -X utf8 ../outputs/Study46/Devices/test_audit46.py` to check the exported tables and synthetic failure cases. The tests also work from a copy of this package. Both scripts use idle priority and a single numerical thread. Neither starts a solver.

Sources.csv lists SHA-256 digests and byte counts for 349 source files, including the Review 45 baseline, the case inputs, model, installation, histories, energy ledgers, recorder and sizing definitions. Paths are relative to the parent of the main checkout. Summary.csv and Levels.csv give layout and storey envelopes. Windows.csv retains case identities and component directions. Devices.csv.gz retains the time and signed concurrent force and travel for each peak.
