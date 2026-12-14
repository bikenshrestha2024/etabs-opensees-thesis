# Case analysis review workbook

Select an export in **01 Main GUI → Export all case JSON to Excel** or run the following command from the repository root.

```powershell
python -m components.model.case_review_workbook CASE_FOLDER CASE_REVIEW.xlsx
```

The workbook inventories every discovered loose JSON file and every JSON member of the case ZIP and RAR files. RAR access requires a tar implementation that can read RAR. File names are case-relative and archive member paths are recorded separately. Each distinct byte sequence has its own SHA-256, with all observed locations under the same export ID. The **Review** sheet records when the snapshot started in UTC. Each file is read and hashed at the time of inspection, so a workbook of a running case is a collection of per-file snapshots. Refresh it after the solver stops for final run evidence.

Use **JSON source paths** to filter by file, stage or run, **JSON index** for the hash and parse status, and **JSON sheet ranges** to find every data band. The data tabs show each value or group of records at a JSON Pointer. Rows with multiple parts can be joined in part order. Use the source bytes to verify numeric precision, syntax or original formatting. Invalid JSON and archive read errors are retained in the index.

The area sheets read native properties from the ETABS area audit and geometry from the serialized assembly. **Area mesh** shows baseline solver tags in assembly order. If the saved runtime map exists, the workbook compares each baseline tag with the recorded object mapping. Without that map, the workbook still lists the assembled geometry and leaves the map check blank. The coupling-beam tab identifies registered opening lintels from the [ETABS geometry confirmation](../../../validation/20261211_LINTEL_WALL_PANELS_ETABS_CONFIRMATION.md). The lintel IDs also appear in the wall tab because ETABS models them as wall objects. Check run-specific tags, reinforcement, anchorage and wall-pier force transfer before changing the element formulation. The [verified literature intake](../../../validation/20261212_COUPLING_BEAM_INTAKE.md) documents the cyclic comparison candidates.

Storey review shows cumulative elevation and individual rise. Values such as `94.99999999999999` display as 95 m, while the original CSV text stays visible beside the rounded fields. The solver reads its usual source coordinates.

The material tabs join the case-specific draft cards and saved run assignments to the [printed source value register](../sections/verified_source_values.py.md). See the [wall material review guide](../nonlinear_time_history/wall_material_review.py.md) for the units, conversion and limits.
