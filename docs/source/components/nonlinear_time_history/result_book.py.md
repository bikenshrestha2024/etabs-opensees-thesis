# NLTHA result book

[Source](../../../../components/nonlinear_time_history/result_book.py) · [Recorders](full_recorders.py.md) · [Run form](../ui/studio_damped_nltha.py.md)

Draws the figures of a run from its saved files. A run that was stopped or still runs is drawn as far as it was saved, and every title says so: "run not finished" or "run stopped early". Its wall and coupling-beam checks are calculated from the peaks saved so far, never from tables of an earlier drawing. Each new run creates its book when it ends, and then its [Excel and Word report](run_report.py.md). The run stays valid if only the figures fail. The elastic tower saves no member rotations, so its book has no moment and rotation figure. A run without any saved earthquake step gives a clear message and no book.

```powershell
python -m components.nonlinear_time_history.result_book "<run folder>"
python -m components.nonlinear_time_history.result_book --compare "<new folder>" --layout M0="<run>" --layout M2="<run>"
```

The book goes to the [reports folder](../validation/report_folder.py.md) of the case. `RESULT_BOOK` holds one PNG per figure, `Result_Book.pdf`, `Storey_Results.csv`, `Energy_By_Part.csv` and `Result_Book.json`. A later book gets a new number and never replaces an earlier one.

| Figure | Level |
|---|---|
| Storey drift at the floor edges with the NBC 105:2025 §5.5.3 limit, floor displacement, floor acceleration, drift at the last step | Both |
| Storey shear and overturning moment, total and by member group | Both |
| Roof displacement history, base shear against roof displacement | Both |
| Damper loops, peak force and displacement of every damper | Both, damped layouts |
| Energy balance, column axial force range | Both |
| Coupling-beam rotation and shear loop, pier shear ratio, beam and column plastic rotation | Nonlinear RC |
| Residual drift, the mean of the last 5 s | Both, full records only. A nonlinear run is full when its saved completion gate says so |
| Floor response spectra at 5 % damping | Both |
| Share of yielded members by storey, order of yielding of coupling beams, beams, columns, walls and steel braces | Nonlinear RC with designed steel |
| Base shear and base moment against the largest roof displacement of every half cycle | Runs with storey forces |
| Moment and rotation of the beam and column with the widest rotation range, wall edge strain, axial force and moment of the critical pier | Nonlinear RC |

A figure without recorded data is listed under `missing_data_for`. It is never drawn from other data. Titles state when a run covers only part of the record. Damper velocity is the slope of the saved displacement. Drift at the last step still holds the swing of the building. The mean of the last 5 s is the better measure of residual drift, but a record that ends while the building moves strongly does not give a true residual.

`compare` accepts runs with the same earthquake pair, direction, limit state, level, damping, material options and length. It refuses all others. `Layout_Comparison.csv` also counts the yielded columns, beams and wall elements.

The energy terms follow Uang and Bertero (1990), see [energy balance](energy_balance.py.md). The `device_kJ` column of `Energy_Balance.csv` is not the damper energy alone. It holds every element without Rayleigh damping, so also coupling-beam slip, buckling braces and rigid links. `energy_parts` works out the first three from their own saved force and displacement and writes them to `Energy_By_Part.csv`. The rest, `links_kJ`, stayed below 0.1 % of the input in the M0, M4 and M6 nonlinear runs checked. Braces of the elastic tower are ordinary members, so their energy stays with the frame and wall members. `Layout_Comparison.csv` gives the input and damper energy at the last step.

Colours come from a palette checked for colour-blind readers.

## Recorder audit and stiffness review

Previewing an unfinished history requests an in-memory wall and coupling check. It leaves the worker's saved checks untouched.

## Drift at the floor edges

`floor_edges()` gives the drift of both floor edges at every saved step: the movement of the reference point plus the floor twist times the distance to the edge. A finished run writes the same peaks itself in `Floor_Edge_Drift_*.csv`. On a finished M0 trial all 100 values agree exactly. A run that is still going has no such file, so its drift was taken at the floor centre until 24 December 2026. In the eight runs of that day the edge drift was 1 to 13 % larger. Without saved twist or floor geometry the drift stays at the floor centre and the table says so.

## Yielding and softening of the building

`first_yield()` gives, for every member type, the number of members and the time each one first passes yield. The source differs by type, because each recorder saves something else:

| Members | First yield | Time step |
|---|---|---|
| Beams, columns | The bars pass their yield strain (strain screen of the run) | About 0.5 s |
| Walls | The vertical strain at an edge of the element passes the yield strain | Saved member histories |
| Coupling beams | The shear reaches 99.9 % of the hinge strength | Every step |
| Steel braces | The force reaches yield or the buckling load | Every step |

On five finished runs the wall count from the histories equals the count of the strain screen exactly. Figure 07 marks the first yield of each type on the loop of base shear and roof displacement. Types that yield in the same step show as rings.

`half_cycles()` splits the history where the roof changes side and keeps the largest movement and the largest force of each part. `softening()` keeps the half cycles that move the roof further than all before them. The base moment is the better measure of softening. The base shear also holds the higher modes, so its largest value does not come at the largest roof displacement. `stiffness_left()` is the base moment divided by the roof movement at the end of that curve, as a share of the same ratio in the first half cycle with at least 10 % of the largest movement. This is a curve of one earthquake. It is not a pushover curve.

`compare()` adds the loops, the softening curves and a chart of the members past yield for every layout, and writes the counts, first times and stiffness to `Layout_Comparison.csv`. It also refuses runs that differ in hinge stiffness or in the soft axial part of the beams. Until 24 December 2026 it accepted such a mix.

`load_run` keeps the whole-wall checks in `plane_checks`. Runs that ended before 24 December 2026 have no such table, and the list is then empty.

## Energy of the member kinds, 25 December 2026

Runs with `Energy_By_Member_Kind.csv` show beams, columns, walls and slabs as separate parts of the energy figure and table. Earlier runs keep the one line for the concrete members.

## Depth650 batch

Where a member-history receipt exists, the reader can load the offloaded history with the same checks as SavedHistories. Recovery requires network access and temporary free space.

A loop is drawn only for a direction with more than 0.000001 rad of rotation. The rigid floor holds a beam sideways, so that direction has numerical noise only.
