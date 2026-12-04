# 2026-12-04 L004 complete re-read, Eq. 3 correction, Eqs. 6-7

Model: UNKNOWN (not observed).

Preflight: AGENTS.md, READ_FIRST contract, read-first SKILL and LITERATURE_VALUES_AND_NLTHA read; branch feat/20261202-confinement-switch. Comparison-only SDoF paper; no building-model, support (32), mesh (44) or load-case effect.

Changed
- `fvd_maxwell_chalarca2022.series_stiffness`: Eq. 3 now 2/Kconnection + 1/Kbrace + 1/Kdamper as printed (page 3 rendered; Fig. 2 shows two connections, one brace). The earlier 1/Kc + 2/Kb form was wrong; the equal-stiffness test could not detect it. No production consumer.
- New `dynamic_amplification_factor` (Eq. 7 closed form; 25 at resonance, Fig. 18 caption) and `maxwell_linear_dynamic_amplification` (alpha = 1 Maxwell, from Eq. 2).
- 20 register keys `chalarca2022.*` (ground-motion set sizes, example Kd/Kmod, frequency-response inputs, Fig. 11 0.41 s, conclusion and Sec. 3.1 thresholds), class DIRECT_PUBLISHED.
- Tests: 9 added in `tests/test_fvd_maxwell_chalarca2022_20261203.py`.
- Register CSV/MD, literature code map, remaining list regenerated; L004 index note updated.

Not changed: production model behaviour, damper defaults, trained GPR models (hyper-parameters and 2880 points are only in the authors' GitHub appendix).
