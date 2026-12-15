# Annex C Table C-1 seismic zoning lookup

Table C-1 supplies Z for 753 listed local units across 77 districts under §4.1.4. Each [dataset](../../../nbc105/annex_c/TABLE_C1_ALL_ROWS.csv) entry records the printed district and local-unit name, serial, Z, printed page and PDF page. The four tabulated factors are 0.25, 0.30, 0.35 and 0.40, expressed as fractions of g.

The supplied second revision PDF has SHA-256 `9136fd6ca119f3536a4843c02516e791b1098e0275fa4c853c495c684c21ea1e`. Printed pages 100–114 are PDF pages 123–137. MuPDF and Poppler were used independently to compare all 753 records and their pages. The LF-normalized dataset SHA-256 is `41d02a333952a176047fab67969ca3b9895ac7b9fab1152545a6411979ade20e`. [Official Annex C](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=123)

`load_table_c1_rows` checks the complete dataset digest and serial coverage. `table_c1_value` requires a district and local unit. An unlisted site requires an explicit Figure 4-3 review. The separate `load_table_c1_project_rows` and `project_zoning_factor` functions preserve the historical Kirtipur evidence record, serial 346 on printed page 106, Z = 0.35. [Project subset](../../../nbc105/annex_c/TABLE_C1_PROJECT_ROWS.csv) · [Tests](../../../../tests/test_nbc105_followup_annex_c.py)
