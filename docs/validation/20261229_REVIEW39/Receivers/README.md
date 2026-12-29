# Storey 13 receiver anchorage and joint routing

**Hold all changes.** The existing wall has no demonstrated confined anchorage core at the proposed face. A 55 mm embedded plate makes a direct crossing physically impossible for some bars. A change of bar size alone does not create that core. No solver or queue was used.

## Wall return and four beams

The four Y receivers are 287 END, 295 START, 321 END and 331 START at the wall. The opposite ends are at columns. Their respective wall nodes are 1308, 1309, 1333 and 1334. X beams 379, 395, 387 and 403 meet them at the wall. All seven archived Trial F layouts agree on this geometry. The shell assignment was 36 mm within the 600 mm wall. All 55 mm dimensions below are a centred overlay.

[NBC 105:2025 Annex A §§4.4.1–4.4.3, pp. 70–74](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=95) gives a horizontal hook demand of fy db/(4.85 √fck), with the standard inward return 12db inside a confined core. The published equation 4.4.2(b) displays a crossed less-than glyph. Earlier [government training, slide 39](https://giwmscdnone.gov.np/media/app/public/58/posts/1684127984_92.pdf#page=39) illustrates a fit check. Obtain authoritative clarification before relying on the inequality. Table 4.3 includes Fe500 but no Fe550 row. Mechanical splicing under §4.5 does not establish end anchorage. Hook position, confinement and bar diameter materially influence tail behavior in [joint specimen tests](https://iri.ku.edu/sites/iri/files/files/pdfs/20-395.pdf). No tests were found qualifying this particular plate and corner detail.

* M45 and Fe550 Ø40 require 676.20 mm by §4.4.2(a). From the real wall face the distance to steel is 272.5 mm where the return plate crosses the bar. Even an assumed transfer plane 650 mm from the node leaves only 622.5 mm. The return wall does not occupy the full receiver width. Empty space beyond the end of a plate is not confined concrete.
* Fe500 Ø32 gives 491.78 mm and a 384 mm return. Replacing the tensile yield force of nine Fe550 Ø40 bars requires at least sixteen Fe500 Ø32 per face. Even this choice misses the actual face by 219.28 mm before clearance. No opening, slit, welded bar or interruption in either continuous plate has been assumed.
* The test assumes a new full-width confined RC receiving block extending 650 mm from the wall node toward the beam. This adds 350 mm beyond the original wall face. At the opposite end it assumes the existing 650 mm column half-depth and removes the old projecting seat. The clear length is then 4,700 mm with 28 mm to spare against 4D at D = 1,168 mm. Neither block nor joint rigidity exists as evidence in Trial F. Verify corresponding X beam spans, new nodal masses, transfer stiffness and axial response.

## Geometry trial

MainPaths describes local coordinates for each Y beam. Measure depth from the top. Six bars per face run between both supports in the first row. Ten more per face extend from the wall, and six per face in the second row extend from the exterior column. Thus the wall, apex and column have 16, 22 and 12 bars per face, respectively. The 1,152 mm extension past the apex uses 36db for M45 and Fe500. This is a reference beyond a single critical section. The actual curtailment force diagram, longitudinal torsion bars, laps, cyclic bond and force-reversal development along the entire span remain open. The apex region does not have full 22-bar strength over its whole length merely because 22 bars cross the apex.

Crossings uses a trial 256 mm inside bend diameter and 144 mm centreline radius for the Ø32 bars. The [ACI reinforcement details](https://www.concrete.org/Portals/0/Files/PDF/fE2-00.pdf#page=8) illustrate 90° geometry and size-dependent bend pins. This 8db sensitivity needs confirmation for actual steel, bends and tolerances. The arcs are sampled at 0.125° with 0.2 mm deducted for discretization. The comparison extends transverse bar lines across the full section. It omits the anchorage bends of those transverse bars.

- The wall upper and lower hook axes are 80 and 148 mm back from the node. Nominal projections from the new face are 570 and 502 mm. The latter has just 10.22 mm over the equation. Closest bar-to-plate gap is 36.5 mm. Move the transverse main layers to 145 and 1,023 mm in the projection. Previously the smaller hooks still intersected the transverse steel by 8 mm. The transverse members require separate development and strength checks.
- Column hook axes extend past the column centre by 401 and 465 mm for the first row and 100 and 190 mm for the second. Shift the crossing X main layers to 165 and 1,003 mm. Use X side levels 290, 590 and 880. The minimum hook-to-X bar projection becomes 28.29 mm. The 56 affected X end/layout checks give a maximum stress ratio 0.95240 under old shear. Verify the altered X apex mechanism and joints.
- Three Ø20 side rows per Y side are at ±518 mm. Heights at the wall are 260, 560, 860, at midspan 300, 590, 888 and at the column 345, 645, 935. The offsets need physical transitions. Eight straight Ø16 leg projections fit nominally but some other bars have only 6 mm to a non-contacting leg. The outer legs contact side bars while the column end lacks a direct outer corner main bar. The assumed link count is unproven for confinement and torsion.
- Sixty-three spaces over the central 4,600 mm keep the first and last links at 50 mm and leave 57.02 mm clear at the apex. Actual plates, pins, gussets, embeds, studs, concrete placement, wall end reinforcement and cross-ties have no verified volume in this check. P36 brace projections on these four beams separately reached 9,828.60 kN horizontally and 2,980.54 kN vertically. FVD projections reached 2,224.79 and 602.46 kN respectively. Do not add independent peaks or substitute them for capacity actions.

## Frozen force findings

The 2,100 grouped rows from Review 37 represent the original 49 Preview50 combinations per layout. Section resistance follows the project interaction routine. No side bar credit is used for flexure, while the stronger estimate including side bars sets the sway shear. The larger direct, sway or tension-only brace reaction governs before the original 1.05 factor. For non-square comparisons the archived square torsional moment allowance is retained conservatively. Shear stress is compared against 4 MPa using the centroid of the tensile layers. No shear-link capacity, deformation or final approval is implied.

| Geometry and condition | Highest equivalent stress ratio | Interpretation |
|---|---:|---|
| 1,168 square, CHS 406.4 × 20, original 3.00/2.35 m levers | 1.069051 | 12 middle and 12 column-end checks exceed the reference |
| Same, both support faces verified at 650 mm | 0.958625 | Hypothetical 2.35/2.35 m reactions only |
| Same, original levers, 19 mm tube | 1.020591 | Still exceeds |
| Same, original levers, 18 mm tube | 0.971867 | 9.53% lower EA would redistribute forces |
| 1,300 wide × 1,168 deep, original 20 mm tube | 0.958138 | Outside current width ≤ depth assembly constraint |

The 1,168 square case reaches flexure 0.947046. No alternate is ready. The wall upper-bound transfer couple uses the 650 mm seat moment and 350 mm shear eccentricity. The exterior joint analogy with no column relief gives 8,042.48 kN horizontal demand. Even the optimistic 1,168 × 622.5 mm unconfined-face shear area gives only 4,877.40 kN nominal concrete resistance, or about 6,330 mm² of equivalent horizontal steel for the difference at 500 MPa. This analogy is a warning, not a wall connection design. A confined node, strut-and-tie equilibrium, both plate interfaces, anchorage, orthogonal cyclic force transfer and construction sequence must be established independently.

## Other 36 receivers

Slots uses the union of above and below column steel. Moving B-cage coordinates ±486 to ±464 and ±396 to ±392, retaining the remaining positions, plus moving receiver side bars from ±531 to ±522, changes the 16 tight column gaps from 17 to 26 mm. Only 36 mm remains between the closest Ø36 column bars. The modifications require full column interaction, confinement, transition, lap and hierarchy rechecks. No sliding of existing bars in hardened concrete is assumed.

Neighbors adds 28 adjacent end projections that were outside the original 72, including the four Y alternatives. Twenty-four of the 28 baseline projections overlap steel. Combined repositions the four Y ends and neighboring bars horizontally. It gets at least 26 mm on all 100 projected column paths. CrossAxes then exposes eight additional negative transverse gaps missed when looking only at the original 64 pairs. At 269 and 341 lower the numerical depths 1,089 to 1,059, 287.5 to 267.5 and 575 to 567.5 mm. At 528, 530, 529 and 531 change 625 to 600, 937.5 to 873 and 1,189 to 1,173 mm. CrossAdjusted then gives a minimum 25 mm in 72 top-flush transverse projections. These are geometry targets. Parallel bars, discontinuities, anchorage, concrete cover, link paths and the strength of incident members remain unresolved. The coordinate coincidence of two collinear bars cannot count as two developed bars.

## Reproduction

Use Python 3.11+ with NumPy and psutil from the thesis repository root. Keep the original sibling outputs tree with Study33/Cages, Study33/TrialF, Study36/Supports, Study37/{Beam,RobustFit,Shifted}, Study38/Devices/Pair and Study38/Braces/Tables42. Use a fresh destination. Models records hashes and the geometry checks repeat across all seven layouts.

```powershell
python -B ../outputs/Study39/Receivers/study.py ../outputs/Study39/Receivers/Recheck
```

