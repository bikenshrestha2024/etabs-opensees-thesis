# Review 48 · M5 Kocaeli YX

**The L5R40 short interval completed.** All 18 numerical screens were within their limits. Nine reference comparisons exceeded unity. The result covers 2.125–7.625 s of the 29.99 s record. It cannot establish a full-record pass or qualify the separate Trial 1 variants.

[Excel](Depth650_Review_48.xlsx) · [Word](Depth650_Review_48.docx) · [Previous XY interval](../REVIEW_45/README.md) · [Verified archive](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial_L5R40_M5_Kocaeli_YX_ULS_1_864c72066002.zip)

The 600 mm gross wall uses 55 mm embedded steel on storeys 1–5 and 36 mm on storeys 6–25. M5 has no FVD. The solver accepted 2,359 states with 158 bisections and no tolerance relaxation. The energy check passed. The largest X and Y floor-edge drifts were 0.7652% and 0.7303%.

| Screen | Maximum use |
| --- | ---: |
| Brace tension | 0.95972 |
| Beam shear with concurrent torsion | 0.78602 |
| Whole pier shear | 0.68258 |
| Wall storey shear | 0.55642 |
| Column shear | 0.46071 |
| Steel plate shear | 0.35261 |
| Coupling hinge rotation after yield | 0.34948 |

The governing pier at storey 25 reached −21,128.81 kN at record time 3.6625 s. The 36 mm plate took 41.41% and the net reinforced concrete took 58.59%. The link share was zero at this cut and time only. The [375 cuts](L5Cuts.csv) use simultaneous signed forces. No fixed sharing fraction was applied.

The [governing member checks](L5Checks.csv) retain seven flags for beam steel strain, axial compression of columns, two coupling beam comparisons and three brace comparisons. [Wall and plate checks](L5CutSummary.csv) add two flagged comparisons, steel interaction at 1.36793 and net concrete stress at 1.55217. These peaks occur at different cuts. The [cumulative table](Impact.csv) identifies the event, axis and part. The [release ledger](L5Published.csv) adds only YX.

[Verification files](../../../../../../docs/validation/20261230_REVIEW48/README.md) · [Studio trial monitor](../../../../../../docs/source/components/ui/trial_runs.py.md)
