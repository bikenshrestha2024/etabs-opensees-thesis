# headless_run_tab.py

[REF docs/validation/20261210_FIRST_FULL_NLTHA_EXPLORATORY_RUN.md]

A separate tab in the nonlinear time-history window that runs the exploratory headless workflow directly: preflight, 0.05 s trial, plan, full record. It calls `tools/run_nltha_headless.py`; it does not set `approved_for_nltha`, does not alter any gate and labels the result exploratory (PEER 2015/12 literature values, engineering acceptance NOT_VERIFIED).

| Function | Purpose |
|---|---|
| `config_problems(config)` | reasons a RunConfig cannot launch (placeholders, missing folders or records, output equals model) |
| `trial_config(config)` / `first_full_run_config(config)` | 0.05 s trial copy / full record at dt_s 0.01 (NBC 105:2025 9.3.2.4) |
| `build_command(action, ...)` | argv for preflight, plan or run; `--allow-long` only for run |
| `write_config(config, path)` | writes a local copy; refuses to overwrite the shipped template |
| `build_tab(parent)` | Tk frame with fields, four numbered buttons, Stop (only the run this tab started) and a live log |

Limitations: the full record takes hours; the run is exploratory and cannot pass the production readiness gate.
