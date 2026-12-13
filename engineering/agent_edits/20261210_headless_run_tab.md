# Edit record 2026-12-10: exploratory headless run tab

- Model: Claude Sonnet 5.5 (session label)
- Preflight: contract read (32 supports + 44 mesh points; no gate change; no approval flag set).
- Added `components/nonlinear_time_history/headless_run_tab.py` and a tab "Exploratory full run (headless)" in the NLTHA window (`runner_and_gui.py`). It wraps `tools/run_nltha_headless.py` (preflight, 0.05 s trial, plan, run). It labels runs exploratory and never sets `approved_for_nltha`.
- Tests: `tests/test_headless_run_tab.py` (pure helpers). The Tk tab itself was NOT opened (no tkinter in the container).
- Checked, not changed: the shipped Kobe X/Y files match the Kobe A/B register hashes (`verify_runner_pair` returns event Kobe). The older note that they fail the hash gate is corrected in `docs/validation/20261210_FIRST_FULL_NLTHA_EXPLORATORY_RUN.md`.
- Open, needs your data or a Windows run: wall boundary reinforcement mapping (needs the real wall reinforcement schedule), FVD/BRB fatigue and experimental qualification, SeismoMatch scale logs and a named reviewer for the gated template.
