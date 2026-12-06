# 2026-12-06 MERGE origin/main (943ccf88) into feat/20261202-confinement-switch (8eb5cbea): reconciliation record

Model label: UNKNOWN (not observed). Agent: Plan 2 Task 8 integration implementer. Scope: literature registry, index and generated registers only. No EDB, model default, solver, gravity or GUI change. NBC 105:2025 governs; all affected values are REFERENCE_ONLY / SUPPLEMENTARY_NOT_NBC literature data. Preflight: AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL, LITERATURE_VALUES_AND_NLTHA.md read (32 supports + 44 wall mesh points; gravity 1.0D+1.0L; seismic weight NBC 105:2025 Table 5-1; untouched).

## Text conflicts and how they were resolved

| File | Resolution |
|---|---|
| `components/sections/verified_source_values.py` (CANONICAL) | Union: main's `damping_si` (`kN/(m/s)^a`) plus the branch categories (line_load, cost*, curvature, unit_weight, mass_kg). Both UNITS entries kept (`kN/(m/s)^a`, `N/(m/s)^a` from main; `percent`, `ft`, `min`, ... from the branch). |
| `docs/source/components/sections/rayleigh_damping_charney2008.py.md` | Both sides kept; Tests line lists `TestCharney2008`, `TestCharney2008FullRead`; main's original-source recheck section kept. |
| `docs/source/components/sections/verified_source_values.py.md` | Both sections kept, plus a merge section describing this reconciliation. |
| `LITERATURE/MASTER_LITERATURE_INDEX.csv` | 3-way merge by ID (script, csv module, CRLF, no BOM, minimal quoting as on the branch). 106 rows (main added L104, L105). 9 cells changed on both sides were concatenated (branch text, then `origin/main (merged 2026-12-06): <main text>`): L011, L028, L037, L045, L050, L051, L052 (PDF_inventory), L052 (Thesis_relevance), L059. In L051 main's token `PRIMARY_READ_PARTIAL:` was reworded to "earlier partial primary read on origin/main (superseded by the branch full-read ledger):" because the branch ledger 20261205_L051 covers all 27 pages; the information is kept, only the classifier token changed. L059 keeps main's READ_IN_FULL (main read the original PDF sha256 ba46c287...; the branch had no copy, NEEDS_CONTEXT kept as text). |
| Generated: `LITERATURE/Components/VERIFIED_SOURCE_VALUES.csv/.md`, `LITERATURE/REMAINING_VERIFICATION_LIST.csv/.md`, `docs/validation/LITERATURE_CODE_MAP.csv/.md` | Regenerated with `tools/build_verified_values_register.py`, `tools/build_remaining_literature_list.py --offline`, `tools/audit_literature_code_map.py` (after `git add`); all `--check` UP_TO_DATE. `build_component_parameter_register.py --check`, `build_concrete_parameter_register.py --check`, `audit_nltha_literature_use.py --check` UP_TO_DATE; `build_nltha_vv_register.py` produced no diff. |

## Duplicate detection

Method: (1) the merged registry was executed with a recording `_add` (no assert): 0 identical keys registered twice. (2) Keys new on each side since the merge base 17c791f8 were grouped by source L-number: 13 sources received keys on both sides (L011, L015, L016, L024, L025, L062, L063, L064, L069, L072, L077, L079) plus L104 (main) vs L078 (branch), the same standard. (3) Each of main's 211 new keys was matched by meaning, printed value, unit and locator to the branch keys of the same paper (value-only coincidences such as 10 kN normal force vs 10 m outrigger span were rejected by hand).

Result: 202 duplicated published quantities; 1 same quantity with a differing value; 8 values unique to main (4 of them re-registered under the branch prefix after a page check).

## Decision rule

The branch key is kept as the one canonical registration in every duplicate: it comes from a full read with a coverage ledger (engineering/agent_edits/20261205_*), a journal/clause page locator and a provenance class; main's intake keys came from a Markdown converter intake (REFERENCE_ONLY, PDF-page locators) and duplicate those values exactly. Two improvements from main were adopted onto the canonical keys instead of being lost: the `damping_si` unit for the printed SI damper coefficients (`ozkaya2026.fvd.C_printed_kN_per_mps_alpha`, `zhou2013.damper.C_printed_N_per_mps_alpha`, previously dimensionless placeholders). Consumers of the dropped keys were repointed with unchanged outputs: `components/sections/literature_parameter_sets.py` (explicit `_pick` maps; new `ozkaya2026_device()`, `zhou2013_device()`), `33_COMPARE_OUTRIGGERS.py`, `components/sections/concrete_grade.py` (production; values identical, `tests/test_concrete_grade.py` literal check passes), `tools/build_verified_values_register.py` (BY_CONSTRUCTION now on `is456_2000.cl6_2_3_1.Ec_coeff` and `ec2_applied.*`; the branch's MATCH rows for those keys became register-to-register after the repoint and were removed).

## Values differing or unique

