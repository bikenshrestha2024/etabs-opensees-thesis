# Vertical wall steel from NET60 pier cuts

[Five-storey bands](../../REPORTS/STUDIES/CHS457/Recheck/Vertical_Bands.csv) · [225 locations](../../REPORTS/STUDIES/CHS457/Recheck/Vertical_Schedule.csv) · [Checks by layout and action](../../REPORTS/STUDIES/CHS457/Recheck/Vertical_Checks.csv) · [Summary](../../REPORTS/STUDIES/CHS457/Recheck/Vertical_Summary.csv) · [Parent trials](CHS457_RECHECK.md)

**Research schedule for the M60 wall trial only.** The selection uses the recorded forces in each plate, concrete wall and corner link at the same section. It gives no resistance credit to the plate. The FE model still imposes perfect bond and therefore determines the demand distribution. Loss of composite action requires its own analysis. These bars are proposals. The stiffness, mass, openings and analysis inputs are unchanged.

## Common vertical schedule

Dimensions are in mm. The web entry gives diameter and vertical-bar spacing along the wall **for each face**, between the two end zones. Each end count is for one boundary zone, divided equally over four longitudinal rows. Each concrete leaf has two rows of its own and separate confining links. Count the edge bars once. Provide opening-edge steel separately. The hoop pitch is measured vertically.

| Pier length | Storeys | Web per face | Longitudinal bars at each end | Confining links |
|---:|:---|:---|:---|:---|
| 2,000 | 1–5 | Ø32 at 150 | 24Ø25 | Ø16 at 60 |
| 2,000 | 6–10 | Ø16 at 120 | 28Ø16 | Ø16 at 60 |
| 2,000 | 11–25 | Ø20 at 200 | 20Ø16 | Ø16 at 60 |
| 4,000 | 1–5 | Ø20 at 100 | 60Ø20 | Ø16 at 70 |
| 4,000 | 6–10 | Ø12 at 100 | 32Ø20 | Ø16 at 70 |
| 4,000 | 11–25 | Ø12 at 150 | 32Ø16 | Ø16 at 70 |
| 6,000 | 1–5 | Ø20 at 150 | 76Ø20 | Ø12 at 50 |
| 6,000 | 6–15 | Ø16 at 100 | 48Ø20 | Ø12 at 50 |
| 6,000 | 16–25 | Ø16 at 150 | 36Ø16 | Ø12 at 50 |

The same schedule envelopes all M0–M6 cases. The selection considers discrete bar arrangements grouped by pier length and five-storey band. It prefers a boundary ratio within 4%, then the least total longitudinal area from the feasible menu. It reserves a 0.98 ceiling on the computed strength indices for this trial, an engineering choice outside the code. Web and end steel areas increase or stay constant toward the base. Transitions still require bar alignment and development checks. The smallest web fraction is 0.2513% on the 600 mm gross thickness.

## Forces and calculation

- Use the two faces of every cut, including the portions above the openings. Recover compression as the negative of the saved axial component. Signed static combinations retain coincident forces. For MRSM, sum the layers within each signed mode before CQC, then apply both axial bounds about the signed preload. Pair each axial extreme with the magnitude bounds of the two moments and shear from the same spectrum, cut and face. These bound combinations are not simultaneous observations. Do not redistribute foundation reactions to upper storeys.
- [Nepal NBC 105:2025, Seismic Design of Buildings in Nepal, Annex A §§5.1 and 5.3–5.4, printed pp. 76 and 78](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=100). With compression positive, compute the gross rectangular extreme stress as P/A plus the two absolute bending stresses. Require both 0.2L boundary zones above 0.20 fck and retain them until below 0.15 fck, moving upward along each stack. The combined envelope triggers 129 of 225 locations. The proposed schedule continues these cages at all levels. Check the 0.8–6% end ratio on gross area and mark exceedance of the practical 4% guidance.
- For the section resistance use the [existing strain compatibility model](../source/components/nbc105/rc_section_design.py.md) with IS 456:2000 §§38.1, 39.1 and Fig. 23A. Count 572 mm of concrete, M60 and Fe500. For in-plane bending use individual web and edge stations. For weak-axis strength close the 28 mm void symmetrically while retaining exterior offsets, a simplified model of reduced lever arms. Assume vertical web centres 100 mm from the exterior faces. Compare the sum of the in-plane and out-of-plane moment ratios at each axial bound with unity. This linear biaxial interaction is a project screen. Verification of a full three-dimensional strain surface, torsion, shear interaction, splices and as-built bar positions remains open.
- For an end with width 0.2L the project uses 0.2P + |M in plane|/(0.8L) as a short-column force estimate. Apply 0.4fck Ac + 0.67fy As to the net concrete and steel as a separate IS 456 §39.3 axial screen. The estimate does not resolve eccentric end compression, local plate load introduction or minimum eccentricity. Gross edge stress and the section interaction retain weak-axis bending.
- [NBC Annex A §4.3, Eq. 4.3.3, printed pp. 67–69](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=90). For a 286 mm leaf, use a nominal 40 mm link cover including at P28. Compute the confined area to the perimeter link outer faces. Check overlapping rectangular links around adjacent bars with outer side at most 300 mm. Use the larger of the two area terms in Eq. 4.3.3. Pitch remains below the least of 286/4, eight longitudinal diameters and 100 mm. No transverse bar passes through the steel plate in the trial. Verify link overlap, hook tails, bearing, concrete placement and force transfer between leaves before relying on this interpretation.
- [NBC Annex A Eq. 5.7, printed p. 80](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=102). Apply the joint steel expression at each cut with gross area and τv = |V|/(0.8Ag). Required area in mm² is max(0, 920 × (|V|/0.8 − P)/fy) for forces in kN. Retain tension with its negative sign. The first band above a transition also takes the lower band's top-face requirement. At M2 Y6, base, the X-positive stability combination with positive eccentricity gives P = −20,942.00 kN, V = 603.14 kN and 39,920.49 mm² across the joint. The schedule gives 62,831.85 mm². The separate joint case in the evidence table is essential because flexure can govern in another direction.

## What remains unresolved

The largest design screen is 0.9790 for M2 at storey 6, 4 m pier X12, under the ULS ESM comparison. The ULS MRSM bound reaches 0.9315. SLS ESM and MRSM reach 0.8563 and 0.8497 against the strength model. These checks do not establish SLS crack control. The separate IS initial diagnostic exceeds the strength screen at 347 pier-layout pairs, including 128 outside the axial range of a section curve. Those entries read OUTSIDE_CURVE. No infinite or missing capacity is credited.

At the M5 base 2 m pier X6, the governing end estimate is 8,710.13 kN. Even 4% steel gives only 8,476.8 kN on this basis. The 24Ø25 arrangement provides 11,781 mm² per 400 mm end, 4.909% gross and a 9,155.08 kN axial screen. This exceeds practical guidance at 20 common positions in storeys 1–5. The 6% ceiling alone cannot establish fit. Four rows of six Ø25 at 52.6 mm centres give 27.6 mm nominal clear within each row. The last Ø25 is 68.5 mm outside the web boundary. The first Ø32 web bar sits 75 mm inside it, leaving a projected 115 mm clear between parallel bars. Different bar diameters serve separate end and web strips. No bundled bars or splice between those strips is assumed. The closely spaced links and opening trim still need a three-dimensional detail with stud locations, intersections and the horizontal bar returns.

The 2 m local end piers remain below L/t = 4 on 600 mm thickness. The user's fixed openings remain unchanged. Follow the [parent study](CHS457_RECHECK.md) for shear transfer, anchorage, brace connections and independent checks. No NLTHA was run.
