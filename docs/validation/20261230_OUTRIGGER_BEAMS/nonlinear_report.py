"""Excel, Word, figures and member checks of a finished nonlinear run whose bars came as a verified bar pack.

The usual report reads the pack through ``bar_pack``. This script also keeps the linear results of the trial building beside its runs, which the report needs for
the table of moment strengths, and lists the highest use of every check.
[REF docs/source/components/nonlinear_time_history/bar_pack.py.md; docs/source/components/nonlinear_time_history/record_demands.py.md]

    python nonlinear_report.py keep <results of check_trials> <trial folder>
    python nonlinear_report.py report <run folder> <report folder>
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from components.nonlinear_time_history.bar_pack import design_rows, keep_linear, linear_results


def highest(rows):
    """The member with the highest use of every check, highest first."""
    best = {}
    for r in rows:
        if r["use"] > best.get(r["check"], dict(use=-1.))["use"]:
            best[r["check"]] = r
    return sorted(best.values(), key=lambda r: -r["use"])


def report(folder, target):
    from components.nonlinear_time_history import record_demands, result_book, run_report

    folder = Path(folder)
    run = result_book.load_run(folder)
    made = run_report.build(folder, Path(target), run=run)
    rows = record_demands.member_rows(run, design_rows(json.loads((folder / "Reinforcement_Design.json").read_bytes()), linear_results(folder)))
    with (made / "Member_Checks.csv").open("w", encoding="utf-8", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(("check", "decides", "storey", "member", "demand", "limit", "unit", "use", "basis"))
        for r in highest(rows):
            c = record_demands.CHECKS[r["check"]]
            out.writerow((f"{c[0]}: {c[1]}", "no" if len(c) > 4 and c[4] else "yes", r["storey"], r["member"], f"{r['demand']:.6g}", f"{r['limit']:.6g}", c[2], f"{r['use']:.3f}", c[3]))
    return made


if __name__ == "__main__":
    action, first, second = sys.argv[1:4]
    print(keep_linear(json.loads(Path(first).read_bytes()), second) if action == "keep" else report(first, second))
