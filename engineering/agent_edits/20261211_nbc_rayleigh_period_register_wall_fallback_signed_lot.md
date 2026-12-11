# Edit record 2026-12-11: NBC Rayleigh config, period register, wall fallback, test-run sign-off
Model: Claude Sonnet 5.5 (session label). Session: https://claude.ai/code/session_017mBtrZSZ7XupxT4RF51VbQ
Files: components/sections/definitions.py (WALL_FALLBACK_D25_S200_LAYOUT), tests/test_wall_fallback_d25_s200.py, engineering/run_configs/RunConfig_KOBE_FULL_NBC105_RAYLEIGH_D25_WALL_20261211.json, engineering/proposals/fvd_tan2014_lot2_storey3_runperiod_SIGNED_TESTRUN/, docs/validation/20261211_NBC105_RAYLEIGH_PERIODS_WALL_FALLBACK_FVD_TESTRUN_SIGN.md, docs/validation/20261211_CONSISTENCY_AUDIT.md rows 2 and 7, tools/build_review_package.py, TO_BE_REVIEWED/.
Signing: done only because the user instructed "Sign it if taken as literature for test run"; reviewer text states it is not an independent review. Original unsigned lot kept.
NBC: the code text was not available; the 5 % and mode choices rest on repo citations. No default changed. Evidence: damping audit run offline with real periods (dt bound 0.01 s met); plan accepted; no new run.

## Correction 2026-12-11 (later)
The first version of the NBC Rayleigh config used 5 % inherent damping (`inherent_damping_five_percent`). That misread NBC 105:2025 8.1.1.5 (a 5 % cap for the elastic case; 9.3.1.5 counts hysteretic dissipation as part of damping). Config now uses 2.5 %, no opt-in. Clause readings are from docs/NLTHA_READINESS_REFERENCE_MAP_20261128.md (earlier direct PDF reading); the PDF is not in this container.