| Main key | Value | Decision |
|---|---|---|
| `lin2023_friction.specimen_height` | 9 m (abstract) | Differs from `lin2023.spec.height` 8650 mm (Sec. 2.1, p. 1597; abstract and Sec. 1 of the L025 PDF say "9-m-tall", checked). Re-registered as `lin2023.discrepancy.specimen_height_abstract` (DOCUMENTED_DISCREPANCY), not dropped. |
| `heo2008.simulations_per_record` | 9 | Unique; L062 p. 4 checked ("a set of nine simulations"). Re-registered as `heo2008.model.simulations_per_record` (DIRECT_PUBLISHED) so the heo2008 prefix keeps one provenance convention (branch test `test_every_new_key_has_its_source_and_one_provenance_class`). |
| `is13920_2016.amd2.grade_415/500/550` (L104) | 415/500/550 MPa | Unique; L078 PDF p. 31 checked (Amd 2 Cl. 5.3.1(d)). Re-registered as `is13920_2016.amd2.cl5_3_1.grade_*` (L078) so the is13920_2016 prefix keeps one source and the edition string (branch test `TestProvenance`). |
| `lin2023_friction.surfaces`, `normal_low/mid/high` | 2; 5/10/20 kN | Unique, kept unchanged under main's keys. |

## Index: L078 vs L104 (IS 13920:2016)

Same standard and edition (IS 13920:2016 First Revision + Amd 1 2017 + Amd 2 2020, reaffirmed 2021, 33 pp). sha256: L078 upload 1bdc61b2bcba0b4be3e0644bb2b3cf11cb52150b5714e90bf7935f263c0b52af (1,730,111 bytes); main's L104 recovered copy 89535cebd2bd929a44f438c7d8d144be714b3c6daed42d4efdfa724c8c567bcb (1,730,127 bytes; main's batch-4 table records the L104 converter input as 1,730,111 bytes, equal to the L078 upload). The files differ bytewise, so both IDs are kept with a version-relationship note in each row (L104 note also corrects main's "L078 retains 1993 edition", which predates the branch retitle). All register values are held once under L078; no IS 13920:1993 value is registered under either ID. L104 now carries the PARTIAL marker (main's own record: selected clauses and amendment pages checked). No other duplicate document was found by sha256, DOI or normalised title across the 106 rows.

## Full key map (202 dropped main keys -> canonical branch key)

