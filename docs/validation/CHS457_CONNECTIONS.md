# CHS457 and R84 connection force paths

[Source and replay](../source/components/nbc105/chs457_connections.py.md) · [Tests](../source/tests/test_chs457_connections.py.md) · [R84 force audit](P28_MOVE.md) · [Plate and anchorage](../source/components/nbc105/p28_collector_trial.py.md)

**Research status — OPEN.** CHS 457.2 × 19.05 is worth testing as a rib-free brace. Its outer diameter leaves 11.4 mm per side inside a nominal 480 mm beam width. The R84 section extends 19 mm past each side. Neither clearance includes a weld, cap, bend, concrete cover or erection tolerance. The round tube simplifies the steel path but reduces the working end-force target by only 0.73%. The small RC seat and a single fillet weld both fail the illustrative checks.

## What the saved forces establish

The reference is Common480_SHS350x16_R84x15_P28, 26 December 2026, review 131729_614288. The reader verifies hashes before opening the 296 brace cuts at each end. The numbers below are maximum absolute axial actions in kN by layout and case family. Different extrema can govern in different legs. M0 and M2 have no active steel braces. ESM ULS remains a comparison and MRSM is the design route for the tall building. The gravity column is the **ULS combination** in the cut table, distinct from the unfactored D + L benchmark and seismic weight.

| Layout | Steel legs | Gravity ULS | ESM ULS | MRSM ULS | ESM SLS | MRSM SLS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 | 20 | 856 | 7,024 | 5,592 | 4,069 | 3,667 |
| M3 | 56 | 885 | 5,988 | 4,863 | 3,477 | 3,085 |
| M4 | 36 | 922 | 6,269 | 4,993 | 3,545 | 2,896 |
| M5 | 112 | 769 | 5,744 | 4,699 | 3,398 | 2,977 |
| M6 | 72 | 813 | 5,998 | 4,783 | 3,476 | 2,838 |

For M1 ULS ESM, braces 1232 and 1235 agree within 0.000001 kN. Compare CHS in the separate Summary.csv rows only after its full matching action file is present. The CHS file is checked against layout, brace identity, solver tag, nonnegative magnitude and coverage. Its producer must establish model and recorder provenance. No R84 demand is transferred to CHS. The initial P–Δ envelope is kept as its own family. Connection calculations do not redefine the building solver.

## Steel path and capacity hierarchy

The assumed force path runs from the tube into a fully developed end transition and stiff diaphragm, through two independent double-shear fork assemblies, to an embedded collector and a developed RC strut-and-tie region. Centre the leg axis at the work point and develop the collector into the beam and column core. The two forks distribute the axial force across the member width. A single pin axis cannot accommodate every buckling direction. Verify in-plane and out-of-plane rotation, gusset freedom, member shortening, edge distance, side sway and joint deformation together.

| Screen | CHS457 | SHS 350 × 350 × 16 with four 84 × 15 ribs |
| --- | ---: | ---: |
| Ideal gross area, mm² | 26,222 | 26,416 |
| KL/r with K = 1 and 4.8415 m work-point length | 31.22 | 34.56 |
| Gross connection target, kN | 12,439 | 12,531 |
| Nominally matched 1.25 Fy gross tension scenario, kN | 11,308 | 11,392 |
| One 12 mm perimeter fillet in shear, kN | 2,687 | 2,619 |
| Dual-fork index, 50/50 | 0.794 | 0.800 |
| Dual-fork index, 60/40 | 0.953 | 0.960 |
| Loss of one path | **1.589** | **1.600** |

