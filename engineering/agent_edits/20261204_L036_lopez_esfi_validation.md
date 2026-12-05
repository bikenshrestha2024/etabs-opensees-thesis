# 2026-12-04 L036 complete read: Lopez, Massone, Kolozvari 2022 (E-SFI planar wall validation)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. This change touches literature values and reference helpers only.

Source: supplied PDF 8d8e46e8-47.pdf (sha256 ee39656be9d0..., 12 pages, Eng. Struct. 252, 113590). Matched to L036 by title, DOI printed on page 1 and the index row. All 12 pages read; pages 2-5 viewed as images.

Changed
- `components/sections/verified_source_values.py`: 311 `lopez2022.*` keys (E-SFI constants, eta, dowel alphas, steel E0/R0/a1/a2, meshes, Lp rules, database statistics, Tables 1-4, 5 documented discrepancies), each tagged with one provenance class.
- `components/sections/lopez_2022_esfi_validation.py` (new, reference only): eps_x equation, Lp, wall class and dowel alpha, ft, steel card, mesh counts, ACI 318-19 alpha_c expression, Table 2-4 accessors. Guide `docs/source/components/sections/lopez_2022_esfi_validation.py.md`, README catalog entry.
- `tools/build_verified_values_register.py`: consumer comparison of lopez2022 values with the PEER_Web_ESFI_Patch card (eta and alpha and a2 flagged DIFFERS_DOCUMENTED, R0, et, rt, ft coefficient, c MATCH).
- Tests `tests/test_lopez_2022_esfi_l036_20261204.py` (22); regenerated register, code map, remaining list; index row L036.

Findings (both numbers kept)
- Table 1 axial load range 0.0%-0.27% against the text 0.27 f'c lw tw (27 percent); read as a fraction.
- Two misprinted specimen labels in Sec. 4.5.
- E-SFI eta 0.35 and alpha 0.005 / 0.0001 differ from L094 (1.0, 0.01, 0.001) and PEER 2015/12 (0.8, 0.01); not merged into the FSAM card.
- The unit of rho_h in the eps_x equation is not printed; the helper accepts a ratio only (ASSUMED reading).
- Table 4 COV uses the sample standard deviation; Table 2 Vmax/Vn reproduces from the ACI expression within 0.02.

Applicability and status
- Planar isolated wall tests and a shear database: REFERENCE_ONLY for the thesis 3D E-SFI-MVLEM-3D walls with openings. No model default, card or launcher changed, no NLTHA run, no native ETABS/OpenSees acceptance claimed.
