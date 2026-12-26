# Coupling beam history reader tests

[Tests](../../../tests/test_chs457_history.py) · [Guide](../components/nbc105/chs457_history.py.md)

Run `python -m pytest -q tests/test_chs457_history.py` in the project environment. Fixtures cover the recorded beam 841 rotation, unit conversion, an angle beyond 0.07 rad, distinct demand and use maxima, nonfinite or invalid references, mixed archival records, plateaus shifted by yield slip, Pinching4 degradation parameters, archived member-state counts and isolation of the source study. No time history is launched.
