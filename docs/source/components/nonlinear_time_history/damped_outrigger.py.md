# Damped-outrigger NLTHA runner

[Source](../../../../components/nonlinear_time_history/damped_outrigger.py) · [Run form](../ui/studio_damped_nltha.py.md) · [FVD sizing](../ui/studio_device_workflow.py.md)

Runs a linked ground-motion pair on a saved M0 to M6 case with the reviewed FVD legs in the solver model. It is a research route. It does not set or bypass `approved_for_nltha`, and the production form keeps its 16 checks.

## Model

Since 31 December 2026 this shared runner starts no run of `Depth650_4000`, which is an archive, nor of Trial 3, whose bars are installed by the steps of [Review 57](../../../validation/20261230_REVIEW57/README.md). The next lines describe the saved runs of `Depth650_4000`.

When `member_scope.study` is `Depth650_4000`, nonlinear RC requires a saved Fe550 reinforcement design matching both the model and configuration hashes. The runner rejects templates, missing schedules and invalid P36 wall assignments before sizing hinges. It checks the design copy retained with the run, including the 225 gross 600 mm piers with 564 mm concrete and 36 mm steel, then builds the [scheduled boundary map](wall_boundary_mapping.py.md) from the checked wall rows. Other studies keep their existing mesh-based boundary selection. The complete model and reinforcement remain research inputs.

- 32 physical supports. The 44 shear-wall base points stay mesh points and are not fixed.
- Gravity from the NBC 105:2025 seismic source, then P-Delta on for the history.
- Rayleigh damping at the first mode and the last of 40 computed modes. The default ratio is 2.5%. The upper bound is 5% (§8.1.1). FVD links have no Rayleigh damping.
- FVD legs are `twoNodeLink` elements with `ViscousDamper`, from the foot of the host bay to the beam midpoint. They are added before gravity so each link starts with zero force.
- `REPLACE` removes the steel host braces of those bays. Their weight and mass stay on the nodes. `RETAIN` keeps the braces beside the dampers. The choice is a modelling assumption that needs engineering review.
- `Cd` must have passed the linked sizing grid. The factors 0.85, 1.00 and 1.15 are assumed property bounds and not test data.

`ELASTIC_TOWER` uses elastic members with the limit-state stiffness, so the FVDs are the only nonlinear elements. `NONLINEAR_RC` sends the same devices to [the nonlinear building runner](building_exploratory.py.md) with fibre frames and nonlinear walls. That route uses literature material assumptions.

The elastic coupling-beam shear that sizes the hinges is solved once for each model and limit state and saved in `Coupling_Beam_Demand`. `coupling_demand_saved` tells the [queue](../ui/studio_damped_nltha.py.md) that this step, which needs the most memory, is done.

Options of the nonlinear RC level:

| Option | Default | Other |
|---|---|---|
| `--column-core` | `CONFINED`: Mander core with Concrete04 and the assumed NBC 105 Annex A 4.3 minimum hoops, 12 mm at 100 mm with 5 legs for the 1100 mm column | `UNCONFINED` |
| `--coupling-beams` | `HINGE`: elastic beam with a mid-span shear hinge, using a fresh demand analysis of the same case | `WALL_ELEMENTS`: header stays as wall elements |
| `--beam-core` | `CONFINED`: Mander core with Concrete04 and the assumed NBC 105 Annex A 4.1.3 minimum hoops, 12 mm at 100 mm with 4 legs | `UNCONFINED` |
| `--wall-boundaries` | `ALL_ENDS`: confined concrete at both ends of every pier. Where the [design](../nbc105/reinforcement_design.py.md) needs no end zone, the web bars stay and code hoops are added | `END_ZONES`: only where the design needs an end zone. `WEB`: web material everywhere |
| `--reinforcement` | `DESIGNED`: [bars and hoops of every member](designed_reinforcement.py.md) from the NBC 105 Annex A design of this export. The design is made first when none is saved | `TEMPLATE`: one layout per section size |
| `--braces` | `BUCKLING`: [fibre braces with camber](buckling_braces.py.md) that yield in tension and buckle in compression | `YIELD_ONLY`: axial bar with the same yield force both ways |
| `--recovery` | `KRYLOV_ONLY`: [Krylov iterations from the start of each step](../../../validation/20261223_WALL_TANGENT/README.md) | `KRYLOV_FIRST`: Newton first, as in earlier runs |

With `TEMPLATE` the hoops are assumed and not taken from project drawings. The boundary material belongs to a test specimen ([mapping](wall_boundary_mapping.py.md)). Runs before 23 December 2026 used unconfined beams and web material at the wall ends by default, so do not compare them directly with later runs. Each run ends with the [wall and coupling-beam checks](wall_coupling_checks.py.md).

