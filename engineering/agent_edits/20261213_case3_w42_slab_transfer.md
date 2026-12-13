# Case 3 W42 source-mesh slab transfer (2026-12-13)

Codex desktop (OpenAI), based on GitHub main 6c1c164. Extended the existing coupling-beam probe with a separate, model-bound bay route. The load comparison uses the archived Storey 17 geometry, archived Kobe materials, and the original slab pressure audit. The selected strips use local cut boundaries and only slab loading. Full-project supports, gravity basis and seismic weight are unchanged.

Native OpenSeesPy 3.8.0 completed the same ten increments at 1e-6 and 1e-5 for both model variants. Both vertical balances close within 0.00045 kN. This verifies a numerical load path for the isolated model. Source EDB/workbook equivalence, project reinforcement/hinge calibration, and full-building adoption remain open. See the source guide for setup, cited parameters, limitations, and results.
