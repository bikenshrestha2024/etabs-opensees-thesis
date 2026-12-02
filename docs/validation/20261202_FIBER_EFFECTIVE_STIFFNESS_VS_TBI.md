# Fiber-section effective stiffness vs PEER TBI 2017 Table 4-3 (2026-12-02)

**Status:** `SECTION_CALCULATION_NOT_VALIDATION`. Monotonic moment-curvature of the repo's RC fiber sections with the research-baseline materials, compared with the TBI 2017 flexural effective stiffness for MCER analysis (columns 0.7, beams 0.3 of Ec Ig). The measure is the first-yield secant EI = My1 / phi_y1 (the Priestley effective stiffness), divided by Ec Ig with gross Ig and Ec = IS 456 5000 sqrt(fck). The secant at nominal moment (in the JSON) includes post-yield softening and is not comparable to the table. This does not validate the building model. Axial ratios are swept (0 to 0.3) and also taken from the building's own columns (median, 90th percentile and maximum compression of a 1.0 D + 1.0 L gravity solve of a container rebuild; see Axial load source).

**Machinery check (elastic section, must equal E Ig):** relative error 6.2e-04.

## Axial load source

Real axial loads: `20261202_COLUMN_AXIAL_1D1L_REBUILT.json`, label `EXPLORATORY_REBUILD_NOT_ACCEPTANCE`. Full gravity 1.0 D + 1.0 L (not the NBC 105:2025 Table 5-1 seismic weight), 32 physical supports. Applied total 320047.79 kN against 311367.31 kN in the user's primary run: the rebuild uses default assembler policies (gross beam length), so column forces are approximate. Solver PASS is a total-reaction balance only, not native acceptance and not a per-joint ETABS comparison.

## Headline

- Columns: EI/(Ec Ig) from 0.11 to 0.36 over swept axial ratios 0 to 0.3, against TBI 0.7.
- Columns at the building's own axial loads (P/(f'c Ag) 0.11 to 0.40, all cases and both strength bases): 0.22 to 0.36.
- Beams (zero axial load): 0.11 to 0.14, against TBI 0.3.
- The fibers have no concrete tension, so the section is cracked from the first load step. Low reinforcement ratios (about 0.5 to 0.65 percent in the column templates) and the curved Concrete01 compression law at first yield lower the ratio further. TBI's table is a design value with a different basis, so a lower fiber value is a prompt to check the model, not proof that it is wrong.
- Confined-core artifact, 1100 mm column, P = 0.3 f'c Ag, 24 MPa: Concrete01 confined core gives 0.26 against 0.32 unconfined (-21 percent), although confinement should not soften the elastic range. The Concrete04 core gives 0.33 (+4 percent).

## Columns

FY = first-yield secant ratio with Ec = IS 456; FYt = same with Ec = Concrete01 tangent 2 f'c / eps_c0.

