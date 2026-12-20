# archive/review_packages/20261211_TO_BE_REVIEWED/02_Run_setup/25_Run_config_NBC_105_2025_Rayleigh_set_up_and_D25_200_wall_fal.json

**Source:** [archive/review_packages/20261211_TO_BE_REVIEWED/02_Run_setup/25_Run_config_NBC_105_2025_Rayleigh_set_up_and_D25_200_wall_fal.json](../../../../../../../archive/review_packages/20261211_TO_BE_REVIEWED/02_Run_setup/25_Run_config_NBC_105_2025_Rayleigh_set_up_and_D25_200_wall_fal.json)
**Classification:** RUN_CONFIGURATION
**SHA-256 (source bytes):** ecc3e56453f5c9bfc8c2b5d5f0f697656b080d990b65c7f476f6061a0695ebfa
**Size:** 1091 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.model_folder | str |
| $.output_dir | str |
| $.x_path | str |
| $.y_path | str |
| $.dt_s | number |
| $.scale | number |
| $.orientations | array |
| $.orientations[] | str |
| $.limit_state | str |
| $.tracked_frame_tag | integer |
| $.tracked_element_tags | array |
| $.tracked_element_tags[] | array(empty) |
| $.nonlinear_walls | boolean |
| $.material_basis | str |
| $.steelmpf_transition | str |
| $.gravity_system | str |
| $.transient_system | str |
| $.material_overrides | object |
| $.material_overrides.brace.fy_mpa | number |
| $.material_overrides.brace.b | number |
| $.material_overrides.wall.rho_x | number |
| $.material_overrides.wall.rho_y | number |
| $.diagnostic_excitation | str |
| $.inherent_damping_ratio | number |
| $.variant_id | str |
| $.pair_id | str |
| $.convergence_tolerance | number |
| $.final_relaxed_tolerance | null |
| $.damping_reference_modes | array |
| $.damping_reference_modes[] | integer |
| $.nbc105_2025_design_evidence | object |
| $.nbc105_2025_design_evidence.t1_x_s | number |
| $.nbc105_2025_design_evidence.t1_y_s | number |
| $.nbc105_2025_design_evidence.tn90_x_s | number |
| $.nbc105_2025_design_evidence.tn90_y_s | number |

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
