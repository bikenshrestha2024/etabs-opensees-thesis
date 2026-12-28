# Loma Prieta · M0–M6 · P36 quick checks

**The dampers worked, and some X responses increased.** M6 replaces 40 of M5's 112 brace legs. The first modal period lengthens from 2.1466 s to 2.2783 s. This comparison includes both the stiffness change and the devices. It cannot isolate the damping effect. Across all three matched pairs, XY X drift rose by 6.5–7.0% while Y drift fell in both orientations. X roof motion rose in all six comparisons.

## M6 change from M5

The table gives signed percent changes in absolute peaks. Positive means a larger response.

| Input | Axis | Edge drift | Centre roof | Support shear |
|---|---|---:|---:|---:|
| XY | X | +6.51% | +4.20% | −1.93% |
| XY | Y | −3.32% | −3.71% | −12.95% |
| YX | X | −0.26% | +6.43% | −1.51% |
| YX | Y | −3.90% | −2.27% | −5.35% |

XY covers 4.355–9.855 s and YX covers 4.355–11.855 s of the record. At the common end time, the YX Y shear change is −6.30%. Neither window includes the prior ground-motion history. These 14 intervals cannot establish final sizes or full-record performance. They predate the thicker plate candidate. Prior plate recorder limitations remain relevant to stress checks. This audit uses separate response histories.

## What explains the patterns

* Roof translation accumulates over the height. Edge drift measures the difference at adjacent floors, including rotation. M6 YX reaches 400.43 mm centre roof X motion, while the largest centre X differences across levels 13 and 25 are only 12.06 and 8.39 mm. Different peak times also matter. M6 XY peak Y base shear, roof motion and level 17 edge drift occur at 7.695, 9.740 and 9.760 s respectively.
* All 160 device-window combinations show positive net work. M6 transfers 2,688.92 kJ in XY and 2,444.71 kJ in YX, equal to 6.31% and 7.84% of signed input energy at the respective end times. Inverting the assumed viscous law gives estimated dissipative shares of 6.27% and 7.74%. The series spring retains energy. Terminal travel includes that spring, so device qualification needs separate piston data.
* Each pair shares an apex and has opposite horizontal projections, with 3 m run and 3.8 m rise. Projected signed forces match recorded damper cuts within 0.000005 kN. Opposing frame and wall forces can exceed the net cut. Ratios of independent maxima are not load shares.

## Verification and files

The script compares 38,822 saved states and 442,900 device observations. It checks source acceleration, orientation and timestamps, model hashes, diaphragm rotation at ±18 m and ±9 m, storey increments, roof histories and reactions. Peak support shear is based on the negative change in summed horizontal reaction of 32 physical supports. The largest mismatch is below 0.000015 kN. For the first-storey cut, including mesh reactions and subtracting the change in base mass times acceleration reduces a 959.38 kN discrepancy to below 0.000005 kN. Walls contribute 72.23–79.95% at the signed cut peaks. This is descriptive and does not verify independent frame capacity. The recorder energy residual peaks below 0.008% of the maximum absolute input energy.

* `Loma_response`, `Loma_FVD_changes` and `Loma_floor_profiles` give absolute peaks, changes and synchronous floor snapshots. `common_5.5s` truncates the saved histories for comparison.
* `Loma_load_path`, `Loma_outrigger_shear`, `Loma_FVD_by_axis` and `Loma_FVD_pairs` give equilibrium and device projections. Peak components can occur at different times.
* `Loma_devices` and `Loma_energy` report trapezoidal force–travel work and diagnostics. Internal quantities and vertical gaps are inferred. `Loma_manifest` identifies source hashes.

Run `python verify_loma.py <Depth650_4000/Cases> <separate-output-folder>` with Python 3.11+ and NumPy, using the original completed job logs, restored CSV files and matching model and ground records. An optional third argument relocates source accelerograms. The script reads queues 20261227_182601 and 20261227_215741 only. Times in the tables refer to the original record.
