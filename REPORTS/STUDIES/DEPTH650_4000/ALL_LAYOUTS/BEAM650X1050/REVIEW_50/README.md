# M5 Gorkha XY · Review 50

[Excel comparison](Depth650_Review_50.xlsx) · [Word report](Depth650_Review_50.docx) · [All 38 checks](PairChecks.csv) · [Data and verification](../../../../../../docs/validation/20261230_REVIEW50/README.md)

Both models cleared the 18 numerical screens for 41.785–49.285 s. Each still has **11 references above one** including the separate sampled column interaction, **three coverage gaps** and no FVD. Neither result supports an all-member pass. M5 provides no direct damper sizing evidence.

| Measure | L5R40 | Original Trial 1 |
| --- | ---: | ---: |
| Accepted states | 3,131 | 3,133 |
| Relaxed steps | 0 | 0 |
| Peak Y edge drift | 0.8862% | 0.8846% |
| Whole pier shear | 0.74023 | 0.72614 |
| Plate in-plane shear | 0.32192 | 0.31190 |
| Plate interaction reference | 1.36431 | 1.36403 |
| Column 1009 I interaction reference | 1.29823 | 1.02667 |
| Columns with sampled flags | 6 | 2 |
| Beam 287 yield reference | 11.58320 | 17.50670 |
| Storey 13 peak downward projection | 2,573.35 kN | 2,652.79 kN |
| Storey 25 peak downward projection | 1,003.19 kN | 1,308.35 kN |

The smaller receivers coincide with lower column interaction and higher beam strain. The two models differ in 56 beams, 168 beam zones and 110 pier cages. Both retain a 600 mm gross wall with 55 mm plates at storeys 1–5 and 36 mm above, 1,300 mm square columns, 600 × 1,500 mm coupling beams and CHS 406.4 × 20 mm braces. The comparison excludes the common-bar variant and B21.

## Where to look

- [Simultaneous cuts](PairedCuts.csv) show both responses at the two critical instants. On storey 6 the steel carries 41.45% of shear at the L5 peak and 41.36% at the original Trial 1 peak. These fractions apply only to the listed section and time under ideal bond. Plate interaction governs at the base. [All 375 L5 cuts](L5Cuts.csv) retain separate peak clocks.
- [Brace forces](BracePairs.csv) use both legs at one instant. [Receiver actions](ReceiverActions.csv) use the separately identified sampled instant. The nominal projection alone cannot establish joint equilibrium.
- [Column flags](ColumnFlags.csv) retain all 74 exceedances. The [summary](ColumnSummary.csv) counts missing paired moments and native peak gaps. [GorkhaXY.json](GorkhaXY.json) includes the run identities, changed cages and 20 L5 side-bar probe risks. The original storey 13 elastic flags at 287, 295, 321 and 331 remain open.
- [Impact](Impact.csv) retains Review 48 and adds only 34 rows for M5 L5R40 Gorkha XY part 1. That register excludes the separate sampled column comparison and the three gaps. Studio's progress view retains the [six existing review bindings](../T1_INTERACTION/ClosedRuns.csv). The paired report buttons verify both original run receipts.
- [L5 release receipt](L5Published.csv) records the archival URL, byte count and hashes. The other 130 L5 windows have no published result in this review. Prior Kocaeli, P36, common-bar and isolated-device evidence remains separate.

This research comparison covers a short window. Full-record response and dynamic joints remain unverified. The model uses rigid transfer at assigned nodes and shared in-plane motion. No assignments, hold files or device values changed.
