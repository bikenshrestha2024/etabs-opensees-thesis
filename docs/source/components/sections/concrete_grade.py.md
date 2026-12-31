# concrete_grade.py — source documentation

**Python source:** [components/sections/concrete_grade.py](../../../../components/sections/concrete_grade.py)
**Tests:** [tests/test_concrete_grade.py](../../../../tests/test_concrete_grade.py), [tests/test_strength_basis.py](../../../../tests/test_strength_basis.py)

## Cube or cylinder
M45 is a cube grade. Its cube strength fck is 45 MPa and its cylinder strength f'c is 0.8 × 45 = 36 MPa.

| Source | Strength in its formulas | How this was checked |
|---|---|---|
| NBC 105:2025 Annex A | Cube, fck | The annex uses the characteristic cube strength (register rows NA-0038, §1.2 p. 55, and NA-0206, §4.3 p. 68) |
| IS 456:2000 | Cube, fck | Cl. 6.2.2 and 6.2.3.1, p. 16, and Cl. 38.1, p. 69, read on page images |
| IS 13920:2016 | Cube, fck | It follows IS 456. Its symbol list was not read here |
| ACI 318, ASCE 7, ASCE 41, AISC 341 and 360 | Cylinder, f'c | ACI tests cylinders. The clause itself was not read here |
| PEER TBI, Naish et al. (L112) | Cylinder, f'c | They use the f'c of ACI |
| Mander et al. (1988) | Cylinder, f'co | The companion tests measured plain cylinders (L032). Bilgin and Plaku (L063) print "f'c = 0.8 fck (cylinder over cube)" in their Mander section, Eq. 32, p. 204. Mander's own sentence was not read here |
| EN 1992, fib Model Code 2010 | Cylinder first, cube second (C30/37) | Class tables of L066 and L079 |
| OpenSees ConcreteCM, Concrete01 and Concrete04 | Cylinder | They describe concrete in one direction, as a cylinder test does |

**Names.** `fck` and `cube` mean cube strength. `fc`, `fco`, `fcc` and `cylinder` mean cylinder strength. In the modules that hold values of papers, `fc_mpa` is the cylinder strength of that paper.

**One conversion.** `cylinder_strength(fck)` and `cube_strength(fc)` are the only conversions. A test searches the code for others.

| Formula | Strength it gets |
|---|---|
| Section design, shear and joints after NBC 105, IS 456 and IS 13920 | 45 MPa cube |
| Modulus 5000√fck of IS 456, for members, slabs and frame torsion | 45 MPa cube |
| Cover and wall web in the nonlinear model | 36 MPa cylinder |
| Confined strength after Mander | starts from 36 MPa cylinder |
| ACI and TBI limits of wall shear and coupling beams | 36 MPa cylinder |
| Rotation limits of the coupling-beam hinge (Naish Table 5) | 36 MPa cylinder |

**The 0.8 in NBC 105:2025 Annex A Eq. 5.2.2, p. 77.** The formula for the concrete shear strength prints 0.8 fck. Put the cube strength into it. This 0.8 belongs to the formula and stays 0.8 even with another conversion.

**The 0.8 of the conversion** is an assumption. Papers and classes support 0.78 to 0.83, and cylinder tests of the project would replace it. `OPENSEES_CYLINDER_FACTOR` changes it only for the grade of the research material path, which records it. The runs of the building always use 0.8.

**Corrected on 31 December 2026**
* The rotation limits of the coupling-beam hinge used the cube strength. With the cylinder strength they fall from 0.0425 to 0.0387 rad and from 0.0625 to 0.0587 rad in storeys 18 to 24. The other storeys change by less than 0.0001 rad. The finished runs keep the old limits. Their largest hinge rotation is 0.0078 rad, far below both. The Trial 3 runs use a frozen copy of the program. It has the old limits until it is built again from this code.
* The frame torsion of `definitions.py` and of the section window put the cylinder strength into the IS 456 modulus. With the cube strength the torsional stiffness is 11.8 % higher. The runs of the present building use another path, which already had the cube strength.

