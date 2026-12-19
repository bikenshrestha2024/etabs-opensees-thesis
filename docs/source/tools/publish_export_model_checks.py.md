# Link slab weight and isolated Kobe results

[Source](../../../tools/publish_export_model_checks.py)

`python -m tools.publish_export_model_checks EXPORT OUTPUT` reconciles the source slab cell geometry, slab weight and first moments, and the applied vertical force at each receiving joint. Use the main Export case and an output folder for the CSV and JSON. The tool writes a verified-digest snapshot to Gravity. The geometry audit preserves the full-gravity and seismic-purpose load ledgers.

Add `--combined-trial TRIAL_FOLDER` to link the isolated Kobe XY result. The folder supplies `Combined_Trial_Receipt.json`, `Combined_Kobe_History.csv`, `Combined_Trial_Envelopes.csv` and `Combined_Trial_Gravity.csv`. The receipt binds the ETABS EDB, model, configuration, registered ground-motion pair, isolated trial scope, accepted time and component inventory. Each complete history must contain the full registered nominal clock. The run appears under Nonlinear time history. Use `--skip-slab-audit` to link only the component trial to an existing case.

The converter Results view and both linked OpenSees Studio editions use the same case manifest and digest-checked snapshots. The new entries represent an input and load audit and a solver-only isolated trial. The full-building Kobe cases have their own result identities and publication gates. [Registered ground motions](../components/nonlinear_time_history/soil_c_nltha_suite.py.md) · [Saved run discovery](../components/ui/opensees_studio_runs.py.md)

Use **Link signed ETABS audit** in the converter or Module 37, or pass `--skip-slab-audit --signed-etabs-audit AUDIT_JSON` to this tool. The audit must come from the saved EDB that produced the selected export. ETABS Comparisons shows the signed linear-add terms and the separate analysis run flags and output selections. For the ordinary negative EQX combination the EQX factor is −1. For the four combinations using a negative dependent P-Delta case, the case already applies −1 to its load pattern, so the combination adds that case with a factor of +1. The saved audit stays an input definition check, including when analysis remains blocked. [Native audit workflow](correct_etabs_pdelta.py.md)

The case table retains the native status code and displays the ETABS status label. A case can be enabled for analysis and still show **Not run**. [CSI `GetCaseStatus`](https://docs.csiamerica.com/help-files/etabs-api-2016/html/a24b2f43-be87-e0ff-587b-068339d9a350.htm)
