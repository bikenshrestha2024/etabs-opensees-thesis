# 2026-12-05 L043 Kolozvari, Orakcal and Wallace 2018: register consumer (planar wall and column specimen accessor)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model default changed.

Source: supplied PDF 56c9709a-kolozvari2018_-_L043.pdf (17 pages, Comput. Struct. 196, 246-262). Tables 1 and 2 (p. 10) checked entry by entry on the page image against all 52 registered values (L, H, t, rho_h, rho_v, fy, f'c, N, N/Agf'c for RW2, B8, RW-A20-P10-S63, RW-A15-P10-S78, columns 1 and 2). The text layer and the image agree. The earlier index status "inherited record" is thereby verified for the registered values; the index row still lists specimen properties only, no material or FSAM parameters.

Documented discrepancy: Table 1 column 1 prints "phi 635 mm (phi 24 in)"; 24 in is 609.6 mm. Recomputed N/(Ag f'c) is 0.0725 with 635 mm (0.079 with 609.6 mm) against the printed 0.070. The registered 635 mm is kept; the discrepancy is recorded in the guide and pinned in a test.

Changed
- `components/sections/kolozvari_validation_specimens.py`: `kolozvari2018_specimen`, `kolozvari2018_axial_ratio_check` (reads every kolozvari2018.* key).
- `tests/test_kolozvari_2018_l043_consumer_20261205.py` (5).
- Guide notes, index note, regenerated maps.

Status: new accessor only, validation data not building parameters. No existing output changed. No NLTHA or native acceptance claimed.
