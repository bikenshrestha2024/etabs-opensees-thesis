# Shared Size480 sections · SHS 350 × 350 × 20

Use [the interactive report](Cages480.html) locally. The [section register](Sections.csv) binds seven model, configuration and reinforcement hashes to the [shared design](../../../docs/validation/20261225_SHS350x20_SIZES/README.md). [Linear](Linear.csv), [MethodChecks](MethodChecks.csv), [Storeys](Storeys.csv) and [Combinations](Combinations.csv) retain both methods and both limit states.

## Common design

M45 concrete, Fe500 bars, 480 × 1,000 beams, 1,100 and 1,250 square columns, 600 walls, 600 × 1,500 coupling beams and 140 slab, all mm. Active inverted-V steel braces have nominal area 26,400 mm². The saved study retains the prior host mass assumption separately. The inverted-V devices use Cd 5,200 kN(s/m)^0.4 and α 0.4 where active. No linear viscous credit. The [prior 400 × 400 × 16 review](../Size480_Cages/README.md) is a different brace study.

## Drift and section results

Maximum drift in percent over both axes and all storeys. Last three columns give peak interaction or strength use for the independent bar proposal.

| Layout | ESM ULS | MRSM ULS | ESM SLS | MRSM SLS | Beam | Wall | Column PMM |
|---|---:|---:|---:|---:|---:|---:|---:|
| M0 | 1.4204 | 0.7707 | 0.2187 | 0.1451 | 0.9949 | 0.9936 | 0.9748 |
| M1 | 1.1749 | 0.7022 | 0.1963 | 0.1360 | 0.9584 | 0.9588 | 0.9710 |
| M2 | 1.4217 | 0.7713 | 0.2189 | 0.1452 | 0.9948 | 0.9948 | 0.9752 |
| M3 | 1.1482 | 0.6979 | 0.1923 | 0.1351 | 0.9644 | 0.9663 | 0.6464 |
| M4 | 1.2868 | 0.7326 | 0.2064 | 0.1398 | 0.9833 | 0.9778 | 0.6417 |
| M5 | 1.1445 | 0.7071 | 0.1900 | 0.1341 | 0.9796 | 0.9802 | 0.5668 |
| M6 | 1.2864 | 0.7361 | 0.2064 | 0.1399 | 0.9840 | 0.9799 | 0.6306 |

The section study matches all 56 published drift and 14 ULS spectrum base shear figures to rounding. All 343 solved combinations were read. Each layout has one shared ULS gravity case and 16 ULS plus eight SLS cases per method. The excluded snow, static liquid, earth and vertical actions follow the project inputs. The full 1D + 1L comparison uses 32 physical supports. Seismic weight uses the occupied upper floor classification.

The saved OpenSees solutions were reused. V = Cd W and all 84 CQC results were recalculated, all 700 storey envelopes reviewed and independent 25% frame checks rerun. Minimum directional mass participation was 92.91%. The 2.50% ULS and 0.60% SLS drift checks pass. NBC 105:2025 §§3.2.1–3.2.2, p. 17, permit SLS ESM. At 95 m with a period above 0.5 s, ULS ESM cannot stand alone. Its full results remain in the review. See [BuildingPD](BuildingPD.csv) for the separate IS §7.2(d) initial check.

## Same reinforcement as the saved study

[SharedColumns](SharedColumns.csv) replays the exact 3,150 source column schedules, before the independent bar changes. The method uses the saved design representation of bar groups. Proposed coordinates in [TransferTrial](TransferTrial.csv) separate individual bars. Existing nonlinear inputs are unchanged.

| Layout | Gravity ULS | ESM ULS | MRSM ULS | Frame 25% P-Δ | Source MRSM over with Annex B | Local trials | Peak trial |
|---|---:|---:|---:|---:|---:|---:|---:|
| M0 | 0.5958 | 0.9744 | 0.6978 | 0.7719 | 0 | 0 | — |
| M1 | 0.5002 | 0.9710 | 0.6602 | 0.7725 | 16 | 16 | 0.9317 |
| M2 | 0.5963 | 0.9748 | 0.6984 | 0.7733 | 0 | 0 | — |
| M3 | 0.4712 | 0.6464 | 0.5355 | 0.4505 | 24 | 24 | 0.9990 |
| M4 | 0.5319 | 0.6417 | 0.5749 | 0.4706 | 36 | 36 | 0.9877 |
| M5 | 0.4692 | 0.5668 | 0.5096 | 0.4537 | 28 | 32 | 0.9872 |
| M6 | 0.5217 | 0.6306 | 0.5328 | 0.4635 | 28 | 28 | 0.9913 |

The first four numbers are maximum axial and biaxial moment interaction ratios with the saved bars. No ratio exceeds one. [AnnexB](AnnexB.csv) is a separate sensitivity for 236 columns next to braces. The MRSM-only factor puts 132 saved cages and 132 independent cages over unity, with 136 distinct affected columns. All 136 have a local trial solution for these forces. This is a member screen. Continuity, joint, shear, tie and splice design must be rechecked before adopting the trial.

