# Review 49 • M5 Kocaeli YX

[Workbook](Depth650_Review_49.xlsx) · [Word report](Depth650_Review_49.docx) · [Nine references](References.csv) · [All 34 groups](Coverage.csv) · [Flagged observations](Flagged.csv)

The 2.125–7.625 s interval on the L5R40 model has 2,359 accepted states and no relaxed steps. The 600 mm gross wall contains a 55 mm plate on storeys 1–5 and 36 mm above. M5 has no FVD. The original 18 numerical screens were within their limits. Nine of 15 references exceeded one. A new concurrent column comparison also exceeded one. The combined finding remains open.

## What controls

- **Column 985, storey 1.** The axial reference peaks at 1.31431 at 4.285 s. Five separate time samples at end I exceed the project biaxial interaction limit. The largest ratio of 1.06099 occurs at 4.345 s under 39,468.55 kN compression and simultaneous local moments 7,934.16 and 6,599.65 kNm. The member stream supplies 276 clocks on each of 900 ends. Moments at 2,083 additional clocks remain unavailable. See [column comparison](ColumnSummary.csv) and [all five governing states](ColumnFlags.csv).
- **Beam reinforcement.** The ratio of 11.7611 is steel strain divided by yield strain. Native probes recorded yield in 938 elements on 481 beams. The [replay](BeamCrosscheck.csv) isolates differences on beams 259, 279 and 813. For 20 elements on 16 beams the original far-corner request can miss an outer steel face. Keep these [probe gaps](ProbeGaps.csv) open. A sampled replay cannot restore every missing peak.
- **Coupling beam 592, storey 6.** The same 5,100.746 kN shear gives 1.149465 against the diagonal design reference and 1.000034 against hinge yield. The post-yield rotation screen is 0.349480. Preserve both reference checks.
- **Braces.** Twenty-four distinct braces appear across three above-one comparisons. Compression on 1367 supplies both compression ratios. The 0.959717 nominal tension value is a reference. The highest numerical screen is 0.786019 for simultaneous beam shear and torsion.
- **Wall and plate.** The controlling net concrete stress reference is 1.552166 at storey 8 and the combined plate reference is 1.367933 at storey 1. Whole-pier shear peaks at 0.682577 at storey 25. These values occur on different cuts. The shear share at one cut and instant cannot be assigned to the building.

Counts in the flagged table overlap across checks. Its rows are observations. Empty peak times mean the envelope did not retain the clock. The 1,700 mm column sensitivity at storeys 1–12 retains the old force histories and redistributes reinforcement. It leaves 154 cages below 1% steel if the original bars are kept. It does not predict the response of a resized building.

## Matched Gorkha comparison

At this review both original Trial 1 and L5R40 Gorkha XY windows were in progress. Their 41.785–49.285 s windows match. Changes include 56 beams and 110 pier cages. The common-bar model is a third assignment. Compare completed records only. The original Trial 1 console must remain open while its solver is active. Closing the Studio monitor is safe.

[Original YX evidence](../REVIEW_48/README.md) · [XY column study](../REVIEW_46/README.md) · [OpenSeesPy fibre selection](https://openseespydoc.readthedocs.io/en/latest/src/elementRecorder.html)

Research diagnostics only. No full-record or construction approval.
