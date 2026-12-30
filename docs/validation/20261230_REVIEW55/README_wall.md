# M5 and common Trial 1 wall checks

**The 600 mm composite wall has a candidate section for testing. The saved RC forces still exceed the revised RC limits.** The calculation reads the nine complete windows with signed histories. Each provides 375 cuts. Together they contain 23,972 accepted states including the initial rows, or 8,989,500 cut observations. The interrupted critical runs and earlier P36 windows supply no new matched response.

## Continuous central plate and two reinforcement cages

| Storeys | Plate mm | Concrete | Concrete each side, mm |
|---|---:|---|---:|
| 1 | 145 | M70 | 227.5 |
| 2 | 110 | M70 | 245 |
| 3 | 75 | M70 | 262.5 |
| 4–5 | 55 | M70 | 272.5 |
| 6–12 | 45 | M65 | 277.5 |
| 13–14 | 45 | M45 | 277.5 |
| 15–25 | 36 | M45 | 282 |

The single plate stays at the centreline through all storeys in each pier. The trial assumes full bond and continuous transfer at thickness changes. Concrete thickness equals 600 mm less the plate. A 34 m rectangular wall length and full storey heights give an upper estimate of 1,736.53 kN additional plate weight net of displaced concrete at 77 and 25 kN/m³. The estimate omits reinforcement changes. A new building response would need updated gravity, mass and stiffness.

- Use Fe550 throughout the reinforcement. The two web curtains each have Ø22 vertical at 100 mm and Ø20 horizontal at 75 mm. Transverse steel is Fe550 with 415 MPa credited in the shear and confinement comparisons. Horizontal steel alone exceeds the design shear stress ceiling at each level. This capacity check sets no minimum concrete contribution.
- Confine both ends over 20% of the pier length at every floor. A 2, 4 or 6 m pier has 400, 800 or 1,200 mm at each end with 16, 32 or 48 Ø22 vertical bars per end, respectively. Each leaf has 2, 4 or 6 independent 2 × 2 groups per end. Each group uses Ø20 closed links at 50 mm pitch. No link crosses the steel plate.
- Provide 40 mm clear to outer horizontal bars and to hoop ends at the perimeter. The outer leg behind the Ø20 horizontal mesh begins 60 mm from the face. Each hoop has outside dimensions 145 mm × (leaf thickness − 100 mm). This leaves 40 mm to the plate. The smallest gaps are 30 mm vertically between hoops and 30 mm along the end between groups, against an assumed minimum of 25 mm or bar diameter if larger, with 20 mm aggregate. Boundary steel is 2.534% of gross area and up to 3.342% of nominal net RC area. The maximum link area ratio required/provided is 0.86209. The computation uses overall core dimensions of each leaf at the boundary. It does not sum overlapping core areas.
- The 135° hook tail allowance is 120 mm. The check only compares its diagonal projections to the hoop's inside dimensions. Bend diameters, hook clashes, gradual inward shifts of the second bar row at plate transitions, and placement of the coupling bars or seats remain open. The web-only space after mesh and two 25 mm gaps is 95.5 mm per leaf at storey 1. The confined ends leave only 40 mm between link and plate. **The web clearance cannot be used through the jamb cage.**

## What the results mean

| Check | Ratio | Interpretation |
|---|---:|---|
| Installed plate interaction at recorded plate forces | 1.64333 | 61 cut-window rows over one |
| Proposed plate at recorded plate forces | 0.85786 | 0.97564 with 335 MPa and 5% higher actions |
| Installed M45 net RC shear | 1.64685 | 378 cut-window rows over one |
| New net RC shear at recorded RC force | 1.46863 | 181 over, peak at M2 Loma Prieta XY, S2, 8.365 s |
| New net RC axial and bending at recorded RC forces | 1.23400 | 22 over |
| New RC edge under recorded RC forces | 1.75885 | 167 over |
| Revised bars with earlier Review 52 plate grid and revised grades | 1.29969 | Composite end governs, 65 over |
| Full shear compared to new steel plate alone | 0.55765 | Conditional on effective restraint |
| Entire section at simultaneous axial, moment and shear | 0.75245 | 0.81034 adverse |
| Composite end strip at simultaneous actions | 0.91171 | 0.97976 adverse |

The number of flagged rows counts one per interval and cut. Multiple rows can refer to the same physical pier. Separate maxima can come from different instants. The larger section clears the idealized composite resistance checks, but redistribution is essential. A strength comparison at fixed forces cannot establish the new partition of loads.

