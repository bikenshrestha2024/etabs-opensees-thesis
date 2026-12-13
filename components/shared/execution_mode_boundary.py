"""Registry of the two execution modes: DIRECT OpenSees operation and ETABS comparison.

Direct modules operate on an already converted OpenSees model folder and must not import (at module load) any ETABS-comparison,
ETABS-table or GUI module. ETABS-comparison modules read ETABS tables, EDB files or the ETABS API and may import direct modules,
never the other way round. ``tests/test_direct_opensees_gravity_20261212.py`` checks every direct module in a fresh interpreter.
Add a module here when it gains a direct entry; do not move a module across the line without updating its guide.
[REF docs/architecture/ETABS_COMPARISON_VS_DIRECT_OPENSEES_20261212.md]
"""

DIRECT_OPENSEES_MODULES = (
    "components.gravity.direct_opensees",
    "components.gravity.runner_source",
    "components.gravity.solver_stack",
    "components.gravity.support_scenarios",
    "components.gravity.storey_loads",
    "components.gravity.output_ownership",
    "components.model.assembly",
    "components.model.input_identity",
    "components.model.support_case_contract",
    "components.nonlinear_time_history.direct_existing_model",
    "components.nonlinear_time_history.building_exploratory",
)

ETABS_COMPARISON_MODULES = (
    "components.gravity.gui_and_reports",
    "components.gravity.comparison_bundle",
    "components.gravity.three_case_comparison",
    "components.gravity.etabs_reaction_support_filter",
    "components.gravity.native_reference_select",
    "components.gravity.native_edges",
    "components.gravity.evidence_workflow",
    "components.gravity.validation_scorecard",
    "components.gravity.source_load_reconciliation",
    "components.validation.gravity_etabs_offline",
)

# Fragments that identify an ETABS-side or GUI module name in ``sys.modules``.
FORBIDDEN_FOR_DIRECT = tuple(m.rsplit(".", 1)[1] for m in ETABS_COMPARISON_MODULES) + ("tkinter",)

# Packages whose every importable module is a direct OpenSees compute module (GUI facades that need root launchers excluded by import failure).
DIRECT_PACKAGES = ("modal", "equivalent_static", "response_spectrum", "linear_time_history", "nonlinear_time_history", "model", "gravity")
