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

## Why the results differ

[SourceChecks](SourceChecks.csv) reports no flags for the saved combined selection. [MemberChecks](MemberChecks.csv) screens 24,271 ULS records per method. ESM has zero flags. MRSM has two, both for M5 storey 12 at columns 90 and 110. The difference is repeatable in both local recorder reports.

The project estimates a factor from the largest brace force on the level. Taking all ULS cases gives 2.2920. Using only MRSM gives 2.75. Applying the two factors to the retained 60 D36 source layout produces maximum interaction of 0.9100 over both methods and 1.0226 under the MRSM-only rule. The separate steel Annex B transfer sensitivity is distinct from the ordinary RC column demand. The factor cap is a project assumption. Do not describe the more severe check as passed.

[ColumnUtilization](ColumnUtilization.csv) reports the independent-bar trial for the same gross sections. The saved nonlinear inputs are unchanged. [JointPaths](JointPaths.csv) identifies projected clearances for 10,500 ends. The previous study had 2,288 projected clearances below 10 mm, including 60 zero gaps. Both counts are zero on the shared proposal. Minimum projection clearance is 10 mm, with 25 mm minimum between parallel D25 lanes and at least 25 mm from hook tails to vertical bars. The revised minimum non-roof column-to-beam resistance ratio is 1.2196. These local checks exclude continuous bar transitions and placement tolerances.

The separate MRSM-only screen selects fresh bars, whereas applying its factors to the fixed independent-bar schedule leaves 132 column records above unity (M1 16, M3 20, M4 36, M5 32, M6 28). The peak is 10.984 in M4 column 109 at level 13 with a 2.75 factor. An independent replay of the MRSM-only forces gives 9,637 kN axial tension with 401 and 684 kN·m absolute moments at the critical combination. The saved 24 D32 bars are close to pure tension resistance at this demand. M5 columns 90 and 110 reach 1.0545 with the separated bars. Under the project's combined-case brace factors the peak ESM and MRSM transfer ratios are 0.9948 and 0.9027. Do not mix the smaller factors with the independent-method sizing claim. See [method and sources](../../../docs/source/components/nbc105/size480_cages.py.md).

## Open design issues

- The exterior hook projection is short at 550 column ends per layout under NBC Annex A §4.4.2(b). [StubOption](StubOption.csv) gives the Fig. 4-12 alternative. A 350 mm extension adds about 2,310 kN gross per layout and requires revised mass and analysis. Wall seat confinement also needs confirmation.
- The separate [IS 16700 shear screen](IS_Piers.csv) gives 467 ULS ESM pier flags, including 378 also over in MRSM, and 420 [coupling flags](Diagonals.csv) over all states. Confirm foundation uplift resistance. These checks remain separate from the NBC interaction results.
- The linear design review gives no approval to start or accept a nonlinear campaign.
