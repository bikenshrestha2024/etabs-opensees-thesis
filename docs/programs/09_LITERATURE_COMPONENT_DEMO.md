# 09 — Literature component demonstrations

**Current launcher:** [`15_LITERATURE_COMPONENT_DEMO.py`](../../15_LITERATURE_COMPONENT_DEMO.py)  
**Historical command:** `python tools/run_workflow.py 17_LITERATURE_COMPONENT_DEMO.py` (compatibility dispatcher).

## Goal
Literature component demonstrations. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `15_LITERATURE_COMPONENT_DEMO.py` and run. Alternatively from the repository root invoke `python 15_LITERATURE_COMPONENT_DEMO.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)


## Run ownership and source evidence

Choose an existing output owner in Module 15. The shared writer creates a fresh case under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/LITERATURE_PORTAL/`. The command-line interface uses `--output-root "<existing-owner>"` for the same structure. The original AT2 bytes are read once, and both case summaries carry the same SHA-256. [CLI and bundled record](../../benchmarks/README.md)

The viewer opens a completed managed case from its root or `02_RESULTS`, and it can still open saved flat and history-only exports. Failed managed runs retain the log and any partial histories. Use the separate folder picker to export PEER wall material cards. This isolated portal demonstrates the teaching model. Project-specific calibration and engineering acceptance have separate checks. [Technical review](../source/components/nonlinear_time_history/literature_demo.py.md)

The V137 archive audit verifies the saved portal histories and the single-cell wall capability result. Open a managed copy’s `02_RESULTS/RC_Portal_Direct_Integration` in **View saved graphs / animation**. The audit identifies the refined histories as absent and keeps the outputs in their historical teaching scope. [V137 archive audit](../source/tools/audit_v137_worked_example_archive.py.md)

## Published component parameter mappings

The separate reference runner writes specimen mappings and optional native component checks using the existing OpenSeesPy environment. See the [command and output formats](../source/components/validation/literature_component_mapping.py.md) and the [exact tables and unresolved project evidence](../validation/20261207_NLTHA_OPEN_PARAMETER_MAPPING.md).
