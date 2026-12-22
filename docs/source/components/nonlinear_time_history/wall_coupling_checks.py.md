# Wall and coupling-beam checks

[Source](../../../../components/nonlinear_time_history/wall_coupling_checks.py) · [Runner](damped_outrigger.py.md) · [Beam hinges](../model/lintel_beam_hinge.py.md)

`attach` records the peak force of every wall element and the peak force and rotation of every coupling-beam hinge during a nonlinear run. `review` reads them after the run and writes `Wall_Coupling_Checks.json`, `Wall_Pier_Checks.csv` and `Coupling_Beam_Checks.csv`.

- **Walls with openings.** Element forces are summed for each pier between openings and compared with the NBC 105:2025 wall shear review. Web steel is the project layout, two curtains of 20 mm bars at 200 mm, Fe550.
- **Coupling beams.** Hinge rotation is compared with the plastic rotation limits of the selected backbone.

Element peaks need not happen together, so a pier sum is an upper bound. A short trial does not show the demand of a full record. The rows are a screen and not code acceptance.

## Short trials (22 December 2026)

M2 with 20 FVDs, Kobe XY, ULS, 0.3 s in 30 steps, confined column cores. No step failed or was split. Three runs at once took 12 to 13 s per step and 4.9 GB each.

| Coupling beams | Wall ends | Highest pier stress / limit | Highest beam shear / strength | Beams yielded |
|---|---|---:|---:|---:|
| Hinge | Web | 0.40 | 0.47 | 0 of 100 |
| Wall elements | Web | 0.27 | not measured | not measured |
| Hinge | End zones | 0.37 | 0.46 | 0 of 100 |

All 225 piers stayed within the screen. The motion is still weak at 0.3 s, so these rows show that the checks run and not how the building performs. The hinge model gives about half as much again of base pier shear as the wall-element model. That difference needs review before a full record is used. No opening among the 100 has edge steel on file.
