# mander1988_observed_behavior.py

Loader and cross-check helpers for Mander, Priestley and Park (1988b, L032, *Observed stress-strain behavior of confined concrete*, J. Struct. Eng. 114(8):1827-1849, doi 10.1061/(ASCE)0733-9445(1988)114:8(1827)). Comparison only; nothing here is applied to the building model.

**What the paper contains.** It is experimental: 15 spiral circular columns (Table 1, Table 2, Figs. 1-6), 5 square age-study columns of Scott et al. (Figs. 7-8), 16 rectangular wall units of which 12 are reinforced (Table 3, Table 4, Figs. 9-12). It prints no new equation. Its theory is the companion paper L031 (f'cc Eq. 29, eps_cc Eq. 5, Ec Eq. 7, ke Eqs. 14-15 and rectangular, f'l Eqs. 19, 27-28, energy balance Eqs. 59-64), registered as `mander1988.*` and implemented in `mander_confinement.py`. Registry keys of this paper are `mander1988b.*` (source L032); the two families are not mixed (`RegistryKeyAudit` test).

**Functions.** `load_circular_columns` (17 rows; the two plain cylinders have no ratios), `load_rectangular_walls` (16 rows; confinement and result columns are blank for the plain walls 7, 8, 15, 16, whose f'co, eps_co, Ec from Fig. 10 were added 2026-12-04), `mean_ratios`, `reported_circular_means`, `ke_in_reported_range`, `circular_unit_reinforcement` / `circular_unit_from_detailing` (Fig. 1 detailing to ke, rho_s, rho_cc, f'l), `wall_reinforcement_ratios` (Fig. 9 detailing to rho_l and rho_cc), `plain_wall_data`, `plain_wall_for_table4`, `printed_ratio_mismatches`, `strain_rate_magnification`, `hoop_grade_ecu_ratio` (275/380 = 0.72), `energy_balance_ecu_from_row`.

**Verified against the paper (tests/test_mander1988_observed_complete_20261204.py, plus the 2026-12-03 tests in test_chang_mander_shegay_mander_full_20261203.py).**
- Eq. 15 with the Fig. 1 pitch and bar size reproduces the printed ke of all 15 spiral columns to three digits (unit 11: 1.002, Table 1 note e); rho_s = 4 Asp/(ds s), rho_cc from the bars and f'l = 0.5 ke rho_s fyh match Table 1 within 1.5 %.
- Eq. 29 reproduces the printed theoretical f'cc within 1 %; Eq. 5 reproduces the printed theoretical eps_cc within 4 % (rounding) for circular columns and walls; Ec/(5000 sqrt(f'co)) is 0.97-1.13 (columns) and 0.86-0.98 (walls).
- Table 3 rho_s = rho_x + rho_y holds for all 12 walls; rho_l (gross 150 x 700) and rho_cc (core to hoop centreline, cover 25 mm) are reproduced from the Fig. 9 bars; f'lx, f'ly = ke rho fyh within 1.5 %; the Fig. 11 f'l of wall 12 (8.08) is the mean of fly and flx.
- Table 4 plain-concrete columns equal the Fig. 10 walls of the same batch and rate (wall 2 uses wall 7; walls 1, 3-6 wall 8; walls 9-14 wall 15).

**Documented discrepancies (kept, not resolved).**
1. Table 4 wall 14, eps_cc ratio printed 1.70; the printed 0.0046/0.0043 gives 1.07. The wall mean eps_cc ratio is 1.295 as printed, 1.242 recomputed (derived keys `mander1988b.wall.mean_*`).
2. Table 3 wall 2 strain rate is 0.0133/s (Fig. 12c, Table 4 plain data of wall 7); the earlier transcription had 1e-5 and was corrected on 2026-12-04.
3. Fig. 4 insets and the Fig. 11 legend print fy 310 / 300 / 320 MPa where Tables 1 and 3 print 295 / 296 / 290; Fig. 5(a) prints R12-109 for column 3 where Fig. 1 prints R12-103 (Table 1 reproduces 103); Figs. 2(b), 3(b) print eps_cu 0.036 / 0.061 against 0.035 / 0.060 in Table 2.
4. The text and Fig. 12(d) print rho_s of wall 13 as 0.0786; Table 3 prints 0.0787.
5. The abstract's 31 columns equals 15 spiral columns + 16 walls; the 5 square age-study columns are additional.
6. Eq. 64 with the printed rho_s gives 1.01-1.15 x the printed theoretical eps_cu of the circular columns (mean 1.08), but about 2 x for the walls; rho_s/2 reproduces 9 of 12 walls (not walls 3, 13, 14). How the paper computed the wall values is not printed. With the assumed equally spaced bar layout, the rectangular ke is 3-7 % above the printed 0.650/0.700 for walls 1, 2, 9, 10 and is not reproduced for the overlapping-hoop and cross-tie walls 3, 13, 14.

**Applicability to the thesis.** None directly: concentric tests of 500 mm spirals and 150 x 700 mm walls at 28-41 MPa with grade 275-380 steel, not the 25-storey RC core wall/columns. The value of the paper is as an experimental check of the Mander confinement model that the project may use for confined cores (unconfined-to-confined strength gain, strain at peak, eps_cu at first hoop fracture) and as evidence of where it is conservative (f'cc +1.7 % circular, +2.3 % walls) or not (eps_cc of slow-rate walls). Values are registered and tested; no production model value was changed.

Tests: `tests/test_mander1988_observed_complete_20261204.py`, `tests/test_chang_mander_shegay_mander_full_20261203.py`.