## Solver choice

`AUTO` uses Krylov–Newton with FVDs and one kept factorization (`ModifiedNewton -factorOnce`) without them. The convergence tolerance is a displacement increment of 1e-7 for the elastic tower and 1e-5 for nonlinear RC runs. It is never relaxed during a run. For nonlinear RC, smaller values gave the same response but stalled at coupling-beam ends and wall edges. See the [speed and accuracy study](../../../validation/20261223_NLTHA_SPEED/README.md). `--tolerance` takes 1e-7, 1e-6 or 1e-5. The time step (`--dt`) is 0.005 s for nonlinear RC runs and the record step for the elastic tower. Floor accelerations of the nonlinear model need the smaller step. A rejected step gets a fresh tangent, then the other solvers, then a halved step.

Measured on 22 December 2026 with Kobe at 0.01 s, up to four processes at once:

| Model and interval | Newton s/step | Krylov s/step | Kept factorization s/step |
|---|---:|---:|---:|
| M2, 20 FVDs, 0.15 s from record time 5.0 s | 21.27 | 3.36 | 3.43 |
| M2, 20 FVDs, 0.30 s from record time 0 s | not run | 3.13 | 2.23 |
| M2, 20 FVDs, 0.30 s from record time 7.5 s | not run | 3.28 | 4.09 |
| M0, no FVDs, 0.30 s from record time 0 s | 5.72 | not run | 0.64 |

The M0 reference used a failed trial solver followed by Newton at each step, so 5.72 includes that overhead. In the first row Krylov differed from Newton by at most 0.0074 kN of FVD force (peak 52.7 kN) and 3.4e-11 of drift ratio. In the strong interval the two fast methods differed by at most 0.0063 kN (peak 1,039 kN). These windows start from rest, so they compare solvers and are not building responses. Full-record accuracy was not measured. `noTangent` is not usable with Newmark in OpenSeesPy 3.8.0 because it leaves an empty matrix.

At about 3.3 s per step the 40.94 s Kobe record needs close to 4 hours per direction.

Longest check so far: M2 with 20 FVDs, Kobe YX, 2.0 s, 200 steps, 981 iterations, no subdivided step, 2.33 s per step. The nonlinear RC route completed 0.03 s on M2 with the same devices. No full record has been run with this runner.

## Command

```powershell
python -m components.nonlinear_time_history.damped_outrigger "<case folder>" --event Kobe --orientation BOTH --limit-state ULS --duration 0
```

Results go to `07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/<case>_<pair>_<direction>_<state>_<time>` in the case. `Completed.json` holds storey peaks, device force, stroke, speed and energy. The CSV files hold every accepted step. All [member and storey recorders](full_recorders.py.md) and the energy balance are always on, and the [result book](result_book.py.md) and the [Excel and Word report](run_report.py.md) are written when the run ends.

A fully nonlinear run keeps its completion gate and its peaks under `summary` and `cases`. `outcome` brings them to the same names as the elastic tower, so the run table, the queue and the report see a full record as finished. It is not an acceptance.

A run that stops on an error also gets its book. `partial_checks` then calculates the [wall and coupling-beam tables](wall_coupling_checks.py.md) from the peaks saved so far and marks them `PARTIAL_RECORD`. It refuses a model that changed after the run was started.

## Limits

The host-brace removal, beam midpoint joint, extender stiffness, device qualification and high-drift behaviour are open engineering items. NBC 105:2025 drift limits used for the screen are 0.025 (ULS) and 0.006 (SLS). See [ViscousDamper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html).

## Coupling-beam demand

When a layout has no current demand file, the runner solves one first and saves it in `Coupling_Beam_Demand`. The solve leaves out the steel braces that the dampers replace ([damper hosts](../model/damper_hosts.py.md)). The runner itself builds with `damper_hosts="KEEP"`, installs the dampers and removes the braces under `REPLACE`.

## Trials with corrected links, 23 December 2026

M2 with 20 FVDs, ULS, nonlinear RC, confined cores and coupling-beam hinges completed 1.0 s of Kobe in both directions. Each run took 100 steps with no failed attempt and no split step, about 13 to 15 s per step. The highest pier stress was 0.062 of its limit in XY and 0.043 in YX. The motion is still weak at 1 s, so these values do not show the building's performance.

## Trial with every confinement option, 23 December 2026

M6 with 40 FVDs, ULS, Kobe XY, nonlinear RC, confined beams, columns and wall ends, completed 0.05 s with no failed attempt. All recorders returned complete files. The energy error was 1.3 %. The recorders added about 0.5 s per step to a 7.5 s solver step. The elastic tower completed 0.1 s on M0 and M2 with an energy error of 0.33 %.

