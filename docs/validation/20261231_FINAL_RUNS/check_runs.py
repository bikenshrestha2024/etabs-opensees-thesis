"""Members of the finished short runs with the final sizes against the strength they really have. No earthquake run starts here.

    python -B docs/validation/20261231_FINAL_RUNS/check_runs.py <outputs folder>

Every finished run is read once and its values are kept in ``QuickResults/Sizes/Checks.csv``. ``Results.csv`` beside it has one row for each check with the
largest value of every earthquake and direction. ``size_report.py`` adds the response of the runs and the sizes. A value of 1 is the limit. Concrete counts with its hoops, steel with its real yield
strength, and a member that may yield is judged by strain or rotation. The checks are those of the first seven runs (``review_runs.MEASURES``).
[REF docs/validation/20261231_NONLINEAR_STRENGTH/README.md; docs/validation/20261230_CONFINED_STRENGTH/README.md]
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE.parent / "20261231_NONLINEAR_STRENGTH"), str(HERE.parent / "20261230_CONFINED_STRENGTH")]
FOLDER = HERE / "QuickResults/Sizes"
PLACES = "OutriggerBeams/T3/Critical", "OutriggerBeams/T3/Nonlinear_M0_M6"       # the first seven runs, and the queue
FIELDS = "run", "layout", "event", "direction", "part", "member", "compared", "check", "use", "storey", "place"


def saved(path):
    """The rows of the runs that were read before."""
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as source:
        return [dict(r, use=float(r["use"])) for r in csv.DictReader(source)]


def largest(rows, measures, columns):
    """The largest use of every measure in one run. ``columns`` is the row of the confined column check."""
    out = []
    for member, title, check, *_ in measures:
        if check in columns:
            best = dict(use=float(columns[check]), storey=columns[check + "_storey"], member=columns[check + "_column"])
        else:
            best = max((r for r in rows if r["check"] == check), key=lambda r: r["use"], default=None)
        if best:
            out.append(dict(member=member, compared=title, check=check, use=round(best["use"], 5), storey=best["storey"], place=best["member"]))
    return out


def results(rows):
    """One row for each check: the largest use in every earthquake and direction, and where the largest of all is."""
    sets = list(dict.fromkeys(f"{r['event']} {r['direction']}" for r in rows))
    out = []
    for check in dict.fromkeys(r["check"] for r in rows):
        mine = [r for r in rows if r["check"] == check]
        top = max(mine, key=lambda r: r["use"])
        out.append(dict(member=top["member"], compared=top["compared"], **{s: max((r["use"] for r in mine if f"{r['event']} {r['direction']}" == s), default="") for s in sets},
                        largest=top["use"], run=f"{top['layout']} {top['event']} {top['direction']}", storey=top["storey"], place=top["place"], over=sum(r["use"] > 1 for r in mine)))
    return out


def page(rows):
    """The table for the reader."""
    table, runs = results(rows), len({r["run"] for r in rows})
    over = [r for r in table if r["over"]]
    lines = [f"## Members in the {runs} finished runs", "",
             "**Every member is inside its limit.**" if not over else "**Over the limit:** " + "; ".join(f"{r['member'].lower()}, {r['compared'][0].lower()}{r['compared'][1:]}, {r['largest']:.2f} in {r['run']}" for r in over) + ".", "",
             "1 is the limit. Short intervals in one direction, no full records of NBC 105:2025 main code §9.3, pp. 45–48. Written by `check_runs.py`.", "",
             "| Member | Compared with | Highest | Run | Storey |", "| --- | --- | --- | --- | --- |"]
    lines += [f"| {r['member']} | {r['compared']} | **{r['largest']:.2f}** | {r['run']} | {r['storey']} |" for r in table]
    return "\n".join(lines) + "\n"


def write(path, rows, fields):
    with path.open("w", encoding="utf-8", newline="") as target:
        table = csv.DictWriter(target, fields, lineterminator="\n")
        table.writeheader()
        table.writerows(rows)


def read(job):
    """Checks of one run without the columns."""
    import review_runs

    return review_runs.read(job)["rows"]


def update(outputs, folder=FOLDER):
    """Read the runs that are new and write both tables into ``folder``. The published rows are the start of a new folder. Gives all rows."""
    import confined_columns as cc
    import review_runs

    outputs = Path(outputs).resolve()
    kept = max(saved(folder / "Checks.csv"), saved(FOLDER / "Checks.csv"), key=len)
    known = {r["run"] for r in kept}
    new = [r for place in PLACES for r in cc.final_runs(outputs, place) if r["job"] not in known]
    if new:
        held = cc.cages(outputs, new[0])
        with ProcessPoolExecutor(4) as pool:
            slanted = cc.surfaces(held, pool)
            bent = list(pool.map(cc._bend, [(k, g, c, n, s) for k, (s, _) in held.items() for g in cc.GRADES for c in (False, True) for n in cc.axial_forces(s)]))
        curves = {}
        for row in bent:
            axial, moment = curves.setdefault((row["cage"], row["fck_MPa"], row["core"]), ([], []))
            axial.append(row["axial_kN"]), moment.append(row["moment_kNm"])
        limits = {k: cc.axial_limit(s, 45.) for k, (s, _) in held.items()}
        with ProcessPoolExecutor(2) as pool:
            ends = list(pool.map(cc.compare, [(outputs, r, curves, limits, slanted) for r in new]))
            checks = list(pool.map(read, [outputs / r["place"] / "Runs" / r["job"] / "Finished.json" for r in new]))
        for r, columns, rows in zip(new, ends, checks, strict=True):
            part = r["job"].rsplit("_", 1)[1]
            kept += [dict(run=r["job"], layout=r["layout"], event=r["event"], direction=r["axis"], part=part, **row) for row in largest(rows, review_runs.MEASURES, cc.run_row(r["job"], columns))]
    if kept:
        folder.mkdir(parents=True, exist_ok=True)
        write(folder / "Checks.csv", kept, FIELDS)
        table = results(kept)
        write(folder / "Results.csv", table, list(table[0]))
    return kept


if __name__ == "__main__":
    print(page(update(sys.argv[1])))
