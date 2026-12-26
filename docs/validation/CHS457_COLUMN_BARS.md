# CHS457 M45 · Shared column reinforcement for M0–M6

**Research proposal for the archived linear actions.** The [450-column schedule](../../REPORTS/STUDIES/CHS457/ColumnBars/Schedule.csv) has one transition in all 18 column lines. Both column sizes retain 40 separate Fe500 bars, 11 per face counting each corner once in the total. The centres remain 72 mm from the faces. No column changes section size. The design preserves the same reinforcement at corresponding locations in all seven layouts.

| Square column | Storeys | Longitudinal steel | Area, mm² | Gross ratio | Clear bar gap, mm | Peak section index |
|---|---|---|---:|---:|---:|---:|
| 1,100 mm | 1–13 | 40 Ø32 | 32,170 | 2.659% | 63.6 | 0.6075 |
| 1,100 mm | 14–25 | 40 Ø25 | 19,635 | 1.623% | 70.6 | 0.4317 |
| 1,250 mm | 1–13 | 40 Ø32 | 32,170 | 2.059% | 78.6 | 0.6722 |
| 1,250 mm | 14–25 | 40 Ø25 | 19,635 | 1.257% | 85.6 | 0.4976 |

Retain Ø32 through the level 13 joint. Stagger the change in the clear height of storey 14. The calculation conservatively assigns the smaller diameter to both ends of that storey. A uniform 40 Ø25 alternative exceeded the axial and biaxial interaction limit in six 1,250 mm columns, reaching 1.6803. The 39% steel area reduction above level 13 keeps the same positions and tie pattern. A further reduction near the roof would require rechecking the cap and its adjoining joints. For example, the highest 1,100 mm upper-column index occurs in M2 at storey 25.

## Actions and checks

The [reader](../../components/nbc105/chs457_frame.py) verifies the [M45 circular trial](CHS457.md), source schedules and RC geometry across M0–M6. The [column calculation](../../components/nbc105/chs457_column_bars.py) uses local forces at both ends of each column. Support reactions alone cannot establish those demands. It works from the full gravity benchmark, factored gravity, 16 ULS and eight SLS static cases, and six scaled spectrum bounds per state and layout. This gives 266 cases across seven layouts.

The [checks](../../REPORTS/STUDIES/CHS457/ColumnBars/Checks.csv) retain 18,900 member, layout and action-family envelopes. Positive axial force means compression. For static actions the code retains the actual axial force and moment magnitudes from the same end and case. For MRSM it checks all eight sign combinations of axial force and both moments around the preload at the same end. Smaller moment components can activate the minimum eccentricity rule. An independent eight-sign replay reproduced the archived bending indices for all 450 original cages. Spectral bounds do not represent a simultaneous observed time step. The separate source labels for axial extremes, torsion, shear and section interaction can differ.

| Action | Highest axial and biaxial index | Governing layout and column |
|---|---:|---|
| Gravity | 0.3622 | M2 · 20 |
| Factored gravity | 0.4530 | M2 · 20 |
| ESM ULS | 0.6722 | M1 · 60 |
| MRSM ULS | 0.5981 | M1 · 100 |
| ESM SLS | 0.5881 | M1 · 60 |
| MRSM SLS | 0.5324 | M1 · 60 |

In M1, column 60 carried 25,761.8 kN compression at its upper end on storey 1. The largest recorded tension magnitude was 6,115.7 kN in column 77 at storey 4. The [42 summaries](../../REPORTS/STUDIES/CHS457/ColumnBars/Summary.csv) show zero exceedances of the tested member indices. SLS indices compare actions to section strength only. Crack control and other serviceability criteria need separate calculations.

Use the [project section model](../../components/nbc105/rc_section_design.py) for M45 concrete and Fe500 steel. IS 456:2000 §§25.4, 38–40 supply the minimum eccentricity, axial interaction and shear mechanics. For transverse steel the calculation caps effective yield at 415 MPa and takes no concrete contribution. Separate IS columns show the Table 20 stress screen and a supplementary §41 beam torsion analogy on both axes. The latter checks equivalent actions only. Full torsion detailing, effective column lengths, the initial IS 16700 diagnostic, independent 25% frame demand, Annex B amplification and nonlinear performance are outside these indices. Earlier nonlinear or frame-only results cannot qualify this reduced cage.

## Detailing basis

The governing seismic provisions are in the Government of Nepal, Department of Urban Development and Building Construction, [NBC 105:2025, Seismic Design of Buildings in Nepal, Annex A](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=87). Page numbers below are printed pages in the supplied edition.

