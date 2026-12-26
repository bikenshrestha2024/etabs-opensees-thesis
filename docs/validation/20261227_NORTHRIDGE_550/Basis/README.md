# M0–M6 • periods and member design basis

**Research check only.** Local snapshot 2026-12-27T00:14:15+05:45. The most recent common member design available in all seven layout folders is **20261226_235303**. Every design has `approved=false`. These are saved results and independent arithmetic checks. No structural analysis was launched here.

## Why the X and Y periods differ

The 25 occupied storeys reach 95 m. The calculation uses two effective **12 m coupled X wall lines**, at y = 6 and 12 m. On each line the first-storey piers span x = 6–8, 10–14 and 16–18 m. Two openings leave only 8 m of wall per line. The calculation uses 12 m for the line length and (2 + 4 + 2) × 0.60 = 4.80 m² for each cross-section. It does not count solid wall across openings. In Y, three 6 m walls at x = 6, 12 and 18 m span y = 6–12 m. See [35 measured wall lines](Walls.csv).

| Interpretation | Effective Aw, m² | Empirical, s | 1.25 × empirical, s |
|---|---:|---:|---:|
| X, two coupled lines, project input | 2.073175 | 1.585025 | 1.981281 |
| X, six separate piers, sensitivity | 1.930637 | 1.642493 | 2.053117 |
| Y, three walls | 2.203080 | 1.537584 | 1.921980 |

Treating the X piers separately increases the cap but **changes no selected period** when the same recorded displacements are used. Filling the openings would give Aw = 3.109762 m² and a 1.617709 s cap, inconsistent with this geometry. The grouped 12 m length and 600 mm composite area are project assumptions. NBC §5.1 does not explicitly classify this plated, perforated wall as one continuous RC wall. Its applicability needs engineering review.

## Directional comparison

Each X value is both the Rayleigh and adopted period. All ULS Y periods are capped at 1.921980 s. At SLS, M3 and M5 use the shorter Rayleigh Y period. Units are seconds.

| Layout | ULS X | ULS Y Rayleigh | SLS X | SLS Y Rayleigh | SLS Y adopted | CHS / FVD legs | Latest batch | Standalone MRSM cases |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| M0 | 1.918223 | 2.387569 | 1.622005 | 2.007158 | 1.921980 | 0 / 0 | 231253 FINISHED | 12/12 |
| M1 | 1.829226 | 2.231496 | 1.582482 | 1.938837 | 1.921980 | 20 / 0 | 231303 FINISHED | 12/12 |
| M2 | 1.919013 | 2.388424 | 1.622693 | 2.007868 | 1.921980 | 0 / 20 | 232835 FINISHED | 12/12 |
| M3 | 1.790695 | 2.197867 | 1.559789 | 1.921838 | 1.921838 | 56 / 0 | 232905 FINISHED | 12/12 |
| M4 | 1.847562 | 2.317391 | 1.586323 | 1.977879 | 1.921980 | 36 / 20 | 234422 FINISHED | 12/12 |
| M5 | 1.771492 | 2.168352 | 1.555837 | 1.913925 | 1.913925 | 112 / 0 | 234457 FINISHED | 12/12 |
| M6 | 1.841526 | 2.309564 | 1.587726 | 1.979668 | 1.921980 | 72 / 40 | 235944 FINISHED | 12/12 |

[Periods.csv](Periods.csv) includes empirical values, caps, weights, ESM base shears, method eligibility and batch IDs. Every directional value was recomputed from 25 storeys using g = 9.81 m/s², for 700 floor records. Maximum Rayleigh discrepancy against 343 combination receipts is 7.06e-11 s. The occupied level 25 includes 30% of 1,920 kN live load. The effective seismic weights exclude restrained-base masses.

The modal first period and mode with greatest directional mass appear separately in [Scaling.csv](Scaling.csv). Those values serve a different purpose than the §5.1 design period. At 95 m, with periods above 0.5 s, ULS ESM serves as comparison and the scaling reference. MRSM governs the ULS linear seismic analysis. SLS permits ESM.

## What the files establish

