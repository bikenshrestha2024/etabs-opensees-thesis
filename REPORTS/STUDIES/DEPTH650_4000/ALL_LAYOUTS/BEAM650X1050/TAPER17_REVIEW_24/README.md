# M0–M6 elastic review and 21 P36 windows

[Excel workbook](Depth650_Review_24.xlsx) · [Word report](Depth650_Review_24.docx) · [Offline verification](../../../../../../docs/validation/20261229_TAPER24/README.md) · [Earlier six-layout study](../TAPER17_REVIEW_23/README.md)

**Keep the design provisional.** M5 Gorkha XY has two linked project flags at storey 2, pier `Y12_Z4-8_X6-12`. Page 2 of the report and the **Gorkha pier** worksheet show the calculation. No trial has been adopted and full Northridge remains on hold.

| Study and method | Finding |
| --- | --- |
| [P36 NLTHA](MethodChecks.csv) | 399 screens within, two over, 233 above reference, 92 within reference, six missing and 20 inapplicable. The other 491 rows cover gravity, ESM, MRSM and the independent frame. |
| [M5 Gorkha XY pier](M5Pier.csv) | Whole-pier demand reached 32,558.54 kN at record time 47.4575 s. Its ratio against the plate alone is 1.051821. The recovered plate shear ratio is 0.420799. [Samples](M5Samples.csv) bracket the peak without recording the exact split. |
| [M5 horizontal steel](M5Pier.csv) | The 2.691470 fallback uses the full shear after the plate screen is exceeded. The native check reports stress above its limit and leaves required area blank. This ratio cannot establish a required bar area. |
| [M5 fixed-force plate trial](PlateTrial.csv) | With 55 mm and the same force, the screen gives 0.688464. Model response, system eligibility, plate stability and load transfer require separate verification. |
| [M4 Gorkha XY](M4Work.csv) | All [20 devices](M4Devices.csv) recorded positive terminal work totaling 1,264.25 kJ, or 5.01% of final input. This ratio does not measure the reduction in drift. |
| [Taper17 by method](LayoutReview.csv) | Seven layouts completed 91 elastic stages. The 403 rows include 150 within strength screens, 248 within references and five above reference. [ESM wall ends](WallEnds.csv) and [coupling](Coupling.csv) explain the five. |
| [Taper17 MRSM](MRSM.csv) | All ULS strength screens are within their stated limits. M5 coupling reinforcement governs at 0.980393. [M4 and M6 service forces](WallEnds.csv) reach 1.002576 and 1.002544 with the study's 5% bending allowance. |

The [window list](Response.csv) preserves all eight incomplete plate recorder remarks. Repeat Loma Prieta XY M0–M5 and Loma Prieta YX and Gorkha YX M0 with all six channels, retaining the originals. The P36 records cannot validate Taper17. Check the [verification record](../../../../../../docs/validation/20261229_TAPER24/README.md) before using these results.
