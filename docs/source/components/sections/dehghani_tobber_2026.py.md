# dehghani_tobber_2026.py

[REF L020] [REF L022] Dehghani and Tobber, Structures 83 (2026) 110897. Comparison-only; the 2-4 R_OTG range is a finding for 30 to 70 storey Canadian/US archetypes, not an NBC 105 rule.

## Contents
- `alpha_f` (Eq. 3) and inverse `ko_from_alpha_f`; `outrigger_yield_moment` (Eq. 5), `outrigger_yield_moment_from_damper` / `damper_yield_force` (Eq. 4), `wall_base_yield_moment` (Eq. 6), `effective_wall_r` (Eq. 9), `beta_r` (Eq. 8).
- `table_1(stories)`, `prototypes(stories)`, `prototype_count()` (990), `reported_counts()`, `spectral_matching_range`.

## Notes
- Earlier open item resolved: 990 prototypes follow from Table 1 only if alpha_f = 0 is crossed with every R_OTG (210 + 180 + 210 + 180 + 210). The reported 45,540 analyses equal 2 x 990 x 23; the factor 2 is not explained in the text.
- Not implemented: the story-drift definition (Eq. 7) and the results.
- Tests: `TestDehghaniTobber`.

## L022 section: Dehghani and Tobber, Soil Dyn. Earthq. Eng. 210 (2026) 110576 (controlled rocking core wall with damped outriggers)

[REF L022] doi:10.1016/j.soildyn.2026.110576. Read in full 2026-12-04 (all 16 pages: text layer plus rendered page images; Fig. 14a and Fig. 4 at 220-260 dpi, the other pages at 110-200 dpi; the Supplemental Material is not part of the PDF and was not read). Register keys `dehghanisde2026.*` (376 keys, source `L022`); the L020 keys stay `dehghani2026.*`.

### Functions added
- `series_axial_stiffness` (Eq. 1), `outrigger_rotational_stiffness` (Eq. 2, see discrepancy below), `rectangular_shear_area` (Av = 5/6 Ao,g).
- `max_to_base_moment_ratio` (M/Mb of Figs. 12-13), `response_ratio_to_baseline` (Figs. 9 and 14).
- `table5_period`, `table3_full_factorial_count`, `table6_records`.
- Eqs. 3-6 (alpha_f, M_o,y, M_b,y) are the same definitions as L020 and are NOT duplicated: use `alpha_f`, `ko_from_alpha_f`, `outrigger_yield_moment`, `wall_base_yield_moment` above. Eqs. 7-10 (equation of motion, internal force vector, rotations, tangent stiffness) are conceptual matrix statements with no numbers and are not implemented.

### What was registered (provenance class in each key's meaning text)
DIRECT_PUBLISHED: Sec. 2 modelling statements (Av = 5/6, 0.7 Ec Ig, 100 kg/m2), shake-table specimen data (scales, masses, strands, geometry, Fig. 4 annotations), Table 1 (validation inputs), Table 2 (experiment against simulation), Table 3 (design space), Table 4 (prototype geometry), Table 5 (30 periods), Table 6 (23 records, 9 columns each), counts and selection limits, and the figure-independent numbers quoted in Sec. 4 and 6. DIGITIZED: three points of Fig. 14a (about +-0.02). DOCUMENTED_DISCREPANCY: 11 keys below. Not registered: Figs. 5, 7, 8, 10, 11, 12, 13 and the other panels of Fig. 9 and Fig. 14 (qualitative reading only), the Supplemental Material, field-classification strings, station names.

### Paper-internal inconsistencies (recorded, none resolved)
1. Eq. 2 first term `2 Ls/(Go Av Lo)` is 1/force, the other terms are 1/(force x length). The function defaults to the consistent power 2 (it equals a Timoshenko cantilever derivation for Lo = 2 Ls, tested) and offers the printed power 1.
2. Table 1: Ko = 2.84e8 kN m/rad with Eq. 3 gives alpha_f = 0.9994, not 0.61; reading Ko as N m/rad (2.84e5 kN m/rad) gives 0.624.
3. Table 3 multiplies to 1260 combinations (630 without beta); the text reports 990 prototypes (the number L020 reports for a different design space) and 45,000+ analyses (990 x 23 x 2 = 45,540, the same figure as L020).
4. Sec. 3 says at most two records per event; Table 6 holds three Chi-Chi and three Landers records.
5. Scaling range: 0.2 T and 2.0 T of the Table 5 periods give 0.127 s and 5.98 s, the text says 0.4 s and 7.0 s. L020 uses 1.5 T for the upper limit.
6. Table 2 drift difference printed 5.8 (computed 5.88); the text calls it roof displacement, the table roof story drift.
7. Flange thickness 152 mm (text) against 150 mm (Fig. 4c).
8. Fig. 14 against the text: the figure shows base-rotation ratios near 0.26 (74 percent reduction) where the text says up to about 50 percent, and the 20-story alpha_f = 0.9 ratio rises with Rw where the text says higher Rw gives greater reduction.
9. Fig. 6 defines beta as a ratio of activation moments, Sec. 3 and Table 3 as a ratio of forces; Table 1 uses beta = 1.2, outside the studied 0.25 and 1.0.

### Not derivable from the paper
Story height (so Ig/h of Table 4 and the prototype heights are not checkable), Ig, the outrigger beam and column sections of the prototypes, Lo, Ls, kc and kd of the specimen (so Ko of Table 1 cannot be recomputed from Eq. 2), the lever arm connecting Fb,y to Mb,y, the f'c behind Ec = 35734.7 MPa, the single-component hysteresis parameters of the SelfCentering and Steel01 materials. These stay NOT_IN_SOURCE.

### Applicability to the thesis building (comparison only)
The paper models a 2D elastic core wall that rocks on a SelfCentering base spring (base moment capped at Mb,y = MbE/Rw) with ONE outrigger spring at 0.7H or the roof; the thesis building is a fixed-base 25-storey asymmetric 3D RC core-wall building with nonlinear walls (hinge region at the base, not an uplift interface), FVD/BRB outriggers and NBC 105:2025 Soil C records. Transferable only as definitions and post-processing: series stiffness of column and damper, alpha_f and R_OTG, M/Mb and ratio-to-baseline reporting. Not transferable: any trend or number (R_OTG about 4, 38-82 percent drift ratios, 50 percent M/Mb reduction, 40 percent base-rotation reduction), because rocking-base moment capping is the cause of the amplification being studied and it is absent from the thesis wall. The paper itself excludes P-Delta, shear-governed walls and 3D effects. No production code calls this module (tested); no model value was changed.

### Tests
`tests/test_dehghani_tobber_sde_l022_20261204.py`: scale factors from 1/6.5, level spacing, Table 2 differences, Table 1 alpha_f and Ko units, Eq. 1 limits, Eq. 2 against an independent cantilever derivation and a unit-change check, M/Mb helper, Table 3 counts, Table 5 monotonicity, Table 6 selection checks, Fig. 14 contradictions, index row. A passing test is not engineering acceptance and says nothing about the 25-storey model.

