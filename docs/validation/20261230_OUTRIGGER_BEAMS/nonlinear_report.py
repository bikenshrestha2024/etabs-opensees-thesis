"""Excel, Word, figures and member checks of a finished nonlinear run whose bars came as a verified bar pack.

The usual report reads the pack through ``bar_pack``. This script also keeps the linear results of the trial building beside its runs, which the report needs for
the table of moment strengths, and lists the highest use of every check.
[REF docs/source/components/nonlinear_time_history/bar_pack.py.md; docs/source/components/nonlinear_time_history/record_demands.py.md]

    python nonlinear_report.py keep <results of check_trials> <trial folder>
    python nonlinear_report.py report <run folder> <report folder>
    python nonlinear_report.py publish <run folder> <new page folder> <page folder of an earlier run> <archive label>

``publish`` uploads the ZIP file, the Excel workbook and the Word report to the release and writes the page with the comparison. It pushes nothing to main.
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


def compare(now, before):
    """Highest use of every deciding check in two runs, from the rows of their ``Checks.csv``. Highest use of the new run first."""
    old = {r["check"]: r for r in before if r["counts"] == "decides"}
    where = lambda r: f"Storey {r['storey']}, {r['member']}" if r else ""
    rows = []
    for r in [r for r in now if r["counts"] == "decides"] + [None] * len(old):
        r, was = (r, old.pop(r["check"], None)) if r else (None, old.pop(next(iter(old))) if old else None)
        if r or was:
            use, use_before = (float(x["use"]) if x else None for x in (r, was))
            rows.append(dict(check=(r or was)["check"], member_kind=(r or was)["member_kind"], title=(r or was)["title"], use=use, use_before=use_before,
                             change=round(use - use_before, 6) if r and was else None, where=where(r), where_before=where(was),
                             same_rule=not (r and was) or all(r.get(k) == was.get(k) for k in ("title", "basis"))))
    return sorted(rows, key=lambda r: -1. if r["use"] is None else r["use"], reverse=True)


def comparison_text(rows):
    show = lambda use, bold="": "not checked" if use is None else f"{bold}{use:.2f}{bold}"
    other = "; ".join(f"{r['member_kind'].lower()}, {r['title'].lower()}" for r in rows if not r["same_rule"])
    note = ["", f"The wording of these rules changed between the two runs: {other}."] if other else []
    return "\n".join(["| Member | Check | Use now | Use before | Where now | Where before |", "| --- | --- | --- | --- | --- | --- |",
                      *(f"| {r['member_kind']} | {r['title']} | {show(r['use'], '**')} | {show(r['use_before'])} | {r['where']} | {r['where_before']} |" for r in rows), *note])


def publish(folder, page, before, label):
    """Archive, Excel and Word of one run in the release, and its page with the comparison."""
    import tempfile

    import nonlinear_publish
    from components.nonlinear_time_history import record_demands, result_book, run_page

    folder, page = Path(folder), Path(page)
    kept, ra = folder.parents[2] / "Uploaded", nonlinear_publish.archive(folder.parents[2])
    run = result_book.load_run(folder)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        info = ra.publish(folder, label, "window", json.loads((folder / "Inputs.json").read_bytes())["plan"]["orientation"], kept)
        reports = ra.office(run, Path(tmp), label, kept)
        rows = record_demands.member_rows(run, design_rows(json.loads((folder / "Reinforcement_Design.json").read_bytes()), linear_results(folder)))
        run_page.write(run, rows, page, archive={k: info[k] for k in ("url", "sha256", "bytes")}, reports=reports)
    checks = [list(csv.DictReader((p / "Checks.csv").open(encoding="utf-8-sig", newline=""))) for p in (page, Path(before))]
    rows = compare(*checks)
    with (page / "Comparison.csv").open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    return page


if __name__ == "__main__":
    action, first, second, *more = sys.argv[1:]
    print(publish(first, second, *more) if action == "publish" else keep_linear(json.loads(Path(first).read_bytes()), second) if action == "keep" else report(first, second))
