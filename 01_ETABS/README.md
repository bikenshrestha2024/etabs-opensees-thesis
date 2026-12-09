# 01 — ETABS-only tasks

**Import boundary:** native CSI ETABS OAPI and Windows COM belong here or in a future `src/etabs_adapter/`. An OpenSees solver module must not import this adapter.

**Existing canonical code (do not duplicate):** `components/inputs/project_workbooks.py` (project workbooks), `components/validation/etabs_native_quantity_tables.py` (ETABS tables), `components/validation/etabs_eq_pdelta_native_extract.py` (EQX/EQY results), `OpenSees_Project_Inputs_V123.py` (compatibility facade), `tools/ETABS_EQX_EQY_PDELTA_EXPORT.py` (read-only saved evidence). The ETABS conversion portion of `components/model/assembly.py` is *mixed responsibility*, not yet moved.

**Workflow:** read original EDB/assignment tables with source hashes -> audit geometry, offsets, self-weight, mass, load patterns and effective stiffness -> export documented neutral input -> compare native result tables. **Never mutate the original EDB**.

## Find the output for one export

- Use [03 Organize ETABS export](../03_ORGANIZE_ETABS_EXPORT.py) to create byte-verified categorized copies of eligible flat artifacts.
- Use [04 Audit export folders](../04_AUDIT_EXPORT_FOLDERS.py) to report missing copies, ownership issues, and conflicts. Add `--mirror` to create verified copies before the audit.

Both launchers refresh `<export>/01_ETABS_EXPORT/00_MANIFEST/analysis_stage_index.json` after publishing their reports. Under `ETABS_EXPORT`, `output_folders` lists the existing source mirror categories, `00_MANIFEST`, and the local `FOLDER_AUDITS` directory. Paths are relative to the selected export. The index records folder presence and the audit reports copy integrity. Native source identity and engineering acceptance require their own evidence.

## Hand off a completed transfer to OpenSeesPy

> **Numbering note:** "Stage 38" below is the historical program-guide label (`docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md`). The current root launcher for the same operation is `31_DIRECT_EXISTING_NLTHA.py` (stable ID `direct_existing_nltha`); resolve any old name with `python tools/run_workflow.py --list` or `components/shared/workflow_registry.py`. Launcher numbers are navigation labels only.

1. Keep the worker's `01_ETABS_EXPORT/00_MANIFEST/IMPORT_COMPLETION.json` with the six assembled source files at the transfer root. Stage 38 checks the receipt against the selected assembly report. An unfinished import or mismatched report stops the run before solver startup. Historical exports without the receipt retain their existing source checks. [Worker and source handoff](../docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#transfer-the-reference-model-once)
2. Select that transfer root as `--model-folder` and `--output-dir` to create a fresh managed Stage 38 run. Run `--check-only` for a separate preflight case, then invoke the full analysis without `--check-only` or a trial duration. Use the registered Kobe A/B pair and the actual source variant. OpenSeesPy performs gravity, modal checks and the separate XY/YX integrations. [Stage 38 commands](../docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#run-openseespy-on-the-transferred-model)
3. With `--response-package auto`, both accepted endpoints must verify before the archive appears in `07_EXPORT_ZIP` beside `02_RESULTS`. The managed case manifest carries the source EDB digest recorded by the import worker. Use the thesis index for the current full-run status, the separate FNA envelopes and the conventional/FVD/BRB evidence. [Thesis evidence index](../docs/00_THESIS_DELIVERY_INDEX.md) · [Literature and source scope](../docs/validation/20261207_COMPONENT_LITERATURE_INTEGRATION.md)

[Output review checkpoint](../engineering/agent_edits/2026-12-06/01-etabs-output-index.json)

[Beginner instructions](../engineering/topics/ETABS.md) · [program index](../docs/programs/00_PROGRAM_INDEX.md) · [validation gates](../engineering/rules/ENGINEERING_GATES.md)

**Spyder gravity rebuild fix:** [No-argument GUI selector, original ETABS native workbook requirements and 32-support rerun instructions](../docs/review/20261109_GRAVITY_CLEAR_BEAM_ESM_NATIVE_REMEDIATION.md#spyder-2026-11-10--no-argument-rebuild-procedure). Select the NEW source export folder; do not rerun the old gross-beam model.
