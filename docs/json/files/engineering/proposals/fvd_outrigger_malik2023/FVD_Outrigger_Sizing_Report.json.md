# engineering/proposals/fvd_outrigger_malik2023/FVD_Outrigger_Sizing_Report.json

**Source:** [engineering/proposals/fvd_outrigger_malik2023/FVD_Outrigger_Sizing_Report.json](../../../../../../engineering/proposals/fvd_outrigger_malik2023/FVD_Outrigger_Sizing_Report.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** 1d52758964dea0398e06914452d6c7b28c3e092be4d3203e5ea3ea9a1c0e1e90
**Size:** 6982 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.paper | str |
| $.levels | array |
| $.levels[] | integer |
| $.alpha | number |
| $.chi1 | number |
| $.H_m | number |
| $.Ec_kN_m2 | number |
| $.wall_thickness_m | number |
| $.core_I_m4 | object |
| $.core_I_m4.mean | number |
| $.core_I_m4.min | number |
| $.core_I_m4.max | number |
| $.core_area_m2 | number |
| $.core_centroid_x_m | number |
| $.rho_t_per_m | number |
| $.nbc105_seismic_weight_kN | number |
| $.outrigger_columns_xy | array |
| $.outrigger_columns_xy[] | array |
| $.outrigger_columns_xy[][] | number |
| $.selected_brace_count | integer |
| $.rows | array |
| $.rows[] | object |
| $.rows[].storey | integer |
| $.rows[].side | str |
| $.rows[].eta | number |
| $.rows[].p | number |
| $.rows[].chi1 | number |
| $.rows[].within_paper_ranges | object |
| $.rows[].within_paper_ranges.p | boolean |
| $.rows[].within_paper_ranges.eta | boolean |
| $.rows[].within_paper_ranges.chi1 | boolean |
| $.rows[].within_paper_ranges.all_within | boolean |
| $.rows[].Ac_m2 | number |
| $.rows[].r_m | number |
| $.rows[].C1_side_kN_s_per_m | number |
| $.rows[].Kc_side_kN_per_m | number |
| $.rows[].Kd_side_kN_per_m | number |
| $.rows[].n_diagonals | integer |
| $.rows[].planes | integer |
| $.rows[].cos_phi_to_vertical | number |
| $.rows[].K_per_diagonal_kN_per_m | number |
| $.rows[].Cd_per_diagonal | null |
| $.rows[].Cd_sensitivity_by_velocity | object |
| $.rows[].Cd_sensitivity_by_velocity.0.02 m/s | number |
| $.rows[].Cd_sensitivity_by_velocity.0.05 m/s | number |
| $.rows[].Cd_sensitivity_by_velocity.0.1 m/s | number |
| $.rows[].Cd_sensitivity_by_velocity.0.2 m/s | number |
| $.rows[].etabs_objects | array |
| $.rows[].etabs_objects[] | str |
| $.rows[].solver_elements | array |
| $.rows[].solver_elements[] | str |
| $.limitations | array |
| $.limitations[] | str |
| $.input_sha256 | object |
| $.input_sha256.ETABS_to_OpenSees_Node_Mapping.csv | str |
| $.input_sha256.OpenSees_Element_Connectivity.csv | str |
| $.input_sha256.OpenSees_Section_Assignment_Audit.csv | str |
| $.input_sha256.OpenSees_Area_Section_Assignment_Audit.csv | str |
| $.input_sha256.OpenSees_Complete_Story_Masters_V118.csv | str |
| $.input_sha256.NBC105_ESM_Story_Weights_Assembled_V118.csv | str |
| $.selection_note | str |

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
