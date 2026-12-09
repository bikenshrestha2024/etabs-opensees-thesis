# mander_confinement.py — Mander confined-concrete calculator (rectangular hoops)

**Python source:** [components/sections/mander_confinement.py](../../../../components/sections/mander_confinement.py)
**Current Git blob SHA:** dc7b56d509bf895406e2ecd243f2fdf51c453e30
**Review status:** Source written and unit-tested against hand arithmetic (the Git blob SHA above is for the first version; recompute with `git hash-object` after edits) (`tests/test_mander_confinement.py`). Not validated against an experiment, not applied to any project section.

## What this file currently implements
Pure-Python functions: `confinement_effectiveness_circular` (L031 Eqs. 14-15, spirals and circular hoops; added 2026-12-04), `effective_lateral_pressure_circular` (Eq. 19), `popovics_confined_stress` (Eqs. 3-8) and `ultimate_strain_numerical_energy_balance` (Eq. 64 solved numerically with Usf = 110 MJ/m3 and Uco = 0.017 sqrt(f'co), read from the registry), besides `confinement_effectiveness_rectangular` (ke from core width/depth, clear hoop spacing, every perimeter clear bar gap and the core longitudinal ratio), `effective_lateral_pressure` (the smaller of the two directional pressures, deliberately conservative), `confined_peak_strength` (f'cc from f'co and f'l), `confined_peak_strain` (eps_cc) and `ultimate_strain_energy_balance` (eps_cu with a REQUIRED, caller-stated coefficient).

`column_confinement_from_detailing` (added 2026-12-01) composes these functions from a detailing description (mm, MPa) and assumes every longitudinal bar is engaged by a hoop leg or cross-tie.

## Register consumer (L031, added 2026-12-05)
`confined_peak_strength` reads `mander1988.fcc_c1`, `fcc_c2`, `fcc_c3` (Eq. 29, p. 1812, checked on the page image) and `confined_peak_strain` reads `mander1988.peak_strain_factor` (Eq. 5) from `verified_source_values`; the numeric output is identical to the former hard-coded literals (`tests/test_mander1988_l031_register_consumer_20261205.py` compares with ==). `mander1988.Ec_coeff` and `mander1988.ineffective_parabola_over_6` stay documentation values (Ec is a caller input; the ineffective-area rule is built into the ke geometry), not consumed.

## Karthik and Mander comparison set (L061, added 2026-12-05)
`karthik_mander_core_parameters(fc_mpa, K)` returns the Table 1 defaults of Karthik and Mander 2011 (p. 271): eps_co = 0.0015 + f'c/70000, eps_cc = eps_co [1 + 5 (K-1)], confined eps_cu = 5 eps_cc and f_cu = 12 + f'c (K-1), unconfined eps_c1 = 0.0036 and f_c1 = 12 MPa, f't = 0.625 sqrt(f'c), all read from `karthik2011.*`. It is a comparison set against the Mander energy balance, not applied to any section and not read by any default (`tests/test_karthik_mander_2011_l061_consumer_20261205.py`). The same Table 1 formulas are re-used by L099 in `concrete_murugesan2009.py` under its own keys; the two are deliberately not merged (one source per component).

## Popovics 1973 strength-only curve (L065, added 2026-12-05)
`popovics1973_stress(strain, fc_mpa)` evaluates Eq. 2 with n from Eq. 3 and e0 from Eq. 6 (f0 in psi, converted once in the register accessors) and `popovics1973_initial_modulus_ratio(fc_mpa)` returns Eq. 9, E/Eo = 1 + 2500/f0, which equals n/(n-1). With that ratio the generic `popovics_confined_stress` reproduces the strength-only curve (tested to 9 places). Both read `popovics1973.*`; they are comparison functions for unconfined normal-weight concrete, not applied to any section. The OpenSees Concrete04 comment in `definitions.py` cites the same curve form but passes an explicit Ec, so no key is read there.

