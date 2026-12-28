# M0–M6 | Which checks changed?

**Decision — hold nonlinear earthquake runs.** The MRSM numerical error is resolved for the saved M45, 550 × 1,000 mm, CHS 406.4 × 20 mm, 36 mm plate study, schedule 20261226_235303. Common reinforcement and connection studies below reuse its saved actions. The resized frames and projecting cages are separate alternatives. No revised configuration has passed an integrated analysis. The openings stay fixed. Foundation design is outside this review.

[Word report](../../../REPORTS/STUDIES/P36_Hierarchy_235303/ALL_LAYOUTS/HIERARCHY/20261227_235303/Hierarchy.docx) · [PDF](../../../REPORTS/STUDIES/P36_Hierarchy_235303/ALL_LAYOUTS/HIERARCHY/20261227_235303/Hierarchy.pdf) · [Excel](../../../REPORTS/STUDIES/P36_Hierarchy_235303/ALL_LAYOUTS/HIERARCHY/20261227_235303/Hierarchy.xlsx) · [Codes and clauses](Codes.md) · [Literature](Literature/README.md)

| Evidence | Outcome |
|---|---|
| [14 new spectrum runs](SpectrumReview/README.md) | All 84 cases balance independently. Peak relevant modal error fell from 0.409171% to 0.00005324%. Maximum corrected CQC error is 0.000001415%. |
| [Uniform frames](Uniform/README.md) | 343 saved folders, 11 width/strength and eight depth trials. [Trace all 158 earlier flags](Uniform/Recheck.csv). Fixed forces permit uniform 850 and 900 mm trials with larger columns. The larger frame adds weight, changes stiffness and reduces brace space. |
| [Pin, steel receiver and collector](Ends/README.md) | 296 legs and 142 heads. The 92 mm eye sensitivity improves the static fit. Elastic sharing exceeds the assumed distribution. The original girder and RC development remain open. |
| [Connection clashes](Ends/Widths.csv) | Dropping the band clears 334 column and 40 wall crossings only for the initial depth check. At 850 and 900 mm, 96 legs lose axial space and all 296 untrimmed returns conflict. Cutting the collar invalidates its section check. |
| [Boundary and coupling reinforcement](Bars/README.md) | Smaller lower cages stay below 4% on both original gross and net wall area. The projecting trial clears nominal gaps and roof terminations, with unresolved tolerances and confinement. All 700 local short-pier classifications remain open. |
| [P36 interface](Plate/README.md) | Even idealised paired collectors give a peak individual index of 1.725 at the upper steel load. Determine the expected concrete strength and validate slip, buckling, separation and concrete resistance. |
| [Eight bidirectional pairs](Inputs/Windows.csv) | Both input peaks lie inside each of 56 planned windows. Loma Prieta has a one-sample mismatch. No response peaks are claimed. |

## What to change together

Develop the receiver, adjacent member reinforcement and collector path in the same physical geometry. The 900 mm beam trial, projecting wall ends and pin changes cannot be overlaid without checking interfaces, added weight, displaced material, stiffness, diaphragm actions and clear lengths. Confirm the system classification, anchorage and independent structural review. Rebuild gravity, P-Delta, layout-specific periods, ESM, MRSM and design envelopes before releasing a new bar schedule. Keep beam dimensions uniform and vary bars with demand. Retain the separate Annex B and IS results.

Use the [input verifier](Inputs/plan.py) with the project interpreter from the repository root and arguments `<study> <output.csv>`. It checks the registered hashes and PGA instants only. Resolve Loma Prieta component timing against the original records before trimming or padding. Run history-preserving paired trials after clearance. A cold start at a peak omits yielding and damper state accumulated before it. Examine the post-peak response too. Northridge has component peaks at 4.08 and 3.94 seconds within 2.68–9.18 seconds. Release its full 39.96 seconds only after all required checks pass. Physical FVD qualification remains open.

## Software and reproduction

Start with the same local study directory and Conda environment. Each subfolder describes its inputs. Use copies for regenerating CSV files. Solver archives, third-party PDFs, external motion records and the Revit project are kept local. Verify the project after checkout against [the saved input register](../20261227_JOINTS_AND_PILOT/Cages/Sources.csv). The [shared GUI and both Studio projects](../20261227_JOINTS_AND_PILOT/index.html) link to this review. Earlier sections are historical trials.

The seven IFCs describe the saved structural axes, including the displaced concrete volume. Revit 2027 opened M6 and matched all 2,212 expected member IDs. The other six have export checks only. The baseline has no trial gussets, cages or connectors. The report does not claim a completed fabrication clash check. Use `python -m components.ui.common_revit <study>` to generate the IFCs and `python -m components.ui.revit406 <study> M6` for the local review bridge on a compatible installation.
