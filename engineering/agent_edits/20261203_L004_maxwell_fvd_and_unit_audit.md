# 2026-12-03 L004 Maxwell FVD integration and unit audit

Model: UNKNOWN (not observed).

Changed
- New `components/sections/fvd_maxwell_chalarca2022.py` (Eqs. 1-5, backward-Euler Maxwell integrator, Tables 1-4) with register keys `chalarca2022.*` (161), docs page, README entry, L004 index row, tests `tests/test_fvd_maxwell_chalarca2022_20261203.py`.
- Register units added: MN, kN*s2/mm (mass), s, rad/s, g.
- `steel_damage_chang_mander_1994.yield_strength_rate_ratio_mpa`: L060 Eq. 2-111 for fy in MPa. The rendered page prints 10^-6 coefficients and no unit for fy; psi is inferred (only psi gives a non-negligible fy term), not page-confirmed.

Findings (root causes)
- Explicit RK4 on Eq. 2 overflowed for large Kd (stiff ODE): replaced by backward Euler with bisection.
- Two test expectations were wrong (omega printed to 3 figures; C conversion direction), not the data.
- Consumer unit audit: no consumer requests a unit incompatible with the register unit (0 mismatches).

Not done
- GPR prediction models of L004, Table 5 of L004.
- Stateful rule-selection drivers, column procedure loop, Ji 2023 TSW2 (c not printed), Shegay Table 5 use in code: not changed in this edit.
