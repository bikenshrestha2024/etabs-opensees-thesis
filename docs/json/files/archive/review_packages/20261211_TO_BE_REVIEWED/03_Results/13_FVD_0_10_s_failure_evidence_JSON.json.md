# archive/review_packages/20261211_TO_BE_REVIEWED/03_Results/13_FVD_0_10_s_failure_evidence_JSON.json

**Source:** [archive/review_packages/20261211_TO_BE_REVIEWED/03_Results/13_FVD_0_10_s_failure_evidence_JSON.json](../../../../../../../archive/review_packages/20261211_TO_BE_REVIEWED/03_Results/13_FVD_0_10_s_failure_evidence_JSON.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** 7d78bc458cc7bb027fef494c5f560337ffd39c1b6290a19d6a23faf5fa703e9a
**Size:** 2109 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.scope | str |
| $.data | object |
| $.data.XY | object |
| $.data.XY.failed_at_time_s | number |
| $.data.XY.attempt_dt_s | number |
| $.data.XY.algorithm | str |
| $.data.XY.elements_scanned | integer |
| $.data.XY.nodes_scanned | integer |
| $.data.XY.nonfinite_nodes | integer |
| $.data.XY.nonfinite_elements | integer |
| $.data.XY.nonfinite_element_tags | array |
| $.data.XY.nonfinite_element_tags[] | integer |
| $.data.XY.nonfinite_sources | array |
| $.data.XY.nonfinite_sources[] | str |
| $.data.XY.error | str |
| $.data.XY.elapsed_s | integer |
| $.data.XY.accepted_history_rows | integer |
| $.data.YX | object |
| $.data.YX.failed_at_time_s | number |
| $.data.YX.attempt_dt_s | number |
| $.data.YX.algorithm | str |
| $.data.YX.elements_scanned | integer |
| $.data.YX.nodes_scanned | integer |
| $.data.YX.nonfinite_nodes | integer |
| $.data.YX.nonfinite_elements | integer |
| $.data.YX.nonfinite_element_tags | array |
| $.data.YX.nonfinite_element_tags[] | integer |
| $.data.YX.nonfinite_sources | array |
| $.data.YX.nonfinite_sources[] | str |
| $.data.YX.error | str |
| $.data.YX.elapsed_s | integer |
| $.data.YX.accepted_history_rows | integer |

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

[All JSON files](../../../../../00_ALL_JSON_FILES.md) · [Research citations](../../../../../../00_RESEARCH_REFERENCES.md)
