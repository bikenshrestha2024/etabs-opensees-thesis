# Depth650 review 30  ·  29 December 2026

[Excel workbook](Depth650_Review_30.xlsx) · [Word report](Depth650_Review_30.docx) · [33-window register](Windows.csv) · [Checks as displayed](ReviewChecks.csv) · [Evidence and verification](../../../../../../docs/validation/20261229_REVIEW30/README.md)

**Keep the P36 suite intact.** M0 and M1 completed all 13 independent Preview50 elastic stages. M5 has completed seven stages through ULS modal analysis. Its [96-mode building solution](M5Modal.csv) captured 94.202% X and 93.323% Y. The [ULS static comparison](M5ESM.csv) reached 0.664% X and 1.002% Y drift. Independent building MRSM was still running at this cutoff. Its Gorkha XY nonlinear pier check remains unresolved. No member schedule has qualified for use in the waiting jobs.

## Independent elastic results

* [Preview50 gravity](PreviewGravity.csv) reconciles all [32 supports per layout](PreviewSupports.csv) in M0, M1 and M5. M5 carries 354,992.87 kN for full D + L. The two column and wall channels alone miss 18,155.59 kN. [Shell, embedded node and directly applied vertical forces](PreviewSupportTerms.csv) explain the remainder within rounding. The 319,742.77 kN seismic weight serves a different purpose.
* [Building MRSM](PreviewMRSM.csv) and [combination scaling](PreviewCombinationScale.csv) use separate modal solves. M1 ULS peak drift was 0.548% X and 0.656% Y. The [static check](PreviewESM.csv) records 0.664% and 1.042%. M1 passes the recorded drift comparisons. The values cannot establish component acceptance.
* [M5 actions](M5PierActions.csv) isolate the lower end of Y12_Z4-8_X6-12 at elevation 4 m. Maximum absolute shear is 4,115.33 kN in ULS ESM and 4,166.82 kN in ULS MRSM. CQC envelopes cannot be used as synchronized force triples. Preview50 uses 55/55/50/45/40 mm at levels 1–5, then 36 mm. No matched Gorkha rerun has been completed for this model.
* [Taper17](Methods.csv) retains the 55/55/45/45 mm trial followed by 36 mm and its own 403 elastic groups. The five comparisons above 1 involve floor 20 and floor 6 beams and the floor 4 coupling group. See [member decisions](Decisions.csv) and [frame checks](Frame.csv).

## P36 nonlinear results

The [33 windows](Response.csv) include both orientations of Loma Prieta and Gorkha for M0–M6 and [Chi-Chi XY M0–M4](ChiChi.csv). Eight recorder remarks stay attached. The current Studio table preserves the source values. The [review table](ReviewChecks.csv) removes unsupported bar extrapolations from the reported ratios, including 2.691470 at M5. Its 1,118 nonlinear rows comprise one over screen, 633 within screen, 306 above reference, 109 within reference, 40 missing and 29 not installed.

The P36 whole-pier screen at M5 Gorkha XY remains **1.051821**. Plate shear is 0.420799 and the sampled interaction at that location is 1.129374. Another cut in that window reaches 1.800667. See [the signed stress bounds](../PREVIEW50_REVIEW_29/README.md). The 55 mm value of 0.688464 is a fixed-force comparison at the storey 2 pier only.

[Simultaneous plate samples](PlateCoincidence.csv) check the 71 locations where combining independent peaks exceeded 1 under a 335 MPa plate-yield sensitivity. At 345 MPa the 51 flagged upper bounds all occur on storey 1. The largest synchronized trial ratio is 0.943629 at 345 MPa and 0.987974 at 335 MPa. An independent upper bound above 1 leaves a question open. Only sampled times have simultaneous data. The 335 MPa assumption requires verification against the actual plate product and thickness.

[Damper work](DeviceWork.csv) separates peak terminal response, device work and stored energy. Relative to M3, M4 lowered peak Chi-Chi XY drift by 2.41% X and 0.77% Y while both roof peaks increased. Host diagonal replacement changes stiffness too. Keep device qualification and support flexibility open.

[Studio and IFC geometry](../TAPER17_REVIEW_28/README.md) remains unchanged. The [layout register](LayoutQueue.csv) checks assignment counts and retains each analysis fingerprint. Preview50 IFCs remain concept geometry. No Revit model or solver session was restarted or edited.
