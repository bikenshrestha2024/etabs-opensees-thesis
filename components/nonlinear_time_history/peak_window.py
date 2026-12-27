"""Choose the short pieces of an earthquake pair that show the largest demands of the building.

The eight registered pairs have pieces of their own, for each order of the two components. They come from the times at which the
beams, columns, walls, coupling beams, braces and dampers of M0 to M6 reach their largest demand. See ``STUDY`` and ``member_windows``.
They are the standard quick check of this project (user decision, 27 December 2026). No other seconds are used for one.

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


STUDY = "REPORTS/STUDIES/Peak_Times_8_Earthquakes"          # tables, figures and method of the pieces below


def _row(dt_s, peak_s, peak_g, XY, YX):
    return dict(dt_s=dt_s, peak_s=peak_s, peak_g=peak_g, XY=XY, YX=YX)


# Known by the time and size of both ground peaks (components A and B). A record that was scaled again gets the general rule.
# XY has A in X and B in Y. Every piece is (first second, length).
STUDIED = {
    "Gorkha": _row(.005, (45.185, 46.615), (.29540, .36868),
        XY=((41.785, 7.5),), YX=((42.38, 6.0),)),
    "Landers": _row(.005, (10.135, 10.195), (.32585, .35264),
        XY=((7.025, 5.0),), YX=((8.44, 5.5),)),
    "Northridge": _row(.02, (4.08, 3.94), (.37937, .41844),
        XY=((2.52, 6.0),), YX=((2.52, 6.5),)),
    "Kobe": _row(.01, (4.68, 3.72), (.26518, .28105),
        XY=((1.28, 7.5), (26.53, 12.5)), YX=((2.86, 7.0),)),
    "Kocaeli": _row(.005, (3.71, 3.405), (.34635, .32502),
        XY=((2.125, 7.5),), YX=((2.125, 5.5),)),
    "Chi-Chi": _row(.005, (35.18, 35.225), (.37654, .34578),
        XY=((34.875, 4.0),), YX=((34.875, 4.0),)),
    "Hector Mine": _row(.01, (5.98, 8.05), (.34469, .33687),
        XY=((5.43, 3.0), (11.18, 6.0)), YX=((5.43, 10.0), (27.87, 5.0))),
    "Loma Prieta": _row(.005, (6.43, 4.705), (.29403, .33996),
        XY=((4.355, 5.5),), YX=((4.355, 7.5),)),
}


# The next piece is always the one that adds most to the largest demands found so far, so a queue that is stopped early has the best part.
RUN_ORDER = (
    ("Loma Prieta", "XY", 1),
    ("Gorkha", "YX", 1),
    ("Gorkha", "XY", 1),
    ("Chi-Chi", "YX", 1),
    ("Kocaeli", "XY", 1),
    ("Loma Prieta", "YX", 1),
    ("Chi-Chi", "XY", 1),
    ("Landers", "XY", 1),
    ("Northridge", "YX", 1),
    ("Kocaeli", "YX", 1),
    ("Northridge", "XY", 1),
    ("Hector Mine", "YX", 1),
    ("Kobe", "YX", 1),
    ("Kobe", "XY", 1),
    ("Landers", "YX", 1),
    ("Hector Mine", "XY", 2),
    ("Hector Mine", "XY", 1),
    ("Kobe", "XY", 2),
    ("Hector Mine", "YX", 2),
)


def pieces(event, orientation):
    """((start, length), ...) of a studied pair in this order, or () for any other pair. [REF docs/source/components/nonlinear_time_history/peak_window.py.md]"""
    plain = lambda name: str(name).casefold().replace("-", " ")
    return next((row[orientation] for name, row in STUDIED.items() if plain(name) == plain(event)), ())


def rank(event, orientation, part=1):
    """Place in ``RUN_ORDER``, 1 first. A piece of any other pair comes last. [REF docs/source/components/nonlinear_time_history/peak_window.py.md]"""
    plain = lambda name: str(name).casefold().replace("-", " ")
    return next((n for n, (name, order, k) in enumerate(RUN_ORDER, 1) if (plain(name), order, k) == (plain(event), orientation, part)), len(RUN_ORDER) + 1)


def parts(event, orientation):
    """How many short trials show this pair in this order. [REF docs/source/components/nonlinear_time_history/peak_window.py.md]"""
    return max(1, len(pieces(event, orientation)))


def published_piece(event, orientation, part, records):
    """Require the actual A/B files and exact interval in the published research protocol.

    Called before direction reversal. A similar peak does not establish motion identity.
    [REF docs/source/components/nonlinear_time_history/peak_window.py.md]
    """
    import json
    from pathlib import Path
    from components.shared.file_hashing import sha256_file

    path = Path(__file__).resolve().parents[2] / STUDY / "Intervals.json"
    intervals = json.loads(path.read_bytes())["intervals"]
    key = (event, orientation, part)
    selected = [r for r in intervals if (r["event"], r["order"], r["part"]) == key]
    if len(selected) != 1 or key not in RUN_ORDER:
        raise ValueError(f"No unique published interval for {key}")
    row = selected[0]
    if ([r["component"] for r in records] != ["A", "B"]
            or any(r["event"] != event or r["source_sha256"] != row["record_sha256"][r["component"]]
                   or sha256_file(Path(r["source"])) != r["source_sha256"] for r in records)):
        raise ValueError(f"Changed or reversed motion inputs for {event}. Review the interval study.")
    chosen = of_files([r["source"] for r in records], orientation=orientation, part=part)
    if (chosen.get("studied") != event or rank(*key) != row["rank"]
            or (chosen["start_s"], chosen["duration_s"]) != (row["start_s"], row["duration_s"])
            or not math.isclose(row["end_s"], row["start_s"] + row["duration_s"], abs_tol=1e-9)):
        raise ValueError(f"Quick interval disagrees with the published study for {key}")
    return chosen


def _studied(dt, peak_s, peak_g):
    """Name of the studied pair with these peaks in either order, or None."""
    for name, row in STUDIED.items():
        for order in ((0, 1), (1, 0)):
            if abs(row["dt_s"] - dt) < 1e-9 and all(abs(row["peak_s"][i] - at) < dt / 2 and math.isclose(row["peak_g"][i], size, rel_tol=1e-3)
                                                    for i, at, size in zip(order, peak_s, peak_g)):
                return name
    return None


def peak_window(records, *, orientation="XY", part=1, before_s=BEFORE_S, search_s=SEARCH_S, after_s=AFTER_S, studied=True):
    """Return start, length and the two peak times (s) for a pair of ``(values, dt, unit)`` records.

    A pair of ``STUDIED`` gets its own pieces for each order, unless ``studied`` is False. For any other pair the start is the instant with the smallest ground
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
    own = STUDIED[name][orientation] if name else ()
    if part > max(1, len(own)):
        raise ValueError("This pair has no such piece.")
    if own and sum(own[part - 1]) <= last * dt + 1e-9:
        return dict(start_s=own[part - 1][0], duration_s=own[part - 1][1], peak_s=peak_s, peak_g=peak_g, studied=name)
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


def of_files(paths, *, orientation="XY", part=1):
    """The window of two saved record files. [REF docs/source/components/nonlinear_time_history/peak_window.py.md]"""
    from components.inputs.records import _read_peer_text_record

    return peak_window([_read_peer_text_record(path)[:3] for path in paths], orientation=orientation, part=part)
