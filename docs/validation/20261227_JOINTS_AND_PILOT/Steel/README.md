# Steel connection alternatives for the 550 mm beam study

**Hold the building on the current model.** This study tests local alternatives for Common550_CHS406x20_P36, schedule 20261226_235303, through Claude's revision 2a6a36e2. No candidate here is approved or represented in the saved building. No additional brace ribs, altered openings, extra supports or changed loads were introduced. M0 and M2 have no CHS legs. All seven layouts have P36. The braces total 296 legs, with 592 ends at 148 apex, 118 column and 24 wall points.

### 1. Wall steel and concrete

Keep the centred vertical web continuous across floor lines, 282 + 36 + 282 mm through the thickness. Run collectors to actual boundary steel and provide framing on every edge including openings. Keep crossing seams staggered and coordinate discontinuous orthogonal branches. A shop matching-filler complete-joint-penetration (CJP) web splice and continuous CJP connection to a receiver are candidates for review. [AISC 341-22 §§H6.3–H6.6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=179) separates nominal edge shear development, expected plate and active concrete actions on boundaries, and anchor tension and shear.

[Local.csv](Local.csv) compares nominal shear 7.452 kN/mm with two 19 mm fillets at 5.925 kN/mm. Their ratio is 1.258. Increasing both legs to 27 mm reduces the weld-metal ratio to 0.885, yet specified parent rupture still gives 1.022. Changing weld size alone is insufficient. For matching CJP the parent controls. If AISC 341 §A3.2 applies **on the same plate** and certified A572 grade 50 plate is supplied, Ry = 1.1 and Rt = 1.2 give a governing shear resistance of 8.1972 kN/mm, or 0.909 against nominal demand and exactly 1.000 against expected plate shear. Require independent confirmation of that credit and actual plate grade. No expected-strength credit transfers to a receiver.

A deliberately severe combined stress probe on an intact receiver uses √(13.662² + 3 × 8.1972²) kN/mm divided by 0.9 Fy t, with Fy = 0.345 kN/mm². At 60 mm the index is 1.058 and at 70 mm it is 0.907. These simultaneous maxima test sensitivity. They do not establish weld-group, axial-flexural, HBE or VBE strength. Resolve active concrete forces, through-thickness properties, weld access, seismic toughness, splice location, protected zones and inspection before accepting any thickness. For scale, an extra 34 mm over each 100 mm wide strip of web would add 0.262 kN/m of steel before concrete displacement.

#### Conditional buckling and connector test

[SpringBounds.csv](SpringBounds.csv) reports a new analytical elastic check of an ideal, simply supported, uncracked steel web under uniform shear. For a **bare** plate, an 18 × 18 sine Ritz upper bound on critical shear divided by nominal shear is 0.696 for 4 × 3.8 m and 0.544 for 6 × 3.8 m. Those bare idealizations buckle before reaching nominal shear. A ratio above one is inconclusive. The actual encased system has different boundary restraint.

For restrained panels, the following rounded-up stiffness targets suffice in the stated mathematical model at order 768. Each point is one equivalent transverse restraint of the web relative to fixed supports. Its stiffness must include anchor deformation, local concrete and leaf flexibility. A shank shear strength cannot be substituted.

| Width × height in m | Retained locations | Sufficient ideal K per point in kN/mm |
|---|---:|---:|
| 2 × 2.3 | 90 | 0.31 |
| 4 × 2.3 | 212 | 0.33 |
| 2 × 3.8 with 96 additional upper points | 186 | 0.65 |
| 4 × 3.8 with 176 additional upper points | 388 | 0.83 |
| 6 × 3.8 | 552 | 11.27 |

[Points.csv](Points.csv) intersects the provisional positions surviving all 225 pier schedules by width. These subsets are for stability only. Keep the prior shear grid for separate checking. The 2.3 m assumption requires a real transverse restraint along that line. Without it the lower grids alone did not yield a sufficient bound on a full storey. [UpperTrialPoints.csv](UpperTrialPoints.csv) adds eight rows at 150 mm, z = 2450 to 3500 mm above the floor, on the same pier columns. Check every point against the final diagonal, hoop, crossing and collector geometry. No point crosses a door in the ideal rectangles. A new bar arrangement invalidates the exclusion grid until rechecked. The 6 m threshold falls from 14.64 to 11.69 to 11.27 kN/mm at orders 256, 512 and 768 as the conservative tail decreases. Use stiffness above the stated bound. A failed sufficient bound leaves the result unresolved.

