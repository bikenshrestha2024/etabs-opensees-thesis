# engineering/model_candidates/wall_pier_spandrel_labels_etabs.json

**Source:** [engineering/model_candidates/wall_pier_spandrel_labels_etabs.json](../../../../../engineering/model_candidates/wall_pier_spandrel_labels_etabs.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** 5416ee60458fe6977a967ae3218805ee20ed277fb73cea714907398b65fdc1f5
**Size:** 38705 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.purpose | str |
| $.source_workbook | str |
| $.source_sha256 | str |
| $.tables | array |
| $.tables[] | str |
| $.defined_pier_labels | array |
| $.defined_pier_labels[] | str |
| $.defined_spandrel_labels | array |
| $.defined_spandrel_labels[] | str |
| $.objects | array |
| $.objects[] | object |
| $.objects[].id | str |
| $.objects[].story | str |
| $.objects[].bay | str |
| $.objects[].kind | str |
| $.objects[].label | str |

## Interpretation and provenance

- Source of truth: the original JSON file at the path above. This generated reference never changes original data.
- This is an OBSERVED FIELD INVENTORY, not a formal JSON Schema or proof every nested record has identical keys.
- Original units, code edition, specimen/ETABS source, record ID, solver version and experimental status must be checked within the source file or linked manifest.
- A value without documented units/source must be classified UNVERIFIED, not automatically assumed kN-m-s.
- For historical outputs do not use to populate current run configuration or calibrated material parameters.
- Material/source specimens are not project-approved RC bar schedules or manufacturer-qualified dampers.
- External data may be private. This script runs offline and does not upload file contents.

## Validation requirements

- Confirm valid UTF-8 JSON and expected field/type/units against the producing program.
- Verify hashes, compare input and output manifests, and preserve experiment/case identity.
- For nonlinear runs check G00–G10 acceptance gates and explicit failure/incomplete statuses.

[All JSON files](../../../00_ALL_JSON_FILES.md) · [Research citations](../../../../00_RESEARCH_REFERENCES.md)
