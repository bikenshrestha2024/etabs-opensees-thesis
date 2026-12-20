# X-bay comparison page

From the checkout root, substitute the actual path to the private Load_Path folder.

```text
python -B -m tools.kobe_recovery.m6_x_report One_Metre/M6_Edge_Kobe/Load_Path
python -B -m unittest discover -s tests -p test_m6_x_report.py
```

The standard-library command replaces only `Step_Trials/Direct/X_Bay_Comparison.html`. The existing `Level_Layout.html` must be alongside it. Optional links point to the local Kobe Word report and workbook when both paths resolve to their own files. The page works offline except for the two literature links.

`XBayCheck/Bays/Screen6` must contain a completed Kobe screen. Without a `Suite6/Receipt.json`, the page shows only Kobe. Rerun when Suite6 finishes. Before writing, the reader checks the CSV digests, registered component hashes, coverage, suite clocks, 40 distinct device tags per case, force and travel maxima, basis and solver agreement and duplicate nominal Kobe responses. It relies on the supplied receipts for the underlying model and assumes the published M6 bay definitions.

Nominal rankings use the largest X drift across both component orientations. The six-record mean averages each record’s larger X drift. Gorkha needs provenance review. Loma Prieta ends at the shorter component. Neither enters the main ranking. The Kobe device screen uses all three coefficients, the larger of observed force and the 115% coefficient applied to peak piston speed, and the largest travel plus 10 mm. These are elastic tower comparisons with nonlinear Maxwell dampers. No live tower history is read and no design acceptance follows.