| Section | Strength basis | Core case | Load | P/(f'c Ag) | FY | FYt | TBI |
|---|---|---|---|---|---|---|---|
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | UNCONFINED | SWEEP | 0.0 | 0.17 | 0.17 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | UNCONFINED | SWEEP | 0.1 | 0.25 | 0.26 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | UNCONFINED | SWEEP | 0.2 | 0.30 | 0.31 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | UNCONFINED | SWEEP | 0.3 | 0.32 | 0.33 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | UNCONFINED | REAL_median | 0.1655 | 0.29 | 0.29 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | UNCONFINED | REAL_p90 | 0.2959 | 0.32 | 0.33 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | UNCONFINED | REAL_max | 0.3959 | 0.28 | 0.28 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | SWEEP | 0.0 | 0.16 | 0.16 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | SWEEP | 0.1 | 0.22 | 0.22 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | SWEEP | 0.2 | 0.25 | 0.26 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | SWEEP | 0.3 | 0.26 | 0.26 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | REAL_median | 0.1655 | 0.24 | 0.25 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | REAL_p90 | 0.2959 | 0.26 | 0.26 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | REAL_max | 0.3959 | 0.25 | 0.25 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | SWEEP | 0.0 | 0.17 | 0.17 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | SWEEP | 0.1 | 0.25 | 0.26 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | SWEEP | 0.2 | 0.30 | 0.31 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | SWEEP | 0.3 | 0.33 | 0.34 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | REAL_median | 0.1655 | 0.29 | 0.29 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | REAL_p90 | 0.2959 | 0.33 | 0.34 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | REAL_max | 0.3959 | 0.34 | 0.35 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | UNCONFINED | SWEEP | 0.0 | 0.14 | 0.14 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | UNCONFINED | SWEEP | 0.1 | 0.23 | 0.23 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | UNCONFINED | SWEEP | 0.2 | 0.28 | 0.29 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | UNCONFINED | SWEEP | 0.3 | 0.31 | 0.31 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | UNCONFINED | REAL_median | 0.1566 | 0.26 | 0.27 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | UNCONFINED | REAL_p90 | 0.2882 | 0.31 | 0.31 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | UNCONFINED | REAL_max | 0.3152 | 0.31 | 0.31 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | SWEEP | 0.0 | 0.13 | 0.13 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | SWEEP | 0.1 | 0.20 | 0.20 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | SWEEP | 0.2 | 0.24 | 0.24 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | SWEEP | 0.3 | 0.25 | 0.25 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | REAL_median | 0.1566 | 0.22 | 0.23 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | REAL_p90 | 0.2882 | 0.25 | 0.25 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE01 | REAL_max | 0.3152 | 0.25 | 0.25 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | SWEEP | 0.0 | 0.14 | 0.14 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | SWEEP | 0.1 | 0.23 | 0.23 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | SWEEP | 0.2 | 0.29 | 0.29 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | SWEEP | 0.3 | 0.32 | 0.32 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | REAL_median | 0.1566 | 0.26 | 0.27 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | REAL_p90 | 0.2882 | 0.32 | 0.32 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | M30_BASELINE_24MPa | CONFINED_CONCRETE04 | REAL_max | 0.3152 | 0.32 | 0.33 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | UNCONFINED | SWEEP | 0.0 | 0.15 | 0.12 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | UNCONFINED | SWEEP | 0.1 | 0.26 | 0.22 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | UNCONFINED | SWEEP | 0.2 | 0.33 | 0.28 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | UNCONFINED | SWEEP | 0.3 | 0.36 | 0.30 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | UNCONFINED | REAL_median | 0.1152 | 0.27 | 0.23 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | UNCONFINED | REAL_p90 | 0.206 | 0.33 | 0.28 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | UNCONFINED | REAL_max | 0.2756 | 0.35 | 0.30 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | SWEEP | 0.0 | 0.14 | 0.12 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | SWEEP | 0.1 | 0.23 | 0.20 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | SWEEP | 0.2 | 0.28 | 0.24 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | SWEEP | 0.3 | 0.29 | 0.25 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | REAL_median | 0.1152 | 0.24 | 0.21 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | REAL_p90 | 0.206 | 0.28 | 0.24 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | REAL_max | 0.2756 | 0.29 | 0.25 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | SWEEP | 0.0 | 0.15 | 0.12 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | SWEEP | 0.1 | 0.26 | 0.22 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | SWEEP | 0.2 | 0.33 | 0.28 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | SWEEP | 0.3 | 0.36 | 0.31 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | REAL_median | 0.1152 | 0.27 | 0.23 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | REAL_p90 | 0.206 | 0.33 | 0.28 | 0.7 |
| RC_COLUMN_1100x1100_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | REAL_max | 0.2756 | 0.36 | 0.31 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | UNCONFINED | SWEEP | 0.0 | 0.12 | 0.10 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | UNCONFINED | SWEEP | 0.1 | 0.24 | 0.20 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | UNCONFINED | SWEEP | 0.2 | 0.31 | 0.27 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | UNCONFINED | SWEEP | 0.3 | 0.34 | 0.29 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | UNCONFINED | REAL_median | 0.109 | 0.25 | 0.21 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | UNCONFINED | REAL_p90 | 0.2006 | 0.31 | 0.27 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | UNCONFINED | REAL_max | 0.2194 | 0.32 | 0.27 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | SWEEP | 0.0 | 0.11 | 0.10 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | SWEEP | 0.1 | 0.22 | 0.18 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | SWEEP | 0.2 | 0.27 | 0.23 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | SWEEP | 0.3 | 0.28 | 0.24 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | REAL_median | 0.109 | 0.22 | 0.19 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | REAL_p90 | 0.2006 | 0.27 | 0.23 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE01 | REAL_max | 0.2194 | 0.27 | 0.23 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | SWEEP | 0.0 | 0.12 | 0.10 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | SWEEP | 0.1 | 0.24 | 0.20 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | SWEEP | 0.2 | 0.31 | 0.27 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | SWEEP | 0.3 | 0.35 | 0.30 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | REAL_median | 0.109 | 0.25 | 0.21 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | REAL_p90 | 0.2006 | 0.31 | 0.27 | 0.7 |
| RC_COLUMN_1250x1250_FIBER | PRIMER_5KSI | CONFINED_CONCRETE04 | REAL_max | 0.2194 | 0.32 | 0.28 | 0.7 |

## Beams (zero axial load), both bending axes

The repo's section definition puts width_mm along local y and depth_mm along local z, so which axis is the strong axis depends on element orientation in the building model, which this check did not inspect.

| Section | Strength basis | Bending depth (mm) | FY | FYt | TBI |
|---|---|---|---|---|---|
| RC_BEAM_600x800_FIBER | M30_BASELINE_24MPa | 600.0 | 0.13 | 0.13 | 0.3 |
| RC_BEAM_600x800_FIBER | M30_BASELINE_24MPa | 800.0 | 0.14 | 0.14 | 0.3 |
| RC_BEAM_600x800_FIBER | PRIMER_5KSI | 600.0 | 0.11 | 0.10 | 0.3 |
| RC_BEAM_600x800_FIBER | PRIMER_5KSI | 800.0 | 0.12 | 0.10 | 0.3 |

## Limits

- Monotonic loading, gross Ig, no shear or bar-slip flexibility, no strain hardening beyond Steel02 b = 0.01.
- Some runs stop before 600 steps when Newton fails past large curvature; first yield was found in every listed row.
- The TBI value is read from PEER Report 2017/06 Table 4-3; its intended use (elastic segments between hinges, member type, axial load) was not studied here.
