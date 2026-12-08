# results.py — source documentation

**Python source:** [components/ui/results.py](../../../../components/ui/results.py)
**Git baseline content SHA:** 540f09cfc9a038e281ddadeb0e031755ebf74ab4
**Subsystem:** Modern GUI and data display
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the ui implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

For compact runs and earlier runs with a case manifest, the modal viewer selects results from `02_RESULTS` only after the same-state manifest records `COMPLETED_SOLVER_ONLY`. When a newer run lacks completion evidence, the viewer can still show the most recent eligible result. Pre-manifest results keep their historical lookup. [Modal output guide](../../../programs/11_MODAL_ULS_SLS.md)

The overlay and side-by-side comparison views display saved results without writing files. **Export comparison PNG** checks that the same source JSON bytes are still available, then creates a fresh `MODAL_COMPARISON` diagnostics run. The `Modal_Comparison.json` report names relative source paths, their hashes, any missing state, and the figure hash. A rendering failure leaves a failed case. [Output guide](../../../programs/11_MODAL_ULS_SLS.md#export-a-saved-comparison)

## Research and standards
Relevant register IDs: See module's underlying computational dependencies. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)
