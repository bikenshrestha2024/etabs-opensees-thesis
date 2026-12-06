# concrete_grade.py — source documentation

**Python source:** [components/sections/concrete_grade.py](../../../../components/sections/concrete_grade.py)
**Tests:** [tests/test_concrete_grade.py](../../../../tests/test_concrete_grade.py)

## What it does
One concrete grade input (`OPENSEES_CONCRETE_GRADE=M30|M35|M40|M45`, any M20 to M60) drives every grade-dependent concrete value in the research material assignment. [REF IS 456:2000 Table 2, Cl. 6.2.3.1] [REF LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md rows C01, C03, C09, C12]
- f'c = 0.8 fck (assumed cylinder conversion, the repo's existing M30 = 24 MPa choice; override with `OPENSEES_CYLINDER_FACTOR`, accepted range 0.6 to 1.0; Ec stays on the cube grade as in ETABS) for the frame cover and core.
- Ec = 5000 sqrt(fck) (IS 456) for section torsion and the Concrete04 core.
- fctm = 0.3 f'c^(2/3) (EN 1992-1-1 Table 3.1 / fib MC2010 formula; EN 1992-1-1:2023 Table 5.1 confirmed in the standard text; the formulas are read from `verified_source_values.py`) and et = ft/Ec for the ConcreteCM wall card; wall fpcc, Ec, ft, et follow the grade while shape terms (rc, xcrn, rt, xcrp) stay.
- Mander confinement (f'cc, eps_cc, eps_cu) and the Concrete01 tangent follow f'co automatically in the literature confinement modes.
- Applied by `define_building_materials` in `research_building_materials.py`, which records the grade in its report (`concrete_grade`). Unset means the previous behaviour exactly.

## Literature cross-checks
- 0.8 factor: EN 1992-1-1 classes C20/25 to C50/60 imply 0.78 to 0.83; a 30-mixture test averaged 0.80. The ratio is not constant (strength level, specimen size, concrete type), so it stays an assumption. [REF register row C15; L079, L080, L081, L082, L083]
- fctm: EN 1992-1-1 / fib formula for grades up to C50 (register row C16).
- eps_c1 reported per grade, none applied (register row C01): fib MC2010 Table 5.1-8 interpolated (`mc2010_eps_c1`; L066 final table, L101 corroboration, L084 earlier draft, L085 software comparison), EN 1992-1-1:2004 0.7 fcm^0.31 (`en1992_eps_c1`), EN 1992-1-1:2023 Eq. 5.9 min(0.7 fcm^(1/3), 2.8) (`en1992_2023_eps_c1`). EN 1992-1-1:2023 Ecm = kE fcm^(1/3) is reported as `en1992_2023_ecm` for comparison with IS 456 (row C09).

## Limits
eps_c0 stays -0.002; strength-dependent comparison strains are reported but not applied. The master index records a partial primary-source review of the final 2013 table (L066) and corroboration against the March 2012 final draft (L101); the earlier March 2010 draft (L084) prints a different C50 peak strain. The final table's 17 grades are registered, while full-document verification remains pending. This is inherited source evidence, not a fresh full-text reading. The ETABS-exported elastic model, hoop and bar steel, and the PEER specimen shape parameters are not changed by the grade. This is a global research override, not source-object grade assignment. An optional PEER boundary plan independently defines the boundary specimen card. Grade-overridden web plus specimen boundary is mixed-source; source_purity.py rejects that combination when OPENSEES_REQUIRE_SINGLE_SOURCE=1. The production grade_properties function still uses 0.3 fc^(2/3) above 50 MPa cylinder strength, outside the cited formula's range; the separate EN 2023 comparison function uses the higher-strength branch but is not applied. This is a documented modelling limitation, not a change to the production formula. The cylinder conversion is an assumption; cylinder tests supersede it. The grade table (M30 to M45) is in [docs/validation/20261202_CONCRETE_PARAMETER_SENSITIVITIES.md](../../../validation/20261202_CONCRETE_PARAMETER_SENSITIVITIES.md). Not native acceptance.

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-12-03 — exact concrete grade interval lookup

Replace the linear interval search with binary lookup after sorting the current 17 grade keys. Keep the lower interval at exact table knots (except the first grade), the same interpolation arithmetic, range checks, table values and mutable-table visibility. No new engineering formula, applied strain, material model or concrete grade default. Comparison only. Executed isolated CPython 3.13.5 Linux transcribed-kernel check using the actual 17 registered grade/strain pairs: 10,058 matching bit-pattern/error cases, repeated with an extra test-only grade, and linear-search guard red/green. For 10,000 deterministic random strengths, nine alternating timing pairs yielded median 10.233255 ms to 5.562859 ms (1.84x); no full material assignment or native solver timing. Regression against production source and fresh CI pending. Evidence: `engineering/agent_edits/2026-12-03/concrete-grade-interval.json`.

## 2026-12-05 source consolidation

L069 Cl. 6.2.3.1 confirmed on original PDF page image. `grade_properties` reads `is456_2000.cl6_2_3_1.Ec_coeff` (was `is4562000.ec_coeff` before the 2026-12-06 merge reconciled the duplicate) rather than retyping 5000. `EN1992_CLASSES` reads the L079 secondary 2004 design-aid rows `ec2_applied.*` (was `ec2_2004_design_aid.*`), retaining all seven existing class keys and values. The 2023 standard remains separate. Exact-output regression covers M20–M60 and all seven class entries. No material-default or cylinder-conversion change.
