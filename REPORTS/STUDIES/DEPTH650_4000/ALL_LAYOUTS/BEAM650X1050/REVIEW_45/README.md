# Review 45 · M5 Kocaeli XY

**The first revised trial completed. Whole-building acceptance remains open.** The short window spans 2.125–9.625 s of a 29.99 s record. It is the first of 133 L5 diagnostics across eight earthquakes, both horizontal orientations and M0–M6. P36 has a separate 48-window register. Its M5 Gorkha XY demand-to-capacity ratio of 1.051821 remains open.

[Excel results](Depth650_Review_45.xlsx) · [Word report](Depth650_Review_45.docx) · [Model comparison](Response45.csv) · [L5 archive receipt](L5Published.csv) · [P36 archives](Windows.csv)

## What changed

The gross wall stays 600 mm. The centred plate is 55 mm on storeys 1–5 and 36 mm on 6–25, leaving 272.5 and 282 mm respectively on each face. The model assumes perfect bond and shared in-plane motion. Plate yield strength in these numerical checks is 345 MPa. The 335 MPa field in an older fixed-force calculation represents a sensitivity only. The two frames differ as well as their plates, so a response difference cannot be attributed to plate thickness alone.

Both nonlinear modal audits used 40 modes. The 96-mode elastic preparation is separate. The revised Y base shear increased from 58,376 to 63,326 kN. Peak X and Y edge drift reached 0.622% and 0.705%. The revised solution accepted 3,161 states, including its initial condition, with 160 bisections, an unchanged tolerance of 10⁻⁷ and a passing energy check.

## What controls

The revised run has 18 governing numerical screens within their limits, 11 comparisons above reference, four comparisons within reference and one absent family. The counts refer to criteria. The [inventory](L5Inventory.csv) enumerates the individual values. [Member impact](Impact.csv) separates numerical limits from references and retains pending layouts.

| Quantity | Result in this window | Interpretation |
| --- | --- | --- |
| Whole pier shear | 0.68902 | Storey 13 at 4.300 s. Of 21,328 kN, the plate carried 7,951, the reinforced concrete 13,377 and the link zero. |
| Embedded plate | 0.26830 shear, 1.64333 interaction | Eleven cuts exceeded the combined axial, bending and shear reference on storeys 1–3. |
| Net reinforced concrete | 1.30179 stress reference | 34 cuts reached or exceeded the stress reference. The maximum occurred on storey 13. |
| Beams | 0.85804 shear with torsion | Yield strain was exceeded. The separate elastic checks remain over one for storey 13 beams 287, 295, 321 and 331. ESM reached 1.02548 and MRSM 1.01758. |
| Columns | 0.49325 shear | 78 axial reference exceedances, maximum 1.60608. |
| Coupling beams | 0.25218 rotation | 81 diagonal design reference exceedances, maximum 1.14945. |
| Braces | 0.15958 shortening | Design force references reached 1.17641 in compression and 1.12005 in tension. |
| FVD | Absent in M5 | M2, M4 and M6 need separate device results. Cd remains 5,200 kN/(m/s)^0.4 per damper at both M6 levels. |

The project pier screen divides 1.3 times total shear by the plate resistance. The separate plate screen uses the peak steel shear. For the [375 cuts](L5Cuts.csv), the signed components balance at every accepted time. The largest shear residual is 1.1 × 10⁻¹¹ kN. A share at one instant cannot be reused for a different pier, time or motion.

[Fixed-force alternatives](Sensitivity45.csv) identify candidates for later testing. A 75 mm base plate on 1–3 brings the frozen interaction value to 0.96607 but leaves the storey 13 concrete stress flag. No alternative was installed. Review 44 also found sensitivity to the assumed beam axial stiffness. The current trial retains the registered factor of 0.00001. No final sizes or full-record results are claimed.

Open Studio → Plate comparison → L5 trials. Select a published row and use Wall cuts for signed forces. Member impact retains the separate governing criteria. [Revit coordination](Coordination45.csv) identifies existing assignment geometry by hash. No geometry changed. [Offline verification](../../../../../../docs/validation/20261230_REVIEW45/README.md) describes the data and checks.
