"""Find the sharpest acceleration reversals in an input record and compare them with solver failure times.

[REF docs/source/components/inputs/record_impulsiveness_audit.py.md (software rule; no external source)]
Read-only diagnostic: it never edits, filters or smooths a record. A reversal is the change in acceleration over a short window
(default 0.05 s). The report lists the largest per-step jumps and window swings, so a sudden drop seen in a response or input plot can be
tied to a time in the record, and Newton failures can be compared with the preceding impulsive events.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path


def read_at2(path):
    """(acceleration list in g, dt s) from a PEER AT2-style 'time acc' text file. Takes the second column of data lines.

    [REF docs/source/components/inputs/record_impulsiveness_audit.py.md]
    """
    acc, dt = [], None
    for line in Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines():
        parts = line.split()
        if dt is None and "time step" in line.lower():
            for tok in parts:
                try:
                    dt = float(tok.replace("s", ""))
                    break
                except ValueError:
                    continue
        if len(parts) == 2:
            try:
                float(parts[0])
                acc.append(float(parts[1]))
            except ValueError:
                continue
    if dt is None and len(acc) > 1:
        raise ValueError("no time step found in " + str(path))
    return acc, dt


def swing_report(acc_g, dt, window_s=0.05, top=5):
    """Largest single-step jumps and window swings (g) with their start times.

    [REF docs/source/components/inputs/record_impulsiveness_audit.py.md]
    """
    if not acc_g or dt <= 0 or not math.isfinite(dt):
        raise ValueError("record and dt must be valid")
    n = max(1, round(window_s / dt))
    steps = sorted(((abs(acc_g[i + 1] - acc_g[i]), (i + 1) * dt) for i in range(len(acc_g) - 1)), reverse=True)[:top]
    swings = sorted(((abs(acc_g[i + n] - acc_g[i]), i * dt) for i in range(len(acc_g) - n)), reverse=True)[:top]
    peak = max(abs(a) for a in acc_g)
    return {"dt_s": dt, "window_s": n * dt, "peak_g": peak,
            "largest_step_jumps_g": [(round(v, 4), round(t, 3)) for v, t in steps],
            "largest_window_swings_g": [(round(v, 4), round(t, 3)) for v, t in swings],
            "swing_over_peak": round(swings[0][0] / peak, 3) if peak else None}


def failures_after_impulses(report, failure_times_s, lag_max_s=0.5):
    """For each failure time, the nearest earlier window swing and the lag; a diagnostic pairing, not proof of cause.

    [REF docs/source/components/inputs/record_impulsiveness_audit.py.md]
    """
    out = []
    for tf in failure_times_s:
        prior = [(tw, v) for v, tw in report["largest_window_swings_g"] if tw <= tf and tf - tw <= lag_max_s]
        out.append({"failure_s": tf, "preceding_swing": max(prior, key=lambda p: p[1]) if prior else None})
    return out


def main(argv=None):
    """Run the command-line interface.

    [REF docs/source/components/inputs/record_impulsiveness_audit.py.md]
    """
    a = sys.argv[1:] if argv is None else argv
    if not a:
        raise SystemExit("Usage: python -m components.inputs.record_impulsiveness_audit RECORD.txt [failure_time_s ...]")
    acc, dt = read_at2(a[0])
    rep = swing_report(acc, dt)
    print(rep)
    if len(a) > 1:
        print(failures_after_impulses(rep, [float(x) for x in a[1:]]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
