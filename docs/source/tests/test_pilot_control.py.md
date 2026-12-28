# Pilot Control

Run [the targeted tests](../../../tests/test_pilot_control.py) with `python -m pytest -q tests/test_pilot_control.py`. Verify that only the selected live worker can pause and resume. Exercise lock exclusion, stale requests, normal exits and failure states. Pausing keeps the OpenSees domain in memory. Power loss requires a new attempt.
