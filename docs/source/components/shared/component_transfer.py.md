# component_transfer.py — component demands and load transfer for gravity, ESM and MRSM

**Python source:** [components/shared/component_transfer.py](../../../../components/shared/component_transfer.py)
**Callers:** the generated gravity runner ([runner_source.py](../gravity/runner_source.py.md)), the generated ESM case
script ([calculation_and_gui.py](../equivalent_static/calculation_and_gui.py.md)) and
[model_analysis.py](../response_spectrum/model_analysis.py.md) (MRSM).
[component_history.py](component_history.py.md) uses the same plan at every step of a time history.
**Status:** solver output for design and for checking the load path. It is not member design, ETABS equivalence or code
acceptance.

## What it answers

[member_actions.py](member_actions.py.md) gives N, V, T, M along every frame member and
[shell_actions.py](shell_actions.py.md) the wall and slab stress resultants. This module adds what crosses from one part
of the building to another. All three methods write the same tables.

| Design question | Table (`<prefix>_….csv`) | Columns to use |
|---|---|---|
| FVD sizing: force, stroke, velocity | `Brace_Damper_Demand` | `N_kN`, `design_elongation_m`, `design_pseudo_velocity_m_per_s` |
| Outrigger, belt and cap braces | `Brace_Damper_Demand`, `Joint_Transfer` | `N_kN`, `horizontal_X_kN`, `horizontal_Y_kN`, `vertical_kN` |
| Confined beam and column | `Member_Actions` | N with both moments and shears at five stations |
| Confined shear wall (pier, boundary element) | `Wall_Pier_Actions` | `N_kN`, `V_inplane_kN`, `M_inplane_kNm`, `end_i_stress_MPa`, `end_j_stress_MPa` |
| Wall with openings, pier and spandrel | `Wall_Pier_Actions`, `Coupling_Beam_Actions` | wall lines P1.1.. either side of an opening and the lintel over it |
| Coupling beam in the lintel | `Coupling_Beam_Actions` | V, M, N at both faces and mid-span, `design_rotation_rad` |
| Rigid diaphragm action | `Diaphragm_Transfer`, `Storey_Family_Actions` | force each floor passes to columns, walls and braces |
| Slab self-weight to beam, column, wall, brace | `Floor_Load_Path`; gravity also `Load_Path_By_Source`, `Load_Path_Summary` | `Fz_kN` by joint type and by load source |
| Node to node, element to element | `Joint_Transfer` | net force of every element family at each joint |

`<prefix>_Component_Transfer_Index.json` lists the files, the sign rules, the peaks, the balance checks and this coverage
table. `<prefix>_Response_State.npz` keeps the state itself (node displacements, applied loads, reactions and element end
forces), so another quantity can be extracted without a new analysis. MRSM keeps `<prefix>_Modal_Component_Values.npz`
instead: the signed value of every channel in every mode, for combining actions that act together.

Both OpenSees Studio editions list the files with the run. **Diagrams…** draws every table but the joint table over the
building height (`component_figure`).

## Method

Every value is a linear function of the element end forces **f**, the node displacements **u** and the applied loads
**p** of one solved state. `build_plan` writes that linear map once from the model geometry; `evaluate` applies it. The
gravity state, the ESM increment, each mode and each time step therefore pass through the same equations.

- **Storey cut.** The force of the part above on the part below is the sum of the end forces of the elements just above
  (BOTTOM) or just below (TOP) the level: F = Σ fᵢ, M = Σ (mᵢ + rᵢ × fᵢ). Statics, no model assumption.
- **Diaphragm transfer.** T = V(below the floor) − V(above the floor) for each vertical family. The sum over the families
  equals the load applied at the floor.
- **Pier.** The same cut over the wall shells of one pier (P1.. as in ETABS) or one planar wall line (P1.1..). End stress
  σ = N/A ± M c / I on the gross rectangle of the wall line.
- **Coupling beam.** V, M, N from the panel end forces at the faces and at mid-span. Chord rotation
  θ = (u_z,right − u_z,left)/l_n; elastic rotation = θ − mean rotation of the two end sections, the definition used by
  [launcher 44](../validation/coupled_wall.py.md).
- **Brace.** Elongation = (u_j − u_i)·e. The pseudo-velocity is ω × elongation: ESM uses ω = 2π/T₁ of the design period,
  MRSM combines ω_i × elongation_i of the modes by CQC (Wilson, Der Kiureghian and Bayo 1981, pp. 187–192,
  [doi:10.1002/eqe.4290090207](https://doi.org/10.1002/eqe.4290090207)).
- **Joint and floor load path.** At each joint, the net force of each element family, the applied load, the diaphragm
  constraint and the reaction add to zero. The floor table adds the joints of one floor that carry the same type of
  support (column, wall, lintel, brace, beam or slab only).
- **Load path by source (gravity).** Each load source (slab self-weight, finish, live, …) is applied again as an increment
  on the gravity-loaded structure with the gravity tangent, and removed. The increments add up to the solved state.

Design columns include the NBC 105:2025 displacement factors: R_μ at ULS (§5.5.1, p. 36) and, for ESM only, k_d (§6.5,
Table 6-1, p. 39). MRSM forces carry the §7.5 scale (p. 41); displacements, rotations and velocities do not.

- **Wall end strain (time histories).** Vertical strain at both ends of a wall line over the storey and over its lowest panel, and the
  storey shear strain, from nodal displacements. The panel value is an average over the panel height, not the strain of a fibre.
- `E_SFI_MVLEM_3D` returns its nodes in its own order; walls are therefore matched by their set of nodes.

## Checks written with every run

`balance_checks` in the index: residual of every free joint, storey cut minus the load above it, floor transfer minus the
load at the floor, elements left out. For V156 (source mesh and 1 m) the largest residuals are 1e-7 kN or less against a
cut of 285,000 kN; see
[component results of V156](../../../validation/20261222_COMPONENT_LOAD_TRANSFER_V156.md).

For MRSM the index gives the largest closure of any single mode. It is not zero: modal member forces are recovered from
the modal displacement alone, so the modal cut differs from the modal inertia by the P-Delta storey shear (V156: up to
1.4 % in X and 2.7 % in Y of the largest modal cut).

## Limits

- MRSM values are separate positive CQC envelopes. Rows of a joint or floor do not add to zero, and peaks do not occur
  together. Use the modal archive to combine N with M.
- The rigid diaphragm constraint moves in-plane force between walls, columns and trusses without any slab stress. The
  transfer is reported; the slab stress it causes is not. NBC 105:2025 §2.2.4 D (p. 14) and §1.3 (definitions 22 and 29,
  p. 3) give the diaphragm checks; a semi-rigid floor is needed where the transfer is large (outrigger, belt and cap floors).
- A pseudo-velocity is a screening value for a damper. Final FVD velocities come from the nonlinear time history.
- Pier end stress is linear elastic on the gross section, without gravity in the ESM and MRSM files.
- One case at a time: gravity and seismic actions are combined later (NBC 105:2025 §3.6, p. 19–20).

## Tests

`tests/test_component_transfer.py` solves a two-storey building with a coupled wall, slabs, frames and a brace in
OpenSees and checks: storey cuts against the applied loads and reactions, every joint and floor group, pier statics and
end stress, the lintel free body, N = EA/L × elongation, load sources adding up to the gravity state, the MRSM scale, the
height diagrams, and that the module loads its helpers from this repository when an older runtime copy is on the path.

[Source module index](../../00_SOURCE_GUIDE_INDEX.md)
