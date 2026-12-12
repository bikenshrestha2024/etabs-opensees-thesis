# components/model/input_identity.py

Reads which outrigger storey an exported model really carries, from the geometry of `OpenSees_Complete_Model_Data_V118.json`
(column end elevations give the storeys, brace roles come from `brace_lot_plan.classify_model_brace_roles`). Nothing is fixed in code.

- `input_identity(model_data, source_edb=None)` returns `label` (for example `OUTRIGGER_STOREY_13_OF_25`), `outrigger_storeys`
  (levels with conventional-outrigger braces), `cap_truss_storeys`, the braced levels with z/H and role counts, and `source_edb`.
- `verify_expected_outrigger_storeys(identity, expected)` raises `ValueError` when the analyst declared other storeys than the data hold.

## Input, process, output cycle
`direct_existing_model` calls both before the costly gravity and NLTHA stage: it prints `[INPUT IDENTITY] ...` with the model folder and
source EDB, stores `input_identity` in the preflight manifest, and, with `--expect-outrigger-storey N [N ...]` (config key
`expected_outrigger_storeys`), refuses a model folder whose braces sit at other storeys. Declare the storey you intend to study on every
run: a wrong folder then stops the run instead of silently analysing another file.

Units: metres. No solver call. A matching identity is not engineering acceptance of the model.
