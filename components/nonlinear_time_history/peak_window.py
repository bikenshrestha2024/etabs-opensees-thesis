"""Choose a short piece of an earthquake pair around its largest ground acceleration.

The eight registered pairs have a window of their own. Every start and end was tried on the modes of M0 to M6 with both
components acting together, and the seconds were spent where they add most to the largest demand of all eight pairs.

Any other pair starts about 2 s before the first of its two peaks and ends 3 s after the later one. The last 3 s matter:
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


def _row(dt_s, peak_s, peak_g, start_s, duration_s):
    return dict(dt_s=dt_s, peak_s=peak_s, peak_g=peak_g, start_s=start_s, duration_s=duration_s)


# Known by the time and size of both ground peaks (components A and B). A record that was scaled again gets the general rule.
STUDIED = {
    "Gorkha": _row(.005, (45.185, 46.615), (.29540, .36868), 43.07, 7.5),
    "Landers": _row(.005, (10.135, 10.195), (.32585, .35264), 8.44, 3.5),
    "Northridge": _row(.02, (4.08, 3.94), (.37937, .41844), 2.68, 6.5),
    "Kobe": _row(.01, (4.68, 3.72), (.26518, .28105), 1.58, 6.1),
    "Kocaeli": _row(.005, (3.71, 3.405), (.34635, .32502), 2.125, 3.5),
    "Chi-Chi": _row(.005, (35.18, 35.225), (.37654, .34578), 34.875, 5.5),
    "Hector Mine": _row(.01, (5.98, 8.05), (.34469, .33687), 5.43, 4.5),
    "Loma Prieta": _row(.005, (6.43, 4.705), (.29403, .33996), 3.815, 7.0),
}


def _studied(dt, peak_s, peak_g):
    """Name of the studied pair with these peaks in either order, or None."""
    for name, row in STUDIED.items():
        for order in ((0, 1), (1, 0)):
            if abs(row["dt_s"] - dt) < 1e-9 and all(abs(row["peak_s"][i] - at) < dt / 2 and math.isclose(row["peak_g"][i], size, rel_tol=1e-3)
                                                    for i, at, size in zip(order, peak_s, peak_g)):
                return name
    return None


def peak_window(records, *, before_s=BEFORE_S, search_s=SEARCH_S, after_s=AFTER_S, studied=True):
    """Return start, length and the two peak times (s) for a pair of ``(values, dt, unit)`` records.

    A pair of ``STUDIED`` gets its own window, unless ``studied`` is False. For any other pair the start is the instant with the smallest ground
    acceleration between 2.5 and 2 s before the first peak, so that the building is not jolted when the piece begins.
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
    peak_s = [round(p * dt, 9) for p in peaks]
    peak_g = [float(abs(v[p])) / (1.0 if str(r[2]) == "g" else _gravity()) for v, p, r in zip(series, peaks, records)]
    name = _studied(dt, peak_s, peak_g) if studied else None
    if name and STUDIED[name]["start_s"] + STUDIED[name]["duration_s"] <= last * dt + 1e-9:
        return dict(start_s=STUDIED[name]["start_s"], duration_s=STUDIED[name]["duration_s"], peak_s=peak_s, peak_g=peak_g, studied=name)
    latest = max(0, math.floor((min(peaks) * dt - before_s) / dt + 1e-9))
    earliest = max(0, latest - round(search_s / dt))
    size = sum(np.abs(values[earliest:latest + 1]) / np.abs(values).max() for values in series)
    first = 0 if latest == 0 else earliest + int(size.argmin())
    end = min(last, max(peaks) + round(after_s / dt))
    return dict(start_s=round(first * dt, 9), duration_s=round((end - first) * dt, 9),
                peak_s=peak_s, peak_g=peak_g, studied=None)


def _gravity():
    from components.nbc105.constants import GRAVITY_M_S2

    return GRAVITY_M_S2


def of_files(paths):
    """The window of two saved record files. [REF docs/source/components/nonlinear_time_history/peak_window.py.md]"""
    from components.inputs.records import _read_peer_text_record

    return peak_window([_read_peer_text_record(path)[:3] for path in paths])
