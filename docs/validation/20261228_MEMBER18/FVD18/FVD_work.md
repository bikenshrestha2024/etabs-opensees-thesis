# Loma Prieta damper work and motion

These results describe Depth650 with the 36 mm plate and the saved beam axial setting of 0.00001. They cover only XY at 4.355–9.855 s and YX at 4.355–11.855 s. Each time is relative to the original record. Compare layouts within one orientation. The two durations differ.

## What the dampers did

All 160 recorded damper histories had positive net terminal work, from 30.29 to 172.46 kJ per device. This counts the same 80 installed devices across both orientations. In M6, the implied dashpot dissipated 2,670.18 kJ in XY and 2,414.70 kJ in YX, or 6.27% and 7.74% of the corresponding input. The cap truss at floor 25 contributed 44.05% and 43.66% of all M6 terminal work. It carried the highest peak force in both orientations. Floor 13 had the largest travel.

| M6 orientation | Floor and axis | Terminal work (kJ) | Horizontal part (kJ) | Inferred vertical part (kJ) | Peak force (kN) | Peak travel (mm) |
|---|---|---:|---:|---:|---:|---:|
| XY | 13 X | 493.16 | 271.41 | 221.75 | 1,666 | 19.61 |
| XY | 13 Y | 1,011.39 | 1,123.10 | −111.71 | 1,777 | 24.04 |
| XY | 25 X | 353.31 | 162.49 | 190.82 | 1,655 | 17.74 |
| XY | 25 Y | 831.07 | 973.30 | −142.24 | 1,897 | 20.94 |
| YX | 13 X | 542.59 | 293.29 | 249.30 | 1,560 | 11.99 |
| YX | 13 Y | 834.79 | 862.21 | −27.43 | 1,611 | 18.30 |
| YX | 25 X | 337.53 | 135.39 | 202.13 | 1,553 | 9.96 |
| YX | 25 Y | 729.81 | 831.23 | −101.42 | 1,741 | 16.09 |

Each X group has eight legs. Each Y group has twelve. Work and peak demand answer different questions. Peak force and travel can occur on different devices and at different instants. The M6 XY force maximum was on device 710030 at 7.240 s, while peak travel occurred on 710013 at 9.7825 s.

Vertical motion added to net work in X and opposed some of it in Y. At floor 25 in YX, the projected horizontal and inferred vertical peaks in X were 5.21 and 7.47 mm, respectively. Adding separate peak magnitudes would overstate actual travel. Opposing motion of each pair accounted for 99.30% and 99.35% of M6 net work. This mode includes differential vertical movement of the two feet. Common motion alone cannot measure vertical participation.

## Mechanical interpretation

The recorded installation replaces 20 CHS legs in M2 and M4 and 40 in M6. I matched the device endpoints with those of the braced references M1, M3 and M5. The remaining CHS pairs plus the FVD pairs reproduce the reference endpoint set. The active inverted-V legs span 3 m horizontally and 3.8 m vertically, which gives 4.84149 m. Some input frames still carry 7.102 m placeholder chords. The active device installation and recorded brace lists govern this comparison.

Each straight CHS 406.4 × 20 reference leg gives a gross horizontal projection of 404,336 kN/m under pure horizontal translation, using EA/L × (3/L)², E = 210 GPa and A = 0.02427823 m². At each replaced floor that sums to 3.235 million kN/m in X and 4.852 million kN/m in Y. This estimate excludes support flexibility, imperfections, buckling and interaction. The Maxwell spring alone projects to 139,177 kN/m per leg. Its dashpot acts in series, so this value cannot serve as the device's sustained static stiffness. The first eigenvalue index (2π/T₁)² decreased by 10.07%, 8.49% and 11.22% for M2, M4 and M6 against the braced controls. Mass and modal identity can differ. A paired model with identical framing and mass is needed to isolate the effect of damping.

## Evidence and calculation

- `FVD_windows.csv` lists all 14 source windows, model and history hashes, actual brace and device counts, and period comparisons. A blank indicates no applicable device comparison.
- `FVD_levels.csv` groups 16 combinations by orientation, layout, floor and axis. `FVD_legs.csv` provides the 160 tag, bay, foot, apex and source frame records. Source demands come from the saved Device_Accepted_Step_History.csv and Building_Nonlinear_history.csv. The input energy and periods are from the matched LP17 Loma_energy.csv.
- The script checks synchronized steps, geometry, the rigid diaphragm node lists and LP17 hashes. It computes horizontal displacement at each endpoint from master translations and rotation about the master. It subtracts projected horizontal travel from recorded axial travel to infer projected relative vertical movement. Direct independent vertical histories were unavailable.
- Signed terminal work is the trapezoidal sum of force times axial displacement increment over the accepted steps. Translation, rotation and inferred vertical work sum to that total. As a second partition, integrate the sum of pair forces against mean travel and the force difference against half the travel difference. The partitions describe the same work. Do not sum them together.
- For the [OpenSees ViscousDamper material](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html), the series model gives implied velocity sign(F) × (|F|/Cd)^(1/α). With Cd = 5,200 kN/(m/s)^α and α = 0.4, integrate force times that velocity over time. Subtract the spring energy change Δ(F²)/(2K), where K = 362,478.46 kN/m, and implied dashpot work from terminal work. The absolute residual is below 0.00524 kJ for each leg.
- The recorder in components/nonlinear_time_history/device_recording.py uses the original chord and gravity baseline. The recorded force sign is marked UNVERIFIED and the histories are DEMAND_ONLY. Work closure checks consistency. These values do not qualify a damper or confirm member safety. Earlier plate recorder omissions limit plate checks separately.

Run `python fvd_work.py PATH_TO_Depth650_4000/Cases PATH_TO_LP17 NEW_OUTPUT_DIRECTORY` with Python 3.12 and NumPy. The script opens only completed baseline results and writes the three CSVs to the destination.
