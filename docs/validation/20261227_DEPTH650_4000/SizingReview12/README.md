# Depth650 · Loma Prieta XY and the first 12 completed intervals

[Excel workbook](Depth650_Loma_Prieta_XY_M0-M6_12_windows_2026-12-28.xlsx) · [Word report](Depth650_Loma_Prieta_XY_M0-M6_12_windows_2026-12-28.docx) · [Source snapshot](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/4c5f9b39ade0ebe85e7c673fd60044c0dad6872b/docs/validation/20261227_DEPTH650_4000)

**Hold the existing schedule for comparison. Final member sizing remains open.** At 19:44 Nepal time on 28 December 2026, 12 of 133 diagnostic windows had finished. Seven others were running, 114 were waiting and none had failed. The review excludes running jobs. No full-duration response is represented.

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
