# 2026-12-04 L033 Chen 2010 damped-outrigger beam-damper model

Model label: UNKNOWN (not observed).

Changed: 7 `chen2010.*` values registered (PUBLISHED_CALIBRATED, Eqs. 50-51); new `components/sections/damped_outrigger_chen_2010.py` (Eqs. 11, 27, 44-51 plus an independent check solver), guide, 14 tests; README catalog, registers, code map regenerated.

Verification: independent solution reproduces Table 1 limits and the paper's quoted xi = 0.93 at alpha 0.51, c 0.47. Debug note: the first continuation loop stalled because its step halving was ignored for c >= 0.1; fixed and covered by the tests.

Not done: L056, L017, L001, L042, L010, L027/L104, L024, L025, L057, L058, L016, L011, L015 and the other batch papers; no production consumer; no native ETABS-OpenSees or NLTHA run.
Tests: full suite 2977 passed, 63 skipped, 4 deselected.
