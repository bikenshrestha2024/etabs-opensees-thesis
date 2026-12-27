# NBC 105:2025 linear support reaction combinations

After each [wipeAnalysis](https://openseespydoc.readthedocs.io/en/latest/src/wipeAnalysis.html) the MRSM basis explicitly selects [UmfPack sparse storage](https://openseespydoc.readthedocs.io/en/latest/src/UmfPack.html) before calling PythonSparse. The previous implicit profile system requested 753,806,517 doubles for a 39,090-equation SLS case, approximately 5.62 GiB just for the coefficient array. This storage choice leaves the eigen solver, requested modes, participation checks, CQC, missing mass, acceleration inputs and design limits unchanged.

[Source](../../../../components/nbc105/linear_foundation_combinations.py)

## Native RC frame actions

The same OpenSees solutions now read the 12 local resisting-force ordinates
of each beam and column segment. The signed static and ESM result
`Native_Member_Actions.csv` contains concurrent (P,V_y,V_z,T,M_y,M_z)
at both ends. It preserves the source frame ID, solver segment, original
station and named combination. The I resisting force is negated and the
J resisting force is retained to express both limits on the same face.
Piecewise diagrams apply to this nodal-load assembly. At shared stations,
the two adjacent cuts retain the point-load discontinuity.

The `Native_Member_Component_Envelopes.csv` result separately applies the
existing CQC, residual-rigid-mode and NBC base-shear scaling to every
member-force ordinate. Component-wise maxima are unsuitable as a single
concurrent axial–shear–moment tuple or a physical moment diagram.
A normalized direct modal inertia solve checks a recovered modal member
vector before case publication. A signed direct solve independently
checks the ESM combination superposition.

In the converter Results window, **Diagrams…** plots one source
frame. Both Studio editions expose the same action CSV in the existing
Results viewer. Select `Native_Member_Actions.csv` to use **Diagrams…**
on a signed case. The MRSM file is a component envelope table.

These files supply native demand inputs. Source load-case eligibility,
capacity design shear, biaxial interaction and joint anchorage checks are
additional design evidence. Use `--esm-only` or `--mrsm-only` to rerun one
method without republishing the other.

[NBC 105:2025 §§3.2, 3.6, 5.6, 6–7](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf) ·
[OpenSees local and global element force responses](https://opensees.github.io/OpenSeesDocumentation/user/manual/output/ElementRecorder.html)

Run the source-verified ULS model with OpenSeesPy.

```text
python -m components.nbc105.linear_foundation_combinations "<converted export>" "<fresh output folder>" --modes 48 --publish
```

The solver uses the same first-order elastic stiffness and seismic mass for
the independently factored gravity loads, signed ESM and modal response.
The source model, configuration, EDB and story weights are recorded by hash.
The 32 supported nodes are checked against the physical foundation contract.
The remaining 44 base wall mesh points remain in the wall geometry with no
individual ground restraint. This solve checks six-component equilibrium
at the physical supports and one independently solved ESM combination.

MRSM combines directional modal reactions using 5% damped CQC. The report
records the recovered modes, translational mass fractions and residual
rigid correction. The rigid residual approximates the omitted modal subspace
at the design spectrum ordinate corresponding to 33 Hz. Global reactions
and moments about the model origin are summed in each mode before CQC.
Each directional force basis is scaled by §7.5 before combining it with
the gravity terms. MRSM reports each response component's extrema separately.

Each numerical case receives a CSV table, the coefficients used and a
source receipt. With `--publish`, the GUI's saved run list and the linked
Studio Analysis and Results controls read the same case snapshots. The
local working folder also has one aggregate table per method. Conditional
loads and any unresolved vertical response remain in the schedule. Use a
matching converted service-load model for SLS. Review §3.2.1 before using
an ESM result for design. Source wall restraint equivalence, stiffness,
site classification and separate P-Delta checks remain design review items.

[NBC 105:2025 §§3.2, 3.6, 4.3 and 7](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf)

**Single-source NBC factors (2026-12-19).** The NBC 105:2025 factors this module uses (Table 5-1 seismic weight, §3.6 lambda, §3.6.2 orthogonal 0.3 and Table 3-1, as applicable) are imported from [components/nbc105/constants.py](../../../../components/nbc105/constants.py) instead of being typed here; public names, keys and values are unchanged. Printed-page locators: [CODE_VALUE_LOCATORS.csv](../../../../engineering/registry/CODE_VALUE_LOCATORS.csv).

## Wall and gravity files for design

`Native_Wall_Section_Actions.csv` holds the [section forces](wall_section_actions.py.md) of every pier and coupling beam. `Native_Member_Gravity_1.0D_0.5L.csv` holds the gravity forces for capacity shear. The [reinforcement design](reinforcement_design.py.md) reads both.

## Limit state and entered site values

`--state SLS` solves the service combinations on the SLS stiffness. It has its own published stage beside the ULS one. `--site FILE` takes `soil`, `Z`, `I`, `rmu`, `omegau`, `omegas` and optional `aw_x_m2`, `aw_y_m2` for exports without a matched workbook, such as M0 to M6. The receipt records these values as `ENTERED_BY_USER`. On a damped layout the replaced steel braces are left out ([damper hosts](../model/damper_hosts.py.md)). For P-Delta see the [drift check](esm_drift_pdelta.py.md).

An export-bound [applicability record](linear_combination_schedule.py.md) can close conditional entries in the schedule. It leaves solver factors and the set of numerical cases unchanged.

## Saved mesh

Derive excluded source nodes from the saved restraint IDs outside the physical supports. Check the identities against the model or transfer plan. The historical point count is descriptive. A change to the mesh still requires its own verified model and results.

## Member forces of each mode

`modal_member_basis` returns the forces of every member for every mode, for gravity and for a unit ground acceleration. It uses the same model as the response spectrum and publishes nothing. With `legs`, the end nodes of the damper legs, it also returns the stretch of every leg in each mode and the member forces for 1 kN of tension in a leg. The model itself gets no damper. The [elastic member check](../linear_time_history/member_check.py.md) combines these forces in time.

## Coupling beam model in the receipt

`coupling_beam_basis` in the receipt says how the coupling beams of this run were modelled: `TBI` for beam elements with the stiffness of PEER Table 4-3 (printed p. 4-24), `SHELL` for wall panels. Older receipts have no entry and count as `SHELL`.
