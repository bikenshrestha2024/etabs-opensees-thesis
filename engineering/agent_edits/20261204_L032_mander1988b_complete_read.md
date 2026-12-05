# 2026-12-04 L032 (Mander, Priestley, Park 1988b) complete read

Model: UNKNOWN (not observed).

Preflight: AGENTS.md, READ_FIRST physical-model contract, read-first SKILL and LITERATURE_VALUES_AND_NLTHA read; branch feat/20261202-confinement-switch, base 2e1977b4. Comparison-only experimental paper; no building-model, support (32), mesh (44) or load-case effect; no production behaviour changed.

Read: all 23 pages (pdftotext plus page images of Tables 1-4 and Figs. 1, 4, 5, 7-12). The paper prints no new equation; its theory is L031.

Changed
- `verified_source_values.py`: ~211 new `mander1988b.*` keys (specimen detailing Figs. 1 and 9, Fig. 10 plain-wall data, square age study Figs. 7-8, NZS 3101 numbers as quoted, wall derived means, 9 documented-discrepancy keys); the 26 existing L032 keys now carry a provenance class token.
- `mander_confinement.py` (L031 module extended, no new file): `confinement_effectiveness_circular` (Eqs. 14-15), `effective_lateral_pressure_circular` (Eq. 19), `popovics_confined_stress` (Eqs. 3-8), `ultimate_strain_numerical_energy_balance` (Eq. 64).
- `mander1988_observed_behavior.py`: Fig. 1/Fig. 9 detailing to ke, rho_s, rho_cc, f'l; plain-wall data; printed-ratio audit; strain-rate and hoop-grade helpers.
- `mander1988b_rectangular_walls.csv`: wall 2 strain rate corrected 1e-5 -> 0.0133 (Table 3, Fig. 12c); plain walls 7, 8, 15, 16 f'co, eps_co, Ec filled from Fig. 10.
- Tests: `tests/test_mander1988_observed_complete_20261204.py` (39 tests). Register, literature code map and L032 index note regenerated/updated.

Findings: L031 (`mander1988.*`) and L032 (`mander1988b.*`) keys are not mixed (test added); the observed-behaviour module is L032 and correctly reads only `mander1988b.*`. Eq. 15 reproduces all 15 printed Table 1 ke values; discrepancies are documented in `docs/source/components/sections/mander1988_observed_behavior.py.md`.

Not changed: production model behaviour, any ASSUMED/UNVERIFIED model value; Fig. 6 and the stress-strain curves are not digitized.
