# 12 — NBC 105 equivalent static forces

**Current launcher:** [`22_EQUIVALENT_STATIC.py`](../../22_EQUIVALENT_STATIC.py)  
**Historical command:** `python tools/run_workflow.py 05_EQUIVALENT_STATIC.py` (compatibility dispatcher).

## Goal
NBC 105 equivalent static forces. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `22_EQUIVALENT_STATIC.py` and run. Alternatively from the repository root invoke `python 22_EQUIVALENT_STATIC.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

ESM calculation and case files are under `03_ESM/RUNS`. Batch status and runner logs are under `03_ESM/STATUS`. Find these folders and the latest review pointers in `01_ETABS_EXPORT/00_MANIFEST/analysis_stage_index.json`. Both ESM review exporters place the expanded review under `03_ESM/REVIEW_SNAPSHOTS` and the upload ZIP under `03_ESM/07_EXPORT_ZIP`, including when reviewing a legacy case. Regenerating an intact review from unchanged evidence returns its existing workbook, manifest, and ZIP. [Combined ESM exporter](../source/components/equivalent_static/organized_exports.py.md)

The automatic review uses the selected case's runner and response files, its matching batch status, and project evidence tied to the selected source. Its manifest records identical file aliases and files omitted by the ZIP size limit. Both exporters stage their files at the destination, verify ZIP integrity, and update their locators after successful publication. If publication fails, the previous locator still points to its original package. [Automatic seismic review](../source/components/validation/seismic_review_bundle.py.md)

**Auto compare with source ETABS** resolves the EDB from the selected export's source manifest. It can reuse exact-source native evidence or use an approved case mapping for read-only ETABS extraction. For ESM, the direct API compares signed elastic displacements at mapped points and checks the gravity baseline declared by the mapping. Check the support case and mass operator displayed for the OpenSees response. A saved 76-support run stays diagnostic when the window is set to the 32-support case. Blank ETABS values in that situation indicate a blocked comparison. [ETABS comparison](../source/components/validation/etabs_comparison.py.md)

### 2026-12-06 project output verification

The reported duplicate archives represented three different review snapshots. The comparison templates progressed from 0 to 27,324 to 54,648 rows, and the latest archive included five new linked ETABS items. The last template counted previous snapshots again. A replay collecting the selected ESM run returned 27,324 rows, excluded unrelated gravity and mesh builds, and reused the same 10.4 MB ZIP from either saved folder. The 78 exact duplicates in expanded reviews were consolidated on the project drive, retaining the original paths and distinct archives.

The saved OpenSees ESM reactions identify the 76-support diagnostic configuration. The source EDB lists lateral case candidates, and its exact-source ESM case and signed-response mapping still needs review. The comparison results remain blocked for the 32-support selection.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)


## 2026-11-04 ESM Aw / period fail-closed correction

- Scaling workbook source matching uses the **portable Windows EDB stem** in `SCALING SUMMARY!B4`, not the path parser of the host OS. A known wrong EDB is excluded even if its workbook filename looks relevant. A default filename no longer bypasses this gate.
- Review both `SCALING SUMMARY!B14/B15` and the exported first-storey wall segment estimates in `NBC105_Input_Provenance_V123.xlsx`. The geometry importer now rejects **changing first-storey wall footprints with elevation**, including partial-height openings, instead of merging those projections into an overestimated automatic Aw. The geometric estimate still does not by itself verify effective pier grouping, basement H, or seismic-direction wall participation. Reconcile any mismatch with ETABS and documented NBC §5.1.2 interpretation.
- The **Use documented workbook adopted-period references** checkbox now starts **off**. A reference can be used only after explicit selection, with imported workbook Aw matching the selected directional Aw, and no unresolved conflict with the geometry estimate; this route must not be called a fresh Rayleigh calculation.
- **Both ULS and SLS:** the program now requires independently source-matched X/Y preliminary Rayleigh periods for both stiffness states. It will stop rather than silently reuse ULS periods in SLS. Where only the ULS model is available, select ULS for the audit and run the SLS modal/Rayleigh case before exporting Both. ESM ULS of a high-rise irregular building can still be a diagnostic reference only, not a permitted standalone method under §3.2.1.
- The case JSON `period_selection.selected_period_s` is written from the actual state-specific computed result, not a shared GUI display value.

Verification (synthetic only until real ETABS data are reconciled):
```powershell
python tests/verify_esm_aw_period_provenance.py
python tests/verify_nbc105_periods.py
python tests/verify_esm_input_loader.py
python tests/verify_esm_partial_input.py
python tests/verify_esm_source_selection.py
```


## 2026-12-05 — Module 22 storey-weight input integrity

Direct/manual ESM and the assembled-ledger auto-selection now reuse the same `read_story_csv` parser. Duplicate CSV headings and wrong-width rows are refused instead of silently discarding values. Rejected assembled ledgers retain the existing explicitly review-required manual fallback; source CSV bytes are never rewritten. The shared reader is also consumed by MRSM. Story-weight equations, Table 5-1 factors, Clause 6 distribution, stiffness-state isolation, period adoption, supported diagnostic cases and output routing are unchanged. This check is not ETABS mass equivalence or native solver verification. Existing blank complete-width template rows remain skippable.

## 2026-12-05 — linked Excel source-state preflight

The linked ESM action uses the existing source-state guard before source/workbook/engine selection and refuses a busy action before showing dialogs. Recheck the state after file selection before the Aw lookup and worker start. Known incompatible ULS/SLS sources and combined Both selection are blocked; the existing guard's behavior for an unknown source state is unchanged. Explicit research-reference workflows, original workbook copies, physical model, period arithmetic and response-spectrum settings remain unchanged. Isolated Python replay of the transcribed prefix: baseline 1/3 passed, proposed 3/3 passed. Production regression extracts the actual callback with mocked source selection. Native ETABS/Windows execution not verified. This completes the identified missing source-state guard from historical #15/#20, not native ESM acceptance.

## 2026-12-21 — member axial, shear, torsion and moment (SFD/BMD) per ESM case

Each ESM case now also writes `NBC105_ESM_<case>_Member_Actions.csv` (N, Vy, Vz, T, My, Mz at five stations of every
frame member), `NBC105_ESM_<case>_Member_Action_Peaks.csv` and `NBC105_ESM_<case>_Member_Actions_Index.json`, beside
the existing reactions, storey response, drift and all-node displacement tables. The values are the signed NBC design-force
increment over the frozen gravity state; gravity is combined separately. These files, the node displacements and the
storey response are registered with the run. The storey table records diaphragm Rz and the resultant torque of the
applied loads above each level about global Z. The local member tables provide the torsion diagrams.
[Studio ESM and MRSM results](OPENSEES_STUDIO.md#nbc-equivalent-static-and-response-spectrum)
The runner loads the module from this repository, so older exports run without a refreshed runtime copy.
Method, sign convention and limits: [member actions guide](../source/components/shared/member_actions.py.md). Solver
output only; member design and native ETABS comparison remain separate.

## 2026-12-21 — §5.1 Rayleigh period written by each ESM case

Each generated ESM runner now writes `NBC105_ESM_Rayleigh_Period_<case>.json`. It applies
NBC 105:2025 Eq. 5.1(1) to the case's floor forces, Table 5-1 storey weights and the
diaphragm-master displacement increments, and reports the status
`REVIEW_DESIGN_PERIOD_EXCEEDS_RAYLEIGH_5_1_ADOPTS_LESSER` when the period used is above it
(§5.1 adopts the lesser of the Rayleigh and 1.25 × empirical periods). It does not change the
period or the loads. The file is registered for both OpenSees Studio editions.
V156 result and the full clause check: `docs/validation/20261221_NBC105_ESM_MRSM_CLAUSE_CHECK.md`.

## 2026-12-21 — wall and slab shell forces per ESM case

Each ESM case also writes `NBC105_ESM_<case>_Shell_Actions.csv` and `..._Shell_Actions_Index.json`: the signed
increment, over the frozen gravity state, of each wall and slab shell's resultants (Nxx, Nyy, Nxy, Mxx, Myy, Mxy, Vxz,
Vyz), from `components/shared/shell_actions.py`. Both files are registered for the OpenSees Studio run lists.
Walls use the NBC 105:2025 Table 3-1 factor of the export (`wall_flexural_stiffness_basis`, cracked by default after a
rebuild; see `docs/source/components/model/wall_effective_stiffness.py.md`).

Wall stiffness (Table 3-1 cracked), corrected Y period (1.922 s), mesh and beam torsion checks:
`docs/validation/20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md`.

## 2026-12-22 — component demands and load transfer per ESM case

Each case also writes `NBC105_ESM_<case>_<table>.csv` for storey cuts by element family, diaphragm transfer, wall piers,
coupling beams, braces (force, elongation and pseudo-velocity for damper sizing), floor load path and joint transfer, plus
`..._Component_Transfer_Index.json` and `..._Response_State.npz`. Values are the signed increment over gravity.
Definitions, signs and limits: [component transfer guide](../source/components/shared/component_transfer.py.md).
A V156 case takes about 2.5 min instead of 34 min, with the four signed initial P-Delta checks included and the same
results: [speed and tolerance](../validation/20261222_LINEAR_SOLVER_SPEED_AND_TOLERANCE.md).
