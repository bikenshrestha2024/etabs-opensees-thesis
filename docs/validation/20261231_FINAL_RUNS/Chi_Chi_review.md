# Trial 3 · Chi-Chi and the revised beam reinforcement

The seven XY windows cover 34.875–38.875 s. The 170 governing comparisons are within the project limits for those windows. Several supplementary comparisons exceed unity. The steel and concrete response, the load path and the detailing still require review before design acceptance.

[Governing values](QuickResults/Sizes/Checks.csv) · [Response and bar edition](QuickResults/Sizes/Response.csv) · [Individual result pages](QuickResults/Runs) · [Excel](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_RUNS/EARTHQUAKE_SETS/Size_Results_M0-M6.xlsx) · [Word](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_RUNS/EARTHQUAKE_SETS/Size_Results_M0-M6.docx)

| Layout | Checks | Maximum D/C | Governing comparison | Storey |
|---|---:|---:|---|---:|
| M0 | 22 | 0.67732 | Residual wall shear including jamb links | 2 |
| M1 | 24 | 0.66936 | Residual wall shear including jamb links | 2 |
| M2 | 24 | 0.74943 | Damper force with margins | 13 |
| M3 | 24 | 0.67074 | Residual wall shear including jamb links | 3 |
| M4 | 26 | 0.69296 | Damper force with margins | 13 |
| M5 | 24 | 0.69166 | Column 235 axial force | 6 |
| M6 | 26 | 0.79572 | Damper force with margins | 25 |

The combined table includes residual shear, column interaction, axial and joint checks. This explains why a single run page can give a smaller maximum. Each shared comparison must agree to the saved precision. In M6 the 2,387.16 kN force comparison belongs to storey 25 and the 30.91 mm stroke comparison to storey 13. Their respective limits in the project are 3,000 kN and 125 mm.

## What remains open

* Compression force exceeds the strength reference in all five braced layouts. M3 reaches 1.08628. M1 reaches 1.02082 in tension. The governing brace checks measure deformation. Review the brace connections, restraint and receiver force path before relying on that deformation capacity.
* M5 has an RC wall shear reference of 2.28694 at storey 2. The combined check uses the modeled split between the plate and the remaining wall system. Verify force transfer and anchorage before crediting that split. M5 reaches 0.83340 for concurrent plate interaction in this window. [M3 Northridge YX](QuickResults/Runs/018_M3_Northridge_YX/Checks.csv) reaches 1.12651 at storey 1.
* The coupling shear ratio reaches about 1.00004 at hinge yield. The project evaluates rotation separately. Review the diagonal anchorage and transfer details. A value rounded to 1.00 conceals this distinction.
* M45 is the uniform cube grade. The recorded plain cylinder input is 36 MPa. Only regions assigned confinement use the enhanced law. Direct joint response and the actual restraint details remain separate from the saved-force comparisons in [Review 63](../20261231_REVIEW63/README.md).

The YX windows used earlier bars and the XY windows used revised bars. Both direction and reinforcement changed, so their differences cannot establish the benefit of the revision. [NBC 105:2025 §9.3.2.3(c), printed p. 47](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=69) requires interchanging the two motion directions. These mixed-reinforcement short windows leave the matched design verification open.
