# M6 beam axial restraint and 26 P36 windows

[Excel workbook](Depth650_Review_26.xlsx) · [Word report](Depth650_Review_26.docx) · [Evidence](../../../../../../docs/validation/20261229_TAPER26/README.md) · [Previous review](../TAPER17_REVIEW_25/README.md)

**Keep the full-stiffness trial out of the production queue.** This is a research comparison of one Loma Prieta XY window, 4.355–9.855 s. M6 used the same model, ground motions, reinforcement and 40 devices in both runs. The 1.0 trial removes the extra axial flexibility. It reached the end of the window with five beam core strain flags. It is separate from the 26 completed windows.

| M6 Loma Prieta XY | EA 0.00001 | EA 1.0 |
|---|---:|---:|
| X / Y peak edge drift (%) | 0.6935 / 0.8625 | 0.5618 / 0.7523 |
| X / Y roof movement (mm) | 502.65 / 658.85 | 390.87 / 570.60 |
| X / Y base shear (kN) | 57,067 / 68,588 | 65,070 / 77,979 |
| Peak beam axial magnitude (kN) | 1.218 | 15,150.52 |
| Beam shear bound (kN) | 2,249 | 3,775 |
| Highest core strain / limit | 0.4319 | 4.2065 |
| Beam segments at the core limit | 0 | 5 |
| Column segments at first yield or higher | 0 | 21 |
| Terminal work (kJ) | 2,688.92 | 914.08 |
| Terminal work / final input (%) | 6.3093 | 2.1837 |

The [axial comparison](AxialPair.csv) identifies the governing location and basis for each metric. Beam 287, segment 100395 at storey 13, controlled axial force in both runs. [Beam 727](AxialFlags.csv) at storey 8 controlled the concrete strain in the trial. The direct fibre ratio is 4.206477. The value 4.11433 uses corner-bar compression as a proxy. The [OpenSees example](https://opensees.berkeley.edu/wiki/index.php/Rigid_Diaphragm_Consequences) illustrates how a rigid diaphragm can induce axial force in RC fibre beams. These two numerical cases leave actual floor restraint and load transfer unresolved. Wait for YX and check diaphragm compatibility before changing device coefficients or reinforcement.

## New Gorkha YX results

From M3 to M4 in 42.380–48.380 s, the storey 2 pier screen fell from 0.648166 to 0.625097. Y edge drift fell 5.19% and X rose 3.48%. M4 recorded 917.79 kJ of terminal work, 3.94% of input. Brace layout also changed. Neither case added an over-screen result. The [coupling table](CouplingYield.csv) distinguishes raw shear at first yield from the project plateau display. Both shear maxima occurred at beam 717. M4 rotation use peaked at beam 718.

## How to interpret the checks

Use the separate ESM, MRSM and NLTHA sheets for P36. Taper17 has its own elastic trial sheets. The [method table](MethodChecks.csv) preserves status, basis, method, run and location. Of 906 NLTHA rows, 498 are within screen, two exceed the same M5 Gorkha XY pier screen or its associated bar fallback, 278 exceed comparisons, 99 are within comparisons, six lack data and 23 are inapplicable. The bar fallback cannot size steel when the concrete check leaves required area blank. Eight [recorder repeat remarks](Response.csv) remain. No trial configuration or full Northridge run has been authorized by these results.
