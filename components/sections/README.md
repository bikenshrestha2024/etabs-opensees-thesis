# Section/material/element mapping and device definitions

**Active owner:** `components/sections/` · **Current Python modules:** 63 · **Status:** module navigation only; engineering acceptance requires independent evidence.

## Responsibilities and interfaces

**Inputs and authority:** Source ETABS section assignments and explicit material/device input records.

**Cross-module contracts:** Shared section definitions, element tags and mapping audits for model assembly.

**Output ownership:** Reused by MODEL, solver stages and VALIDATION; not an independent source of loads.

All modules follow [the active integration and latest-source policy](../../docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md) and [the uniform output structure](../../docs/architecture/UNIFORM_OUTPUT_STRUCTURE_20261122.md). Source EDB and workbook identity require actual SHA-256 verification; source file names, modification times and passing syntax tests never establish structural equivalence. Historical V134 module indexes are compatibility history, not an authoritative current file inventory.

## Current Python source files

- [area_elements.py](area_elements.py)
- [definitions.py](definitions.py)
- [devices.py](devices.py)
- [lintel_diagonal_design.py](lintel_diagonal_design.py)
- [lintel_diagonal_geometry.py](lintel_diagonal_geometry.py)
- [library_excel.py](library_excel.py)
- [mander_confinement.py](mander_confinement.py)
- [coupling_beam_hinge.py](coupling_beam_hinge.py)
- [column_confinement_option.py](column_confinement_option.py)
- [concrete_grade.py](concrete_grade.py)
- [retained_fvd.py](retained_fvd.py)
- [r90_pinching.py](r90_pinching.py) — Fit of the pinching choice D80_FIT to two published cyclic tests.
- [steel_brace_models.py](steel_brace_models.py)
- [strip_buckling.py](strip_buckling.py) — Elastic buckling of a square tube with ribs as one section.
- [damper_sizing.py](damper_sizing.py)
- [fvd_building_sizing.py](fvd_building_sizing.py) — Size of the dampers on the present buildings, with Excel and Word.
- [damped_outrigger_analysis.py](damped_outrigger_analysis.py)
- [brace_lot_plan.py](brace_lot_plan.py)
- [fvd_outrigger_integration.py](fvd_outrigger_integration.py)
- [fvd_screening_from_model.py](fvd_screening_from_model.py)
- [fvd_nonlinear_resize.py](fvd_nonlinear_resize.py)
- [fvd_lot2_setup.py](fvd_lot2_setup.py)
- [fvd_run_setup.py](fvd_run_setup.py)
- [fvd_study.py](fvd_study.py)
- [fvd_layout_report.py](fvd_layout_report.py)
- [fvd_layout_screen.py](fvd_layout_screen.py)
- [fvd_layout_study.py](fvd_layout_study.py)
- [brb_literature.py](brb_literature.py)
- [aguaguina2020_results.py](aguaguina2020_results.py)
- [literature_parameter_sets.py](literature_parameter_sets.py)
- [wall_axial_tension.py](wall_axial_tension.py)
- [wall_deformation_capacity.py](wall_deformation_capacity.py)
- [concrete_chang_mander_1994.py](concrete_chang_mander_1994.py)
- [steel_damage_chang_mander_1994.py](steel_damage_chang_mander_1994.py)
- [steel_cyclic_chang_mander_1994.py](steel_cyclic_chang_mander_1994.py)
- [concrete_cyclic_rules_chang_mander_1994.py](concrete_cyclic_rules_chang_mander_1994.py)
- [fib_mc2010_concrete.py](fib_mc2010_concrete.py) — [REF L066] fib MC2010 Sec. 5.1 (Tables 5.1-3, 5.1-5 to 5.1-8, tension and fracture energy), Sec. 7.2.3.1 (Table 7.2-1, confined design concrete) and Sec. 7.4.3.4 (cyclic strain, alpha, Lpl) (reference only)
- [concrete_murugesan2009.py](concrete_murugesan2009.py)
- [dehghani_tobber_2026.py](dehghani_tobber_2026.py)
- [tian_lv_dong_2026_circular_brace.py](tian_lv_dong_2026_circular_brace.py)
- [birrell_2021_gmp_steel.py](birrell_2021_gmp_steel.py) — [REF L003] Steel02 (Giuffre-Menegotto-Pinto) parameter MVN of Grade 60 bars, Eqs. 2-10 and Sobol/Vats tools (reference only)
- [lopez_2022_esfi_validation.py](lopez_2022_esfi_validation.py) — [REF L036] planar E-SFI wall element validation: eps_x equation, wall model parameters, Tables 2-4 (reference only)
- [naseri_amini_2024_pnvd.py](naseri_amini_2024_pnvd.py)
- [fvd_maxwell_chalarca2022.py](fvd_maxwell_chalarca2022.py)
- [steel_cyclic_driver_chang_mander_1994.py](steel_cyclic_driver_chang_mander_1994.py)
- [concrete_cyclic_driver_chang_mander_1994.py](concrete_cyclic_driver_chang_mander_1994.py)
- [column_rc_cola_chang_mander_1994.py](column_rc_cola_chang_mander_1994.py)
- [concrete_attard_setunge_1996.py](concrete_attard_setunge_1996.py) — [REF L070] Attard-Setunge full stress-strain curve, 20-130 MPa, active confinement (reference only)
- [bosco2008_rc_member_stiffness.py](bosco2008_rc_member_stiffness.py) — [REF L071] eps_cu eq. 3.1, L_SP, L_P eq. 5.1, tension shift, Kg relations (reference only)
- [niroomandi2016_wall_fe.py](niroomandi2016_wall_fe.py) — [REF L072] Ec eq. 1, eps_cu eq. 2 x 1.5, Gf eq. 3 of a DIANA wall model (reference only)
- [kaveh_zakian_2014_dual_optimisation.py](kaveh_zakian_2014_dual_optimisation.py) — [REF L052] cost/constraint relations of an RC dual-system optimisation (context only)
- [layered_shell_wall_stokley_lowes_2024.py](layered_shell_wall_stokley_lowes_2024.py) — [REF L009] layered DKGQ shell calibrated parameters and mesh rules (planar walls)
- [kolozvari_validation_specimens.py](kolozvari_validation_specimens.py)
- [sensitivity_nist2254.py](sensitivity_nist2254.py)
- [rayleigh_damping_charney2008.py](rayleigh_damping_charney2008.py)
- [shear_cist_chang_mander_1994.py](shear_cist_chang_mander_1994.py)
- [mander1988_observed_behavior.py](mander1988_observed_behavior.py)
- [damped_outrigger_literature.py](damped_outrigger_literature.py)
- [fvd_replacement_review.py](fvd_replacement_review.py) — Evidence for brace replacement, the midpoint joint and damper ratings.
- [nepal_site_and_ssi_literature.py](nepal_site_and_ssi_literature.py)
- [outrigger_damper_literature.py](outrigger_damper_literature.py)
- [hazard_risk_ssi_literature.py](hazard_risk_ssi_literature.py)
- [modelling_validation_literature.py](modelling_validation_literature.py)
- [verified_source_values.py](verified_source_values.py)
- [mapping_audit.py](mapping_audit.py)
- [mapping_gui.py](mapping_gui.py)
- [wall_adapters.py](wall_adapters.py)
- [fvd_placement.py](fvd_placement.py)
- [taylor_workbook.py](taylor_workbook.py)

> This list reflects the current checked-in Python files. Do not delete, rename or relocate an active module until its importers, GUI callbacks, saved-case readers and native regression evidence have been verified together. Source-specific guides are under `docs/source/components/sections/` where available.
