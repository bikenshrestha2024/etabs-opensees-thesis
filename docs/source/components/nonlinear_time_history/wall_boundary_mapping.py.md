# Explicit confined shear-wall boundary mapping (research NLTHA)

Source: [wall_boundary_mapping.py](../../../../components/nonlinear_time_history/wall_boundary_mapping.py). Related: [Stage 38](../../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md), [wall topology](wall_topology.py.md), [research materials](research_building_materials.py.md), [concrete parameter register](../../../../LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md).

## Source and material definitions

For the Depth650_4000 study, `designed_boundary_manifest` matches the scheduled pier identifiers and lengths to the node-derived mesh. A missing, duplicated or unexpected pier, or an end length inconsistent with the project rule in NBC 105:2025 Annex A §5.3(2), stops construction. The mapper assigns the scheduled `end_zone_mm` at both ends and checks the projected area against the physical pier height. The 2, 4 and 6 m piers have 400, 800 and 1,200 mm end zones respectively. All 50 four-metre piers need two 400 mm panels per end. The 100 opening headers stay outside the assigned end zones. The output records each end length and the mapped area per pier. This calculation does not verify confinement hardware or material calibration.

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

## Actual historical V156 geometry — C12 900 mm sensitivity

The archived source `Saved_Project_V156/OpenSees_Complete_Model_Data_V118.json` (44,724,450 bytes; blob 7f2b8a27123def0ee69eaf1a770d31f38b38a3a0; documented SHA-256 e2afded883d157f522520990cfd9530660b886bac86a84c54ddb93f68d08aebb) was inspected through the connected repository. Actual ordered coordinates were read for every one of 3400 wall panels. All are 600 mm M45 in this archive, not necessarily the current thesis model. Two X walls at Y=6/12 run X=6–18 m, with openings X=8–10 and 14–16 m from each storey base to +2.3 m. Three Y walls at X=6/12/18 run Y=6–12 m. The 25 storeys are 3.8 m high. No unsupported panel geometry detected.

The existing [C12 sensitivity](../../../validation/20261202_CONCRETE_PARAMETER_SENSITIVITIES.md) assumes 900 mm boundary length; adopt that geometry at each end of every solid full-storey pier for a **research-only** case, including wall junction ends. This is extensive confinement (90% of a 2 m pier), not verified reinforcement or design. The runtime uses the existing PEER B.3 boundary material transfer, NOT the M45-based C12 Mander material estimates; the two assumptions are distinct. No project strength, ratio, transverse reinforcement or boundary length approval is inferred. The 200 above-opening panels remain web-only, not a validated coupling beam model. This archive must not be used as an approved current load/mass model.

Independent coordinate/intersection calculation on the actual repository model: 225 pier-storey rectangles; 3200 source panels inside them; 200 header panels excluded; 2150 mapped panels (1600 fully boundary, 550 mixed); 1250 unlisted web panels. Boundary elevation area 1539 m2 / total wall elevation area 3530 m2 (43.5977%). At five original macro-fibers, 750 new subdivisions are added (17750 total wall macro-fibers vs 17000 historical). These are geometry statistics, not an engineering acceptance or native solve. Source is unmodified. The new regression rechecks the raw SHA-256, runs the exact shared Python mapper on the archive and reloads the generated manifest.

Generate the source-bound manifest **locally**, without committing it or the raw source:

    python -m components.nonlinear_time_history.wall_boundary_mapping --model-data Saved_Project_V156/OpenSees_Complete_Model_Data_V118.json --archived-v156-research --macro-fibers 5 --output Wall_Boundaries_V156_C12_Research.json

The preset rejects all other source hashes; use the reviewed generic pier-layout route for a different export. It refuses unexpected header locations and geometry/coverage discrepancies. The output retains the explicit assumed source string and all mapped panel identities. Apply it only to the corresponding historical source with the same macro-fiber count and unchanged PEER single-source basis. The actual current registered model and full NLTHA remain unverified. A matched all-web control with identical refined macro-fiber partition is a further numerical comparison requirement; omission of the manifest retains the historical coarser web-only baseline.


## 2026-12-02 — ordered boundary interval sweep

The partition routine now traverses sorted base cuts and validated interval endpoints monotonically. Only the nearest declared edge on either side can be within the original absolute-distance tolerance; the original half-open midpoint classification is preserved by advancing past completed intervals. No change to declared boundaries, fiber count policy, rounding, 1e-7 m tolerance, width conservation, geometry identity or FSAM tags/material laws. No cache across panels or domains. Existing invalid-input checks remain intact.

