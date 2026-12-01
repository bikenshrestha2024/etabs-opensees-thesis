# response_inventory.py — source documentation

**Python source:** [components/validation/response_inventory.py](../../../../components/validation/response_inventory.py)
**Git baseline content SHA:** 02ed0180b37f7cf66b03d826079c425d7e106c0c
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


## 2026-12-01 — reuse exact-elevation gravity response minima

Saved gravity reporting originally scanned all nodes for every distinct six-decimal rounded elevation, selected nodes with the exact original strict `abs(raw_z - z) < 1e-5` m predicate, and selected the most negative signed vertical displacement (not the maximum absolute displacement). The run-local index retains the original source object and original position of the first minimum for each **exact** raw elevation. The same original sorted rounded-level sequence and strict predicate are evaluated against that index; equal displacement values across raw elevations use original position to reproduce the original first tie. Overlapping windows are deliberately retained, not partitioned. Nonstandard or malformed records use the original incremental generator, preserving earlier emitted rows and existing failure behavior. Empty inputs remain empty. All saved action rows, units, status, path checks and output scope remain unchanged. No source solver response or engineering criterion is modified.

Executed local copied-body benchmark in Linux CPython 3.13.5: seed 7821, 11,097 synthetic records generated in order with tag=i+1, z_m=rng.choice([.95*k for k in range(101)]), uz_m=rng.uniform(-.025,.005), i=0..11096. Seven alternating repetitions of full selection including grouping; fixture allocated outside timing; original median 51.935783 ms, indexed median 6.488408 ms (8.0044x). All 101 selected original object identities matched in order for each repetition. 250 further randomized tie, overlapping-tolerance and signed-zero fixtures matched exactly by identity, with the same RNG continuing after fixture creation. Compact JSON SHA-256 of selected rows: 46e418a1c5f45117b08ee81c444a09bae1936305c5dc2c167ef7522d7fb3e25d. Raw timings in agent-edit record. Peak memory not measured, saved-report I/O and full report/native gravity runtime not measured. Index is most beneficial for repeated elevations; may offer little benefit for many unique elevations. Regression in tests/test_design_checks_canonical_v135.py covers randomized exact identity, overlap, tie order, empty and malformed late-level records. One legacy public reference-tag exception resolved and existing function indentation normalized to four-space levels. Native source/force/displacement equivalence and structural acceptance remain NOT_VERIFIED.