- **Column dimensions and steel, §§4.2.1–4.2.2, pp. 64–65.** Enforce rectangular-column requirements throughout, including low compression regions. The column dimension must be at least 20 times the largest adjoining beam diameter and at least 300 mm. Check a minimum of eight longitudinal bars, diameter at least 12 mm and 1–4% gross steel. The trial assumes aggregate no larger than 20 mm for its clear-gap screen.
- **Links, §§4.2.3 and 4.3, pp. 65–70, Figs. 4-6 to 4-9.** Provide a closed Ø16 perimeter hoop and four Ø16 crossties each way per level at 100 mm vertical pitch, six legs per axis. Count face positions 1–11. The corners restrain positions 1 and 11. Hook crossties around 3, 5, 7 and 9. Provide 135° hoop closures with 96 mm tails into the core. Alternate the 90° ends of successive crossties engaging the same bars. Keep special reinforcement throughout the height, across joints and at least 300 mm into the foundation. The proposed cover to the outer hoop is 40 mm below the reduction and 43.5 mm above. Exposure, fire cover and actual sleeve clearance need confirmation.
- **Confinement, Eq. 4.3.3.** Use the full concrete core area to the outside of the links. Bound the subdivided cell dimension by twice the longitudinal pitch plus a longitudinal diameter and two hoop diameters. The four [cage types](../../REPORTS/STUDIES/CHS457/ColumnBars/Types.csv) give 248.2–285.2 mm and a maximum single-link requirement of 128.34 mm². One Ø16 provides 201.06 mm². This assumes effective bar restraint by the specified crossties.
- **Capacity shear, Eqs. 4.2.3.1–2, p. 67.** Take the larger of both analysis shear components and the beam sway envelope for both joint directions and both ends. The latter uses 1.4 times opposing hogging and sagging strengths divided by 3.8 m. The peak analysis shear was 785.0 kN. Beam strength governed at 1,736.9 kN. The maximum steel shear index was 0.3879. The same capacity floor appears across action families because the cage is common.
- **Joint shear and hierarchy, §§4.4.1 and 4.4.4, pp. 70–74.** The [900 joint directions](../../REPORTS/STUDIES/CHS457/ColumnBars/Joints.csv) use the [revised beam bars](../../REPORTS/STUDIES/CHS457/BeamBars/Schedule.csv), a 480 mm breadth and the lowest nominal coefficient of 1.0. Pair each top and opposing bottom area with its sway resistance. The largest paired requirement is 4,899 mm². The design also ignores any column shear deduction and counts only ties in the central 480 mm strip. For this more demanding assumption, add one Ø16 crosstie along X at bar 6 and three along Y at bars 4, 6 and 8 at each 100 mm level through four storey 12 joints, nodes 1204, 1205, 1237 and 1238. These additions give 6,032 mm² along X and 10,053 mm² along Y within the strip over ten levels. The corresponding demands are 4,367 and 8,373 mm². Confirm actual bar paths at those four joints. The minimum sum-of-column to sum-of-beam strength ratio over the 864 applicable directions is 2.6130 at node 1238, Y. Use the minimum column resistance over both ends and all bracketed axial actions. Apply the roof waiver only to the remaining 36 hierarchy checks.
- **Development and splices, Table 4.3 and §4.5.1, pp. 74–75.** Straight tension development in M45 is 36 diameters, or 1,152 mm at the base and 900 mm at the roof. A 1,000 mm roof beam gives a nominal 960 mm from its soffit to the assumed top cover. This geometric allowance depends on the required development start plane and available bar path. Confirm both. Foundation depth, concrete grade and cover remain unverified. A lower footing grade may require greater development.
- **Continuation.** The 2,800 mm clear height gives no lap window after applying the 2d exclusion from both joint faces. Specify qualified mechanical connections where needed. Reserve alternating sets of 20 bars at 1,100 and 1,700 mm above the lower joint face, including reducing couplers at storey 14. The positions are proposed. Verify cyclic qualification, sleeve size, hook fit and tie continuity in the transition. The beam hooks and anchorage paths need their own three-dimensional check.

These results apply to the archived forces and stated reinforcement assumptions. No changes were made to analysis stiffness, mass, foundation geometry or nonlinear input. The schedule needs engineering review before fabrication.

## Reproduction

With the matching source and study folders, first generate the beam schedule. Call `components.nbc105.chs457_column_bars.build(source, study, study / "ColumnBars")` with `pathlib.Path` inputs. The source is the pinned R84 P28 baseline and the study is the CHS457 M45 folder with its seven run receipts. Run `python -m pytest -q tests/test_chs457_column_bars.py` after publishing the five CSV tables.
