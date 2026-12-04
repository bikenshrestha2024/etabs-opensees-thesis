# 2026-12-04 L054 complete read: Aguaguina, Zhou, Zhou 2019 (BRB loading protocols)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. This change touches literature values, reference helpers and one refactor that reads register keys.

Source: supplied PDF 20f381d2-10.1016j.engstruct.2019.03.094.pdf (sha256 64393f927151..., 18 pages, Eng. Struct. 189, 440-457). Matched by sha256 and the DOI on page 1. All 18 pages read; equation and table pages viewed as images.

Changed
- `components/sections/verified_source_values.py`: 476 `aguaguina2019.*` keys (equations, drift limits, YLR ranges, code protocols Tables 1-4, group results Tables 5 and 7, GLP Table 6, text numbers, 4 derived, 6 documented discrepancies), one provenance class each.
- `components/sections/brb_literature.py`: six reference helpers; GLP rows of `_PROTOCOLS` built from `aguaguina2019.table6.*`.
- `components/sections/devices.py`: `brb_glp_turning_points` reads ylr and total cycles from the register (output identical).
- `docs/source/components/sections/brb_literature.py.md`, tests `tests/test_aguaguina_2019_l054_20261204.py` (35), regenerated register and code map, index row L054.

Findings (both numbers kept)
- Eq. 2 at YLR 0.60 gives 1.675 percent against the printed 1.65.
- CID equivalence in the text (355 / 37.2) against Fig. 9a (360 / 36.7).
- GLP against EU percentages in the text differ from Tables 5 and 7.
- CN YLR 0.60 G1 CPS equals the Japanese minimum.
- Table 7 GLP-2 G2 Eh 669.4 against 664.1 from the data article (L055).

Applicability and status
- REFERENCE_ONLY BRB qualification-protocol study. No model default changed, no NLTHA run, no native ETABS/OpenSees acceptance claimed.
