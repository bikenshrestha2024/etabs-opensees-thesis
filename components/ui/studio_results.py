"""Reports and sources tab, shared by the main GUI and both Studios.

[REF docs/source/components/ui/studio_results.py.md]

The upper table lists the saved reports, curves, comparisons and code checks of the linked layouts, and one button opens the REPORTS folder that
holds them all. The lower table lists the clause or the paper behind every check. Nothing is calculated here.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import time

from components.model import direct_script
from components.nonlinear_time_history import result_book
from components.validation import report_folder, report_sources as sources

TITLE = "8   Reports and sources"
FIGURES = ("07_Base_Shear_Roof", "19_Yield_Sequence", "25_Softening")     # curves shown without opening the folder
EVERY = "M0–M6"


def _title(report, file):
    """Name in the table, or None for a file that is only listed in INDEX.csv."""
    if file.name in ("Layout_Comparison.csv", "Result_Book.pdf") and file.as_posix().startswith(report_folder.COMPARISONS):
        return f"{'Comparison table' if file.suffix == '.csv' else 'Layout comparison'} · {file.parent.name}"
    if file.name == "Code_Check.csv":
        return "Code check table, NBC 105:2025"
    if file.suffix == ".png" and file.stem in FIGURES and "/RUN_REPORT" in file.as_posix():
        return f"{next(text for name, text, _ in result_book.FIGURES if name == file.stem)} · {report_folder.run_title(file.parts[2])}"
    return report if file.suffix in (".xlsx", ".docx", ".pdf", ".html") else None


def saved_results(cases):
    """Rows of every saved report of ``{layout: folder}``, newest nonlinear run first and short trials last. The file in REPORTS is used when it is up to date.

    [REF docs/source/components/ui/studio_results.py.md]
    """
    rows = {}
    for case in {report_folder.study(root): root for root in cases.values()}.values():
        root, found = report_folder.reports_root(case), []
        for item in report_folder.items(case):
            copy = root / item.file
            found.append((item.layout, item.report, item.basis, item.file, copy if copy.is_file() and copy.stat().st_mtime >= item.source.stat().st_mtime - 2 else item.source))
        found += [(r["layout"], r["report"], r["basis"], r["file"], root / r["file"]) for r in report_folder.index_rows(root).values() if r["state"] == "written here"]
        for layout, report, basis, file, path in found:
            file = Path(file)
            title = _title(report, file)
            if title is None or layout not in (*cases, EVERY) or not path.is_file():
                continue
            nonlinear = file.parts[1] in report_folder.RUN_FOLDERS
            row = dict(layout=layout, title=title, basis=basis, path=path, saved=time.strftime("%Y-%m-%d %H:%M", time.localtime(path.stat().st_mtime)),
                       order=(layout == EVERY, layout, {report_folder.RUNS: 0, report_folder.ELASTIC: 1, report_folder.TRIALS: 3}.get(file.parts[1], 2)), kind=".xlsx .docx .pdf".find(file.suffix) % 99, run=file.parts[2] if nonlinear else "")
            key = (layout, title, row["run"])
            if key not in rows or path.stat().st_mtime > rows[key]["path"].stat().st_mtime:
                rows[key] = row
    return sorted(sorted(sorted([*rows.values(), *scripts(cases)], key=lambda r: r["kind"]), key=lambda r: r["run"], reverse=True), key=lambda r: r["order"])


def scripts(cases):
    """The newest plain OpenSeesPy script of each layout, as a row of the table. [REF docs/source/components/ui/studio_results.py.md]"""
    rows = []
    for layout, case in cases.items():
        found = Path(case).glob(f"07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/*/NONLINEAR_RC/*/{direct_script.NAME}")
        path = max(found, key=lambda p: (p.stat().st_mtime, p.parents[2].name), default=None)
        if path:
            rows.append(dict(layout=layout, title=f"OpenSeesPy script · {report_folder.run_title(path.parents[2])}", path=path, run=path.parents[2].name,
                             basis="Nodes, mesh, elements, dampers and loads as direct commands", kind=99, order=(False, layout, 4),
                             saved=time.strftime("%Y-%m-%d %H:%M", time.localtime(path.stat().st_mtime))))
    return rows


def open_result(path):
    """Open a report. A script is shown as text, because Windows would run it. [REF docs/source/components/ui/studio_results.py.md]"""
    if Path(path).suffix == ".py":
        subprocess.Popen(["notepad.exe", str(path)])
    else:
        os.startfile(path)


def collect_command(case):
    """Command that brings the REPORTS folder of a study up to date. [REF docs/source/components/ui/studio_results.py.md]"""
    return [sys.executable, "-u", "-m", "components.validation.report_folder", str(case)]


def source_rows(query=""):
    """Clauses and papers whose text contains the words. [REF docs/source/components/ui/studio_results.py.md]"""
    rows = [dict(use=c.use, where=f"{c.label}, {c.page}", authors=sources.CODE, title=c.title, part=c.item, link=c.link) for c in sources.CLAUSES]
    rows += [dict(use=p.use, where=p.short, authors=p.authors, title=p.title, part=f"{p.where}. {p.published}", link=p.link) for p in sources.PAPERS]
    words = query.lower().split()
    return [r for r in rows if all(w in " ".join(r.values()).lower() for w in words)]


def build_tab(tab, case, linked_cases, guarded):
    """Open a saved result, or the clause or paper behind a check. [REF docs/source/components/ui/studio_results.py.md]"""
    import tkinter as tk
    from tkinter import ttk
    import webbrowser
    from components.ui.output_folder import open_folder

    win = tab.winfo_toplevel()
    live = dict(files={}, links={})

    def table(columns, height):
        box = ttk.Frame(tab)
        view = ttk.Treeview(box, columns=tuple(k for k, _, _ in columns), show="headings", height=height, selectmode="browse")
        bar = ttk.Scrollbar(box, orient="vertical", command=view.yview)
        view.configure(yscrollcommand=bar.set)
        for key, title, width in columns:
            view.heading(key, text=title)
            view.column(key, width=width, stretch=key == "title")
        bar.pack(side="right", fill="y")
        view.pack(side="left", fill="both", expand=True)
        return box, view

    ttk.Label(tab, wraplength=960, justify="left", text=(
        "Saved reports of the linked layouts. Double-click to open. The folder REPORTS beside the cases holds every Excel, Word, PDF and table report "
        "with an index. The button Excel and Word report in tab 4 writes a new one there. Research output, not a design approval.")).pack(anchor="w")
    box, files = table((("layout", "Layout", 60), ("title", "Result", 400), ("basis", "Model", 300), ("saved", "Saved", 120)), 9)
    buttons = ttk.Frame(tab)
    buttons.pack(fill="x", pady=4)
    box.pack(fill="both", expand=True)
    line = ttk.Frame(tab)
    line.pack(fill="x", pady=(8, 4))
    ttk.Label(line, text="Clause, author, title or DOI").pack(side="left")
    query = tk.StringVar(win)
    ttk.Entry(line, textvariable=query, width=34).pack(side="left", padx=6)
    ttk.Button(line, text="Open the source", command=guarded(lambda: source())).pack(side="left")
    box, papers = table((("use", "Used for", 270), ("where", "Clause and page, or authors", 180), ("title", "Title", 300), ("part", "Table, figure or part used", 220)), 7)
    box.pack(fill="both", expand=True)
    detail = tk.StringVar(win)
    ttk.Label(tab, textvariable=detail, wraplength=960, justify="left").pack(anchor="w", pady=(4, 0))

    def picked(view, rows, words):
        chosen = next(iter(view.selection()), None)
        if chosen is None:
            raise ValueError(words)
        return rows[chosen]

    def refresh():
        cases = {Path(case.root).name: Path(case.root)}
        cases.update((name, Path(e["root"])) for name, e in linked_cases().items() if name != "Source study")
        files.delete(*files.get_children())
        live["files"] = {files.insert("", "end", values=[r[k] for k in ("layout", "title", "basis", "saved")]): r["path"] for r in saved_results(dict(sorted(cases.items())))}
        if not live["files"]:
            detail.set("No report is saved yet for this layout. Write one in tab 4.")

    def search(*_):
        papers.delete(*papers.get_children())
        live["links"] = {papers.insert("", "end", values=[r[k] for k in ("use", "where", "title", "part")]): r for r in source_rows(query.get())}

    def show(_event=None):
        row = live["links"].get(next(iter(papers.selection()), None))
        if row:
            detail.set(f"{row['authors'].rstrip('.')}. {row['title']}. {row['part']}  {row['link']}")

    def result():
        open_result(picked(files, live["files"], "Select a result first."))

    def folder():
        open_folder(picked(files, live["files"], "Select a result first."), parent=win, title=TITLE)

    def reports():
        process = subprocess.Popen(collect_command(case.root), cwd=Path(__file__).resolve().parents[2], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        detail.set("Copying the newest reports into the folder.")

        def finished():
            if process.poll() is None:
                win.after(300, finished)
                return
            said = process.stdout.read().strip().splitlines() or ["No message."]
            made = next((line.removeprefix("[OUTPUT] ") for line in said if line.startswith("[OUTPUT] ")), None)
            detail.set(" ".join(line.removeprefix("[REPORTS] ") for line in said if line.startswith("[REPORTS] ")) if made else said[-1])
            if made:
                refresh()
                open_folder(made, parent=win, title=TITLE)

        finished()

    def source():
        webbrowser.open(picked(papers, live["links"], "Select a clause or a paper first.")["link"])

    for text, action in (("Open", result), ("Open its folder", folder), ("Open the reports folder", reports), ("Refresh", refresh)):
        ttk.Button(buttons, text=text, command=guarded(action)).pack(side="left", padx=(0, 6))
    files.bind("<Double-1>", lambda _e: files.selection() and guarded(result)())
    papers.bind("<Double-1>", lambda _e: papers.selection() and guarded(source)())
    papers.bind("<<TreeviewSelect>>", show)
    query.trace_add("write", search)
    search()
    guarded(refresh)()
    return dict(files=files, papers=papers, query=query, refresh=refresh, reports=reports, detail=detail, live=live)
