# wall_validation_sources/SOURCE_MANIFEST.json

**Source:** [wall_validation_sources/SOURCE_MANIFEST.json](../../../../wall_validation_sources/SOURCE_MANIFEST.json)
**Classification:** FILE_PROVENANCE_MANIFEST
**SHA-256 (source bytes):** 4938b6fd3f74a2da0c9cfbbfa24f614cadad9f507f4560c90ddd1c6d96c49e3b
**Size:** 2064 bytes
**Root JSON type:** array
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $[] | object |
| $[].file | str |
| $[].sha256 | str |
| $[].source | str |
| $[].retrieved | str |
| $[].attribution | str |
| $[].scope | str |
| $[].upstream_revision | str |
| $[].upstream_sha256 | str |
| $[].checkout_lf_sha256 | str |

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
