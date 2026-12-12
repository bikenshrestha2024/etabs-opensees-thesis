# Edit record: damped NLTHA minimum literature input register

- Date: 2026-12-12
- Model: Claude Sonnet 5.5 (session label)
- Files: components/nonlinear_time_history/damped_nltha_input_register.py (new), components/model/readiness_workbook.py (sheet), components/nonlinear_time_history/README.md, docs/source/components/nonlinear_time_history/damped_nltha_input_register.py.md, tests/test_damped_nltha_input_register_20261212.py
- Why: user's focus is the damped (FVD) outrigger NLTHA on a literature basis; one register of every input with value, unit, register key and status, gaps left as gaps.
- Findings: (1) the KRYLOV_FIRST replays are the conventional lot (no FVD catalog); (2) the storey-3 Lot-2 linear Tan candidate has Cd 6.6e5 to 7.3e5 kN s/m, alpha 1, and reaches the rated 2000 kN (Ozkaya 2026) at 2.7 to 3.0 mm/s, so it cannot be built as sized; its first-mode added damping is only 2.2 to 3.0 percent; (3) no register value exists for FVD temperature dependence or fatigue; (4) inherent damping in the replay is 0.025, literature uses 0.02 to 0.05.
- Not changed: lots, signing, solver, defaults. Lot sign-off needs a named reviewer.
