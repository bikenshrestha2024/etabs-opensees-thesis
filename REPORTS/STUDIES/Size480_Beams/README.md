# Size480 · common beam redesign

> Older braces: these results used SHS 400 × 400 × 16. The current common braces are SHS 350 × 350 × 20. [Same checks on the current sections](../../../docs/validation/20261225_SHS350x20_SIZES/README.md#same-sections-for-codex-and-claude).

**The proposed reinforcement clears the calculated strength checks for all seven layouts.** Physical hook placement, confinement continuity, couplers, cover and clearances need a drawing review. The proposal is separate from the [original frame result](../Size480_Frame25/README.md). It does not authorise construction or nonlinear analysis.

| Layout | ESM ULS | MRSM ULS | ESM SLS | MRSM SLS | Independent 25% | 25% with P–Δ | Min ΣMc/ΣMb | Wall ends needing local hoops* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M0 | .975 | .864 | .977 | .902 | .874 | .975 | 1.220 | 68 |
| M1 | .913 | .821 | .926 | .877 | .924 | .976 | 1.641 | 112 |
| M2 | .976 | .865 | .977 | .903 | .875 | .976 | 1.222 | 68 |
| M3 | .910 | .821 | .930 | .888 | .922 | .977 | 1.722 | 104 |
| M4 | .954 | .853 | .966 | .903 | .885 | .977 | 1.583 | 66 |
| M5 | .912 | .824 | .933 | .892 | .932 | .980 | 1.890 | 36 |
| M6 | .955 | .854 | .966 | .905 | .887 | .980 | 1.650 | 34 |

Values through the 25% P–Δ column are maximum beam ratios, limit 1. Non-roof moment hierarchy must exceed 1.2. The ULS ESM results are comparisons for the 95 m tower. MRSM is the primary dynamic check. Use the unrounded values in [Summary.csv](Summary.csv).

\* Local hoop proposals identify missing confinement records, counted separately in each layout. The 250 wall ends per layout must all be checked against the actual boundary and opening details.

## What changed

The [750-beam schedule](Schedule.csv) uses Fe500 D25 bars symmetrically on top and bottom in 480 × 1000 mm M45 beams. Each face has four through eight bars in one layer, or ten or twelve in two equal layers. The same location has the same bars across M0–M6. Beam 342, previously governing M1 at 1.695, now has eight D25 per face. Its M1 ratio including independent second-order effects is 0.858. The highest new beam ratio is 0.97999 in M5 beam 596.

- [Beam checks](BeamChecks.csv) cover 33,250 grouped demands using saved intact actions and new independent OpenSees results. No Annex B magnification is included.
- [Joint checks](Joints.csv) cover 6,300 directions. In each layout 144 directions require calculated horizontal steel beyond concrete strength. Continue the scheduled special hoops through the joints. The public table identifies joints by layout, storey, axis and beam IDs. Node tags stay in the local copy.
- [Columns](Columns.csv) retain the individual saved cages. M2 column 985 is close to the limit at 0.9974 axial–biaxial interaction.
- [Anchorage](Anchorage.csv) and [wall seats](WallEnds.csv) record length and area checks. Local hoop options are proposals. Check actual cage interference, bends, slab engagement, beam-column and wall force transfer, approved couplers and site tolerances before adoption.
- [Building P–Δ](BuildingPD.csv) verifies 224 intact case summaries from 5,600 saved storey results. Maximum initial amplification was 1.02234. [Independent P–Δ](FramePD.csv) includes 112 signed sensitivity solutions. Peak θ was 0.16363 in M6. Review this gravity redistribution sensitivity explicitly before treating the independent model as a stability verification.

[Method, clauses and launch instructions](../../../docs/source/components/nbc105/size480_beams.py.md) · [HTML dashboard for local viewing](Beam480.html)
