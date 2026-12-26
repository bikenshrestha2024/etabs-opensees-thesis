# Load combination check

[Source](../../../../components/nbc105/combination_checks.py) · [Test](../../tests/test_combination_checks.py.md) · [Reinforcement design](reinforcement_design.py.md) · [Sizing schedule](sizing_schedule.py.md) · [Check table](case_check.py.md)

Checks every designed member against every saved load combination, with the final sizes and bars. The design keeps only the worst value of all combinations. This table shows each combination by itself.

```powershell
python -m components.nbc105.combination_checks "<layout>" [more layouts]
```

The combinations are those of NBC 105:2025 §3.6.1, printed pp. 19–20:

| Limit state | Combination | Saved cases |
|---|---|---|
| ULS | 1.2 DL + 1.5 LL | gravity |
| ULS | DL + 0.3 LL ± E | static and response spectrum, X and Y, each eccentricity |
| ULS | 0.9 DL ± E | static and response spectrum, X and Y, each eccentricity |
| SLS | DL + 0.3 LL ± E | static and response spectrum, X and Y, each eccentricity |

| Members | Use in one combination |
|---|---|
| Beams | bending with torsion and axial force, and the hoops |
| Columns | bending about both axes with axial force, and the hoops |
| Wall piers | bending about both axes, the push in the end zone, and the mean shear stress against Annex A Eq. 5.2.3 |
| Coupling beams | shear, or the shear that belongs to the end moment, together with the axial force of the same combination, against the diagonal bars |
| Steel braces | pull against yielding and push against buckling |

A spectrum value has no sign, so every sign set is tried, as in the design. The hoops of beams and columns were chosen for the larger of the analysis shear and the shear of a yielding member. The table scales that use with the shear of the combination.

`Combination_Check.csv` has one row for each combination and member group. `Storey_Use.csv` has the governing member of each storey. Both are saved in `09_SOFTWARE_DIAGNOSTICS/COMBINATION_CHECK/<time>`. The command returns 1 when a member is above its strength. A missing limit state is `NOT RUN` and never a pass.

## Limits

- SLS forces are compared with the design strength. Crack width and long-term deflection are not checked.
- Joints and the shortest wall length do not depend on one combination. They stay in the [reinforcement design](reinforcement_design.py.md).
- A pass is a number inside its limit, not a design approval.

The force table reports the implemented member actions for each pair. Geometry, detailing and system classification need separate checks. The [combined schedule](sizing_schedule.py.md) flags incomplete design coverage and carries the conditional X-brace and short-pier checks alongside the force results.

`pier_uses` gives the use of one pier in every combination. The [elastic member check](../linear_time_history/member_check.py.md) uses the same rule for the instants of a record.

The use of a wall pier is the larger one of its concrete section and its steel plate, in every load combination. The guide of the [wall plates](../nonlinear_time_history/wall_steel_plates.py.md) has the rule.
