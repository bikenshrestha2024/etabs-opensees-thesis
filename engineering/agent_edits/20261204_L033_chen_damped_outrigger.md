# 2026-12-04 L033 Chen 2010: duplicate removed, independent cross-check added

Model label: UNKNOWN (not observed).

Correction: the earlier commit 7d044e2e added `components/sections/damped_outrigger_chen_2010.py` and 7 `chen2010.*` register keys. The repository already had Eq. 18, Eqs. 44-49 and the Eq. 50/51 constants (`damped_outrigger_analysis.py`, keys `chen2010.xi_max.c*`, `chen2010.c_opt.k*`, see 20261203_damped_outrigger_seven_papers.md). My module duplicated them, so the module, its guide, README line and the 7 duplicate keys were removed.

Kept: `tests/test_chen_2010_independent_crosscheck_20261204.py`, a solver derived from Eqs. 10-13 that shares no code with `chen2010_f`. It agrees with the repository solver (damping ratio within 1e-4 at 4 test points, 0.9299 at alpha 0.51, c 0.47 against the paper's 0.93) and reproduces Table 1 limits. This confirms the Eq. 18 transcription.

Also: index record L104 (added 2026-12-04) duplicated L034 (same DOI) and was removed; L027 and L034 notes corrected.
Not engineering acceptance; no native ETABS-OpenSees or NLTHA run.
