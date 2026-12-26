# CHS457 · P28 connector and anchorage trials

[Reproduce the six CSV files](../source/components/nbc105/chs457_plate.py.md) · [Tests](../source/tests/test_chs457_plate.py.md) · [Wall evidence](../../VIVA/14A_WALL_EVIDENCE.md) · [Prior layout with cage exclusions](../source/components/nbc105/p28_connectors.py.md)

**Keep the detail open.** The most useful next test is a 2,400 mm embedded extension of the 28 mm plate with paired 19 × 160 mm studs at 125 mm centres. It stays below the conditional steel interaction ceiling for all 63 pier bases. The same extension at 150 mm spacing exceeds it at 28 bases in the initial stability case. These dimensions describe a hypothetical specimen. The study has no verified raft depth, reinforcement fit, concrete group resistance or cyclic connector properties.

## Evidence and sign convention

The seven archived CHS 457.2 × 19.05 layouts retain one centred plate per 600 mm wall pier and no plate in the coupling beam. Each layout has 225 piers across 25 storeys and 375 cut rows with two faces. The plate carries part of the action at a shared node. Adding its force to the total foundation reaction would count it twice. This review uses the **plate component** at each of nine first-storey bottom cuts. The foundation still has 32 physical support nodes. No support, opening, load, weight, brace, damper, plate, embedded steel or nonlinear model was changed.

Take P positive in tension and M positive in compression at the increasing wall coordinate. An elastic linear projection gives the greatest vertical edge intensity P/L + 6|M|/L² with consistent units. It ignores holes, local discontinuities and out-of-plane stress. Project signed actions before taking absolute values. For MRSM use the signed preload once and the scaled component magnitudes recovered after mode-by-mode integration. For each linear transformation A, the component bound is |A preload| + |A| spectrum. A bound can combine incompatible extremes. It does not reconstruct a signed earthquake instant.

The maximum plate-only shear divided by 0.90 × 0.6 Fy Asp was 0.1424 in ESM ULS and 0.1184 in the MRSM ULS bound, both at M3, Y12, elevation 45.6–49.4 m. The separate initial P–Δ maximum was 0.2142. The unfactored D + L maximum was 0.0191. These ratios assume a stiffened plate, omit other failure mechanisms and give no NBC, Annex B, IS wall shear or NLTHA approval.

## Base anchorage

The proposed plate continues into the foundation without a splice. Opposite stud pairs form a regular centred grid with at least 240 mm setback. Represent the extension as rigid with identical linear springs. Both heads share the in-plane resultant equally. A single head takes each station’s normal tension. No adhesion, bearing or friction assists the calculation.

**Y12 crossing.** The 4 m middle extensions of X6 and X12 meet the perpendicular Y12 web at their midpoint. Use the largest even column count fitting the setback on these two extensions. At 125 mm pitch this changes 29 columns to 28, centred at offsets from ±62.5 through ±1687.5 mm. The closest nominal head clearance is 62.5 − 16 − 14 = 32.5 mm before welds and tolerances. At 150 mm pitch 24 columns already fit about the gap. The counts enter the group centroid and second moments before projecting forces. Wall connector trials above the foundation remain separate.

For 2400 / 125, one face contains four grids of 13 × 16, two of 28 × 16 and three of 45 × 16. Both faces total 7,776 studs per layout. The largest interaction in either adjusted middle extension across all layouts is 0.4214. The outer 2 m pier still controls. Detail the intersecting webs, concrete placement, edge welds, foundation bars and tolerances independently. This local head clearance does not certify the full installation.

For a station at horizontal coordinate x and depth coordinate z (negative below the wall), let z₀ be the centroid elevation and u = z − z₀. Use N stations, Sx = Σx², Sz = Σu², J = Sx + Sz. Use kN and mm, η = +1 for X and −1 for Y, V and W for in-plane and transverse shear, T for torsion, M and B for in-plane and transverse bending. The following pair forces recover the original six cut components.

- In-plane horizontal force equals V/N − u(M + z₀V)/J.
- Vertical force equals −P/N + x(M + z₀V)/J.
- Normal force equals W/N + ηTx/Sx + u(−ηB − z₀W)/Sz.

Check the four extreme points because the interaction is convex in these affine station forces. Unit tests independently sum all station forces and their moments. The analysis assumes no transfer through individual stud bending. It excludes concrete cracking, shank redistribution, local web bending and prying.

| Extension / pitch, mm | Maximum ESM ULS | Maximum MRSM ULS bound | Maximum IS initial | IS initial bases above 1 of 63 |
|---|---:|---:|---:|---:|
| 1500 / 150 | 2.389 | 2.307 | 4.476 | 63 |
| 2400 / 150 | 0.702 | 0.676 | 1.314 | 28 |
| 2400 / 125 | 0.375 | 0.362 | 0.703 | 0 |
| 3000 / 150 | 0.396 | 0.381 | 0.740 | 0 |
| 3000 / 125 | 0.208 | 0.200 | 0.390 | 0 |

For the 2400 / 125 trial the maximum lies at M5, X6, x = 6–8 m, initial negative X with negative eccentricity. The governing station has 50.32 kN shank shear and 0.733 kN normal pull. SLS ESM and MRSM bound maxima are 0.210 and 0.207. The initial sensitivity remains separate from design combinations. The 3000 / 150 arrangement is a useful alternative to isolate density and embedment. No raft geometry was supplied for either.

## Wall connectors and reinforcement

