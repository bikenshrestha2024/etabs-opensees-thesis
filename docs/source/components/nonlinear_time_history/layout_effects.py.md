# Effect of outrigger, belt, cap and dampers

[Module](../../../../components/nonlinear_time_history/layout_effects.py) · [Tests](../../../../tests/test_layout_effects.py) · [Views in the form](../ui/layout_comparison.py.md) · [Page with the results](../../../validation/20261231_FINAL_RUNS/QuickResults/Sizes/Layout_Comparison.md)

The configurations share section sizes. Weight and stiffness vary with the hardware. [Independent comparison checks](../ui/matched62.py.md) verify the setup, paired records, time ranges, schedules and hardware. Net member work includes recoverable energy and cannot establish damage by itself. `pairs` finds such runs. A run with other bars is left out. In Hector Mine XY part 2, M0 to M3 have line bars and M4 to M6 paired bars. `complete` leaves that interval out, and `pairs` still finds M1-M0, M2-M0, M2-M1, M3-M1, M6-M4 and M6-M5.

| System | Pairs |
| --- | --- |
| Conventional outrigger truss | M1 against M0 |
| Damped outrigger | M2 against M0 |
| Belt truss | M3 against M1, M4 against M2 |
| Cap truss | M5 against M3, M6 against M4 |
| Dampers in place of steel braces | M2 against M1, M4 against M3, M6 against M5 |

`systems(rows)` gives the mean, the lowest and the highest change of every measure and a reading in words. `layouts(rows)` compares M1 to M6 with M0 in the same complete intervals. `best(rows)` names the lowest layout of each measure. `balance(rows)` gives the mean of each goal, and the mean of all goals with and without the column force. `steadiness(rows, kind)` repeats the choice with one interval at a time.

## Measures

`measures(folder)` reads one finished run. Top displacement, drift and base shear are in `Response.csv` already, and the D/C ratios are in `Checks.csv`. `joined` puts them together, so no number is stored twice.

- **Overturning moment and core moment:** the saved section forces at the foot of a storey, about one fixed point. The core moment is that of all walls. MY bends the building in X. *Below the outrigger* is storey 12.
- **Column axial force from the earthquake:** the largest change from the gravity force in any column. The first saved step holds gravity only.
- **Floor acceleration:** absolute acceleration, in g.
- **Energy taken by the members:** beams, columns, walls, plates, coupling beams, slabs and braces at the end of the interval, with the elastic energy they hold at that moment. Dampers and rigid links are apart.

## Rules

An effect is clear when at least three of four intervals agree and the mean is at least 0.5 %. Equal weights for the goals are a choice of this project. Neither rule comes from a code. NBC 105:2025 main code §9.3.3, printed p. 47, takes the largest value for fewer than seven records. The page lists these largest values beside the means. PEER 2017/06 §D.11, pp. D-8 to D-9, asks for the effect of an outrigger on its columns and walls, so both are measures here.

`added(layout)` gives the number of braces, the weight of their tubes and the number of dampers from the member list. End plates and gussets are not in the weight.
