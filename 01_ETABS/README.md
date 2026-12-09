# 01 — ETABS-only tasks

**Import boundary:** native CSI ETABS OAPI and Windows COM belong here or in a future `src/etabs_adapter/`. An OpenSees solver module must not import this adapter.

**Existing canonical code (do not duplicate):** `components/inputs/project_workbooks.py` (project workbooks), `components/validation/etabs_native_quantity_tables.py` (ETABS tables), `components/validation/etabs_eq_pdelta_native_extract.py` (EQX/EQY results), `OpenSees_Project_Inputs_V123.py` (compatibility facade), `tools/ETABS_EQX_EQY_PDELTA_EXPORT.py` (read-only saved evidence). The ETABS conversion portion of `components/model/assembly.py` is *mixed responsibility*, not yet moved.

**Workflow:** read original EDB/assignment tables with source hashes -> audit geometry, offsets, self-weight, mass, load patterns and effective stiffness -> export documented neutral input -> compare native result tables. **Never mutate the original EDB**.

## Find the output for one export

- Use [03 Organize ETABS export](../03_ORGANIZE_ETABS_EXPORT.py) to create byte-verified categorized copies of eligible flat artifacts.
- Use [04 Audit export folders](../04_AUDIT_EXPORT_FOLDERS.py) to report missing copies, ownership issues, and conflicts. Add `--mirror` to create verified copies before the audit.

Both launchers refresh `<export>/01_ETABS_EXPORT/00_MANIFEST/analysis_stage_index.json` after publishing their reports. Under `ETABS_EXPORT`, `output_folders` lists the existing source mirror categories, `00_MANIFEST`, and the local `FOLDER_AUDITS` directory. Paths are relative to the selected export. Module 04 compares original and mirror SHA-256 values by default. With `--skip-hash`, the audit skips those comparisons. Copy verification in `--mirror` still runs independently. Native source identity and engineering acceptance require their own evidence.

## Hand off a completed transfer to OpenSeesPy

The current launcher is [Module 31](../31_DIRECT_EXISTING_NLTHA.py), with stable ID `direct_existing_nltha`. The program guide and saved evidence use the historical Stage 38 label. The workflow dispatcher accepts the historical filename. [Launcher registry](../components/shared/workflow_registry.py)

1. Keep the worker's `01_ETABS_EXPORT/00_MANIFEST/IMPORT_COMPLETION.json` with the six assembled source files at the transfer root. Module 31 checks the receipt against the selected assembly report. An unfinished import or mismatched report stops the run before solver startup. Historical exports without the receipt retain their existing source checks. [Worker and source handoff](../docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#transfer-the-reference-model-once)
2. Select the transfer root as `--model-folder` and `--output-dir` to create a fresh managed run. Use the registered Kobe A/B pair and the actual source variant for `--check-only`. For a new native attempt, run the separate 1 s diagnostic and review its evidence before starting the full record in another fresh case. OpenSeesPy performs gravity, modal checks and the separate XY/YX integrations. [Windows commands](../docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#run-openseespy-on-the-transferred-model)
3. With `--response-package auto`, both accepted endpoints for the requested scope must verify before the archive appears in `07_EXPORT_ZIP` beside `02_RESULTS`. The managed case manifest records the source EDB digest when the worker receipt verifies. Use the thesis index for the full-run status, the separate FNA envelopes and the conventional/FVD/BRB evidence. [Thesis evidence index](../docs/00_THESIS_DELIVERY_INDEX.md) · [Literature and source scope](../docs/validation/20261207_COMPONENT_LITERATURE_INTEGRATION.md)

[Output review checkpoint](../engineering/agent_edits/2026-12-06/01-etabs-output-index.json)

[Beginner instructions](../engineering/topics/ETABS.md) · [program index](../docs/programs/00_PROGRAM_INDEX.md) · [validation gates](../engineering/rules/ENGINEERING_GATES.md)

**Spyder gravity rebuild fix:** [No-argument GUI selector, original ETABS native workbook requirements and 32-support rerun instructions](../docs/review/20261109_GRAVITY_CLEAR_BEAM_ESM_NATIVE_REMEDIATION.md#spyder-2026-11-10--no-argument-rebuild-procedure). Select the NEW source export folder; do not rerun the old gross-beam model.
