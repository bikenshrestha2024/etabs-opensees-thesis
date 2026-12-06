# nbc105_2025_audit.py — official NBC NLTHA metadata checks

**Source:** [nbc105_2025_audit.py](../../../../components/nonlinear_time_history/nbc105_2025_audit.py).

**Purpose:** Enforce user-supplied period/scale/record orientation consistency with NBC 105:2025, §9.3.2, without fabricating a spectral match, native solver run or project-level approval.

**Inputs:** reviewed T1 in both plan axes, Tn90 periods from cumulative translational participation, ULS R_mu/Omega_u, independently fitted paired scale factors, shared actual scale, record digitization dt, integration dt, source evidence SHA256, seismological record review and XY/YX.

**Outputs:** structured JSON numeric/suite metadata screen (never `DESIGN PASS`). A seven-pair suite requires an explicit code interpretation rather than blindly choosing maximum/average.

**Validation:** `tests/verify_nbc105_2025_nltha.py`, and manual verification of spectrum target, periods, gravity, P-Delta, inherently torsional response, wall hysteresis and accepted full histories.

**Code clauses:** §9.3.2.1–9.3.2.4, §9.3.3 and §5.5.3; official source https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf.

[Research review](../../../00_NBC105_2025_NONLINEAR_RESEARCH_IMPLEMENTATION.md)

**Follow-up 2026-11-26:** `DRIFT_LIMITS` (dead, never referenced) was removed; limits come from `components/nbc105/clause_05_dynamic_characteristics.py`. New `history_drift_check(drift_ratio, limit_state, clause="9.3.3.1")` routes 8.1.3.1 / 9.3.3.1 checks through `interstory_drift_check`; new `project_response_aggregation` applies the printed record-count rule to the declared 8-record set (see PROJECT_DECLARATIONS section 5).

**Original-code identity (2026-12-05):** master source L105 is the same governing standard as R10 / NBC105-2025. Recovered 138-page PDF SHA-256 `9136fd6ca119f3536a4843c02516e791b1098e0275fa4c853c495c684c21ea1e`. Targeted text review at PDF pp.53, 68–71 confirmed Table 5-1 and §9.3.1–9.3.3, including the ambiguous exactly-seven case and printed drift cross-reference. Source link added only; no numerical or acceptance changes. Full original-code review remains pending.