| Dropped (origin/main) | Printed | Source | Canonical (branch) | Printed | Note |
|---|---|---|---|---|---|
| `bilgin2024.frame1.Tx` | 0.55409 s | L063 | `bilgin2024.case4.T_x` | 0.55409 s |  |
| `bilgin2024.frame1.Ty` | 0.54321 s | L063 | `bilgin2024.case4.T_y` | 0.54321 s |  |
| `bilgin2024.frame1.column_axial_force` | 358 kN | L063 | `bilgin2024.case4.column_axial` | 358 kN |  |
| `bilgin2024.frame1.stories` | 4 1 | L063 | `bilgin2024.case4.floors` | 4 1 |  |
| `bilgin2024.frame1.target_displacement` | 448 mm | L063 | `bilgin2024.case4.target_disp` | 448 mm |  |
| `bilgin2024.frame1.weight` | 6830.04 kN | L063 | `bilgin2024.case4.weight` | 6830.04 kN |  |
| `bilgin2024.frame2.Tx` | 0.76456 s | L063 | `bilgin2024.case7.T_x` | 0.76456 s |  |
| `bilgin2024.frame2.Ty` | 0.75352 s | L063 | `bilgin2024.case7.T_y` | 0.75352 s |  |
| `bilgin2024.frame2.stories` | 7 1 | L063 | `bilgin2024.case7.floors` | 7 1 |  |
| `bilgin2024.frame2.target_displacement` | 784 mm | L063 | `bilgin2024.case7.target_disp` | 784 mm |  |
| `bilgin2024.frame2.weight` | 15101 kN | L063 | `bilgin2024.case7.weight` | 15101 kN |  |
| `bilgin2024.shared.bay_x` | 4 m | L063 | `bilgin2024.case.bay_x` | 4 m |  |
| `bilgin2024.shared.bay_y` | 3 m | L063 | `bilgin2024.case.bay_y` | 3 m |  |
| `bilgin2024.shared.cover` | 25 mm | L063 | `bilgin2024.case.cover` | 25 mm |  |
| `bilgin2024.shared.floor_height` | 2.8 m | L063 | `bilgin2024.case.floor_height` | 2.8 m |  |
| `bilgin2024.shared.steel_grade` | 220 MPa | L063 | `bilgin2024.case.fy` | 220 MPa |  |
| `bilgin2024.target_drift` | 4 % | L063 | `bilgin2024.case.target_drift` | 0.04 1 |  |
| `bilgin2024.variant1.fc` | 16 MPa | L063 | `bilgin2024.case.fc_nominal` | 16 MPa |  |
| `bilgin2024.variant1.stirrup_spacing` | 100 mm | L063 | `bilgin2024.case.s_close` | 100 mm |  |
| `bilgin2024.variant2.fc` | 10 MPa | L063 | `bilgin2024.case.fc_low` | 10 MPa |  |
| `bilgin2024.variant2.stirrup_spacing` | 250 mm | L063 | `bilgin2024.case.s_wide` | 250 mm |  |
| `bilgin2024.variant3.fc` | 16 MPa | L063 | `bilgin2024.case.fc_nominal` | 16 MPa |  |
| `bilgin2024.variant3.stirrup_spacing` | 250 mm | L063 | `bilgin2024.case.s_wide` | 250 mm |  |
| `bilgin2024.variant4.fc` | 10 MPa | L063 | `bilgin2024.case.fc_low` | 10 MPa |  |
| `bilgin2024.variant4.stirrup_spacing` | 100 mm | L063 | `bilgin2024.case.s_close` | 100 mm |  |
| `ec2_2004_design_aid.C12_15.Ecm` | 27085 MPa | L079 | `ec2_applied.C12_15.Ecm` | 27085 MPa |  |
| `ec2_2004_design_aid.C12_15.fck` | 12 MPa | L079 | `ec2_applied.C12_15.fck` | 12 MPa |  |
| `ec2_2004_design_aid.C12_15.fck_cube` | 15 MPa | L079 | `ec2_applied.C12_15.fck_cube` | 15 MPa |  |
| `ec2_2004_design_aid.C12_15.fctm` | 1.57 MPa | L079 | `ec2_applied.C12_15.fctm` | 1.57 MPa |  |
| `ec2_2004_design_aid.C16_20.Ecm` | 28608 MPa | L079 | `ec2_applied.C16_20.Ecm` | 28608 MPa |  |
| `ec2_2004_design_aid.C16_20.fck` | 16 MPa | L079 | `ec2_applied.C16_20.fck` | 16 MPa |  |
| `ec2_2004_design_aid.C16_20.fck_cube` | 20 MPa | L079 | `ec2_applied.C16_20.fck_cube` | 20 MPa |  |
| `ec2_2004_design_aid.C16_20.fctm` | 1.9 MPa | L079 | `ec2_applied.C16_20.fctm` | 1.9 MPa |  |
| `ec2_2004_design_aid.C20_25.Ecm` | 29962 MPa | L079 | `ec2_applied.C20_25.Ecm` | 29962 MPa |  |
| `ec2_2004_design_aid.C20_25.fck` | 20 MPa | L079 | `ec2_applied.C20_25.fck` | 20 MPa |  |
| `ec2_2004_design_aid.C20_25.fck_cube` | 25 MPa | L079 | `ec2_applied.C20_25.fck_cube` | 25 MPa |  |
| `ec2_2004_design_aid.C20_25.fctm` | 2.21 MPa | L079 | `ec2_applied.C20_25.fctm` | 2.21 MPa |  |
| `ec2_2004_design_aid.C25_30.Ecm` | 31476 MPa | L079 | `ec2_applied.C25_30.Ecm` | 31476 MPa |  |
| `ec2_2004_design_aid.C25_30.fck` | 25 MPa | L079 | `ec2_applied.C25_30.fck` | 25 MPa |  |
| `ec2_2004_design_aid.C25_30.fck_cube` | 30 MPa | L079 | `ec2_applied.C25_30.fck_cube` | 30 MPa |  |
| `ec2_2004_design_aid.C25_30.fctm` | 2.56 MPa | L079 | `ec2_applied.C25_30.fctm` | 2.56 MPa |  |
| `ec2_2004_design_aid.C30_37.Ecm` | 32837 MPa | L079 | `ec2_applied.C30_37.Ecm` | 32837 MPa |  |
| `ec2_2004_design_aid.C30_37.fck` | 30 MPa | L079 | `ec2_applied.C30_37.fck` | 30 MPa |  |
| `ec2_2004_design_aid.C30_37.fck_cube` | 37 MPa | L079 | `ec2_applied.C30_37.fck_cube` | 37 MPa |  |
| `ec2_2004_design_aid.C30_37.fctm` | 2.9 MPa | L079 | `ec2_applied.C30_37.fctm` | 2.9 MPa |  |
| `ec2_2004_design_aid.C35_45.Ecm` | 34077 MPa | L079 | `ec2_applied.C35_45.Ecm` | 34077 MPa |  |
| `ec2_2004_design_aid.C35_45.fck` | 35 MPa | L079 | `ec2_applied.C35_45.fck` | 35 MPa |  |
| `ec2_2004_design_aid.C35_45.fck_cube` | 45 MPa | L079 | `ec2_applied.C35_45.fck_cube` | 45 MPa |  |
| `ec2_2004_design_aid.C35_45.fctm` | 3.21 MPa | L079 | `ec2_applied.C35_45.fctm` | 3.21 MPa |  |
| `ec2_2004_design_aid.C40_50.Ecm` | 35220 MPa | L079 | `ec2_applied.C40_50.Ecm` | 35220 MPa |  |
| `ec2_2004_design_aid.C40_50.fck` | 40 MPa | L079 | `ec2_applied.C40_50.fck` | 40 MPa |  |
| `ec2_2004_design_aid.C40_50.fck_cube` | 50 MPa | L079 | `ec2_applied.C40_50.fck_cube` | 50 MPa |  |
| `ec2_2004_design_aid.C40_50.fctm` | 3.51 MPa | L079 | `ec2_applied.C40_50.fctm` | 3.51 MPa |  |
| `ec2_2004_design_aid.C45_55.Ecm` | 36283 MPa | L079 | `ec2_applied.C45_55.Ecm` | 36283 MPa |  |
| `ec2_2004_design_aid.C45_55.fck` | 45 MPa | L079 | `ec2_applied.C45_55.fck` | 45 MPa |  |
| `ec2_2004_design_aid.C45_55.fck_cube` | 55 MPa | L079 | `ec2_applied.C45_55.fck_cube` | 55 MPa |  |
| `ec2_2004_design_aid.C45_55.fctm` | 3.8 MPa | L079 | `ec2_applied.C45_55.fctm` | 3.8 MPa |  |
| `ec2_2004_design_aid.C50_60.Ecm` | 37278 MPa | L079 | `ec2_applied.C50_60.Ecm` | 37278 MPa |  |
| `ec2_2004_design_aid.C50_60.fck` | 50 MPa | L079 | `ec2_applied.C50_60.fck` | 50 MPa |  |
| `ec2_2004_design_aid.C50_60.fck_cube` | 60 MPa | L079 | `ec2_applied.C50_60.fck_cube` | 60 MPa |  |
| `ec2_2004_design_aid.C50_60.fctm` | 4.07 MPa | L079 | `ec2_applied.C50_60.fctm` | 4.07 MPa |  |
| `heo2008.core_fiber_size` | 10 mm | L062 | `heo2008.model.core_fibre_size` | 10 mm |  |
| `heo2008.cover_fibers_per_region` | 3 1 | L062 | `heo2008.model.cover_fibres` | 3 1 |  |
| `heo2008.roof_drift_target` | 2 % | L062 | `heo2008.model.roof_drift_target` | 0.02 1 |  |
| `heo2008.stories` | 12 1 | L062 | `heo2008.frame.storeys` | 12 1 |  |
| `huy2026.axial_ratio.case1` | 0 1 | L064 | `pham2026.model.n_0` | 0 1 |  |
| `huy2026.axial_ratio.case2` | 0.1 1 | L064 | `pham2026.model.n_1` | 0.1 1 |  |
| `huy2026.axial_ratio.case3` | 0.4 1 | L064 | `pham2026.model.n_2` | 0.4 1 |  |
| `huy2026.axial_ratio.case4` | 0.7 1 | L064 | `pham2026.model.n_3` | 0.7 1 |  |
| `huy2026.mesh.concrete_fibers` | 100 1 | L064 | `pham2026.model.concrete_fibres` | 100 1 |  |
| `huy2026.mesh.integration_points` | 5 1 | L064 | `pham2026.model.integration_points` | 5 1 |  |
| `huy2026.mesh.longitudinal_bars` | 4 1 | L064 | `pham2026.model.bars` | 4 1 |  |
| `is13920_2016.amd2.elongation_min` | 14.5 % | L104 | `is13920_2016.amd2.cl5_3_1.elong_min` | 14.5 percent | cross-ID: L104 -> L078 (same IS 13920:2016 edition) |
| `is13920_2016.amd2.fu_over_proof_max` | 1.25 1 | L104 | `is13920_2016.amd2.cl5_3_1.ts_over_proof_max` | 1.25 1 | cross-ID: L104 -> L078 (same IS 13920:2016 edition) |
| `is13920_2016.amd2.fu_over_proof_min` | 1.15 1 | L104 | `is13920_2016.amd2.cl5_3_1.ts_over_proof_min` | 1.15 1 | cross-ID: L104 -> L078 (same IS 13920:2016 edition) |
| `is13920_2016.boundary_discontinue` | 0.15 1 | L104 | `is13920_2016.cl10_4_1.discontinue` | 0.15 1 | cross-ID: L104 -> L078 (same IS 13920:2016 edition) |
| `is13920_2016.boundary_rho_max` | 6 % | L104 | `is13920_2016.cl10_4_3.rho_max` | 0.06 1 | cross-ID: L104 -> L078 (same IS 13920:2016 edition) |
| `is13920_2016.boundary_rho_min` | 0.8 % | L104 | `is13920_2016.cl10_4_3.rho_min` | 0.008 1 | cross-ID: L104 -> L078 (same IS 13920:2016 edition) |
| `is13920_2016.boundary_rho_practical` | 4 % | L104 | `is13920_2016.cl10_4_3.rho_practical` | 0.04 1 | cross-ID: L104 -> L078 (same IS 13920:2016 edition) |
| `is13920_2016.boundary_trigger` | 0.2 1 | L104 | `is13920_2016.cl10_4_1.trigger` | 0.2 1 | cross-ID: L104 -> L078 (same IS 13920:2016 edition) |
| `is13920_2016.two_curtain_shear_coeff` | 0.25 1 | L104 | `is13920_2016.cl10_1_7.two_curtain_tau_coeff` | 0.25 1 | cross-ID: L104 -> L078 (same IS 13920:2016 edition) |
| `is13920_2016.two_curtain_thickness` | 200 mm | L104 | `is13920_2016.cl10_1_7.two_curtain_t` | 200 mm | cross-ID: L104 -> L078 (same IS 13920:2016 edition) |
| `is1786_2008.Fe500.elongation_min` | 12 % | L077 | `is1786_2008.t3.fe500.elong_min` | 12 percent |  |
| `is1786_2008.Fe500.fu_min` | 545 MPa | L077 | `is1786_2008.t3.fe500.ts_min` | 545 MPa |  |
| `is1786_2008.Fe500.fu_over_actual_fy_excess` | 8 % | L077 | `is1786_2008.t3.fe500.ts_excess` | 8 percent |  |
| `is1786_2008.Fe500.fy_min` | 500 MPa | L077 | `is1786_2008.t3.fe500.fy_min` | 500 MPa |  |
| `is1786_2008.Fe500D.elongation_min` | 16 % | L077 | `is1786_2008.t3.fe500d.elong_min` | 16 percent |  |
| `is1786_2008.Fe500D.fu_min` | 565 MPa | L077 | `is1786_2008.t3.fe500d.ts_min` | 565 MPa |  |
| `is1786_2008.Fe500D.fu_over_actual_fy_excess` | 10 % | L077 | `is1786_2008.t3.fe500d.ts_excess` | 10 percent |  |
| `is1786_2008.Fe500D.fy_min` | 500 MPa | L077 | `is1786_2008.t3.fe500d.fy_min` | 500 MPa |  |
| `is4562000.ec_coeff` | 5000 1 | L069 | `is456_2000.cl6_2_3_1.Ec_coeff` | 5000 1 |  |
| `is4562000.ec_variation` | 20 % | L069 | `is456_2000.cl6_2_3_1.Ec_scatter` | 0.2 1 |  |
| `is4562000.flexural_strength_coeff` | 0.7 1 | L069 | `is456_2000.cl6_2_2.fcr_coeff` | 0.7 1 |  |
| `lin2023_friction.PGA` | 0.64 g | L025 | `lin2023.test.max_pga` | 0.64 g |  |
| `lin2023_friction.connector_K` | 194 kN/mm | L025 | `lin2023.model.OP_stiffness` | 194 kN/mm | meaning differs: main "pre-slip axial spring stiffness"; paper p. 1600 prints "flexural stiffness of the O-P connector (194 kN/mm)"; branch meaning kept |
| `lin2023_friction.mu` | 0.49 1 | L025 | `lin2023.model.Cf` | 0.49 1 |  |
| `niroomandi2016.D10.E` | 185000 MPa | L072 | `niroomandi2016.table3.D10.Es` | 185000 MPa |  |
| `niroomandi2016.D10.fu` | 505 MPa | L072 | `niroomandi2016.table3.D10.fu` | 505 MPa |  |
| `niroomandi2016.D10.fy` | 365 MPa | L072 | `niroomandi2016.table3.D10.fy` | 365 MPa |  |
| `niroomandi2016.D13.E` | 186000 MPa | L072 | `niroomandi2016.table3.D13.Es` | 186000 MPa |  |
| `niroomandi2016.D13.fu` | 480 MPa | L072 | `niroomandi2016.table3.D13.fu` | 480 MPa |  |
| `niroomandi2016.D13.fy` | 345 MPa | L072 | `niroomandi2016.table3.D13.fy` | 345 MPa |  |
| `niroomandi2016.D4.E` | 167000 MPa | L072 | `niroomandi2016.table3.D4.Es` | 167000 MPa |  |
| `niroomandi2016.D4.fu` | 494 MPa | L072 | `niroomandi2016.table3.D4.fu` | 494 MPa |  |
| `niroomandi2016.D4.fy` | 380 MPa | L072 | `niroomandi2016.table3.D4.fy` | 380 MPa |  |
| `niroomandi2016.WC1D.fc` | 29.1 MPa | L072 | `niroomandi2016.table2.WC1D.fc` | 29.1 MPa |  |
| `niroomandi2016.WC1D.ft` | 1.4 MPa | L072 | `niroomandi2016.table2.WC1D.ft` | 1.4 MPa |  |
| `niroomandi2016.WC2D.fc` | 30.6 MPa | L072 | `niroomandi2016.table2.WC2D.fc` | 30.6 MPa |  |
| `niroomandi2016.WC2D.ft` | 2.1 MPa | L072 | `niroomandi2016.table2.WC2D.ft` | 2.1 MPa |  |
| `niroomandi2016.WD1D.fc` | 31.2 MPa | L072 | `niroomandi2016.table2.WD1D.fc` | 31.2 MPa |  |
| `niroomandi2016.WD1D.ft` | 2.1 MPa | L072 | `niroomandi2016.table2.WD1D.ft` | 2.1 MPa |  |
| `niroomandi2016.WD2D.fc` | 32.1 MPa | L072 | `niroomandi2016.table2.WD2D.fc` | 32.1 MPa |  |
| `niroomandi2016.WD2D.ft` | 1.78 MPa | L072 | `niroomandi2016.table2.WD2D.ft` | 1.78 MPa |  |
| `niroomandi2016.steel.eps_su_assumed` | 0.06 1 | L072 | `niroomandi2016.eps_su_uls` | 0.06 1 |  |
| `ozkaya2026.CSS.base_shear` | 280338 kN | L011 | `ozkaya2026.table9.CSS.base_shear` | 280338 kN |  |
| `ozkaya2026.CSS.count` | 0 1 | L011 | `ozkaya2026.table5.CSS.dampers` | 0 1 |  |
| `ozkaya2026.CSS.drift` | 0.88 % | L011 | `ozkaya2026.table9.CSS.drift` | 0.0088 1 |  |
| `ozkaya2026.CSS.roof_disp` | 496 mm | L011 | `ozkaya2026.table9.CSS.roof_disp` | 496 mm |  |
| `ozkaya2026.ESS1.base_shear` | 232374 kN | L011 | `ozkaya2026.table9.ESS1.base_shear` | 232374 kN |  |
| `ozkaya2026.ESS1.count` | 63 1 | L011 | `ozkaya2026.table5.ESS1.dampers` | 63 1 |  |
| `ozkaya2026.ESS1.drift` | 0.61 % | L011 | `ozkaya2026.table9.ESS1.drift` | 0.0061 1 |  |
| `ozkaya2026.ESS1.roof_disp` | 426 mm | L011 | `ozkaya2026.table9.ESS1.roof_disp` | 426 mm |  |
| `ozkaya2026.ESS2.base_shear` | 155197 kN | L011 | `ozkaya2026.table9.ESS2.base_shear` | 155197 kN |  |
| `ozkaya2026.ESS2.count` | 240 1 | L011 | `ozkaya2026.table5.ESS2.dampers` | 240 1 |  |
| `ozkaya2026.ESS2.drift` | 0.52 % | L011 | `ozkaya2026.table9.ESS2.drift` | 0.0052 1 |  |
| `ozkaya2026.ESS2.roof_disp` | 321 mm | L011 | `ozkaya2026.table9.ESS2.roof_disp` | 321 mm |  |
| `ozkaya2026.ESS3.base_shear` | 160727 kN | L011 | `ozkaya2026.table9.ESS3.base_shear` | 160727 kN |  |
| `ozkaya2026.ESS3.count` | 363 1 | L011 | `ozkaya2026.table5.ESS3.dampers` | 363 1 |  |
| `ozkaya2026.ESS3.drift` | 0.54 % | L011 | `ozkaya2026.table9.ESS3.drift` | 0.0054 1 |  |
| `ozkaya2026.ESS3.roof_disp` | 307 mm | L011 | `ozkaya2026.table9.ESS3.roof_disp` | 307 mm |  |
| `ozkaya2026.ESS4.base_shear` | 145403 kN | L011 | `ozkaya2026.table9.ESS4.base_shear` | 145403 kN |  |
| `ozkaya2026.ESS4.count` | 243 1 | L011 | `ozkaya2026.table5.ESS4.dampers` | 243 1 |  |
| `ozkaya2026.ESS4.drift` | 0.4 % | L011 | `ozkaya2026.table9.ESS4.drift` | 0.004 1 |  |
| `ozkaya2026.ESS4.roof_disp` | 264 mm | L011 | `ozkaya2026.table9.ESS4.roof_disp` | 264 mm |  |
| `ozkaya2026.ESS5.base_shear` | 205562 kN | L011 | `ozkaya2026.table9.ESS5.base_shear` | 205562 kN |  |
| `ozkaya2026.ESS5.count` | 43 1 | L011 | `ozkaya2026.table5.ESS5.dampers` | 43 1 |  |
| `ozkaya2026.ESS5.drift` | 0.73 % | L011 | `ozkaya2026.table9.ESS5.drift` | 0.0073 1 |  |
| `ozkaya2026.ESS5.roof_disp` | 417 mm | L011 | `ozkaya2026.table9.ESS5.roof_disp` | 417 mm |  |
| `ozkaya2026.ESS6.base_shear` | 180886 kN | L011 | `ozkaya2026.table9.ESS6.base_shear` | 180886 kN |  |
| `ozkaya2026.ESS6.count` | 143 1 | L011 | `ozkaya2026.table5.ESS6.dampers` | 143 1 |  |
| `ozkaya2026.ESS6.drift` | 0.62 % | L011 | `ozkaya2026.table9.ESS6.drift` | 0.0062 1 |  |
| `ozkaya2026.ESS6.roof_disp` | 365 mm | L011 | `ozkaya2026.table9.ESS6.roof_disp` | 365 mm |  |
| `ozkaya2026.ESS7.base_shear` | 141687 kN | L011 | `ozkaya2026.table9.ESS7.base_shear` | 141687 kN |  |
| `ozkaya2026.ESS7.count` | 663 1 | L011 | `ozkaya2026.table5.ESS7.dampers` | 663 1 |  |
| `ozkaya2026.ESS7.drift` | 0.4 % | L011 | `ozkaya2026.table9.ESS7.drift` | 0.004 1 |  |
| `ozkaya2026.ESS7.roof_disp` | 221 mm | L011 | `ozkaya2026.table9.ESS7.roof_disp` | 221 mm |  |
| `ozkaya2026.device.C_si` | 2639 kN/(m/s)^a | L011 | `ozkaya2026.fvd.C_printed_kN_per_mps_alpha` | 2639 1 | canonical key unit changed 1 -> kN/(m/s)^a (value 2639 unchanged) |
| `ozkaya2026.device.Es` | 210000 MPa | L011 | `ozkaya2026.fvd.brace_E` | 210000 MPa |  |
| `ozkaya2026.device.Fmax` | 2000 kN | L011 | `ozkaya2026.fvd.Fmax` | 2000 kN |  |
| `ozkaya2026.device.Keff` | 525378 kN/m | L011 | `ozkaya2026.fvd.Keff` | 525378 kN/m |  |
| `ozkaya2026.device.alpha` | 0.4 1 | L011 | `ozkaya2026.fvd.alpha` | 0.4 1 |  |
| `ozkaya2026.device.area` | 0.022 m2 | L011 | `ozkaya2026.fvd.brace_A` | 0.022 m2 |  |
| `rezapour2026.ASW.f1` | 5.12 Hz | L015 | `rezapour2026.table6.ASW.f1` | 5.12 Hz |  |
| `rezapour2026.ASW.f2` | 15.05 Hz | L015 | `rezapour2026.table6.ASW.f2` | 15.05 Hz |  |
| `rezapour2026.ASW.f3` | 22.82 Hz | L015 | `rezapour2026.table6.ASW.f3` | 22.82 Hz |  |
| `rezapour2026.ASW.f4` | 30.12 Hz | L015 | `rezapour2026.table6.ASW.f4` | 30.12 Hz |  |
| `rezapour2026.ASW.f5` | 34.82 Hz | L015 | `rezapour2026.table6.ASW.f5` | 34.82 Hz |  |
| `rezapour2026.ASW3.f1` | 4.95 Hz | L015 | `rezapour2026.table6.ASW3.f1` | 4.95 Hz |  |
| `rezapour2026.ASW3.f2` | 14.76 Hz | L015 | `rezapour2026.table6.ASW3.f2` | 14.76 Hz |  |
| `rezapour2026.ASW3.f3` | 21.05 Hz | L015 | `rezapour2026.table6.ASW3.f3` | 21.05 Hz |  |
| `rezapour2026.ASW3.f4` | 29.65 Hz | L015 | `rezapour2026.table6.ASW3.f4` | 29.65 Hz |  |
| `rezapour2026.ASW3.f5` | 33.59 Hz | L015 | `rezapour2026.table6.ASW3.f5` | 33.59 Hz |  |
| `rezapour2026.SSW.f1` | 6.06 Hz | L015 | `rezapour2026.table6.SSW.f1` | 6.06 Hz |  |
| `rezapour2026.SSW.f2` | 17.96 Hz | L015 | `rezapour2026.table6.SSW.f2` | 17.96 Hz |  |
| `rezapour2026.SSW.f3` | 28.13 Hz | L015 | `rezapour2026.table6.SSW.f3` | 28.13 Hz |  |
| `rezapour2026.SSW.f4` | 36.37 Hz | L015 | `rezapour2026.table6.SSW.f4` | 36.37 Hz |  |
| `rezapour2026.SSW.f5` | 41.12 Hz | L015 | `rezapour2026.table6.SSW.f5` | 41.12 Hz |  |
| `rezapour2026.SSW3.f1` | 5.41 Hz | L015 | `rezapour2026.table6.SSW3.f1` | 5.41 Hz |  |
| `rezapour2026.SSW3.f2` | 16.81 Hz | L015 | `rezapour2026.table6.SSW3.f2` | 16.81 Hz |  |
| `rezapour2026.SSW3.f3` | 26.83 Hz | L015 | `rezapour2026.table6.SSW3.f3` | 26.83 Hz |  |
| `rezapour2026.SSW3.f4` | 34.52 Hz | L015 | `rezapour2026.table6.SSW3.f4` | 34.52 Hz |  |
| `rezapour2026.SSW3.f5` | 39.96 Hz | L015 | `rezapour2026.table6.SSW3.f5` | 39.96 Hz |  |
| `tura2026.interlock.mu` | 0.4 1 | L016 | `tura2025ii.fsam.interlock_friction` | 0.4 1 |  |
| `tura2026.steel.R0` | 20 1 | L016 | `tura2025ii.calib.steel.R0` | 20 1 |  |
| `tura2026.steel.a1` | 18.5 1 | L016 | `tura2025ii.calib.steel.a1` | 18.5 1 |  |
| `tura2026.steel.a2` | 0.15 1 | L016 | `tura2025ii.calib.steel.a2` | 0.15 1 |  |
| `zhou2013.device.C` | 10000 N/(m/s)^a | L024 | `zhou2013.damper.C_printed_N_per_mps_alpha` | 10000 1 | canonical key unit changed 1 -> N/(m/s)^a (canonical value 10 kN/(m/s)^a; printed 10000 kept) |
| `zhou2013.device.alpha` | 0.2 1 | L024 | `zhou2013.damper.alpha` | 0.2 1 |  |
| `zhou2013.p035.base_with` | 3439.58 N | L024 | `zhou2013.table7.pga0p035.V_damped` | 3439.58 N |  |
| `zhou2013.p035.base_without` | 3460.29 N | L024 | `zhou2013.table7.pga0p035.V_fixed` | 3460.29 N |  |
| `zhou2013.p035.pga` | 0.035 g | L024 | `zhou2013.pga.minor` | 0.035 g |  |
| `zhou2013.p035.reported_effect` | 0.6 % | L024 | `zhou2013.table7.pga0p035.effect` | 0.006 1 |  |
| `zhou2013.p100.base_with` | 8459.37 N | L024 | `zhou2013.table7.pga0p1.V_damped` | 8459.37 N |  |
| `zhou2013.p100.base_without` | 9886.83 N | L024 | `zhou2013.table7.pga0p1.V_fixed` | 9886.83 N |  |
| `zhou2013.p100.pga` | 0.1 g | L024 | `zhou2013.pga.moderate` | 0.1 g |  |
| `zhou2013.p100.reported_effect` | 14.44 % | L024 | `zhou2013.table7.pga0p1.effect` | 0.1444 1 |  |
| `zhou2013.p220.base_with` | 14215.5 N | L024 | `zhou2013.table7.pga0p22.V_damped` | 14215.5 N |  |
| `zhou2013.p220.base_without` | 19710.2 N | L024 | `zhou2013.table7.pga0p22.V_fixed` | 19710.2 N |  |
| `zhou2013.p220.extra_damping` | 2.62 % | L024 | `zhou2013.table8.add_damping_major` | 0.0262 1 |  |
| `zhou2013.p220.pga` | 0.22 g | L024 | `zhou2013.pga.major` | 0.22 g |  |
| `zhou2013.p220.reported_effect` | 27.88 % | L024 | `zhou2013.table7.pga0p22.effect` | 0.2788 1 |  |
| `zhou2013.p400.base_with` | 22027.8 N | L024 | `zhou2013.table7.pga0p4.V_damped` | 22027.8 N |  |
| `zhou2013.p400.base_without` | 35836.5 N | L024 | `zhou2013.table7.pga0p4.V_fixed` | 35836.5 N |  |
| `zhou2013.p400.extra_damping` | 3.69 % | L024 | `zhou2013.table8.add_damping_mega` | 0.0369 1 |  |
| `zhou2013.p400.pga` | 0.4 g | L024 | `zhou2013.pga.mega` | 0.4 g |  |
| `zhou2013.p400.reported_effect` | 38.53 % | L024 | `zhou2013.table7.pga0p4.effect` | 0.3853 1 |  |
| `zhou2013.period.mode1.with` | 0.667 s | L024 | `zhou2013.table1.mode1.T_damped` | 0.667 s |  |
| `zhou2013.period.mode1.without` | 0.485 s | L024 | `zhou2013.table1.mode1.T_fixed` | 0.485 s |  |
| `zhou2013.period.mode2.with` | 0.44 s | L024 | `zhou2013.table1.mode2.T_damped` | 0.44 s |  |
| `zhou2013.period.mode2.without` | 0.435 s | L024 | `zhou2013.table1.mode2.T_fixed` | 0.435 s |  |
| `zhou2013.period.mode3.with` | 0.129 s | L024 | `zhou2013.table1.mode3.T_damped` | 0.129 s |  |
| `zhou2013.period.mode3.without` | 0.128 s | L024 | `zhou2013.table1.mode3.T_fixed` | 0.128 s |  |

