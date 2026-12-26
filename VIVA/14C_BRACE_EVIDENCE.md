# 14C. What the brace and wall experiments establish

[Viva index](README.md) · [Layouts](02_LAYOUTS.md) · [Trial connection calculations](../docs/validation/CHS457_CONNECTIONS.md) · [Studio and Revit export](../docs/source/components/ui/chs457_export.py.md)

**Viva answer.** The smooth round tube removes the projecting ribs and their longitudinal welds. Its gross area is close to R84, but its radius of gyration, local buckling mechanism and end detail differ. The seven papers support checking those mechanisms separately. None tested this tower's round brace, twin forks, RC collector and embedded plate together. Connection qualification and building performance remain open.

## Start with the actual trial

The [connection calculation](../components/nbc105/chs457_connections.py) considers a 3.0 m horizontal run and 3.8 m rise. Pin-to-pin length is 4.8415 m. The following gross-section comparisons use K = 1 and idealized geometry. For the last column only, use the sensitivity values Fy = 345 MPa and E = 200 GPa. Keep the assembly's inherited 210 GPa modulus separate.

| Section | Area (mm²) | I (mm⁴) | KL/r | Normalized slenderness |
| --- | ---: | ---: | ---: | ---: |
| R84, SHS 350 × 350 × 16 with a centred external 84 × 15 rib on each face | 26,416 | 518,542,175 | 34.56 | 0.457 |
| CHS457, 457.2 × 19.05 without ribs | 26,222 | 630,439,639 | 31.22 | 0.413 |

R84 projects to 518 mm across opposite ribs. CHS457 leaves 11.4 mm on each side when centred over a 480 mm beam. These are outline dimensions before allowing for welds, cap, local reinforcement or tolerance. A section fitting inside a beam's outline does not establish a viable transfer detail.

| Layout | M0 | M1 | M2 | M3 | M4 | M5 | M6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Steel brace legs | 0 | 20 | 0 | 56 | 36 | 112 | 72 |
| FVD legs | 0 | 0 | 20 | 0 | 20 | 0 | 40 |

Carry the same wall and opening geometry through all seven comparisons. Run each layout with its own mass, stiffness and force recorders. Keep the ESM comparison, governing MRSM calculations, initial P-Delta sensitivity and individual history records identifiable. Do not import R84 demand or an R84 history pass into CHS457.

## What happens after one chevron leg buckles?

