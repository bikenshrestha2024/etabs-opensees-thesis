# M45 reinforced concrete walls with a central 28 mm plate

[All members](CHS457_BARS.md) · [Bands](../../REPORTS/STUDIES/CHS457/WallBars/Bands.csv) · [Each pier](../../REPORTS/STUDIES/CHS457/WallBars/Schedule.csv) · [Checks](../../REPORTS/STUDIES/CHS457/WallBars/Checks.csv) · [Summary](../../REPORTS/STUDIES/CHS457/WallBars/Summary.csv) · [Openings](../../REPORTS/STUDIES/CHS457/WallBars/Openings.csv)

**Research proposal only.** Retain the fixed openings, 600 mm gross wall and Fe500 bars. All dimensions are mm. The table below gives the main bars **per end**, ties in each 286 mm leaf, and web steel **per face**. The jamb bars are additional. Each mark is common to all seven layouts.

| Length | Floors | End length | Main bars at each end | End steel | Hoops | Vertical web | Horizontal web |
|---:|---|---:|---|---:|---|---|---|
| 2,000 | 1–5 | 400 | 16Ø32 + 4Ø16 | 5.70% | Ø16 @ 70 | Ø20 @ 100 | Ø25 @ 250 |
| 2,000 | 6–13 | 400 | 20Ø16 | 1.68% | Ø16 @ 70 | Ø20 @ 120 | Ø25 @ 275 |
| 2,000 | 14–25 | 400 | 20Ø16 | 1.68% | Ø16 @ 70 | Ø20 @ 200 | Ø25 @ 300 |
| 4,000 | 1–5 | 800 | 60Ø20 | 3.93% | Ø12 @ 60 | Ø20 @ 120 | Ø25 @ 225 |
| 4,000 | 6–13 | 800 | 28Ø20 | 1.83% | Ø12 @ 60 | Ø16 @ 150 | Ø25 @ 250 |
| 4,000 | 14–25 | 800 | 28Ø16 | 1.17% | Ø12 @ 60 | Ø16 @ 200 | Ø25 @ 300 |
| 6,000 | 1–5 | 1,200 | 64Ø25 | 4.36% | Ø12 @ 60 | Ø12 @ 150 | Ø25 @ 150 |
| 6,000 | 6–13 | 1,200 | 60Ø20 | 2.62% | Ø12 @ 60 | Ø12 @ 150 | Ø25 @ 150 |
| 6,000 | 14–25 | 1,200 | 60Ø20 | 2.62% | Ø12 @ 60 | Ø12 @ 150 | Ø25 @ 250 |

## Verification and exceptions

The basis is the Department of Urban Development and Building Construction, [Nepal National Building Code NBC 105:2025, Seismic Design of Buildings in Nepal, Annex A §§5.1–5.7, printed pp. 76–80](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=99). The boundary force distribution, band cutoffs, minimum bar gaps, and mixed cage are engineering assumptions. See also the [interaction model](CHS457_VERTICAL.md). The M60 capacities in that study do not enter this table.

- **Geometry and triggers.** Both ends receive cages. §5.3 gross stress thresholds are 9.0 and 6.75 MPa. The elastic estimate includes both bending axes. Four 2 m end segments per level give 100 local L/t = 3.33 exceptions per tower if individually treated as structural walls under §5.1(3). Retain all 700 occurrences pending system classification and an engineered solution. No opening was moved.
- **Section actions.** Sum signed layer forces at each cut before modal combination. Bound MRSM by paired preload and scaled CQC components at that cut. Bracket compression at both extremes and sum strong and weak interaction utilizations. Use 572 mm concrete for strength with no plate resistance. Collapse the central gap for weak-axis steel lever arms. This simplified envelope does not establish a full biaxial yield surface. Each boundary is checked as a short column with 0.2P plus the in-plane moment divided by 0.8L. Use §5.7 with the signed low compression bound and carry the previous top cut across each band change. Develop the controlling lower bars above each change before curtailment. Do not lap an entire layer at one level.
- **Boundary detailing.** Position four rows, two per leaf, at 40 cover to hoops. Use the reported offsets and pitches with overlapping closed hoops or restrained cross ties per §4.3. At the lower 400 zone use 4Ø32 per row at 85.33 pitch. Add two Ø16 per leaf halfway through the leaf at the two inner longitudinal stations. These bars also need positive lateral restraint. This gives 13,672 mm² at each end against about 13,562 required for the assumed axial force. The 0.99589 peak leaves very little reserve. Thirty-five lower pier positions exceed the 4% practical guidance, although each main end cage remains below 6% gross. Do not add uncounted laps or trim within those cages. Verify spacing, ties, splices, anchor and connector paths with actual cover and constructability tolerances.
- **Shear.** For §5.2 take d = 0.8L, use a lower bound of 0.25% vertical steel for concrete shear and provide at least 1,500 mm²/m total in both curtains. Retain the gross maximum 0.62√45 = 4.159 MPa independently of horizontal area. All six ULS ESM exceptions occur at level 13. The blank required areas at those cuts mean section redesign is required. A steel-only reserve is used solely to avoid dropping the horizontal provision. The assigned plate share is conditional on full bond. The separate IS initial action and IS shear reference do not set this reinforcement.
- **Openings.** Under §5.6 count interrupted curtain bars over the full 2,000 × 2,300 opening, including possible edge bars. Replace at each jamb with 7Ø25 per face, full height. Reserve a 400 strip alongside the boundary, first bar 50 past the end zone, then 50 pitch at depth 186 from each face. At each head and sill use 6, 5, 4 Ø25 per face for levels 1–5, 6–13, 14–25 respectively, with 900 straight development beyond each side under the trial bond assumptions. Check the base sill independently. These bars receive no flexural credit. [Coupling beam checks](CHS457_COUPLING_BARS.md) show collisions with the assumed straight paths. The strip plan replaces area only.
