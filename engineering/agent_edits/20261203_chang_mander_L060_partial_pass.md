# L060 Chang and Mander (1994) second partial pass (cyclic steel, concrete rules, CIST)

> Correction 2026-12-05: this record was first titled "completion pass" and saved as `20261203_chang_mander_L060_complete.md`. That over-claimed: the pass did not read every page (see its own "Not reproduced" list and `20261205_L060_chang_mander_remaining_read.md` for the page ledger). Title and file name corrected; the content below is unchanged.

- Model label: UNKNOWN (not observed in session).
- Date: 2026-12-03.
- Scope: comparison-only literature modules; no ETABS/OpenSees model value, EDB or NLTHA input changed. Solver tests are not engineering acceptance.
- Added: `steel_cyclic_chang_mander_1994.py` (Eqs. 2-7 to 2-85), `concrete_cyclic_rules_chang_mander_1994.py` (Sec. 3.9), CIST procedure and Park-Paulay/zone functions in `shear_cist_chang_mander_1994.py` (Eqs. 4-103 to 4-166).
- Corrected: `concrete_chang_mander_1994.tsai_n/tsai_stress` used a Popovics-like form cited to Eq. 3-46 (the Richart confinement equations); now Eq. 3-17 with n = Ec eps_c / f'c (Eq. 3-128), verified on the rendered pages. The old form overshot f'c before the peak. Regression test added.
- Register: new keys `chang_mander1994.steel.{mp,env,rev,deg}.*`, all consumed; unused Newton-step keys removed (bisection used).
- Not reproduced / unresolved: Ji 2023 neutral-axis depth c (not printed; TSW2 2.89 % cannot be recomputed), Shegay Table 5 (constants only), L060 Eq. 2-111 fy unit (psi assumed, unconfirmed), stateful hysteresis drivers, Ch. 4 iteration loop and moment-curvature analysis, Sec. 4.5 validation specimens.
