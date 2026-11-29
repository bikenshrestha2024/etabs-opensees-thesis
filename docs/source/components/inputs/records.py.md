# records.py — source documentation

**Python source:** [components/inputs/records.py](../../../../components/inputs/records.py)
**Git baseline content SHA:** 8698c2cad0904267bd98d37cfcd5dbdbf4610617
**Subsystem:** ETABS/source inputs and earthquake motions
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the inputs implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-11-29 — shared time-column input integrity

The canonical `_read_peer_text_record` previously extracted number substrings from every line, skipped malformed rows and accepted extra columns; for example `0.005 nan 0.2` became a valid 0.2 acceleration. It also truncated exponent-form DT declarations and could treat numerical header metadata as acceleration data. The time-column branch now parses only after its existing heading, requires exactly two whitespace-separated finite numeric fields per nonblank row, and reports the offending line. DT supports signed scientific notation and must be finite positive. Existing sample order, units, zero-start requirement and time spacing checks are retained; the AT2 body tokenization is unchanged and still requires independent hardening. Two-column CSV/comma formats are not silently inferred; use the documented whitespace export. Local test-driven replay copied the complete retrieved function into an isolated module with real temporary inputs: 5 failed subtests and 1 error before, all 3 methods (5 malformed rows, 1 header/DT case and 2 valid formats) passed after; compilation passed. Production-module regression is submitted to CI. No native ETABS/OpenSees analysis or original waveform inspection performed.
