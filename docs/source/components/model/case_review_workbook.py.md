# Case analysis review workbook

Select an export in **01 Main GUI → Export all case JSON to Excel** or run the following command from the repository root.

```powershell
python -m components.model.case_review_workbook CASE_FOLDER CASE_REVIEW.xlsx
```

The workbook inventories every discovered loose JSON file and every JSON member of the case ZIP and RAR files. RAR access requires a tar implementation that can read RAR. File names are case-relative and archive member paths are recorded separately. Each distinct byte sequence has its own SHA-256, with all observed locations under the same export ID. Each file is read and hashed at the time of inspection, so a workbook of a running case is a collection of per-file snapshots. Refresh it after the solver stops for final run evidence.

Use **JSON source paths** to filter by file, stage or run, **JSON index** for the hash and parse status, and **JSON sheet ranges** to find every data band. The data tabs show each value or group of records at a JSON Pointer. Rows with multiple parts can be joined in part order. Use the source bytes to verify numeric precision, syntax or original formatting. Invalid JSON and archive read errors are retained in the index.

The three area sheets read native properties from the ETABS area audit and reconcile each with the assembled shell and its solver tag in the saved map. The coupling-beam tab identifies registered opening lintels from the [ETABS geometry confirmation](../../../validation/20261211_LINTEL_WALL_PANELS_ETABS_CONFIRMATION.md). Both tabs expose the wall IDs because the lintels are still wall objects in ETABS. Candidate status establishes the opening geometry and mesh association. Check reinforcement, anchorage and wall-pier force transfer before changing the element formulation. The [verified literature intake](../../../validation/20261212_COUPLING_BEAM_INTAKE.md) documents the cyclic comparison candidates.

Storey review shows cumulative elevation and individual rise. Values such as `94.99999999999999` display as 95 m, while the original CSV text stays visible beside the rounded fields. The solver reads its usual source coordinates.

The material tabs join the case-specific draft cards and saved run assignments to the [printed source value register](../sections/verified_source_values.py.md). See the [wall material review guide](../nonlinear_time_history/wall_material_review.py.md) for the units, conversion and limits.

## Debug NLTHA inputs and results

[Module 31](../nonlinear_time_history/direct_existing_model.py.md) writes `NLTHA_JSON_Review.xlsx` after saving a run outcome. To review older runs, a matrix of configurations, a folder of diagnostics or one file, choose a **new** workbook name and run one of these commands from the repository root.

```powershell
python -m components.model.case_review_workbook --nltha "RUN/02_RESULTS" "RUN/03_EXCEL/NLTHA_Review_02.xlsx"
python -m components.model.case_review_workbook --nltha "configs" "Matrix_Inputs.xlsx"
python -m components.model.case_review_workbook --nltha "XY/Case_Summary.json" "XY_Summary.xlsx"
```

1. In **Sources**, filter **Source path** to the desired run, XY or YX. Each path has its own export ID, even if files are identical. **Saved status** shows the top-level status string. **JSON read** reports parsing only. Inspect **Read error** for unreadable files, invalid syntax, duplicate keys or nonfinite constants.
2. Follow **First data** and filter **Export ID**. Find a **JSON pointer** such as `/failed_reason` or `/completion_gate/accepted_states`. [RFC 6901 §3](https://www.rfc-editor.org/rfc/rfc6901#section-3) uses a blank root, zero-based array indices, `~1` for slash and `~0` for tilde. Empty arrays, objects and nulls retain distinct types.
3. Check **JSON fragment** for the exact numeric token. **Value** is a filtering aid. Long numbers remain text and XML-incompatible characters use JSON escapes. Join fragments by **Part** across data tabs for long values. Pointers longer than 15,000 characters also split. The SHA-256 identifies the bytes read from each file. A live folder can change during a scan.
4. Record proposed changes against the source path, SHA-256 and pointer. Apply reviewed changes to a separate input copy, repeat the relevant preflight, and generate a fresh workbook. Excel edits never feed into the solver. Keep these files private because the values may include local paths and project details.

`export_nltha_review(source, destination)` scans loose JSON recursively. Nested `isolated_model` copies are excluded. Select one explicitly to inspect staged input, or use the whole-case export above for archived members. The writer streams data tabs, loading each JSON document in memory. Large models can take time. The [output contract](../inputs/output_contract.py.md) rejects existing workbooks and linked paths. Use a portable filename starting with a letter or digit and containing only letters, digits, underscores, dots or hyphens.

Readback regressions in `tests/test_case_review_workbook.py` cover field types, literal formulas, errors, precision, pagination, hashes and output protection.
