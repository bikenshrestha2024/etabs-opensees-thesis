# M5 Gorkha XY member comparison

Studio identifies the separate B21 worker by its job and the live parent and child processes in the launch record. Only a matching background launch clears the terminal warning. Closing this monitor has no effect on a verified B21 worker.

[Reader and panel](../../../../components/ui/trial_gorkha.py) · [Trial monitor](trial_runs.py.md) · [Tests](../../../../tests/test_trial_runs.py)

Choose **M5 Gorkha XY · All members** in Live NLTHA trials or use the command below from the project.

```
python -m components.ui.trial_runs <outputs folder> --gui --gorkha
```

The columns retain B21, Trial 1 common, Trial 1 original and L5R40 before and after the interval. The optional `OutriggerBeams/B21/Progress.json` supplies a short status and message even while the isolated worker waits for resources. The L5R40 hold reads the separate `Study42/Trials/PAUSE_STARTS` marker. Opening and closing this tab leaves both queues and all workers alone.

**Built · Awaiting setup** shows the model before modal analysis or preparation of a run card. The reader checks the B21 model, configuration and design table hashes, reads receiver and brace sizes from the mesh, and matches the 74 changed zones on 26 beams against the actual mapped stirrup pitches. Unplated wall openings supply coupling beam dimensions. FVD absence comes from the built inventory. When a prepared or active run folder appears, its verified assignments take priority over the preview. All response cells remain pending until records exist.

| View | What it shows |
| --- | --- |
| Common time | The absolute peak of each recorded component through the shortest available elapsed history. Pending trials are excluded. A new trial can move the comparison time back. |
| Latest per trial | Each trial through its last complete saved sample. The times can differ. |
| Assigned sizes | Verified model sections, distinct member counts per storey and the number of 950 × 1150 receiver zones at storey 25 with links at 75 mm. A zone count can differ from the beam count. |
| Completed checks | The largest available ratio for each project check, including the governing member and storey. **Member checks** opens this view from the M5 tab. An interval completion alone does not show that the requirements are met. |

In the first two views select a family to expand all saved member IDs. Frame peaks take the largest absolute component across recorded ends and segments for the physical member. Shear wall rows use pier cuts for shear and shell tags for strain. Plate readings use pier cuts. Ordered values in each result cell give the peak, member or cut, and elapsed seconds. Click a row to read long cells below the table. FVD shows as absent only after the M5 inputs have been checked.

The background reader verifies the [trial inputs](trial_sizes.py.md), the M5 Gorkha XY ULS plan and both motion digests. It reads only whole rows from the 0.02 s member history. It checks the recorder inventory and sample sequence and retains extrema in memory. Peaks can fall between samples. Different maxima need not be simultaneous. Do not combine them into an interaction ratio.

In **Completed checks**, **All** gives the governing ratio for each check. Selecting a family shows the largest available segment ratio for every recorded combination of storey, member and check. A row missing from one completed trial is shown as unavailable. Click a row to read the full check name below the table.

Completed checks require a finished 7.5 s diagnostic interval and matching receipt hashes. The [detailed M5 reader](../../docs/validation/20261230_OUTRIGGER_BEAMS/brace21_checks.py.md) uses native core strain envelopes, matched sections and signed wall cuts for 33 checks. **OVER** flags a numerical screen above unity. **Review** flags a separate reference above unity. Missing evidence stays pending or unavailable. Use Refresh to retry a deferred read. These short windows cannot establish full-record performance.

## Review 50

Pair Excel and Pair Word identify the 41.785–49.285 s Gorkha XY comparison by both closed receipts, the two model identities and the indexed Review 50 hashes. B21 and common Trial 1 remain independent. A missing or changed file blocks opening.

## Review 52

The M5 panel keeps the original Trial 1 and L5R40 comparison in Review 50. The B21 buttons open its own indexed Excel and Word reports. A matching common reinforcement run is needed to isolate the effects of the B21 brace and link changes.

Choose **Completed checks** and **All** for the 38 indexed rows per reviewed M5 variant. The table includes sampled column interaction and missing checks. Family filters retain detailed recorder comparisons by member and storey. A missing Trial 1 common result stays separate from the original reinforcement result.

## Trial 3 receipt line

The window **Earlier trials** of the member review shows **T3 final receipts** alongside the B21 note whenever the separate Trial 3 folder exists. The queue header is a saved snapshot and may lag when the controller is offline. A missing receipt leaves the run state unknown. A failure marker or inconsistent receipt excludes that job from the count.

The seven jobs and identities come from the [Review 57 register](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_57/T3_Inputs57.csv). The [local report reader](trial_t3_reports.py.md) checks the final receipts independently of the queue. **Local reports** counts matching cards and check tables with Excel and Word files present. Studio checks Office contents when opened. Reports recovered separately for a numbered review are outside this count. Receipt and file counts do not establish member acceptance.

Refresh reuses unchanged receipt checks and leaves all queue files, holds and histories untouched. [Synthetic tests](../../../../tests/test_trial_t3_progress.py) exercise independent completion, missing reports, changes and failure markers.
