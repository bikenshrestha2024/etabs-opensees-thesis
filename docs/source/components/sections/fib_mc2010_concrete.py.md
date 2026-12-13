# fib_mc2010_concrete.py

[REF L066] fib Model Code 2010 final text (Ernst & Sohn 2013). Sec. 5.1 read in full (book pp. 75-110); Secs. 7.2.3.1 (pp. 199-204) and
7.4.3.3-7.4.3.4 (pp. 260-262) read; the rest of the volume not read (index PARTIAL). L101 (Bulletin 65, March 2012 final draft) prints the
same Sec. 5.1 tables and equations that were compared. `concrete_grade.grade_properties` uses the `fctm` function for the ConcreteCM wall tensile input. The other listed relations support reference and sensitivity studies.

## Contents
Sec. 5.1 (mean values, sign convention: magnitudes returned)
- `table_5_1_8()`: Eci, Ec1, eps_c1, eps_c,lim and k for C12 to C120 (register `fib2010.t518.*`, printed values).
- `table_5_1_3()`, `implied_cylinder_ratios()`, `grade_for_cube()`: characteristic cube strengths; fck/fck,cube 0.778 to 0.833 for C20 to C50
  (IS M30 cube 30 -> C25, M45 cube 45 -> C35). The repo factor `concrete_grade.CYLINDER_FACTOR = 0.8` (ASSUMED) is not changed.
- `fctm` (Eq. 5.1-3a/3b), `fctk_min`/`fctk_max` (Eqs. 5.1-4/5), `table_5_1_5()` (printed values).
- `fracture_energy`, `grade_fracture_energy`: Eq. 5.1-9, GF = 73 fcm^0.18 N/m.
- `eci_from_fck` / `eci_from_fcm` (Eqs. 5.1-20/21, Table 5.1-6 aggregate factors), `lightweight_modulus` (Eq. 5.1-22).
- `alpha_i`, `reduced_modulus`, `table_5_1_7()`: Eqs. 5.1-23/24, secant modulus for elastic analysis.
- `compression_stress`, `grade_stress_strain`: Eq. 5.1-26 up to eps_c,lim. Sec. 5.1.8.1 gives no equation beyond eps_c,lim.
- `tension_stress` (Eqs. 5.1-29/30, uncracked), `crack_stress`, `crack_opening_w1`, `crack_opening_wc` (Eqs. 5.1-31/32; GF given in N/m
  and converted to N/mm for w1 = GF/fctm in mm; the area under the law equals GF).
- `interpolate`: linear interpolation between grades (not a Model Code rule; keeps `concrete_grade.mc2010_eps_c1` unchanged).

Sec. 7.2.3.1 (design values; characteristic/design strengths)
- `design_eps_c2`, `design_eps_cu2`, `design_n`, `design_eps_c3`: Table 7.2-1 relations, C12 to C100.
- `confined_design_concrete`: Eqs. 7.2-19 to 7.2-21. `design_confining_pressure_rect` / `_circular`: sigma2 expressions of Sec. 7.2.3.1.6.

Sec. 7.4.3.4 (seismic assessment, mean values)
- `eps_su_cyclic` (Eq. 7.4-29), `eps_cu2c_cyclic` (Eqs. 7.4-31 to 7.4-33), `confinement_effectiveness_rect` / `_circular`
  (Eqs. 7.4-34 to 7.4-36), `plastic_hinge_length` (Eqs. 7.4-38/39). Eqs. 7.4-28, 7.4-40, 7.4-41 are read but not implemented.

## Documented discrepancies (register `fib2010.discrepancy.*`)
- Table 7.2-1 eps_c1 differs from Table 5.1-8 at C12, C16, C45, C50, C55, C60 (by 0.1 per mille) although it refers to Table 5.1-8.
  The March 2010 draft value 2.5 at C50 reported earlier (unverified; L084 NEEDS_CONTEXT) equals the Table 7.2-1 value, not Table 5.1-8 of the final text.
- Table 5.1-5 C45 fctk,max 4.8 against Eq. 5.1-5 4.93 and Table 7.2-1 4.9.
- GF unit: Eq. 5.1-9 in N/m, the w1 definition says N/mm.
- Table 7.2-1 C100 eps_cu2/n/eps_cu3 do not follow the printed relations; C60 eps_cu3 printed ".9".
- Sec. 7.2.3.1.6 vs Eq. 7.4-34 confinement factors (factor 2 on the spacing terms); Eq. 7.2-10 k = 1.05 Ecm eps_c1/fcm vs Eq. 5.1-26 k = Eci/Ec1.
- Sec. 5.1.2 grade series omits C55, which every Sec. 5.1 table lists.

## Notes
- Printed-table rounding, not errors: eps_c1 rounded to 0.1 per mille (fcm/Ec1 differs by up to 0.105 per mille); Table 5.1-6 products rounded;
  Table 5.1-5 fctk values derive from rounded fctm (C60 fctk,min 3.1); Table 5.1-7 Ec from unrounded alpha_i Eci (C30 29.7).
- An earlier version of this guide called Eq. 5.1-27 a descending branch; Eq. 5.1-27 is the lightweight eps_lc1 relation.
- Tests: `tests/test_literature_batch_peer_papers_20261203.py::TestFibMC2010`, `tests/test_l066_fib_mc2010_20261205.py`.

## Cleanup notes (2026-12-06, task 4 review minors)
- Interpretation (not a verified fact): `confined_design_concrete` reads the 0.2 sigma2/fck term of Eq. 7.2-21 as an absolute strain, as EN 1992-1-1:2004 Eq. 3.27 does. The Table 7.2-1 note (p. 200) says the strains in its own formulas are in per mille; a per-mille reading of Eq. 7.2-21 would give a 1000 times smaller increment. The choice is documented here and in the test docstring; it is not settled by the text.
- `fib2010.t721.eps_c2.coeff` (0.085) and `fib2010.t721.eps_cu2.coeff` (35) are per-mille coefficients stored dimensionless; their meanings now say so. Other members of the same set are stored as strain (`eps_c2.base`, `eps_cu2.base`, `eps_c3.slope` via the per_mille unit). Evaluate the relations through this module, not by adding the raw coefficients to a strain.
- `fib2010.lightweight.rho_ref` unit corrected to kg/m3 (value 2200 unchanged); `fib2010.delta_f` locator now cites Eq. 5.1-1 (p. 77).
- `docs/validation/LITERATURE_CODE_MAP.csv` lists L067, L084, L101, L102 and L103 as CITED_IN_TESTS_ONLY only because the negative guard `test_only_l066_carries_fib_values` names them (asserting that no key carries those IDs). That is not test coverage of those sources.
