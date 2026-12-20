# engineering/lot_scenarios/storey3/VERIFICATION.json

**Source:** [engineering/lot_scenarios/storey3/VERIFICATION.json](../../../../../../engineering/lot_scenarios/storey3/VERIFICATION.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** 3b6de9dde862665b587beb8a4eda84b334e2b13b4eccf9c9bb5ce433e6b67458
**Size:** 1220 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.source_model | str |
| $.source_workbook | str |
| $.verification | object |
| $.verification.matches | boolean |
| $.verification.missing_in_model | array |
| $.verification.missing_in_model[] | array(empty) |
| $.verification.extra_in_model | array |
| $.verification.extra_in_model[] | array(empty) |
| $.verification.model_level_counts | array |
| $.verification.model_level_counts[] | integer |
| $.verification.workbook_stories | object |
| $.verification.workbook_stories.Story25 | integer |
| $.verification.workbook_stories.Story3 | integer |
| $.roles | object |
| $.roles.CO | integer |
| $.roles.BT | integer |
| $.roles.CT | integer |
| $.placement | object |
| $.placement.eta | number |
| $.placement.damped_range | array |
| $.placement.damped_range[] | number |
| $.placement.conventional_range | array |
| $.placement.conventional_range[] | number |
| $.placement.inside_damped_range | boolean |
| $.placement.inside_conventional_range | boolean |
| $.readiness | object |
| $.readiness.CONVENTIONAL | object |
| $.readiness.CONVENTIONAL.ready | boolean |
| $.readiness.CONVENTIONAL.missing | array |
| $.readiness.CONVENTIONAL.missing[] | array(empty) |
| $.readiness.CONVENTIONAL.weight_reviewed | boolean |
| $.readiness.FVD | object |
| $.readiness.FVD.ready | boolean |
| $.readiness.FVD.missing | array |
| $.readiness.FVD.missing[] | str |
| $.readiness.FVD.weight_reviewed | boolean |
| $.readiness.BRB | object |
| $.readiness.BRB.ready | boolean |
| $.readiness.BRB.missing | array |
| $.readiness.BRB.missing[] | str |
| $.readiness.BRB.weight_reviewed | boolean |
| $.status | str |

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
