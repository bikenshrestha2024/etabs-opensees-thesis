# LITERATURE/ELSEVIER_READING_LIST.json

**Source:** [LITERATURE/ELSEVIER_READING_LIST.json](../../../../LITERATURE/ELSEVIER_READING_LIST.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** c868e1d18083fa69db112890103955a3f83389186d651cefdc4f08251c2e20da
**Size:** 56990 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.open_topics | array |
| $.open_topics[] | object |
| $.open_topics[].needed_for | str |
| $.open_topics[].search_hint | str |
| $.open_topics[].topic | str |
| $.rows | array |
| $.rows[] | object |
| $.rows[].Access_note | str |
| $.rows[].Action | str |
| $.rows[].Authors | str |
| $.rows[].Code_files | str |
| $.rows[].Code_status | str |
| $.rows[].DOI | str |
| $.rows[].Date | str |
| $.rows[].ID | str |
| $.rows[].Journal | str |
| $.rows[].Needed_for | str |
| $.rows[].Priority | str |
| $.rows[].Reading_note | str |
| $.rows[].ScienceDirect_link | str |
| $.rows[].Title | str |
| $.rows[].Topic | str |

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
