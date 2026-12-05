# lopez_2022_esfi_validation.py

[REF L036] Lopez, Massone and Kolozvari (2022), *Validation of an efficient shear-flexure interaction model for planar reinforced concrete walls*, Engineering Structures 252, 113590, doi:10.1016/j.engstruct.2021.113590 (12 pages).

**Python source:** [components/sections/lopez_2022_esfi_validation.py](../../../../components/sections/lopez_2022_esfi_validation.py)
**Tests:** [tests/test_lopez_2022_esfi_l036_20261204.py](../../../../tests/test_lopez_2022_esfi_l036_20261204.py)
**Registry keys:** `lopez2022.*` in [verified_source_values.py](verified_source_values.py.md), listed in [LITERATURE/Components/VERIFIED_SOURCE_VALUES.md](../../../../LITERATURE/Components/VERIFIED_SOURCE_VALUES.md)

## Applicability (read this first)
REFERENCE ONLY. The paper validates the **planar** E-SFI element (SFI-MVLEM with a calibrated horizontal normal strain, 6 degrees of freedom per element) in an in-house OpenSees build, on a 252-wall shear strength database and on ten isolated planar walls (M/(V lw) 0.44 to 3.0, constant axial load, quasi-static). The thesis walls are the 3D E-SFI-MVLEM-3D element (L007), unconfined FSAM web regions and PEER/nominal M30 materials held in other cards. Nothing in this module is imported by the building model, a material card or a launcher (a test asserts this), no default changes, no NLTHA is run, and no native ETABS/OpenSees acceptance is implied.

The E-SFI calibration differs from the FSAM cards, and both are kept (single-source rule, no merging): eta 0.35 for every wall here, against 1.0 (slender) in L094 and 0.8 in PEER 2015/12; dowel alpha 0.005 (flexure-controlled and medium-rise) against 0.01 in L094 and the PEER card; alpha 0.0001 (shear-controlled) against 0.001 in L094 (SFI-MVLEM-SQ); SteelMPF a2 0.15 as in L094 (RW2 0.0015 in both). These are flagged `DIFFERS_DOCUMENTED` in the register and recorded in `lopez2022.discrepancy.*`.

## Contents
- `horizontal_normal_strain(rho_h, gamma_xy)`: Sec. 2, eps_x = 0.55 (1 + rho_h)^-60 (1 - 3^(-800 |gamma_xy|)) |gamma_xy|. The paper does not state the unit of rho_h; only a ratio (0.0033) gives a meaningful value (percent 0.33 gives a factor of about 1e-8), so the function requires a ratio up to 0.1. This unit is an ASSUMED reading, not printed.
- `plastic_hinge_length_m`: Sec. 4.2, 0.5 lw for M/(V lw) above 1.0, otherwise 2.0 tw (Arteta 2015).
- `wall_class`, `dowel_alpha`: Sec. 1 classes (shear below 1.5, flexure above 2.5) and the Sec. 4.2 alpha rule (0.0001 shear-controlled, 0.005 otherwise).
- `concrete_tension_strength_mpa`: ft = 0.31 sqrt(f'c) (Belarbi and Hsu 1994).
- `steel_card`, `discretisation`: Table 3 steel values with E0 200000 MPa, R0 20, a1 18.5, a2 0.15 (0.0015 for RW2); 6 elements and 6 macro-fibres (8 and 8 for RW2).
- `aci318_19_alpha_c`, `aci318_19_shear_stress_ratio`: the ACI 318-19 Eq. 18.10.4.1 expression as reported in Sec. 3 (CODE_SPECIFIED); with Table 2 it reproduces the printed Vmax/Vn column within about 0.02 (rounding of the printed Vmax/(Acw sqrt(f'c)); Acv taken equal to Acw).
- `specimen`, `table4_column`: Table 2, Table 3 and Table 4 values from the registry.

## Page coverage (12 of 12 pages)
| Page | Content | Read as |
|---|---|---|
| 1 | abstract, introduction, wall classes (Sec. 1) | text |
| 2 | Sec. 2 (E-SFI idealisation, eps_x equation, FSAM, Fig. 1, Fig. 2) | text + image (equation checked on the image) |
| 3 | Sec. 2.2, Figs. 3 and 4, Table 1, Sec. 3 start | text + image (Fig. 3a Gc = 0.4 Ec and tau_cr = eta sigma_cr read on the image) |
| 4 | Fig. 5 (sensitivity scatter and trend lines, no printed coefficients) | image |
| 5 | Tables 2 and 3, rest of Sec. 3, Sec. 3.1 start | text + image |
| 6 | Sec. 3.1, Sec. 4 start, Fig. 6 (hysteresis plots, no numbers) | text |
| 7 | Sec. 4.1 to 4.3 (calibration, discretisation, hinge length) | text |
| 8 to 10 | Figs. 7 and 8, Sec. 4.4, 4.5, 4.6 start | text (figures qualitative, not digitised) |
| 11 | Fig. 9, Table 4, Sec. 5 | text + Table 4 checked against its Average and COV rows |
| 12 | conclusions end, references | text (references not individually verified) |

## Registered (provenance class is the first words of each key's meaning)
- DIRECT_PUBLISHED: element description (2 nodes, 3 dof, 6 dof, c = 0.4, Gc = 0.4 Ec), the eps_x constants, eta, both dowel alphas, steel E0, R0, a1, a2, a2 of RW2, ft coefficient, et, rt, meshes, Lp rules, wall classes, the shear database statistics (252 walls, mean 1.04, COV 0.23, max 1.83, min 0.54, 70 percent in 0.8-1.2, ACI COV 0.37, max 1.93, min 0.21, 19 percent flexural, 28 and 15 percent axial), Table 1 ranges, sensitivity variations (10, 20, 30 percent), Table 2 (100 numbers), Table 3 (90 numbers; the five dashes of the confined columns are not registered), Table 4 (40 ratios plus Average and COV rows, 8 numbers).
- CODE_SPECIFIED: ACI 318-19 alpha_c 0.25 and 0.17, aspect-ratio limits 1.5 and 2.0, 0.83 cap, lambda 1.0 (as printed in the paper).
- DERIVED_FROM_PUBLISHED: 2 nodes x 3 dof = 6.
- DOCUMENTED_DISCREPANCY (5): Table 1 axial load printed 0.0%-0.27% against the text 0.27 f'c lw tw; two misprinted specimen labels in Sec. 4.5; the three differences against L094 and PEER 2015/12 listed above.

## Checks that went beyond reading
- Table 4 Average and COV rows reproduce from the ten printed ratios with the sample standard deviation (all four metrics within the printed rounding).
- Table 2 Vmax/Vn reproduces from Vmax/(Acw sqrt(f'c)) and the ACI expression for all ten walls (three squat walls sit on the 0.83 cap), deviations at most 0.02.
- Table 3 ft equals 0.31 sqrt(f'c) within 0.01 MPa for all ten walls (RW-A20-P10-S63 and RW-A15-P10-S51 differ by about 0.006 MPa, within the rounding of the printed one-decimal f'c).
- RW-A15-P10-S78 geometry, rho_h, f'c, strain at peak and et agree with L043/L006 within rounding; fy 476 MPa here against 474.6 MPa in L043 (different sources, both kept).

## Not applicable to the thesis
The planar element, in-house OpenSees build, pedestal-anchored test walls, the shear database and the 10-wall calibration; the paper has no ground-motion, damping, outrigger or damper content. The paper itself says the model cannot reproduce rebar buckling, shear sliding or lateral instability degradation. Figure data (Figs. 5 to 9) were not digitised.
