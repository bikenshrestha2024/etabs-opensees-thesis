# 2026-12-05 L031 Mander, Priestley and Park 1988: register consumer for the closed-form confined strength

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model default, card or launcher changed.

Source: supplied PDF 1d5a1dd4-mander1988_5.pdf (23 pages). Eq. 29 coefficients (-1.254, 2.254, 7.94) re-checked on the page image of p. 1812; Eq. 5 factor 5, Eq. 62 and 63 already read.

Changed
- `components/sections/mander_confinement.py`: `confined_peak_strength` and `confined_peak_strain` read `mander1988.fcc_c1..c3` and `mander1988.peak_strain_factor` instead of literals; the Usf/Uco import moved to module level.
- `tests/test_mander1988_l031_register_consumer_20261205.py` (4): output equal (==) to the old literal formulas on a 30-point grid, hand values, keys actually read, register equals printed values.
- Guide, index note, regenerated maps.

Status: behaviour identical (proved by the == grid). Mander eq. 29 stays the circular equal-pressure form, not the rectangular chart procedure (documented simplification unchanged). No NLTHA or native acceptance claimed.
