# ESM drift and P-Delta check

Use `--is-initial --state ULS` for a separate [IS 16700 §7.2(d) sensitivity](../model/linear_layout_matrix.py.md). It evaluates 1.2D + 0.5 imposed ± 1.5 NBC static E, each axis and both accidental eccentricities, on orthogonal layouts. Initial.csv and Initial.json contain elastic responses after removing the corresponding gravity-only displacement. No NBC design amplifier or compliance label is applied to these results.

[Source](../../../../components/nbc105/esm_drift_pdelta.py) · [Combinations](linear_foundation_combinations.py.md) · [Run all checks](../model/run_all_checks.py.md)

Solves every signed ESM combination of the chosen limit state twice, first order and with P-Delta, on the same elastic model.

- **Drift.** The largest floor-edge storey drift of each combination, minus the gravity-only state. ULS drift uses Rμ and the deflection factor of NBC 105:2025. The limits are 0.025 (ULS) and 0.006 (SLS), §5.5.3.
- **P-Delta ratio.** P-Delta drift divided by first-order drift at the governing storey.
- **θ = P·Δ/(V·h).** Compared with the 0.10 label of ASCE/SEI 7 §12.8.7 for information. NBC 105:2025 prints no limit for this coefficient.
- **Overturning.** Base moment with P-Delta divided by the first-order value.

```powershell
python -m components.nbc105.esm_drift_pdelta "<export>" "<output folder>" --state ULS --site site.json
```

`site.json` holds `soil`, `Z`, `I`, `rmu`, `omegau`, `omegas` and optional `aw_x_m2`, `aw_y_m2`. Without it the matched workbook is used. The output is `ESM_Drift_and_PDelta.json` and a CSV with one row per combination and storey.

M2, Soil C, Z 0.35, 23 December 2026:

| State | Axis | Period | Base shear | Drift | Storey | P-Delta ratio | θ max |
|---|---|---:|---:|---:|---:|---:|---:|
| ULS | X | 2.039 s | 24,088 kN | 0.888 % | 14 | 1.012 | 0.022 |
| ULS | Y | 1.922 s | 25,549 kN | 1.773 % | 13 | 1.021 | 0.043 |
| SLS | X | 1.717 s | 23,358 kN | 0.152 % | 13 | 1.007 | 0.014 |
| SLS | Y | 1.922 s | 20,865 kN | 0.267 % | 13 | 1.013 | 0.028 |

The ULS values equal the independent storey sweep. §3.2.1 does not allow ESM for the ULS design of this building, so the ULS rows are for comparison. Use MRSM for design.

## Fixed core and initial analysis

The shared checked_initial_rows function compares every stored signed combination with the expected pattern categories and ±5% accidental eccentricities. IS 16700:2023 §7.2(d), printed p. 7, uses 1.2 DL + 0.5 IL ± 1.5 EL here. The project uses the NBC ULS static earthquake reference in this separate initial analysis. Site identity and both base shears and periods must agree with the same batch ULS drift basis within 1 part per million for the numerical values. No wind study is included.

## Floor and member recorders

Every signed row now includes the first-order and second-order elastic master motion in mm along the excitation axis, second-order Rz in radians and absolute base overturning moment in kN m. These come from the solved displacement and reaction vectors with the gravity baseline removed. They require no extra factorization. Edge drift remains the worst corner value and uses its original NBC multipliers.
