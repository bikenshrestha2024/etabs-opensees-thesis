# M0–M6 sizing and load paths across 31 P36 windows

[Excel workbook](Depth650_Review_28.xlsx) · [Word report](Depth650_Review_28.docx) · [Seven design decisions](Decisions.csv) · [Reproducible checks and coordination files](../../../../../../docs/validation/20261229_TAPER28/README.md) · [Previous review](../TAPER17_REVIEW_27/README.md)

**Keep the current 133-window P36 series intact.** The 31 verified short intervals cover Loma Prieta and Gorkha XY and YX in M0–M6 and Chi-Chi XY in M0–M2. There is no final member or system approval. Each analysis belongs to its original model and reinforcement schedule.

| Model | Embedded plate, mm | What has been evaluated |
|---|---|---|
| P36 | 36 throughout | [31 nonlinear windows](Response.csv) and separate elastic checks. The two reported screen flags refer to one M5 pier. |
| Taper17 | 55 / 55 / 45 / 45, then 36 | [91 elastic stages](Stages.csv) and [trial checks](Methods.csv) with Cage17. The governing ULS static comparisons in M0, M2 and M5 require review. |
| Preview50 | 55 / 55 / 50 / 45 / 40, then 36 | [Seven new assemblies](Assembly.csv) with CHS pins 4.84149 m apart and E = 200 GPa. Net weight increases 459.82 kN versus P36. The model IDs supersede none of the earlier results. Response and cage verification remain open. |

## Reading the results

- [Method checks](MethodChecks.csv) keeps gravity, ESM, MRSM, independent frame and NLTHA rows separate. A capacity screen, comparison with first yield, coverage gap and a solver failure are different outcomes. Review raw records against [input checks](ModalAudit.csv) and [run hashes](Windows.csv). Six shear-only and two partial plate recordings require repeats for complete resultants.
- [Composite force recovery](CompositeWindows.csv) pairs signed total and plate forces at a common cut and time. [All cuts](CompositeCuts.csv) includes 6,975 with concrete isolated and 4,650 with RC plus jamb links unresolved. A ratio of plate force to total is signed and can be unstable under cancellation. No universal load split follows.
- At 47.465 s on M5 Gorkha XY storey 2, Y12_Z4-8_X6-12, steel carried 16,843.99 kN and concrete 15,517.97 kN. The 47.4575 s all-step peak cannot supply that split. The 1.051821 whole-pier screen still requires review. The historic bar warning 2.691470 extrapolates past the RC stress ceiling. The native required area is blank. WallRC and WallBars preserve that older gross-section comparison for traceability.
- [Plate sensitivity](WallSensitivity.csv) uses concurrent in-plane resultants in 25 windows with unchanged P36 actions. At assumed plate yield strengths of 345 and 335 MPa the Preview50 comparison gives 0.943629 and 0.987974. The latter strength tests sensitivity only. Confirm thickness-dependent grades, interface transfer, openings, stability and boundary members. AISC 341 H6 is a supplementary check subject to eligibility.
- [Floor dimensions](Floors.csv) show four 2 m, two 4 m and three 6 m piers per level. [Brace basis](BraceSummary.csv) and [leg map](BraceLegs.csv) distinguish the archived steel properties from the new E = 200 GPa trial. Check the tube product, restraint, apex beam, gussets and cyclic model before relying on resistance.
- [Section detail](SectionDetail.csv) contrasts P36 with Cage17 and Taper17. The stronger plate variant requires its own force and reinforcement evaluation. Full axial stiffness produced five core strain flags in the separate M6 XY trial. Preserve original stiffness in the queued series.

Review the [code and research matrix](References.csv). NBC 105:2025 is the project seismic basis. Native ETABS and workbook identities, full-record qualification, damping, load path, anchorage, system applicability and engineering acceptance remain open.

## First Preview50 results

[Initial M0 controls](PreviewInitial.csv) accompany the completed [gravity and load-path check](../../../../../../docs/validation/20261229_TAPER28/M0_Stages.json) and [initial P–Δ data](../../../../../../docs/validation/20261229_TAPER28/M0_Initial.json). The full D + L case balances 353,980 kN to the displayed precision. Seismic weight is 318,729 kN. Initial P–Δ ratios are 1.0116 in X and 1.0155 in Y. The static reference shears are 29,922 kN in X and 28,556 kN in Y. The model is outside the NBC §3.2.1 ULS static eligibility limits. The Preview50 M0 worksheet and Word page 9 document these stages. ULS static drift peaks at 0.6807% in X on storey 10 and 1.1400% in Y on storey 15. The 48-mode spectrum combination missed 90% in Y. The separate ULS modal calculation reached 95.2945% X and 93.1288% Y in 96 modes. [See the two independent checks](../../../../../../docs/validation/20261229_TAPER28/README.md#m0-combination-coverage-and-recovery). Spectrum combinations, member checks and nonlinear validation remain open.