## Saatcioglu and Razvi 1992 envelope (L075, added 2026-12-05)
`saatcioglu_razvi_envelope(f'co, f_le, eps01, volumetric_ratio=None)` returns f'cc = f'co + k1 f_le with k1 = 6.7 f_le^-0.17 (Eqs. 4, 5), K = k1 f_le / f'co and eps1 = eps01 (1 + 5K) (Eqs. 12, 13, page image p. 1601 checked), the residual 0.2 f'cc (Fig. 7) and, when the caller states the Eq. 15 reinforcement ratio, eps85 = 260 rho eps1 + 0.0038 (Eq. 14, slow loading). The paper's f_le is its own k2-reduced equivalent pressure, so the result is comparable with `confined_peak_strength` only for the same stated pressure. The project column core keeps the Scott 1982 residual (`column_confinement_option.py`); that comment's mention of the 20 percent residual stays informational. Not applied to any section.

## Explicit assumptions and known deficiencies
- Inputs only: no project reinforcement, no defaults, no automatic use by `research_building_materials.py`.
- Mander's five-parameter multiaxial surface for unequal lateral pressures is not implemented; the smaller pressure is used.
- The eps_cu coefficient (commonly quoted 1.4 or 0.6) and any cap are project decisions to be recorded with their source; this module does not choose one.
- Circular ke reproduces the printed ke of all 15 spiral columns of L032 Table 1 (`tests/test_mander1988_observed_complete_20261204.py`). The numerical energy balance gives 1.01-1.15 x the printed theoretical eps_cu of those columns (mean 1.08; the paper prints no longitudinal-steel curve) and about 2 x for the L032 walls with the printed rho_s = rho_x + rho_y (rho_s/2 reproduces 9 of 12); it is a comparison tool, not a design value.
- Output is a candidate fibre-material input, not a calibrated material and not an NBC 105:2025 Annex A detailing check.

## Required thesis engineering changes
Read the verified hoop/bar layout per section from the approved reinforcement register, compute core inputs, record the adopted eps_cu coefficient and source, then map the result to the core Concrete01/02/CM parameters through the existing material-override path with provenance. Calibrate against test data before any NLTHA claim.

## Cited scientific context
- Mander, Priestley and Park (1988), Theoretical stress-strain model for confined concrete, J. Struct. Eng. 114(8): 1804-1826, DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804).

## Required regression output
`python -m pytest tests/test_mander_confinement.py` and `python tests/verify_ref_tags.py`.

[Source module index](../../00_SOURCE_GUIDE_INDEX.md) · [G00–G10 acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)

## Literature links (indexed)
The code in this module cites these indexed papers. A citation records provenance, not validation of this building.
- L031: J. B. Mander et al., *Theoretical stress-strain model for confined concrete*, doi:10.1061/(ASCE)0733-9445(1988)114:8(1804). Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.


## 2026-12-09 — reuse validated Popovics shape

The Eq. 64 comparison integrator validates fixed material scalars on entry. Within each quadrature sweep, retain validation of every strain and the first-point Ec > Esec check, then reuse the invariant shape parameter. Both the public stress function and the integrator use one private stress expression. No change to L031 Eqs. 3, 4, 6, 8, 59–64, registry keys/values, 60 bisection iterations, trapezoidal mesh or accumulation order, default strain limit, no-root return, geometry, grade, cyclic law or specimen-transfer status. Existing Eq. 64 wall discrepancies remain documented and this is not project material qualification.

Local Linux CPython 3.13.5 transcribed-kernel experiment, three fixed synthetic input sets per timing, seven alternating pairs: median 234.444 → 97.027 ms (2.416×), traced Python peak 784 → 784 bytes. 42 timed value comparisons and 33 additional bit-identical value / exact error comparisons. Explicit unchanged L031 source coefficients supplied for benchmark; no registry value was changed. Not an imported-production or native solver benchmark. Full reproducibility details and earlier rejected variants: `engineering/agent_edits/2026-12-09/mander-energy-shape-profile.json`. New production regression: `tests/test_mander_energy_shape_reuse.py` (CI pending at creation).
