# Review 37 · M5 wall sharing and storey 13 reinforcement

**Keep new starts paused.** No M0–M6 layout has a verified combined 55 mm model. The [workbook](Depth650_Review_37.xlsx) covers the seven member families and separates ESM, MRSM and NLTHA. The [five-page report](Depth650_Review_37.docx) identifies open checks. All [14 existing matched cases](MatchedJobs.csv) remain on their prior identities.

## M5 Gorkha XY

At the storey 2 cut Y12_Z4-8_X6-12@4 the recorded total is +32,558.54 kN at 47.4575 s. The signed 36 mm plate upper bound of 16,933.27 kN and zero link shear force the RC component to at least 15,625.27 kN. Only 376 of 3,129 states have signed samples. The two [adjacent signed samples](Sharing_M5Signed.csv) must stay separate from the missing peak.

- [Peak arithmetic](Sharing_M5.csv) gives a 52.01% upper bound for P36. With 55 mm inside 600 mm, the 545 mm net RC comparison at unchanged total shear needs at least 66.58% in the plate. Retaining P36 sharing gives a concrete ratio of at least 1.43612. The separate whole-pier screen at 345 MPa changes from 1.05182 to 0.68846. Neither assumed plate grade has been certified. [Project wall basis](../U55_AUDIT/WallBasis.md)
- [Plate interaction](Adjacent.csv) exceeds unity for P36 even with shear set to zero at the two adjacent signed N and M pairs. Under the same 55 mm fixed-action comparison 1,461 of 9,300 observed RC values exceed the project reference. The [bounded study](Sharing_Summary.csv) flags 700 lower bounds above one, which may overlap those observations. Another 5,700 observations lack a usable RC split. The nodal extrema disagree with other records and are excluded from design decisions.
- [MRSM shell results](ElasticRatio.csv) reproduce the membrane stiffness ratio for all 285,600 paired panels in [84 files](ElasticInputs.csv). The M5 ULS elastic fraction at the same pier with a locally 55 mm plate is 52.63%. No one can obtain the nonlinear split from independent CQC peaks. [Illustrative comparison](M5Compatibility.csv)
- If the system qualifies for [AISC 341-22 §H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178), verify the steel or composite boundaries, all-edge connections, plate buckling restraint and expected force path. At the next authorized validation, record signed total, plate, concrete and link actions together at every accepted step. Check cut geometry, orientations, common moments, equilibrium and the independently recorded clock. The existing [recorder prototype](/tools/preview50_wall/README.md) still needs native validation.

## Frame details

[ReceiverOptions.csv](ReceiverOptions.csv) maps the proposed changes to existing geometry by layout and IFC reference. [ReceiverMethods.csv](ReceiverMethods.csv) separates section checks by method. All changes are frozen-force comparisons. The linear sources are Preview50 with [343 combinations](../U55_AUDIT/LoadCases.csv). The candidates do not alter saved Trial F assemblies or the [prior IFC register](IFC.csv).

| Location | Candidate | Governing evidence |
|---|---|---|
| Storey 13 beams 287 END, 295 START, 321 END and 331 START | R1168 square. Top/bottom Ø40 counts 9/9 at the wall, 7/13 middle and 7/7 at the column. Three Ø20 each side, eight effective Ø16 legs at 75 mm | [Section D/C](Beam_RobustChecks.csv) ≤ 0.99465. Direct extensions clash. Only 3 mm of combined projection margin remains. Both collectors, support locations, cyclic anchorage and tie paths need verification. |
| 36 receivers at 51.8 and 99.6 m | 1,175 mm square at 4,700 mm clear. Eight lower rows raised by 55 mm | [Maximum D/C](Shifted_Summary.csv) 0.96082 at M4 beam 1102 START. [Sixteen projections](Routing_Pairs.csv) have only 17 mm clearance. The 25 mm comparison is a routing target. |

![Longitudinal steel and wall clashes for beam 287](/docs/validation/20261229_REVIEW37/Beam287.svg)

The clear-span screen uses [NBC 105:2025 Annex A §4.1.1](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=82). The 36 short receivers use 4,700 mm between column faces. For the four wall receivers, the 5,350 mm stored length excludes only the half-column. Deduct the 300 mm half wall to obtain 5,050 mm between faces, then allow the trial projections of 350 and 25 mm. The resulting 4,675 mm depends on the actual details. Check [joint development](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=94) for Fe550 bars, effective depth, cover, bend pins, splices, confinement, bearing, reversal and the [54 original joint locations](../REVIEW_36/Nodes.csv). Check both candidate details together. No merged model has been solved.

## Evidence and release

[Forty archived P36 windows](Response.csv) contain 98,084 accepted steps. [ReviewChecks.csv](ReviewChecks.csv) carries 1,821 rows into Studio and [Sizing.csv](Sizing.csv) carries 2,687 sizing rows. The NLTHA portion has 768 within-screen results, one exceedance, 363 reference flags, 116 references within range, 47 unknowns and 35 absences. The [seven recently audited channel inventories](ChannelAudit.csv) cover a subset. The 40-window archive includes verified completed files even where a paused dispatcher has a stale counter.

Before authorizing a revised history, resolve site and frame-system assumptions, stiffness and brace buckling, axial sensitivity, wall transfer, joint routing, device qualification and simultaneous force recovery. Verify actual assignments, masses, gravity, P–Δ, modes, record scaling and the separate [method inputs](../U55_AUDIT/README.md). Require fresh strength and serviceability checks on the combined model. Screens cannot substitute for structural engineering approval.

[Verification scripts and detailed evidence](/docs/validation/20261229_REVIEW37/README.md)
