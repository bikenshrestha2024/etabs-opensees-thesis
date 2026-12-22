# Building response recorders

The analysis runners write CSV/JSON response outputs beside the case results.
`Response_Recorder_Index*.json` identifies the channels and clarifies whether
the data are a synchronized history or a component-wise envelope.

| Analysis | Main response outputs |
| --- | --- |
| Gravity preload | `Gravity_Load_Settlement.csv` at every converged load increment; `Gravity_Node_Displacements.csv`; six-component `Gravity_Support_Reactions.csv`; the existing gravity report and beam-end-action tables |
| Equivalent static | Existing story displacement, drift, story shear, secant stiffness, nodal deformation and irregularity outputs; new accepted-load-step `NBC105_ESM_BaseShear_RoofDisplacement_*.csv` and incremental support-reaction table |
| Modal | Period, frequency and directional/rotational mass participation; new `Modal_Story_Mode_Shapes.csv` with raw and per-mode normalized diaphragm-master and plan-extreme node ordinates |
| Modal response spectrum | Existing CQC story displacement/drift/shear profiles, support reaction and element force envelopes, deformation output; explicit response profile and recorder index per case |
| Linear time history | Per-step story displacement, rotation, drift, relative floor acceleration, six summed support reactions and signed base shear; synchronized base-shear/roof-displacement path |
| Nonlinear time history | Per-accepted-substep story response, relative acceleration, drift, support reactions/base shear, base-shear/roof-displacement path, tracked frame moment-curvature and tracked E-SFI panel stress-strain histories, selected member/device `Tracked_Element_Force_Displacement.csv`; final frame actions |

## Component and load-transfer tables

Every analysis writes the same tables. Gravity, equivalent static and response spectrum runs use
`components/shared/component_transfer.py` ([guide](source/components/shared/component_transfer.py.md)). Linear and nonlinear
time histories use the same tables through `components/shared/component_history.py`
([guide](source/components/shared/component_history.py.md)); see the next section for what they add.
`<prefix>_Component_Transfer_Index.json` lists the files, units, signs and balance checks of each case.

| File ending | What it holds | Used for |
| --- | --- | --- |
| `_Storey_Family_Actions.csv` | six actions of the columns, walls and braces at the bottom and top of every storey | storey shear and overturning shares |
| `_Diaphragm_Transfer.csv` | force the floor gives to or takes from each family | rigid diaphragm action, collectors |
| `_Wall_Pier_Actions.csv` | N, V, M and end stresses of every pier and wall line at each storey cut | confined shear wall, pier design |
| `_Coupling_Beam_Actions.csv` | V, M, N at both faces and mid-span, chord rotation | lintel and spandrel design |
| `_Brace_Damper_Demand.csv` | axial force, elongation, pseudo-velocity | outrigger, belt, cap, FVD and BRB sizing |
| `_Floor_Load_Path.csv` | force from slab, beams, columns, walls and braces onto the joints of every floor | element to element transfer |
| `_Joint_Transfer.csv` | the same for every single node (state cases only) | node to node transfer |

Gravity adds `_Load_Path_By_Source.csv` and `_Load_Path_Summary.csv`, which follow the slab, beam, column, wall and
brace self-weight and every load pattern separately. Results of V156 are in
[the load-transfer report](validation/20261222_COMPONENT_LOAD_TRANSFER_V156.md).

## Time-history recorders

| Run | How the recorder is switched | Every step |
| --- | --- | --- |
| Modal time history, all eight pairs ([launcher 45](programs/MODAL_TIME_HISTORY.md)) | always on | yes |
| Direct linear history (one pair) | checkbox **Record component demands…**; `component_transfer` in the configuration | yes |
| Nonlinear building ([launcher 31](programs/38_DIRECT_EXISTING_MODEL_NLTHA.md) and the research window) | `--component-transfer every_step` (default) or the checkbox | yes, 3–4 % of the run time |

Besides the tables above, a time history writes

| File ending | What it holds | Used for |
| --- | --- | --- |
| `_Member_End_Actions*.csv` | N, V, T and M at both ends of every beam, column and brace | beam and column design |
| `_Member_Section_Strains*.csv` | curvature, core and bar strain (fibre sections) | confined beam and column |
| `_Wall_End_Strain*.csv` | vertical strain at the ends of every wall line | confined boundary element |
| `_Support_Reactions*.csv` | six reactions of every support | foundation |
| `_Storey_Response*.csv` | displacement, drift at master and floor edges, total acceleration | drift limits, parts and components |
| `*_Signed_Peaks.csv` | maximum and minimum with their times, gravity included | sign-dependent checks |
| `*_Simultaneous.csv` | the N, V, M that act together at each peak | interaction checks |
| `_AT_MAX_BASE_SHEAR_X/Y_*` | the full joint-by-joint transfer at the two peak states | node to node transfer |
| `_Component_History.f32` | storey, base, brace and coupling-beam channels at every step | hysteresis, energy, animation |

## Outrigger-position comparison

Compare candidate outrigger levels using the same model assumptions, gravity
profile, record suite and scaling, damping, time-step limits, and convergence
criteria. Useful response measures include peak roof translation in X/Y,
maximum floor-edge interstorey drift (not only diaphragm-center drift), peak
base shear and overturning reactions, floor torsional rotation, floor
acceleration, and force-deformation histories for the outrigger members and
devices. Compare both peak response and residual displacement after the record.
If FVD/BRB devices are present, retain their element force and deformation
histories and check device energy/demand against their calibrated properties.

The nonlinear case summary also reports peak floor-edge drift by axis, peak
base shear, peak relative floor acceleration, peak roof torsion, and terminal
roof displacement. Residual roof displacement is populated only when the full
input record reaches its end; truncated trials have a terminal displacement
but no residual-after-record value.

The position with the lowest roof displacement is not automatically optimal:
also check drift concentration, torsional response, member/device force demand,
residual drift, and the project's governing design constraints. These recorders
do not themselves implement a multi-objective optimization, design acceptance,
or experimental calibration.

## Interpretation limits

Support-reaction base shear is reported with the sign convention
`base_shear = - incremental summed horizontal support reaction`; the
gravity-frozen reaction is the baseline. Relative floor acceleration under
`UniformExcitation` is not absolute floor acceleration; add the ground
acceleration consistently if absolute acceleration is needed for nonstructural
component demand.

The equivalent-static base-shear/displacement series is a linear load-control
path, not a nonlinear pushover curve. Modal response-spectrum CQC displacement,
force, and reaction results are component-wise envelopes and are not
synchronized physical states; do not use them to construct hysteresis loops.
`Tracked_Element_Force_Displacement.csv` records the selected frame tags
(`tracked_frame_tag` plus optional `tracked_element_tags`) at every accepted
state. It pairs local force component 1 with gravity-relative projected axial
extension and retains the complete local force vector in JSON form. Review the
`Frame_Solver_Tag_Catalog.csv` to map tags to ETABS frame objects, then confirm
the local device axis aligns with the member axis
before interpreting sign or assigning device-axis meaning. Wall panel and
frame moment-curvature channels remain limited to their explicitly selected
tags; select representative outrigger/device tags for each configuration.

The exploratory NLTHA recovery policy keeps the `NormDispIncr` tolerance at
`1e-7` with 40 iterations. It first retries a failed interval with Newton and
subdivides the time step before using alternate algorithms at the configured
subdivision limit (default depth 5). This reduces repeated full-model recovery
work without relaxing convergence criteria; it does not establish that a run
which stops before the record end is complete.
