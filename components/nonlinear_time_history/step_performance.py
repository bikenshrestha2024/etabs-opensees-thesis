"""Time and iterations of every accepted step of a nonlinear run.

[REF docs/source/components/nonlinear_time_history/step_performance.py.md]

The table shows in which part of the record a run spends its time and whether many iterations or slow
iterations are the reason. It reads the solver after each accepted step and changes nothing in the analysis.
"""
from __future__ import annotations

import csv
from pathlib import Path
import time

NAME = "Step_Performance.csv"
COLUMNS = ("time_s", "dt_s", "iterations", "last_correction", "solver_s", "recording_s")
WINDOW_S = 5.0


class StepLog:
    """Write one row for each accepted step. ``solver_s`` includes the rejected attempts before that step.

    [REF OpenSees documentation: testIter and testNorm commands]
    """

    def __init__(self, ops, folder, clock=time.perf_counter):
        self.ops, self.clock = ops, clock
        self.stream = (Path(folder) / NAME).open("w", newline="", encoding="utf-8")
        self.writer = csv.writer(self.stream)
        self.writer.writerow(COLUMNS)
        self.count, self.time, self.last = 0, ops.getTime(), clock()

    def wrap(self, record):
        """Return ``record`` with the timing of the step around it.

        [REF docs/source/components/nonlinear_time_history/step_performance.py.md]
        """
        def accept():
            solved, now = self.clock(), self.ops.getTime()
            iterations = int(self.ops.testIter())
            norms = self.ops.testNorm()
            record()
            recorded = self.clock()
            last = norms[min(iterations, len(norms)) - 1] if iterations > 0 and len(norms) else float("nan")
            self.writer.writerow([f"{now:.6g}", f"{now - self.time:.6g}", iterations, f"{last:.3g}",
                                  f"{solved - self.last:.4f}", f"{recorded - solved:.4f}"])
            self.count += 1
            self.time, self.last = now, recorded
            if self.count % 20 == 0:
                self.stream.flush()
        return accept

    def close(self):
        """Close the table. [REF docs/source/components/nonlinear_time_history/step_performance.py.md]"""
        self.stream.close()


def read(folder):
    """Rows of a finished, stopped or running run. An older run without the table gives an empty list.

    [REF docs/source/components/nonlinear_time_history/step_performance.py.md]
    """
    path = Path(folder) / NAME
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as stream:
        lines = list(csv.reader(stream))[1:]
    out = []
    for line in lines:
        try:
            out.append(dict(zip(COLUMNS, (float(v) for v in line), strict=True)))
        except ValueError:      # the last row of a running run may be incomplete
            continue
    return out


def summary(folder, window_s=WINDOW_S):
    """Steps, iterations and time in each part of the record.

    [REF docs/source/components/nonlinear_time_history/step_performance.py.md]
    """
    parts = {}
    for row in read(folder):
        parts.setdefault(int((row["time_s"] - 1e-9) // window_s), []).append(row)
    spent = {k: sum(r["solver_s"] + r["recording_s"] for r in rows) for k, rows in parts.items()}
    total = sum(spent.values()) or 1.0
    return [dict(from_s=k * window_s, to_s=rows[-1]["time_s"], steps=len(rows),
                 mean_iterations=round(sum(r["iterations"] for r in rows) / len(rows), 2),
                 most_iterations=int(max(r["iterations"] for r in rows)),
                 smallest_dt_s=min(r["dt_s"] for r in rows),
                 solver_s_per_step=round(sum(r["solver_s"] for r in rows) / len(rows), 3),
                 recording_s_per_step=round(sum(r["recording_s"] for r in rows) / len(rows), 3),
                 hours=round(spent[k] / 3600, 3), share_of_time_percent=round(100 * spent[k] / total, 1))
            for k, rows in sorted(parts.items())]


def pace(folder, target_s=None, last=100):
    """Iterations and seconds per step over the last steps, and the hours left at that pace.

    [REF docs/source/components/nonlinear_time_history/step_performance.py.md]
    """
    rows = read(folder)[-last:]
    if not rows:
        return {}
    spent = sum(r["solver_s"] + r["recording_s"] for r in rows)
    out = dict(iterations=sum(r["iterations"] for r in rows) / len(rows), seconds=spent / len(rows))
    if target_s:
        out["hours_left"] = max(0.0, target_s - rows[-1]["time_s"]) * spent / sum(r["dt_s"] for r in rows) / 3600
    return out


def sentence(folder):
    """One line for the run table. [REF docs/source/components/nonlinear_time_history/step_performance.py.md]"""
    rows = read(folder)
    if not rows:
        return ""
    mean = lambda key: sum(r[key] for r in rows) / len(rows)
    return (f"{mean('iterations'):.1f} iterations per step on average, {max(r['iterations'] for r in rows):.0f} at most. "
            f"{mean('solver_s'):.1f} s solving and {mean('recording_s'):.1f} s recording per step.")
