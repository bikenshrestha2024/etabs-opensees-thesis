# Outrigger storey sweep

## First-storey wall area for the 95 m reference

Use the physical line length in the direction of loading. The two X lines each have 2, 4 and 2 m of solid pier separated by two 2 m openings. Use the full 12 m in the length factor. The three Y lines are 6 m long. This follows the project workbook V10_7, NBC Calculator B5:B8, E24:N28 and E32:N35. See [Government of Nepal, NBC 105:2025, §5.1.2, pp. 29–30](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=52). The 12 m continuity assumption needs engineering review. This input changes the empirical period and can affect seismic demand. Keep the actual 6 m frame bays. Historical 6 m X area comparisons are archived.

The sweep reference uses 600 mm throughout. For variable thickness use the trial generator and direct solver. Do not reuse a reference sweep as a resized tower result.

The unit-response cache must match M0 model, configuration, limit state and archived response digest. Nonfinite or unconverged added damping stops the sweep. [Compare M0–M6](linear_layout_matrix.py.md) reports independent elastic and FVD estimates.

[Source](../../../../components/model/outrigger_storey_sweep.py) · [Unit responses](outrigger_storey_extract.py.md) · [Study tab](../ui/studio_outrigger_study.py.md) · [Damper review](../sections/fvd_replacement_review.py.md)

Finds the best outrigger storey among 3, 5, … 23 for M1 to M6 with NBC 105:2025 ESM and MRSM, for ULS and SLS. M0 is the reference.

## Method

M0 is solved once per limit state for unit brace, floor and mode loads. Adding or removing braces changes the stiffness only along the brace axes, so each layout follows from a small matrix identity (Woodbury) and not from a new building solve. Mode shapes use a Ritz basis of 40 M0 modes plus the brace responses. The brace weight and mass are included.

- Soil C, Z 0.35, I 1.0, Rμ 3.5, Ωu 1.4, Ωs 1.2, 5 % damping. The factors are constants in `SYSTEM`.
- Drift is measured at the floor edges with accidental eccentricity. Limits are 0.025 (ULS) and 0.006 (SLS).
- M2, M4 and M6 replace the host braces of the damped bays with the legs of the saved sizing review. The host weight stays.
- ESM gives dampers no stiffness, so M2 stays at the M0 drift.
- MRSM adds a damping ratio from the energy of the power-law dampers and repeats until force and movement agree. NBC 105 has no reduction rule for added damping. The sweep uses η = √(10/(5+ξ)), not below 0.55, from EN 1998-1 Eq. 3.6. **Adopting that rule is an engineering decision.**

## Run

```powershell
python -m components.model.outrigger_storey_sweep "<folder with M0 to M6>"
```

Results go to `Outrigger_Storey_Study` in that folder. The CSV files hold every row and the ranking. The JSON adds the model hashes. The first run solves M0 for both limit states in two processes. Later runs reuse those unit responses while M0 is unchanged.

## Checks against direct solves (22 December 2026)

| Quantity | Sweep | Direct OpenSees |
|---|---:|---:|
| M5, Storey 9, SLS drift X / Y | 0.10940 / 0.15513 % | 0.10941 / 0.15514 % |
| M5, Storey 9, ULS drift X / Y | 0.56738 / 0.79988 % | 0.56752 / 0.80016 % |
| M5, Storey 9, first period SLS / ULS | 2.12510 / 2.47072 s | 2.12519 / 2.47149 s |
| M5, Storey 13, SLS MRSM roof X / Y | 80.740 / 111.765 mm | 80.743 / 111.771 mm |

The damped layouts have no direct response-spectrum counterpart. Response history is their check.

## Result

Best storey and largest drift of the two axes, in percent. The change is measured from M0.

| Layout | ULS ESM | ULS MRSM | SLS ESM | SLS MRSM |
|---|---|---|---|---|
| M1 | 13 · 1.364 (−23.0) | 13 · 0.759 (−12.2) | 13 · 0.227 (−14.7) | 13 · 0.147 (−8.6) |
| M2 | none, flat | 11 · 0.804 (−6.9) | none, flat | 11 · 0.149 (−7.2) |
| M3 | 13 · 1.321 (−25.4) | 13 · 0.751 (−13.1) | 13 · 0.222 (−16.7) | 13 · 0.146 (−9.5) |
| M4 | 13 · 1.538 (−13.2) | 13 · 0.759 (−12.1) | 13 · 0.246 (−7.8) | 13 · 0.145 (−9.8) |
| M5 | 13 · 1.310 (−26.1) | 11 · 0.757 (−12.4) | 13 · 0.219 (−18.0) | 13 · 0.146 (−9.2) |
| M6 | 13 · 1.529 (−13.7) | 13 · 0.750 (−13.2) | 13 · 0.244 (−8.3) | 13 · 0.144 (−10.4) |

Storey 13 wins because the bare tower drifts most there. The lowest roof movement can fall at another storey, for example 17 for M1 under ULS MRSM. The optimum CSV lists both, with every storey within one percent of the best.

This is elastic screening. It is not design acceptance.

## Wall areas

`WALL_AREA_M2` comes from the author's decision of 12 November 2026 ([wall grouping](../../../nbc105/WALL_GROUPING_AW_METHOD.md)): Aw X = 2.0732 m² and Aw Y = 2.2031 m². The sweep saved on 22 December 2026 used Aw X = 1.9583 m², which treats each 6 m bay as a separate wall. Its X-direction forces and drifts are slightly low. A saved study with other wall areas is refused by the layout review.