The [Government of Nepal, DUDBC, NBC 105:2025, Seismic Design of Buildings in Nepal](https://dudbc.gov.np/pages/building-code/), Annex B §§2.1–2.3, 3.1, 6.1–6.2, printed pp. 86–87 and 93–94, Eqs. 2.1, 3.1, 6.1.2, 6.2.1–2, is a **conditional steel-bracing comparison** here. Its application to a mixed RC core, steel outriggers and dampers must be established separately. Sections.csv reproduces the previous project target 1.1 × 1.25 × 345 Ag / 1,000 in kN. This substitutes gross nominal yield for the design plastic resistance in the connection comparison. The separate yield column divides nominal yield by 1.10. The inverted-V slenderness bound at E = 200 GPa and Fy = 345 MPa is 144.46. This full-length comparison is separate from the saved 3.5674 m effective-length R84 strength check. Retain the adjacent-member combinations G + 2.75E separately. The project assumes 345 MPa steel pending equivalent-grade verification including elongation, toughness, Fu/Fy, section compactness, certified wall thickness and plate thickness limits.

The [American Institute of Steel Construction, ANSI/AISC 341-22, Seismic Provisions for Structural Steel Buildings](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=128), Table A3.2, p. 9.1-6, §§F2.3 and F2.6c, pp. 9.1-69–70 and 74–76, provides a separate SCBF comparison. A trial expected yield multiplier of 1.25 is consistent with the listed A1085 Grade A row. It cannot be assigned automatically to another product or built-up section. Use the lesser of expected tensile yield and Fne Ag / 0.877 for the compression scenario, with Fne evaluated at expected yield stress by AISC 360 §E3. A paired expected-tension and 30% residual-compression case produces an apex vertical transfer of 6,213 kN for CHS. Zero residual compression raises it to 8,876 kN. These are action patterns to check, distinct from measured post-buckling performance.

A single perimeter fillet gives an optimistic shear estimate at 0.75 × 0.60 × 490 MPa over the effective throat without length or directional enhancement. The calculated equivalent leg sizes above 55 mm are evidence against this detail. Do not specify such welds on thin HSS. For the SHS, each rib carries about 598 kN on gross-area apportionment. A pair of 10 mm fillets would require about 192 mm of effective length. The 220 mm test length gives 0.871 in weld metal alone. Verify the actual rib-end transition, local tube tearing, whole-face buckling, fatigue and simultaneous shear. A matching complete-joint-penetration butt splice may be investigated under NBC §3.1(b). A tube cap T-joint and its load distribution require separate qualification. No bolt and weld sharing is assumed.

## Pin trial and receiver checks

The [American Institute of Steel Construction, ANSI/AISC 360-22, Specification for Structural Steel Buildings](https://www.aisc.org/2022spec), §§D2(a), D5.1–2, E3, Table J2.5 and §J7, printed pp. 16.1-35–36, 131–132 and 148 for the pin and weld checks, supplies the LRFD limits. The central eye and two cheeks are checked separately in gross yielding, tensile rupture, shear rupture and projected bearing under Eqs. D5-1, D5-2 and J7-1, at assumed Fy/Fu = 345/450 MPa. All holes are centred, bored 1 mm larger than the pin. The model uses full, square-ended rectangular plates.

| Per fork, mm | Pin | Eye | Each cheek | Width in lug plane | Clear end beyond hole | Side gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Brace, two forks | 250 | 90 | 50 | 520 | 180 | 6 |
| FVD, one fork | 180 | 80 | 40 | 350 | 125 | 5 |

The two brace stacks plus a 20 mm space occupy 424 mm across the work point. Width alone cannot establish fit. The pin diagnostic treats the pin as a simply supported round beam, with a concentrated centre load, cheek-centroid supports, and peak transverse shear 4/3 times the mean on each shear plane. It combines maximum bending and shear in a conservative elastic von Mises index against 0.9 Fy. Those maxima occur at different points. The index does not cover pin contact pressure distribution, thread or groove loss, fatigue, compression buckling of the eye, fork prying, cap distortion, pin tolerances or cyclic rotation. The measured load split must stay within the assumed envelope. Loss of one fork fails the trial.

## RC transfer cannot be skipped

For a 3 m run and 3.8 m rise, the CHS end target gives 7,708 kN horizontal and 9,763 kN vertical per leg. A 100 mm perpendicular eccentricity adds 1,244 kN·m. At a hypothetical 480 × 600 mm seat the gross vertical pressure is 33.9 MPa, with 26.8 MPa horizontal transfer intensity. Bearing alone does not carry horizontal shear or reversed tension. A simplified bearing stress of 0.65 × 0.85 × 0.75 f′c needs about 1.96 m of effective length at 25 MPa or 1.40 m at 35 MPa, both at 480 mm width. A vertical direct tie alone would need 22,444 mm² at 0.87 × 500 MPa. This idealized tie is not an anchor design. Reversal, anchorage to the column core, splitting, shear-friction reinforcement, collector continuity, development, transverse confinement and 3D congestion remain governing questions.

The [American Concrete Institute, ACI CODE-318-25, Building Code for Structural Concrete](https://www.concrete.org/store/productdetail.aspx?ItemID=318U25), Chapters 17 and 23, Tables 21.2.1 and 22.8.3.2, pp. 431 and 470 for the factors, and AISC 341 §D2.7, pp. 9.1-34–35, inform this **sensitivity**. No bearing enhancement or bond strength is credited. The supplementary 0.75 factor tests the composite seismic reduction in §D2.7(b). Its applicability to each connection must be decided with the selected system. The two cylinder strengths are hypothetical. Neither is an automatic conversion of M45.

## FVD ends

M2 and M4 each have 20 proposed legs at storey 13. M6 has 20 each at 13 and 25. Each active level contains eight X and twelve Y legs. The saved reduced eight-pair XY/YX study uses Cd = 5,200 kN(s/m)^0.4, α = 0.4 and K = 362,478.461 kN/m. M2 controls at 2,937.78 kN and 51.27 mm. This leaves 62.22 kN against the proposed 3,000 kN rating. The 125 mm travel assumption and 10 mm spare allowance still require manufacturer confirmation. The same sizing grid is stored with both R84 and R90. It supplies no new dynamic evidence for CHS or another outrigger position.

Use a manufacturer-qualified clevis, articulating bearing and pin with clearance for axial travel and angular demand at both ends. Transfer horizontal action through the collector and vertical action through the local beam or column connection. At 3,000 kN the single fork gives 0.702 in the pin diagnostic. At a separate 3,600 kN sensitivity it gives 0.843. The latter is 120% of the rating for scale only. It cannot replace the force-controlled design action in [ASCE/SEI 7-22, Minimum Design Loads and Associated Criteria for Buildings and Other Structures](https://doi.org/10.1061/9780784415788), §§18.2.1.2, 18.2.4.4–6 and 18.4.2–3, printed pp. 206–208. That check requires actual MCER response, including the 20% increase on the associated average seismic forces for force-controlled components. Check gravity combinations, redundancy, property bounds and device qualification separately. Neither the archive nor the static transfer fixture verifies stroke, speed, heating, stroke stops or cyclic endurance.

## Wall plate and corner angles

The 28 mm web lies at mid-depth in a 600 mm RC wall. Keep all existing openings and coupling beams clear. Trace the signed web forces into developed perimeter welds, horizontal and vertical boundary elements, collectors and the foundation. Verify out-of-plane restraint, group breakout, prying and local bow under [ANSI/AISC 341-22 §§H6.5–6 and Commentary Fig. C-H6.2](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=181), printed pp. 9.1-126–127 for the provisions. The earlier K220 connection study found 46.8 kN per key with a prescribed four-edge path and 921.4 kN in a separate free-edge transfer test against a 149.2 kN bearing proxy. That [comparison](../source/components/nbc105/p28_collector_trial.py.md) does not establish strength of a new building configuration.

Four trial L150 × 150 × 15 corner angles supply 17,100 mm² of ideal longitudinal steel before root fillets. Continuous 28 mm webs provide 56,000, 112,000 and 168,000 mm² in 2, 4 and 6 m piers respectively. Gross area is shown only for quantity comparison. A corner cage could carry boundary axial and flexural forces through properly tied and anchored ends. Its transverse tie plates, connector slip, unbraced angle length, local buckling, bending about unsymmetrical axes and boundary anchorage need explicit analysis. The calculation assigns **zero replacement web credit**. No matched corner-angle solver result was available.

Wall_actions.csv retains both signed extrema at top and bottom and the distinct vertical zones before taking the peak for each width. It screens |V| divided by 0.8L times either 600 mm gross or 572 mm concrete thickness. The same recorded in-plane component is used under both assumptions. For the R84 ULS envelope, M3 storey 13 controls ESM at 2.994/3.140 MPa and MRSM at 2.473/2.594 MPa. The reference 0.62√45 = 4.159 MPa is from NBC 105:2025 Annex A §5.2, printed pp. 76–77. Neither proxy separates steel and concrete shear or settles confinement, short-pier geometry, local opening action or nonlinear acceptance. Keep IS 16700 shear separate.

## Supporting literature and reproducibility

D. E. Lehman, C. W. Roeder, D. Herman, S. Johnson and B. Kotulka (2008), [Improved Seismic Performance of Gusset Plate Connections](https://doi.org/10.1061/%28ASCE%290733-9445%282008%29134%3A6%28890%29), Journal of Structural Engineering 134(6), pp. 890–901. This work motivates checking the connection and brace failure hierarchy together. It does not qualify the proposed RC-embedded forks.

The [OpenSeesPy truss documentation](https://openseespydoc.readthedocs.io/en/latest/src/trussEle.html) describes the element and axial response query. Sixteen independent, linear, two-dimensional static equilibrium fixtures recover the assigned axial actions and support reactions. For the FVD cases, K is used only to give a force-transfer surrogate positive stiffness. No viscous response or design deformation is inferred. OpenSeesPy 3.8.0 reproduced all forces within 4 × 10⁻¹² kN. This verifies component resolution, sign convention and load balance. No connection stiffness, pin loss, steel angle, hardware mass or revised reinforcement enters the tower solver.