At M5 storey 12, columns 90 and 110 have ordinary MRSM use 0.3190. The separate factor 2.75 raises this to 1.0226 for the source bars. The proposed two rings of 40 and 20 D36 bars plus four D20 bars at the inner corners give 3.9891% steel, 40 mm minimum clear distance and use 0.9872. NBC 105:2025 Annex A §4.2.2, printed p.65, limits column steel to 4%. This trial also suits M5 columns 50, 70, 210 and 230. For M3 columns 90 and 110 the 76 D32 trial reaches 0.99905. The small reserve warrants a new check after any load change. Refining concrete strips from 160 to 800 and the neutral-axis sampling fivefold gave 0.99893 for M3 and 0.98715 for M5 at the same MRSM factors.

[ReinforcementLinks](ReinforcementLinks.csv) compares the saved design, model and configuration with nonlinear input copies at report time. The public table uses anonymous run labels. MATCH refers only to the inputs. Three failed M4 jobs used older reinforcement. Missing configurations are unverified. No nonlinear analysis was started.

## Common exterior anchorage proposal

[SourceAnchorage](SourceAnchorage.csv) uses actual top and bottom bar sizes and layer counts. The 550 column ends per layout need an alternative to the original hook routing. Following NBC 105:2025 Annex A §4.4.2, printed pp.72–73, Figs.4-11 and 4-12, the proposed extensions are 225 mm at 36 ends, 250 at 74, 275 at 334, 300 at 58 and 325 at 48. Each corresponding end takes the largest required length across M0–M6. All 3,850 pass the projection and vertical depth screens. The minimum horizontal reserve is 130 mm. Local wall confinement, stub reinforcement and actual core fit remain open.

The common proposal adds 1,817.4 kN gross dead load per layout at 25 kN/m³. The joint forces and moments in the table are unfactored increments. The private table also identifies joint tags. Use the common length, include the mass and eccentricity once, account for any concrete overlap, and rerun gravity, P-Δ, ESM and MRSM before adoption. All reported response ratios refer to the unchanged model.

## Why the results differ

[SourceChecks](SourceChecks.csv) reports no flags for the saved combined selection. [MemberChecks](MemberChecks.csv) screens 24,271 ULS records per method. ESM has zero flags. MRSM has two, both for M5 storey 12 at columns 90 and 110. The difference is repeatable in both local recorder reports.

The project estimates a factor from the largest brace force on the level. Taking all ULS cases gives 2.2920. Using only MRSM gives 2.75. Applying the two factors to the retained 60 D36 source layout produces maximum interaction of 0.9100 over both methods and 1.0226 under the MRSM-only rule. The separate steel Annex B transfer sensitivity is distinct from the ordinary RC column demand. The factor cap is a project assumption. Do not describe the more severe check as passed.

[ColumnUtilization](ColumnUtilization.csv) reports the independent-bar trial for the same gross sections. The saved nonlinear inputs are unchanged. [JointPaths](JointPaths.csv) identifies projected clearances for 10,500 ends. The previous study had 2,288 projected clearances below 10 mm, including 60 zero gaps. Both counts are zero on the shared proposal. Minimum projection clearance is 10 mm, with 25 mm minimum between parallel D25 lanes and at least 25 mm from hook tails to vertical bars. The revised minimum non-roof column-to-beam resistance ratio is 1.2196. These local checks exclude continuous bar transitions and placement tolerances.

The separate MRSM-only screen selects fresh bars, whereas applying its factors to the fixed independent-bar schedule leaves 132 column records above unity (M1 16, M3 20, M4 36, M5 32, M6 28). The peak is 10.984 in M4 column 109 at level 13 with a 2.75 factor. An independent replay of the MRSM-only forces gives 9,637 kN axial tension with 401 and 684 kN·m absolute moments at the critical combination. The saved 24 D32 bars are close to pure tension resistance at this demand. M5 columns 90 and 110 reach 1.0545 with the separated bars. Under the project's combined-case brace factors the peak ESM and MRSM transfer ratios are 0.9948 and 0.9027. Do not mix the smaller factors with the independent-method sizing claim. See [method and sources](../../../docs/source/components/nbc105/size480_cages.py.md).

## Open design issues

- The original exterior hooks remain short at 550 column ends per layout. See the common proposal above. [StubOption](StubOption.csv) gives the Fig. 4-12 alternative. A 350 mm extension adds about 2,310 kN gross per layout and requires revised mass and analysis. Wall seat confinement also needs confirmation.
- The separate [IS 16700 shear screen](IS_Piers.csv) gives 467 ULS ESM pier flags, including 378 also over in MRSM, and 420 [coupling flags](Diagonals.csv) over all states. Confirm foundation uplift resistance. These checks remain separate from the NBC interaction results.
- The linear design review gives no approval to start or accept a nonlinear campaign.
