# load_and_diaphragm_audit.py — source documentation

**Python source:** [components/model/load_and_diaphragm_audit.py](../../../../components/model/load_and_diaphragm_audit.py)
**Git baseline content SHA:** 99ee638b3aa4e58c2a152af48a09807fb2eec661
**Subsystem:** ETABS geometry/mass/constraint and model assembly
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the model implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

Use [Export load purposes to Excel and JSON](load_audit_review.py.md) to review the two existing load audits together. It records the full-gravity, seismic preload and seismic mass factors, reconciles native object and pattern totals, and preserves each original audit.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R02 R10 R12. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-12-01 — exact-output performance optimization

Construct the invariant frame/wall node union once per audit. The same membership, iteration order for numeric sums, signs, factors and reported fields remain unchanged. Feed the same sorted relative paths and binary source bytes into SHA-256 incrementally in 1 MiB reads. No persistent cache or source normalization. A fixed tree retains its digest; source edits correctly change it.

Controlled Linux Python operation benchmarks (five repeats, median elapsed; separate tracemalloc peak): 64 binary files of 524,291 bytes each, legacy 42.77 ms / 67,164,346 bytes, streamed 22.64 ms / 1,622,850 bytes; exact digest match. 6,000 connectivity intersections with 8,000 frame and 6,097 wall tags: 705.69 ms versus 3.11 ms; identical counts. Isolated operation timings only. New test: `tests/test_load_path_audit_performance.py`. Full CI and Windows native verification are separate.

### Repeated-area geometry and citation normalization (2026-12-01)

Reuse object area, centroid and connection count only for the current audit invocation. Geometry is immutable within the synchronous audit; each original load record still accumulates its own nodal vector in the same order and checks force and moments independently. Do not factor the per-load vector or change numerical tolerance. The cache is discarded after return; a new source geometry is recomputed on the next audit. The test covers positive/negative/zero loads, a changed area on the next invocation, and deterministic conversion counts.

Fresh Linux Python 3.13.5 operation-loop benchmark: 250 objects, 16 cells each, 1,500 loads (six pressure values including zero and negative). Seven elapsed repetitions, median 66.930 ms baseline versus 36.705 ms with reuse (1.82×, 45.16% lower elapsed). Exact equality of all 1,500 tuples of area, resultant, actual/expected force/moments, error and connection count. The benchmark excluded I/O and used synthetic coordinates; it is not whole-audit or native solver timing. Peak memory not measured for this second benchmark; the cache stores one small record per loaded object.

Document all four public functions with the existing REF convention. The first PR CI showed 2,526 passing tests, 7 skips and one failing stale citation exception; remove the resolved entries from the existing ratchet, not the assertion. Full CI for the new head remains required.

## Checking a horizontal rigid floor

`rigid_floor_check(data)` validates the saved 3D node map in metres. Each group requires a distinct reference, finite coplanar coordinates, no repeated members and no in-plane support overlap. A regular rigid assembly must include every floor node. The check returns counts and the intended six-DOF constraint policy. The solver creates the reference at the saved coordinates, fixes only its unused DOFs 3, 4, 5 and issues `ops.rigidDiaphragm(3, reference, *nodes)`. For small rotations this gives Ux = Ux₀ − Δy Rz₀ and Uy = Uy₀ + Δx Rz₀. Member Uz, Rx and Ry stay outside that constraint. Keep independent vertical slab-to-beam and slab-to-wall load paths. Avoid chained constraints on retained nodes. [OpenSees rigidDiaphragm](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/rigidDiaphragm.html) and [Transformation](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/constraint/TransformationMethod.html).

This is a kinematic check. Separately compare horizontal displacements with a semi-rigid model at the same points under matched loading. See [NBC 105:2025 §2.2.4 D–E](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=35).
