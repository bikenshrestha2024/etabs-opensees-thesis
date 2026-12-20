# engineering/proposals/fvd_optimization_study/FVD_STUDY_STOREY3_FIRST.json

**Source:** [engineering/proposals/fvd_optimization_study/FVD_STUDY_STOREY3_FIRST.json](../../../../../../engineering/proposals/fvd_optimization_study/FVD_STUDY_STOREY3_FIRST.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** e8e29a19bd809fecdfe50198d68126bff8f48dfef7b120a1df3c7ac621de05d4
**Size:** 1735 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.study_id | str |
| $.status | str |
| $.purpose | str |
| $.ground_motion | str |
| $.runs | array |
| $.runs[] | object |
| $.runs[].id | str |
| $.runs[].lot | str |
| $.runs[].citation_contains | str |
| $.runs[].expected_device_count | integer |
| $.runs[].requires | array |
| $.runs[].requires[] | array(empty) |
| $.runs[].alpha | number |
| $.runs[].levels | array |
| $.runs[].levels[] | integer |
| $.runs[].notes | str |
| $.confounders | array |
| $.confounders[] | str |
| $.next_steps_after_R2 | str |
| $.acceptance | str |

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

[All JSON files](../../../../00_ALL_JSON_FILES.md) · [Research citations](../../../../../00_RESEARCH_REFERENCES.md)
