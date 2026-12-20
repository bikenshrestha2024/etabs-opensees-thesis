# engineering/model_candidates/lintel_shear_demand_etabs_storey13_case.json

**Source:** [engineering/model_candidates/lintel_shear_demand_etabs_storey13_case.json](../../../../../engineering/model_candidates/lintel_shear_demand_etabs_storey13_case.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** 1cbfbcb7f801a77ab2d5201f432b5754c1e1e9b74b07efbb6b88f0d953e44b9e
**Size:** 58558 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.combination_review_required | boolean |
| $.combination_review_reason | str |
| $.trigger_tau_mpa | number |
| $.trigger_shear_kN | number |
| $.geometry | object |
| $.geometry.ln_m | number |
| $.geometry.depth_m | number |
| $.geometry.tw_m | number |
| $.geometry.fck_mpa | number |
| $.n | integer |
| $.n_above_trigger | null |
| $.lintels | array |
| $.lintels[] | object |
| $.lintels[].story | str |
| $.lintels[].spandrel | str |
| $.lintels[].vu_kN | number |
| $.lintels[].governing_combination | str |
| $.lintels[].combination_stress_mpa | number |
| $.lintels[].tau_ve_mpa | null |
| $.lintels[].diagonals_required | null |
| $.lintels[].vn_nominal_kN | number |
| $.lintels[].asd_sin_alpha_mm2_fy415 | number |
| $.lintels[].asd_sin_alpha_mm2_fy500 | number |
| $.lintels[].asd_per_group_mm2 | number |
| $.lintels[].proposed_bars_per_group | str |
| $.lintels[].proposed_area_mm2 | number |
| $.lintels[].proposed_shear_resistance_kN | number |
| $.lintels[].combination_to_proposed_resistance | number |
| $.lintels[].installed_shear_resistance_kN | null |
| $.n_combination_above_threshold | integer |
| $.status | str |
| $.input_identity | object |
| $.input_identity.n_storeys | integer |
| $.input_identity.outrigger_storeys | array |
| $.input_identity.outrigger_storeys[] | integer |
| $.input_identity.cap_truss_storeys | array |
| $.input_identity.cap_truss_storeys[] | integer |
| $.input_identity.basis | str |
| $.source_rows_combination | integer |
| $.review_basis | str |
| $.reference | str |
| $.schedule_basis | object |
| $.schedule_basis.min_diameter_mm | number |
| $.schedule_basis.design_confinement_spacing_mm | number |
| $.schedule_basis.max_confinement_spacing_mm | number |
| $.schedule_basis.anchorage_factor | number |
| $.schedule_basis.alpha_deg | number |
| $.schedule_basis.fy_mpa | number |
| $.schedule_basis.status | str |
| $.schedule_basis.min_bars_per_group | integer |
| $.schedule_basis.bar_diameters_mm | array |
| $.schedule_basis.bar_diameters_mm[] | integer |
| $.n_not_fitting | integer |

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
