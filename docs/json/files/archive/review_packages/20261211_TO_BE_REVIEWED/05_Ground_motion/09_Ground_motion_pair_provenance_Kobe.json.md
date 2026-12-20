# archive/review_packages/20261211_TO_BE_REVIEWED/05_Ground_motion/09_Ground_motion_pair_provenance_Kobe.json

**Source:** [archive/review_packages/20261211_TO_BE_REVIEWED/05_Ground_motion/09_Ground_motion_pair_provenance_Kobe.json](../../../../../../../archive/review_packages/20261211_TO_BE_REVIEWED/05_Ground_motion/09_Ground_motion_pair_provenance_Kobe.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** 8e01fa3470d54cc7ac023c54f8aec9d412f8dc6b3b30e9bef499f5e561e4b9dd
**Size:** 1348 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.status | str |
| $.both_headers_identify_matched_outputs | boolean |
| $.source_files | array |
| $.source_files[] | object |
| $.source_files[].source_path | str |
| $.source_files[].source_sha256 | str |
| $.source_files[].export_header_identifies_seismomatch | boolean |
| $.source_files[].contains_independent_original_pair_factors | boolean |
| $.source_files[].source_unit_label | str |
| $.additional_opensees_spectral_scale | number |
| $.source_unit_conversion_required | boolean |
| $.independent_seismomatch_scale_factors_verified | boolean |
| $.nbc105_lower_of_pair_rule_verified | boolean |
| $.matching_target_formula_verified | boolean |
| $.target_period_window_coverage_verified | boolean |
| $.warning | str |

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
