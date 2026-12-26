# CHS406.4 × 20 end connections | Common550 P36, 26 December 2026, 23:53:03

**Hold for transfer design.** The 296 brace axial checks reproduce the archive. The current beam studs alone do not establish a load path into the RC frame. A reinforced slotted end and two alternative steel transfer sections below are preliminary calculations. No steel, added weight, modified stiffness, restraint or reactions from those trials are in the saved building. This is not a construction detail.

## Demand and connectivity

[Sources](Sources.csv) identifies 343 source sheets by hash. brace_audit.py (local package) runs with standard Python, reads sibling Common550_CHS406x20_P36 only, and regenerates these CSVs. It requires the model and configuration hashes, BESIDE_PLATE concrete, TBI coupling beams, active steel objects and both end stations. It uses the latest receipts per case up to the design timestamp in Nepal. The largest differences in compression or tension compared to the saved design are below 0.000001 kN. Each layout has ULS gravity, 24 ESM and 24 MRSM cases including SLS. M0 and M2 have no active steel braces. Damper connections, IS shear and histories are outside this check.

| Layout | CHS legs | Apexes | Lower column / wall nodes | Saved peak CHS use | Apex ESM / MRSM kN | Column ESM / MRSM kN |
|---|---:|---:|---:|---:|---:|---:|
| M0 | 0 | 0 | 0 / 0 | N/A | — | — |
| M1 | 20 | 10 | 10 / 6 | 0.887 | 7,663 / 7,871 | 6,397 / 5,072 |
| M2 | 0 | 0 | 0 / 0 | N/A | — | — |
| M3 | 56 | 28 | 18 / 6 | 0.763 | 6,592 / 6,961 | 5,586 / 5,386 |
| M4 | 36 | 18 | 18 / 0 | 0.791 | 6,842 / 6,433 | 5,395 / 5,107 |
| M5 | 112 | 56 | 36 / 12 | 0.737 | 6,341 / 6,739 | 5,413 / 5,088 |
| M6 | 72 | 36 | 36 / 0 | 0.761 | 6,574 / 6,239 | 5,138 / 4,892 |

Table entries are ULS **brace-only** resultant maxima at individual joints. The force on the joint is +P u at the foot, −P u at the apex, with tension positive and u pointing up the leg. Sum all attached legs. Signed static cases preserve concurrence. MRSM enumerates independent positive/negative axial bounds within each matched gravity, direction and eccentricity pair. These can overstate net vertical imbalance considerably. Recover signed modal joint sums before CQC for a tighter result. Never add unrelated H and V peaks. ESM is comparison only. [JointSummary](JointSummary.csv) and [Joints](Joints.csv) separate gravity, ULS, SLS, method, nodes, signed components and controlling cases.

- M1 beam 287 at node 3938, (6, 3, 49.4) m. ESM Y negative gives −6,396.63 and +5,957.91 kN on 1232 and 1233. Resulting Fy = 7,655.42 kN and Fz = +344.34 kN. MRSM's extreme same-sign corner gives Fy = 72.32 kN, Fz = +7,870.40 kN. The latter is a bound, not an observed concurrent force. The half-metre moment in the CSV is an assumed top-workpoint offset.
- [BraceLegs](BraceLegs.csv) retains both the 4.841 m workpoint length and 3.567 m design length. Restraint at the shorter length requires evidence. [ApexCages](ApexCages.csv) lists 550 × 1,000 beam zones and receiving nodes. Separate adjacency sensitivity full_rule_use exceeds 1 at 54 of 148 middle zones, maximum 1.410 at beam 287. Avoid merging this with basic brace utilization.
- Lower column nodes include 10 single, 78 double and 30 triple leg connections. **Lower wall nodes are a different interface.** M1 node 1234 has 7,975 kN signed ESM and 6,516 kN MRSM bound. A slot in the steel tube does not slot or develop the P36 wall. Detail a two-direction collector or boundary assembly, local web yielding, welds, concrete transfer and anchorage separately. Of 148 apex bays, 40 have one upper wall support and 108 have two column supports.

## Steel end trial

[Steel](Steel.csv) assumes certified Fy 345 MPa, Fu 450 MPa, matching or stronger reinforcement and 490 MPa weld metal. Ag = 24,278 mm². Apply the project Annex B sensitivity T = 1.1 × 1.25 × 345 Ag = 11,517 kN per leg. Independently use C ≤ 1.25 × 345 Ag = 10,470 kN as the expected compression ceiling. Verify material-specific factors. These are resistance and capacity-design targets, separate from analysis forces.

1. Trial single 40 mm gusset, 42 mm diametric slot, four effective 750 mm CJP seams. Shear-lag effective area is 22,105 mm² bare and 26,174 mm² with two fitted 130 × 16 mm longitudinal saddle strips. The reinforced check assumes both strips develop outside each slot termination without reducing the effective throat. At each side of the reduced section, two effective 260 mm fillet lines per strip require 897 kN. A 10 mm leg gives 811 kN, a 12 mm leg 973 kN. Recheck the actual expected strength of the saddle plate.
2. Tube adjacent shear screen 12,150 kN. A 1,000 mm **available** Whitmore width gives 12,420 kN tensile yielding and 11,568 kN compression using E = 200 GPa, K = 1.2 and 300 mm free length. The assumed block path gives 14,801 kN. Confirm actual width, net paths, edge weld development, out-of-plane buckling length, cyclic rotation clearance and local fracture. A 1,000 mm width cannot simply be assumed at a shared node. Gusset rotation and slot-end strain require a qualified detail.

