# 28 mm plate connectors with fixed openings

[Source](../../../../components/nbc105/p28_connectors.py) · [Checks](../../../../tests/test_p28_connectors.py) · [Revised diagonal cages](../ui/p28_anchorage.py.md) · [Plate IFC](../ui/r90_plated_ifc.py.md) · [Buckling method](../nbc105/p25_h6.py.md)

**Decision — keep the geometry for research and reject unconditional composite action.** The dense proposal avoids the assessed cage envelopes. Concentrated stud shear, breakout, post-yield tension, welds and boundary restraint remain open. No connector or connector mass has been inserted into the active building. Do not substitute the 25 mm trial frame for the present 28 mm plate.

Run the following from the repository in the project Conda environment. The study writes into REPORTS/ALL_LAYOUTS/P28_linear/Connectors. It reads the seven source identities, verifies 225 identical plated piers and 100 headers, then uses the common revised cages. No history job starts.

```powershell
python -m components.nbc105.p28_connectors "../outputs/Common480_SHS350x16_R90x14_P28"
```

## Placement and mass

The original trial had 108,800 studs of 19 × 180 mm per tower. Against the proposed cages 3,284 positions fail the envelope reservation. The replacement sensitivity uses shanks 19 mm in diameter, 160 mm tall **including** 32 × 10 mm heads. At each retained point the stud starts 14 mm from the wall midplane and reaches 174 mm from it. The outer face has 126 mm of concrete remaining. Both faces are needed. The 19 mm diameter is already at the seismic maximum.

- Link **Studs.ifc** once alongside the shared P28 plates, one P28 host and the proposed P28_Cages.ifc. Use the same coordinate origin. Each of 450 face groups reuses horizontal rows of IFC cylinders. Stud_faces.csv gives GlobalIds. Native Revit import, reinforcement beyond the supplied diagonals, weld footprints and assembly access are unverified.
- Panels.csv gives the low end of each pier and Patterns.csv defines each retained station. Read the two masks in negative then positive normal order separated by a vertical bar. Each comma separates increasing elevations. A hexadecimal row uses bit zero at the smallest horizontal position. X plates advance along X with ±Y studs. Y plates advance along Y with ±X studs.
- For each face, remove the complete head-width sweep within 25 mm of any inclined cage enclosure or return plate. Reserve 225 mm at Y-panel ends near perpendicular X studs. On X piers keep two dense border rows and two rows around exclusions. Away from them retain every other row and column. The revised 383,198 studs replace approximately 19.38 m³ of concrete, adding **1,008.016 kN** per tower before welds. This very dense count makes constructibility a concern. Use a new mass ledger and solver replay before adopting it.
- Spacing.csv checks minimum pitch and the largest empty circle with its centre inside a continuous 25-storey strip using Voronoi vertices. The largest sampled diameter is 607.79 mm, extremely close to 608 mm. This geometric indicator excludes boundary maxima. Some individual interrupted lines have gaps exceeding 608 mm, including lines where field thinning removes intermediate stations. AISC 360-22 §I8.3e prescribes 4d to 32d pitch. Review the irregular array and the free edges directly. The void indicator is not a code spacing waiver.

## Plate stability and load path

The [American Institute of Steel Construction, *Seismic Provisions for Structural Steel Buildings*, ANSI/AISC 341-22, §§H6.5–6, printed pp. 9.1-126–127](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) separates elastic buckling, local inelastic connector tension and collective shear. Nominal web shear is 0.6 Fy t b. Adopted Fy is 345 MPa, expected multiplier 1.1. H6.6d(2) takes the smaller expected steel and concrete strengths. The actual expected concrete contribution is unknown. Use full expected steel shear as an upper target throughout, without credit for parallel RC strength.

Buckling.csv uses simply supported edges, a Kirchhoff sine series and two RC leaves each 286 mm thick at half of 33.541 GPa. Steel E = 200 GPa. The reduced pattern takes only 128 paired points per 2 m of width, evenly indexed through the common stations. Take 1% of EA/L for one tensile shank at each point. The legacy function references L = 180 mm, so its input stiffness fraction is multiplied by 180/160. Reflect the stations to check the other shear sign. The 14 and 24 term heights assess truncation. The 24-term minima of critical shear over nominal are **1.884, 1.674, 1.951** for widths 2, 4 and 6 m. With no stud or leaf restraint these fall to 1.132, 0.421 and 0.329. The 28 mm model has no verified continuous steel framing on all edges as required by §H6.6c. The assumed perimeter and the shank restraint must be justified independently.

## Connector checks

[ANSI/AISC 341-22 §D2.8, printed p. 9.1-35](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=89) reduces each shank strength by 25%. The [AISC *Specification for Structural Steel Buildings*, ANSI/AISC 360-22, §I8.3, Eqs. I8-3 to I8-5, printed pp. 16.1-116–119](https://www.aisc.org/aisc/publications/current-standards/aisc-360/) provides the steel ceilings. Fu = 450 MPa is a procurement assumption. Factored shank ceilings are 62.20 kN shear and 71.77 kN tension. Minimum separation for isolated tension behaviour is 3h and minimum edge distance 1.5h. These closely spaced groups need developed anchor reinforcement or a concrete anchorage check. To reach each isolated steel ceiling by reinforcement at 500 MPa requires 255.18 mm² per action per anchor, fully developed across the potential failure plane. No reinforcement is counted twice or credited here.

| Width m | Upper target kN | Worst tributary use | Rigid transfer use | Rigid stud share ceiling | Other path at least kN |
|---|---:|---:|---:|---:|---:|
| 2 | 12,751.2 | 1.445 | 3.258 | 30.69% | 8,838 |
| 4 | 25,502.4 | 1.490 | 2.074 | 48.21% | 13,207 |
| 6 | 38,253.6 | 0.493 | 1.989 | 50.29% | 19,017 |

Transfer.csv compares uniform traction on both faces using clipped Voronoi tributary areas against the rigid coupon at 100 kN/mm per shank. The shear-only share ceiling is the smaller of unity and the inverse of peak utilisation. Extra transfer is the remaining force. These are linear proportional bounds. They cannot reduce §H6.6d collective demand. A revised distributed connection would need an actual load path, development and cyclic evidence.

Elastic.csv solves all 60 distinct station patterns. Each coupon has three plane-stress layers with bilinear rectangular elements, full 2 × 2 Gauss integration, two directional springs per active stud and no adhesive bond. Only the steel base is fixed. A common nonrotating RC platen at the top transmits horizontal force. This is a severe local test. The building does not impose those coupon boundary conditions. Spring shear totals and base reactions must recover the applied target. Mesh refinement halves both increments for the governing pattern at each width. Peak utilisation changes by less than 2% at the trial 100 kN/mm stiffness.

Slip.csv also tests 25 and 400 kN/mm on these same three patterns. A separate ideal plastic redistribution hypothesis caps the resultant force at 48% of the shank ceiling using a radial return and a consistent tangent. This chosen cap leaves a small conditional margin for the 1 mm tension sensitivity. Equilibrium at 100 kN/mm needs peak slips around 3.64, 2.18 and 2.02 mm. These slips and the implied deformation capacities need independent cyclic testing. Equilibrium alone does not verify the connection.

Tension.csv assumes a diagonal strip of width √2 times pitch, stressed to expected shear. The end reaction is twice the strip force times the sine of the angle with tangent π times bow over pitch. This assumed shape has no measured post-yield calibration. At 1 mm bow the pull approaches 56.65 kN and the conditional interaction at the proposed cap approaches 0.969. At 2 mm the pull alone exceeds steel resistance. A credible local buckling test and group design remain essential.
