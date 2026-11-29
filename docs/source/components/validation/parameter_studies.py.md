# parameter_studies.py — source documentation

**Python source:** [components/validation/parameter_studies.py](../../../../components/validation/parameter_studies.py)
**Git baseline content SHA:** 66e4fb5ea58d24f291db7715f60bfa7c645489d5
**Subsystem:** Code criteria, benchmark comparison and experimental evidence
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the validation implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R04 R05 R10 R12 R13. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-11-29 — loading protocol validity

Stage 03 material studies now reject empty CSV histories, empty target lists and nonfinite generated or CSV samples before native execution. Valid ordered CSV histories and cyclic ramp generation remain unchanged. No constitutive parameter or solver tolerance changed. Isolated local unittest replay of the exact protocol and ramp functions: 8 invalid cases failed to reject before the correction; 3 test methods passed after, covering 8 invalid inputs and 2 valid-history assertions. Compilation passed on the extracted functions and tests. Full-module and repository CI pending. This does not validate measured CSV coverage, native response finiteness, physical material calibration, or full-building analysis.
