# Workflow navigation registry

`OPERATIONS` defines 34 stable semantic IDs, consecutive live display numbers, current executable filenames, and historical names. `CANONICAL` is the live root index; `LEGACY_CANONICAL` records the previous historical index. `resolve_launcher` resolves a semantic ID, current filename or old filename to the live owner. `proposed_migration()` retains the 56-path baseline-to-current map. Do not use display numbers as model identifiers or analysis-stage keys. See [compatibility CLI](../../tools/run_workflow.py.md) and [archived sources](../../../../archive/launchers/20261204_numbering_baseline/README.md).

Engineering ownership and physical evidence remain separate. Native Windows/Spyder and numerical regression remain unverified.

`Operation.compatibility_aliases` exposes all supported command names. For the main GUI it includes two earlier startup aliases kept in the [startup archive](../../../../archive/launchers/README.md). `proposed_migration()` still describes the 56-path numbering baseline.

## Launcher module documentation contract

All live numbered launchers carry a module docstring with `Workflow ID: <stable semantic identifier>` and an existing `[REF docs/...]` program-guide reference. Preserve original technical descriptions, units, limitations and historical engineering stage IDs. The registry regression checks these fields without importing or running the launchers. New thin GUI wrappers must identify the delegated implementation and distinguish startup from verified engineering results.


## Modules 01–09 integration

`numbered_input_command` resolves the existing 03/04/05/09 canonical scripts, with explicit state or measured CSV and output as applicable. Module 01 invokes these asynchronously in separate child processes and logs locally; Modules 02 and 06–08 delegate to their existing GUI owners through the selected-folder boundary. Registry identity is not physical acceptance. See the numbered program index.
