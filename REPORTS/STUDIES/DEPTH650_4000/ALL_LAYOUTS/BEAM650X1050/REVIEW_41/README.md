# Review 41 • M0 Kocaeli XY

[Excel](Depth650_Review_41.xlsx) · [Word](Depth650_Review_41.docx) · [27 new checks](NewChecks.csv) · [Release receipts](Receipts.csv) · [Verification](../../../../../../docs/validation/20261229_REVIEW41/README.md)

**The first Kocaeli XY window keeps storeys 1–5 as the priority for the 55 mm trial.** It raises the largest sampled plate interaction reference from 1.90237 to 1.92890 in the 36 mm history. Applying the same forces to the lower-five trial gives 0.96443. The available sampled interaction references above storey 5 remain within 1. The three matched M5 building models still need to show how changing stiffness and mass redistributes those forces.

## What changed

The 43 completed windows include two earlier Loma Prieta windows. M0 Kocaeli XY covers 2.125–9.625 s. Its 3,074 accepted states include the initial state. The solver recovered all 73 failed attempts by subdividing the time step and retained the 1e−7 tolerance. Peak storey drifts were 0.58057% X and 0.71728% Y.

| M0 Kocaeli XY quantity | Value | Interpretation |
| --- | ---: | --- |
| Highest of 17 applicable screens | 0.789964 | Beam 644 shear and torsion |
| Whole-pier screen | 0.718235 | Storey 2, Y12_Z4-8_X6-12@4, 8.840 s |
| Plate shear screen | 0.352893 | In-plane steel shear |
| Plate interaction reference | 1.928903 | Storey 1, X6_Z0-2.5_X6-8@0, 4.365 s |
| Peak beam bar strain divided by yield strain | 12.0012 | First yield was reached in 641 of 750 beams. Check cyclic deformations separately. |

Seven references exceeded 1. One RC bar check lacks data. Braces and dampers are absent from M0. The only over-limit screen in the reviewed P36 collection remains **M5 Gorkha XY at 1.051821**. Its exact plate and concrete split at 47.4575 s is unavailable.

## Which forces were simultaneous

At the M0 governing whole-pier instant, 10,240.412 kN of steel shear plus 11,992.159 kN of concrete shear and zero link shear gives 22,232.571 kN. The steel fraction there was 46.06%. It varies with time and location. The ledger records signed concurrent forces at each cut's peak total shear. The separate plate interaction estimates use 376 sampled states. Across all 43 windows, 35 have six plate channels. Two have the three channels needed for the interaction reference and six have only plate shear. This gives 37 windows with sampled interaction data. Keep missing values and the eight early recorder notes in the record.

## How to use the results

Studio tab 12 reads the 1,911 reviewed history checks. Tab 15 reads 3,163 sizing rows. Tab 16 combines the [prior floor table](../REVIEW_40/CaseStoreys.csv) with [25 new storey envelopes](KocaeliXY.csv). The 28 IFC hashes carry forward unchanged. The isolated M5 study compares 36 mm throughout, 55 mm on storeys 1–5 with 36 mm above, and 55 mm throughout on matching revised frames. The M0 history belongs to the older P36 building. These are short-window thesis diagnostics. No new section is approved by this review.