## Tests updated (no assertion weakened)

- `tests/test_literature_parameter_sets_20261203.py`: 14 direct references to dropped keys repointed to the canonical keys with the same asserted values; L104 source assertion now checks the canonical L078 key and the re-registered grade key.
- `tests/test_task9_confinement_damped_outrigger_wall_reads.py::TestZhouLi2013::test_damper_coefficient_unit_conversion` (L024): the printed coefficient is now stored in `damping_si`; the test checks printed value/unit (10000 N/(m/s)^a) and both the N- and kN-based equalities (strictly more checks than before).

## Verification

- Full suite: `python3 -m pytest tests -q -p no:cacheprovider --deselect tests/test_material_result_display_recovery.py`: 3987 passed, 73 skipped, 2 failed. The 2 failures (`test_visual_workbench_reference_metrics.py::...test_corrupt_last_case_keeps_all_previous_graphs`, `verify_exploratory_options.py::Panel::test_panel_builds`) are inherited unchanged from origin/main 943ccf88: a clean worktree of 943ccf88 fails the same 2 tests in a full run (3702 passed). Root cause: `tests/test_run_nltha_headless.py::test_tk_stub_helper_returns_bool_and_is_idempotent` installs a tkinter stub into `sys.modules` (this Linux sandbox has no tkinter) and later GUI tests use it; each passes in isolation. Not merge-induced; main's GUI/test code left untouched per instruction. Branch HEAD 8eb5cbea alone: 3750 passed.
- Generators: all UP_TO_DATE (see above). `REGISTER_RUNTIME_CONSUMERS.json` was not regenerated (neither side regenerated it after its intakes; it holds none of the dropped keys).
- No native ETABS/OpenSees or NLTHA run; no engineering acceptance claimed.
