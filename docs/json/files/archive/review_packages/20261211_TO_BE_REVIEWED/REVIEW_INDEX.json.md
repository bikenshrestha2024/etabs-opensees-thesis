# archive/review_packages/20261211_TO_BE_REVIEWED/REVIEW_INDEX.json

**Source:** [archive/review_packages/20261211_TO_BE_REVIEWED/REVIEW_INDEX.json](../../../../../../archive/review_packages/20261211_TO_BE_REVIEWED/REVIEW_INDEX.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** e00cb15276338d4324112836f6b98e1fa06ddc0539f6720690c6cddb3ea55bbe
**Size:** 38983 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.generated | str |
| $.status | str |
| $.items | array |
| $.items[] | object |
| $.items[].id | str |
| $.items[].group | str |
| $.items[].name | str |
| $.items[].what | str |
| $.items[].how | str |
| $.items[].where | str |
| $.items[].when | str |
| $.items[].why | str |
| $.items[].whose | str |
| $.items[].values | str |
| $.items[].check | str |
| $.items[].file | str |
| $.items[].sha256_16 | str |
| $.items[].folder | str |
| $.items[].decision | str |
| $.items[].reviewer_comment | str |
| $.fvd_devices | array |
| $.fvd_devices[] | object |
| $.fvd_devices[].source_frame | str |
| $.fvd_devices[].screen_direction | str |
| $.fvd_devices[].target | str |
| $.fvd_devices[].Cd_kN_s_per_m | number |
| $.fvd_devices[].K_kN_per_m | number |
| $.fvd_devices[].alpha | number |
| $.fvd_devices[].citation | str |
| $.fvd_devices[].status | str |
| $.fvd_devices[].0.5s peak force XY kN | number |
| $.fvd_devices[].0.5s peak vel XY m/s | number |
| $.fvd_devices[].0.5s peak force YX kN | number |
| $.fvd_devices[].0.5s peak vel YX m/s | number |
| $.fvd_devices[].decision | str |
| $.fvd_devices[].reviewer_comment | str |
| $.run_results | array |
| $.run_results[] | object |
| $.run_results[].event | str |
| $.run_results[].run | str |
| $.run_results[].orientations | str |
| $.run_results[].status | str |
| $.run_results[].note | str |
| $.open_items | array |
| $.open_items[] | object |
| $.open_items[].item | str |
| $.open_items[].state | str |
| $.open_items[].needed | str |
| $.open_items[].status | str |
| $.figures | array |
| $.figures[] | str |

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
