# 2026-12-04 L049 Tian, Lv and Dong 2026 (time-aware BiLSTM-PSO-SVR circular steel tube brace surrogate)

Model label: UNKNOWN (not observed).

Preflight: AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, LITERATURE_VALUES_AND_NLTHA.md and the read-first skill were read before editing; no physical-model, support, gravity or seismic-mass logic touched (32 supports + 44 mesh points, 1.0D+1.0L and NBC 105:2025 Table 5-1 unchanged).

Read: all 19 pages (text layer; images of pp. 3-6, 10-13, 15; Tables 3 and 4 parsed and recomputed). Crossref title, first author and date matched.

Changed: registered 496 `tian2026.*` keys (L049) in `verified_source_values.py` (DIRECT_PUBLISHED, DERIVED_FROM_PUBLISHED, 5 DOCUMENTED_DISCREPANCY); new module `components/sections/tian_lv_dong_2026_circular_brace.py` (metrics Eqs. 2-6, circular-tube slenderness, Eq. 1, window/split/scaler arithmetic, Table 4/5 accessors) with guide and 40 tests; index row L049 marked READ_IN_FULL; registers, code map and remaining list regenerated; sections README entry added.

Recorded discrepancies: Table 4 LSTM-2h4n RMSE 402.93 vs sqrt(MSE) 402.03; Fig. 4a ordinate m/s2 vs PGA 0.286 g; Fig. 7c axis titles vs Ek/Rk2; Eq. 2 index on the mean. Cross-source differences (R0 24 vs 22 vs 20, b 0.005 vs 0.001 vs 0.003, eps0 exponents) are documented in the guide and test, not merged.

Applicability: REFERENCE_ONLY. A data-driven surrogate trained on the authors' OpenSees simulations is not an NLTHA production input; the module is imported by no model code (tested); no brace card, default, option or `steel_brace_models.OPTIONS` entry changed. Trained models, database and optimum C and gamma are not published. No native ETABS-OpenSees or NLTHA run was made and no engineering acceptance is claimed.