### Force recovery and checks

1. `WallChecks55.csv` retains all 3,375 cut-window identities. The reader verifies the Review 52 window manifest, Review 54 history digests, signed receipts, input identities, clocks, geometry and six-component equilibrium at every state. Compression is positive on the chosen cut. Plate, RC and links sum to total. The full section comparison uses total actions once. `panel_NMV` removes the link contribution first to show the panel-only result. Transverse actions and torsion are listed as separate magnitudes. They have no resistance check here.
2. `WallCages55.csv` records three lengths at every storey. The net RC stress uses |Vrc|/(0.8 L bnet) with the 0.62√fck cap and an independent horizontal bar check without concrete shear credit. `joint` checks vertical steel under the retained RC forces using §5.7 of the Nepal code. `transfer_kN` is the excess of absolute RC shear above its revised limit. At the same instant only, signed excess goes to the plate with the link held fixed. This preserves equilibrium and keeps plate interaction below 0.85787. The greatest required transfer is 4,219.09 kN on S13. This scenario assumes transfer can occur. It does not establish a force path or address the concurrent RC boundary deficit.
3. The plate reference retains the project's rectangular plastic interaction M/Mp + (N/Np)² under concurrent von Mises shear reduction, with a separate shear comparison. The historical installed reference and the adverse Review 52 grid reproduce all 25 previous values. No archived peak strains are combined to construct new stresses.
4. For the whole wall, all in-plane shear is charged to the continuous steel plate in the strength calculation. No RC shear capacity is added. Plate normal capacity at that state is limited by √[(0.9 Fy)² − 3τ²], rounded down to the next 5 MPa band. The axial and bending resistance diagram assumes plane sections, compatible strains, no concrete tension, the project concrete block, discrete Fe550 bars with displaced concrete removed, and the central plate at E = 200 GPa with the reduced stress limit. The concrete area excludes the plate before integration. The reported use is demand divided by the resistance on the same N–M ray at the given shear. Rechecking the governing instant for every cut with 400 strips instead of 200 changed use by at most 0.000701.
5. The supplemental short-column end comparison uses 0.2N + |M|/(0.8L), with consistent force units. Resistance includes 0.4fck on net concrete less bars and 0.67fy on bars. The composite end comparison adds the reduced normal resistance of **only the end strip** of the plate. This is a separate capacity bound. The axial and moment diagram still must be checked. The adverse cases use 335 MPa plate yield in lieu of the assumed 345 MPa and 5% higher actions. The composite end adds 1.5 times the prismatic plate weight increase from the current floor up. The adverse whole-section check covers both with and without that gravity increment. Plate grades at these thicknesses and the higher concrete grades are research assumptions.
6. `WallLevels55.csv` and `WallWindows55.csv` give the floor and interval summaries. The earlier grid uses 80/70/65/55/55/40/40 mm then 36. The old-geometry column uses the new bars but the original plate and M45, so this is a sensitivity. The archived model remains unchanged.

## Sources and limits

[NBC 105:2025 Annex A §§2, 4.3 and 5.1–5.9](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) provides the reinforcement and confinement rules and the RC wall checks. Fe550 assumes qualifying thermomechanically treated bars, elongation above 14.5% and the required strength ratio of at least 1.15. The numerical section law follows the repository's [RC implementation](../../../components/nbc105/rc_section_design.py). Boundary confinement is retained at both ends throughout. Linear gross-stress triggers for discontinuing confinement were unnecessary for this choice.

[AISC 341-22 §H6.5](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf) supplies a conditional steel web shear reference of 0.90 × 0.6 Fy Asp. It depends on restraint and stability, including a buckling assessment. The ideal bonded model does not establish compliance with those requirements or capacity design of the surrounding members. [Jiang et al. 2019, Fig. 19 and conclusions](https://doi.org/10.3390/app9142820) measured approximately linear plate strain distributions in flexure specimens near peak response and also observed post-peak deterioration. This supports examining compatible strains but does not validate the proposed thicknesses, end assumptions or cyclic response.

## Reproduction

Run `python -B docs/validation/20261230_REVIEW55/wall55.py NEW_DIRECTORY` from the repository with the frozen outputs and project environment. It uses the idle, single-threaded historical reader. It refuses existing result names and starts no solver.
