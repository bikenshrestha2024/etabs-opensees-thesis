# CHS457 transfer regression tests

[Source](../../../tests/test_chs457_transfer.py) · [Replay](../components/nbc105/chs457_transfer.py.md) · [Evidence and exclusions](../../validation/CHS457_TRANSFER.md)

Run `python -m pytest -q tests/test_chs457_transfer.py` in the project Conda environment. Tests cover the ideal concrete projected area, reversal of coincident shear forces, spring-grid buckling, incomplete input refusal, the slip comparison and the base group resultant with static and bounded actions. The simplified tests require no private building inputs. They cannot qualify group breakout or the actual plate restraint.