# CHS457 · Transfer through the wall and into the foundation

[Method and rerun](../source/components/nbc105/chs457_transfer.py.md) · [Plate assumptions](CHS457_PLATE.md) · [Beam trial and original flags](CHS457_DETAIL.md) · [Transfer tables](../../REPORTS/STUDIES/CHS457/Transfer/)

**Keep the six original M45 gross wall flags visible. Reject release of the 2.4 m base detail on stud steel strength alone.** These checks add local comparisons to the original CHS457 M0–M6 linear results. They preserve the 28 mm centred plate, fixed openings, 32 foundation supports and the recorded building loads. An alternative concrete grade, raft or boundary connection requires its own matched analysis. No change was made to the R84 history model.

## How much shear must leave the concrete?

For each of the three Y walls at storey 13, the reader evaluates both faces in 16 signed ESM ULS cases per layout. The RC web, steel plate and shared corner actions are added once at a common cut. At M3 Y6 the bottom cut in the negative Y case has magnitudes 8,652.16, 4,444.81 and 41.61 kN respectively. Together they give 13,138.58 kN. Taking independent maxima from different cases would break this equilibrium.

The rectangular shear screen in [NBC 105:2025, Annex A §5.2, Eqs. 5.2.1 and 5.2.3–4, printed p. 77](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=99) uses 0.8 times the 6 m length and 0.62√45 MPa. On the 572 mm net concrete web this corresponds to 11,419.19 kN. A transfer lower bound is the excess above this value, assigning no separate credit to corner steel. Divide the excess by the plate action at the **same** cut to quantify the fraction of the bonded response that would be needed at fixed total force.

| Layout | Y6 required kN | Y12 required kN | Y18 required kN | Largest fraction |
|---|---:|---:|---:|---:|
| M3 | 1,719.39 | 1,712.14 | 1,718.64 | 38.68% |
| M5 | 935.97 | 770.75 | 935.58 | 22.37% |

[Walls.csv](../../REPORTS/STUDIES/CHS457/Transfer/Walls.csv) also gives the controlling face, signs and maximum fraction across all cases. The net-web comparison cannot waive the NBC redesign provision. A plate cut force is the internal shear across one section. It does not measure the load entering the plate through any one stud row. Proving the partition requires compatible force transfer, anchorage and deformation throughout the wall.

## Stud force distribution and plate buckling

[ANSI/AISC 341-22 §§H6.5 and H6.6, pp. 9.1-125–127](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) is a supplementary comparison. The two faces of the 6 m panel have 37 × 23 paired sites at 150 mm pitch. The [slip model](../source/components/nbc105/p28_connectors.py.md) imposes lateral translation on the concrete tops and reacts the steel base. Independent Q4 plane-stress layers exchange in-plane forces through springs. This forces all the applied shear through the connectors. Actual restraint and spring calibration remain unknown.

| Per-stud stiffness kN/mm | Mesh subdivisions | Peak shank shear index at largest recorded plate action | Peak slip mm | Index at full expected plate shear |
|---:|---:|---:|---:|---:|
| 25 | 1 | 0.1145 | 0.2848 | 0.9824 |
| 100 | 1 | 0.2449 | 0.1523 | 2.1018 |
| 100 | 2 | 0.2382 | 0.1482 | 2.0447 |
| 400 | 1 | 0.5248 | 0.0816 | 4.5052 |

The first load is up to 4,456.47 kN on the six flagged cuts. The second is 38,253.6 kN, an upper target of 0.6 Ry Fy t L with Ry = 1.1 and Fy = 345 MPa. H6.6d(2) uses the smaller expected component shear. The concrete contribution has yet to be established. At 100 kN/mm the peak index falls 2.7% upon refinement. Local shear alone, simultaneous tension and shank bending, nonuniform edge forces, welds and cyclic redistribution require separate evidence. The endpoint reactions are specific to this specimen.

[Buckling.csv](../../REPORTS/STUDIES/CHS457/Transfer/Buckling.csv) applies the [elastic plate eigenproblem](../source/components/nbc105/p25_h6.py.md) to 3,800 mm high simply supported strips. The RC leaves have individual flexural response at 0.5 times 33,541 MPa. The transverse spring is a fraction of one 19 mm shank's EA/160 per pair. These out-of-plane stiffnesses are independent of the slip sweep. The two basis orders are 18 and 26 in height. The shear bifurcation stress divided by 207 MPa at order 26 is shown below. Higher values mean greater elastic stability.

| Strip width | Bare | 0.1% EA/L | 1% EA/L |
|---|---:|---:|---:|
| 2 m | 1.132 | 1.723 | 3.543 |
| 4 m | 0.421 | 1.207 | 3.074 |
| 6 m | 0.329 | 1.115 | 2.986 |

