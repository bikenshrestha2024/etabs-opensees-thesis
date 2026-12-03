# wall_axial_tension.py

Formulae of Ji, Cheng and Xu (2018, Engineering Structures 167, 132-142, L014) for RC walls under coupled axial tension and shear. Relevant where outrigger and core overturning put a wall pier or core-wall edge in tension. Comparison and screening only; nothing here is applied to the building model.

| Function | Paper | Note |
|---|---|---|
| `nc_index`, `ns_index`, `tension_class` | Eqs. 1-2, Sec. 2.2 | nc up to 1 low, up to 2 moderate (shear-sliding), above 2 high (sliding); the paper's grouping, not design limits |
| `shrinkage_tensile_strain`, `cracking_force` | Eqs. 4-5 | eps_sh = -0.0004 default |
| `stramandinoli_alpha`, `sigma_ct_stramandinoli`, `sigma_ct_collins_mitchell` | Table 4, Eqs. 9-10 | tension stiffening of cracked concrete; the CEB-FIP MC90 trilinear form (Eq. 11) is held as constants only |
| `cracked_shear_stiffness`, `lateral_stiffness` | Eqs. 12-13 | strut-and-tie after Moehle, 45 degree cracks, k = 1.2, (EI)cr = 0.35 EI |
| `jgj3_2010_shear` | Eq. 14 | reproduces the paper's Table 6 JGJ column within 0.3 % for hw0 = 1350 mm (0.9 hw, inferred) |
| `aci318_14_shear` | Eqs. 15-17 | printed form; Table 6 ACI column is **not** reproduced (misses by more than 5 % for at least one specimen), recorded in the tests |

Data: register keys `ji2018.*` (117 values: specimens, Tables 1-3, 6, model constants). Test results quoted by the paper: shear strength falls about 0.35 per unit nc; sliding strength 24-33 % of the no-tension wall; SW5 lateral stiffness about 20 % of SW6.
Not reproduced: Table 2 ns from the stated bar counts (the paper does not print As), the ACI Table 6 values, and Figs. 9-11, 13 (plots).
Tests: `tests/test_wall_axial_tension_20261203.py`.