- The model, configuration and weight digest match the current data for all 343 first-order receipts, covering 49 combinations per layout. All identify 32 supports, `BESIDE_PLATE` and `TBI`. Initial P-Delta is a separate check. The signed member combinations cannot be presented as full second-order results. [Initial.csv](Initial.csv) reconciles 56 saved signed and eccentric cases with the ULS reference and checks all 25 drift ratios for each. The study uses 1.2D + 0.5L ± 1.5E with NBC ULS static E as a sensitivity. No complete IS 16700 verification is implied.
- Mass and the RC stiffness terms are net once in the corrected section audit. The outer wall dimension is 600 mm including a 36 mm central plate, leaving 564 mm of RC on plated panels. All models contain 3,200 plated wall panels. The 200 other source wall panels represent 100 explicit 600 × 1,500 mm coupling beams with 2 m clear span in the TBI route. Assembly and plate code digests match the corrected audit. Its old 223525 design column was excluded. The schedule identifies the same 564 mm net RC. The generic receipt label `LEGACY_GROSS_SHELL` alone cannot identify whether plate displacement was deducted.
- [Jobs.csv](Jobs.csv) separates the original 22:49–22:54 combination runs from later stage checks. The original M2/M4 load-path stages failed. Their later status is shown independently. [LoadPath.csv](LoadPath.csv) checks current five-pattern totals against gravity for each layout. At this snapshot 35 of 35 current pattern rows report PASS and the peak support imbalance is 1.6e-09 kN. These standalone CSV files have no run digest and cannot retroactively clear a failed stage. A finished combination-only job does not supply fresh modal, drift or initial P-Delta evidence. [OpenChecks.csv](OpenChecks.csv) lists attached exceptions. **7/7** layouts have a completed later code report. Each attached failure concerns missing full-length nonlinear pairs. Structural performance under those earthquakes remains undetermined. Later reports do not automatically certify the refreshed reinforcement.
- The standalone modal and response-spectrum files support **84/84** checks at this snapshot. Each available case matches the model and its modal numeric identifier, uses the §5.1 reference period, scales forces by max(1,V/VR) and leaves §7.5 drift scaling at unity. Only completed stages paired to a fresh job appear in this count. The 343 combination receipts cannot replace those files.
- [Schedules.csv](Schedules.csv) uses M45, 550 × 1,000 mm beams, 300 columns at 1,100 mm square and 150 at 1,250 mm square, 140 mm slab and inverted-V CHS 406.4 × 20. M0 and M2 have no conventional CHS braces. The SHS host IDs in damped layouts are explicitly omitted as conventional braces. FVD study values Cd 5,200 and α 0.4 do not establish full-record acceptance.
- Against 230921, only the beam array changed. Eight common hoop details changed per layout. At L12, tags 380, 388, 396 and 404 now have 4-legged Ø10 at 75 mm. At L24, 508–511 now have 4-legged Ø12 at 125 mm. Sixteen overall beam use ratios changed per layout. [BeamChanges.csv](BeamChanges.csv) includes hoop-utilization-only changes. The common RC maxima include beams 0.999872 and coupling beams 0.999647. The separate CHS peak is 0.886650 in M1.
- Zero nominal unsatisfied rows do not close 100 short-pier proportions and 45 boundary steel ratios above 4% per layout. IS shear sensitivity remains separate at 10 wall and 72 coupling rows per layout. The archived adjacent-brace factor is yield-limited. No unrestricted Annex B, anchorage, composite plate connection, full time-history or foundation acceptance is claimed.

## Source definitions and reproducibility

NBC 105:2025 §§3.2.1–3.2.2 p. 17, §§5.1.1–5.1.3 pp. 28–30, §5.2 Table 5-1 p. 30 and §7.5 p. 41. The supplied PDF is identified by digest in [Sources.csv](Sources.csv). [DUDBC, Seismic Design of Buildings in Nepal](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf).

- Aw = Σ Awi [0.2 + min(Lwi/H, 0.9)²].
- Te = 0.075 H^0.75 / √Aw. TR = 2π √[Σ Wi di² / (g Σ Fi di)]. Adopt min(TR, 1.25 Te).
- basis.py (local package) reads archived files only. SHA-256 paths in Sources.csv are relative to the outputs directory except the local PDF. Running job histories may continue changing. A local copy of each in-progress status is preserved under its batch ID. The original model and design match by model digest and the full set of combination IDs. The design JSON alone does not hash-bind every force file to its schedule.
