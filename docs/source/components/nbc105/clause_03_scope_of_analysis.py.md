# NBC 105:2025 §3 — scope of analysis

**Source** The user's NBC 105:2025 Second Revision PDF, **printed pp. 17–21** (PDF pp. 38–42), SHA-256 `9136fd6ca119f3536a4843c02516e791b1098e0275fa4c853c495c684c21ea1e`. [DUDBC publication](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=38)

**Canonical module:** `components/nbc105/clause_03_scope_of_analysis.py` — source-grounded numerical reference layer, not automatic proof of project compliance.

The shared [desktop eligibility form](../ui/nbc105_section3.py.md) calls `analysis_method_eligibility`. It reports the §3.2.1 ULS/SLS ESM status, §§3.2.2–3.2.3 conditional 3D analysis requirement and §3.2.4 nonlinear alternatives. Model dimensionality and classifications are declared inputs. Missing inputs stay unknown where they affect the decision.

The ULS comparisons are inclusive at 15 m and strict at 0.5 s and 40 m. The established `esm_applicability` function retains its strict input contract and result shape. Both entry points use the same ESM criteria. Printed §3.2.1 points to §5.5 for irregularity. The irregularity provisions are in §5.4. The module also exposes the existing Table 3-1 flexural factors, load-combination coefficients and §3.8 upper bearing-pressure multiplier.

**Example:** `esm_applicability(height_m=95,period_s=1.98,irregular=True,limit_state='ULS')`

**Tests** `tests/test_nbc105_clauses_02_03_06_10.py` covers the eligibility boundaries, unknown-input handling and the 3D requirement. `tests/test_nbc105_gui_clause_routing.py` verifies both Studio routes. Findings concern §3.2 method screening. Method-specific analyses and engineering approvals require project evidence.

## Verified 2025 source load-combination addition

Clause 3 now also provides `load_combination_coefficients` for **printed §3.6.1 parallel LSM, §3.6.2 non-parallel LSM, and §3.7 WSM**, plus `vertical_seismic_combination` for printed §3.6.3: `(1.1 + 2Z/3)DL + λLL ± E`. The canonical record keys are `DL, LL, Ex, Ey, S`; the source additional-load multipliers are 1.2 snow, 1.2 static-liquid, 1.5 earth (LSM) and 1.0 each (WSM). The 30% orthogonal component is included for §3.6.2. Tests: `tests/test_nbc105_clause3_load_combinations.py`. These are coefficient records—not ETABS OAPI load-case creation or proof that actual load cases follow them. The project's supplementary IS 16700 P-Delta initial loading cases are separate and must never be relabeled NBC §3.6.

**Single-source NBC factors (2026-12-19).** The NBC 105:2025 factors this module uses (Table 5-1 seismic weight, §3.6 lambda, §3.6.2 orthogonal 0.3, Table 3-1 and the §3.6.1 combination coefficients and S multipliers, as applicable) are imported from [components/nbc105/constants.py](../../../../components/nbc105/constants.py) instead of being typed here; public names, keys and values are unchanged. Printed-page locators: [CODE_VALUE_LOCATORS.csv](../../../../engineering/registry/CODE_VALUE_LOCATORS.csv).

