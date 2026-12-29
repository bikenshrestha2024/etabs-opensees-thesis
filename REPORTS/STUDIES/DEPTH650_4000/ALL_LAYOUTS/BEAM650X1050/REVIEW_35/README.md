# Trial F across M0–M6

[Excel workbook](Depth650_Review_35.xlsx) · [Word report](Depth650_Review_35.docx) · [Verification files](../../../../../../docs/validation/20261229_REVIEW35) · [Prior review](../REVIEW_34/README.md)

**Retain Trial F for independent testing.** It was the only candidate with zero flags in the available [fixed-force frame checks](Summary.csv) on all seven layouts. All 343 [input combinations](Inputs.csv) use saved Preview50 actions. The rebuilt models have different self-weight and stiffness. All 14 [matched nonlinear tests](MatchedJobs.csv) remain held, starting with M5 Gorkha XY. No final design, worker, geometry or live queue changes follow from this screen.

## Member locations and joint review

The [method table](Peaks.csv) separates gravity, ESM and MRSM by limit state. [Governing locations](Checks.csv) include receiver and link checks. The [revised schedule](TrialF.csv) changes 184 zones on 66 beams. M2 beam 310 reaches 0.999856 for flexure and torsion at the start at 55.8 m. M2 links at beam 546 reach 0.999285. M1 links on 402 reach 0.999804. M4 links on 656 reach 0.998631 and spacing on 251 reaches 1.0. The smallest column-to-beam strength ratio is 1.211494 on M2. This ratio increases with strength reserve. Its reciprocal convention in Checks.csv uses the required strength ratio divided by the available ratio.

The [54 joint nodes](Joints.csv) combine 48 nodes with projected overlaps and 18 nodes covering 26 ends without a column below. Twelve nodes occur in both sets. Confirm the actual three-dimensional paths, development, support and connection forces. The [IFC register](IFCReview.csv) verifies 66 mapped beam identifiers per layout against unchanged coordination exports. The model target differs from the parent used for action recovery. The work does not change a native Revit file.

## Preview50 elastic sequence

[All seven receipts](Preview50.csv) show 13 completed stages each. [M4](PreviewMRSM.csv) balances 354,637.625 kN under full gravity on 32 physical supports. The [weight ledger](Weight.csv) distinguishes 321,661.625 kN seismic preload from 319,387.533 kN active weight. The two horizontal restraints exclude 2,274.093 kN. Independent ULS mass participation reached 95.237754% X and 93.159511% Y in 96 modes. Independent ULS drift reached 0.550673% X at storey 9 and 0.662832% Y at storey 16. SLS peaks reached 0.107994% and 0.132958%. ULS ESM has comparison status in this model.

[Periods](Periods.csv) use [700 storey rows](FloorActions.csv). Empirical values are equal across these layouts for each axis, 1.647747 s X and 1.594498 s Y. The model uses the smaller of Rayleigh and 1.25 times empirical. For M4 ULS this gives 1.852682 s X and 1.993123 s Y, with a raw Y estimate of 2.294056 s. The static force comparison scales modal actions separately from displacements. See [NBC 105:2025 §§5.1–5.2](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=50) and [§§7.3–7.5](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=62). The reviewed calculations do not establish compliance with all provisions.

[M4 independent wall envelopes](M4_WallCuts.csv) cover both faces of nine lines on 25 storeys for ULS and SLS. P2.1 at storey 2 reaches 8,829.59 kN at the bottom and 9,623.98 kN at the top under ULS. Signed modal recovery precedes CQC. Do not combine independent peak axial, bending and shear envelopes as a simultaneous force state.

## P36 short nonlinear histories

The [reviewed index](ReviewChecks.csv) includes 1,267 NLTHA rows for 38 windows and 491 other method rows. The raw [comparisons](MethodChecks.csv) retain the invalid bar extrapolations for traceability. Studio uses the reviewed index. It contains one above-screen NLTHA result, 728 within-screen, 345 above reference, 114 within reference, 45 missing and 34 absent. Six windows have plate shear only and two have three of six plate actions. The [channel audit](ChannelAudit.csv) covers the five additions to Review 30. These windows have all twelve sampled channels, eight all-step component envelopes and four unavailable whole-section envelopes.

**M5 Gorkha XY** reaches 1.051821 on the whole-pier shear screen at 47.4575 s. This is 1.3 × 32,558.541 / 40,240.8. The [adjacent samples](M5Peak.csv) exceed both RC and plate interaction references. At the peak the upper bound on plate shear leaves at least 15,625.27 kN on the RC path against an 11,259.48 kN comparison. See [the original bounds](../../../../../../docs/validation/20261229_REVIEW33/GorkhaCut.json). Exact coincident components are unavailable. A 55 mm fixed-force calculation cannot release the new design.

**M2 Chi-Chi YX** reaches 1.731690 sampled plate interaction at 37.755 s on X12_Z0-2.5_X6-8 at the base. The separate whole-pier ratio reaches 0.666190. Beam 316 at storey 18 reached 10.81 times the yield reference. Check cyclic deformation and development. Peak device demand reached 1,840.58 kN and 24.57 mm, with 1,357.45 kJ of summed signed force–displacement work over 20 devices. These are short-window observations.

For the trial plate thicknesses 55/55/50/45/40 mm then 36 mm, 68 independent cut-window bounds exceed unity at assumed 345 MPa and 92 at hypothetical 335 MPa. See [fixed-force samples](WallSensitivity.csv) and [independent bounds](WindowBounds.csv). Confirm plate grade by thickness, stability, interface and boundary forces, coupling details, damper qualification, independent frame resistance and corrected nonlinear recording before any release.
