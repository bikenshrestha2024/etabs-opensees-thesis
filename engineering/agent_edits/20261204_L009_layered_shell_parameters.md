# 2026-12-04 L009 layered-shell parameters (partial batch integration)

Model label: UNKNOWN (not observed).

Changed: registered 14 `stokley_lowes2024.*` values (PUBLISHED_CALIBRATED, L009) in `verified_source_values.py`; new module `components/sections/layered_shell_wall_stokley_lowes_2024.py` with guide and 9 tests; index: L027 annotated (attached PDF is Xing 2021), L104 was added in error (duplicate of L034) and removed 2026-12-04, L044 version note, L009 inventory note; registers, remaining list, literature code map and component README regenerated.

Recorded discrepancies: rev 2.64 (Table 5.2) vs 2.56 (Sec. 6.1.1); Eq. 3.9a vs 3.9b ~170x when read literally; stc COV 69 vs 67 percent.

NOT done in this batch (no values registered, papers not fully integrated): L043, L007, L012, L055, L047, L044, L027/L034, L042, L041, L003, L010, L049, L033, L048, L056, L013, L014, L022 and the docx ESM. No production model uses the new module; no native ETABS-OpenSees or NLTHA run was made.
Tests: full suite 2948 passed, 63 skipped, 4 deselected.
