# ETABS source node identity and coincident-point ambiguity

[Implementation](../../../../components/model/source_node_identity.py) · [Unit tests](../../../../tests/test_source_node_identity_conversion.py)

This module protects the **physical identity** of distinct ETABS source point objects when the OpenSees wall/slab mesher creates nodes using an XYZ lookup (rounding to eight decimals). Previously `_mesh_areas` created a mapping with a dict comprehension: when two distinct source tags shared the same XYZ, **the later tag silently replaced the earlier one**. Consequently a shell corner or an interior frame cut could be attached to the wrong original node, bypassing the source's separate joint, release, interface or multipoint-constraint meaning.

`unique_coordinate_lookup(source_nodes)` performs the same coordinate matching when source nodes are unique. If it encounters different source tags with the same rounded XYZ, it fails early with a traceable error. It **does not silently merge tags**, constrain/ground-fix nodes, add `equalDOF` or otherwise guess the ETABS physical relationship. Source geometry with intentionally coincident but independent nodes needs explicit native joint connectivity/constraint evidence and a reviewed conversion procedure before the source can be meshed safely.

`audit_node_map_identity(topology["node_map"])` is read-only and reports source/solver point coordinates, coordinate collisions, reused solver tags and incomplete source coordinate evidence. The [native gravity equivalence preflight](../validation/gravity_native_equivalence_preflight.py.md) now includes `source_node_identity_audit`. A clean unique-tag audit is **not** proof of equivalent native analytical mesh/auto-edge constraints or source point reaction attribution.

## Case and numerical scope

- 32 physical foundation support joints + 44 shear-wall mesh points remain separate classes. Coincident source points are **not** evidence for adding physical foundation supports.
- Full gravity comparison remains **100% dead + 100% live** (`GRAVITY_1.0D_1.0L`). Seismic mass is separate, governed by NBC 105:2025 §5.2 Table 5-1. The helper does not change load factors.
- The previously rebuilt ETABS-elastic 32-support maximum gravity reaction error remains **768.045 kN**, **not solved or re-evaluated** by this change.
- No private ETABS EDB or source full-model analysis was run to establish whether the specific current study export has coincident distinct tags.
- Diagnostic status: `SOURCE_NODE_IDENTITY_UNIQUE_NOT_NATIVE_VERIFIED`, `COINCIDENT_DISTINCT_SOURCE_NODES_REQUIRE_NATIVE_REVIEW`, `NONUNIQUE_SOURCE_TO_SOLVER_TAGS_REQUIRE_NATIVE_REVIEW`, `SOURCE_NODE_COORDINATES_INCOMPLETE` or `SOURCE_NODE_MAP_UNAVAILABLE`.

Use `python -m unittest -v tests.test_source_node_identity_conversion` locally for synthetic source/assembly verification. Native ETABS/OpenSees 3D joint connectivity, source node releases/MPCs and same-model reaction comparison must be checked independently.

## 2026-11-30 — bidirectional point identity
The coordinate lookup rejects duplicate normalized positive-integer solver IDs before meshing. The offline point-map audit now checks ETABS point name -> solver tag and solver tag -> ETABS name/coordinates, normalizes integer aliases and reports malformed/missing identities as incomplete. It retains exact repeated rows without treating them as distinct points. Existing non-unique and incomplete status codes continue to block native preflight. These are source-map software checks, not proof of native mesh equivalence.


## 2026-12-01 — avoid sorting singleton identity groups

The read-only point audit builds exactly the same coordinate/tag/name maps and validates every original row as before. A group containing one row cannot have two distinct tags, names or coordinates, so filter singleton groups before sorting and testing distinct values. For every multi-row group retain the original distinct-value predicates, key ordering, row ordering, total counts, first-20 samples and diagnostic precedence. Exact repeated rows remain non-conflicting. No geometry, coordinate precision, restraint, solver node or native status change.

Measured only the three conflict-report comprehensions (not input parsing or a complete model): Linux Python 3.13.5, 11,097 unique synthetic rows, 100 exact repeats, 40 additional rows for each of three conflict types; shuffled with seed 7821; 11,317 total rows, 11,177 groups per map, 40 reported conflicts per category. Nine alternating elapsed repetitions, median 31.714488 ms before and 1.462122 ms after (21.69x on this stage). Ordered output lists matched exactly. A separate deterministic randomized check (seed 937, 200 sample sizes 0–199, 10 possible values per identity dimension) also matched. The benchmark executed the copied old and new conflict-report loops over already-built maps; no I/O, native source EDB or peak memory measurements. Speedup depends on the proportion of singleton groups. Regression tests exercise more than 20 conflicts, ordering, malformed rows and normalized aliases. Full CI required before merge.
