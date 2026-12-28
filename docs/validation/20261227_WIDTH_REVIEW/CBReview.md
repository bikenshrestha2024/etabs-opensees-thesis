# Coupling beams under the saved forces

**Hold for detailing.** Changing only the inclination on levels 3–5 clears the lower-storey diagonal strength flags at 27.1°. Four U750 roof beams remain above unity. A separate roof change brings the numerical strength screen within unity. Every lower-storey option tested still encroaches on the working allowance around the existing studs.

| Scenario | Change relative to the saved schedules | U750 above 1 / 700 | U800 above 1 / 700 | U750 peak | U800 peak |
|---|---|---:|---:|---:|---:|
| original | None | 16 | 16 | 1.011294 | 1.012636 |
| 270 | 10Ø36 each diagonal at 27.0° on levels 3–5 only | 4 | 2 | 1.005695 | 1.000011 |
| 271 | 10Ø36 each diagonal at 27.1° on levels 3–5 only | 4 | 0 | 1.005695 | 0.997173 |
| R96 | 271 plus roof 10Ø32 at 9.6° in place of 9.5° | 0 | 0 | 0.995840 | 0.997173 |

M5 governs both widths. For U800, the level 4 beam at X6 between 14 and 16 m has a left-end bound of 1,156.72 kN axial force, 3,833.03 kN shear and 3,826.05 kNm in-plane moment. The comparison ESM ULS X case with negative eccentricity controls. Its 27.0° ratio exceeds one before rounding. The R96 reserve of less than 0.5% is too small to presume robustness to construction or force changes.

## Reinforcement and connectors

[CBOptions.csv](CBOptions.csv) covers the 18 combinations of 27.0° or 27.1°, edge dimension c = 29–31 mm and bar pitch 72–74 mm, plus the roof option for each width. The dimension c is measured from the outside of a link to a corner bar centre. It is distinct from concrete cover. All lower-storey options have Ø10 links at 32 mm. The best 27.1° minimum stud gap is 14.89 mm with c = 29 and 72 mm pitch, but the local hook gap falls to 0.59 mm.

[CBSeats.csv](CBSeats.csv) shows the R96 example at every opening edge, including unchanged floors. For levels 3–5 it uses c = 30 and 72 mm pitch, a 132 × 348 mm cage of two columns and five rows, and four overlapping links around successive two-row sets. Each group leaves 36 mm bar clearance, 42.82 mm calculated face cover, 2.00 mm hook clearance and 6 mm between staggered link layers. The link-area ratio is 0.772 at a transverse proof strength of 550 MPa and 1.024 if restricted to 415 MPa. The latter is a sensitivity. The roof retains Ø10 links at 36 mm and about 86.2 mm calculated tip cover.

Both widths retain 217,000 studs each. The projected check covers both faces of the current and upper panels where present. No projected shank or 32 mm head intersects the R96 exclusion box. However, each width has 72 head entries within the 25 mm working zone at 12 of the 24 changed lower-storey seats, with minimum gap 13.89 mm. The test cannot resolve full three-dimensional bar routes. The 1,942 mm seat leaves 10.94 mm for individually staggered Ø36 bar ends at 27.1°. Square ends require about 139 mm more space than is available. The assumed tension development length of 40 diameters at Fe550 needs verification. Full anchorage, bent bar fit, concrete placement, cyclic confinement and stud transfer remain open.

## Reproduction and limits

Run `python -B ../outputs/WidthReview/cb_reselect.py` from the repository root with the two source archives present. [CBCuts.csv](CBCuts.csv) reports the governing end and case per beam, plus exceedance counts over 25 paired design rows and both ends. [CBSummary.csv](CBSummary.csv) groups the results by layout. The script verifies 49 gravity, ESM and MRSM sources for each of 14 models and reproduces all original peak ratios. Each scenario checks 70,000 paired end combinations. It uses absolute gravity plus absolute seismic component bounds at the same row and end, with no reduction of axial demand or credit for additional straight bars. These bounds do not imply simultaneous earthquake peaks.

[NBC 105:2025 Annex A §5.5, Eq. 5.5.2(b) and Fig. 5-1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102) provide the shear expression and 1.5 times tension development anchorage requirement. The project extends the shear check to paired axial and moment bounds using A = 1000 × [max(V, 2M/L)/sin α + N/cos α] / (1.74 fy), with kN, kNm, m and MPa. The [§4.3 confinement check](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=91) uses the project’s rectangular group approximation. Its dimensional assumptions and the 25 mm work zone do not certify construction fit. Out-of-plane action, torsion, post-yield rotation, reinforcement mass changes and feedback into wall and frame response require separate checks. The study changes no input model or earthquake record.
