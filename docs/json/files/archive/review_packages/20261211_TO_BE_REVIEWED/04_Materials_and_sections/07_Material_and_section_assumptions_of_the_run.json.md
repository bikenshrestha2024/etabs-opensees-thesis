# archive/review_packages/20261211_TO_BE_REVIEWED/04_Materials_and_sections/07_Material_and_section_assumptions_of_the_run.json

**Source:** [archive/review_packages/20261211_TO_BE_REVIEWED/04_Materials_and_sections/07_Material_and_section_assumptions_of_the_run.json](../../../../../../../archive/review_packages/20261211_TO_BE_REVIEWED/04_Materials_and_sections/07_Material_and_section_assumptions_of_the_run.json)
**Classification:** PROJECT_DATA_OR_REPORT
**SHA-256 (source bytes):** f9d4d8c49984c9433074027880e2368c396c8b683fbe7cca6b81bb3de95fe1a6
**Size:** 3955 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.profile | str |
| $.scope | str |
| $.source_model_sha256 | str |
| $.frame_materials | str |
| $.wall_materials | str |
| $.braces | str |
| $.material_overrides | object |
| $.material_overrides.brace.fy_mpa | number |
| $.material_overrides.brace.b | number |
| $.floors | str |
| $.gravity | str |
| $.limitation | str |
| $.records | array |
| $.records[] | object |
| $.records[].path | str |
| $.records[].source_units | str |
| $.records[].unit_conversion | number |
| $.records[].motion_scale | number |
| $.records[].total_Path_factor | number |
| $.material_basis | str |
| $.steelmpf_transition_profile | str |
| $.RC_template_inputs | object |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER | object |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.width_mm | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.depth_mm | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.cover_mm | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.tie_diameter_mm | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.bar_diameter_mm | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.bars_per_side | integer |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.section_tag | integer |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.cover_tag | integer |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.core_tag | integer |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.rebar_tag | integer |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.cover_fc_mpa | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.cover_epsc0 | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.cover_fcu_mpa | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.cover_epsU | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.core_fcc_mpa | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.core_epsc0 | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.core_fpcu_mpa | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.core_epsU | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.fy_rebar_mpa | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.E0_mpa | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.unit_weight_kN_m3 | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.cover_fibers | integer |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.core_fibers | integer |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.steel_b | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.steel_R0 | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.steel_cR1 | number |
| $.RC_template_inputs.RC_BEAM_600x800_FIBER.steel_cR2 | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER | object |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.width_mm | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.depth_mm | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.cover_mm | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.tie_diameter_mm | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.bar_diameter_mm | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.bars_per_side | integer |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.section_tag | integer |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.cover_tag | integer |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.core_tag | integer |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.rebar_tag | integer |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.cover_fc_mpa | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.cover_epsc0 | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.cover_fcu_mpa | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.cover_epsU | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.core_fcc_mpa | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.core_epsc0 | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.core_fpcu_mpa | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.core_epsU | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.fy_rebar_mpa | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.E0_mpa | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.unit_weight_kN_m3 | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.cover_fibers | integer |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.core_fibers | integer |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.steel_b | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.steel_R0 | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.steel_cR1 | number |
| $.RC_template_inputs.RC_COLUMN_1100x1100_FIBER.steel_cR2 | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER | object |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.width_mm | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.depth_mm | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.cover_mm | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.tie_diameter_mm | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.bar_diameter_mm | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.bars_per_side | integer |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.section_tag | integer |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.cover_tag | integer |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.core_tag | integer |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.rebar_tag | integer |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.cover_fc_mpa | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.cover_epsc0 | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.cover_fcu_mpa | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.cover_epsU | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.core_fcc_mpa | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.core_epsc0 | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.core_fpcu_mpa | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.core_epsU | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.fy_rebar_mpa | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.E0_mpa | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.unit_weight_kN_m3 | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.cover_fibers | integer |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.core_fibers | integer |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.steel_b | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.steel_R0 | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.steel_cR1 | number |
| $.RC_template_inputs.RC_COLUMN_1250x1250_FIBER.steel_cR2 | number |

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
