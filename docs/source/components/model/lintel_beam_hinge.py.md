# lintel_beam_hinge.py — Optional beam-plus-shear-hinge lintel (default OFF)

**Python source:** [components/model/lintel_beam_hinge.py](../../../../components/model/lintel_beam_hinge.py)
**Current Git blob SHA:** cdc6518ab5810f184cbb6ffd707a21bff64ec1a4
**Review status:** Source content was inspected for these specific behaviors. The single-lintel deflection test and full-building elastic modal check ran. Full nonlinear verification remains open.

## Since 25 December 2026: beam elements in every analysis
`coupling_beam_basis` decides the stiffness rule of a build. The layouts of the size study use the beam elements of PEER Table 4-3 (printed p. 4-24) in gravity, ESM, MRSM and elastic histories too, without any setting. Every other model gets the same beams when its mesh allows it (`takes_beam_elements`). A mesh with only one panel above a door, such as the first worked example, keeps its shells. `OPENSEES_LINTEL_BEAM_HINGE=OFF` keeps the shells for a comparison, for example with an ETABS model that has shells too. The older nonlinear form now starts with beams and lists shells last.

`linear_coupling_beams` gives this rule for a saved export. The bar design and the elastic histories use it to refuse older results with shells.

`coupling_beam_parts` lists the nodes and elements of these beams with the tags of the solver, without running OpenSees. The mesh check, the exported scripts and both Studios use this list, so they show what is solved. Test: [one wall with one door](../../tests/test_coupling_beam_parts.py.md). Sources and checks: [validation note](../../../validation/20261225_COUPLING_BEAMS_AS_BEAM_ELEMENTS.md).

## What this file currently implements
`OPENSEES_LINTEL_BEAM_HINGE=TBI|NAISH` (read inside `assembly.py`, elastic and nonlinear modes) replaces each 2-panel lintel wall object listed in `engineering/model_candidates/lintel_wall_objects.json` by two `ElasticTimoshenkoBeam` halves on the mid-height axis, a mid-span `zeroLength` shear hinge and six stiff `elasticBeamColumn` rigid links. The elastic stage uses a stiff mid-span spring. The nonlinear stage uses a `Hysteretic` envelope from `components/sections/lintel_diagonal_design.hinge_for_demand`: Vn = Vu/0.87 with Vu from `lintel_shear_demand_etabs_storey13_case.json` or the [checked modal result](lintel_demand_opensees.py.md), Naish 2013 Table 5 post-yield and TBI (or Naish) stiffness. Default (variable unset): the 200 `E_SFI_MVLEM_3D` panels are unchanged. It is mutually exclusive with `OPENSEES_LINTEL_ELASTIC_FACTOR`.

## GUI
The nonlinear time-history GUI has a "Lintel model" dropdown (shell panels default, coupling beam with TBI or Naish stiffness) and a preview button that reports how many lintels convert and the Vu range, building nothing. The choice is stored as `lintel_model` in the run config and the runner sets `OPENSEES_LINTEL_BEAM_HINGE` before the model script runs.

## Wiring choices
- Rigid links are elastic beams, not `rigidLink` MP constraints, because floor-level nodes may already be diaphragm slaves. Since 2026-12-21 their section is `rigid_link_section(tw, h)`: `RIGID_LINK_SECTION_FACTOR` (10) × the lintel's gross A, in-plane Iy, out-of-plane Iz and J = Iy + Iz. The previous fixed arms (A = 10 m², J = Iy = Iz = 10 m⁴) made the link nodes about 4,000× stiffer than the adjacent shells. The new section cuts κ₂ of the scaled building K from 2.0e8 to 2.2e7 and changes lintel stiffness by 0.5 % (median V/(k·ln·θ) 0.986 → 0.983) and Σ lintel shear under ESM X by −0.04 % ([sensitivity](../../../validation/20261221_TBI_RIGID_LINK_STIFFNESS.md)). `RIGID_AREA_M2` / `RIGID_INERTIA_M4` remain for `coupling_beam_probe` only. Their tags (9,500,000+) are excluded from Rayleigh damping in `damping_regions.classify_elements`; the hinge is a `ZeroLength` and already excluded.
- Floor tie at mid-span and at interior grid stations (2026-12-21). Some links run from a beam-axis station other than the two jamb ends (the spring node m1, or an interior station of a 4×2 grid header) to a node above the beam axis. When that top node is already held in the open domain, the link has its in-plane moment released at both ends (`-releasey 3`). Held means an element built before the lintels uses the node, or it is MP-constrained, as floor shells and rigid-diaphragm slaves are. The link then carries vertical and out-of-plane slab forces only, with no along-axis shear and no in-plane moment.
  - Without the release, the rigid diaphragm acted through the h/2 lever and locked the mid-span section rotation. On the assembled V156 building under NBC ESM X this pushed about 3.26 MN along the axis, put about 1.76 MN·m into mid-span, and made the beam 2.62 times stiffer than V/(k·ln).
  - With the release the ratio is 0.98–0.99 and the mid-span moment is about zero: the guided-beam basis of `coupling_beam_hinge.beam_shear_stiffness` and the L112 mid-span shear hinge.
  - Isolated fixtures where `mid_top` has nothing else attached keep the moment-rigid link.
  - Synthetic guided 4×2 header: the interior-station top links made the beam 3.8 times too stiff; with the release it is 0.994 (`tests/test_lintel_top_edge_transfer.py::test_regular_header_held_by_floor_stays_a_guided_beam`).
  - The `ASDEmbeddedNodeElement` top-edge stations are not released. They restrain the beam (V156 ratio 2.47), and a moment release alone would expose a vertical shear bypass of the spring. The top-edge option stays a known open issue.
  - See [the diagnosis](../../../validation/20261221_LINTEL_TBI_MIDSPAN_RESTRAINT_DIAGNOSIS.md).
