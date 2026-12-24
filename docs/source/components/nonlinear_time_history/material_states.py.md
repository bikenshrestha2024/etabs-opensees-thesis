# Material states

[Source](../../../../components/nonlinear_time_history/material_states.py) · [Member histories](member_histories.py.md) · [Run report](run_report.py.md)

Follows the unconfined cover, the confined core and the bars of every beam and column from the elastic to the crushed state, and gives the time of each event. Every wall element is followed at its two edge panels, each with the limits of its own concrete.

| Event | Material and strain limit |
|---|---|
| `CRACKED` | Cover reached its cracking strain in tension |
| `COVER_AT_STRENGTH` | Unconfined cover reached the strain at its strength |
| `STEEL_YIELDED` | A corner bar reached fy / E in tension or compression |
| `COVER_LOST` | Unconfined cover reached the strain at which its strength is gone |
| `CORE_AT_STRENGTH` | Confined core reached the strain at its strength |
| `CORE_CRUSHED` | Confined core reached its strain limit ([Shegay et al. 2019](https://doi.org/10.1193/080118EQS193M), Table 1) |

The run saves the axial strain and the curvatures of the end sections. Plane sections give the strain of any fibre from them, so no recorder per fibre is needed. The limits come from `Designed_Reinforcement_In_Model.json` of the same run. `Material_States.csv` has one row per element with the strain range of each material, the time of each event and the furthest state. Times are exact to one saved sample, 0.02 s.

A wall panel has one strain for its concrete and its bars. The plain concrete of a wall web is listed under cover and the confined concrete of a pier end under core. `wall_edge_panels_by_shell` in the same report tells which panel lies at each edge. The plain concrete of a web counts as lost at the strain of the beam and column cover, 0.006. This is a stricter reading than the wall law itself, whose long falling branch still carries stress there. Runs from before 24 December 2026 did not save the edge panels, so their walls get no material state.

`replay` runs the saved strain through the same OpenSees material again and returns its stress. This gives the stress-strain loop of the cover, the core or a bar for any member after the run.

The core strain limit is a strain comparison. It is not a performance level of ASCE 41 or NBC 105:2025.
