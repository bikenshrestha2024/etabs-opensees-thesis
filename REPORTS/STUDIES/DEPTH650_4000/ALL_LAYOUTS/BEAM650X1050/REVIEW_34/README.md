# Chi-Chi results and Preview50 M3

[Workbook](Depth650_Review_34.xlsx) · [Word report](Depth650_Review_34.docx) · [Verification](../../../../../../docs/validation/20261229_REVIEW34) · [Trial F model receipt](../REVIEW_33/README.md)

## Decisions on 29 December

The snapshot contains **37 P36 ULS windows**, including Chi-Chi XY M0–M6 and YX M0–M1. The [member table](ReviewChecks.csv) separates 1,239 nonlinear checks from 491 gravity, ESM, MRSM and independent frame checks. Of the nonlinear checks, 709 are within the project screen, one is above it, 338 exceed a comparison reference, 114 fall at or below a reference, 44 lack a valid value and 33 refer to absent items. See [the window list](Response.csv) for the six shear-only and two partial plate histories. [Original comparisons](MethodChecks.csv) retain the excluded bar fallbacks for traceability.

The whole-pier shear screen for **M5 Gorkha XY** remains 1.051821 at +4 m, storey 2. [Review 33](../REVIEW_33/README.md) documents the missing simultaneous forces at 47.4575 s. A fixed-demand sensitivity at that same cut differs from the maximum across all locations. A smaller ratio under the assumed taper cannot close a missing transfer or interaction check.

## Chi-Chi • 34.875–38.875 s

Relative to M5, [M6](ChiChi.csv) reduced peak floor-edge drift by 2.61% X and 2.29% Y and base shear by 1.75% X and 7.87% Y. Roof movement increased 4.96% X and 1.01% Y. These peaks can occur at different times. The 40 devices recorded 1,385 kJ of signed force–displacement work, with peak force 1,813 kN and travel 17.10 mm. [Device rows](DeviceWork.csv) distinguish this integral from dashpot energy. Isolate damper effects through matched reruns with verified layout, mass, support and motion identities.

[Four new records](ChannelAudit.csv) have finite values at 201 common sample times for twelve force components on 375 cuts each. The eight available component envelopes contain all the sampled values. Four total-force envelopes are unavailable. [M1 YX](WallCuts.csv) exceeds the in-plane P36 plate interaction reference at 16 sampled locations, peaking at 1.752655 at X12_Z0-2.5_X6-8, base, 37.735 s. Its whole-pier screen of 0.679344 is a separate criterion and location. Beam 321 at storey 13 reached a peak bar strain of 0.03644, or 13.25 times first yield. This requires a deformation and anchorage review.

[Plate sensitivity](WallSensitivity.csv) uses simultaneous P36 forces at recorded samples. The 55/55/50/45/40 mm trial with 36 mm above has a sampled maximum of 0.94363 at assumed 345 MPa and 0.98797 at hypothetical 335 MPa. [Independent bounds](WindowBounds.csv) reach 1.33418 and 1.39661 respectively. There are 64 and 87 cut-window bounds above unity. Independent extrema may occur at different times. Neither estimate establishes the response of the rebuilt model. Confirm product grade by thickness and check buckling and connector transfer.

## Preview50 and Trial F

[Preview50](Preview50.csv) records the M3 snapshot after all 13 stages. SLS MRSM peaks were 0.108% X and 0.132% Y. M4 followed in the existing queue. Gravity reconciles 354,486.20 kN on 32 physical supports. The SLS modal results are in [M3_PreviewModal.csv](M3_PreviewModal.csv). [ULS MRSM](PreviewMRSM.csv) captured 94.89% X and 93.22% Y mass in 96 modes. The largest X and Y drift ratios were 0.551% and 0.647% at storeys 8 and 17. Force multipliers apply separately from the displacement check. [ULS ESM](PreviewESM.csv) is an ineligible standalone design method in this model. The [ULS](M3_WallCuts.csv) and [SLS](M3_SLS_WallCuts.csv) wall envelopes each cover 450 faces and six independent cases. At ULS, P2.1 at storey 2 gives 8,867.50 kN bottom and 9,654.39 kN top in-plane shear. Axial, shear and moment maxima are nonconcurrent.

[2,536 sizing rows](Sizing.csv) retain model and method identity. [Six fixed-force studies](Summary.csv) use 294 source combinations. M3 Trial F had zero flags, versus 184 on Cage17. Links on beam 402 at 55.8 m reached 0.998140, and spacing on beam 251 reached unity. Only M4 awaits replay. All [14 matched jobs](MatchedJobs.csv) remain held. Frame cages, joints, wall boundaries, coupling demands, motions, signed recording and independent frame resistance require further verification. The 28 [IFC records](IFC.csv) refer to the unchanged geometry files. Trial F geometry links to its parent through the IFC manifest and to the rebuilt model through [the queue](Queue.csv). These are coordination exports. No Revit design or live P36 assignment was changed.
