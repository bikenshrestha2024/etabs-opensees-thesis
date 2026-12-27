# Beam 800 × 1,050 mm · 4.00 m floor to floor

**Research hold · M0, M1, M3, M5 · no FVDs.** M0 has no braces. M1, M3 and M5 have 20, 56 and 112 conventional CHS legs. The four models include the proposed receiver weights. The OpenSees brace still transfers load at the beam work point. It does not model the proposed sleeve, bearing, bypass or local stud force–slip law. No changes to foundations or openings. No earthquake histories released.

[Supplier evidence](Review/ProductManuals.md) · [Weight breakdown](Review/ReceiverLedger.csv) · [Supplier return](Review/SupplierReturn.csv) · [Frame](Frame/README.md) · [Wall](Plate/README.md) · [Connections](Ends/README.md)

## Did increasing the storey height clear the beam flags?

**No.** [Same eight ends](Frame/Common/EightZones.csv) under the capped nominal upper reaction, with [both crossing directions](Frame/Corner25/YieldCap/CornerEnvelope.csv) rechecked after detailing. The limit was 4.000 MPa throughout.

| Comparison | Maximum shear stress, MPa | Eight original flags |
|---|---:|---|
| 3.80 m and 800 × 1,000 mm | 4.2033 | 8 remain |
| Reuse former equivalent shear with 924 mm effective depth in place of 874 mm | 3.9758 | 0 at frozen forces only |
| 4.00 m, 800 × 1,050 mm, new forces and prior crossing order | 4.0553 | 8 remain |
| Same 4.00 m model after reordering bars and upgrading links | 3.9826 | 0 under this assumption |

The last row includes the other eight crossing ends. The controlling end changes. Recalculated actions add 0.0794–0.0829 MPa at the original eight locations. The 3.80 m versus 4.00 m full runs also change beam depth and mass. Only the separate M0 reference-force test isolates height at 1,050 mm depth. Use the extra height for architectural clearance if needed. It has not established a strength advantage.

## Decisions for the next model

1. Obtain a dimensioned receiver assembly and net weight. In M5 the 112 side boxes contribute 8,561.47 kN, more than the 7,370.72 kN of unallocated fittings. A catalogue bearing cannot replace that budget. Avoid adding complete shoe weights to the already counted keys. Reconcile cut lengths, overlaps, displacements, guide travel and rotational restraint together.
2. Retain the current P36 assumption as an analytical sensitivity. Supply width, web continuity, boundary steel and local cyclic anchorage remain unresolved. The plate has 600 m² beside headers without dedicated stud rows. The 175 mm product has better bearing margin in the assumed contact check. It still needs a new layout and cyclic evidence.
3. Check the alternative steel load path in a model that represents those interfaces. Combining an independent receiver load envelope with the response of the existing RC host can count the brace action twice. Use the sum as an adverse bound only. At 36 of 64 column stations that bound exceeds unity. All 64 have potential confinement interruptions.
4. Keep the eight corrected corners and the separate uncapped case visible. The common upper-reaction result depends on the nominal rear brace force. At 1.10 times that force 72 upper zones exceed the retained shear limit. Release of M2, M4, M6, final confined sections and all earthquake runs remains on hold.

## Comparison of the solved layouts

| Layout | Active W, kN | Receiver, kN | Unallocated, kN | ULS X period, s | ULS Y period, s | Peak MRSM drift, % |
|---|---:|---:|---:|---:|---:|---:|
| M0 | 331,592 | 0 | 0 | 1.9065 | 1.9993 | 0.6890 |
| M1 | 337,421 | 5,642 | 1,316 | 1.8559 | 1.9993 | 0.6532 |
| M3 | 345,325 | 13,209 | 3,685 | 1.8414 | 1.9993 | 0.6584 |
| M5 | 359,057 | 26,419 | 7,371 | 1.9197 | 1.9993 | 0.6685 |

The 25 levels reach 100 m. Nominal clear heights are 2.95 m under ordinary beams and 2.50 m under coupling beams. M45 concrete and Fe550 reinforcement apply to the frame. The 1,300 mm square columns, 600 mm walls with 36 mm central steel, 600 × 1,500 mm coupling beams, 406.4 × 20 mm unribbed braces and 140 mm ShellDKGQ floors share the fixed opening arrangement. [Elastic label test](Build/ElasticGrade.csv) isolates the inherited Fy500 label on the elastic coupling members. The strength check uses 550 MPa. Regenerate nonlinear materials from the verified cages before NLTHA.

[Load assignments](Build/Assignments.csv) use 480 m², floor finish and partition of 1.5 kN/m² each, 4.0 kN/m² occupied live load and 1.5 kN/m² roof live load. Roof live load is 720 kN under gravity and contributes zero to seismic mass. Retained 7 and 4 kN/m wall line loads require confirmation for the taller infill. [Weights](Build/Weights.csv) show the full gravity equilibrium and fixed-base exclusion. Maximum gravity imbalance is under 1.4 × 10⁻⁹ kN. [Stiffness](Build/Stiffness.csv) isolates the effect of the 200 mm storey increase with beam depth held at 1,050 mm. M0 stiffness falls by 11.05% X and 11.81% Y for the same reference load.

[52 stages](Build/Jobs.csv) · [24 load checks](Build/Paths.csv) · [period selection](Build/Periods.csv) · [ULS and SLS](Build/Comparison.csv) · [spectral equilibrium](Build/Spectrum.csv) · [member results](Build/Members.csv). The directional ULS period is Rayleigh in X and 1.25 times empirical in Y. [NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) §§3.2.1–2 guide method selection. At 100 m retain the ULS static results as comparisons. The 40-mode spectral equilibrium check compares the sum of signed modal support forces after correction with modal inertia before CQC. The maximum combined discrepancy is below 0.000002%. The separately scaled design combinations use 48 modes.

## Reinforcement checks are conditional

[Base](Frame/Base/Audit.csv) · [Common](Frame/Common/Audit.csv) · [Reordered bars](Frame/Corner25/Audit.csv) · [Final link checks for this sensitivity](Frame/Corner25/YieldCap/EnvelopeLinks.csv). M0 clears the direct frame checks with 36 roof directions exempted from the strength hierarchy check. At floors 13 and 25 the revised crossing order and 20 link upgrades reduce the upper stress from 4.0553 to 3.9826 MPa. Link use reaches 0.99986. The uncapped Annex B §6.2 sensitivity retains 16 beam-zone and 10 column failures. The IS wall comparison retains 40 flags across 900 panel checks. The R96 diagonal arrangement clears the nominal coupling-beam screen, but four M5 checks exceed unity with 0.1° less inclination. No reinforcement or anchorage issue is waived by the product comparison.

## Reproducing the product checks

Run `python -B Review/products.py` and `python -B Plate/stud_manual.py` in a fresh copy of this study using Python 3.12. The first reconstructs the 225 regions and all receiver subtotals. The second compares the stud grid with product geometry. The Word and Excel generators use python-docx and @oai/artifact-tool. Run `python Review/report.py`, then `node book.mjs` from Review for the second command. The full analysis requires the separate project model inputs and raw solver archives. These files contain the comparison and calculation records only.

[Downloadable reports and workbook](../../../REPORTS/STUDIES/P36_STOREY4000/ALL_LAYOUTS/BEAM800X1050/20261227_BEAM800X1050_STOREY4000)