## Why the stud-only trial remains open

[GridComparison](GridComparison.csv) compares the earlier 310 studs against a centred 4,250 × 660 × 40 mm plate with 28 columns on 150 mm pitch and six rows at ±40, ±116 and ±228 mm on **each** face. Use 19 × 160 mm studs, 32 mm heads, 150 mm effective embedment and Fu 450 MPa. The 550 mm beam gives 255 mm each side. With a 500 mm arm, elastic in-plane group action and a 62.2 kN steel shear ceiling, the shifted group peaks at 0.475 ESM and 0.379 MRSM. [ApexTargets](ApexTargets.csv) gives 0.851 at T versus C.

A separate cracked 5,000 psi **reference** concrete screen assumes two independent faces and zero group eccentricity. This is a sensitivity, with no direct M45 cube-to-cylinder substitution. Projected areas are clipped to the beam or leaf. Reference pryout reaches 6,216 kN, exceeded at 28 ESM and 30 MRSM apexes. Vertical edge resistance reaches only 854 kN, exceeded by 142 MRSM bounds. The T-only target gives 9,039 kN vertical. The best projected head clearance to a periodic 12 mm inner hoop leg is 15.5 mm at 75 mm spacing and 3 mm at 100 mm spacing. Neither number proves three-dimensional fit. A 40 × 660 straight plate also provides only 8,197 kN in axial yielding versus 13,624 kN horizontal for T versus C. More studs alone do not resolve this.

## Through-node alternative for sensitivity testing

A different load path routes the gusset into a symmetric steel fork and a pair of steel box girders beside the beam, continuing into aligned column or wall steel diaphragms. At lower column feet, orthogonal gussets feed **one common steel cassette**. Provide continuous steel paths for force reversal, with the diaphragm, collector and RC sharing checked in a revised analysis. The following indices use maximum elastic normal stress plus average web shear in √(σ² + 3τ²)/(0.9 Fy). They check section scale only. No AISC interaction, connection or composite approval follows from this index.

- **Apex trial** uses two 225 × 1,350 welded boxes, 35 mm webs, 65 mm flanges, equal sharing and 6 m simple span. Tops at 140 mm below workpoint give an 815 mm arm. The peak moment is |V|L/4 + |H|e/2 + 1.5 WL/8 with W = 105.94 kN combined box self-weight. Include full H for axial stress. Peak indices are 0.291 ESM and 0.589 MRSM. For T versus C, T versus 0.3C and T alone the indices are 0.528, 0.798 and 0.914. The last gives 5,569 kN peak vertical support reaction. These are selected scenarios, not an envelope of all possible overstrength signs. The 1,000 mm total width before gaps and 490 mm projection below the RC beam may foul diagonals, crossing beams and headroom. Account for additional fork plate and diaphragm weight.
- **Lower column trial** uses 850 mm external square welded box with 60 mm walls, paired 40 mm internal webs each way at ±130 mm. [ColumnBounds](ColumnBounds.csv) checks independent tension T or compression −C on every attached leg. M3 node 1204, legs 857/858/1243, reaches 13,624/−7,136/+9,861 kN in X/Y/Z. With the 500 mm eccentricity the plain box index is 1.319 and the cross-web trial gives 0.926. Only 125 mm nominal perimeter remains in a 1,100 column before steel and cover. Each metre of the trial cassette contains 0.300 m³ of steel. Check bar continuity, transverse confinement, access, weld toughness at actual thickness, openings and concrete placement.

**Decision.** Keep both alternatives outside the analysis pending dimensional and connection design. The upper receiving node also needs the reactions from every adjacent girder, diaphragm, gravity and column forces together. Check local buckling, HSS and box walls, fork crossheads, diaphragms, joints, welds, shear and bearing transfer, tension development, and support confinement in the assembled geometry. The archived model has no explicit connection compliance. Recompute mass, stiffness, forces, P–Delta and histories before adopting any transfer detail.

## References

- [NBC 105:2025, Annex B §§3.1 and 6.1.4–6.2, pp. 87 and 94](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=110). Steel sensitivities remain separate for this hybrid study.
- [ANSI/AISC 341-22](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=127), Table A3.2, §§D2.8, F2.3, F2.5b(c) and F2.6c. [ANSI/AISC 360-22](https://www.aisc.org/2022spec), Table D3.1 case 5, §§E3, I8.3, J2 and J4. The SCBF provisions provide comparison checks only.
- ACI CODE-318-25, §§17.6.2, 17.7.2 and 17.7.3, supplied ACI-318-25-2.pdf. The reference assumes no developed supplemental anchor reinforcement. Actual concrete strength, edge geometry, reinforcement and combined eccentric forces remain to be verified.
- [Martinez-Saucedo et al. (2008), circular hollow section brace connections under cyclic loading](https://doi.org/10.1061/(ASCE)0733-9445(2008)134:7(1252)) and [Lehman et al. (2008), seismic performance of gusset connections](https://doi.org/10.1061/(ASCE)0733-9445(2008)134:6(890)). Neither validates the proposed dimensions.
