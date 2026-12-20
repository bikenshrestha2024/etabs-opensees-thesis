# Fitted Kobe domains for M0 through M5

[The layout builder](layout_native_build.py) supplies a fresh nonlinear OpenSeesPy domain to the [Kobe worker](layout_native.py). The worker owns gravity, analysis controls, [recorders](layout_native_record.py) and termination. M6 keeps its independently reviewed builder and device selection.

## Evidence before assembly

Use the private `One_Metre` directory as the working folder. Run the [shared gravity and CQC preparation](m6_shared_modal.py.md) first. The builder reads each layout’s own `Fitted_Kobe/Inputs/<layout>/Gravity/model`, verifies its five-state receipt and rechecks `Modal_96/Demand.json` against the 19,200 signed modal forces. It copies the verified demand bytes into the new case as `<layout>_Coupling_Research_Demand.json`. Each file is exclusive to that case. The gravity input identifies a model and its support transfers. The transient driver applies the nonlinear gravity preload afresh.

The derived gravity folder has no Studio waveform catalog. Its configuration identifies the original `Layouts/<layout>` parent by the complete source file fingerprints. The worker verifies that identity and the parent’s linked Kobe components with the pinned Soil C reader. Each component has 4,095 samples at 0.01 s, covering 40.94 s. The reader exchanges the two components for YX. The same input record serves every layout.

## Physical inventory

The model retains 32 physical supports and 23 transfer stations. Each station uses the pinned zero-motion constraint and transfers its six-component reaction by the transpose of its kinematic operator. The resulting `Base_Transfer.json` must match the prepared gravity case. The same `gravity_check` from the pinned history driver inspects base motion and settlement. This checks the research support convention. ETABS auto-edge constraint equivalence remains open.

The 25 floor diaphragms retain 667 constrained nodes each. The adapter checks the 16,675 slab nodes and 925 wall contacts, 14,800 ShellDKGQ floor panels with a 0.25 bending modifier, 4,250 ShellMITC4 wall panels, 600 elastic [opening transfer arms](../../components/model/lintel_beam_hinge.py) and 5,550 nonlinear frame segments. The nonlinear count comprises 450 columns and 5,100 beam segments, including 600 added edge-beam segments. The adapter keeps [fitted wall materials](m6_fitted_sections.py.md) active during assembly, remaps the 3,000 confined panels and checks the source detailing controls. The opening replacements comprise two Timoshenko beam halves, one midspan shear spring and six transfer arms at each of 100 openings. The hinge tags and the nine-element opening groups must agree with the particular layout’s gravity map. Wall element tags vary with the number of diagonals.

| Layout | Steel diagonals | FVDs | Total native elements |
| --- | ---: | ---: | ---: |
| M0 | 0 | 0 | 25,500 |
| M1 | 20 | 0 | 25,520 |
| M2 | 0 | 20 | 25,520 |
| M3 | 56 | 0 | 25,556 |
| M4 | 36 | 20 | 25,556 |
| M5 | 112 | 0 | 25,612 |

## Device evidence and interpretation

M2 and M4 use the nominal workbook assignments for their 20 storey 13 core diagonals. The [Taylor binder](../../components/nonlinear_time_history/taylor_case.py) checks the schedule against the actual brace tags, endpoints and bays. The adapter cross-checks every assignment against `Layouts/<layout>_Direct_Verified.json` and the prepared `Gravity/Devices.json`. It checks installed parameters again after the pinned device attachment call.

The checked project workbook `Taylor_FVD_Export5_Sized_ETABS_Grid.xlsx` gives eight X devices in group C with Cd = 6,283 and twelve Y devices in group D with Cd = 5,471. Both use K ≈ 362,478.461 kN/m and α = 0.4. Cd has units kN·(s/m)^α. These are project inputs. The workbook’s group cells and the source hash are retained in `FVD_Sizing.json`, with each link and original placement cell in `Native_Device_Assignment.json`. Undamped layouts have empty groups and links. The nominal values differ from M6’s selected group C value. Interpret comparisons as the combined effect of layout and assigned devices. A layout-only comparison would also require controlling the constitutive parameters.

Before using an output, inspect the scope, the stage-specific source digests, `Native_Contact_Check.json`, `Confined_Wall_Panels.json` and the worker's acceptance and equilibrium histories. The 45 MPa geometry metadata in the coupling demand identifies the source grade. The fitted wall law and selected strength conversion are documented separately in the trial record. A successful static input audit alone cannot establish nonlinear convergence, dynamic accuracy, damper capacity or design adequacy.

## Reproducibility

[Unit tests](../../tests/test_layout_native_build.py) cover inventory differences, nominal assignments, ordered endpoints, zero-device layouts, parent catalog and motion hashes, frame controls and support reaction signs. The local no-assembly check calls `edge_case`, `device_plan`, `kobe_motion` and the pinned coupling and confinement readers for each prepared layout. It does not instantiate an OpenSees domain. The builder uses the pinned `RevisionDriver/history.py` conventions, and records the separate adapter digest as `layout_builder_sha256`.
