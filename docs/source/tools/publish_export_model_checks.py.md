# Link slab weight and isolated Kobe results

[Source](../../../tools/publish_export_model_checks.py)

`python -m tools.publish_export_model_checks EXPORT OUTPUT` reconciles the source slab cell geometry, slab weight and first moments, and the applied vertical force at each receiving joint. Use the main Export case and an output folder for the CSV and JSON. The tool writes a verified-digest snapshot to Gravity. The geometry audit preserves the full-gravity and seismic-purpose load ledgers.

Add `--combined-trial TRIAL_FOLDER` to link the isolated Kobe XY result. The folder supplies `Combined_Trial_Receipt.json`, `Combined_Kobe_History.csv`, `Combined_Trial_Envelopes.csv` and `Combined_Trial_Gravity.csv`. The receipt binds the ETABS EDB, model, configuration, registered ground-motion pair, isolated trial scope, accepted time and component inventory. Each complete history must contain the full registered nominal clock. The run appears under Nonlinear time history. Use `--skip-slab-audit` to link only the component trial to an existing case.

The converter Results view and both linked OpenSees Studio editions use the same case manifest and digest-checked snapshots. The new entries represent an input and load audit and a solver-only isolated trial. The full-building Kobe cases have their own result identities and publication gates. [Registered ground motions](../components/nonlinear_time_history/soil_c_nltha_suite.py.md) · [Saved run discovery](../components/ui/opensees_studio_runs.py.md)
