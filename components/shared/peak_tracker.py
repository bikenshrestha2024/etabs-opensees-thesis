"""Signed peaks, their times and the simultaneous actions of many response channels.

[REF docs/source/components/shared/peak_tracker.py.md]

A design check of a column, wall pier or coupling beam needs the N, V and M that act together, not three independent
envelopes. ``PeakTracker`` follows tables of channels (rows x channels) through a time history and keeps, for the maximum
and the minimum of every channel, the time and all the other channels of the same row at that time. Nothing else is
stored, so the cost does not grow with the length of the record. Blocks of one step (a running analysis) and of many steps
(a modal time history) go through the same code.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

import numpy as np

SENSES = ("MAX", "MIN")


class PeakTracker:
    """Running signed extremes of named tables, each of shape (rows, channels).

    [REF docs/source/components/shared/peak_tracker.py.md]
    """

    def __init__(self, shapes):
        self.tables = {}
        for name, (rows, channels) in shapes.items():
            self.tables[name] = dict(
                value=np.stack([np.full((rows, channels), -np.inf), np.full((rows, channels), np.inf)]),
                time=np.zeros((2, rows, channels)), together=np.zeros((2, rows, channels, channels)))
        self.steps = 0

    def update(self, times, blocks):
        """Take ``{table: (steps, rows, channels)}`` at the accepted ``times``; earlier times win ties.

        [REF docs/source/components/shared/peak_tracker.py.md]
        """
        times = np.asarray(times, float)
        for name, block in blocks.items():
            table = self.tables[name]
            if block.shape != (len(times), *table["value"].shape[1:]):
                raise ValueError(f"Block {name} has shape {block.shape}")
            for sense, sign, extreme in ((0, 1.0, block.max(axis=0)), (1, -1.0, block.min(axis=0))):
                if not np.isfinite(extreme).all():
                    raise ValueError(f"Nonfinite response in {name}")
                rows, channels = np.nonzero(sign * extreme > sign * table["value"][sense])
                if not len(rows):
                    continue
                where = (sign * block[:, rows, channels]).argmax(axis=0)
                table["value"][sense, rows, channels] = extreme[rows, channels]
                table["time"][sense, rows, channels] = times[where]
                table["together"][sense, rows, channels] = block[where, rows]
        self.steps += len(times)

    def absolute(self, name):
        """Largest absolute value of every channel, (rows, channels).

        [REF docs/source/components/shared/peak_tracker.py.md]
        """
        return np.abs(self.tables[name]["value"]).max(axis=0)

    def state(self):
        """Arrays for ``numpy.savez``: value, time and simultaneous actions, first axis MAX then MIN.

        [REF docs/source/components/shared/peak_tracker.py.md]
        """
        return {f"{name}__{key}": array for name, table in self.tables.items() for key, array in table.items()}


def _number(value):
    return f"{value:.7g}" if math.isfinite(value) else ""


def _text(value):
    return _number(value) if isinstance(value, (float, np.floating)) else "" if value is None else value


def write_signed_peaks(path, keys, channels, table, *, head, baseline=None):
    """One row per table row: every channel's maximum and minimum with their times.

    Args:
        keys: identity columns, one dict per row.
        table: an entry of ``PeakTracker.tables``.
        head: columns repeated on every row (method, case and so on).
        baseline: optional (rows, channels) constant state, for example gravity. It is written as its own column and
            **added** to the extremes, which are then totals.

    [REF docs/source/components/shared/peak_tracker.py.md]
    """
    path = Path(path)
    constant = np.zeros(table["value"].shape[1:]) if baseline is None else np.asarray(baseline, float)
    names = [f"{c}{suffix}" for c in channels
             for suffix in (*(() if baseline is None else ("_gravity",)), "_max", "_max_time_s", "_min", "_min_time_s")]
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow([*head, *(keys[0] if keys else ()), *names])
        for r, key in enumerate(keys):
            cells = []
            for c in range(len(channels)):
                g = constant[r, c]
                cells += [*(() if baseline is None else (g,)), g + table["value"][0, r, c], table["time"][0, r, c],
                          g + table["value"][1, r, c], table["time"][1, r, c]]
            writer.writerow([*head.values(), *map(_text, key.values()), *map(_number, cells)])
    return path


def write_simultaneous_actions(path, keys, channels, table, *, head, governing=None, baseline=None):
    """One row per table row, governing channel and sense: all channels at the time of that extreme.

    Args:
        governing: channels whose extremes are written (all when None).
        baseline: as in ``write_signed_peaks``.

    [REF docs/source/components/shared/peak_tracker.py.md]
    """
    path = Path(path)
    constant = np.zeros(table["value"].shape[1:]) if baseline is None else np.asarray(baseline, float)
    picked = [k for k, name in enumerate(channels) if governing is None or name in governing]
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow([*head, *(keys[0] if keys else ()), "governing", "sense", "time_s", *channels])
        for r, key in enumerate(keys):
            identity = [*head.values(), *map(_text, key.values())]
            for k in picked:
                for s, sense in enumerate(SENSES):
                    writer.writerow([*identity, channels[k], sense, _number(table["time"][s, r, k]),
                                     *map(_number, constant[r] + table["together"][s, r, k])])
    return path
