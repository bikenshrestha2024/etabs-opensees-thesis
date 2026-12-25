"""Choose a short piece of an earthquake pair around its largest ground acceleration.

A short trial starts about 2 s before the first of the two peaks and ends 3 s after the later one. The last 3 s matter:
the building needs about 2 to 2.6 s for one swing, so its forces and drifts grow after the ground peak.

Such a run is a sizing trial. It starts from rest in the middle of the record and leaves out the rest of the shaking, so
it is not the full-record nonlinear analysis of the code.
[REF NBC105-2025 §9.3, printed pp. 45–48]
[REF docs/source/components/nonlinear_time_history/peak_window.py.md]
"""
from __future__ import annotations

import math

import numpy as np

BEFORE_S, SEARCH_S, AFTER_S = 2.0, 0.5, 3.0


def peak_window(records, *, before_s=BEFORE_S, search_s=SEARCH_S, after_s=AFTER_S):
    """Return start, length and the two peak times (s) for a pair of ``(values, dt, unit)`` records.

    The start is the instant with the smallest ground acceleration between 2.5 and 2 s before the first peak, so that
    the building is not jolted when the piece begins.
    [REF docs/source/components/nonlinear_time_history/peak_window.py.md]
    """
    series = [np.asarray(values, float) for values, *_ in records]
    steps = [float(record[1]) for record in records]
    if len(series) != 2 or abs(steps[0] - steps[1]) > 1e-10:
        raise ValueError("The peak window needs two records with the same time step.")
    if not all(np.isfinite(values).all() and np.abs(values).max() > 0 for values in series):
        raise ValueError("The peak window needs finite records that are not zero.")
    dt, last = steps[0], min(map(len, series)) - 1      # one component may hold a sample more at its end
    peaks = [int(np.abs(values).argmax()) for values in series]
    latest = max(0, math.floor((min(peaks) * dt - before_s) / dt + 1e-9))
    earliest = max(0, latest - round(search_s / dt))
    size = sum(np.abs(values[earliest:latest + 1]) / np.abs(values).max() for values in series)
    first = 0 if latest == 0 else earliest + int(size.argmin())
    end = min(last, max(peaks) + round(after_s / dt))
    return dict(start_s=round(first * dt, 9), duration_s=round((end - first) * dt, 9),
                peak_s=[round(p * dt, 9) for p in peaks],
                peak_g=[float(abs(v[p])) / (1.0 if str(r[2]) == "g" else _gravity()) for v, p, r in zip(series, peaks, records)])


def _gravity():
    from components.nbc105.constants import GRAVITY_M_S2

    return GRAVITY_M_S2


def of_files(paths):
    """The window of two saved record files. [REF docs/source/components/nonlinear_time_history/peak_window.py.md]"""
    from components.inputs.records import _read_peer_text_record

    return peak_window([_read_peer_text_record(path)[:3] for path in paths])