## Beams under the rigid floors

`--beam-axial 1e-05` is the start value. It lets a cracked beam grow longer under a rigid floor, so the floor does not press false compression into it. `--beam-axial 1` repeats the held beams of earlier runs. See [the release guide](../model/beam_axial_release.py.md).

## Coupling-beam hinge stiffness

The hinge starts at 20 times the beam stiffness in every building run. `--hinge-stiffness 200` repeats the earlier stiffer start. The factor is saved in the run configuration and result. See [the hinge guide](../model/lintel_beam_hinge.py.md#hinge-stiffness-before-yield).

## Coupling-beam hinge pinching

`--hinge-pinching TESTED` is the start value: the hinge reloads with the [pinching of a tested short beam](../sections/coupling_beam_hinge.py.md#pinching). `NONE` repeats runs before 25 December 2026. `TRIAL` is an illustrative sensitivity. Saved plans of those runs do not name the setting and are read as `NONE`. The choice is saved in the run configuration, the result and the reports.

## Recorder audit and stiffness review

`partial_checks(out, save=False)` binds the model and design as usual and returns recorded shear checks without writing into a running case.

## Coupling-beam demand and file size

A saved coupling-beam demand is used again only when its span, depth, thickness and concrete equal those of the [current model](../model/lintel_demand_opensees.py.md). The run folder is [compressed in place](../shared/disk_space.py.md) when the run ends, also after a stop.

## Part of a record

`--start 1.7 --duration 6` runs 6 s from second 1.7 of the record. `--peak-window` runs the seconds with the largest member demands of the pair and its order, see [peak window](peak_window.py.md). A pair with two intervals gives two runs. `--peak-part 1` or `2` runs one of them. The saved plan names it as `peak_part`. Both work for the nonlinear building only. The saved plan holds `start_s` and `duration_s`, time zero in the results is `start_s`, and the run is always saved as a truncated trial.

## Common sections

Every run compares its model with the [current building](../model/common_sections.py.md) first. A model with other sections is refused before anything is written. Runs from before 26 December 2026 name their differences as `other_sections` in `Inputs.json`. They stay as an archive.

## Added results, 25 December 2026

Each run also saves `Energy_By_Member_Kind.csv`, `Member_Energy.csv` ([member energy](member_energy.py.md)), `Brace_Envelopes.csv`, the brace fibre peaks and the support moments ([recorders](full_recorders.py.md)).

## Controlled comparison

Both elastic and nonlinear workers expose transient status and pause requests under Control in the run directory. Only the analysis duration and recording gates establish completion. Pause status describes a live process.

The M0–M6 quick queue uses the exact 19 published intervals in rank order. Both components are verified in A/B order against Intervals.json before assigning XY or YX. The CLI for the Studio queue defaults to all eight events in quick mode. A changed record, missing part or a different time window requires a new review. A startup diagnostic cannot complete a quick interval.

## Depth650 research windows

For the linked M0–M6 models, [the section adapter](depth650_sections.py.md) compares the archived design with the rebuilt mixed section schedule. The input nominal coefficients are visible in the GUI. The solver reads each device leg. The proposed M2, M4 and M6 replacements require the current model and configuration identity, counts, source hosts, V apex, storey and bay from Build/LegsM2M4M6.csv. Cd is 5,200 kN/(m/s)^0.4 with K = 362,478.46 kN/m and zero gap. M0, M1, M3 and M5 have no devices.

An empty sizing grid and inactive nomination are accepted only for numerical peak-window checks. The runner marks their basis as NUMERICAL_NOMINATION_ONLY. Full damped records still require a selection supported by an eligible sizing grid. See [the per-window ledger](../../../validation/20261227_DEPTH650_4000/Build/QueueSnapshot.csv).

## Depth650 batch

A proposed FVD is limited to the released quick windows. For full Northridge XY on Depth650, an empty device grid can be supplemented only by the separate hash-verified numerical matrix for the same model, scheduled bars, links, paired records and checked batch. The gate checks 133 completed windows and 144 damper responses. This gives a research sizing basis only. Physical approval stays false.

## Full Northridge of the Depth650 building

The dampers of M2, M4 and M6 are proposed values without a rating. A full record of these layouts therefore starts only with the numerical force and stroke study of the finished quick checks. The gate asks for all 133 intervals with the present models, each inside its deciding checks, and for unchanged models, bars, dampers and motions. The intervals may come from several queues, because a queue can be stopped and started again. The gate allows the Northridge pair as XY and as YX, and no other record.
