# member_actions.py — frame axial, shear, torsion and moment for ESM and MRSM

**Python source:** [components/shared/member_actions.py](../../../../components/shared/member_actions.py)
**Callers:** the generated ESM case runner (`components/equivalent_static/calculation_and_gui.py`, `write_outputs`) and
`components/response_spectrum/model_analysis.py` (`run_model_spectrum`).
**Status:** solver output for comparison with later LTHA and NLTHA runs; not member design, not ETABS equivalence, not code acceptance.

## What it adds

Before this module, ESM wrote storey forces, reactions, drift and nodal displacements but no member forces. MRSM wrote
the CQC envelope of `eleForce` as raw global end-force components. Neither reported axial force, shear force, torsion and
bending moment per member along its length. This module adds them for every assembled frame element (beams, columns,
braces; solver tags `100001 + index` of `data['frames']`).

For each case three files are written next to the existing outputs:

| File | Content |
|---|---|
| `<prefix>_Member_Actions.csv` | N, Vy, Vz, T, My, Mz at stations 0, 0.25, 0.5, 0.75, 1 of each member (SFD, BMD, axial and torsion diagrams), with the member's end-equilibrium residual |
| `<prefix>_Member_Action_Peaks.csv` | per member, the largest absolute value of each action and its station |
| `<prefix>_Member_Actions_Index.json` | schema `nbc105-member-actions-v1`, model SHA-256, method, case, limit state, basis, sign convention, largest residual, peaks by category, missing members |

Prefixes: ESM `NBC105_ESM_<case>` (for example `NBC105_ESM_ULS_X+_E0`); MRSM `<state>_<axis>_<E0|Eplus|Eminus>`.

## Method

`capture_local_end_forces` reads `eleResponse(tag, 'localForce')` (12 values: N, Vy, Vz, T, My, Mz at end i, then end j)
after checking the element's end nodes against the frame record. `section_actions` gives the internal actions at a station
x from end i, from equilibrium of the segment with no load inside the span:

```text
N(x) = -N_i (tension positive)   Vy(x) = -Vy_i   Vz(x) = -Vz_i   T(x) = -T_i
My(x) = -My_i - x Vz_i           Mz(x) = -Mz_i + x Vy_i
```

The no-span-load condition holds for the seismic increments used here:

- **ESM:** the local forces are captured after the gravity state is frozen (`loadConst`) and again after the NBC floor
  forces, so the difference carries only nodal loads. The values are signed NBC design forces (not amplified by kd or R_mu).
- **MRSM:** each mode's local forces are taken as the difference from the zero-ordinate state, with the sign of the
  modal ordinate. The station values are combined by CQC (`cqc_envelope`, the same correlation matrix as the existing CQC)
  and multiplied by the NBC §7.5 force scale. Each station and component is an independent positive envelope, not a
  simultaneous state.

`end_residuals` checks the condition member by member: the internal actions carried to end j must equal the end-j forces.
MRSM reports the largest modal residual of each member. ESM uses the PDelta transformation with the gravity axial force,
so its residual includes that geometric term.

## Measured on V156 (scratch copy, historical mesh, PHYSICAL_32, SEISMIC_SOURCE, ULS)

MRSM X, centred (30 modes, UX 92.6 %): 3,862 frames reported, none missing; largest end-equilibrium residual 3.4e-13.
Peaks: columns N 4,632 kN, Vz 341 kN, My 1,373 kN m; beams Vz 126 kN, My 643 kN m, T 20.7 kN m; braces N 1,775 kN.
Beam axial force is zero because the beams lie in the rigid diaphragms. Column torsion is below 1e-8 kN m in the centred
X case. Member recovery added about 3 s to a 17 s modal force-recovery stage.

## Limits

- Frame elements only. Wall shells are reported through support reactions and the wall pier cuts of launcher 44.
- Local y and z are the OpenSees element axes from each frame's `basis` (`vecxz` is in the member record); they are not
  relabelled as ETABS axes 2 and 3.
- Joint offsets, when a comparison preset adds them, are not subtracted from the station length.
- Gravity actions are not added. NBC §3.6 combinations are formed separately.

## Tests

`tests/test_member_actions.py`: a cantilever in OpenSeesPy with axial, both transverse loads and torque against statics;
missing element and wrong end-node handling; CQC reducing to SRSS (identity) and the absolute sum (all ones); file output.

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)
