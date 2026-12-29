# Tests for the Depth650 drawing tabs

[Test file](../../../tests/test_assignment_tabs.py) · [Views](../components/ui/assignment_tabs.py.md) · [Snapshot](../components/ui/assignment_geometry.py.md)

Run `python -B -m pytest tests/test_assignment_tabs.py -q -rs`. The data assertions check member counts and bar-centre uniqueness, both plate schedules, the optional preview, and paired inverted-V legs independently of the old full-bay hosts. A stale local register must be rejected. A withdrawn Tk notebook exercises lazy loading, selection and navigation without writing to the cases folder. When Tk has no display, the UI check skips and must be repeated on a desktop before claiming interaction coverage.
