# L034 (Xing et al. 2021, Eng. Struct. 245, 112868) complete-read registry, functions and tests

- Date: 2026-12-04. Model label: UNKNOWN (not observed). Branch feat/20261202-confinement-switch, base d6f2635d.
- Preflight: read AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md. 32 physical supports + 44 shear-wall mesh points, 1.0D+1.0L gravity, NBC 105:2025 Table 5-1 seismic weight, Soil C and 8 records untouched.
- Edited: components/sections/verified_source_values.py (389 xing2021.* keys; new units N, N/m, N*s/m, kN*s/m, kg/m, kg/m3, m2, m4, Hz), components/sections/damped_outrigger_literature.py (21 xing2021_* functions), its docs page, tests/test_xing2021_l034_20261204.py (13 tests), LITERATURE/MASTER_LITERATURE_INDEX.csv (L034 read flag; L027 note says NOT read), regenerated register, code map and remaining list.
- Paper read: all 17 pages (OCR plus rendered-page inspection pp. 2-16; pp. 1 and 17 OCR text only). The PDF tagged L027 is this paper; the real L027 (2023 JOBE) was not supplied and stays unread.
- No production model behaviour changed. The fits (uniform cantilever core, single outrigger, linear columns) are not applied to the 25-storey asymmetric building.
- Discrepancies recorded, not resolved: OR1/OVD1 wind lower-segment values at the breakpoint (0.365/0.352 computed vs 0.385/0.388 printed); Eq. 42-43 text versus equation (response variable); Eq. 12 post-yield bracket form and yield discontinuity; Hz versus rad/s; t1, t2, c unused; Sec. 3 item (6) label.
- Not done: correlation matrices of Tables 2-11 not registered; response-variance (PEM) solver of Eqs. 15-37 not implemented; Figs. 3, 6, 9 curves not digitised. Test pass is not engineering acceptance.
