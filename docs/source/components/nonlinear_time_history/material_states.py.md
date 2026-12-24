# Material states

[Source](../../../../components/nonlinear_time_history/material_states.py) · [Member histories](member_histories.py.md) · [Run report](run_report.py.md)

Follows the unconfined cover, the confined core and the bars of every beam and column from the elastic to the crushed state, and gives the time of each event. Walls are followed at their two edge panels.

| Event | Material and strain limit |
|---|---|
| `CRACKED` | Cover reached its cracking strain in tension |
| `COVER_AT_STRENGTH` | Unconfined cover reached the strain at its strength |
| `STEEL_YIELDED` | A corner bar reached fy / E in tension or compression |
| `COVER_LOST` | Unconfined cover reached the strain at which its strength is gone |
| `CORE_AT_STRENGTH` | Confined core reached the strain at its strength |
| `CORE_CRUSHED` | Confined core reached its ultimate strain (Mander et al. 1988) |

The run saves the axial strain and the curvatures of the end sections. Plane sections give the strain of any fibre from them, so no recorder per fibre is needed. The limits come from `Designed_Reinforcement_In_Model.json` of the same run. `Material_States.csv` has one row per element with the strain range of each material, the time of each event and the furthest state. Times are exact to one saved sample, 0.02 s.

`replay` runs the saved strain through the same OpenSees material again and returns its stress. This gives the stress-strain loop of the cover, the core or a bar for any member after the run.

The core strain limit is a strain comparison. It is not a performance level of ASCE 41 or NBC 105:2025.