Executed local CPython 3.13.5 Linux x86_64 benchmark on transcribed functions: seven alternating pairs, 10,000 identical 6 m five-fiber partitions with [[0,.3],[5.6,6]]; median 115.858 -> 82.479 ms (1.405x). Dense stress fixture 100 repetitions, 12 m, 1000 fibers, 24 disjoint intervals; median 539.716 -> 93.858 ms (5.750x). Dense fixture is not a recommended project discretization. 3000 seeded comparisons: 2913 exact serialized results, 87 identical exception types/messages. Peak memory not measured. Production regression authored; native FSAM and building acceptance not tested. Raw timing and fixture in agent-edit record. PR #364 overlaps this file in the archived manifest workflow and PR #362 introduced an older version; preserve those distinct changes during integration.


## 2026-12-03 — reconciliation with ordered interval sweep

The archived preset is reapplied on top of the newer ordered `partition_panel` implementation. During the local preset, opening-header checks reuse geometry already validated in the initial scan; no skipped coordinate or material check, no cross-model cache. This eliminates a second geometry reconstruction for each of the 200 omitted headers on the documented V156 archive. The previously recorded actual archive test ran on PR #364 (head `522697cb82a0dfc686e3bd2f2cd4311a5c8412b0`, headless workflow 46857892944, 2786 passed, 7 skipped, 1833 subtests). That evidence applies to the previous revision only. Current CI must recheck the raw archive SHA, exact geometry counts, area and map reload. Timing and native building response remain unverified. The only source data used in this PR are existing tracked historical geometry; no new model or generated manifest is published.

## 2026-12-03 — reuse validated wall-panel projections

The historical V156 preset now prepares each panel's ordered horizontal bounds, bottom/top elevations and exact source object once, during the existing geometry validation pass. All 225 pier searches retain the same plane grouping, overlap arithmetic, tolerance, source-object sorting, coverage checks and panel ordering. No source geometry, boundary width, material, support, load or mesh change. The archive regression compares all 225 declared source-object lists with the former coordinate-sorting loop before checking the existing area, counts, source hash and manifest reload gates.

Executed an isolated CPython 3.13.5 Linux transcribed lookup benchmark on a deterministic synthetic 3,400-panel fixture (680 panels per plane; random story, horizontal extent and orientation, seed 1203). Seven alternating pairs, including projection preparation: median 44.113 to 19.267 ms, 2.29x speedup. All 225 source-object lists matched exactly. Pair sorts reduced from 153,000 to 3,400 in this fixture; actual archive timing and native building response are not measured. Existing historical archive SHA and all physical acceptance limits remain unchanged. Fresh CI required. Evidence: `engineering/agent_edits/2026-12-03/wall-pier-projections.json`.

## Boundary lengths read from wall mesh node positions (2026-12-12)

`node_derived_pier_layout` / `node_derived_manifest` / CLI `--from-node-positions --end-panels K` build the pier layout from the
wall mesh itself. A pier is a contiguous run of wall panels in one vertical plane and one elevation band; the boundary length at each
end is the summed width of the outermost K mesh panels, i.e. the distance between actual node coordinates. Only the panels bridging a gap in
the band below (lintel or header) stay web-only. Aligned pier tops retain the strips from below. Nothing is typed in or taken from a code rule, so no reviewed manifest file is needed.

Limits: a geometry idealization of the mesh, not reinforcement detailing or a design boundary zone. Status
`NODE_POSITION_GEOMETRY_PEER_FSAM_RESEARCH_ONLY`, `project_verified=False`. K is explicit (default 1). The PEER boundary FSAM remains a
specimen transfer. On the storey-3 model: 225 piers, 50 header runs web-only.

## NBC 105:2025 conditional boundary scenario and model review

[REF R10 NBC 105:2025 Annex A §§5.1–5.4 and 5.6–5.9, printed pp.76–80, reviewed 2026-12-13] See the [rule helpers and source hash](../nbc105/annex_a_rc_detailing.py.md). For §5.5 use the separate coupling-beam checks.

The mesh routine used to exclude the whole horizontal band above a row of openings. It now retains the upper portions of the adjacent piers and excludes just the panels over the gaps. The automated route accepts ordered, axis-aligned rectangular quads with aligned opening jambs. Review unsupported geometry manually. Existing saved manifests remain unchanged. Regenerate explicitly if an old manifest omitted these strips.

To generate a separate sensitivity manifest using **0.2 lw at each end of every solid pier**, run

    python -m components.nonlinear_time_history.wall_boundary_mapping --model-data MODEL/OpenSees_Complete_Model_Data_V118.json --nbc-boundaries --output NBC_Conditional_Boundaries.json