Do not count the two concrete leaves as fixed support without showing relative stiffness and common-mode stability. Opposing studs may share one coordinate. Count only reversible active restraint after separation. Obtain force–slip and pullout data, then verify inelastic buckling tension, group shear, combined interaction, cyclic cracking, panel motion and local splitting under §H6.6d. The analytical check cannot certify composite action.

### 2. Tube and gusset

The project connection comparison uses T = 1.1 × 1.25 Fy Ag = 11,517 kN and C = 1.25 Fy Ag = 10,470 kN as a compression ceiling. Confirm material availability, actual design thickness and project factors. [AISC 341-22 §§F2.5b–F2.6c](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=127) is a supplementary SCBF comparison. No system classification follows. [AISC 360-22](https://www.aisc.org/2022spec), Table D3.1 case 5, Table J2.5 and §§J4.1–J4.3 govern the arithmetic. The supplied editions were checked at printed pp. 9.1-5–7, 73–76 and 125–127, and 16.1-34, 127, 131–132 and 145–146.

Test a 40 mm gusset, 42 mm nominal diametric slot and up to 52 mm deducted per wall including root relief. Use four **effective** 720 mm CJP seams. Two opposed 106 × 16 mm curved local saddles straddle the weakened section on the intact tube sectors. Each is 400 mm long with 180 mm effective development on each side and 40 mm for relief and runout. Use two 14 mm longitudinal fillets per side of each saddle. Require actual access and a qualified root detail. These are local end reinforcements only.

* With a common trial shear-lag factor U applied to the full reinforced net area the ratio falls from 1.098 to 0.973. Confirm actual load distribution and the effect of curved plates. The tube adjacent shear ratio is 0.987. The 1,000 mm effective gusset width and the assumed block path still need to exist physically.
* For Fy 345 MPa, Fu 450 MPa, 490 MPa filler and the conservative saddle development factor 1.25, each strip requires 731.4 kN on each side. The weld ratio is 0.931. Verify actual material, metal toughness, local bending, fatigue and out-of-plane rotation under reversed loading.
* [Lengths.csv](Lengths.csv) deducts the 550 or 625 mm column half-width or 300 mm normal wall half-width, a 1,000 mm beam soffit, a 219.2 mm radial envelope and an 80 mm perpendicular gap at each end. It assumes face-normal approach in plan and floor line at the beam top. Earlier 750 + 260 mm per end overlaps on 256 legs. The revised 720 + 180 + 20 mm fits longitudinally on all legs, with only 37 mm minimum gap. **Every leg still intrudes on a conservative middle-quarter exclusion measured on the shortened tube.** Check the actual protected length, weld terminations and inelastic hinge development. Do not issue this detail. A qualified short end casting or reworked node geometry warrants testing if the required clear length cannot be established.

### 3. Concrete pryout and the steel bypass alternative

Claude's 310-stud steel check excludes concrete breakout. Even the revised 336-stud reference gives 2.196 in pryout for T against C. The original reference uses 5,000 psi cracked concrete and idealized edge areas. It cannot qualify M45 concrete. Reject direct reliance on that group. Do not add a steel path in parallel and assume it attracts the entire force.

For a separate trial, carry all apex load through a fork below the beam to two closed steel girders, one each side of the RC beam, terminating in common steel nodes at the column or wall. No resistance is assigned to beam studs. With a 25 mm space each side and 250 mm box width the assembly is 1,100 mm wide before tolerances. Intersecting bays must share a diaphragm. No space has been verified for the crossing connections or concrete placement. The lower brace feet require independent two-direction force transfer into column or wall steel. Refer to the original column bounds for those feet.

[Pairs.csv](Pairs.csv) tests both legs independently at T, −C, −0.3C and zero. T against T gives 18,079 kN down. This robustness case need not occur concurrently in the tower. It governs the girder screen. Two 250 × 1,500 mm boxes with 70 mm flanges and 60 mm webs give index 0.937 at a 60:40 split but 1.093 at 70:30. The fork sees 1,537 kNm of imbalance even at 60:40. [ApexBounds.csv](ApexBounds.csv) uses independent absolute component bounds per node and method from the archived five families. The maximum trial index is 0.562. [UpperNodes.csv](UpperNodes.csv) identifies 142 upper receivers, 124 shared. Three-bay nodes reach a conservative 27,531 kN downward bound and require concurrent frame and slab actions, joint shear and local anchorage checks. These are alternative force paths, not forces to add to the existing beam's apex force.

[GirderSweep.csv](GirderSweep.csv) searches 250 mm wide boxes at 5 mm increments in flange and web thickness. The lightest sampled at 70:30 with index ≤0.95 is 1,650 mm deep with 100 mm flanges and 50 mm webs, 180.18 kN per pair. This adds 10,090 kN on M5 before forks and receivers and leaves only 2.01 m to the lower floor. At 1,500 mm depth, 95 mm flanges and 70 mm webs add 11,948 kN on M5. Both exceed the prior 106 kN estimate. Do not adopt them without a complete stiffness and weight revision. The table omits unsuccessful depths. No diaphragm, gusset or fork weight credit is assumed.

The 6 m simple-span screen applies H at the work point above the girder centre, |V|L/4 + |H|e/2 at midspan, |V|/2 + |H|e/L at support and full assigned H axially. Girder self-weight at 77 kN/m³ is multiplied by 1.5 for adverse effects and omitted for uplift. Indices take the larger of a peak elastic normal plus average shear stress probe and an H1 interaction proxy with K = 1, E3 weak-axis buckling and elastic yield moment. Grid proportion filters of clear web/web thickness ≤32 and clear flange/flange thickness ≤10 are study assumptions. Check plate slenderness, local bearing, torsional and lateral stability, fork flexibility, welds, support compliance, fire cover, second-order effects and RC load sharing separately.

### 4. Calculation and verification

Run with Python 3.12 and NumPy. Scripts write only the local CSVs. The second route argument verifies seven original model and design pairs. Source CSV hashes are listed in [Inputs.csv](Inputs.csv).

    python route.py path/to/Connections235303 path/to/Common550_CHS406x20_P36
    python buckling.py path/to/Connections235303
    python -m unittest test_route test_buckling

The plate calculation is a study derivation, not a code equation. Use Kirchhoff steel bending rigidity D = Et³/[12(1−ν²)], E = 200 GPa, ν = 0.30, and unit-normalized sine products over width w and height h. The bare-plate upper bound comes from the largest positive generalized eigenvalue of the shear form 2∫u,x u,z against bending energy. The square-plate coefficient reproduces approximately 9.34.

For the sufficient restraint test, bound absolute shear by N∫|∇u|² at N = 7,452 N/mm. Each sine mode has residual energy coefficient e = Dq²−Nq with q = π²[(m/w)²+(n/h)²]. Project the sampled displacement onto the orthonormal span of mode samples with q < 2N/D. Dropping the remaining spring energy is conservative. Let A contain projected samples for e ≤ 0. For positive e, sum projected sample outer products divided by e into C. Eliminating these positive modes gives the matrix diag(e_low) + Aᵀ(C + I/K + δI)⁻¹A. Bisection checks positive definiteness. With r points, maximum dimension b and retained order k, δ = 4r(b/π)⁴/[wh k² (D−N b²/((k+1)π)²)] bounds the omitted matrix norm by counting at most 2j pairs at maximum index j and summing 2/j³. This bound uses linear, independent, bilateral, transverse springs. A real moving leaf can have a very different stiffness matrix.

The two cyclic references motivate qualification under reversal. Neither tested the proposed sizes. See [Martínez-Saucedo et al.](https://doi.org/10.1061/(ASCE)0733-9445(2008)134:7(1252)) and [Lehman et al.](https://doi.org/10.1061/(ASCE)0733-9445(2008)134:6(890)).
