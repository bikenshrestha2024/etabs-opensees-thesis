# nepal_site_and_ssi_literature.py — source documentation

**Python source:** [components/sections/nepal_site_and_ssi_literature.py](../../../../components/sections/nepal_site_and_ssi_literature.py)
**Values:** `components/sections/verified_source_values.py` (keys `bhandary2021.*`, `lamichhane2025.*`, `chaulagain2015.*`, `amini2026.*`)
**Tests:** [tests/test_nepal_site_and_ssi_literature_20261209.py](../../../../tests/test_nepal_site_and_ssi_literature_20261209.py)

## What it does
Reference relations and printed numbers from four papers read on 2026-12-09 (L118–L121). Nothing here changes a model, an NBC 105:2025 period, spectrum or load.

| Paper | Functions |
|---|---|
| L118 Bhandary 2021 | `bhandary2021_table1`, `_kramer_period_s`, `_resonance_class`, `_class_counts`, `_label_counts`, `_header_definition_fit_count` |
| L119 Lamichhane 2025 | `lamichhane2025_pga(city, 475 or 2475)` (spread of reviewed studies) |
| L120 Chaulagain 2015 | `chaulagain2015_fragility`, `_mean_damage_ratio`, `_zone_mmax` |
| L121 Amini and Rezaee 2026 | `amini2026_foundation_radii`, `_shear_modulus_pa`, `_spring_stiffness`, `_effective_period`, `_effective_period_from_printed_inputs`, `_effective_damping`, `_period_increase_over_fixed_pct`, `_validation_difference_pct`, `_I_theta_printed_over_recomputed` |

## Rules
- One paper per component; none of these is an NBC 105:2025 value. Lamichhane quotes NBC 105 (2020): those PGAs are flagged `NBC2020_AS_QUOTED`.
- The stored values are canonical (percent as a fraction, N/m as kN/m, N*m as kN*m, N as kN); the Amini spring functions work in SI.
- Printed inconsistencies are kept as `DOCUMENTED_DISCREPANCY`, never silently corrected: Bhandary (delta T header fits 21 of 33 rows at 0.01 s; the DUDBC tag counts cannot contain Table 1; sediment 600 m and 650 m), Lamichhane (text and Fig. 10 plateau), Amini (I_theta, G divisor, 60-storey damping 0.036 against 0.0305, Table 4 percentage basis, Te not reproduced from the printed inputs: about 5.04 s against 4.71 s).
- Bhandary Table 1 is a hand transcription from the page image; the tests guard it with the printed class shares (about 35 and 25 percent).
