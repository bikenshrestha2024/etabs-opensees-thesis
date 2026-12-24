# Fixed openings and shear demand, 24 December 2026

**The fixed-opening sensitivity still exceeds the IS shear ceiling.** Keep the [original seven layouts](../20261224_FIXED_CORE/README.md) as a separate reference. The matched trial moves 10 of 452 tension pier checks and 16 of 444 coupling beam checks below the respective ceiling. No previously compliant shear screen became an exceedance. A result below the gross-depth beam screen still needs a check with actual reinforcement depth.

| Layout | Piers over before | After | Max pier use | Beams over before | After | Max beam use |
|---|---:|---:|---:|---:|---:|---:|
| M0 | 62 | 60 | 1.561 | 64 | 60 | 2.094 |
| M1 | 54 | 54 | 1.644 | 60 | 56 | 2.215 |
| M2 | 62 | 60 | 1.562 | 64 | 60 | 2.096 |
| M3 | 64 | 60 | 1.663 | 64 | 64 | 2.239 |
| M4 | 66 | 64 | 1.579 | 60 | 56 | 2.121 |
| M5 | 72 | 72 | 1.729 | 72 | 72 | 2.324 |
| M6 | 72 | 72 | 1.588 | 60 | 60 | 2.135 |

Counts represent member checks across seven alternative layouts. Each has 225 wall pier storey checks and 100 coupling beams. [ShearChanges](ShearChanges.csv) identifies the paired actions and governing cases. [Core](Core.csv) gives face, elevation, independent axial minimum, check limit and required shear reduction for each member.

The maximum factored gravity shear at any cut reached 38.82% of the envelope limit for piers and 23.34% for beams. The X-direction MRSM earthquake combinations governed shear for all 428 beams over the screen. For the two M5 members below the gravity-only maxima were 274.3 and 294.5 kN respectively. The peaks can occur at different cuts. Subtraction would not isolate earthquake demand.

## What controlled the result

For M45, IS 456:2000 Table 20 gives a maximum of 4 MPa for M40 and above. IS 16700:2023 §8.5.8, printed p. 13, limits the nominal shear stress to half that value in coupling beams and in walls experiencing axial tension in any load combination. This supplementary project check remains active alongside [NBC 105:2025 Annex A §§5.1–5.6, printed pp. 76–79](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=99). No pier exceeded the NBC rectangular shear ceiling of 4.159 MPa, using 0.8L. This checks only that ceiling.

- **M5 pier X12_Z7.6-9.9_X6-8.** The bottom cut reached 2,765.7 kN in the X positive earthquake combination with positive eccentricity. The Y positive stability combination with negative eccentricity governed axial tension at 4,343.8 kN. These cases need not be simultaneous. At 500 mm thickness and 1,600 mm effective length the reduced ceiling gives 1,600 kN. Required drop at fixed dimensions is 42.15%. Across the seven layouts Y stability determined minimum axial force in 376 of the 442 remaining pier failures. X stability governed the other 66.
- **M5 header X12_Z9.9_gap8-10.** The right face reached 3,485.9 kN against at most 1,500 kN at 500 mm width and 1,500 mm gross depth. At least 56.97% redistribution would be needed at this demand. Even gross depth would need 1,162 mm of width, exceeding the 500 mm seat. This is a lower bound on the width at this shear.
- 300 of the 442 pier exceedances also conflict with L/t ≥ 4 if thickness alone is increased at the same force. Diagonal steel and anchorage checks remain necessary under NBC §5.5. Increasing reinforcement cannot raise the imposed nominal stress ceiling. The next structural study needs an independently specified load path, e.g. a separately identified perimeter system. Recheck system classification, force reduction, ductility, collectors, foundation reactions, capacity and detailing before accepting any such change.

## Reproduction and limitations

Use the [trial commands](../../source/components/model/core_trial.py.md) and [shared Studio controls](../../source/components/ui/opensees_studio_run_all.py.md). All physical model data matched after separating the configuration hash. The new input changes the scalar shell modulus of the node-identified coupling beam objects only. [NBC §3.4 Table 3-1, printed p. 19](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=39) gives flexural factors. The ULS proxy changes from 0.50 to 0.35. Both SLS factors are 0.70. A shell modulus change also affects membrane and shear behavior. This is a sensitivity requiring calibration. No credit for viscous damping was taken. M2, M4 and M6 omit the stiffness of 20, 20 and 40 replaced braces respectively.

[Gravity](Gravity.csv) uses 1D + 1L on 32 physical supports. The largest absolute summed vertical residual is below 0.000001 kN. This does not demonstrate joint-by-joint agreement with ETABS. [Initial](Initial.csv) contains the controlling results of 56 separate IS 16700:2023 §7.2(d), p. 7, checks using 1.2D + 0.5L ± 1.5E and both 5% eccentricities with the NBC ULS earthquake basis. Maximum amplification was 1.02582. [Direct](Direct.csv) and [Storeys](Storeys.csv) show both axes and states. ULS ESM is a diagnostic base shear reference for this 95 m building. The 17 section combinations comprise factored gravity and 16 MRSM envelopes. Modal peaks are nonconcurrent. Wind and an independent Indian spectrum are absent.

[Combinations](Combinations.csv) covers 343 solved entries and 49 inapplicable entries across seven models, based on the project declarations on snow, static liquids, earth pressure and vertical motion triggers. Lowest reported modal mass participation was 93.44%. M2 Y controlled peak drift for both methods. SLS reached 0.2840% ESM and 0.1605% MRSM. ULS reached 1.9015% ESM and 0.8623% MRSM. The 700 storey rows reproduce all 28 pairs of peaks. All SLS drifts, first periods and base shears matched the reference exactly at reported precision. The local file audit found 2,415 nonempty recorder files and 40 nonempty design tables. The trial brace, column and joint tables raised no flags. Diagonal detailing was triggered on 620 beams. Eighty beams exceeded a separate supplemental wall-stress screen.

[Progress](Progress.csv) separates numerical completion from strength checks. Restarting M0 on the independent queue left one stopped startup log before the completed run. The local companion pages link the detailed recorder files and model-bound Studio pairs. Native Studio Run uses the application's own model. Use the linked OpenSeesPy controls for the trial. No new time histories, physical design approval or claim of full code compliance.
