# Review 32   |   29 December 2026

[Workbook](Depth650_Review_32.xlsx) · [Engineering note](Depth650_Review_32.docx) · [Sizing method](../../../../../../tools/preview50_sizing/README.md) · [Trial F IFC files](../../../../../../docs/validation/20261229_REVIEW32/TrialF_IFC.zip) · [Verification](../../../../../../docs/validation/20261229_REVIEW32/README.md)

**Trial F cleared the selected frame checks on saved forces for M0, M1, M5 and M6.** No full structural pass is established. The single Preview50 controller finished M6 and continued with M2. M2 through M4 await complete force sets.

| Item | What the data show |
|---|---|
| [Seven schedules](Summary.csv) | Only F had zero flags across all four available layouts. Counts refer to checks and can overlap. |
| [Critical locations](Checks.csv) | M1 beam 402 middle link ratio 0.999804. M0 beam 310 start flexure and torsion ratio 0.999272. Minimum non-roof joint ratio 1.21156 at M0 node 1322 about X. |
| [Changed beam zones](TrialF.csv) | 184 zones on 66 beams. The 56 potential receiving lines have a common trial section of 1,250 × 1,250 mm, including in layouts without a brace. |
| [Original combinations](Inputs.csv) | 49 per layout, with 25 action groups after pairing. [Method peaks](Peaks.csv) retain case names. [Exceedances](Flags.csv) include rejected alternatives. |
| [M6 spectra](PreviewMRSM.csv) | Independent 96-mode ULS mass coverage 94.937% X and 93.210% Y. Peak drifts 0.552% X and 0.663% Y. SLS 0.108% X and 0.133% Y. [Static checks](PreviewESM.csv) and [combination factors](PreviewCombinationScale.csv) have separate bases. |
| [Wall lines](WallLines.csv) | 3,600 face records, 48 independent MRSM sources. M5 storey 2 line P2.1 upper face 9,671.69 kN, lower face 8,882.55 kN. No simultaneous component demand is inferred. |
| [Studio tab 15](Sizing.csv) | 2,319 versioned rows. Filter by model, layout, method, member and result. Trial F rows carry the original Preview50 force digest. Amber comparisons and unavailable results remain open. [Original evidence](../REVIEW_30/README.md) stays separate. |
| [Revit coordination](RevitMapping.csv) | One IFC per layout with 66 beam IDs each. Match layout and tag or use GlobalId. The IFCs include revised beam solids, separate steel and concrete, CHS and FVD assignments. No rebar solids, native RVT changes or clash approval. |
| [Matching tests](MatchedJobs.csv) | Fourteen held candidate tests, priority M5 Gorkha XY. [Queue](Queue.csv) separates saved-force progress from rebuilt and nonlinear status. |

### Decision

The P36 Gorkha XY comparison remains **1.051821** at the storey 2 lower face (+4 m, 47.4575 s). The corrected elastic extraction does not close this nonlinear question. Keep P36 at 36 mm throughout its historical suite and preserve Taper17. Preview50 uses 55, 55, 50, 45 and 40 mm on floors 1–5, then 36 mm. The 335 MPa case was a plate yield sensitivity only.

Keep Trial F separate from live jobs. Its geometry changes self-weight, beam zones, effective lengths and stiffness. Rebuild and check gravity, stability, spectrum scaling, frame contribution, force transfer, connection detailing, cage fit and nonlinear response before selection. A qualified structural engineer must review assumptions and detailing before any implementation.
