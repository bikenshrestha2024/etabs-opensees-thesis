# Depth650 review 31, 29 December 2026

[Excel](Depth650_Review_31.xlsx) | [Word](Depth650_Review_31.docx) | [Verification](../../../../../../docs/validation/20261229_REVIEW31/README.md) | [P36 and Taper17 review](../REVIEW_30/README.md)

**M5 completed its 13 Preview50 elastic stages.** The [independent spectra](PreviewMRSM.csv) give M5 ULS drifts of 0.555% X and 0.647% Y and SLS drifts of 0.109% X and 0.131% Y. All twelve cases are within the recorded drift limits. [Static results](PreviewESM.csv), [modal coverage](PreviewModal.csv), [combination scaling](PreviewCombinationScale.csv) and [300 storey rows](M5Stories.csv) have distinct scopes. The 96-mode M0 ULS retry remains verified at 95.290949% X and 93.129906% Y for the combination runs. The 48-mode failure stays archived.

## Correction to the interpretation of Review 30

The [M5 ULS combination table](../REVIEW_30/M5PierActions.csv) covers mapped concrete elements at the bottom of Y12_Z4-8_X6-12. Its maxima of 4,115.33 kN ESM and 4,166.82 kN MRSM exclude the steel tags. Treat both as partial forces. The plate provides stiffness in the building model. A missing output channel does not imply zero force.

The independent building MRSM groups the centre wall's split cells under SHELLMITC4. The named wall table omits P2.1 at this cut. P1.1 and P3.1 each use 7.20 m² by counting both layers at gross thickness. Their physical gross area is 3.60 m² each. Hold the affected stress fields. [CentrePier.csv](CentrePier.csv) recovers Y-direction total shear at +4 m after checking [mesh pairs](Geometry.csv). M5 reaches 8,882.55 kN at ULS and 6,942.92 kN at SLS. These independent envelopes cannot be subtracted from combination envelopes to estimate steel forces. The [membrane ratios](Membrane.csv) refer only to magnitudes in paired local shell axes.

**M5 P36 Gorkha XY remains over the project screen at 1.051821.** [All-step and sampled records](../REVIEW_30/CompositeCuts.csv) distinguish the 47.4575 s peak from the 47.465 s sample. The 55 mm trial value of 0.688464 uses unchanged forces. Final acceptance still needs the revised model under matched nonlinear loading, concurrent plate and concrete demands, connection transfer and component checks.

## Continuing work

M6 [gravity](M6Gravity.csv) balances 355,295.71 kN at [32 supports](M6Supports.csv). All [six load paths](M6LoadPath.csv) and [vertical transfer terms](M6SupportTerms.csv) reconcile. The Table 5 seismic weight is 320,045.62 kN. The single controller proceeds through M6, M2, M3 and M4.

The [33 P36 windows](../REVIEW_30/Windows.csv), [1,609 member checks](../REVIEW_30/ReviewChecks.csv), [Studio files](../REVIEW_30/StudioViews.csv) and [IFC register](../REVIEW_30/IFC.csv) are unchanged. Eight plate recording gaps remain open. No revised sizing has been applied to the queue. The independent 25% frame check has its own force basis. No new full-record, experimental or code acceptance is claimed.
