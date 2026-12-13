"""Inspect or stage Taylor designs from either OpenSees entry point.

[REF docs/source/components/ui/taylor_design.py.md]
"""
from pathlib import Path
from queue import Empty, Queue
import shutil
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from components.nonlinear_time_history import taylor_case
from components.sections.taylor_workbook import TEMPLATE_PATH, read_design

TEMPLATE = Path(__file__).resolve().parents[2] / TEMPLATE_PATH


def launch(parent, source=None, select=None, workbook=""):
    """Open a nonblocking design inspector. Only a reviewed scenario can replace the GUI selection.

    [REF excel/verification/damper_design/README.md]
    """
    win = tk.Toplevel(parent)
    win.title("Taylor FVD design  |  Storey 13 and cap truss")
    body = ttk.Frame(win, padding=18)
    body.pack(fill="both", expand=True)
    body.columnconfigure(1, weight=1)
    book = tk.StringVar(win, workbook or str(TEMPLATE))
    model = tk.StringVar(win, str(source or ""))
    bound = tk.StringVar(win, "nominal")
    status = tk.StringVar(win, "Save a copy, complete Sizing C–F and enter Storey 13 export IDs in Locations G5:G24.")
    buttons = []

    def button(frame, label, command):
        widget = ttk.Button(frame, text=label, command=command)
        buttons.append(widget)
        return widget

    def run(job, done):
        inputs = (book.get(), model.get(), bound.get())
        queue = Queue()
        for btn in buttons:
            btn.state(["disabled"])
        status.set("Checking inputs…")

        def worker():
            try:
                queue.put((True, job(*inputs)))
            except Exception as exc:
                queue.put((False, str(exc)))

        def poll():
            try:
                ok, result = queue.get_nowait()
            except Empty:
                win.after(75, poll)
                return
            for btn in buttons:
                btn.state(["!disabled"])
            if ok:
                done(result)
            else:
                status.set(result)
                messagebox.showerror("Taylor input check", result, parent=win)

        Thread(target=worker, daemon=True).start()
        win.after(75, poll)

    def browse(variable):
        path = (filedialog.askdirectory(parent=win, mustexist=True) if variable is model else
                filedialog.askopenfilename(parent=win, filetypes=[("Excel workbook", "*.xlsx")]))
        if path:
            variable.set(path)

    def copy():
        target = filedialog.asksaveasfilename(parent=win, defaultextension=".xlsx",
                                              initialfile="Taylor_project.xlsx")
        if target:
            try:
                with TEMPLATE.open("rb") as src, open(target, "xb") as dest:
                    shutil.copyfileobj(src, dest)
                book.set(target)
                status.set("Edit the new copy in Excel, save it and choose Inspect workbook.")
            except OSError as exc:
                messagebox.showerror("Choose a new file", str(exc), parent=win)

    def import_placement():
        if not model.get().strip() or not book.get().strip():
            messagebox.showwarning("Source required", "Choose a clean model folder and workbook.", parent=win)
            return
        source_placement = filedialog.askopenfilename(
            parent=win, title="Select the Storey 13 FVD placement sheet",
            filetypes=[("Excel workbook", "*.xlsx")])
        if not source_placement:
            return
        target = filedialog.asksaveasfilename(
            parent=win, title="Save a new Taylor workbook with verified locations",
            defaultextension=".xlsx", initialfile="Taylor_FVD_Locations_Verified.xlsx")
        if not target:
            return

        def imported(design):
            book.set(target)
            preview(design)
            status.set("Verified 20 Storey 13 diagonals and 20 matching cap diagonals. "
                       "Complete the separate sizing inputs for groups C–F before staging a case.")

        run(lambda b, m, _: taylor_case.import_placement_workbook(m, b, source_placement, target),
            imported)

    def clear(*_):
        table.delete(*table.get_children())
        status.set("Inputs changed. Inspect again before staging.")

    def preview(design):
        clear()
        for group, row in design["groups"].items():
            values = [row.get(key) for key in ("model", "units", "K", taylor_case.BOUNDS[bound.get()], "alpha", "status")]
            table.insert("", "end", values=[group] + [
                "—" if v is None else f"{v:.6g}" if isinstance(v, float) else v for v in values])
        ids = [sum(r["export_tag"] is not None for r in design["placement"] if r["level"] == level)
               for level in (13, 25)]
        status.set(f"{ids[0]}/20 Storey 13 and {ids[1]}/20 cap IDs entered. Each value is per diagonal.")

    def stage(reviewed):
        if not model.get().strip() or not book.get().strip():
            return messagebox.showwarning("Source required", "Choose a clean model folder and workbook.", parent=win)
        review = None
        if reviewed:
            review = filedialog.askopenfilename(parent=win, title="Select completed independent Taylor review",
                                                filetypes=[("Review", "*.json")])
            if not review:
                return
        dest = filedialog.asksaveasfilename(parent=win, title="Name a NEW scenario folder outside the source",
                                             initialfile="Taylor_reviewed" if reviewed else "Taylor_candidate")
        if not dest:
            return

        def staged(result):
            folder = Path(result["destination"])
            text = f"{result['status']}   •   {result['links']} links\n{folder}"
            if reviewed and select and (folder/"OpenSees_Complete_Nonlinear_Model.py").is_file():
                select(folder, folder/taylor_case.BOOK)
                text += "\nNLTHA model selected. Prepare a new model readiness review."
            elif reviewed:
                text += "\nSelect the new folder in the direct NLTHA runner."
            else:
                text += "\nCheck Taylor_FVD_Layout.json and complete Taylor_FVD_Review.json independently."
            status.set(text)
            messagebox.showinfo("Taylor scenario", text, parent=win)

        run(lambda b, m, v: taylor_case.stage_case(m, b, dest, bound=v, review_path=review), staged)

    ttk.Label(body, text="Storey 13 + cap truss   /   40 diagonals", font="TkHeadingFont").grid(
        row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))
    for i, (label, variable) in enumerate((("Design workbook", book), ("Clean model folder", model)), 1):
        ttk.Label(body, text=label).grid(row=i, column=0, sticky="w", padx=(0, 10))
        ttk.Entry(body, textvariable=variable, width=62).grid(row=i, column=1, sticky="ew", pady=4)
        button(body, "Browse…", lambda v=variable: browse(v)).grid(row=i, column=2, padx=(8, 0))
    bar = ttk.Frame(body)
    bar.grid(row=3, column=0, columnspan=3, sticky="w", pady=10)
    button(bar, "Save template copy…", copy).pack(side="left")
    button(bar, "Import FVD placement…", import_placement).pack(side="left", padx=(8, 0))
    button(bar, "Inspect workbook", lambda: run(lambda b, *_: read_design(b), preview)).pack(side="left", padx=8)
    ttk.Label(bar, text="Group Cd bound").pack(side="left", padx=6)
    ttk.Combobox(bar, textvariable=bound, values=tuple(taylor_case.BOUNDS), state="readonly", width=10).pack(side="left")
    cols = ("Group", "Model", "Units", "K (kN/m)", "Cd (kN, m/s)", "Alpha", "Screen")
    table = ttk.Treeview(body, columns=cols, show="headings", height=4)
    for col, width in zip(cols, (65, 90, 60, 110, 130, 70, 170)):
        table.heading(col, text=col)
        table.column(col, width=width, anchor="center")
    table.grid(row=4, column=0, columnspan=3, sticky="ew")
    for variable in (book, model, bound):
        variable.trace_add("write", clear)
    ttk.Label(body, textvariable=status, wraplength=680, justify="left").grid(
        row=5, column=0, columnspan=3, sticky="w", pady=14)
    actions = ttk.Frame(body)
    actions.grid(row=6, column=0, columnspan=3, sticky="ew")
    button(actions, "1   Stage inactive case…", lambda: stage(False)).pack(side="left")
    button(actions, "2   Stage with completed review…", lambda: stage(True)).pack(side="left", padx=10)
    button(actions, "Close", win.destroy).pack(side="right")
    return win
