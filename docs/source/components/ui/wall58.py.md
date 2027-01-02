# wall58.py

[Source](../../../../components/ui/wall58.py) · [Section calculation](section58.py.md) · [Replay](../../docs/validation/20270102_FORM46/wall_replay58.py.md)

The Form 46 and 47 readers check the SHA256 of the fixed [envelopes](../../../validation/20270102_FORM46/Wall58.json.gz) before joining run IDs. The published whole-wall comparison must match the recorded historical or corrected expected value to the printed precision. A publication without a verified pair cannot acquire a value by position. A newly published run is read from the [shared table](../../../validation/20261231_FINAL_RUNS/QuickResults/Sizes/Sections.csv) (`published`), which has the 345 MPa and 379.5 MPa cases from the same `section58.wall_curve`. Its 310.5 MPa case and counts stay empty until the next replay. A row without the 345 MPa columns is left out. A test compares both sources for every run in the replay. See [one definition per check](../../../validation/20270102_UNIT_CHECK/README.md).

The values are independent maxima for three choices of plate stress. Each has its own critical pier, time and concurrent axial, moment and shear values. Positive wall N is compression. Shear is reported for a separate check. Do not add the isolated RC and plate capacities to this section comparison.
