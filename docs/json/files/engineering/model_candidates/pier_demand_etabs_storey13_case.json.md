# engineering/model_candidates/pier_demand_etabs_storey13_case.json

**Source:** [engineering/model_candidates/pier_demand_etabs_storey13_case.json](../../../../../engineering/model_candidates/pier_demand_etabs_storey13_case.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** d5131242d208d43e12e9f33ed4839d65d50ae1641ec2c8fd93c552628cb571a7
**Size:** 35042 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.combination_review_required | boolean |
| $.combination_review_reason | str |
| $.sections | object |
| $.sections.P1 | object |
| $.sections.P1.area_m2 | number |
| $.sections.P1.ix_m4 | number |
| $.sections.P1.iy_m4 | number |
| $.sections.P1.cx | number |
| $.sections.P1.cy | number |
| $.sections.P1.c_for_ix_m | number |
| $.sections.P1.c_for_iy_m | number |
| $.sections.P1.length_along_x_m | number |
| $.sections.P1.length_along_y_m | number |
| $.sections.P1.thickness_m | number |
| $.sections.P1.x_range | array |
| $.sections.P1.x_range[] | number |
| $.sections.P2 | object |
| $.sections.P2.area_m2 | number |
| $.sections.P2.ix_m4 | number |
| $.sections.P2.iy_m4 | number |
| $.sections.P2.cx | number |
| $.sections.P2.cy | number |
| $.sections.P2.c_for_ix_m | number |
| $.sections.P2.c_for_iy_m | number |
| $.sections.P2.length_along_x_m | number |
| $.sections.P2.length_along_y_m | number |
| $.sections.P2.thickness_m | number |
| $.sections.P2.x_range | array |
| $.sections.P2.x_range[] | number |
| $.sections.P3 | object |
| $.sections.P3.area_m2 | number |
| $.sections.P3.ix_m4 | number |
| $.sections.P3.iy_m4 | number |
| $.sections.P3.cx | number |
| $.sections.P3.cy | number |
| $.sections.P3.c_for_ix_m | number |
| $.sections.P3.c_for_iy_m | number |
| $.sections.P3.length_along_x_m | number |
| $.sections.P3.length_along_y_m | number |
| $.sections.P3.thickness_m | number |
| $.sections.P3.x_range | array |
| $.sections.P3.x_range[] | number |
| $.summary | object |
| $.summary.P1 | object |
| $.summary.P1.n_storeys | integer |
| $.summary.P1.axial_alone_above | array |
| $.summary.P1.axial_alone_above[] | str |
| $.summary.P1.both_axis_screens_above | array |
| $.summary.P1.both_axis_screens_above[] | str |
| $.summary.P1.n_either_axis_above | integer |
| $.summary.P2 | object |
| $.summary.P2.n_storeys | integer |
| $.summary.P2.axial_alone_above | array |
| $.summary.P2.axial_alone_above[] | array(empty) |
| $.summary.P2.both_axis_screens_above | array |
| $.summary.P2.both_axis_screens_above[] | str |
| $.summary.P2.n_either_axis_above | integer |
| $.summary.P3 | object |
| $.summary.P3.n_storeys | integer |
| $.summary.P3.axial_alone_above | array |
| $.summary.P3.axial_alone_above[] | str |
| $.summary.P3.both_axis_screens_above | array |
| $.summary.P3.both_axis_screens_above[] | str |
| $.summary.P3.n_either_axis_above | integer |
| $.rows | array |
| $.rows[] | object |
| $.rows[].story | str |
| $.rows[].pier | str |
| $.rows[].p_comp_kN | integer |
| $.rows[].v2_kN | integer |
| $.rows[].v3_kN | integer |
| $.rows[].m2_kNm | integer |
| $.rows[].m3_kNm | integer |
| $.rows[].axial_only_mpa | number |
| $.rows[].sigma_lower_mpa | number |
| $.rows[].sigma_upper_mpa | number |
| $.rows[].limit_mpa | number |
| $.rows[].axial_alone_exceeds | boolean |
| $.rows[].both_axis_screens_exceed | boolean |
| $.rows[].either_axis_screen_exceeds | boolean |
| $.rows[].concurrent_case_screen | null |
| $.rows[].boundary_required | null |
| $.assumptions | str |
| $.status | str |
| $.input_identity | object |
| $.input_identity.n_storeys | integer |
| $.input_identity.outrigger_storeys | array |
| $.input_identity.outrigger_storeys[] | integer |
| $.input_identity.cap_truss_storeys | array |
| $.input_identity.cap_truss_storeys[] | integer |
| $.input_identity.basis | str |
| $.fck_mpa | number |
| $.review_basis | str |
| $.reference | str |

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
