# Partial response peaks during nonlinear analysis

[Reader](../../../../components/ui/live_nltha.py) · [Studio table](studio_damped_nltha.py.md) · [Final wall checks](../nonlinear_time_history/wall_coupling_checks.py.md)

The queue tracks elapsed analysis time separately from response peaks. Each refresh reads the last completed background sample. The first refresh can show **Setup** or **Reading**. The data may lag the solver while a file is buffered. Waiting jobs have no response.

| Display | Source and calculation |
| --- | --- |
| Drift X and Y (%) | For each accepted row in `Building_Nonlinear_history.csv`, use the same [floor-edge calculation](../validation/response_checks.py.md) as the final report. It combines master translation and rotation at each edge, subtracts the lower floor at the same physical point and divides by the actual storey height. Display 100 times the largest absolute ratio per direction. |
| Top X and Top Y (mm) | Largest absolute movement of the master node of the top floor in the building history, in X and Y. |
| Vx and Vy (kN) | Independent absolute maxima of the two base shear channels from the building history. |
| Wall/pier | Maximum whole-storey wall shear utilization followed by maximum single-pier utilization. The reader uses simultaneous storey wall shears in `Storey_Forces_History.csv`, pier and plane cuts in `Wall_Pier_Section_Forces.json`, and [the existing shear screen](../nonlinear_time_history/aci_wall_shear.py.md) with the saved reinforcement and plate data. |
| Hinge (rad) | Largest absolute coupling-beam slip in `Coupling_Beam_History.csv` divided by the corresponding clear span in `NBC105_Annex_A_Walls.json`. A checkpoint envelope can trail the slip history. |

The display uses a single background reader for all active rows in the window. It verifies model and reinforcement digests against the run, keeps cursors for complete lines, and reads only appended history on refresh. An incomplete trailing line is retried. A pending reading is never converted to zero. Wall and hinge previews require the saved designed sections and compatible recorder files. Different columns can peak at different times.

Completed results take precedence. The live reader has no output path, issues no solver commands and supplies no evidence to the full-record release decision. The table is a research screen.

The command line of [trial_runs](trial_runs.py.md) waits for each sample. The form never waits. A bar pack without a shear limit per wall gets `0.62 sqrt(fck)` from Annex A §5.2 of NBC 105:2025, pp. 76–77.
