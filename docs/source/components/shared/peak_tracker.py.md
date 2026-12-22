# peak_tracker.py — signed peaks with their time and the actions of that time

**Python source:** [components/shared/peak_tracker.py](../../../../components/shared/peak_tracker.py)
**Callers:** [component_history.py](component_history.py.md), [modal_history.py](../linear_time_history/modal_history.py.md)

A column, a wall pier or a coupling beam is checked with the N, V and M that act together. Three separate envelopes do not
give that. `PeakTracker` keeps for the maximum and the minimum of every channel

- the value,
- the time, and
- all other channels of the same row at that time.

It stores nothing else, so the memory does not grow with the length of the record. One step (a running OpenSees analysis) and
a block of many steps (modal superposition) use the same code. The earlier time wins when two are equal. A value that is not
finite stops the update with an error.

`write_signed_peaks` writes maximum, minimum and their times. `write_simultaneous_actions` writes one line per governing
maximum or minimum with the actions of that instant. Both can add a constant gravity state.

**Test:** `tests/test_component_history.py` compares it with a direct search over random histories, in one block, in several
blocks and step by step.

[Source module index](../../00_SOURCE_GUIDE_INDEX.md)
