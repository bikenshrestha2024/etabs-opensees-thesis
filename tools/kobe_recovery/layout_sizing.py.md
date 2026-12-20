# Coefficient and capacity screen

[Run order](layout_batch.py.md) · [Link model](layout_kernel.py.md) · [Native replay](layout_replay.py.md) · [Pilot material evidence](m6_material_register.py.md)

The local Taylor 20870 research schedule supplies the project checks of 3,000 kN and ±125 mm with 10 mm travel allowance. The schedule and connection evidence remain provisional. The device spring is 362,478.461 kN/m and α is 0.40. Units of C_d are kN/(m/s)^0.40. Source X links at level 13 use 6,283. Remaining links use 5,471. The respective counts are 20 in M2, 20 in M4 and 40 in M6. The primary comparison gives each link 5,471, matching the selected M6 pilot. The second trial gives each link 5,000 to assess the M2 force exceedance. This is a study choice, without a manufacturer qualification or an assumption of optimality.

Run both uniform choices at 85%, 100% and 115%. The source assignment is a separate nominal diagnostic. At each scope take the larger of the coupled force peak and 1.15 C_d times the fastest absolute piston speed to the power 0.40. The latter is a conservative recombination across trials. Check peak absolute piston displacement plus 10 mm separately. Report the governing motion, assignment, link and multiplier. Re-evaluate stroke, speed, heat, attachment flexibility and test tolerances in the complete structure before selecting hardware.

| Layout | C_d | Coupled kN | Upper kN | Travel plus allowance mm |
|---|---:|---:|---:|---:|
| M2 | 5,471 | 3,022.3 | 3,087.5 | 52.5 |
| M2 | 5,000 | 2,780.9 | 2,837.3 | 53.1 |
| M4 | 5,471 | 2,836.7 | 2,861.1 | 48.2 |
| M4 | 5,000 | 2,600.2 | 2,620.2 | 49.1 |
| M6 | 5,471 | 2,859.7 | 2,898.5 | 43.8 |
| M6 | 5,000 | 2,626.2 | 2,656.9 | 44.8 |

The table covers all eight pairs including two sensitivities and both assignments. For M2, Kocaeli YX device 104958 governed force. Under Kobe alone its original uniform trial stayed within the project bounds. The upper estimate for M6 at 5,471 was governed by Hector Mine YX. The current M6 coefficient remains a candidate with limited force margin. No driver or hardware selection was changed.
