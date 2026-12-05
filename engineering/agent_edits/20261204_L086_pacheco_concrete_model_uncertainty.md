# 2026-12-04 L086 complete read: Pacheco, de Brito, Chastre, Evangelista 2019 (scatter of concrete constitutive models)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. This change touches literature values and reference helpers only.

Source: supplied PDF 7ff60516-content.pdf (sha256 6eb136d13fb9..., 24 pages, J. Adv. Concr. Technol. 17(3), 102-125). Matched by title and the DOI printed on page 1. All pages read; pages 2, 8, 9 and 12 viewed as images.

Changed
- `components/sections/verified_source_values.py`: 95 `pacheco2019.*` keys (Table 1 code relations, alpha factors, Tables 2-5, CoV, beta and alpha_R, 4 derived, 2 documented discrepancies) and five reference functions (`pacheco2019_*`).
- `tools/build_verified_values_register.py`: consumer comparison of the Table 1 constants with the en2023, fib2010 and ji2023 copies (kE flagged DIFFERS_DOCUMENTED).
- `docs/source/components/sections/verified_source_values.py.md`, tests `tests/test_pacheco_2019_l086_20261204.py` (22), regenerated register, code map, remaining list, index row L086.

Findings (both numbers kept)
- The 2017 draft Ecm coefficient 10000 differs from the published EN 1992-1-1:2023 default 9500 (L068).
- The draft fctm in fcm - 8 equals the published relation in fck.
- Granite 100/150 ratio actual 1.05, recommended 0.90; no alpha is printed for granite.

Applicability and status
- REFERENCE_ONLY (28-day cylinder statistics for SLS reliability). No model default, card or launcher changed, no NLTHA run, no native ETABS/OpenSees acceptance claimed.
