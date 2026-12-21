# Kobe M0–M6 native recorders

The [inverted V worker](layout_native_inverted.py.md) calls `recorder` for M2, M4 and M6. It checks the installed assignment digest against the gravity receipt and the selection digest against the trial. The original brace identifies the bay, axis and lower foot. The recorded upper end is the installed beam midpoint. It must match both the calculated upper midpoint and the native solver node. Each pair has one foot on a wall and one on a column. Only the wall foot is labeled `core_end = i`. The other leg has no direct core endpoint. The original source frame remains a reference to the removed diagonal. Use the recorded end coordinates for forces and work.

## Original assignments

The [recorder](layout_native_record.py) extends `RevisionDriver/history.py::GridRecorder` after [assembly](layout_native_build.py) and gravity. M6 inherits its [40-device direct recorder](m6_direct_trial.py.md). All seven layouts check the same spring responses at every accepted time.

## Calling the recorder

Set `trial["scope"]` to the layout. Before writing the trial receipt, use `layout_native_record.recorder(h, trial)` for M0–M5 or `layout_native_record.m6_recorder(h, trial)` for M6. Pass `recorder_type=recorder_type` and `gauge_start_s=0.0` to `h.driver.run`. The factory adds the output filenames and SHA-256 digests of the layout, member and opening recorder modules. Construction checks the digests again, requires a new set of output files, checks the frozen gravity state at time zero and samples the member and spring preloads. Call `.record(time_s)` only on accepted steps, including each accepted subdivision. The callback checks the native clock and preserves the parent wall, joint and free-equation diagnostics. It never advances or retries the analysis.

## Inventory per sample

All seven layouts use 18 perimeter columns on each of levels 13 and 25 for comparison, including levels without a truss. Each entry in the steel and FVD columns counts one physical diagonal.

| Model | Level 13 steel | Level 13 FVD | Level 25 steel | Level 25 FVD | Columns | Member rows | Opening rows |
|---|---:|---:|---:|---:|---:|---:|---:|
| M0 | 0 | 0 | 0 | 0 | 36 | 36 | 100 |
| M1 | 20 | 0 | 0 | 0 | 36 | 56 | 100 |
| M2 | 0 | 20 | 0 | 0 | 36 | 56 | 100 |
| M3 | 56 | 0 | 0 | 0 | 36 | 92 | 100 |
| M4 | 36 | 20 | 0 | 0 | 36 | 92 | 100 |
| M5 | 56 | 0 | 56 | 0 | 36 | 148 | 100 |
| M6 | 36 | 20 | 36 | 20 | 36 | 148 | 100 |

For each model the native assembly, device assignment, coupling demand and source frame data must agree on the model digest. The local element map supplies the solver tags. Member types, ordered end nodes and coordinates are checked against the domain. Every active device must occupy a core-to-column diagonal with matching object, grid bay, axis, group and tag. M2 and M4 have eight X and twelve Y devices on level 13. M6 repeats that group on level 25. A missing device, an extra steel member, a substituted truss type or a duplicate tag stops recording. The opening inventory requires one distinct zero-length shear spring in each of W21, W22, W37 and W42 on all 25 storeys. The spring endpoints are separate nodes at the same coordinates.

## Spring checks at every accepted time

The [hinge builder](../../components/model/lintel_beam_hinge.py) assigns vertical direction 3 to material 1, with the default global axes and six degrees of freedom at each end. See the OpenSees [zeroLength element and material query](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/zeroLength.html). At gravity the [shared sampler](m6_opening_history.py) checks the material slot and sign. For each accepted subdivision the recorder checks all 100 signed material responses against separate OpenSees channels before writing that time block.

