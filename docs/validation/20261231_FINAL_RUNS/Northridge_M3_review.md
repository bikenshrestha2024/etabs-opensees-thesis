# Northridge through M3 XY

At [3070ed856](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/3070ed8560f18667762fd7ffdde055d6f9a1ff83/docs/validation/20261231_FINAL_RUNS/QuickResults), 32 of 133 short intervals had finished. All 774 required project comparisons were within their limits. The largest was 0.87665 for M2 damper force with margins at storey 13 in Kocaeli XY. Full earthquake records, physical restraint and connection detailing remain open. These results do not establish design approval.

## Matched comparisons

The [response table](QuickResults/Sizes/Response.csv) distinguishes the reinforcement used in each window. The earlier schedule accounts for 19 windows and 460 governing rows. The new schedule accounts for 13 windows and 314 rows. The counts include the seven original windows. Their supplementary checks remain in [Review 63](../20261231_REVIEW63/README.md).

For the [Northridge set](QuickResults/Sets/Northridge/README.md), all XY entries below use the new bars. M4–M6 XY were still pending at this cutoff. The YX set mixes two schedules. A change between M4 and M5 in YX cannot be attributed to layout alone.

| Layout | YX bars | YX highest D/C | XY highest D/C | XY governing check | XY plate reference |
|---|---|---:|---:|---|---:|
| M0 | Earlier | 0.72393 | 0.71392 | Residual wall shear, S7 | 1.03066 |
| M1 | Earlier | 0.70154 | 0.69137 | Column interaction, S25 | 1.12843 |
| M2 | Earlier | 0.79321 | 0.78913 | Damper force, S13 | 1.04910 |
| M3 | Earlier | 0.74597 | 0.81528 | Pier shear on plate, S13 | 1.16861 |
| M4 | Earlier | 0.75431 | — | Pending | — |
| M5 | New | 0.79145 | — | Pending | — |
| M6 | New | 0.75139 | — | Pending | — |

## What still needs review

The 25 matching [run pages](QuickResults/Runs.csv) supply 301 supplementary comparisons. Of these, 166 exceed unity. A shared residual shear check appears once, in the [governing table](QuickResults/Sizes/Checks.csv). The following counts use the numerical ratios before rounding. Layouts without braces contribute no brace comparisons.

| Supplementary comparison | Above 1 / available | Highest | Location |
|---|---:|---:|---|
| Total shear on gross RC wall | 25 / 25 | 2.28694 | M5 Chi-Chi XY, S2 |
| Storey shear on concrete | 25 / 25 | 1.97838 | M5 Chi-Chi XY, S2 |
| Pier shear on concrete | 25 / 25 | 1.96102 | M5 Chi-Chi XY, S2 |
| Column axial reference | 25 / 25 | 1.63196 | M5 Northridge YX, S1 |
| Coupling hinge yield force | 25 / 25 | 1.0000402 | M5 Chi-Chi XY, S7 |
| Brace compression | 17 / 17 | 1.10608 | M1 Northridge XY, S13 |
| Brace tension | 13 / 17 | 1.02324 | M1 Northridge XY, S13 |
| Plate interaction | 11 / 25 | 1.20855 | M5 Northridge YX, S1 |

The [M3 XY report](QuickResults/Runs/025_M3_Northridge_XY/Checks.csv) shows why the distinction matters. The coupling shear comparison reached 1.0000138. The separate hinge rotation was 5.03382 mrad against 35 mrad, or 0.14382. Retain both. Review the assumed wall and plate load sharing, plate anchorage, brace restraints and the receiver load path before changing sizes. A concrete-only comparison cannot demonstrate composite transfer. Confined concrete is assigned to the modeled cores and wall ends. Cover and wall webs retain the plain law.

## Evidence and delivery

M3 XY covered 2.52–8.52 s, with 2,507 accepted states including the initial state, all 375 cut peaks matched and no relaxed steps. The run used the new cage. The archived history and signed cut data remain accessible at the original paths. The OpenSeesPy and Tcl material ledgers matched the model and configuration for each layout. The seven linked IFC files matched their export receipts. The geometry links do not validate the nonlinear properties in Revit.

The [combined Excel and Word reports](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_RUNS/EARTHQUAKE_SETS/) continue to update. The figures above describe the stated cutoff.
