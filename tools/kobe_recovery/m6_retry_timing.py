"""Measure Direct's wall time per source interval at observed accepted clocks."""

import argparse
import json
import math
from itertools import pairwise

from .m6_direct_queue import AXES, DEST, PROFILE, read
from .m6_response_watch import active_elapsed
from .m6_retry_audit import EPS, audit, check, commits, complete_lines


def measure(observations, rows, events, sleep, start, end):
    """Time an accepted span. Ratios include recording, retries and rebuilds."""
    check(0 < start < end <= 40.94, "Invalid clock range")
    endpoints = {}
    for t in (start, end):
        markers = {
            (r["elapsed_s"], r["failed"])
            for r in observations
            if abs(r["t"] - t) <= EPS
        }
        check(len(markers) == 1, f"Unavailable or inconsistent observations at {t} s")
        elapsed, failed = markers.pop()
        matched = [r for r in rows if abs(float(r["time_s"]) - t) <= EPS]
        check(
            len(matched) == 1 and int(matched[0]["failed_attempts"]) == failed,
            "Unmatched failure clock",
        )
        endpoints[t] = (
            active_elapsed({"accepted_s": t, "elapsed_dynamic_s": elapsed}, sleep),
            failed,
        )
    elapsed = endpoints[end][0] - endpoints[start][0]
    accepted = [
        int(r["iterations"])
        for r in rows
        if start + EPS < float(r["time_s"]) <= end + EPS
    ]
    rejected = [
        e["iterations"] for e in events if start - EPS <= e["start_s"] < end - EPS
    ]
    check(
        len(rejected) == endpoints[end][1] - endpoints[start][1],
        "Missing rejection evidence",
    )
    check(
        elapsed > 0 and accepted and min(accepted + rejected) > 0,
        "Invalid timing or iteration count",
    )
    total = sum(accepted) + sum(rejected)
    return {
        "start_s": start,
        "end_s": end,
        "active_elapsed_s": elapsed,
        "accepted_steps": len(accepted),
        "retries": len(rejected),
        "accepted_iterations": sum(accepted),
        "rejected_iterations": sum(rejected),
        "rejected_pct": 100 * sum(rejected) / total,
        "seconds_per_10ms": elapsed * 0.01 / (end - start),
        "seconds_per_iteration": elapsed / total,
    }


def study(axis, knots):
    folder = DEST / axis
    window = DEST / "Window_245_345"
    p = read(folder / "Progress.json")
    check(
        p["orientation"] == axis
        and all(p["step_trial"].get(k) == v for k, v in PROFILE.items())
        and "full_step_max_iterations" not in p["step_trial"],
        "Unexpected Direct policy",
    )
    report = audit(folder, axis)
    rows = commits(folder, p, PROFILE["tolerance"], report)
    check(
        not report["pending"]
        and not report.get("interval_warning")
        and p == read(folder / "Progress.json"),
        "Intervals or receipts changed during audit",
    )
    path = window / "Sleep_Intervals.json"
    sleep = [r[axis] for r in read(path)] if path.is_file() else []
    samples = [
        json.loads(line) for line in complete_lines(window / f"{axis}_clock.jsonl", {})
    ]
    return [
        measure(samples, rows, report["events"], sleep, a, b)
        for a, b in pairwise(knots)
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "times", nargs="+", type=float, help="Increasing accepted times in seconds"
    )
    args = parser.parse_args()
    if len(args.times) < 2 or not all(math.isfinite(t) for t in args.times):
        parser.error("Supply at least two finite times")
    print(
        json.dumps(
            {axis: study(axis, args.times) for axis in AXES}, allow_nan=False, indent=2
        )
    )


if __name__ == "__main__":
    main()
