# Kobe study checks

The longer prefix tests require exact committed clocks, finite signed responses,
unique channels and immediate indication of any partial drift exceedance.

[Source](../../../tests/test_studio_kobe_replay.py) · [Worker](../components/ui/studio_kobe_replay.py.md)

Check strict drift threshold handling, model and direction mismatches, partial runs and recorder discontinuities. A negative signed peak on the last floor at the final step must govern. These tests use generated arrays and do not validate the building.
