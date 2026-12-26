# Apply matched membrane and bending stiffness to concrete leaves surrounding P28

[Source](../../../../components/nbc105/chs457_net.py) · [Tests](../../tests/test_chs457_net.py.md) · [Design checks and reproduction](../../../validation/CHS457_RECHECK.md)

The solver checks both stiffness profiles against 3,400 P28 panels and leaves 200 unplated RC panels per profile unchanged. Use a fresh destination and the same R84 source hashes as the M45 reruns. The effective thickness represents a stiffness integral and must never appear as a construction dimension.
