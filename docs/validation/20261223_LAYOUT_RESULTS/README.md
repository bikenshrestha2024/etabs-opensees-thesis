# Results of layouts M0 to M6

Research output, not design approval. Site: soil C, Z 0.35, I 1.0, Rμ 3.5, Ωu 1.4, Ωs 1.2. 32 physical supports. Solved with OpenSeesPy 3.8.0 on 23 December 2026.

M0 has no outrigger. M1, M3 and M5 have steel outriggers. M2, M4 and M6 have fluid viscous dampers in their place. This page covers gravity, static, spectrum and design results. The nonlinear time histories are on [their own page](../20261224_NLTHA_XY_RESULTS/README.md).

## Drift and period

![Storey drift](MRSM_ULS_Drift.png)

| Layout | T1 ULS (s) | Spectrum drift ULS X / Y (%) | Static drift ULS X / Y (%) | Spectrum drift SLS X / Y (%) |
|---|---:|---:|---:|---:|
| M0 | 2.903 | 0.627 / 0.864 | 0.888 / 1.772 | 0.116 / 0.161 |
| M1 | 2.592 | 0.555 / 0.759 | 0.735 / 1.365 | 0.106 / 0.147 |
| M2 | 2.903 | 0.627 / 0.864 | 0.888 / 1.773 | 0.116 / 0.161 |
| M3 | 2.543 | 0.542 / 0.751 | 0.712 / 1.322 | 0.105 / 0.146 |
| M4 | 2.751 | 0.581 / 0.800 | 0.775 / 1.538 | 0.110 / 0.153 |
| M5 | 2.496 | 0.552 / 0.765 | 0.698 / 1.311 | 0.106 / 0.146 |
| M6 | 2.730 | 0.578 / 0.805 | 0.756 / 1.529 | 0.110 / 0.153 |

Every drift is below the limits of NBC 105:2025 §5.5.3, 2.5 % for ULS and 0.6 % for SLS. Modal mass is above 90 % in both directions. §3.2.1 does not allow the static method for the ULS design of this building, so its ULS drift is a comparison.

Linear analysis cannot hold a viscous damper. M2, M4 and M6 are solved without the braces that the dampers replace, so these rows do not show what the dampers do. Read their effect from the nonlinear histories.

## Reinforcement

Bars were chosen for every beam, column, wall pier and coupling beam from the spectrum and gravity combinations ([method](../../source/components/nbc105/reinforcement_design.py.md)).

| Layout | Mean beam steel, top and bottom (mm²) | Column steel (%) | Wall steel (%) | Not satisfied |
|---|---:|---:|---:|---|
| M0 | 3,769 | 1.01–1.06 | 0.25–2.19 | none |
| M1 | 3,305 | 1.01–1.24 | 0.25–2.19 | none |
| M2 | 3,771 | 1.01–1.06 | 0.25–2.19 | none |
| M3 | 3,248 | 1.01–1.13 | 0.25–2.19 | 1 wall pier, 3.5 % over its shear limit |
| M4 | 3,517 | 1.01–1.30 | 0.25–2.19 | none |
| M5 | 3,159 | 1.01–1.13 | 0.51–2.06 | 4 coupling beams, 0.9 % over their stress limit |
| M6 | 3,440 | 1.01–1.30 | 0.45–2.19 | none |

- The M3 pier stands at the outrigger storey, z = 45.6 m, X = 12 m, along Y. It needs a thicker wall or a higher concrete grade there.
- The M5 coupling beams start at z = 6.1 m.
- In every layout the 2.0 m core piers are 3.33 times as long as they are thick. Annex A §5.1(3) asks for 4.

## Open points for the engineer

- Beams carry no axial force in the linear model because its floors are rigid. The pull of an outrigger on its beam and joint is not designed here.
- Vertical earthquake combinations, slabs, foundations and brace connections are not covered.

## Files

### Independent linear review

The [operator guide](../../source/components/model/linear_layout_matrix.py.md) describes the new **Compare M0–M6** controls. This review reconciled saved OpenSees results, including the four ULS combination reruns and the separate M5 static and spectrum reruns. The original batch errors remain in the logs. All seven direct gravity cases had 32 supports and global vertical residuals below 0.000001 kN. Minimum modal mass coverage was 93.52%. The 343 applicable gravity and horizontal combination files had complete support rows. Another 28 vertical entries and 21 conditional source-load entries remain unresolved.

The highest direct SLS Y drifts were 0.26671% static and 0.16100% spectrum, both in M2. These values do not establish a Kobe time-history pass. The separate [initial sensitivity](Initial.csv) covered 56 new signed cases. At the governing levels the second-to-first order ratios were 1.0104–1.0264. These use IS factors with Nepal static action. [Direct forces and drifts](Direct.csv) include the unscaled and scaled centred spectrum base shears.

| Layout | SLS ESM | SLS MRSM | ULS ESM | ULS MRSM |
|---|---:|---:|---:|---:|
| M0 | Fixed | Fixed | Fixed | Fixed |
| M1 | 13 | 13 | 13 | 13 |
| M2 | 11 | 3 | 11 | 3 |
| M3 | 13 | 13 | 13 | 13 |
| M4 | 13 | 13 | 13 | 13 |
| M5 | 13 | 13 | 13 | 11 |
| M6 | 13 | 13 | 13 | 13 |

These are numerical minima of the larger X/Y drift in the reduced elastic sweep. M2 is effectively tied across all 11 storeys within 1%. The separate FVD estimate favours 11 in M2 and 13 in M4 and M6 for MRSM in both states. Use [placement rows](Placements.csv) and [near minima](Optimum.csv) to compare alternatives. Repeating the 536 rows with the analytic Maxwell Jacobian and runtime warnings treated as errors changed the governing input drift ratios by less than 1e-13. Device benefit requires paired histories and connection review. M3 and M5 capacity findings above still apply.

- [Static_and_Spectrum_Results.csv](Static_and_Spectrum_Results.csv)
- [Reinforcement_Design_Summary.csv](Reinforcement_Design_Summary.csv)
- [NBC105_Check.csv](NBC105_Check.csv), one line per check and one column per layout


## Direct placement cross-check

The [64 drift comparisons](Validation.csv) cover the fixed M0 reference, M1–M6 at storey 13 and an independent M5 run at 11. The largest absolute difference relative to direct drift was 0.430% for ESM and 0.045% for MRSM. These errors apply only at the checked locations. The remaining placements use the reduced model.

For M5 the outrigger and belt move together, with the cap fixed at 25. Both layouts use the same parent export and site. Each entry below is the larger peak X or Y drift, in percent.

| Storey | SLS ESM | SLS MRSM | ULS ESM | ULS MRSM |
|---|---:|---:|---:|---:|
| 11 | 0.22587 | 0.14981 | 1.31186 | 0.75720 |
| 13 | 0.21857 | 0.14614 | 1.31062 | 0.76545 |

To reproduce the independent check, create M5 from the original model with outrigger and belt at 11 and the cap at 25. Use a separate export. Run ESM drift and P–Delta and MRSM in both states with the same site and wall areas. The system checks above apply to the reference layouts. Moving a truss requires fresh member and connection checks.
