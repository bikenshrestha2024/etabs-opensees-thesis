# 2026-12-12 Direct OpenSees gravity run and ETABS/OpenSees mode separation

- Model/tool: Claude Sonnet 5.5 (session label), Claude Code cloud session
- Request: run gravity directly on the already converted OpenSees model without an ETABS file; keep ETABS comparison and direct OpenSees operation separated in the GUI and the modules.
- Added: `components/gravity/direct_opensees.py` (CLI and function), `components/gravity/runner_source.py` (runner text moved out of the tkinter GUI, behaviour unchanged), `components/shared/execution_mode_boundary.py` (registry), GUI section A "Run direct OpenSees gravity (no ETABS)" with the comparison items regrouped under section B, `docs/architecture/ETABS_COMPARISON_VS_DIRECT_OPENSEES_20261212.md`, tests `tests/test_direct_opensees_gravity_20261212.py`.
- Moved: `PROJECT_PRIMARY_32` now lives in `components/model/support_case_contract.py`; `etabs_reaction_support_filter` re-exports it. `native_edges` imports the runner from `runner_source`.
- Basis: the model builder already selects PHYSICAL_32 without an ETABS table when the gravity-GUI flag is absent (`components/model/assembly.py`); the direct path removes the ETABS environment variables and sets `OPENSEES_SUPPORT_CASE`.
- Not done: other analysis modules (modal, ESM, MRSM, LTH) are not registered as direct entries; the GUI is still one window; the 32-support ETABS reaction diagnostic and the verified-beam rebuild stay ETABS-side.
- Result of a direct run is a numerical solve only: `DIRECT_OPENSEES_NUMERICAL_SOLVE_NOT_COMPARED_WITH_ETABS`, engineering acceptance NOT_VERIFIED.
- Package-wide boundary test added: all importable modules of modal, equivalent_static, response_spectrum, linear_time_history, nonlinear_time_history, model, gravity load no ETABS-comparison or GUI module; evidence_workflow registered ETABS-side.
