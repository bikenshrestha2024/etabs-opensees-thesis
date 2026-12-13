# outrigger_damper_literature.py — source documentation

**Python source:** [components/sections/outrigger_damper_literature.py](../../../../components/sections/outrigger_damper_literature.py)
**Values:** `components/sections/verified_source_values.py` (keys `lak2023.*`, `kim2017.*`, `kavyashree2022.*`, `xue2023.*`, `kamgar2017.*`, `shayanfar2020.*`, `kamgar2019.*`)
**Tests:** [tests/test_outrigger_damper_literature_20261209.py](../../../../tests/test_outrigger_damper_literature_20261209.py)

## What it does
Reference relations and printed numbers from seven papers read on 2026-12-09 (L122–L128). L129 (Kasliwal et al. 2026 review) is indexed, partly read, and contributes no value. Nothing here changes a model, a damper card, an NBC 105:2025 load or a default.

| Paper | Functions |
|---|---|
| L122 Lak 2023 | `lak2023_table2`, `lak2023_closed_form_c_kN_s_per_mm`, `damper_force_kN` |
| L123 Kim and Kang 2017 | `kim2017_total_mass_kg`, `kim2017_passive_average_j` |
| L124 Kavyashree 2022 | `kavyashree2022_cpdamp_kNms`, `_core_area_m2`, `_core_inertia_m4`, `_mass_per_m_readings`, `_peak_reduction` |
| L125 Xue 2023 | `xue2023_equivalent_c`, `_similitude_c_scale`, `_ke`, `_working_efficiency`, `_ke_min`, `_jgj297_ko_min` |
| L126 Kamgar and Rahgozar 2017 | `kamgar2017_eta`, `_mu`, `_spring_k`, `_optimum_alpha(load, mu, eta)`, `_rigid_limit(load)` |
| L127 Shayanfar 2020 | `shayanfar2020_verification_difference` |
| L128 Kamgar and Rahgozar 2019 | `kamgar2019_roof_reduction`, `_axial_reduction` |

Lak et al. Table 2, printed p. 1078 / PDF p. 14, gives nonlinear coefficient/exponent pairs `(22, 0.41)` for CFD and `(30, 0.35)` for physical testing. The coefficients carry exponent-specific units. The register compares their force predictions at 100 mm/s. [Worked calculation and full citation](../../../../LITERATURE/THESIS_VALUE_VERIFICATION.md#storey-13-fluid-viscous-dampers)

## Rules
- One paper per component. Damper values (L122, L125) are comparison values only; a thesis FVD card keeps its own single source.
- Units: the register stores canonical units (damper C in kN/(mm/s)^a or kN/(m/s)^a, Cvis in kN s/m, viscosity in Pa s, acceleration in g); `damper_force_kN` takes C in kN/(mm/s)^a and v in mm/s.
- `kamgar2017_optimum_alpha` solves the paper's Eqs. 12, 15 and 18 (x/L measured from the base). The tests check all three against an independent numerical energy optimisation, which settles the typeset ambiguity in the mu^2 terms of Eq. 15 (read as mu^2/3 and 2 mu^2/3).
- Printed inconsistencies are kept as `DOCUMENTED_DISCREPANCY`: Kim Table 3 against text (1.1071 / 1.1072), Kavyashree mass per metre and the "50 %" viscous reduction, Kamgar 2017 Sect. 4.3 (0.677 against 0.667). Kamgar 2019 prints E = 20.4e8 N/m2 (about 2 GPa), stored as printed and not used.
- Semi-active (MR) results, the steel-plate-wall equations and the review's summary percentages are outside the thesis passive FVD/BRB RC scope.

## L172 Morales-Beltran et al. 2018 (doi:10.1002/tal.1554), added 2026-12-10

`morales2018_optimum(configuration)` returns the optimum linear (exponent 1) damped-outrigger data of the paper's 210 m, 60-storey 2D Diana-FEA model: single damped outrigger at lambda 0.7 to 0.8 with Cd 9.6e4 kN*s/m (zeta 8 %), double damped at 0.5H plus 0.8H (Cd 1.68e5 and 3.84e5, zeta 8.8 %), combined damped 0.5H plus fixed 0.7H (zeta 8.6 %). `morales2018_position_check(lambda_h)` says whether a single damped outrigger lies inside the 0.7 to 0.8 band. Both are reference only: Cd depends on that model's core and outrigger stiffness and is not transferable to the 25-storey 3D model. Two findings matter for the lots: a damped outrigger placed with a conventional outrigger *below* it lowers the achievable damping, and two fixed outriggers lower damping to 1.4 to 1.8 % (below the 2 % bare structure). Cd units are kN*s/m because the paper uses exponent 1; the 20 other values (Table 5 sizes, Table 6 cost changes, Table 7 energy ratios) are in `verified_source_values.py` under `morales2018.`. Test: `tests/test_morales2018_fvd_20261210.py`.
