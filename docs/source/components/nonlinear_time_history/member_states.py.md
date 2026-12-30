# Nonlinear inventory and member states

[Source](../../../../components/nonlinear_time_history/member_states.py) · [Recorders](full_recorders.py.md) · [Designed steel](designed_reinforcement.py.md)

`inventory` looks at the assembled model before the earthquake starts. It asks every beam and column for the stress of a bar fibre, every brace for that of a steel fibre, every wall element for a panel strain, and every coupling-beam hinge and damper for its own response. It then checks that each beam and column section has a hoop-confined core and that each wall shell belongs to a pier with confined ends. `Nonlinear_Member_Inventory.json` holds the counts. A run with designed steel, `ALL_ENDS` and buckling braces stops here when a member is elastic or unconfined. Floor shells and rigid links stay elastic and are listed as other elements. It counts the beams with the [axial release](../model/beam_axial_release.py.md) and stops the run when the model does not match the setting.

`states` compares saved peak strains with two limits:

| State | Meaning |
|---|---|
| `ELASTIC` | No corner bar or wall edge reached the yield strain |
| `YIELDED` | The strain reached fy / E of the bars in tension or compression |
| `CORE_STRAIN_LIMIT` | Compression reached the strain limit of the hoop-confined core, 0.004 + 0.6 ρst fyh εsu / f'cc ([Shegay et al. 2019](https://doi.org/10.1193/080118EQS193M), Table 1, NZ Assessment Guideline). A plain wall edge counts here at a strain of 0.006 |

The strain at a corner bar stands for the edge of the confined core beside it. A wall strain is the average over one edge panel, and each edge has the limit of its own concrete. `Member_States.csv` has one row per member and `Member_States_by_Storey.csv` the counts. `first_yield_before_s` is the end of the recorder part in which the bar yielded, see [recorders](full_recorders.py.md).

This is a strain screen. It is not a performance level of ASCE 41 or NBC 105:2025 and not code acceptance.

## Damped tower checks

A requested unconfined comparison requires identical cover and core Concrete01 laws and tags. The inventory keeps testing the steel fibres, brace, wall and beam axial release. Its diagnostic label cannot be counted as all confined.

## Review 54

Unlisted elements can include nonlinear plate shells or brace segments. The before-loading inventory describes assignments, not yielding.
