# Outrigger reduced-order model for damper sweeps (20261213)
Model: Claude Sonnet 5.5 (session label)
Branch: claude/ml-surrogate-nltha-20261213
Files: components/nonlinear_time_history/outrigger_rom.py, docs/source/components/nonlinear_time_history/outrigger_rom.py.md, tests/test_outrigger_rom_20261213.py, components/nonlinear_time_history/README.md (37 modules).
Evidence: 3 new tests pass; bare period matches target; damped runs reduce roof displacement; dashpot energy stays below input work.
Limits: not calibrated against the full OpenSees replays (their histories were gone from the container); mass basis in the check run was dead load only, not NBC 105:2025 Table 5-1. No readiness flag, lot or approval changed.
