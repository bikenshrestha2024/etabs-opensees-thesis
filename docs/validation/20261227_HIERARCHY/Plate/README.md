# P36 anchor transfer under alternate boundary loads

**HOLD.** The least favorable collective steel-only index is 0.7363 at the upper load. The first individual elastic shank reaches its screening resistance much earlier. Matched collection can spread this force only if the boundary frame supplies the missing couple. These ideal collector paths do not exist in the saved building. Do not lower the demand to achieve a pass.

## What the code asks

[ANSI/AISC 341-22, Seismic Provisions for Structural Steel Buildings](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=181), §H6.6d(2), printed p. 9.1-127, sets the collective shear target to the lesser of the **expected** steel plate and RC panel shear strengths. This is a conditional C-PSW/CE assessment. For a width w in mm the upper test is 0.6 × 1.1 × 345 × 36 × w / 1000 kN, with the project's assumed Ry and Fy. Establish the expected RC shear strength independently. The ratios in [Sensitivity](Sensitivity.csv) use fractions of this upper load. The stress labels divide by 564w mm² of net concrete solely to express a threshold. They are neither calculated M45 strengths nor the forces from a particular earthquake.

- §§H6.3 and H6.5d (pp. 9.1-125–126) require openings and the expected steel web plus active RC contribution for boundary demands. Keep §H6.6c all-edge plate development separate. Overall stability, local buckling tension and separation still require §§H6.5c and H6.6d(1).
- §D2.8 (p. 9.1-35) and ANSI/AISC 360-22, *Specification for Structural Steel Buildings*, §I8.3a, Eq. I8-3 (p. 16.1-117), give the conditional headed stud steel screen 0.75 × 0.65 × 450 × π19² / 4000 = 62.199 kN. Verify material, weld, anchor reinforcement, concrete breakout and pryout, groups, cyclic slip, splitting and tension interaction before relying on it. No plastic redistribution assumed.

## Results

| Path | Peak at 2 m | 4 m | 6 m | Maximum common RC stress before first shank limit |
|---|---:|---:|---:|---:|
| Steel top to RC bottom | 4.523 | 4.533 | 4.348 | 3.206 MPa |
| Five steel feeds to RC bottom | 3.944 | 4.017 | 3.374 | 3.618 MPa |
| Five paired steel feeds and RC pickups | 1.627 | 1.725 | 1.084 | 8.427 MPa |

At 20% of the upper load the end path peaks at 0.907. At 25% it reaches 1.133. Matching both sides gives 0.862 at 50%. Each distributed side takes five equal forces at 10, 30, 50, 70 and 90% of the cut height h. Changing the force pair reduces its overturning couple by Vh/2 or Vh respectively. At 4 m and 50% the paired option needs 37,707 kN m elsewhere and 3,279 kN per pickup level. The computed shank benefit excludes design and interference of those collectors. No bypass credit was deducted from V.

[Individual rows](Pier.csv) envelope all 225 [common masks](../Bars/Grid.csv) for M0–M6. The 2/4 m webs use the actual 2.3 m cut. The 6 m webs use 3.8 m. Retain all 159,528 potential sites across both faces, diagonal exclusions, opening lines and boundary exclusions from the [jamb trial](../Bars/README.md). No extra stud rows in header bands, spiral projections or trim zones. Jamb transfer, tolerance, spiral continuity and collector clashes remain open.

## Reproduce

Run `python path/to/Plate/plate.py` from the repository root with NumPy. Keep the sibling Bars folder. The script checks the grid digest and balances every unit load and interface resultant. P36 and two identical 282 mm leaves use shear stiffness Gtw/Δz. Steel E = 200 GPa and ν = 0.3. Concrete E = 33.54102 GPa × 0.5 or 0.7 and ν = 0.2. Identical leaves condense into one symmetric strip. Each surviving stud supplies 25, 100 or 400 kN/mm in parallel by row. One displacement fixes the reference. No bending, normal opening or variation within a row is resolved. Compared with all 36 previous OpenSees strip probes using their own masks and 3.8 m geometry, the maximum relative peak difference is 0.4911%. The old 5.164 used a different, 320-stud 2 m mask. No global model or recorder changed.
