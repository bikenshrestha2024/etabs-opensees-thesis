# load_review.py — source documentation

**Python source:** [components/gravity/load_review.py](../../../../components/gravity/load_review.py)
**Git baseline content SHA:** d067f582ea68e5a87ee2e508acf5c006686ecfb4
**Subsystem:** Gravity-load and support equilibration
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the gravity implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## Synchronous detail-filter snapshot (2026-12-01)

The read-only detail refresh captures each Tk filter value once, then applies the original string comparison in the existing key order. Inactive filters are skipped; selecting All on every control returns the same ordered row references in a new list. Treeview insertion, original signed load totals and display formatting are unchanged. The controls are assumed stable during a synchronous refresh; no background mutation or persistent cache is introduced. This is a software-only optimization, not an engineering-method change.

Executed headless Tcl 8.6.16 / CPython 3.13.5 comparison of the original comprehension and exact replacement helper on 60,000 synthetic source rows (seed 1928, two active filters): five pairs, medians 204.013 ms and 19.930 ms (10.24x). All selected dictionaries and object identities matched (6,586 rows); an additional 108 filter combinations on 500 rows preserved selection identity, order and unfactored sums. See the agent-edit record for raw timings and output digest. The benchmark excludes Treeview insertion, full GUI refresh and native ETABS; peak memory not measured. Production regression added; CI pending.
