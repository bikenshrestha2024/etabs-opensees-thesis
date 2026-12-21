# stress_change.py — stress change in every element and at every node

[REF NBC105-2025 §3.6 (combinations), §6 (ESM), §7 (MRSM, CQC, §7.5 scale)] [REF NBC105-2025 Annex A §5.3, printed p.78]
[REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md (full gravity 1.0D + 1.0L; 32 supports, 44 mesh points)]

[`stress_change.py`](../../../../components/validation/stress_change.py) reports the elastic stress of every
wall shell, floor shell, frame member and pier cut of an assembled export, how it changes from full gravity to
the NBC 105:2025 combinations, and how it changes between model variants. **Screen, not acceptance.**

## Model and load states

Everything runs on the existing NBC combination engine,
[`linear_foundation_combinations`](../nbc105/linear_foundation_combinations.py.md): the same staged
first-order model on the 32 physical supports (`first_order_model`), the source load patterns, ESM with
±5 % accidental eccentricity and its own adopted period, MRSM with CQC, residual-mass correction and the §7.5
force scale, and the §3.6 schedule (`linear_combination_schedule.build_schedule`). The module adds one
sampler; it does not change the engine.

| State | Content |
|---|---|
| `gravity_full` | 1.0 × every dead and live source pattern (`full_gravity_factors`): the project's full gravity case `GRAVITY_1.0D_1.0L`, not the NBC Table 5-1 seismic weight |
| `esm_max`, `esm_min` | envelope over the ESM rows of the §3.6 schedule (D + λL ± E and 0.9D ± E, both eccentricities) |
| `mrsm_max`, `mrsm_min` | same over the MRSM rows; the earthquake part is the CQC component envelope (not concurrent) |
| `*_eq_max`, `*_eq_min` | earthquake part alone |

The vertical-earthquake rows stay out (`REVIEW_VERTICAL_APPLICABILITY` in the schedule).

## Sampled quantities (MPa, tension positive)

| Family | Quantities | How |
|---|---|---|
| Wall shells | `v_mid`, `h_mid`, `vh_mid`, `v_face_a/b`, `h_face_a/b` at the 4 corners | ShellMITC4 section resultants at the 2×2 Gauss points, extrapolated to the corners (`EXTRAPOLATE`, exact for a bilinear field), turned from the element axes (`shell_basis`, as ShellMITC4 computes them) to vertical and horizontal in-plane axes (`tensor_map`); mid-surface N/t, faces N/t ± 6M/t² with the true thickness |
| Floor shells | `x_mid`, `y_mid`, `xy_mid`, `x_face_a/b`, `y_face_a/b` | same, on global X and Y. Under the rigid diaphragms the membrane part is zero, so floors show bending face stresses |
| Frames | `c1`…`c4` at both ends | P/A + My z/Iy − Mz y/Iz at the four section corners from the local end actions (`corner_stress`); extents from A and I for a solid rectangle, from the physical size otherwise (`frame_extents`) |
| Pier cuts | fibres of every floor cut | resultant of the wall element end forces at the cut (as in [coupled_wall](coupled_wall.py.md)), then σ = N/A + b x + c y on the gross section of thin wall segments (`cut_section`, `fibre_coefficients`), at both faces of every segment end (`fibre_points`) |

The sampler calls `ops.reactions()` first: ShellMITC4 updates its stored resultants only when its resisting
force is formed, so without this a linear solve returns the previous state.

Every quantity is linear in the loads, so each one is combined by CQC on its own. Node values (`wall_node`,
`floor_node`) are the mean of the adjacent element corner values, also formed before the CQC.

## Node results and hot spots

`node_metrics` gives, per wall and floor node:

* `eq_change`: largest earthquake-only stress over the normal quantities (MRSM if run, otherwise ESM);
* `change_from_gravity`: largest difference between the NBC envelope and full gravity;
* `jump_gravity`, `jump_eq`: largest difference between the corner values of the elements that meet at the
  node, under full gravity and over the concurrent ESM combinations. A high jump marks a stress
  concentration, such as an opening corner or a wall–slab junction. It also depends on the mesh size, so read
  it as a location finder, not as a stress value. It is not formed for MRSM, whose values are not concurrent.

`element_metrics` gives the extreme normal stress of each element per state, the earthquake change and, for
shells, the shear. `classify` marks `COMPRESSION_TO_TENSION` (compression under full gravity, tension in the
envelope) and the reverse; the tolerance is 0.05 MPa.

## Storey numbering

`floor_levels` takes the storey boundaries from the support level and the rigid-diaphragm master heights only.
The wall mesh has nodes between floors (for example at mid-storey and at the lintel soffit), so counting every
distinct node height as a level would give about twice as many storeys as the building has. `storey_of`
returns 1 between the base and the first floor. A run saved before this rule falls back to all node heights.

## Pier cuts and NBC Annex A §5.3

`pier_rows` gives the extreme compression and tension of every pier cut for full gravity and each envelope,
and calls [`annex_a_rc_detailing.rc_wall_boundary_element_requirement`](../nbc105/annex_a_rc_detailing.py.md)
with the envelope's extreme compression: a boundary element is triggered above 0.2 fck, and may stop below
0.15 fck. fck comes from the wall material grade (`M45` → 45 MPa). The check is the code's gross-section linear
screen; it says nothing about the boundary reinforcement provided.

## Variants

`compare_runs(base, variant)` pairs nodes by coordinates (to 1 mm) and elements by the sorted coordinates of
their nodes (`match_variant`), and returns variant − baseline for every paired metric. Items that exist in only
one run (such as outrigger members) are counted, not paired. Runs are saved (`save_run`: JSON plus NPZ) and
can be compared again without solving (`load_run`).

## Limits

Elastic, uncracked gross sections, first order (no P-Delta), stiffness basis as built (`LEGACY_GROSS_SHELL`
for ULS). Stresses near supports, re-entrant corners and point loads depend on the mesh. MRSM envelopes are
not concurrent. No reinforcement, cracking or capacity. The NLTHA stage (stress and strain histories) is a
separate step.
