# Match full linear receipts and compare gross and net shear on both wall grades

[Source](../../../../components/nbc105/chs457_recheck.py) · [Tests](../../tests/test_chs457_recheck.py.md) · [Design checks and reproduction](../../../validation/CHS457_RECHECK.md)

Call collect only after all seven pairs, signed wall cuts, coupling checks, split bars and foundation trials are ready. The comparison binds each solver receipt, checks all initial combinations and force scales, and publishes the grade-specific web area screens with explicit section exceptions. The dashboard validates the local views separately.
