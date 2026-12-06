# wall_topology.py — RCC core opening presence and geometry audit

**Implementation:** [wall_topology.py](../../../../components/nonlinear_time_history/wall_topology.py).

The current thesis system contains openings. A `THESIS_NLTHA` run requires a **nonempty ETABS-reviewed `wall_openings_manifest`**; `verify_project_opening_manifest_required` checks source presence (not yet geometry), while `write_opening_report` compares each rectangle with the assembled wall quads and blocks filled/not-bordered openings. A missing or empty manifest can no longer be interpreted as an approved core mesh for thesis-intent analysis. Exploratory probes may run with explicit `UNVERIFIED_NO_MANIFEST` status.

**Limitations:** Only axis-aligned rectangular XZ/YZ void checks. Irregular re-entrant core junction geometry, inclined panels, coupling-beam cyclic behavior, web/flange corner continuity, reinforcement and actual capacity still require direct ETABS/native validation. Sources are the user's actual ETABS files and official OpenSees 3D E-SFI material/element documentation; do not infer physical openings from paper models.

**Tests:** [verify_wall_openings.py](../../../../tests/verify_wall_openings.py).

[Full P0 audit](../../../review/01_WALL_GEOMETRY_MATERIALS_FIRST_STEP.md).

## Operation-local geometry reuse (2026-12-01)

For repeated declarations, reuse the exact converted wall ordinates separately for each XZ/YZ plane. The source order, transverse-distance predicate, rectangle predicates, tolerance and output order remain unchanged. No rounding or solver change; a single declaration does not retain prepared geometry. Each call builds a fresh cache; do not mutate model geometry during a call. Temporary memory grows with wall corners and at most two planes.

A fresh, executed differential benchmark of manually transcribed complete original and revised validate_openings bodies (CPython 3.13.5, synthetic 4,000 quads, 16,000 nodes, 24 mixed-plane declarations, five alternating pairs, seed 1928) returned identical full reports on every call. Median 291.937 ms versus 140.979 ms (2.07x); Python traced peak allocations 52,138 versus 4,913,790 bytes measured separately from timing. This supersedes the earlier kernel timing, which could not be independently substantiated in the current review. It is not a native solver or full-workflow benchmark. The repository regression compares repeated declarations with independent single-declaration calls, verifies fresh geometry after mutation and retains missing-mesh checks. See the agent edit record for raw timings. CI and native evidence remain separate gates.

The optional `expected_sha256` binds a geometry report to the declaration bytes read during direct-run preflight. The report records the digest and refuses changed declarations before screening the mesh.
