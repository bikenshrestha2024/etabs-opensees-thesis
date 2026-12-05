# 2026-12-04 L087 complete read: Ruiz et al. 2023 (compressive model of the prEN 1992-1-1:2022 draft, Annex L SFRC)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. This change touches literature values and reference helpers only.

Source: supplied PDF 6e41c5a7-3092_galerada.pdf (sha256 8775a870b79e..., 12 pages, Hormigon y Acero 74(299-300), 187-198). Matched by title and the DOI printed on page 1. All pages read; pages 3-10 viewed as images because the text layer is scrambled by overlaid text.

Changed
- `components/sections/verified_source_values.py`: unit `kN*m`; 59 `ruiz2023.*` keys (draft plain-concrete Sargin constants incl. K = 1.05 eps_c1 Ecm/fcm and the 3.5 per mille cap, SFRC constants (reference only), Table 1 statistics, Table 2 ratios, composite example, 3 derived, 1 documented discrepancy) and five reference functions (`ruiz2023_*`).
- `tools/build_verified_values_register.py`: consumer comparison of the draft eps_c1 and eps_cu1 constants with en2023 (MATCH).
- `docs/source/components/sections/verified_source_values.py.md`, tests `tests/test_ruiz_2023_l087_20261204.py` (23), regenerated register, code map, remaining list, index row L087.

Findings (both numbers kept)
- Draft eps_c1, eps_cu1 and the 3.5 per mille cap equal the published EN 1992-1-1:2023 values (L068); the paper gives no Ecm formula.
- Table 3 prints fcm 37 MPa for class a, SC 4.5; Eq. 21 gives 38.6 MPa.
- Tables 2 to 4 and the example gains reproduce from the printed equations within rounding.

Applicability and status
- REFERENCE_ONLY. The SFRC form is not used by the model. No model default, card or launcher changed, no NLTHA run, no native ETABS/OpenSees acceptance claimed.
