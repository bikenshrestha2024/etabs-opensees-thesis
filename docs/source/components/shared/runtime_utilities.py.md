# runtime_utilities.py — source documentation

**Python source:** [components/shared/runtime_utilities.py](../../../../components/shared/runtime_utilities.py)
**Git baseline content SHA:** ffeaa5d36060e4ea5e81304deacc2729b6cd1aad
**Subsystem:** Solver, logging and response numerical utilities
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the shared implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: See subject-specific source citations. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-12-06 — Exact excitation direction boundary

Baseline commit: `dd57abac103291739d9361725991b3771892ce88`; original source blob `46cf5a34aa780ec844a2767097ab566a54efa26e`.

`add_path_excitation` is shared by the active linear and nonlinear time-history runners through `OpenSees_Runtime_Utilities_V117.py`. The former `int(direction)` check accepted fractional values by truncation and accepted True as DOF 1. The new check rejects nonintegral or Boolean directions before any solver query or mutation; existing valid integer inputs, integer strings and integral numeric values retain the exact command, scaling, time step and tag-allocation behavior.

Reproduce with `python -m unittest discover -s tests -p test_shared_excitation_direction.py -v`. Isolated local replay using the exact baseline source blob: 2 test methods, 4 failures and 2 errors before correction; 2 passed after correction (11 invalid and 5 valid subcases). Compilation of the isolated source/test fixture passed. Mocked command contract only; full repository CI, native OpenSees/ETABS and model-specific acceptance not established by this replay. No performance improvement claimed. No load, mass, model, solver algorithm, tolerance or engineering acceptance changes.

References: [OpenSees UniformExcitation command](https://openseespydoc.readthedocs.io/en/latest/src/uniformExcitation.html), [Path TimeSeries](https://openseespydoc.readthedocs.io/en/latest/src/pathTs.html).

`uniform_acceleration` obtains the signed, already scaled ground acceleration
at the current native time from UniformExcitation pattern tags. An unexcited
axis has a null tag. The model length conversion puts the values into m/s².
The helper does not interpret other OpenSees load-pattern types.
## Native solver identity

`native_solver_identity` records `ops.version()`, the imported platform backend, its package version and the checksum of the loaded extension file when available. Patched builds can preserve the release banner. The checksum distinguishes those builds without relying on the installed Conda package record. The coupling runner uses the same identity for both directions and checks it before reusing an archived attempt.
