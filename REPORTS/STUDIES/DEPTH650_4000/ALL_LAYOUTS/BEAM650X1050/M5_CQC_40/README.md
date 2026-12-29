# M5 coupling beam inputs · Review 40 supplement

The comparison covers all 100 unplated 600 × 1,500 mm coupling beams in each matched model. [Open the workbook](Depth650_M5_Coupling_40.xlsx) for the individual shears and [the Word summary](Depth650_M5_Coupling_40.docx) for the interpretation.

| Embedded plate | Peak input, kN | Change vs 36 mm | Beams above control |
|---|---:|---:|---:|
| 36 mm throughout | 2,721.20 | Base | — |
| 55 mm on 1–5 and 36 mm on 6–25 | 2,797.43 | +2.80% | 88 / 100 |
| 55 mm throughout | 2,822.46 | +3.72% | 100 / 100 |

Beam 844 in W42 ranked first by unrounded peak in all three files. Beam 594 in W22 matched it to two decimals. Both occur on storey 4 and are governed by X. The two values are distinct physical beams. Each row compares the larger directional CQC shear in the same beam. The selective case had lower peak input than full-height 55 mm at all 100 locations.

These unloaded 96-mode TBI inputs exclude base shear scaling, gravity shear, accidental eccentricity and P–Δ. They do not establish a coupling beam capacity ratio or wall shear pass. The 36 mm control uses the revised frame. The original P36 NLTHA response remains separate.

Use tab 16 in either project Studio or open **Plate comparison.cmd**. Select **Coupling beams** for the axis values. Each opening's load and both raw directions appear in [M5_Axes.csv](M5_Axes.csv), with the model comparison in [M5_Openings.csv](M5_Openings.csv). The script docs/validation/20261229_PLATE40/verify_supplement.py checks the workbook against the raw stored inputs without an OpenSees installation.