**sen2016.pdf** · Andrew D. Sen, Charles W. Roeder, Jeffrey W. Berman, Dawn E. Lehman, Chao-Hsien Li, An-Chien Wu and Keh-Chyuan Tsai (2016). [Experimental Investigation of Chevron Concentrically Braced Frames with Yielding Beams](<https://doi.org/10.1061/(ASCE)ST.1943-541X.0001597>). *Journal of Structural Engineering* 142(12), 04016123.

Four two-story steel chevron frames were tested at NCREE in Taiwan. See pp. 04016123-2 to -4, Figs. 1-3 and Table 1 for the mechanism and specimens, then p. 04016123-8, Fig. 6 and Table 5. S1 and S2 reached first-story drift **ranges** of 2.03% and 4.83%. The corresponding ranges before a 20% loss of peak base shear in one direction were 0.96% and 4.70%. S3 sustained a second-story brace connection fracture. S4 had a first-story brace fracture and peak downward first-story beam midspan displacement of 0.83% of span. The beam can yield and limit attainable brace tension. Multiple specimen properties varied. Drift range is different from a one-sided building drift limit.

**Apply to the inverted V.** With positive tension and compression magnitudes T and C, the ideal symmetric apex actions have magnitudes |T - C| × 3.8/L vertically and (T + C) × 3.0/L horizontally. For CHS457 take T = 1.25 Fy Ag = 11,308 kN and, solely for illustration, residual C = 0.30 T. The resulting actions are about 6,213 kN vertical and 9,109 kN horizontal. This is an equilibrium sensitivity. The separate 1.375 Fy Ag connection target is 12,439 kN per leg. Neither value is a measured tower response. Check signed simultaneous end actions, gravity, beam sag and reversal, column demand, joint shear and the path to the core at every active outrigger and cap level. A favourable peak axial ratio alone cannot close the RC beam check.

## How does the end release rotation while carrying force?

**lehman2008.pdf** · Dawn E. Lehman, Charles W. Roeder, David Herman, Shawn Johnson and Brandon Kotulka (2008). [Improved Seismic Performance of Gusset Plate Connections](<https://doi.org/10.1061/(ASCE)0733-9445(2008)134:6(890)>). *Journal of Structural Engineering* 134(6), 890-901.

The 13 HSS specimens in Tables 1 and 2, pp. 894-895 (PDF 5-6), illustrate the trade-off. HSS-01 with a 2tp clearance reached a 2.9% drift range (+1.3% to -1.6%). HSS-05 and HSS-06 with an 8tp elliptical clearance reached 4.8% each. HSS-11 with a heavier plate and larger beam reached 2.6%. Review Fig. 4, p. 893, Fig. 14, p. 899 and Eqs. (3)-(5b), pp. 899-900. The ellipse provides space for gusset yielding as the brace rotates. Other specimen variables also changed. The 8tp dimension belongs to that gusset detail. It cannot specify the fork gap, weld development, embedment or the thickness of P28.

**martinez-saucedo2008.pdf** · Gilberto Martinez-Saucedo, Jeffrey A. Packer and Constantin Christopoulos (2008). [Gusset Plate Connections to Circular Hollow Section Braces under Inelastic Cyclic Loading](<https://doi.org/10.1061/(ASCE)0733-9445(2008)134:7(1252)>). *Journal of Structural Engineering* 134(7), 1252-1258.

For the three CHS specimens see Eq. (1), p. 1252, Figs. 1-3 and Tables 1-2, pp. 1253-1254. Table 2 gives 168.5 × 6.35 mm, 250 mm weld length and Lw/w = 1.07. Measured gross area was 3,126 mm². The conventional A-CY net area was 2,707 mm² and AnFu/(AgFy) was 1.11. Tables 3-4, p. 1255 (PDF 4) and Fig. 7, p. 1257 distinguish protocols. A-CY and modified hidden-gap MHG-1 under ATC-24 reached peak tensile forces of 0.96 and 0.99 AgFy at excursions of ±5δy. MHG-2 reached 1.20 AgFy under a **modified loading protocol**, with eventual necking and tensile fracture at midlength. The modified load introduction reduces shear lag. There is no transferable 20% capacity bonus for a pin.

**Project decision.** Check the actual tube-to-cap development, any slot loss, weld rupture, diaphragm distortion, biaxial rotation, pin bearing and bending, prying, cyclic slip and unequal sharing between the two proposed forks with 250 mm pins. Equal sharing is an assumption. The [connection trial](../docs/validation/CHS457_CONNECTIONS.md) reports problems with a single fillet weld and the small RC seat. Develop tension and compression through the collector into confined beam and column cores. Record eccentricity and the resulting moment. A centred work point in the global model cannot detect a local physical offset.

## Which slenderness and fracture evidence can be transferred?

**tremblay2002.pdf** · Robert Tremblay (2002). [Inelastic seismic response of steel bracing members](<https://doi.org/10.1016/S0143-974X(01)00104-3>). *Journal of Constructional Steel Research* 58(5-8), 665-701. [Author's university record](https://publications.polymtl.ca/26235/).

Table 1, pp. 671-675 compiles 76 cyclic tests from nine studies. See Figs. 3-5 and pp. 676-677. Eq. (1) uses λ = (KL/r) √[Fy/(π²E)] with a database range of 0.31-2.01. Figs. 11-13, Table 4 and Eq. (5), pp. 687-688 give the postbuckling regression C′u = min[Cu, Ag Fy (a + b λ^(-c))]. For the symmetrically loaded Class 1 subsets there were 39, 37 and 42 observations at compression ductilities 2, 3 and 5 respectively. At 3, a = 0.084, b = 0.120 and c = 1.61. This empirical relation depends on ductility and the original buckling resistance. It does not validate a constant 30% residual force. Fig. 18 on p. 695 addresses cold-formed rectangular sections. Check the scope in §5, pp. 696-698 before applying those trends to a ribbed section.

**fell2009.pdf** · B. V. Fell, A. M. Kanvinde, G. G. Deierlein and A. T. Myers (2009). [Experimental Investigation of Inelastic Cyclic Buckling and Fracture of Steel Braces](<https://doi.org/10.1061/(ASCE)0733-9445(2009)135:1(19)>). *Journal of Structural Engineering* 135(1), 19-32.

The 18 tests covered seven HSS, eight pipes and three W sections. See Fig. 1 and Table 1, p. 20 for the 3,124 mm fixed-ended setup, pipe D/t values of 21.6 and 16.2 and member slenderness values of 63 and 102. The drift conversion in Eqs. (1)-(2) and Figs. 3-4, pp. 22-23 uses 45° kinematics. Tables 3-4, pp. 24-25 give peak compression magnitudes of 805 kN for standard P1-1 and 565 kN for tension-dominated P1-3, about 30% lower. These are the table specimen labels. Load sequence matters. Retain complete synchronized histories of brace force, axial deformation and end rotation. Distinguish first global buckling, local buckle growth, crack initiation and strength loss. Use the actual 3.0 m by 3.8 m geometry for conversion.

**ashwinkumar2018.pdf** · P. C. Ashwin Kumar and Dipti Ranjan Sahoo (2018). [Fracture ductility of hollow circular and square steel braces under cyclic loading](https://doi.org/10.1016/j.tws.2018.06.005). *Thin-Walled Structures* 130, 347-361.

Table 1, p. 348 lists six circular braces (L/r = 76-213, D/t = 11-28) and three square braces (L/r = 94-169), all 2,300 mm long. See Figs. 7-9, pp. 352-353 on local buckling and fracture. Circular C6, 88.9 × 3.2 mm with L/r = 76 and D/t = 28, reached 3.1% fracture drift (p. 360). See Fig. 15(b) for the strain definition. Fig. 17 and Table 7, p. 358 and Eq. (2), p. 359 (PDF 13) give εTOTAL = α exp[β(D/t)]. This measure sums the absolute compression and tension strain extremes with a tensile degradation endpoint below 80% of peak. The numerical study limited total strain to 5% and covered L/r = 50-200 and D/t = 10-30. The first regression bin starts at 50.

**Examiner question. Does D/t = 24 validate CHS457?** No. That ratio is within the circular study's width range, but 31.22 is below both the simulated and tested L/r ranges. The normalized value 0.413 in Tremblay uses another definition and cannot be entered into Table 7. R84 needs separate evidence for global and whole-face instability, rib restraint and weld development. A global axial spring or line element cannot establish the local buckling mode without supporting calibration.

## Can steel boundaries prove composite wall action?

**cho2004.pdf** · Soon Ho Cho, Bryce Tupper, William D. Cook and Denis Mitchell (2004). [Structural Steel Boundary Elements for Ductile Concrete Walls](<https://doi.org/10.1061/(ASCE)0733-9445(2004)130:5(762)>). *Journal of Structural Engineering* 130(5), 762-768.

Figs. 1-2, pp. 763-764 show three concrete walls subjected to load reversals with 600 kN compression. W1 had unfilled HSS chords with welded transverse bars. W2 used channel chords with welded 12.7 × 207 mm headed studs overlapping headed bars by 175 mm. W3 used RC boundaries. Concrete strengths differed at 25.8, 38.1 and 38.7 MPa. Figs. 4-5 and Table 5, p. 766 (PDF 5) give displacement ductilities of 3.78, 4.04 and 3.81 and energy dissipation of 71.0, 87.1 and 70.6 kN m respectively. Geometry and materials matter when interpreting W2's higher measured energy.

**P28 implication.** A continuous centred 28 mm plate in a 600 mm gross wall leaves 286 mm each side before details. W2 tested channel boundary transfer. It cannot qualify this embedded web, assign its stud spacing or demonstrate perfect bond. Check interface slip and force transfer through both faces, plate buckling between restraints, weld continuity, studs, concrete breakout and splitting, development at the base and around fixed openings, and the load paths at wall intersections. Coordinate the explicit coupling-beam ends and diagonal anchorage with the plate and boundary cage. Check member ends and physical clearances individually. An overlap of bounding envelopes is a coordination flag pending a bar-level check.

## What remains to be measured?

1. For each chevron, pair signed left and right leg actions at the same time and transform them into the same axes. Compare the apex resultant with adjacent beam and column cuts. Preserve both ends and avoid summing repeated segment records. Unsigned modal maxima cannot reconstruct a simultaneous signed history.
2. For M2, M4 and M6 retain the proposed FVD parameters Cd = 5,200 kN/(m/s)^0.4, exponent 0.4 and series stiffness 362,478.461 kN/m. Check device force, relative velocity, stroke, energy and end rotation together with seat and anchor actions. Steel brace buckling curves cannot qualify the damper, its pins or the selected coefficient.
3. Reconcile brace, frame, wall, plate and coupling-beam demand from the same model revision. Keep experimental observations, calculated sensitivities, code checks and observed history outcomes separate. These seven studies supply mechanism evidence only. They cannot close outstanding code, fatigue, connector or anchorage checks.

Printed page references above use the supplied PDF editions. Local filenames identify the reading copies. DOI links lead to publication records.
