# Common480_SHS350x20 with loaded beam extensions

Open [the size schedule](SizeByLevel.csv) for 175 layout and storey rows or [the seven summaries](PhysicalSizes.csv). Use **All element sizes** under the model identifier in Direct OpenSeesPy or either linked Studio panel to search by member, type or level. [The display guide](../../../docs/source/components/ui/element_sizes.py.md) describes grouping and units. Open [Anchored480.html](Anchored480.html) locally for the reinforcement comparison and its linked tables.

## Sections

M45 concrete and Fe500 reinforcement. The physical sections in mm are common across the seven layouts.

| Element | Physical size or assignment |
|---|---|
| Beam | 480 × 1000 |
| Column | 1100 × 1100 and 1250 × 1250 per plan |
| Wall | 600 thick |
| Coupling beam | 600 wide × 1500 deep |
| Slab | 140 thick |
| Inverted V steel | SHS 350 × 350 × 20 in M1, M3, M4, M5 and M6 |
| Proposed FVDs | 20 each in M2 and M4, 40 in M6. Cd 5200 kN/(m/s)^0.4, α 0.4, K 362478.461 kN/m |
| Exterior projections | 225 to 325 beyond the column face, 550 per layout |

FVD hosts are omitted from the steel inventory. The linear runs give no viscous credit. Extension weight and joint moments enter the load model. The gross addition is 1817.4 kN per layout for both gravity and seismic weight. The model uses joint mass without extension stiffness or eccentric rotational inertia. Reinforcement changes affect the resistance checks only. See [model assumptions and reproduction commands](../../../docs/source/components/model/anchored480.py.md) and [check scope and clause references](../../../docs/source/components/nbc105/anchored_review.py.md).

## Direct linear rerun

All 98 requested stages completed. The 32 supports are distinct from the mesh nodes. Gravity at 1.0D + 1.0L ranges from 308904.84 to 310277.95 kN. The seismic weight uses 30% of occupied live load including level 25. The initial IS 16700 §7.2(d) check covered 56 signed 1.2D + 0.5L ± 1.5E cases. [Combinations](Combinations.csv) records 343 numerical results and 49 inapplicable entries. [MethodChecks](MethodChecks.csv) covers 84 CQC checks, with a minimum participating mass of 92.94%. [Storeys](Storeys.csv) covers both directions and both limit states.

| Peak drift (%) | ESM X | ESM Y | MRSM X | MRSM Y |
|---|---:|---:|---:|---:|
| ULS | 0.749 | 1.431 | 0.566 | 0.774 |
| SLS | 0.135 | 0.220 | 0.105 | 0.146 |

M2 governs each column and limit state. ULS ESM is a comparison for this 95 m model. MRSM governs the ULS linear assessment. For the separate independent moment frame see [Frame25](Frame25.csv) and [Stability](Stability.csv). The maximum frame θ was 0.20817 at M6 level 5 under the IS initial quarter ESM sensitivity. Keep this distinct from the full building response.

## Updated reinforcement schedules

Use **Recheck bars and ties** in either linked Studio or the direct GUI. The [calculation notes](../../../docs/source/components/nbc105/anchored_detail.py.md) describe applicable clauses and assumptions. The source design remains the comparison. For the revised option use these tables together.

| Schedule | Result on the stored A480 actions |
|---|---|
| [Beam links](BeamLinks.csv) and [exterior hooks](StubLinks.csv) | 12250 beam zones and 3850 ends checked. Minimum calculated stub tip cover 44 mm. |
| [Column coordinates and confinement](ColumnCages.csv), [interaction](DetailColumns.csv) and [joints](DetailJointReview.csv) | 3150 cages. No upward area increases or joint screen flags. Peak ordinary use 0.9969843. Maximum proposed steel ratio 3.9891%. |
| [Wall boundaries](DetailWalls.csv) | 1575 rows. Peak 0.9994281. The axial envelope review field remains open. |
| [Coupling groups](DetailDiagonals.csv) | 700 groups of paired diagonals including axial allowance. Peak 0.9999073. 232 sections require overlapping link arrangements. |
| [Opening steel](OpeningTrim.csv) and [mat starters](DetailStarters.csv) | 700 opening estimates and 252 starter allowances. Maximum nominal mat depth requirement for the proposed straight development detail is 1475 mm before other foundation checks. |
| [Revised Annex B](DetailAnnexB.csv) | 8 capped and 190 uncapped column and method pairs over unity. IS shear comparisons remain separate and unchanged. |

The assembled forces are reused for the revised resistance checks. Confirm complete axial envelopes, trim fit, three-dimensional bar paths, joints, starter geometry and splice qualification. Very small positive margins and the separate exceedances preclude a blanket design pass. Do not treat the tables as approved nonlinear input.

### Monitor the separate rib trial

See the [separate rib trial snapshot](RibTrials.md). From the code root run `python -m tools.brace_progress "<study folder>"` with the parent of M0–M6. The read-only window refreshes every 20 seconds. It checks model and configuration identity before displaying linear status. A design ratio comes only from the design stage of that run. The last column shows the latest matching building trial, independently of brace-only history replays. The 350 × 350 × 16 tube with 100 × 14 ribs has separate forces and cannot validate the retained 20 mm tube.

## Original steel and local alternatives

- The 136 local column changes are included. The peak ordinary interaction across 3150 columns was 0.996642. Review 70 upward steel increases for continuity.
- The frozen beam bars exceeded unity in 1010 of 12250 zones. [Local revisions](BeamTrials.csv) gave [peak use](RevisedBeamZones.csv) of 0.9999821. Revised joint, hoop and projection screens had zero flags. A margin this small needs independent review. Projection and vertical depth do not verify routing, development, splices or congestion.
- [WallCages](WallCages.csv) retains two M2 level 1 boundary compression exceedances at Y6 and Y18, each at 1.0006273. The [local trial](M2-wall-trial.md) gave 0.982645 with 28 D25 per end in place of 26 D25. [Diagonals](Diagonals.csv) retains 16 coupling exceedances. [Adding two bars per affected group](DiagonalTrials.csv) brought the area ratios to at most 0.888990. Check confinement and fit before adoption.
- [Annex B](AnnexB.csv) is separate. The transfer sensitivity exceeded unity for eight capped column and method pairs in M5 and M6 and 186 uncapped pairs overall. The IS shear comparison has 471 [pier](ISShear.csv) and 420 [coupling](ISCoupling.csv) ratios above unity. These require review before any design release.
- The saved bar register and nonlinear inputs remain unchanged. This research comparison gives no construction approval or NLTHA clearance.
