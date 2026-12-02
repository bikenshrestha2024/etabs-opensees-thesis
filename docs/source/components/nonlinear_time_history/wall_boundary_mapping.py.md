# Explicit confined shear-wall boundary mapping (research NLTHA)

Source: [wall_boundary_mapping.py](../../../../components/nonlinear_time_history/wall_boundary_mapping.py). Related: [Stage 38](../../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md), [wall topology](wall_topology.py.md), [research materials](research_building_materials.py.md), [concrete parameter register](../../../../LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md).

## Source and material definitions

Kristijan Kolozvari, Kutay Orakcal and John W. Wallace (2015), *Shear-Flexure Interaction Modeling for Reinforced Concrete Structural Walls and Columns under Reversed Cyclic Loading*, PEER 2015/12, Appendix B.3, specimen RW-A15-P10-S78, printed pages 89–91. [Report](https://apps.peer.berkeley.edu/publications/peer_reports/reports_2015/webPEER-2015-12-kolozvari.pdf). The 2D specimen used web and boundary panels with distinct ConcreteCM and vertical SteelMPF. The building uses the existing 3D E-SFI-MVLEM-3D element (Kolozvari, Lopez and Massone 2023, DOI 10.1016/j.engstruct.2023.116700). These are specimen transfers, not verified project detailing.

| Field | Web (printed) | Boundary (printed) |
|---|---:|---:|
| Concrete peak compression magnitude (ksi) | 8.09 | 10.479723 |
| Peak compression strain | -0.002371 | -0.005873 |
| Concrete modulus (ksi) | 5403.2172 | 5953.9187 |
| Compression shape rc | 15 | 12.072964 |
| xcrn | 1.022 | 1.023 |
| Tensile peak (ksi) | 0.335798 | 0.335798 |
| Tensile peak strain | 0.00008 | 0.00008 |
| rt | 1.2 | 1.2 |
| xcrp | 10000 | 10000 |
| Vertical yield (ksi) | 58.4103 | 69 |
| Vertical hardening | 0.02 | 0.005 |
| Horizontal rho | 0.0074 | 0.0082 |
| Vertical rho | 0.0074 | 0.0587 |
| Friction | 0.8 | 0.8 |
| Dowel coefficient | 0.01 | 0.01 |

Horizontal steel is the same web steel card; the boundary uses a separate vertical SteelMPF and confined ConcreteCM (GapClose 0). Convert ksi to MPa using 6.894757293168361 and MPa to kN/m2 exactly once. R0=20, normalized cR1=18.5/20=0.925, cR2=0.0015. Do not pass 18.5 as normalized cR1. The isotropic SteelMPF defaults are the same as the existing single-source card. The source uses confined concrete across the boundary macro-fiber; no separate out-of-plane cover layer is represented. Its very high vertical reinforcement ratio is specimen-specific and must not be assumed to be the thesis reinforcement.

## Local mapping workflow

1. Generate an unassigned inventory from the exact existing source data, without uploading the project model:

       python -m components.nonlinear_time_history.wall_boundary_mapping --model-data "MODEL/OpenSees_Complete_Model_Data_V118.json" --output "Wall_Inventory.json"

2. Save a separate copy as a manifest. In its panels list retain only the wall mesh panels with deliberately selected confined regions. Fill source (drawing/schedule reference, or explicitly stated research geometry assumption) and boundary_intervals_m. Intervals are measured in metres from actual ordered bottom node i toward bottom node j, NOT global X/Y, element centroid, object identifier alone, or a percentage of every mesh cell. The inventory has coordinates, property, zero-based shell_index and ordered nodes. A declared strip spans the whole panel height; a boundary starting/stopping within the panel height requires source remeshing first. The local inventory is not an automatically runnable map and does not guess boundary geometry. Internal mesh edges, openings, spandrels, wall junctions and flange interfaces do not automatically become confined.

Illustrative only, not thesis dimensions:
```json
{
  "profile": "PEER_B3_BOUNDARY_RESEARCH",
  "model_sha256": "<copy actual inventory hash>",
  "unlisted_policy": "UNCONFINED_WEB",
  "panels": [
    {"shell_index": 17, "source_object": "<actual object>",
     "property": "<actual property>", "nodes": [101,102,103,104],
     "source": "<drawing/schedule or research assumption>",
     "boundary_intervals_m": [[0.0,0.3]]}
  ]
}
```

3. Use the same model file and `--material-basis PEER_2015_12_SINGLE_SOURCE --wall-boundary-manifest Wall_Boundaries.json --check-only` in the Stage 38 direct CLI (other required arguments unchanged). The GUI also accepts the local manifest when full nonlinear walls and this material basis are selected. Remove --check-only to run the complete earthquake. Omit the manifest to retain the unmodified web-only baseline. Wall material overrides are rejected for the specimen mapping; a reviewed project-specific card is a future separate route.

4. Geometry checks bind exact model and manifest hashes, shell index, ETABS source object, property and ordered node tags. Reject overlapping, negative, out-of-range or tiny intervals, unsupported quads, duplicate shell indices and no selected boundaries. Retain original equally spaced macro-fiber cuts except when coincident within 1e-7 m with the exact declared boundary. Add exact boundary cuts, no fibre straddles a material interface, conserve width and physical thickness. This may increase macro-fiber count; no mesh node, load, mass, support, or element connectivity changes. Unlisted panels are explicitly web only and their count is reported. The manifest is hashed and pinned for both orientations. The material-assignment report exports the map, source identity, original width/height, region widths, and boundary FSAM card; native element labels store actual width/tag arrays. New tag 963000 is checked against property web FSAM tags.

## Verification and limitations

Tests in tests/test_wall_boundary_mapping.py verify geometry/width conservation, identities, source hash and stale-manifest rejection, material values and native mixed-FSAM small static load convergence. That is component-level numerical evidence, not cyclic experimental validation or a full-duration NLTHA. No project wall boundary width, reinforcement or confinement region is inferred. Actual project mapping must follow design/drawing evidence, including discontinuity at openings and changes in detailing with height. Preserve the 32 physical supports and all source seismic-mass / gravity contracts. No private input files are committed.

## Pier-level automatic mapping from explicitly declared geometry

Instead of editing every panel, generate a pier layout from reviewed drawings and the local wall inventory. Each declaration is a **solid vertical rectangular region** tiled by whole original wall mesh panels. A pier may span several source objects and panel rows; the start/end direction is arbitrary in the horizontal plane. Do not declare a rectangle across an opening. Split it into solid piers and elevation bands where confinement detailing changes. The command refuses gaps, overlaps, partial source panels, duplicate assignments and boundary area mismatch. It maps physical ends, not the ends of each mesh cell.

Illustrative dimensions only:

```json
{
  "profile": "PEER_B3_BOUNDARY_RESEARCH",
  "model_sha256": "<actual inventory SHA256>",
  "unlisted_policy": "UNCONFINED_WEB",
  "piers": [
    {"id": "P1", "source_objects": ["<actual ETABS object>"],
     "source": "<reviewed drawing or explicit research assumption>",
     "start_xy_m": [0.0, 0.0], "end_xy_m": [4.0, 0.0],
     "z_min_m": 0.0, "z_max_m": 3.0,
     "start_boundary_m": 0.3, "end_boundary_m": 0.4}
  ]
}
```

Generate the ordinary Stage 38 manifest:

    python -m components.nonlinear_time_history.wall_boundary_mapping --model-data MODEL/OpenSees_Complete_Model_Data_V118.json --pier-layout Wall_Piers.json --macro-fibers 5 --output Wall_Boundaries.json

Use the same macro-fiber setting as the model config. The generated manifest preserves original shell identities and ordered nodes, records the source pier ID and coverage/area audit, and works with the existing GUI/CLI. Mapping handles reversed i-j axes and a boundary extending across multiple source panels. Geometry verification does not certify confinement length, transverse detailing or reinforcement. No physical boundary is inferred without declarations. Native mixed-FSAM small-load verification remains component-level; actual project boundaries and full NLTHA are unverified.


## 2026-12-02 — ordered boundary interval sweep

The partition routine now traverses sorted base cuts and validated interval endpoints monotonically. Only the nearest declared edge on either side can be within the original absolute-distance tolerance; the original half-open midpoint classification is preserved by advancing past completed intervals. No change to declared boundaries, fiber count policy, rounding, 1e-7 m tolerance, width conservation, geometry identity or FSAM tags/material laws. No cache across panels or domains. Existing invalid-input checks remain intact.

Executed local CPython 3.13.5 Linux x86_64 benchmark on transcribed functions: seven alternating pairs, 10,000 identical 6 m five-fiber partitions with [[0,.3],[5.6,6]]; median 115.858 -> 82.479 ms (1.405x). Dense stress fixture 100 repetitions, 12 m, 1000 fibers, 24 disjoint intervals; median 539.716 -> 93.858 ms (5.750x). Dense fixture is not a recommended project discretization. 3000 seeded comparisons: 2913 exact serialized results, 87 identical exception types/messages. Peak memory not measured. Production regression authored; native FSAM and building acceptance not tested. Raw timing and fixture in agent-edit record. PR #364 overlaps this file in the archived manifest workflow and PR #362 introduced an older version; preserve those distinct changes during integration.
