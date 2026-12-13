# Edit record: KRYLOV_FIRST recovery option and coupon v2

- Model: Claude Sonnet 5.5 (session label)
- Code: components/nonlinear_time_history/runner_and_gui.py (algorithm order at depth 0 when `krylov_before_line_search`), building_exploratory.py (new `KRYLOV_FIRST` value, flag), direct_existing_model.py (CLI choice), ui/building_exploratory_gui.py (combobox value). Default `EARLY_ALTERNATIVES` unchanged. Test added in tests/test_direct_existing_nltha_20261122.py. Docs: runner_and_gui.py.md.
- Evidence: coupon v2 (docs/validation/20261212_ISOLATED_PANEL_COUPON.md). Building replays with KRYLOV_FIRST (baseline and 0.04 Ec lintel) started to 3.0 s; results pending.
- No tolerance, cap, subdivision depth or physical property changed. No acceptance claim.
