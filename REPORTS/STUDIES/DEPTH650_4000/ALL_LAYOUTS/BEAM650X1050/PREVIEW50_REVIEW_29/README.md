# Preview50 M0 recovery and the M5 Gorkha XY wall

[Excel workbook](Preview50_M0_M5_Review_29.xlsx) · [Word report](Preview50_M0_M5_Review_29.docx) · [Source evidence and verifier](../../../../../../docs/validation/20261229_PREVIEW29/README.md) · [31-window baseline](../TAPER17_REVIEW_28/README.md)

**M0 has completed all 13 isolated elastic stages. Keep the existing P36 earthquake series unchanged.** This review supersedes the pending M0 combination status in review 28. The first attempt remains in the evidence. Each record belongs to the model that produced it.

## M0 modal recovery

| Calculation | Modes | X mass | Y mass | Evidence |
| --- | ---: | ---: | ---: | --- |
| First ULS combination attempt | 48 | 93.898% | 89.993% | Y below 90% |
| Retried ULS combinations | 96 | 95.291% | 93.130% | 16 combinations verified |
| SLS combinations | 48 | 94.120% | 93.147% | 8 combinations verified |
| ULS building response | 96 | 95.294% | 93.129% | Peak drift X 0.5480% and Y 0.6820% |
| SLS building response | 96 | 95.412% | 93.383% | Peak drift X 0.1074% and Y 0.1345% |

The retry retained the original ESM values and reran the missing MRSM combinations. Check [mass and period](M0Mass.csv), [combination force scaling](M0Scale.csv), [building cases](M0Spectra.csv), [all storeys](M0Stories.csv), [24 combination receipts](M0Combinations.csv) and [792 reaction rows](M0Supports.csv). Each case has 32 physical support entries and one independent global resultant. Component envelopes cannot be summed to reconstruct a simultaneous response.

The combination and building paths have separate numerical bases. In particular the combination path includes a residual term. [NBC 105:2025 §§7.3–7.5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=63) governs participating mass and force scaling. Drift and displacement retain a scale factor of one under §7.5. Native ETABS correspondence, design checks and nonlinear performance remain open.

## M5 Gorkha XY at storey 2

P36 pier Y12_Z4-8_X6-12 at z = 4 m reaches 32,558.541 kN at 47.4575 s. The project whole-pier comparison is 1.3 × 32,558.541 / 40,240.8 = **1.051821**. The 1.3 factor is used as a project screen on this window. It does not establish the applicable suite statistic or composite system classification. The recorded maximum direct plate shear gives only 0.420799 against that same resistance. A simultaneous plate interaction of 1.129374 at 47.445 s warrants follow-up even without using the whole-pier factor.

The synchronized steel and RC split was missing at the exact total peak. At that instant, the signed plate maximum limits the steel fraction to 52.01% and the sum of the RC nodal maxima gives a lower limit of 47.20%. Net unamplified RC stress lies between 5.772 and 6.350 MPa. Both ends exceed the separate 4.159 MPa [RC reference in NBC Annex A §5.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=100). Reassess the section and interface. Do not derive bar requirements by extrapolation above the ceiling.

[Thickness sensitivity](M5GaugeChecks.csv) shows that 55 mm at 345 MPa gives 0.688464 for whole-pier shear and at most 0.688624 for in-plane plate interaction under fixed P36 forces. A 335 MPa sensitivity raises those comparisons to 0.709016 and 0.711502. Verify grade by thickness. The [window bounds](WindowBounds.csv) and [floor bounds](FloorBounds.csv) cover 25 windows with axial force, moment and shear. Six other windows retain shear only. The 51 upper bounds above one at storey 1 for 345 MPa require simultaneous checks. A bound above one does not demonstrate an exceedance. The minimum integer thickness columns are arithmetic sensitivities to independent extrema in the complete subset, with a 36 mm floor. They are unsuitable for direct specification.

The [layout snapshot](LayoutQueue.csv) records five of 13 M1 stages. After gravity, load path and initial P–Δ, [16 ULS combinations](M1Combinations.csv) cleared the mass threshold with 95.28865% X and 93.19983% Y at 96 modes. The ULS Rayleigh check also completed. Building MRSM, SLS and design verification remain open. The remaining order is M5, M6, M2, M3, M4 after M1. Before promoting any candidate, confirm its own Gorkha XY response, other motions and directions, detailing, plate stability, boundary elements, openings, connections and force transfer. The supplementary [AISC 341-22 H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=179) requires a system applicability review. [Wang et al. (2024)](https://doi.org/10.3390/buildings14071972) provides experimental context for encased steel plate shear walls. This study does not verify the actual project interface.
