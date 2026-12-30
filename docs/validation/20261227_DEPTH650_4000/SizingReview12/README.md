# Depth650 · Loma Prieta XY and the first 12 completed intervals

[Excel workbook](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/SIZING_REVIEW_12/Depth650_Loma_Prieta_XY_M0-M6_12_windows_2026-12-28.xlsx) · [Word report](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/SIZING_REVIEW_12/Depth650_Loma_Prieta_XY_M0-M6_12_windows_2026-12-28.docx) · [Source snapshot](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/4c5f9b39ade0ebe85e7c673fd60044c0dad6872b/docs/validation/20261227_DEPTH650_4000)

[Follow-up after 14 intervals](../SectionVerification14) covers P36 recovery, the M5 and M6 corner columns, common cage options, effective brace lengths and the ASCE comparison. The 12-window files here retain their original scope.

**Hold the existing schedule for comparison. Final member sizing remains open.** At 19:44 Nepal time on 28 December 2026, 12 of 133 diagnostic windows had finished. Seven others were running, 114 were waiting and none had failed. The review excludes running jobs. No full-duration response is represented.

## Investigation of the four force comparisons

The workbook opens on **Assessment**. **Recheck** reproduces the four ratios. The nine added sheets precede the original 23. Pages 6–8 of the Word report explain the decisions. The same 12-window snapshot is used throughout, even if the queue has since advanced.

| Comparison | Saved demand and basis | What remains open |
| --- | --- | --- |
| P36 • M6 • 1.90237 | At record time 8.435 s, the lower cut of X6_Z0-2.5_X6-8 combines 24,049.4 kN tension, 7,330.8 kNm bending and 3,078.9 kN shear. At full Fy the project ratio still reaches 1.587. | Check membrane stresses, cut equilibrium, mesh sensitivity and transfer. The project interaction formula exceeds one. Plate rupture is unproven. |
| Column • M5 • 1.53254 | Column 1010 reaches 46,620 kN against a 30,420 kN factored stress comparator. At another sample the static biaxial check reaches 1.352. | Reconcile the confined section response at the corner line. Seven M5/M6 observations exceed the axial domain of the static design curves. |
| CHS tension • M1 • 1.02135 | Brace 1238 crosses its nominal gross yield marker. Its extension ratio is 0.170. | Review inelastic strain, net section and end transfer. |
| CHS compression • M4 • 1.07322 | Brace 1287 crosses the buckling reference and loses compressive resistance during further shortening. Its shortening ratio is 0.091. | Review cyclic stability, effective length and local buckling. |

All four are supplementary comparisons in the software. The present evidence neither establishes physical failure nor supports releasing the sizes. The extra static curve assessment is a sensitivity using transient forces, with no extrapolation beyond each cage’s axial domain. Repeated observations are counted separately by earthquake, direction and layout.

### Calculation basis

- [NBC 105:2025 §9.3.3.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) directs deformation checks to the applicable material standards. Short windows cannot supply the full record assessment.
- [AISC 341-22 §H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) addresses qualifying encased plate wall systems. H6-1 is a shear provision. The combined interaction is the project’s [wall_steel_plates.elastic_use](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4c5f9b39ade0ebe85e7c673fd60044c0dad6872b/components/nonlinear_time_history/wall_steel_plates.py#L226-L240).
- IS 13920:2016 §7.1, Amendment No. 2, November 2020, page 2 covers the factored seismic combinations and includes a §11 exception. The additional axial and biaxial comparison uses the [project section functions](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4c5f9b39ade0ebe85e7c673fd60044c0dad6872b/components/nbc105/rc_section_design.py) based on IS 456:2000.
- [AISC 342-22 §C3.4a.1(b) and Table C3.4](https://www.aisc.org/globalassets/aisc/publications/standards/a342-22w.pdf#page=66) provide the reference used by [the project brace screen](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4c5f9b39ade0ebe85e7c673fd60044c0dad6872b/components/nonlinear_time_history/buckling_braces.py#L181-L218). Applicability to this new-building research model requires review.

## Matching records

| Earthquake | Direction | Layouts | Window from record start (s) | Duration (s) |
| --- | --- | --- | ---: | ---: |
| Loma Prieta | XY | M0–M6 | 4.355–9.855 | 5.500 |
| Loma Prieta | YX | M0–M3 | 4.355–11.855 | 7.500 |
| Gorkha | YX | M0 | 42.380–48.380 | 6.000 |

For each published window, match the [receipt](../Build/Published) to the [run folder](../QuickResults/Runs) using the window number, layout, earthquake and orientation. Read the exact floor-edge drift, roof displacement and reaction peaks from the receipt. Convert metres to millimetres for the roof. The spreadsheet uses unrounded inputs. Each peak can occur at a different time.

| Loma Prieta XY change | Drift X | Drift Y | Base shear Y |
| --- | ---: | ---: | ---: |
| M2 vs M1 | +6.99% | −4.23% | −0.62% |
| M4 vs M3 | +6.62% | −2.29% | −5.33% |
| M6 vs M5 | +6.51% | −3.32% | −12.95% |

The Changes sheet divides each replacement peak by its matching braced peak, then subtracts one. Each layout also has a comparison against M0. Replacing CHS legs changes stiffness and seismic weight. The figures cannot isolate damping alone.

## Member decisions

All 12 windows met the project’s numerical screens. Across Loma Prieta XY, 556 of 700 coupling-beam observations reached the shear plateau. M6 had 19 of 225 plate interaction ratios over 1.0, peaking at 1.902 on level 1. The column axial and brace force comparisons also require review. See Checks and Ratios for differences between the deciding and supplementary checks.

Preserve the eight recorder remarks. Repeat Loma Prieta XY M0–M5 (plate shear only) and both M0 YX cases (three plate actions) after the original queue. The available NMV calculation uses simultaneous axial force, in-plane moment and shear. Even a six-channel recording does not demonstrate all plate capacity or connection checks.

The Devices sheet uses the individual device tags in Dampers.csv. In M6 XY, peak force occurs at level 25 on tag 710030. Travel peaks at level 13 on tag 710013. The grouped result assigns both peaks to 25. This review leaves the raw records intact. Device ratings and energy estimates remain numerical assumptions pending qualification.

## Audit and scope

The workbook includes [common frame detailing](../Frame/Nominal/DirectPull), [member studies](../MemberChecks), and the reinforcement records used by the 12 models. Their design hashes agree with [InstalledDesigns.csv](../Build/InstalledDesigns.csv). The Sources sheet provides archive links, record identities and SHA-256 values. The report explains the unresolved end cages, anchorage, free-edge slab restraint, plate transfer and alternative strength comparisons.

The review did not alter the 32 physical supports, mesh, constraints, gravity and seismic weights, damping, recorder set, queue or solver state. It is a sizing review for the thesis. Formal design and construction approval remain open.
