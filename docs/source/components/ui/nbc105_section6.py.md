# NBC 105:2025 §6 Equivalent Static Method desktop review

Open **NBC 105:2025 §6 · Equivalent Static Method** from the converter's NBC menu, Tcl-capable Studio's **Run Analysis → Linked analysis case**, or OpenSeesPy Studio's **Analysis Cases**. Both Studio editions open it via **Open NBC reference**. The converter's ESM analysis form also contains **Open §6 calculation review**.

| Tab | Review |
| --- | --- |
| Base shear and floor forces | Choose ULS or SLS, X or Y, and the direction's Table 5-2 system. Enter the reviewed ESM design T₁ and site values. Enter each floor's height above base and Table 5-1 seismic weight, with optional transverse width. The review shows the applicable elastic ordinate, Cd, V, k, kd, and the simultaneous floor forces. |
| Eccentric application in the force table | For each supplied width, show both signed Z moments for positive horizontal force applied at the negative and positive accidental offsets. X loading uses the Y width and Y loading uses the X width. Missing widths leave moment cells blank. Negative horizontal force reverses the corresponding moment signs. |
| Deflection scaling | Apply the optional Table 6-1 factor to the magnitude of a reviewed ESM design deflection after the §5.5.1 design-deflection calculation. |
| Method eligibility (§3) | Run the common §3 screen. The force calculation also displays an eligibility finding for the entered limit state, height, regularity and natural period. The natural period is an independent input from the adopted period for calculating actions. |
| Code reference | Open §6 and its governing §5 provisions. Printed §6.1 refers to §5.4 for overstrength, which appears in §5.3.3 and Table 5-2. Printed §6.4 refers to §5.7. Accidental eccentricity appears in §5.6. |

The review uses the same numerical clause functions as the converter's ESM analysis. The live review inputs do not create a model load case or launch a solver.

[Clause 6 numerical implementation](../nbc105/clause_06_equivalent_static.py.md) · [NBC 105:2025 Section 6](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=61)
