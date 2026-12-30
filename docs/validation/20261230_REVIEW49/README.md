# M5 interval review and Gorkha comparison

[Review 49](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_49/README.md) covers the existing L5R40 Kocaeli YX window. The nine groups above one overlap at the same members. The concurrent sampled column interaction is a separate diagnostic. Retain the deformation checks, yield references and fixed-force sizing sensitivity as distinct quantities.

## Reproduce the review

Use the project Python 3.12 environment in the checkout. The first command uses the published evidence. The second also requires the original outputs. Neither command launches OpenSees.

```powershell
python -B docs/validation/20261230_REVIEW49/verify49.py
python -B docs/validation/20261230_REVIEW49/verify49.py --raw
```

The original histories and YX archive receipt remain in Review 48. The audit joins all 39,409 member observations to their check definitions and checks the 375 signed wall cuts separately. The two compressed ledgers capture only the additional evidence for replay. The column module checks sampled N and both local moments against the actual cages and reuses the pinned Review 46 interaction routines. [Column sources](Columns/Sources.csv) lists their provenance. The independent envelopes establish sampling gaps, so they never supply a simultaneous force tuple.

To regenerate the Office files, run [build49.py](Office/build49.py) from a clean staging folder with the absolute paths to the Review 48 and 49 report folders. Run [workbook49.mjs](Office/workbook49.mjs) in the staging environment with the workbook library available. Then use [verify_office49.py](Office/verify_office49.py) with the final report folder and regenerated data49.json. The Studio reader checks indexed trial files against hashes from [sources49.py](sources49.py). [Member checks](../../source/components/ui/trial_review.py.md) explains the filters.

## Recorder coverage

The original corner requests reach the nearest bar of the selected material. At 20 storey 13 elements, a side bar can be closer than the main reinforcement face. The [target ledger](Audit/ProbeTargets.csv) lists 320 distinct fibre queries covering the eight outer vertices at each of two end sections. Positions use local metres. Each material tag, fibre and element belongs to this specific model. Rebuild the mapping for different schedules before any future instrumentation. The current workers and historical extrema are unchanged. [OpenSeesPy element and fibre recorders](https://openseespydoc.readthedocs.io/en/latest/src/elementRecorder.html)

## Gorkha XY

[Comparison and verification commands](Compare/README.md) require both original completion receipts. The first Trial 1 reinforcement version differs from the later common bars. The initial input record is [Pending.json](Compare/Pending.json). The combined routine also checks both sampled column histories before it publishes local comparison tables. Its output belongs to a subsequent review and must be kept separate from the Kocaeli findings.