[ANSI/AISC 341-22 §§D2.7–8](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=88), printed pp. 9.1-34–35, limits seismic studs to 19 mm and applies a 25% strength reduction. [ANSI/AISC 360-22 §I8.3](https://www.aisc.org/2022spec), pp. 16.1-116–119, Eqs. I8-3 to I8-5, gives conditional steel limits. With unverified Fu = 450 MPa, the separate shear and tension ceilings are 62.20 and 71.77 kN after the seismic reduction and LRFD factors 0.65 and 0.75. The table reports (V/62.20)^(5/3) + (Tension/71.77)^(5/3), calculated without rounding. Any value above unity rejects the assumed shank load path. A smaller value leaves the actual strength unresolved.

All proposed studs are 160 mm to the top of a 32 mm head, leaving 126 mm beyond the head in the wall leaf. The trials satisfy the nominal 8d length, 1.6d head diameter and 4d–32d pitch limits. Dense layouts violate the 3h spacing condition for using isolated tensile strength directly. Verify free edges, cracking, pry-out, group breakout and the controlling concrete interaction under ACI Chapter 17 or develop anchor reinforcement on both sides of each failure surface under the permitted AISC route. Steel ceilings alone cannot qualify these groups.

[ANSI/AISC 341-22 §§H6.3–6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=179), pp. 9.1-125–127, separates three actions. For assumed Fy = 345 MPa and Ry = 1.1, the perimeter must develop nominal steel shear of 5.796 kN/mm along all edges. Boundary design includes expected steel shear of 6.3756 kN/mm plus the active RC contribution. Collective anchor transfer uses the smaller expected component shear. The full expected steel shear is an upper target until the expected concrete contribution is established. A shortfall against that upper target alone cannot prove a code failure.

On a 2 m × 2.3 m clear pier, centred 480, 220, 175 and 150 mm grids gave equal-share shear indices 6.406, 1.627, 1.035 and 0.717. The 150 mm grid has 286 studs on both faces combined and a conditional remaining tension capacity of 43.0 kN per head. For 4 m and 6 m piers at 150 mm, shear indices were 0.657 and 0.361. These ideal grids reserve 240 mm at each edge. They omit actual cage exclusions and any interrupted lines across the upper 1.5 m beside openings. Recheck local and overall buckling, weld development, plate continuity around fixed openings and actual spacing after placing cages. No earlier buckling ratio transfers automatically.

[ACI CODE-318-25](https://www.concrete.org/topicsinconcrete/318buildingcodeportal.aspx), inch-pound §§18.8.5.1–4 and 25.4.2, printed pp. 342–343 and 514–516, supplies a **separate geometric sensitivity**. Grade 60 bare No. 5 and No. 8 bars in 5000 psi normalweight concrete at the best permitted confinement term 2.5 require approximately 518 and 829 mm straight development in the confined joint comparison, rising to 674 and 1078 mm for top bars. Hook projections under §18.8.5.1 alone are 207 and 332 mm. Even these exceed the 126 mm beyond a wall head. Reject a short straight return confined to that space. Investigate developed longitudinal hairpins or ties crossing the breakout surface with measured bend, cover and clearance checks. These US examples do not validate the actual Fe500 schedule. Confirm the adopted ACI edition and refer back to §D2.7(e).

## Why local tension remains open

- Yi Qi, Qiang Gu, Guo-hua Sun, Bao-cheng Zhao and Hua-fei Wang (2019), [Tensile Force and Bending Moment Demands on Headed Stud for the Design of Composite Steel Plate Shear Wall](https://doi.org/10.18057/IJASC.2019.15.4.5), *Advanced Steel Construction* 15(4), 338–348. In `Vol15No4_5.pdf` pp. 339–347, the 27 monotonic numerical cases used 10–20 mm steel and 100–200 mm **combined** concrete. Eq. (5) conflicts with Eq. (7). For N4-B, Eqs. (1) and (5) give 94.13 kN while Eq. (7) gives 52.53 kN, agreeing with Table 2’s 52.5 kN. N6-B Eq. (11) gives 164.02 kN·mm against Table 3’s 164.4. Preserve both discrepancies. P28 has 28 mm steel, 572 mm combined concrete, and Eq. (3) gives δ below 1.11 for all twelve grids. No extrapolated tension or moment is used. Check both at the central and boundary regions of a measured buckling half-wave.
- Huafei Wang et al. (2026), [Experimental Study on the Cyclic Behavior of Composite Plate Shear Walls–Concrete Encased](https://doi.org/10.3390/buildings16030657), *Buildings* 16, 657. The GUID-named PDF duplicates the prior article without the cover. See Fig. 1 and Fig. 11, Tables 4–5, article pp. 4, 13–15. Connection failure limited two tests. Local buckling between studs still occurred.
- Xiaodong Ji et al. (2023), [Cyclic In-Plane Shear Behavior of Composite Plate Shear Walls-Concrete Encased](https://doi.org/10.1061/JSENDH.STENG-11803), *Journal of Structural Engineering* 149(11), manuscript pp. 14–17 and Figs. 11, 16–17. Shared translations enable force partition. They cannot establish mechanical connector slip resistance. [Comparison with foundation and joint tests](../../VIVA/14A_WALL_EVIDENCE.md).

Before adoption, verify actual welded edge and boundary details, steel certification, concrete transfer and development, cyclic loading with opening and separation, and the footing load path. Include any extra mass and flexibility in a separate matched rerun. No detail in this review is released for construction.
