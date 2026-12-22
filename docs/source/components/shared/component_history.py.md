# component_history.py — component, member, support and storey demands of a time history

**Python source:** [components/shared/component_history.py](../../../../components/shared/component_history.py)
**Callers:** direct linear history ([runner_and_gui.py](../linear_time_history/runner_and_gui.py.md)), nonlinear building
([building_exploratory.py](../nonlinear_time_history/building_exploratory.py.md)),
[modal_history.py](../linear_time_history/modal_history.py.md)
**Status:** solver output for design and comparison. Not member design and not code acceptance.

## What it records

Gravity, ESM, MRSM and every time history share the tables of [component_transfer.py](component_transfer.py.md). A time
history adds five:

| Design question | Tables | Channels |
|---|---|---|
| FVD sizing | `Brace_Damper_Demand` | force, elongation (stroke) and the true relative axial velocity |
| Outrigger, belt and cap braces | `Brace_Damper_Demand`, `Member_End_Actions` | signed axial force and elongation |
| Confined beam | `Member_End_Actions`, `Member_Section_Strains` | end moments, shear, torsion, N; end curvature and fibre strain |
| Confined column | `Member_End_Actions`, `Member_Section_Strains` | N with the moments of the same instant; core and bar strain |
| Confined shear wall | `Wall_Pier_Actions`, `Wall_End_Strain` | N, V, M of the same instant; vertical strain at both ends of each wall line |
| Wall with openings, pier and spandrel | `Wall_Pier_Actions`, `Coupling_Beam_Actions` | wall lines beside each opening and the lintel above it |
| Coupling beam in the lintel | `Coupling_Beam_Actions` | V, M, N, chord rotation and rotation rate |
| Node to node, element to element | `Joint_Transfer` at the largest base shear in X and in Y | force of every element family at each joint |
| Rigid diaphragm action | `Diaphragm_Transfer`, `Storey_Family_Actions` | force each floor passes to columns, walls and braces |
| Slab, beam, column, wall, brace path | `Floor_Load_Path` | force each family passes to the joints of a floor |
| Storey response | `Storey_Response` | displacement, drift at the master and at the four floor edges, total acceleration |
| Foundation | `Support_Reactions` | six reactions of every support, with the values of the same instant |

`Member_Section_Strains` is written for fibre sections only (nonlinear frames).

For every table the run writes

| File | Content |
|---|---|
| `<prefix>_<table>.csv` | absolute peaks in the format of the gravity, ESM and MRSM tables, so the same viewers draw them |
| `<prefix>_<table>_Signed_Peaks.csv` | maximum and minimum with their times, gravity included |
| `<prefix>_<table>_Simultaneous.csv` | the actions that act together at each governing peak, gravity included |
| `<prefix>_Component_History.f32`, `…_Layout.json` | storey, base, brace and coupling-beam channels at every step (`read_history`) |
| `<prefix>_AT_MAX_BASE_SHEAR_X/Y_*` | the complete transfer tables, joint by joint, of the two peak states |
| `<prefix>_Peak_Values.npz` | peaks of every channel for the suite statistics |
| `<prefix>_Component_History_Index.json` | tables, coverage, files and notes |

## Running analysis: `StepRecorder`

Create it on the solved gravity state, call `step((a_x, a_y))` after every accepted step and `finish()` at the end;
`recorder_for_model` reads the model data and brace roles of an assembled project. Peaks are changes from the gravity state;
the gravity state is added back in the signed files. `history_step_s` thins the history file only, never the peaks.

**Balance.** The applied load of a step is the nodal load minus mass times relative acceleration,
p = P − M(a + a_g). Statics of the part above a storey cut then gives

  F_cut − Σp = −Σ C v,

so what a storey cut or a joint leaves is the damping force, nothing else. The test proves this on a small building: zero
without damping and −a_M Σ m v with mass-proportional damping, both within 1e-4 kN.

**Cost.** V156 with fibre frames and layered walls: 0.4 s per step against 9–14 s of solution, 3–4 %. The elastic building:
0.39 s per step.

Switch it with `component_transfer` = `every_step` or `off`: `--component-transfer` of
[launcher 31](../../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md) (on by default), the checkbox of the linear and the nonlinear window.

## Suite

`suite_statistics` takes the envelope of the two orientations of a pair (NBC 105:2025 §9.3.2.3, p. 47) and then the mean and the
largest value over the pairs. `write_suite` puts the mean in the design tables for more than seven pairs and the maximum for
fewer (§8.1.3, pp. 42–43; §9.3.3, p. 47). The code does not say what holds for exactly seven; the maximum is used.
`force_divisor` is R_μ for an elastic history (§8.1.3.2, p. 43) and 1 for a nonlinear one. It never divides a displacement,
a rotation, a strain or the gravity state.

## Limits

- A joint or floor row of a peak table does not balance: every channel has its own instant. Use the two peak states or the
  simultaneous files.
- With the rigid diaphragm the slab carries no in-plane force; the transfer is reported, the slab stress is not.
- `Wall_End_Strain` is the strain of the storey between two floors, not a local crack or bar strain.

## Tests

`tests/test_component_history.py`: peaks and simultaneous values, damping closure, gravity and R_μ handling, node order of
layered wall elements, section strain, and modal against direct solution.

[Source module index](../../00_SOURCE_GUIDE_INDEX.md)
