# What passed in the 600 × 800 mm study

**Wall600 cleared a preliminary frame check. Its full building still had open checks.** The archived [section schedule](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261224_Storey13/Wall600/StoreySizes.csv) lists 30 beams at 600 × 800 mm, twelve 1,100 mm and six 1,250 mm square columns per floor, 600 mm walls and a 150 mm slab. The similarly named [Common600](../20261224_OPENSEES_LINEAR/README.md) used 480 × 1,000 mm beams.

## Start with M0, without braces or dampers

| M0 quantity | Wall600 | U750 |
|---|---:|---:|
| Gravity D + L (kN) | 310,087 | 351,788 |
| Active seismic weight (kN) | 274,758 | 316,691 |
| Adopted ULS X / Y periods (s) | 2.039 / 1.922 | 1.844 / 1.922 |
| Scaled ULS MRSM X / Y base shear (kN) | 24,068 / 25,528 | 30,671 / 29,424 |
| Peak ULS MRSM X / Y drift (%) | 0.631 / 0.866 | 0.549 / 0.700 |

The seismic weight rose **15.26%**. In Y, the adopted period stayed constant and the base shear rose by the same proportion. In X, the shorter adopted period raised the force coefficient as well. Base shear rose **27.44%** while drift fell. Lower drift can coexist with larger design forces.

The archives differ in several respects. Wall600 used shell coupling beams and 0.10J on 42 compatibility beams. U750 has 750 × 1,000 mm ordinary beams, 1,300 mm square columns, 140 mm ShellDKGQ floors, explicit coupling beams and 36 mm steel webs inside the 600 mm wall. The totals include the respective weight and mass assignments. No single change can be credited with the entire difference.

Both current [M0-only frame schedules](BaseDesign/README.md) clear their implemented strength checks. With the standard U750 schedule the peak beam shear stress is 2.785 MPa. Anchorage at 250 beam ends remains open. These M0 results do not include outrigger reactions.

## What changes with braces

* The archived [member checks](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261224_Storey13/Wall600/MemberChecks.csv) show no ULS MRSM beam, column or brace flags. M1 used SHS 400 × 400 × 20 mm and the other braced layouts used SHS 350 × 350 × 16 mm. The separate ULS static diagnostic flagged six M3 braces and four each in M4 and M6.
* Already in Wall600, [M3 storey 13](../20261224_WALL_600/Transfer.csv) had 12,442 kN at pier Y12_Z45.6-49.4_X6-12 under the negative Y spectrum case. Its 4.320 MPa demand exceeded the archived 4.159 MPa limit. [NBCDesign](../20261224_WALL_600/NBCDesign.csv) also records 100 short-pier geometry flags per layout. The [paired force comparison](../20261224_OPENSEES_LINEAR/README.md) cleared 147 of 175 checks including gravity. ULS ESM was a diagnostic.
* The current [common frame check](Level750/Frame/README.md) envelopes seven layouts with CHS 406.4 × 20 mm where braces exist. It includes isolated-frame actions, capacity shear, brace transfer and a torsion envelope. The [drivers](BeamDrivers.csv) identify 84 flagged U750 zones and 20 U800 zones. These counts use the shared schedules. A governing shear and torque may come from different cases.

**Evidence.** The M0 comparison uses archived [gravity](../20261224_WALL_600/Gravity.csv), [periods and drifts](../20261224_WALL_600/Direct.csv) and [model identities](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261224_Storey13/Wall600/OpenSeesMesh.csv), and current [weights](Level750/Build/Weights.csv), [periods](Level750/Build/Periods.csv) and [spectra](Level750/Build/Spectrum.csv). The M0 model identifiers begin with `9c17c89ce19f` and `2c6bb833ef0b`, respectively. This archive comparison does not establish how 600 × 800 mm beams would perform under the present assumptions. That would require a matched rerun.
