# LITERATURE/Components/VALUE_SOURCE_LOCATION_CHECKS.json

**Source:** [LITERATURE/Components/VALUE_SOURCE_LOCATION_CHECKS.json](../../../../../LITERATURE/Components/VALUE_SOURCE_LOCATION_CHECKS.json)
**Classification:** ETABS_MODEL_OR_SOURCE_METADATA
**SHA-256 (source bytes):** d5c0afe98ffd314ce1995fa0cdb7feaa428618ddd389fc3ee5528486650d05f9
**Size:** 7564 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.printed_pages | str |
| $.pdf_pages | str |
| $.patterns | str |
| $.rows | array |
| $.rows[] | object |
| $.rows[].key_pattern | str |
| $.rows[].source_id | str |
| $.rows[].printed_page | str |
| $.rows[].pdf_page | str |
| $.rows[].locator | str |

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
