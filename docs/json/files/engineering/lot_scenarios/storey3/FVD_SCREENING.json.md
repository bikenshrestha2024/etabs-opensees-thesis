# engineering/lot_scenarios/storey3/FVD_SCREENING.json

**Source:** [engineering/lot_scenarios/storey3/FVD_SCREENING.json](../../../../../../engineering/lot_scenarios/storey3/FVD_SCREENING.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** 9075c1409f8ec755b94c0dc1e929d8c88842594a326bf6b8a21d34592fe8c8f3
**Size:** 1927 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.height_m | number |
| $.seismic_mass | object |
| $.seismic_mass.dead_kN | number |
| $.seismic_mass.live_kN | number |
| $.seismic_mass.seismic_weight_kN | number |
| $.seismic_mass.mass | number |
| $.seismic_mass.gravity_mass_for_comparison | number |
| $.seismic_mass.live_factor | number |
| $.core | object |
| $.core.xbar_m | number |
| $.core.ybar_m | number |
| $.core.E_kN_m2 | number |
| $.core.I_for_X_displacement_m4 | number |
| $.core.I_for_Y_displacement_m4 | number |
| $.core.storey_bands | integer |
| $.period_s | number |
| $.omega_rad_s | number |
| $.directions | object |
| $.directions.X | object |
| $.directions.X.n_diagonals | integer |
| $.directions.X.EI_kN_m2 | number |
| $.directions.X.arm_m | number |
| $.directions.X.column_A_m2 | number |
| $.directions.X.column_E_kN_m2 | number |
| $.directions.X.alpha_pos | number |
| $.directions.X.p | number |
| $.directions.X.zeta_max_first_mode | number |
| $.directions.X.Cd_vertical_per_tip_kN_s_m | number |
| $.directions.X.sum_sin2 | number |
| $.directions.X.Cd_per_diagonal_kN_s_m | number |
| $.directions.X.kb_kN_m | number |
| $.directions.X.rho | number |
| $.directions.X.K_kN_m | number |
| $.directions.X.alpha | number |
| $.directions.Y | object |
| $.directions.Y.n_diagonals | integer |
| $.directions.Y.EI_kN_m2 | number |
| $.directions.Y.arm_m | number |
| $.directions.Y.column_A_m2 | number |
| $.directions.Y.column_E_kN_m2 | number |
| $.directions.Y.alpha_pos | number |
| $.directions.Y.p | number |
| $.directions.Y.zeta_max_first_mode | number |
| $.directions.Y.Cd_vertical_per_tip_kN_s_m | number |
| $.directions.Y.sum_sin2 | number |
| $.directions.Y.Cd_per_diagonal_kN_s_m | number |
| $.directions.Y.kb_kN_m | number |
| $.directions.Y.rho | number |
| $.directions.Y.K_kN_m | number |
| $.directions.Y.alpha | number |
| $.status | str |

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
