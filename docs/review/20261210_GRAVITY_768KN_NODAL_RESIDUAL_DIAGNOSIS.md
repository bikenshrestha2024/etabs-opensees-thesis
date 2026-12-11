# Gravity 32-support comparison: 768 kN nodal residual and the 33,600 kN ledger gap (2026-12-10)

Status: DIAGNOSIS FROM UPLOADED EVIDENCE ONLY. No solver, ETABS or per-node ETABS table was available to the author of this note. Not engineering acceptance. Evidence: three GUI screenshots and the uploaded MESH_04 build (`MESH_BUILD_STATUS.json`, `ETABS_OpenSees_Beam_Weight_Reconciliation.json`, `OpenSees_Complete_Export_Report_V118.json`, `OpenSees_ID_and_Support_Audit.xlsx`).

## 1. The 33,600 kN gap is the live-load factor, not a missing load
* MESH_04 `configured_gravity_factors`: Live 0.3 (all dead patterns 1.0, Roof Live 0.0). Its ledger total 286,419.76 kN is therefore 1.0 D + 0.3 L.
* Unfactored area Live = 48,000 kN, so 1.0 L adds 48,000 x (1 - 0.3) = 33,600 kN: 286,419.76 + 33,600 = 320,019.76 = `full_unfactored_gravity_total_kN` (1.0 D + 1.0 L, gross beams).
* Consequence: MESH_04 `applied_gravity_kN` (286,419.76) is NOT the full 1.0D+1.0L gravity and is NOT the NBC 105 Table 5-1 weight (284,691.56 kN, different live factors). Compare ETABS "1. DL + LL" only with 320,019.76 (gross beams) or 311,367.31 (clear-length beams).

## 2. The 8,652.44 kN total gap is the beam clear-length policy (already implemented)
* 320,019.758 - 311,367.314 = 8,652.444 kN = `potential_offset_reduction_kN` of the beam reconciliation (750 beams, mean 11.5 kN, max 15.0 kN). The ETABS FZ (311,367.314 kN) equals the clear-length total to the printed digits. This is an inference from an exact number match.
* The MESH_04 build used `GROSS_SECTION_LENGTH` with `etabs_clear_weight_confirmed: false`. The repo already carries the fix: the gravity GUI rejects a gross-beam source and calls `_rebuild_verified_clear_beam` (`tools/REBUILD_VERIFIED_CLEAR_BEAM_MODEL.py`, policy `ETABS_BEAM_CLEAR_LENGTH`), which needs the native ETABS beam proof. The run that matched ETABS at 311,367.31 kN evidently used it.

## 3. The 768 kN nodal residual is NOT a beam-weight effect
* One beam's whole offset reduction is at most 15.0 kN; the two beams at a support node total at most 30.0 kN, 25 times smaller than 768.045 kN. Beam policy fixes the total, not this residual.
* Where it sits (ETABS minus OpenSees, from the screenshot; node types from the MESH_04 support audit):
  * +768.045 kN at OpenSees 8 (6,6), 13 (6,12), 64 (18,6), 69 (18,12): the four core-corner wall nodes, each touching 2 beams and 2 shear-wall shells. Equal values reflect the plan symmetry.
  * -685.923 kN at OpenSees 5 (0,12): a column.
  * Sum of absolute differences 10,072 kN over 32 pairs (about 3.2 % of 311,367 kN); the total difference is 0.000 kN, so this is a redistribution between supports.
* The active 32 supports are 18 column nodes and 14 beam/wall nodes; the other 44 wall-mesh base points are not restrained in this case.

## 4. Candidate causes (NOT yet tested) and how to separate them
1. Slab/area-load path into the core edge: area loads (Floor Finish 18,000 + Partition 18,000 + Live 48,000 kN) reach walls through the floor mesh in OpenSees but by ETABS's own tributary rule. Test: the residual at the four corners should change with floor subdivision 4, 8, 16.
2. Wall-base stiffness: with 44 of the wall-base points free, the wall acts as a deep member between 14 supports; shell formulation and mesh differ from ETABS. Test: compare the 76-support case; if the corner residual shrinks, support layout is the driver.
3. Joint-volume ownership (audit-only, not applied) shifts weight locally only by small amounts; unlikely to reach 768 kN.
The repo's verified wall-edge workflow (MESH_04/08/16 verified archives plus the native ETABS reference) is built to answer this; its three archives and reference are the inputs the first dialog reports missing.

## 5. Inputs the author could not create
* `MESH_04/08/16_Verified_Edge_Input.zip` need their own verification; the uploaded MESH_04 build is `FORMULA_WORKBOOK_CREATED_NOT_GRAVITY_VERIFIED` and cannot stand in.
* `ETABS_NATIVE_FULL_GRAVITY.json` comes from ETABS. `components/gravity/native_reference_select.py` re-labels an existing direct extraction (`etabs_gravity.json`) when its recorded identity checks all pass; it creates no ETABS value and refuses a run solved in the original EDB.

## 6. Next steps on the analyst's machine
1. Rebuild with clear-length beams if the GUI has not (it auto-prompts) and keep the native beam proof.
2. `python -m components.gravity.native_reference_select --project "D:\Thesis Opensees\ETABS 12-10-2026"`.
3. Produce the three verified edge archives, rerun the comparison, and send `Primary_32_ETABS_OpenSees_Reactions.csv` so the four corner residuals can be traced against subdivision.

## 7. Correction and cross-reference (2026-12-10, later session turn)
Section 4 was written without checking the earlier solved ablation in
`docs/validation/run_findings/GRAVITY_SUPPORT_REACTIONS_AND_RAYLEIGH_20261121.md` §8 (native OpenSeesPy 3.8.0, MESH_04, 16 solves). That record already covers this residual:

* The user's 2026-12-10 run (native modifiers, no rigid end zones, `ETABS_NONZERO_REACTION_DIAGNOSTIC`) reproduces the recorded X1 case: maximum 768.045 kN.
* Adding ETABS rigid end zones alone (X3) made the maximum WORSE: 775.2 -> 1,122.7 kN (RMS 409.5 -> 567.4). Rigid zones are therefore NOT shown to be the cause; an earlier statement in this session that they were the likely cause is withdrawn.
* The full preset `ETABS_ELASTIC_GRAVITY_COMPARISON` plus `CONTINUOUS_WALL_BASE_FIXED` with linear-edge lumping (X8) gives maximum 911.4 kN, RMS 502.1 kN. The gap is reduced from 3,041 kN (legacy), not closed.
* ETABS does not mesh straight walls (`Wall Auto Mesh` = Default x 375); the 1 m wall mesh setting does not apply. Remaining candidates there: single-element Shell-Thin walls versus a conforming MITC4 mesh, and outrigger/belt-truss load transfer (needs ETABS brace axial forces and storey-1 pier P for 1. DL + LL).

Section 4 items 1 and 2 are superseded by that record. Run recipe: finding §8.8 (rebuild with `--comparison-preset ETABS_ELASTIC_GRAVITY_COMPARISON`, then `tools/etabs_comparison_ablation.py`). The rigid end-zone switch already exists (`components/model/rigid_end_zones.py`); no new switch was written.
