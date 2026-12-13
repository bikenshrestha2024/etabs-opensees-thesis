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

## Carry the geometry across the export and analysis

For the Storey 13 ETABS variant with a cap, enter **13** and **25** in the expected outrigger and cap fields if you want to assert both locations. For a conventional outrigger plus belt truss case without a cap, leave the expected cap field blank. With blank fields the worker derives the layout from the selected ETABS export. Roof geometry can establish a cap when braces occupy the roof storey. A lower braced storey keeps its outrigger and belt classifications even if it is the highest braced level. The conversion worker checks the generated geometry before it publishes completion. A mismatch leaves the import incomplete. CLI imports accept `--expect-outrigger-storey 13 --expect-cap-storey 25`. The same flags apply to the direct NLTHA runner. The standalone NLTHA GUI provides both fields.

New assemblies record a SHA-256 of node coordinates and frame and shell connectivity in the assembly report. The shared model builder checks this digest before elastic or nonlinear analysis. OpenSees Studio and direct NLTHA check it during preflight. The geometry digest permits a reviewed material-only draft while the existing configuration check still governs material and load inputs. Legacy exports without a recorded geometry digest can be inspected and explicitly checked against the declared storeys.

When an EDB is selected in the main window, project analysis tools check its file digest against the selected export receipt or verified rebuild. A main-window NLTHA launch also binds its worker to the selected geometry, including when a Taylor scenario is staged from it.

If an older assembly report assigned a false cap to a cap-free model, regenerate the export from the same ETABS input to refresh the recorded identity.