* For [element resisting force](https://openseespydoc.readthedocs.io/en/latest/src/eleForce.html), entries 2 and 8 in the zero-based vector must agree with negative and positive material shear respectively. The two vertical end forces must also be equal and opposite.
* For [nodal displacement](https://openseespydoc.readthedocs.io/en/latest/src/nodeDisp.html), the difference `Uz_j − Uz_i` must match signed material slip. Using the difference removes common translation.

`Trial.json` records the checks in `opening_balance`. Older direct M6 runs without this field checked independent end actions only at gravity. Use the [offline transfer audit](layout_transfer.py.md) for the available historical channels. Missing dynamic end forces cannot be inferred from recorded material shear alone. The numerical tolerances follow the shared gravity sampler. Compare each pair with relative tolerance 1e−10 and absolute tolerance 1e−8 kN for forces or 1e−12 m for displacements, using the larger allowance near zero. These tolerances check agreement between representations of the same signed quantity. They do not define a structural acceptance limit. Failure stops the worker before appending that opening block. Check the spring tag and the last confirmed time in the failure record. A pass establishes local spring consistency only. Assess equilibrium of the surrounding beam, wall and slab joint with the assembled equations including constraints, inertia, damping and applied loads.

## Output and interpretation

| Output | What to use |
|---|---|
| `Member_Index.json`, `Member_History.csv` | The [member response schema](m6_member_history.py.md) gives native axial force, extension and upper-end global forces including preload. Here `core_end` identifies the wall end of either a steel or a damped core diagonal. Match rows by layout, tag and clock. |
| `Opening_Shears.csv` | Each accepted row contains signed slip in m, shear in kN, tangent in kN/m, reversal flag and cumulative signed trapezoidal work in kJ from gravity. The work includes recoverable storage. |
| `Storey_Centre_History.csv`, `Building_History.csv` | Use signed X/Y displacements in m and drift ratios at each diaphragm master. The building file gives roof displacements, maximum absolute centre drift per direction and signed sums of physical support forces in kN. Multiply drift by 100 for percent. |
| `Ground_Acceleration.csv`, `Physical_32_Reactions.csv` | Keep both ground acceleration components in m/s² and six recovered reactions at each of the 32 physical supports. |
| `Native_Device_History.csv`, `Accepted_Energy.csv` | M2, M4 and M6 produce device rows. The native driver samples signed force, terminal displacement and velocity. The energy history is separate. Qualify piston travel, dissipation and capacity independently. |
| `Failure_Window_405_474.csv`, `Native_Panel_405.csv.gz`, `Joint_Actions.csv` | The existing gauges cover wall 405 panel data, wall 483 cut checks, hinges 474 and 722, solver test and free-force and moment residuals with equation owners, plus six resisting actions per incident element at 16 watched joints. Wall gauges are local samples. Equilibrium requires the matching inertia, damping, loads and constraints. |
| `Committed_Iterations.csv`, `Progress.json` | Retain every accepted subdivision. Rejected corrections belong in the retry history. Read only complete same-time blocks through the last accepted receipt. A failed run may leave an unconfirmed file tail. |

For a base-shear loop pair `base_Fx_kN` with `roof_X_m` at the same accepted time, then repeat for Y. For a storey deformation loop use the signed difference between adjacent floor displacements at the same time. State the support-force sign convention. Dynamic loop area alone cannot identify yielding or damper dissipation. Check device, opening and member response separately. These files record research demands and selected joint actions. They do not establish connection capacity, material calibration or convergence of the full history.

## Verification

[Recorder tests](../../tests/test_layout_native_record.py) exercise the seven inventories, gravity, subdivisions, signed reversal, duplicate and inconsistent clocks, mismatched sources, changed devices, wrong layout, duplicate spring tags, repeated bays, inconsistent end force or slip, incomplete demand and invalid spring coordinates with a simulated API. A separate read-only check of each staged V118 model, connectivity, map, gravity device inventory and modal demand recovered the table above and 100 distinct storey/bay pairs per model. The file check establishes coverage only. Confirm the native responses and final time separately in each live case.

An isolated OpenSeesPy 3.8.0 timing check used 100 six-material zero-length springs with a hysteretic vertical law. All 10,000 checks passed over 100 Newmark increments of 5 ms with signed force reversals. The median additional reading time for a block of 100 springs was 0.108 ms, alternating the order of checked and original reads on the same state. This measurement excludes file I/O and tower solution time. No material or solver setting changes during sampling.
