# M6 building recorder histories

Use Python 3.11 or newer from the checkout. The reader uses only the standard library and opens each run read-only. Pass an orientation folder and an accepted time, including a subdivision if desired.

```python
from pathlib import Path
from tools.kobe_recovery.m6_building_records import read_building

folder = Path("One_Metre/M6_Edge_Kobe/Load_Path/Step_Trials/Direct/XY")
data = read_building(folder, 2.80)
print(data["time_s"][-1], data["levels"][25]["UX_m"][-1])
```

## Channels

All history lists use the same `time_s` axis starting at frozen gravity. Every committed subdivision is retained. The reader neither interpolates nor rounds to the 10 ms input grid. In Python, level and support keys are integers. JSON object keys become strings.

| Group | Channels and interpretation |
| --- | --- |
| `ground` | `ag_X_m_s2`, `ag_Y_m_s2` are the recorded applied horizontal accelerations in model axes. |
| `levels[1..25]` | `UX_m`, `UY_m` and `RZ_rad` are signed changes from gravity at the diaphragm master. `relative_vel_X_m_s`, `relative_accel_X_m_s2` and `absolute_accel_X_m_s2` have Y counterparts. |
| `levels[1..25]` | `drift_X` and `drift_Y` are signed differences between successive master displacements divided by their vertical separation. Multiply by 100 for percent. `interstorey_RZ_rad` is the upper rotation minus the lower rotation. The fixed base contributes zero motion. |
| `building` | `roof_X_m` and `roof_Y_m` equal the level 25 translations. `max_drift_X` and `max_drift_Y` are instantaneous maxima of absolute centre drift over all 25 levels. |
| `supports[tag]` | `Fx_kN`, `Fy_kN`, `Fz_kN`, `Mx_kNm`, `My_kNm`, `Mz_kNm` are signed physical reactions and couples at the support. The 32 physical supports already include the wall mesh transfer. Do not add those station reactions again. |
| `building` | The same six names prefixed with `base_` give the recorded force sums and derived moments. |
| Geometry | `master_tags` and `z_m` list the 25 master tags and elevations in metres in ascending order. `support_xyz_m[tag]` holds global coordinates. |

## Base signs and reference

The reader preserves the signs of reactions on the structure, including the positive upward gravity reaction. It keeps the time-zero value. For a gravity-relative plot subtract each channel’s own first sample and label the result accordingly. At the plan centre (12, 9, 0) m, set x = X − 12 and y = Y − 9 for each support. All 32 supports lie at z = 0. Sum the following contributions in kN·m.

- Overturning about X is Mx + y Fz.
- Overturning about Y is My − x Fz.
- Torsion about Z is Mz + x Fy − y Fx.

These resultants follow from the recorded reactions and lever arms. They are derived quantities. The storey values characterize the centre only.

## Checks and limitations

The reader compares the progress and frozen-gravity scopes, source acceleration units, gravity reaction, assembly digest, support inventory and diaphragm geometry. It hashes the full V118 model in a read-only mapping and decodes the nodes, supports and diaphragms separately. Each section must fit the current 1 MiB read window. Histories use the native recorder’s fixed numeric CSV schema.

The reader follows `Committed_Iterations.csv` to the selected time, with a 10⁻⁸ s clock tolerance. It checks signed drift and twist, absolute acceleration as relative plus ground, roof motion, peak drift, and the three base force sums to 10⁻⁷ kN. The native recorder definitions are in `components/nonlinear_time_history/pilot_recording.py`. Unfinished rows beyond the selected end are ignored. Missing, nonfinite or incomplete data within the requested prefix prevent publication. These are consistency checks on recorded data, with no independent motion replay or design acceptance.

Run `python -B -m pytest -p no:cacheprovider -q tests/test_m6_building_records.py` for synthetic tests.


## Rigid diaphragm lever arms

`plan_half_widths_m` is [18, 9] only when the slave coordinates on every floor have the master elevation and reach both X extremes (−6 and 30 m) and both Y extremes (0 and 18 m). Otherwise it is null. When confirmed, signed rigid-diaphragm estimates at offsets x, y relative to the master use ΔUX − y ΔRZ and ΔUY + x ΔRZ divided by the storey height. These are geometric projections from the master histories. They do not measure local slab deformation.
