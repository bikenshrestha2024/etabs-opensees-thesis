# Depth650 member review · 29 December 2026

[Excel workbook](Depth650_Progress.xlsx) · [Word report](Depth650_Progress.docx) · [Source data and verification](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261229_TAPER22)

**The P36 campaign and the Taper17 trial have different model identities.** No changes were made to the running queue. Nineteen P36 windows have verified archive receipts. The trial has five completed layouts with gravity, linear and modal results. Taper17 still requires matched nonlinear records and detailing review.

## Which check crosses unity?

| Trial | Method | Finding | Next check |
|---|---|---|---|
| M0 | ESM ULS | 1.000354, beam 298 END and 306 START at storey 20 | [Bar and link trials](Bars.csv) use saved forces. Check anchorage in the wall. |
| M5 | ESM ULS | Four coupling beams on storey 4 reach a bound of 1.002185. The largest signed ratio is 0.986192. | [Compare the signed cuts](Coupling.csv) and [test fit](M5_Coupling_Trial.csv). The trial has 0.75 mm of spare clearance on each side and a 1.280 subgroup confinement sensitivity. |
| M6 | ESM SLS | Four beam ends at storey 6 reach 1.002544 with a 5% study allowance on moment. Peak use is 0.954836 before that allowance and 0.959607 under the selector’s 0.5% allowance. | [Wall locations](M6_Wall_Ends.csv) and [fixed-force trials](M6_Wall_End_Trials.csv). Seven Ø32 bars per face with links at 75 mm near the ends and 175 mm in the middle give 0.899672 flexure and 0.909063 local links. Verify development, ties, placement and plate transfer. |
| M0, M1, M3, M5, M6 | MRSM ULS | No direct strength screen exceeds one. The M5 coupling group reaches 0.980393. | Check [member results](Methods.csv) separately from [drift and modal mass](Periods.csv), [joint and frame checks](Frame.csv) and [link spacing](Links.csv). |
| P36 M0–M6 | NLTHA ULS | 19 short windows, 361 within screens, 213 above reference, 90 within reference, six missing and 19 inapplicable. | Check [method and location](MethodChecks.csv), [all-beam yield peaks](BeamWindows.csv), [response and repeat notes](Response.csv) and [archive hashes](Windows.csv). |

The reference and strength columns have separate meanings. For example, M3 Gorkha XY beam 287 reached 13.31 times first yield strain. The result identifies substantial inelastic demand. It does not measure a fracture limit. M3 Gorkha XY’s sampled plate interaction reference of 1.756 requires force recovery and load-transfer review. The earlier Loma Prieta XY M0–M5 shear-only recordings and M0 Loma Prieta YX and Gorkha YX partial plate recordings remain on the repeat list.

Use the method-specific worksheets for P36 and filter **Taper methods** for the trial. In Studio, refresh tab 12 for the P36 table. Taper17 has no completed NLTHA in this review. The axial and FVD studies remain separate. Keep full Northridge on hold.
