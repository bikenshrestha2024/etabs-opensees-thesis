# Results of layouts M0 to M6

Research output, not design approval. Site: soil C, Z 0.35, I 1.0, Rμ 3.5, Ωu 1.4, Ωs 1.2. 32 physical supports. Solved with OpenSeesPy 3.8.0 on 23 December 2026.

M0 has no outrigger. M1, M3 and M5 have steel outriggers. M2, M4 and M6 have fluid viscous dampers in their place. This page covers gravity, static, spectrum and design results. Time histories follow in their own section when the full records finish.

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

- [Static_and_Spectrum_Results.csv](Static_and_Spectrum_Results.csv)
- [Reinforcement_Design_Summary.csv](Reinforcement_Design_Summary.csv)
- [NBC105_Check.csv](NBC105_Check.csv), one line per check and one column per layout