Use the existing boundary manifest input to opt in with the unchanged PEER single-source basis. This is a conditional research case. A gross-section linear-elastic analysis with gravity plus earthquake establishes the actual trigger and continuation. The short solid strips around openings need an engineer's determination of the applicable wall grouping. No 12 m wall line is shortened or divided in the source. No new restraints, shell edges or material cards are created.

`review_nbc_wall_model(data, model_sha256, *, boundary_plan=None, wall_evidence=None, material_basis=None, material_overrides=None)` compares the loaded plan's intervals at every shell strip to this geometry in local i→j coordinates. It reports the count of unknown stress triggers separately from known triggers. Model steel refers only to the selected research FSAM cards. A model match cannot verify project reinforcement. The status remains `REVIEW_REQUIRED` or `DISCREPANCIES`, with `code_acceptance=False`. Unsupported source geometry without evidence produces an explicit review gap.

Optional Python evidence is a dictionary carrying the exact `model_sha256`, a drawing/calculation `source`, the building-wide `coupled` boolean, and `piers` and `openings` dictionaries keyed by the IDs from an initial review. Unrecognized IDs or a mismatched hash are refused. Supply one consistent factored load case or documented governing envelope.

- Pier fields follow the rule helpers. Use `fck_mpa`, `fy_mpa`, `vertical_ratio`, `horizontal_ratio`, `bar_diameter_mm`, `bar_spacing_mm`, `reinforcement_curtains`, `factored_shear_kn`, `horizontal_spacing_mm` and `effective_depth_mm` or a verified `rectangular=True`. Use `extreme_compression_mpa`, `boundary_below` and `boundary_vertical_ratio` for §5.3. The optional `joint` dictionary takes the construction-joint helper inputs plus `provided_vertical_mm2`.
- The optional boolean fields `uniform_rebar_verified`, `foundation_verified`, `boundary_capacity_verified`, `boundary_confinement_verified`, `axial_flexure_verified`, `horizontal_anchorage_verified`, and `splicing_verified` record separate checks. These declarations cannot substitute for documented §4.3 confinement, §4.5 splice checks or §5.4 strain compatibility and section equilibrium.
- Opening values use `rc_wall_opening_rebar_review` arguments. For unequal edge steel use the lesser area of each opposite pair. Confirm the critical horizontal planes through the opening independently. This inferred inventory does not replace the source opening manifest.

The local rebuilt geometry check covered 225 pier-storeys with 100 openings. All 225 matched the regenerated conditional strips and all 200 header panels remained excluded. At 600 mm thickness, the 100 outer 2 m pier-storeys have lw/tw of 3.33, below 4 under this interpretation. Confirm the wall grouping before using that indication for design. No project stress envelope or reinforcement schedule was established by the geometry run.

### Check source walls and coupling beams without changing the analysis

    python -m components.nonlinear_time_history.wall_boundary_mapping --model-data MODEL/OpenSees_Complete_Model_Data_V118.json --nbc-review --output WallReview.json

Use a fresh output filename. The geometry-only report identifies pier and opening IDs and the source objects for uniform headers. It gives clear span, thickness and depth for each modelled opening even with beam-hinge conversion disabled. Multi-object or irregular headers require manual review. This inspection has no loaded boundary scenario. Use direct NLTHA preflight with the chosen boundary manifest to measure the match against that scenario.

For a second review include `--evidence WallEvidence.json` with the model SHA, source identification and optional pier and opening inputs described above. Provide a `coupling_beams` object keyed by the exported header object IDs. Supply `fck_mpa`, `fy_mpa`, `alpha_deg`, earthquake-only `tau_ve_mpa`, factored `factored_vu_kN` and a `diagonals` array of two groups. Each group accepts `bar_count`, `diameter_mm`, `confinement_spacing_mm`, `development_length_mm` and `anchorage_mm`. See the [§5.5 rule and page references](../sections/lintel_diagonal_design.py.md). The check retains missing engineering evidence even when the numerical screens are satisfied.

### Connected sections and reinforcement

The report groups solid strips that share the same vertical node line at both elevations. Horizontal headers are excluded. Coincident coordinates alone cannot join disconnected tags. This inventory identifies possible composite sections. Verify intermediate edge transfer, effective lengths, flange participation and pier labels before assigning the design section. No sum of return lengths is substituted for the design wall length.