- The six original lintel nodes keep their mass and gravity: the mid-top node is tied to one side of the hinge and the mid-bottom node to the other, so these loads enter opposite halves. Read element tags from the current build report and element map.
- `element_map['AREA:<id>']` points at the nine new elements; `element_labels` carry categories LINTEL_BEAM, LINTEL_SHEAR_HINGE and LINTEL_RIGID_LINK.

## Explicit assumptions and known deficiencies
- The spandrel-to-bay map S1..S4 -> W21, W22, W37, W42 is USER-CONFIRMED (override with `OPENSEES_LINTEL_SPANDREL_BAY_MAP`). Keep all four values separate even when their rounded displays coincide. Overrides are explicitly labelled.
- fy 500 MPa (user-confirmed Fe500) and diagonal angle 33 degrees (assumed) are overridable with `OPENSEES_LINTEL_FY_MPA` and `OPENSEES_LINTEL_ALPHA_DEG`.
- The mid-span bending is continuous (only shear yields), Table 5 is used at ln/h 1.33 within its stated row, piers stay E_SFI. Elastic modal evidence does not validate nonlinear convergence.
- Candidate only: not an ETABS equivalence claim, not engineering acceptance; no readiness flag is changed.

## NBC 105:2025 Annex A §5.5 review

The ETABS envelope must match the selected model's outrigger and cap truss storeys and storey count. The historical Storey 13 declaration has no verified native model digest and cannot size the Storey 23 saved model. A supplied model digest must match. OpenSees demand needs matching model and configuration digests. The planner checks the shell pair's properties and compares any declared demand dimensions with the actual span, depth and thickness.

Each nonlinear plan row and hinge label carries `nbc105_5_5`. The preview counts triggered, unknown and discrepant beams. Elastic assembly reads no demand. The review distinguishes the mixed ETABS envelope from modal earthquake shear. It ignores legacy trigger flags and proposed bars. The latter cannot stand in for drawings. The [detailing equations](../sections/lintel_diagonal_design.py.md) use a separate factored shear for `asd_mm2`. The exploratory hinge uses `candidate_asd_mm2` derived from the selected demand. The demand file's concrete strength and the relation to the shell material and the hinge's cylinder strength require verification.

A model-hashed demand JSON can supply `nbc105_5_5_evidence` keyed by lintel object ID. Each entry requires a nonempty `source` and may include `tau_ve_mpa`, `factored_vu_kN` and `diagonals`. If supplied, `diagonals` contains exactly two objects. Each accepts `bar_count`, `diameter_mm`, `confinement_spacing_mm`, `development_length_mm` and `anchorage_mm`. Use the shortest wall anchorage per group. Evidence affects the review only. Missing information and violations are listed independently and `code_accepted` remains false.

The output distinguishes the 100 mm design spacing from the transverse spacing entered for each group. With two supplied bar sets it reports their controlling shear resistance and, if factored demand is supplied, its demand-to-resistance ratio. A hinge sized from Vu and an area proposed from the same Vu cannot verify installed strength.

## Storey 13 comparison restriction

The original ETABS force tables reproduce the published envelopes, including a duplicated earthquake combination. The archived data are for historical comparison only. See the [signed case check](../validation/etabs_wall_combinations.py.md) before regeneration.

## Native end cuts and top-edge load transfer

