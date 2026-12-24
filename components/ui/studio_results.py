"""Results and sources tab, shared by the main GUI and both Studios.

[REF docs/source/components/ui/studio_results.py.md]

The upper table lists the saved reports, curves, comparisons and code checks of the linked layouts. The lower table lists the clause or
the paper behind every check. Nothing is calculated here.
"""
from __future__ import annotations

import json
from pathlib import Path
import time

from components.nbc105 import case_check
from components.nonlinear_time_history import result_book, run_report
from components.validation import report_sources as sources

TITLE = "8   Results and sources"
RUNS = Path("07_NONLINEAR_TIME_HISTORY") / "DAMPED_OUTRIGGER"
FIGURES = ("07_Base_Shear_Roof", "19_Yield_Sequence", "25_Softening")     # curves shown without opening the folder
EVERY = "M0–M6"


def _row(layout, title, basis, path):
    return dict(layout=layout, title=title, basis=basis, saved=time.strftime("%Y-%m-%d %H:%M", time.localtime(path.stat().st_mtime)), path=path)


def _newest(paths):
    return max(paths, default=None, key=lambda p: (p.stat().st_mtime, len(str(p)), str(p)))


def _run_rows(layout, folder):
    """Reports and main curves of one nonlinear run, from its newest report."""
    report = _newest(p.parent for name in (run_report.REPORT, run_report.WORKBOOK) for p in folder.glob(f"*/{name}"))
    if report is None:
        return []
    plan = json.loads((folder / "Inputs.json").read_text(encoding="utf-8")).get("plan", {})
    basis = "Released beams" if plan.get("beam_axial", 1.) < 1 else "Beams held by the rigid floor"
    if not (folder / "Completed.json").is_file():
        basis += ", record not finished"
    elif plan.get("duration_s"):
        basis += f", {plan['duration_s']:g} s trial"
    words = folder.name.split("_")
    run = " ".join(words[1:-2] if len(words) > 3 else words)
    titles = {name: text for name, text, _ in result_book.FIGURES}
    files = [("Word report", report / run_report.REPORT), ("Excel report", report / run_report.WORKBOOK),
             *((titles[name], report / "figures" / f"{name}.png") for name in FIGURES)]
    return [_row(layout, f"{title} · {run}", basis, path) for title, path in files if path.is_file()]


def saved_results(cases):
    """Rows of every saved result of ``{layout: folder}``. [REF docs/source/components/ui/studio_results.py.md]"""
    rows, books = [], set()
    for layout, root in cases.items():
        root = Path(root)
        for folder in sorted((root / RUNS).glob("*/Inputs.json"), reverse=True):
            rows += _run_rows(layout, folder.parent)
        check = _newest((root / case_check.FOLDER).glob("*/Code_Check.csv"))
        if check:
            rows.append(_row(layout, "Code check table, NBC 105:2025", "Newest runs of this layout", check))
        books |= {p.parent for place in (root.parent, root / RUNS) for p in place.glob("*/Layout_Comparison.csv")}
    for book in sorted(books):
        for title, name in (("Layout comparison", "Result_Book.pdf"), ("Comparison table", "Layout_Comparison.csv")):
            if (book / name).is_file():
                rows.append(_row(EVERY, f"{title} · {book.name}", "Layouts side by side", book / name))
    return rows


def source_rows(query=""):
    """Clauses and papers whose text contains the words. [REF docs/source/components/ui/studio_results.py.md]"""
    rows = [dict(use=c.use, where=f"{c.label}, {c.page}", authors=sources.CODE, title=c.title, part=c.item, link=c.link) for c in sources.CLAUSES]
    rows += [dict(use=p.use, where=p.short, authors=p.authors, title=p.title, part=f"{p.where}. {p.published}", link=p.link) for p in sources.PAPERS]
    words = query.lower().split()
    return [r for r in rows if all(w in " ".join(r.values()).lower() for w in words)]


def build_tab(tab, case, linked_cases, guarded):
    """Open a saved result, or the clause or paper behind a check. [REF docs/source/components/ui/studio_results.py.md]"""
    import os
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
        "Saved results of the linked layouts. Double-click to open. The button Excel and Word report in tab 4 writes a new one. "
        "Research output, not a design approval.")).pack(anchor="w")
    box, files = table((("layout", "Layout", 60), ("title", "Result", 450), ("basis", "Model", 250), ("saved", "Saved", 120)), 9)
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
        os.startfile(picked(files, live["files"], "Select a result first."))

    def folder():
        open_folder(picked(files, live["files"], "Select a result first."), parent=win, title=TITLE)

    def source():
        webbrowser.open(picked(papers, live["links"], "Select a clause or a paper first.")["link"])

    for text, action in (("Open", result), ("Open its folder", folder), ("Refresh", refresh)):
        ttk.Button(buttons, text=text, command=guarded(action)).pack(side="left", padx=(0, 6))
    files.bind("<Double-1>", lambda _e: files.selection() and guarded(result)())
    papers.bind("<Double-1>", lambda _e: papers.selection() and guarded(source)())
    papers.bind("<<TreeviewSelect>>", show)
    query.trace_add("write", search)
    search()
    guarded(refresh)()
    return dict(files=files, papers=papers, query=query, refresh=refresh, live=live)
