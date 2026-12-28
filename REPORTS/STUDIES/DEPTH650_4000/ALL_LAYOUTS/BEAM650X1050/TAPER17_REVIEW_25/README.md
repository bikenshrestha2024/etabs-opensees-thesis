# Gorkha M0–M6 comparison and 24 P36 windows

[Excel](Depth650_Review_25.xlsx) · [Word](Depth650_Review_25.docx) · [Evidence and offline checks](../../../../../../docs/validation/20261229_TAPER25/README.md) · [Previous 21 windows](../TAPER17_REVIEW_24/README.md)

Read pages 8–9 for the Gorkha comparisons. The matched XY interval spans 41.785–49.285 s. The table compares the same storey 2 pier Y12_Z4-8_X6-12. YX uses its own interval.

| Gorkha window | Whole-pier shear screen | Sampled local plate reference | Highest sampled plate reference in building |
|---|---:|---:|---:|
| M5 XY | 1.051821 | 1.129374 | 1.800667 |
| M6 XY | 0.933878 | 1.075966 | 1.769974 |
| M1 YX | 0.639067 | 0.670145 | 1.560681 |
| M2 YX | 0.605996 | 0.637584 | 1.538213 |

M5 XY has two linked flags. Its concrete stress check returned no required steel area. The 2.691470 fallback cannot size the horizontal steel. M6 XY reduced peak shear at this pier by 11.21% and Y base shear by 8.99% relative to M5. Peak X and Y drift increased by 2.32% and 1.82%. The corresponding roof peaks increased by 7.15% and 3.42%. The layouts also differ in their braces, so the changes cannot be attributed to dampers alone.

M6 recorded 2,230.245 kJ of terminal work across 40 devices, 8.7652% of final input energy. The largest force was at storey 25, device 710034. The largest travel was at storey 13, device 710013. Use [device histories summarized by level](DeviceLevels.csv) for the two locations. The original summary assigned travel to the force level. Apex force signs still need verification.

Use [MethodChecks.csv](MethodChecks.csv) for separate ESM, MRSM and NLTHA rows, [Response.csv](Response.csv) for earthquake and direction, and [LayoutChanges.csv](LayoutChanges.csv) for matched changes. First yield, concrete-only comparisons and sampled plate interaction remain review items. The 843 nonlinear rows contain two over-screen results, both at the same M5 pier. Six rows lack data. Eight runs carry recorder repeat notes.

Taper17 remains a separate elastic trial. Its static results are unchanged. No section, anchorage, plate transfer or damper qualification has been approved. Keep queued models unchanged and full Northridge on hold.
