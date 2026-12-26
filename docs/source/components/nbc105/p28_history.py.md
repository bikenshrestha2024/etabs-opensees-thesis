# Nonlinear evidence for the 28 mm wall and ribbed braces

[Reader](../../../../components/nbc105/p28_history.py) · [Tests](../../../../tests/test_p28_history.py) · [Run checks](../nonlinear_time_history/record_demands.py.md) · [Source models](../ui/r90_plated_ifc.py.md)

Run `python -m components.nbc105.p28_history "../outputs/Common480_SHS350x16_R90x14_P28"` with the project interpreter. The standalone reader writes six CSVs in `REPORTS/ALL_LAYOUTS/P28_history`. The whole-building report includes its own dated snapshot under `History`. It starts no analyses. Refresh after other trials finish.

| File | Meaning |
|---|---|
| Coverage | Model and configuration hashes and counts of distinct attempts by outcome. All seven rows remain unverified for release. |
| Runs | Requested and achieved seconds, state, orientation, recorder count, solver and material assumptions, input and result hashes. Missing completion means unfinished or interrupted. |
| Peaks | Largest use and number of exceedances per check in each completed attempt. A row can be a finite element, section or member. |
| Flags | Every row with unrounded demand / limit above one. The side column identifies comparisons excluded from the project's governing checks. |
| Plate_sensitivity | Plate-only strength at 25, 28, 30 and 32 mm with the 28 mm response held fixed. |
| Rib_sensitivity | Deformation checks on five rib sizes, each applied to the same measured axial movements of each original brace. |

## Evidence gates

The reader checks the saved layout and configuration, physical support count, solver summaries, motion A/B file hashes in the specified orientation, reinforcement and boundary hashes, monotonic finite completion gate and accepted step count. It recalculates member rows from the finished run and its own reinforcement. It leaves the original files, older report caches, active runs and solver settings unchanged. Unreadable or mismatched evidence goes to REJECTED.

WINDOW identifies a solver-completed piece of a record. FULL needs a completed status and coverage of the entire original duration starting at zero. Every repeated trial has a separate row. No windows, failed steps or duplicate attempts are averaged. This inventory provides no NBC 105:2025 §9.3.3 suite acceptance. A full evaluation must verify the model, motion selection, matching, both orientations, P–Δ, time step, residual response, energy checks, component limits and coverage before aggregating comparable records member by member.

## Reading the first completed M1 snapshot

The Kocaeli XY ULS window starts at 2.125 s and lasts 3.5 s of 29.99 s. It contains 701 accepted states. Its 24,885 demand rows include five exceedances outside the side comparisons. The pier X6 at storey 2 between X = 10 and 14 m reaches 1.020921 by the project's plated-wall screen. Brace shortening exceeds the adopted life-safety screen on storey 13 at members 929, 1229, 1232 and 1239. The largest occurs at 1239. M1 has no FVD. This observation cannot establish device adequacy for M2, M4 or M6.

### Wall sensitivity

The project compares observed shear stress over the 600 mm wall width with 0.90 × 0.60 × 345 × plate thickness / 600 / 1.30 in MPa. The first factors come from [AISC 341-22 §H6.5b Eq. H6-1, p. 9.1-126](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180). The additional 1.30 is the adopted nonlinear demand factor under [the project wall shear rule](../nonlinear_time_history/aci_wall_shear.py.md). The hybrid screen requires independent review. It credits only the plate. Edge restraint, connector and boundary design remain prerequisites to using that resistance.

The one-window maximum pier stress is 6.827604 MPa. Its use is 1.143431 at 25 mm, 1.020921 at 28 mm, 0.952859 at 30 mm and 0.893306 at 32 mm. A thickness change affects mass, stiffness, redistribution and transfer into the steel boundaries. Those effects require new analyses.

### Brace sensitivity

[ANSI/AISC 342-22 Table C3.4, pp. 38–39](https://www.aisc.org/globalassets/aisc/publications/standards/a342-22w.pdf#page=70) supplies the rectangular HSS plastic deformation comparison for evaluation of existing steel buildings. Use in this new composite building is supplementary. Note f considers the most restrictive section element. The [project brace implementation](../nonlinear_time_history/buckling_braces.py.md) approximates the rib as a free outstand and assumes it restrains the tube flat. This custom geometry requires validation. Connector adequacy and the connection robustness adjustment under §C7 remain open. A second sensitivity removes local flat restraint while retaining the gross inertia. That assumption isolates one change and provides no proof of post-buckling behaviour.

For the 34.9527 mm measured shortening at 1239 the full end motion is assigned to the 3.5674 m clear segment. The 90 × 14 and 70 × 18 ribs each add 5,040 mm² over four faces. Their different inertias and width-to-thickness ratios change the deformation limits.

| Rib projection × thickness, mm | Shortening use at clear length | Brace flags | Full 4.8415 m length sensitivity | Clear length without local restraint credit |
|---|---:|---:|---:|---:|
| 90 × 14 | 1.8717 | 4 | 0.9900 | 2.5364 |
| 70 × 18 | 1.1811 | 2 | 0.6256 | 2.5120 |

The pin-to-pin comparison illustrates the importance of length definition. The 70 × 18 row is a capacity replay using the 90 × 14 building response. A separately analysed 70 × 18 model needs its own identity, actual measured movements and connection checks. This reader excludes foreign model hashes.
