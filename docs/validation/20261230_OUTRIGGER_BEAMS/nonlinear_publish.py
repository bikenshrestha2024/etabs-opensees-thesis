"""Every finished run of nonlinear_queue goes to GitHub by itself: one ZIP with all recorders, Excel, Word, a page with figures and tables, and one commit on main.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_publish.py <outputs folder>                 the finished runs that are not published yet
    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_publish.py <outputs folder> --watch         the same every two minutes, until all runs are on GitHub
    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_publish.py <outputs folder> --dry <folder>  writes the pages into a local folder, nothing leaves the PC

``--final`` takes the runs with the final sizes (Trial 3) instead of Trial 1.
Packing, the search for private text, the upload with its control download and the push are those of results_archive.py of the present building.
No earthquake record, model or script is uploaded. Trial 3 refreshes both Office summaries after each published interval.
[REF docs/validation/20261227_DEPTH650_4000/Build/results_archive.py; docs/source/components/nonlinear_time_history/run_page.py.md; README.md beside this file]
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time

HERE, ROOT = Path(__file__).resolve().parent, Path(__file__).resolve().parents[3]
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "docs/validation/20261227_DEPTH650_4000/Build")]
import nonlinear_queue
import nonlinear_run
import nonlinear_setup

RESULTS = "docs/validation/20261230_OUTRIGGER_BEAMS/QuickResults"
REPORTS = "STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TRIAL1_M0_M6"
BUILDING = "Trial 1"
MARK = "trial1"         # first word of the ZIP files
QUIET_S = 180           # the queue compresses a finished run first
NOTES = ("All layouts have the same sizes and the same bars. The walls have 55 mm plates in storeys 1 to 5 and 36 mm plates above.",
         "Gravity, ESM and MRSM of this building are in the report TRIAL1_M0_M6. Short intervals are sizing trials and no full record of NBC 105:2025 main code §9.3, pp. 45-48.")


def use_final():
    """The final sizes (Trial 3) instead of Trial 1, with their own pages and reports."""
    global RESULTS, REPORTS, BUILDING, MARK, NOTES
    nonlinear_setup.use_final()
    RESULTS, MARK, BUILDING = "docs/validation/20261231_FINAL_RUNS/QuickResults", "final", "Trial 3 (final sizes)"
    REPORTS = "STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_RUNS"
    NOTES = ("All layouts have the same final sizes. The walls have 55 mm plates in storeys 1 to 5 and 36 mm plates above. The storey 13 beams above the braces have hoops with six legs.",
             "Gravity, ESM and MRSM of these sizes are in the report FINAL_SIZES. Short intervals are sizing trials and no full record of NBC 105:2025 main code §9.3, pp. 45-48.",
             "Seven XY runs finished on 31 December 2026 with four hoop legs. They are in the report NONLINEAR_STRENGTH and are not repeated here.")


def label(row):
    return f"{MARK}_{row['layout']}_{row['event'].replace(' ', '-')}_{row['orientation']}_{row['part']}"


def page_name(number, row):
    return f"{number:03}_{row['layout']}_{row['event'].replace(' ', '_')}_{row['orientation']}" + (f"_{row['part']}" if row["part"] > 1 else "")


def pending(root, rows, now):
    """Number and row of every finished run that is not on GitHub yet, in the order of the queue."""
    out = []
    for number, row in enumerate(rows, 1):
        done = root / "Runs" / nonlinear_queue.run_name(row) / "Finished.json"
        if done.is_file() and now - done.stat().st_mtime > QUIET_S and not (root / "Published" / f"{label(row)}.json").is_file():
            out.append((number, row))
    return out


def set_plan(jobs):
    """The runs of all sets with their seconds, as set_report reads them."""
    seconds = {(j["layout"], j["plan"]["event"], j["id"].split("_")[-3], j["plan"]["peak_part"]): j["plan"] for j in jobs if j["study"] == "L5R40"}
    return [dict(layout=r["layout"], event=r["event"], orientation=r["orientation"], part=r["part"], start_s=p["start_s"], end_s=p["start_s"] + p["duration_s"])
            for r in nonlinear_queue.rows_of(jobs) for p in (seconds[r["layout"], r["event"], r["orientation"], r["part"]],)]


def archive(root):
    """results_archive with its own small clone, so the publisher of the present building is not disturbed."""
    import results_archive as ra

    ra.SITE, ra.RESULTS, ra.SUMMARIES, ra.SET_FILES = root / "Site", RESULTS, RESULTS + "/Published", f"REPORTS/{REPORTS}/EARTHQUAKE_SETS"
    ra.SPARSE = ("/.gitattributes", f"/{RESULTS}/", "/REPORTS/INDEX.csv", f"/{ra.SET_FILES}/")
    return ra


def member_rows(folder, run):
    from components.nonlinear_time_history import bar_pack, record_demands

    return record_demands.member_rows(run, bar_pack.design_rows(json.loads((folder / "Reinforcement_Design.json").read_bytes()), bar_pack.linear_results(folder)))


def bar_note(root, rows, event):
    """Which finished runs of an earthquake have the earlier and which the new beam bars. The sizes are the same in both."""
    from components.nonlinear_time_history import bar_pack

    ways = {}
    for row in rows:
        top = root / "Runs" / nonlinear_queue.run_name(row)
        if row["event"] == event and (top / "Finished.json").is_file():
            kind = bar_pack.bar_set(top / json.loads((top / "Finished.json").read_bytes())["run"])
            ways.setdefault(row["orientation"], {}).setdefault(kind, []).append(row["layout"] + (f" part {row['part']}" if row["part"] > 1 else ""))
    kinds = {k for way in ways.values() for k in way}
    if not kinds:
        return ""
    text = dict(first="the earlier beam bars", second="the new continuous beam bars with a stirrup leg for every bar",
                third="the same bars with a second wall bar beside each of the first seven at both ends of every X wall pier")
    if len(kinds) == 1:
        return f"All finished runs have {text[kinds.pop()]}. The sizes are the same in every run."
    return "Beam bars. " + "; ".join(f"{way}: " + ", ".join(f"{', '.join(found[k])} with {text[k]}" for k in bar_pack.NAMES if k in found) for way, found in ways.items()) + ". The sizes are the same."


def write_pages(site, results, plan, row, name, run, rows, info, reports):
    """The page of the run, the list of all runs and the page of its earthquake below ``site``."""
    from components.nonlinear_time_history import run_page, set_report

    page = results / "Runs" / name
    if page.is_dir():
        shutil.rmtree(page)
    run_page.write(run, rows, page, archive=info and {k: info[k] for k in ("url", "sha256", "bytes")}, reports=reports)
    judged = None
    if MARK == "final":                         # pages, sets, results and form name the same checks and the same highest value
        from components.ui import size_results

        judged = size_results.read(run["folder"].parents[2] / "Results")
        run_page.agree(results / "Runs", judged["Checks"])
    run_page.write_list(results / "Runs", results / "Runs.csv", total=len(plan), building=BUILDING)
    found = set_report.load(results / "Runs", plan, row["event"], results=judged)
    whole = results / "Sets" / row["event"].replace(" ", "_")
    if whole.is_dir():
        shutil.rmtree(whole)
    note = bar_note(run["folder"].parents[2], plan, row["event"])
    set_report.write_page(found, whole, runs="../../Runs", note=note)
    if MARK == "final" or row["orientation"] in found["complete"]:
        export_event(site, found, whole, note)


def export_event(site, found, whole, note):
    """Write both indexed files from the same event snapshot as the published page."""
    from components.nonlinear_time_history import set_report
    from components.validation import report_folder

    if found["finished"] and (site / "REPORTS/INDEX.csv").is_file():
        reports_root = site / "REPORTS"
        for path, kind in zip(set_report.write_office(found, reports_root / REPORTS / "EARTHQUAKE_SETS", whole, notes=(*NOTES, *filter(None, (note,)))), ("Excel workbook", "Word report")):
            report_folder.add_file(reports_root, path.relative_to(reports_root).as_posix(), layout="M0–M6", stage=f"{BUILDING}, short nonlinear runs",
                                   report=f"{kind} · {found['event']}, all layouts, {found['finished']} of {found['total']} runs", basis="Research review")


def keep_local(ra):
    """The program folder that started the publisher gets the new pages and reports too. A working copy of Git gets them with the next fetch."""
    if not (ROOT / ".git").exists():
        shutil.copytree(ra.SITE / RESULTS, ROOT / RESULTS, dirs_exist_ok=True)
        ra.copy_to_program()


def checked(top):
    """The folder of a finished run that did not change after its end."""
    done = json.loads((top / "Finished.json").read_bytes())
    folder = top / done["run"]
    if nonlinear_run.sha(folder / "Completed.json") != done["completed_sha256"]:
        raise ValueError("The run changed after its end.")
    return folder


def with_linear(outputs, top, folder, row):
    """Keep the results of gravity, ESM and MRSM beside the run. The reports need them for the table of moment strengths."""
    from components.nonlinear_time_history import bar_pack

    if bar_pack.linear_results(folder) is None:
        bar_pack.keep_linear(json.loads((outputs / nonlinear_run.BASE / nonlinear_setup.ALL / "Linear" / f"{nonlinear_run.STUDY[-2:]}_{row['layout']}_AISC.json").read_bytes()), top)


def keep_review(outputs, root, row, now):
    """Excel, Word and member checks of a finished run in ``Reports``. The review list of the form reads them there. True when a report was written.

    It needs no connection, so the review is there even when GitHub cannot be reached. [REF docs/source/components/ui/trial_t3_reports.py.md]
    """
    import nonlinear_report

    top = root / "Runs" / nonlinear_queue.run_name(row)
    target, done = root / "Reports" / top.name, top / "Finished.json"
    if not done.is_file() or now - done.stat().st_mtime <= QUIET_S or all((target / n).is_file() for n in ("Run_Report.json", "Member_Checks.csv")):
        return False
    folder = checked(top)
    with_linear(outputs, top, folder, row)
    nonlinear_report.report(folder, target)
    return True


def size_report():
    """The script that writes drift, movement, base shear, uses and the sizes of all finished runs with the final sizes."""
    folder = str(HERE.parent / "20261231_FINAL_RUNS")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import size_report

    return size_report


def renew_results(outputs, root):
    """Bring the results beside the queue up to date. The form shows them at once. Gives the number of runs. [REF docs/source/components/ui/size_results.py.md]"""
    return size_report().update(outputs, root / "Results")


def publish(outputs, root, jobs, number, row, dry=None):
    from components.nonlinear_time_history import result_book, run_report

    ra, plan, name = archive(root), set_plan(jobs), page_name(number, row)
    top = root / "Runs" / nonlinear_queue.run_name(row)
    folder = checked(top)
    with_linear(outputs, top, folder, row)
    run = result_book.load_run(folder)
    with tempfile.TemporaryDirectory(dir=root / "Scratch", ignore_cleanup_errors=True) as tmp:
        if dry:
            run_report.build(folder, Path(tmp) / "Report", run=run)
            write_pages(dry, dry / "QuickResults", plan, row, name, run, member_rows(folder, run), None, [])
            return
        kept = root / "Uploaded"
        info = ra.publish(folder, label(row), "window", row["orientation"], kept)
        reports = ra.office(run, Path(tmp), MARK.capitalize() + "_" + name, kept)
        rows = member_rows(folder, run)
        if MARK == "final":
            renew_results(outputs, root)
        ra.push_files(f"Add the finished {BUILDING} run {row['layout']} {row['event']} {row['orientation']}" + (f" part {row['part']}" if row["part"] > 1 else ""),
                      lambda results: (write_pages(ra.SITE, results, plan, row, name, run, rows, info, reports), MARK == "final" and size_report().to_site(root / "Results", results, ra.SITE)))
    (root / "Published").mkdir(exist_ok=True)
    (root / "Published" / f"{label(row)}.json").write_text(json.dumps(dict(page=name, archive=info, at=time.strftime("%Y-%m-%d %H:%M"))) + "\n", "utf8")
    try:
        keep_local(ra)
    except OSError as exc:                      # a file that is open in Excel or Word. The next run brings it
        print("Local copy:", str(exc)[:200], flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("outputs", type=Path)
    p.add_argument("--watch", action="store_true")
    p.add_argument("--dry", type=Path)
    p.add_argument("--final", action="store_true", help="the final sizes (Trial 3) instead of Trial 1")
    p.add_argument("--log", type=Path)
    a = p.parse_args()
    if a.log:
        nonlinear_run.to_log(a.log)
    if a.final:
        use_final()
    outputs = a.outputs.resolve()
    root = outputs / nonlinear_run.BASE / nonlinear_setup.ALL
    os.environ.update({k: str(root / "Scratch") for k in ("TEMP", "TMP", "TMPDIR", "MPLCONFIGDIR")}, MPLBACKEND="Agg")
    import psutil

    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    if not a.dry:
        nonlinear_queue.take(root / "Publisher.lock", owner=lambda pid: nonlinear_queue.queue_runs(pid, Path(__file__).name))
    jobs = json.loads((outputs / "Study42/Trials/Matrix.json").read_bytes())
    rows = nonlinear_queue.rows_of(jobs)
    try:
        while True:
            for row in () if a.dry or not a.final else rows:
                try:
                    if keep_review(outputs, root, row, time.time()):
                        print(time.strftime("%d %b %H:%M"), label(row), "has its review", flush=True)
                        renew_results(outputs, root)
                except Exception as exc:                # the next round tries again
                    print(time.strftime("%d %b %H:%M"), label(row), "review", type(exc).__name__, str(exc)[:200], flush=True)
            for number, row in pending(root, rows, time.time()):
                try:
                    publish(outputs, root, jobs, number, row, a.dry)
                    print(time.strftime("%d %b %H:%M"), label(row), "written" if a.dry else "is on GitHub", flush=True)
                except Exception as exc:                # a lost connection or one bad run never stops the others. The next round tries again
                    print(time.strftime("%d %b %H:%M"), label(row), type(exc).__name__, str(exc).split("?")[0][:200], flush=True)
            if not a.watch or all((root / "Published" / f"{label(r)}.json").is_file() for r in rows):
                return
            time.sleep(120)
    finally:
        if not a.dry:
            (root / "Publisher.lock").unlink()


if __name__ == "__main__":
    main()