## What it does
One concrete grade input (`OPENSEES_CONCRETE_GRADE=M30|M35|M40|M45`, any M20 to M60) drives every grade-dependent concrete value in the research material assignment. [REF IS 456:2000 Table 2, Cl. 6.2.3.1] [REF LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md rows C01, C03, C09, C12]
- f'c = 0.8 fck (assumed cylinder conversion, the repo's existing M30 = 24 MPa choice; `OPENSEES_CYLINDER_FACTOR` changes it on the research material path, accepted range 0.6 to 1.0; Ec stays on the cube grade as in ETABS) for the frame cover and core.
- The grade report, the wall material and the frame torsion in `definitions.py` use IS 456 `Ec = 5000√fck` on the cube strength. See the [value recheck](../../../../LITERATURE/THESIS_VALUE_RECHECK.md#wall-steel-and-concrete) for the earlier difference.
- The ConcreteCM wall uses fib Model Code 2010 `fctm` and `et = fctm/Ec`. The power branch applies through 50 MPa cylinder strength and the logarithmic branch applies above it. Wall `fpcc`, `Ec`, `ft` and `et` follow the grade while `rc`, `xcrn`, `rt` and `xcrp` keep their selected card values.
- Mander confinement (f'cc, eps_cc, eps_cu) and the Concrete01 tangent follow f'co automatically in the literature confinement modes.
- Applied by `define_building_materials` in `research_building_materials.py`, which records the grade in its report (`concrete_grade`). Unset means the previous behaviour exactly.

## Literature cross-checks
- 0.8 factor: EN 1992-1-1 classes C20/25 to C50/60 imply 0.78 to 0.83; a 30-mixture test averaged 0.80. The ratio is not constant (strength level, specimen size, concrete type), so it stays an assumption. [REF register row C15; L079, L080, L081, L082, L083]
- fctm follows fib Model Code 2010 Eqs. (5.1-3a,b), registered at row C16. EN 1992-1-1:2023 remains a separate comparison.
- eps_c1 reported per grade, none applied (register row C01): fib MC2010 Table 5.1-8 interpolated (`mc2010_eps_c1`; L066 final table, L101 corroboration, L084 earlier draft, L085 software comparison), EN 1992-1-1:2004 0.7 fcm^0.31 (`en1992_eps_c1`), EN 1992-1-1:2023 Eq. 5.9 min(0.7 fcm^(1/3), 2.8) (`en1992_2023_eps_c1`). EN 1992-1-1:2023 Ecm = kE fcm^(1/3) is reported as `en1992_2023_ecm` for comparison with IS 456 (row C09).

## Limits
The unconfined peak strain stays at -0.002. The master index records the primary table review for L066 and L101. The earlier L084 draft prints a different C50 peak strain. The grade selection applies globally to the research model. The separate PEER boundary plan carries a specimen card, and `source_purity.py` rejects its combination with a grade-overridden web if `OPENSEES_REQUIRE_SINGLE_SOURCE=1`. The cylinder conversion remains an assumption pending project cylinder tests. The [grade sensitivity table](../../../validation/20261202_CONCRETE_PARAMETER_SENSITIVITIES.md) records the M30 to M45 values.

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-12-03 — exact concrete grade interval lookup

Replace the linear interval search with binary lookup after sorting the current 17 grade keys. Keep the lower interval at exact table knots (except the first grade), the same interpolation arithmetic, range checks, table values and mutable-table visibility. No new engineering formula, applied strain, material model or concrete grade default. Comparison only. Executed isolated CPython 3.13.5 Linux transcribed-kernel check using the actual 17 registered grade/strain pairs: 10,058 matching bit-pattern/error cases, repeated with an extra test-only grade, and linear-search guard red/green. For 10,000 deterministic random strengths, nine alternating timing pairs yielded median 10.233255 ms to 5.562859 ms (1.84x); no full material assignment or native solver timing. Regression against production source and fresh CI pending. Evidence: `engineering/agent_edits/2026-12-03/concrete-grade-interval.json`.

## 2026-12-05 source consolidation

L069 Cl. 6.2.3.1 confirmed on original PDF page image. `grade_properties` reads `is456_2000.cl6_2_3_1.Ec_coeff` (was `is4562000.ec_coeff` before the 2026-12-06 merge reconciled the duplicate) rather than retyping 5000. `EN1992_CLASSES` reads the L079 secondary 2004 design-aid rows `ec2_applied.*` (was `ec2_2004_design_aid.*`), retaining all seven existing class keys and values. The 2023 standard remains separate. Exact-output regression covers M20–M60 and all seven class entries. No material-default or cylinder-conversion change.
