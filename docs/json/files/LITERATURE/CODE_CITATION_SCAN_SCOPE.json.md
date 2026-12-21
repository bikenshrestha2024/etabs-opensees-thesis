# LITERATURE/CODE_CITATION_SCAN_SCOPE.json

**Source:** [LITERATURE/CODE_CITATION_SCAN_SCOPE.json](../../../../LITERATURE/CODE_CITATION_SCAN_SCOPE.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** 520fc6db95a857f7ca86d547366b1276ae02ba2d99e59f62cf28a622d36ca7fd
**Size:** 389 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.source | str |
| $.method | str |
| $.files_scanned | integer |
| $.reference_occurrences_with_category_expansion | integer |
| $.distinct_reference_strings | integer |
| $.unmatched_doi_count | integer |
| $.errors | array |
| $.errors[] | array(empty) |
| $.limitations | str |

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

[All JSON files](../../00_ALL_JSON_FILES.md) · [Research citations](../../../00_RESEARCH_REFERENCES.md)