For each connected section the report gives the shell-centreline spans in
the directions of its legs. It also gives nominal outside-face spans from
the assigned shell thickness normal to each strip. For a uniform thickness
section the two geometric length-to-thickness ratios are shown together.
The 20% boundary lengths describe what Annex A §5.3(2) would give **if** that
geometric span were adopted as the design wall length. Neither projection
assigns an effective structural flange width or an installed cage. The
report keeps the effective length field empty pending verification of the
wall section, continuous force transfer and gross-section stress demand.
Annex A §5.2 permits an effective depth of (0.8 l_w) for a rectangular
section. It gives no automatic effective depth for a connected C-section.
[NBC 105:2025 Annex A §§5.1–5.3, pp. 76–78](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=98)

Each top-and-bottom connected corner line lists the shared mesh tags and
tags present on only some of the intersecting strips. A nonmatching edge
triggers a native-constraint review. A tag count establishes topology.
Native constraints or a matching edge and compatible interface forces
establish continuous load transfer.

After OpenSees assembly, the live-domain report adds actual element
attachments and retained or constrained multipoint status for these
intermediate nodes. It identifies where a node belongs only to the shells of
one source wall and has no additional attachment. A recorded connection
still requires checking its endpoint, constrained directions and force path.

In the historical Storey 23 model, 225 strips yield 75 connected sections (three per storey). The 100 short 2 m returns have a separate isolated ratio of 3.33. At 600 mm thickness an isolated wall would need at least 2.4 m length. Thickening would reduce this ratio. Their isolated result stays in each strip's minima and the connected case requires review. Piers joined above the doors are one wall with openings under NBC 105:2025 Annex A §§5.1(3) and 5.6(1), printed pp. 76 and 79. `whole_wall_length_mm` is 12 m in X, and the short pier is a review note (`SHORT_PIER_OF_WALL_WITH_OPENINGS`). A separate short wall retains the violation. There are separately 100 headers spanning 2 m. The conditional 0.2 lw research map still works strip by strip and verifies no stress trigger.

For a coupling beam supply either earthquake-only stress in MPa or positive magnitude `earthquake_shear_kN`. The latter uses the actual header thickness and overall depth for gross shear stress. Factored shear for diagonal area stays separate. If a wider header is selected after analysis, re-export and reanalyse the changed stiffness, forces, mass and connections. The review never resizes a member or infers a required width from the diagonal trigger.

In the 600 mm historical case the reference web layout has two curtains of D20 at 200 mm both ways. Its ratio is 0.5236% each way versus 0.7400% in the PEER web material. The report identifies that difference and keeps the historical bar layout separate from the active material. The optional PEER boundary model uses 5.87% longitudinal steel. Under Annex A §5.3(4), 0.8% through 6% is the permitted ratio interval. Above 4% the report adds a congestion advisory. Neither material card establishes installed bars. The Storey 13 demand files are separate from this geometry check.
## Research transfer trial for nonmatching vertical wall corners

The optional pilot input `wall_corner_transfer` enables translational compatibility where two orthogonal source pier strips share both endpoint tags and one strip has a native intermediate node within a real edge of the adjoining strip. The routine requires one unambiguous host panel, a native node attached only to its original wall, and an interior elevation bracket. It preserves the existing nodes, masses, loading and support conditions. The analysis adds a massless element before gravity and saves the endpoint tags, weights, source host modulus and any ambiguous candidates in `Wall_Corner_Transfer.json`. Element count and transfer scope are visible in the shared pilot receipt. [CSI ETABS Auto Edge Constraints](https://docs.csiamerica.com/help-files/etabs/Menus/Assign/Shell/Auto_Edge_Constraints.htm)

The installed OpenSees 3.8.0 Windows build sent the whole force to the first retained node when the three-retained-node translation routine projected a test point along a vertical edge. In `TRI_3D_U`, the inverse Jacobian's global-Z input column is set to zero. The trial uses the native four-retained-node form with the node on the edge of the reference tetrahedron. The two off-edge vertices are existing mesh nodes with zero interpolation weights. It supplies the optional fourth tag as text because this backend parses that tag with `OPS_GetString`. The four-node coupon apportioned the load 75:25 in both vertical planes, with zero force on the off-edge vertices, for host modulus factors of 1 and 2. The primary trial uses 1. The native translation penalty coefficient is scaled by the cube root of the reference volume. [Petracca and Camata, OpenSees ASDEmbeddedNode Element §3.1.3.99](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDEmbeddedNodeElement.html) [OpenSees source at tested upstream revision](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/element/CEqElement/ASDEmbeddedNodeElement.cpp#L985)

This research trial checks transfer across a nonmatching mesh under the existing native Transformation handler. ETABS assignment equivalence, inelastic corner-bar development, forces across actual joints, effective wall dimensions and code acceptance require independent evidence.