At 0.1% stiffness the 6 m panel is only slightly above the expected shear ratio of 1.1. The first-mode sensitivity gives 24.94 kN transverse reaction per mm of assumed initial bow there. No actual imperfection is inferred. These regular grids extend over the pier height. The strips omit openings in adjacent bays, local missing sites, cage conflicts and combined axial compression. Neither basis resolves a 150 mm local wave reliably. A mesh of the actual welded plate, boundary restraint, both concrete leaves, cracked contact, individual connectors and actual exclusions remains necessary.

## Why the foundation comparison changes

The independent US specimen assumes 5,000 psi cylinder strength and cracked normalweight concrete. It does not convert the M45 cube strength. The 19 mm studs have 32 × 10 mm heads, effective embedment 150 mm into the concrete, installed length 160 mm and 125 mm grid in the extension. Plate depth below the base is a separate dimension. See [Anchorage.csv](../../REPORTS/STUDIES/CHS457/Transfer/Anchorage.csv) for all 63 pier bases and [Summary.csv](../../REPORTS/STUDIES/CHS457/Transfer/Summary.csv) for each layout, case family and depth.

[ACI CODE-318-25](https://www.concrete.org/topicsinconcrete/318buildingcodeportal.aspx), §§17.5.4, 17.6.2, 17.6.3, 17.7.3, 17.10.5.4 and Table 21.2.1, printed pp. 266–275, 291, 298 and 430, provides an inch-pound comparison. Use the adopted edition for a project review. Each face is screened independently. For the full rectangular group the ideal projected area is the product of the two grid extents each increased by three effective depths. The reference area is nine squared effective depths. Take the cast-in basic tension force as 24√f′c hef^1.5 in lbf using psi and inches. Apply the area ratio, ψa = 0.95 for no supplementary reinforcement and unity for the remaining factors in the concentric comparison. The shear pryout comparison uses kcp = 2 and ϕ = 0.75. Maximum head pullout separately uses 8 times net bearing area times f′c, ψa = 0.95, the conservative nonredundant ϕ = 0.65 and a 0.75 seismic reduction. Across the 6 m wall grid, the same ideal pryout index is 0.133 at the recorded shear and 1.144 at the upper target.

For base pryout, each face takes half the resultant of axial force and in-plane shear. The group check omits demand concentration from moment. The shank replay uses all six actions and transports moments to the centroid. Scaled MRSM component bounds include the signed preload once and need not coincide. Each cell below gives the maximum group ratio and number of bases above unity.

| Trial plate extension | ULS ESM | ULS MRSM bound | IS initial sensitivity |
|---|---:|---:|---:|
| 2,400 mm | 1.375 / 42 | 1.219 / 42 | 1.951 / 56 |
| 3,000 mm | 1.084 / 36 | 0.960 / 0 | 1.538 / 42 |
| 4,000 mm | 0.809 / 0 | 0.717 / 0 | 1.148 / 42 |
| 5,000 mm | 0.646 / 0 | 0.572 / 0 | 0.916 / 0 |
| 6,000 mm | 0.537 / 0 | 0.476 / 0 | 0.762 / 0 |

A deeper extension is only a sensitivity. No available raft section confirms that it fits. At 2,400 mm the largest steel interaction is 0.703. The projected group comparison explains why that alone is insufficient. Check actual free edges, perpendicular groups and compression fields, splitting, concrete shear and tension breakout, eccentricity, group interaction, fatigue, governing seismic cases and whether the anchorage falls inside a plastic hinge. ACI §§17.1 and 17.10.2 require particular review of applicability to this embedded plate and exclude plastic hinge zones from ordinary anchor design.

## Alternative reinforced load path

[ANSI/AISC 360-22 §I8.3a–e, printed pp. 16.1-116–119](https://www.aisc.org/2022spec) allows an anchor reinforcement route subject to development. As a strength-only comparison, allocate **independent** two-leg No. 4 Grade 60 sets aligned with shear and tension per head. Each direction gives 2 × 0.20 in² × 60 ksi = 24 kip nominal. Use the lesser of this and the shank nominal strength in each direction with the existing seismic reduction and LRFD factors and the I8-5 interaction. At 2,400 mm this gives peak indices 0.505 ULS ESM, 0.487 ULS MRSM bound and 0.946 IS initial. This is an area demand study. Neither bar layout nor concrete pryout resistance follows from it.

Resolve actual leg projections along both reversed shear directions. ACI §§17.5.2.1.1–5, printed pp. 263–264, require development across the relevant failure surfaces or the permitted contact detail for shear. A short return in the 126 mm remaining beyond a wall head cannot be credited from strength alone. A stacked group may share breakout surfaces. Verify the reinforcement, cover, bends and clear paths around the perpendicular plates and main bars with the actual raft plans. The IFC overlay retains the original 2,400 mm coordination envelope. Do not release it as a construction detail.
