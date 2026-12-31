# Trial 3 • M0 Loma Prieta XY and concrete confinement in M0–M6

**The M0 report is available.** This is the 5.500 s ULS interval from 4.355 to 9.855 s of the motion. It does not establish full-record performance. All 18 project screens stayed within their limits. Six of seven separate references exceeded one. Member acceptance remains open.

[Reviewed Word report](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_60/Depth650_Review_60_M0_Loma-Prieta_XY.docx) · [Original Excel workbook](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_60/Depth650_Review_60_M0_Loma-Prieta_XY.xlsx) · [Tables](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_60) · [Archived outputs](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial_OutriggerBeamsT3_M0_Loma-Prieta_XY_ULS_1_df4cf7769477.zip) · [Archive receipt](ArchiveM0.json)

## Why Studio showed a completed interval with no report

The solver writes its completion record. A separate controller collects the exit and generates the report. Windows denied the replacement of Queue.json at 05:39:29 on 31 December 2026, Nepal time. The controller exited. M0 finished later at 06:36:45. Neither the stale count of four completed cases nor the missing Office files indicated a failed M0 calculation. [Review 59](../20261231_REVIEW59/README.md) documents the timing. The exact cause of the access denial remains unknown.

The offline recovery checked identity, instrument coverage, signed forces, completion and the design checksum. It rebuilt the missing linear results table and generated the native report in a fresh directory. The reviewed Word copy adds the findings below. The workbook is byte-identical to the recovered one. A separate Studio line checks completion receipts and local reports independently of controller status. The original controller snapshot remains intact.

For subsequent controller launches, the shared queue writer retries Windows access and sharing errors up to five times after the initial attempt. On persistent contention with owned workers, it leaves the last snapshot in place, logs the problem and withholds new starts for that cycle. A worker remains owned until the controller collects its exit. With no owned worker a persistent error is surfaced. Other errors propagate immediately. A disposable Windows file test reproduced error 5 with an open reader. The last snapshot survived, a later replacement succeeded after the reader closed and the completion was collected. This test demonstrates a possible mechanism without identifying the original file holder. No controller was restarted for this review.

## What the records show

| Measurement | Result | Coverage |
|---|---:|---|
| Peak drift X / Y | 0.8093% / 0.9416% | Storeys 16 and 21 |
| Whole pier shear screen | 0.61403 | Storey 6. Plate share at this instant was 31.65% |
| Plate interaction reference | 1.35544 | Six of 375 cuts over one, highest at storey 1 |
| Net RC shear stress reference | 1.64326 | 55 cuts at or above one, highest at storey 2 |
| Coupling hinge rotation | 7.751 mrad | 35 mrad plateau onset, 82 shear hinges yielded |
| Reduced diagonal shear / sampled combined reference | 1.14945 / 1.45359 | Beams 832 and 715 respectively, 85 of 100 above each reference |
| Column axial force with biaxial moments | 1.35663 | Column 193 at storey 25, end J. Eight ends over one |
| Beam shear including torsion | 0.76826 | Beam 810 at storey 5. Storey 13 reached 0.68919 and storey 25 reached 0.66739 |

The initial state and 2,257 accepted steps include 57 bisections. The tolerance remained 10⁻⁷ m. All 375 signed cuts balance at 2,258 states under the assumed composite action. The absolute shear imbalance was below 1.5 × 10⁻¹¹ kN. The sampled automatic plate reference of 1.35497 differs from the all-state maximum. The coupling shear reference of 1.0000217 appears as 1.000 in the rounded display. Check M0Peaks60.csv for the 25 full-precision comparisons. The additional section checks use different criteria and are reported separately.

Only 276 sampled frames have simultaneous end moments and torsion. Dynamic joint histories are unavailable. M0 has no braces or dampers. No hardware demand is inferred from other layouts. See [frame methods](Methods60.md), [M4](../20261231_REVIEW58/README.md) and [M2, M5 and M6](../20261231_REVIEW59/README.md).

## Concrete assignments

All seven prepared models specify confined cores and wall ends. The five completed records checked here agree. M1 and M3 use input evidence only in this edition. M45 is the specified grade. Concrete04 core peaks span 38.91–58.22 MPa in beams and 56.41–62.64 MPa in columns. Wall end peaks span 51.37–62.13 MPa. Cover and web concrete retain the unconfined 36 MPa material. Coupling beams have a shear hinge without a separate confined core. Nominal section comparisons retain their own strength definitions.

No sampled confined region reached its peak strain. Beam cover passed peak strain in each completed window. The assumed perimeter restraint exceeds scheduled bar count in 26 beam schedules and in boundary zones of the two- and four-metre piers. The 682 affected beam zones are identified in BeamRestraint60.csv. Review actual restraint before relying on these strengths. See [confinement methods and limitations](MethodsConfinement60.md). [Review 57](../20261230_REVIEW57/README.md) identifies the two Studio and Revit exchanges. The M0 model and configuration checksums match all three exports. This is file verification only.

## Reproduction from the repository root

Use Python 3.12 with assertions enabled. Run verify60.py for the offline checks. The other programs require the original local evidence. Retain completed reports and never rerun recovery for an existing report.

| Program | Purpose |
|---|---|
| [verify60.py](verify60.py) | Check the published tables, Office files, archive receipt and evidence index |
| [recover60.py](recover60.py) | Restore a missing native report from verified completed output only |
| [confinement60.py](confinement60.py) | Rebuild curve parameters and reconcile installed materials |
| [members60.py](members60.py) | Check sampled column and beam forces |
| [cuts60.py](cuts60.py) | Compute signed wall and coupling beam checks |
| [review60.py](review60.py) | Assemble the reviewed document, workbook and full-precision tables |
| [stage60.py](stage60.py) | Prepare the public M0 archive, omitting private inputs and direct motion channels |
