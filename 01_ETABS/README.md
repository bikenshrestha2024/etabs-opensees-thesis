# 01 — ETABS-only tasks

**Import boundary:** native CSI ETABS OAPI and Windows COM belong here or in a future `src/etabs_adapter/`. An OpenSees solver module must not import this adapter.

**Existing canonical code (do not duplicate):** `components/inputs/project_workbooks.py` (project workbooks), `components/validation/etabs_native_quantity_tables.py` (ETABS tables), `components/validation/etabs_eq_pdelta_native_extract.py` (EQX/EQY results), `OpenSees_Project_Inputs_V123.py` (compatibility facade), `tools/ETABS_EQX_EQY_PDELTA_EXPORT.py` (read-only saved evidence). The ETABS conversion portion of `components/model/assembly.py` is *mixed responsibility*, not yet moved.

**Workflow:** read original EDB/assignment tables with source hashes -> audit geometry, offsets, self-weight, mass, load patterns and effective stiffness -> export documented neutral input -> compare native result tables. **Never mutate the original EDB**.

## Find the output for one export

- Use [03 Organize ETABS export](../03_ORGANIZE_ETABS_EXPORT.py) to create byte-verified categorized copies of eligible flat artifacts.
- Use [04 Audit export folders](../04_AUDIT_EXPORT_FOLDERS.py) to report missing copies, ownership issues, and conflicts. Add `--mirror` to create verified copies before the audit.

Both launchers refresh `<export>/01_ETABS_EXPORT/00_MANIFEST/analysis_stage_index.json` after publishing their reports. Under `ETABS_EXPORT`, `output_folders` lists the existing source mirror categories, `00_MANIFEST`, and the local `FOLDER_AUDITS` directory. Paths are relative to the selected export. The index records folder presence and the audit reports copy integrity. Native source identity and engineering acceptance require their own evidence.

[Output review checkpoint](../engineering/agent_edits/2026-12-06/01-etabs-output-index.json)

[Beginner instructions](../engineering/topics/ETABS.md) · [program index](../docs/programs/00_PROGRAM_INDEX.md) · [validation gates](../engineering/rules/ENGINEERING_GATES.md)

**Spyder gravity rebuild fix:** [No-argument GUI selector, original ETABS native workbook requirements and 32-support rerun instructions](../docs/review/20261109_GRAVITY_CLEAR_BEAM_ESM_NATIVE_REMEDIATION.md#spyder-2026-11-10--no-argument-rebuild-procedure). Select the NEW source export folder; do not rerun the old gross-beam model.
