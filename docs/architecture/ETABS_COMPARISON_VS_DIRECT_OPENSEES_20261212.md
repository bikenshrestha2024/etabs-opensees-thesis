# ETABS comparison and direct OpenSees operation (2026-12-12)

Rule: the converted OpenSees model folder is the input of every direct run; ETABS files are needed only to compare, never to run.

| Mode | Needs ETABS file, tables or API | Entry | Modules |
|---|---|---|---|
| Direct OpenSees gravity | No | GUI section A, `python -m components.gravity.direct_opensees` | `direct_opensees`, `runner_source`, `solver_stack`, `support_scenarios`, `storey_loads`, `output_ownership`, `model.assembly`, `model.input_identity`, `model.support_case_contract` |
| Direct OpenSees NLTHA | No | `31_DIRECT_EXISTING_NLTHA.py`, `components/nonlinear_time_history/direct_existing_model.py` | `direct_existing_model`, `building_exploratory` |
| ETABS comparison and verified-source workflow | Yes (tables, EDB or API) | gravity GUI section B | `gui_and_reports` (comparison part), `comparison_bundle`, `three_case_comparison`, `etabs_reaction_support_filter`, `native_reference_select`, `native_edges`, `validation_scorecard`, `source_load_reconciliation`, `validation.gravity_etabs_offline` |

Enforcement: `components/shared/execution_mode_boundary.py` and `tests/test_direct_opensees_gravity_20261212.py` import each direct module in a fresh interpreter and fail if an ETABS-comparison or GUI module is loaded. The 32 support tags moved to `components/model/support_case_contract.py` for this reason (`etabs_reaction_support_filter` re-exports them).

Package-wide check: every importable module in `modal`, `equivalent_static`, `response_spectrum`, `linear_time_history`, `nonlinear_time_history`, `model` and `gravity` (except the registered ETABS-comparison modules) loads no ETABS-comparison or GUI module in a fresh interpreter (101 of 111 scanned modules clean at the time of writing; the 7 GUI facades that need root launchers cannot be imported alone and are skipped; `evidence_workflow` imports `comparison_bundle` and is registered on the ETABS side).

Not yet separated: the gravity GUI is still one window (section A direct, section B comparison); modal, ESM, MRSM and linear time history have no registered direct entry in this registry; the ETABS-nonzero-reaction 32-support diagnostic and the verified-beam rebuild still need the ETABS table or workbook and stay on the comparison side. A direct run is a numerical solve, not engineering acceptance.
