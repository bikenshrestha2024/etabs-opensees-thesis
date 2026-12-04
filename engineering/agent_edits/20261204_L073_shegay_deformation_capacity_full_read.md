# 2026-12-04 L073 complete read: Shegay, Motter, Elwood, Henry 2019 (Deformation Capacity Limits for RC Walls)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. This change touches literature values and comparison helpers only.

Source: supplied PDF sha256 0eb0bbac4879... (101 pages; tracked-change copy p. 2-35, clean copy p. 36-65, Table A1, figure pages). Crossref 2026-12-04 matches title, four authors, 2019-08, Earthquake Spectra 35(3) 1189-1212.

Changed
- `components/sections/verified_source_values.py`: provenance class prefix added to the 144 existing shegay2019.* meanings; 122 new keys (Eq. 1, 2, 4 constants, fu/fy 1.15 exclusion, Dhakal-Fenwick dataset counts, shear limits, Fig. 1 insets, Fig. 4/5 trend lines, Fig. 7 strains, Table 5 R2 and m, 5 DOCUMENTED_DISCREPANCY, 3 derived). Corrected two earlier notes that came from tracked-change artifacts (m = 0.1917 is struck 0.19 plus inserted 0.17; the first Table 3 shows struck "at or above 10" and "6 to" beside the final "No limit" and "at or below 10").
- `components/sections/wall_deformation_capacity.py`: Eq. 1, Eq. 2, Eq. 3/5 helpers, Fig. 4/5 trend lines, Table 5 R2/m accessor, approximate Table A1 Kd reproduction. No existing function changed.
- Tests `tests/test_shegay_2019_full_l073_20261204.py`; guide `docs/source/components/sections/wall_deformation_capacity.py.md`; index row L073; W09 source text in `tools/build_component_parameter_register.py`; regenerated registers, code map, remaining list.

Findings (documented, both numbers kept)
- Text COV of NZ Assessment Guideline (Ductile) 20 percent against 22 percent in Table 5 and Fig. 6a.
- Fig. 6 R2 0.16 and 0.01 against Table 5 0.17 and 0.1 (c/Lw), in the panel carrying the NZ Assessment data, printed first in row 2 under the caption (e); the panels captioned (a) and (e) look swapped and row 2 has two captions (e); Fig. 11c Ductile m -0.14 against Table 5 -0.16.
- Table 4 Kd_max 12 at s/db 5 against 12.6 (text) and 12.8 (Eqs. 6-7), printed 22.0/8.0 against 22.3/8.1; NZS 3101 overestimate count 20 against about 17.7 implied by Table 5 (reading "% under-predicted" as overestimated, group sizes 32-33/38-39 assumed).
- Fig. 4a is only roughly reproduced from Table A1 (about 21 - 24 c/Lw, R2 0.24 against 24 - 29 c/Lw, R2 0.33): per-wall eps_y, fy, db are not tabulated.

Applicability and status
- Isolated flexural wall tests (61 rectangular, M/(V Lw) at least 1.5, constant axial load, pseudo-static): REFERENCE_ONLY for the thesis X walls (two 12 m lines with openings). No pass/fail use, no model behaviour changed, no NLTHA run, no native ETABS/OpenSees acceptance claimed.
- UPLOADED_PDF_INVENTORY_20261203.csv still lists the two shegay2019 PDFs as "not read"; that file is a dated snapshot and was not regenerated.