Use the saved ETABS cases on a checksum-verified analysis copy. Request `AreaJointForceShell` at the original spandrel area objects and `Spandrel Forces` at both stations. Join by story, spandrel, exact case and step. Use a single-valued static result for the signed check. A response-spectrum envelope does not provide concurrent axial force, shear and moment. Read the cut centroids from `Spandrel Section Properties` and check the point-element transformation matrices before summing joint forces. [CSI AreaJointForceShell API](https://docs.csiamerica.com/help-files/etabs-api-2016/html/e6826614-bf6b-d3cd-a0e5-5d70e06cbc07.htm) · [CSI SpandrelForce API](https://docs.csiamerica.com/help-files/etabs-api-2016/html/3ff12e80-7899-0c09-164f-6b655b1cd6bb.htm)

Sum the force vector and joint moment plus the lever-arm contribution `(point − cut origin) × force` at each end. Align axis 1 from the left centroid to the right centroid and axis 2 upwards for the horizontal spandrels. Verify every force and moment channel with the ETABS tables before reusing the sign convention. In the reviewed cuts, the negative-face action reverses to the native left station convention, and the ETABS M2 convention is opposite the corresponding projected end couple. Match each moment to its own cut origin. This check reconciled all six reported components at both ends for the sampled signed static cases.

The end-cut sums alone do not describe this member's load path. Sum joint actions at the intermediate top-edge points separately and transport their moments to the same origin as the ends. The reviewed native shell has nonzero axial transfer along this edge. Auto-edge constraint assignments are active on the sampled spandrels. Treat these joint resultants as comparison evidence for the assembled model. Adding them as loads to a model that already includes the adjacent members would count their transfer twice. [CSI Analysis Reference, Chapter X, p. 183 / PDF 205, Fig. 44](https://docs.csiamerica.com/manuals/etabs/Analysis%20Reference.pdf#page=205)

The source-bound coupling-beam research input can specify `top_edge_transfer` with a provenance `source` and ordered `fractions`. Export 5 uses 0.2, 0.4, 0.6 and 0.8, based on the native top-edge stations observed on the 32 checked spandrels. The planner tests floor-edge coincidence for all 100 lintels and rejects a missing host. Each host triangle uses two nodes along the original slab edge and one noncollinear corner from that slab. The two edge weights are linear in the station coordinate. Each additional station divides the appropriate Timoshenko half and transfers force through the slab-level eccentric arm. The native embedded element couples translations only. Its elemental penalty uses the host slab modulus and the native element's area scaling. The existing end links, midpoint, diaphragm constraints, source load and mass vectors and physical foundation tags are preserved. Use `Lintel_Top_Edge_Transfer.json` to recover station, host, weights and native element tag. [OpenSees ASDEmbeddedNodeElement, Fig. 3.1.3.93](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDEmbeddedNodeElement.html)

The native patch test applies three simultaneous force components and checks reactions at both edge nodes. Their weights reproduce force and moment about the loaded station. The third corner carries zero load in this edge test. The effective translational spring in the OpenSees 3.8.0 shell-triangle implementation is the supplied `-K` times the square root of the triangle area. The force and slip check follows the tagged implementation. Project end-cut parity under signed ETABS static cases and sensitivity to the penalty stiffness remain research checks. [OpenSees 3.8.0, `TRI_3D_U` and `TRI_3D_UR`](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/element/CEqElement/ASDEmbeddedNodeElement.cpp#L930-L1105)

Use Annex A §5.5 for the design checks on triggered coupling beams. The signed force check retains the axial, shear and bending components from the same case and step, including their interface locations. A straight two-diagonal steel-only equilibrium test with end forces can flag candidate idealizations that omit top-edge transfer. It cannot establish yield, cyclic compatibility, wall confinement or anchorage for the assembled joint. [NBC 105:2025 Annex A §§5.4–5.6, pp. 78–80](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=101) · [Godínez et al. (2026), pp. 37–52](https://doi.org/10.14359/51751791)

## Reinforcement clearance screen

For the Export 5 congestion study, test two or three separately closed hoop cells in each diagonal. Align the combined longitudinal-steel centroid with the design diagonal. Check outer hoop dimensions, steel area and pitch against Annex A §4.3 using the screened gross tributary cell and the hoop outer core. Keep 40 mm trial cover, a 25 mm gap between cells, and the entire 1.5 development-length envelope within the wall silhouette. Screen the steel area against the independent axial and shear force bounds. These checks cover the two separate loading directions in the beam plane.

Compare the 3D distances from both diagonal anchorage groups to the longitudinal bars in the coplanar pier boundary zones at both ends. Subtract both bar radii and require the project trial surface clearance of 25 mm. A follow-up search targeted 30 mm. All 24 previously unresolved locations passed this scoped screen with a minimum of 30.5 mm. The analysis still uses a numerical shear hinge derived from the spandrel demand. The project detailing review needs the wall and beam tie closures, castability, congestion at orthogonal intersections and floor bars, continuous anchorage and concurrent axial force, shear and moment capacity. [NBC 105:2025, Annex A §4.3, Eq. 4.3.3 and Fig. 4-8, pp. 67–69](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=90) · [NBC 105:2025, Annex A Table 4.3, §5.5 and Fig. 5-1](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=97) · [NIST GCR 11-917-11REV-1, Fig. 5-14](https://nehrp.nist.gov/pdf/nistgcr11-917-11.pdf)

## 2 × 2 headers from the wall mesh limit

With `wall_max_cell_size_m = 1.0` and no `regular_grid_m`, each 2 m × 1.5 m lintel is meshed 2 × 2. The plan takes
the header from the cell count: 2 cells use the original path, 4 cells use the three-station header path, checked by
`_header_stations(columns=2)`. The two-metre opening rule applies only to the regular 1 m grid. The builder reuses the
nine source joints and adds one duplicate at the mid-span spring. Measured on V156 (TBI, factor-10 links): V/(k·ln·θ)
is 0.979 to 0.987. [REF docs/validation/20261221_TBI_RIGID_LINK_STIFFNESS.md]

## Regular 4 × 2 headers

The optional regular mesh replaces the entire eight-cell header with a single beam assembly only when coupling mode is selected. A planar, uniform, complete 4 × 2 grid with consistent properties is required. The two-cell path remains available on the original mesh. The five vertical stations reuse all 15 source joints including the loaded outer rows and the central beam line. Only one duplicate is needed on the second side of the zero-length shear spring. The quarter points connect directly via stiff arms. Reject an added embedded station at the same point. Additional interior stations, when requested, are sorted along each half-span before beam segmentation. Never leave the original shell cells in parallel.

This is a numerical connectivity choice. It requires fresh model-bound demand, local force checks and sensitivity studies for the stiff arms and embedded stations. The cited backbone references do not prescribe this mesh or validate its local stiffness.

## Kobe study

The one-metre study accepts a two-column lintel mesh with the verified central transfer station. The two beam arms share one shear hinge. Existing four-column meshes retain their transfer stations. Assembly still rejects duplicate shell and replacement actions. See the [study workflow](../../../../tools/kobe_recovery/README.md).

## Reserved node tags

`reserved_nodes` lists node tags that a wall-edge plan will create later. Hinge nodes are numbered above them, so both options can be used in one model.

## Wall-edge links (23 December 2026)

The two links at each beam end are pinned at the wall and pass only the beam end forces: the end moment as a horizontal couple, the shear once. A tie at mid-depth (`LINTEL_JAMB_SHEAR_TIE`) carries the shear where the beam end is not on a wall node. The earlier fixed links acted as a second wall edge and took load from the panels beside the opening. Saved Vu results carry `jamb_connection`, and a result from the earlier links is rejected. On a damped layout the result must also have been solved without the braces that the dampers replace. See the [comparison with a fine shell wall](../../../validation/20261223_JAMB_LINK_LOAD_SHEDDING.md).

## Hinge pinching

`OPENSEES_LINTEL_HINGE_PINCHING` is `TESTED` (default), `NONE` or `TRIAL`. See the [hinge law](../sections/coupling_beam_hinge.py.md#pinching). The element label names the material, so the Studios and the element map show it.

## Hinge stiffness before yield

`OPENSEES_LINTEL_HINGE_STIFFNESS` sets the shear-hinge stiffness before yield as a multiple of the beam's own shear stiffness. It also sets the unloading stiffness.

| Factor | Extra shear flexibility of the beam | Use |
| --- | --- | --- |
| 200 | 0.5% | Default |
| 20 | 5% | [Convergence trial](../../../validation/20261223_WALL_TANGENT/README.md) |

Neither factor is a published value. Strength and the Naish (2013) plastic rotations are the same for both.

## Four-metre member studies

The uniform 900 mm reference and the selective 650 mm study use Fe550 reinforcement. A conflicting environment override stops construction of the coupling plan. The linear TBI representation uses geometry and elastic properties and does not need a strength demand file. For nonlinear capacity calculations with a marked case directory, pass current OpenSees demands for explicit objects. The historic spandrel default cannot supply the current beam capacities. Cross-check all 100 openings, matching model and configuration digests, local wall topology and reinforcement before interpreting nonlinear rotations.
