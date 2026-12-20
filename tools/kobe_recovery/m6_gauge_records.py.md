# M6 accepted gauges and solver counters

Use `read_building` to establish the accepted clock first. Keep gravity and every subdivision.

```python
from pathlib import Path
from tools.kobe_recovery.m6_building_records import read_building
from tools.kobe_recovery.m6_gauge_records import read_gauges, read_iterations

case = Path("One_Metre/M6_Edge_Kobe/Load_Path/Step_Trials/Direct/XY")
times = read_building(case, 2.80)["time_s"]
gauges = read_gauges(case, times)
steps = read_iterations(case, times)
print(gauges["WALL_405_BOTTOM_CUT"]["405"]["Fz_kN"][-1])
```

## Failure window histories

`Failure_Window_405_474.csv` contains one group of readings per positive accepted state. The return value is keyed by group, tag string and response name. Every history starts with `None` because the file has no gravity row. Positive-time zero values are measurements. No channels are interpolated, baseline shifted or converted.

| Group | Tags | Responses |
| --- | --- | --- |
| WALL_405_BOTTOM_CUT | 405 | Fx_kN, Fy_kN, Fz_kN, Mx_kNm, My_kNm, Mz_kNm about the global origin |
| WALL_405_STRAIN_GAUGE | lower_jamb, upper_jamb, row_1 through row_5 | vertical_strain |
| WALL_483_BOTTOM_CUT | 483 | Fx_kN, Fz_kN, My_x17_kNm with the moment referenced to X = 17 m |
| SPANDREL_474_HINGE | 9000294 in the shared assembly, 9000686 in original YX | shear_kN, shear_slip_m |
| SPANDREL_722_HINGE | 9000300 in the shared assembly, 9000700 in original YX | shear_kN, shear_slip_m |
| ASSEMBLED_EQUILIBRIUM | 0 | unclassified_equation_count, ambiguous_equation_count, node_equation_query_failures, max_force_kN, l2_force_kN, max_moment_kNm, l2_moment_kNm |
| SOLVER_TEST | 0 | displacement_increment_norm |

Shared runs also record `force_kN_owner`, `force_kN_dof`, `force_kN_signed`, `moment_kNm_owner`, `moment_kNm_dof` and `moment_kNm_signed` under ASSEMBLED_EQUILIBRIUM. The original YX recorder omitted those six fields. The reader compares the core inventory with `Progress.json`, requires the wall 483 and hinge 722 supplement, and checks all 50 STORY_CENTRE entries before omitting them from the result. Use the separate floor histories for drift. Hinge tags are read from each case. Only the original 474 tag is repeated in the core inventory.

## Iteration records

`Committed_Iterations.csv` gives `dt_s`, `iterations` and `tolerance` for each accepted increment. `failed_attempts`, `bisections` and `rollback_recoveries` are cumulative counters. All six lists begin with a zero placeholder at gravity. A counter increase identifies the interval between accepted samples. Review the rejection recorder for individual attempts.

The readers require at least one accepted positive time. They check the supplied clock within 10⁻⁸ s, complete rows, finite readings, stable gauge identities, unique readings per sample, matching step lengths and nondecreasing counters. A later live tail can remain unfinished. These channels describe committed samples only.

Run `python -B -m pytest -p no:cacheprovider -q tests/test_m6_gauge_records.py` from the checkout root.
