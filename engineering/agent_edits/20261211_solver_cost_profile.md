# Per-step solver cost profile

- Model: Claude Sonnet 5.5 (session label). Date 2026-12-11. Requested by the user.
- Diagnostic wrapper only (not committed). Added `docs/validation/20261211_NLTHA_PER_STEP_SOLVER_COST_PROFILE.md`; no runner or solver setting changed.
- Result: about 11.3 s per two-iteration step; roughly two thirds element state update, a quarter tangent formation and factorization; single-threaded. Per-element-type timing NOT_RUN.
