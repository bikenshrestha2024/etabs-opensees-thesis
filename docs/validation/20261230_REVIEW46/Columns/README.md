# M5 L5R40 Kocaeli XY column comparison

This diagnostic covers the 2.125–9.625 s window. It compares the nonlinear force histories to the project's factored M45/Fe550 section strengths. It does not establish a deformation failure, an all-step interaction envelope, or acceptance of either section schedule.

## Evidence

- The axial history covers 3,161 accepted states for each of 450 columns. Compression is positive after converting the sampled tension-positive N channel. The two end moments are local signed values. Each sampled axial force matches the concurrent full history, and the terminal N, My and Mz values match the independent end export after accounting for opposite end conventions.
- Sampled moments cover 376 clocks per end. This leaves 2,785 clocks without simultaneous PMM tuples. At 479 of 900 ends in My and 470 in Mz the native absolute peak exceeds the sampled absolute peak by more than 0.1% plus 0.0001 kNm. Independent peaks are never used as a combined state.
- The baseline flags 67 of 338,400 sampled end states, on seven columns. The governing sample occurs at 4.225 s on storey 1, column 985, end I. Its compression is 48,397.23 kN and its local moments are 5,193.03 and 6,527.96 kNm. PMM is 1.281433. The separate maximum compression comparison to 0.4 fck Ag flags 78 columns and peaks at 1.606083.
- A **fixed-force sensitivity** changes all 216 columns on storeys 1–12 to 1,700 mm square and retains the 234 original upper columns. The largest sampled PMM on widened columns is 0.695716 at storey 2, column 984 I. The overall maximum shifts to 0.940671 on unchanged storey 14, column 148 I. The compression comparison peaks at 0.939197. A new model would redistribute forces and change stiffness and mass. These figures cannot predict its response.

## Method

The native schedule supplies actual bar locations to the project interaction curve for both local axes. The script requires symmetric cages and uses rc_section_design.interaction and column_use, which implement the project IS 456 strain compatibility, biaxial law and minimum eccentricity rules. The height parameter uses 3,800 mm for storeys 13 and 25 and 4,000 mm elsewhere. PMM is the maximum of the power-norm biaxial utilization and the project's applicable minimum-eccentricity and near-axial terms. Tension is retained. Outside-curve samples and nonfinite capacities are counted separately from finite exceedances. Neither schedule had an out-of-curve axial value. The separate 0.4 fck Ag comparison is a compression reference, independent of PMM.

For the enlarged section, unchanged steel falls below the project 1% minimum in 154 columns. Widening therefore assumes 32 Ø36 perimeter bars in place of the 50 lighter 20-bar and 104 lighter 28-bar cages. It redistributes the 48 Ø36 and mixed 44 Ø40 plus 12 Ø36 cages with their original counts. The symmetric perimeter has a minimum bar exterior edge distance of 56 mm. All longitudinal steel fractions are within the project 1–4% range. This is a numerical section comparison only. It does not revise confinement, shear, or other members.

## Replay

From the repository root run the following with the completed trial in its original location. The script only creates absent outputs next to itself and checks existing ones byte for byte.

```powershell
& D:/condaenvs/etabs_env312/python.exe -u -B -X utf8 ../outputs/Study46/Columns/pmm46.py
& D:/condaenvs/etabs_env312/python.exe -u -B -X utf8 ../outputs/Study46/Columns/test_pmm46.py
```

Summary.csv compares the two scopes. Cages.csv records longitudinal bar changes and axial domains. Flags.csv contains the 67 simultaneous flagged states. Ends.csv.gz retains the governing tuple, counts and peak-gap markers for each end of each variant. Sources.csv gives the file sizes and SHA-256 digests needed to reproduce this snapshot.

