"""Shared wall pier, spandrel and coupling-beam set controls for the converter and both Studios.

[REF docs/source/components/ui/opensees_studio_wall_sets.py.md]
"""

import json

from components.model import wall_sets as sets_module

ACTION = "WALL_SET_MODES"
LABEL = "Wall pier / spandrel / coupling-beam sets"
KIND_LABELS = {"PIER": "ETABS pier", "PIER_WALL_LINE": "Pier wall line", "SPANDREL": "Spandrel",
               "PIER_COUPLING_BEAM": "Pier + coupling beam"}


def open_sets(parent, case):
    """Choose a modelling mode for each wall set and save it beside the export.

    [REF docs/source/components/ui/opensees_studio_wall_sets.py.md]
    """
    import tkinter as tk
    from tkinter import messagebox, ttk

    from components.ui.opensees_studio_module import _same_case

    path = case.root / sets_module.DATA_FILENAME
    try:
        data = json.loads(path.read_bytes())
        groups = sets_module.wall_sets(data)
        saved = {}
        record_path = case.root / sets_module.FILENAME
        if record_path.is_file():
            record = json.loads(record_path.read_bytes())
            if record.get("model_data_sha256") == sets_module.model_sha256(case.root):
                saved = record.get("sets", {})
    except (OSError, ValueError, KeyError) as error:
        messagebox.showerror(LABEL, f"The wall sets could not be read from this export.\n{error}", parent=parent)
        return None

    win = tk.Toplevel(parent)
    win.title(LABEL)
    modes = {name: dict(saved.get(name, dict(mode="NONLINEAR"))) for name in groups}
    ttk.Label(win, wraplength=760, justify="left", text=(
        "Sets are grouped from the assembled model geometry. P1, P2, P3 are the ETABS piers (left, central, "
        "right): connected wall sections once the lintels are removed. P1.1… are their wall-line pieces. "
        "Spandrels S1–S4 are the lintel panels of bays W21, W22, W37 and W42. A pier + coupling-beam set is a "
        "spandrel plus the ETABS piers that share mesh nodes with it. NONLINEAR keeps the existing wall "
        "panels. ELASTIC uses an effective-stiffness elastic panel: a model hypothesis with no wall capacity, "
        "not ETABS equivalence and not acceptance.")).grid(row=0, column=0, columnspan=4, sticky="w", padx=10, pady=8)
    columns = ("set", "kind", "members", "plan", "levels", "mode")
    table = ttk.Treeview(win, columns=columns, show="headings", height=14, selectmode="extended")
    for column, title, width in zip(columns, ("Set", "Kind", "Wall objects", "Plan x0–x1, y0–y1 (m)", "Height range (m)", "Mode"),
                                    (60, 140, 90, 190, 120, 150), strict=True):
        table.heading(column, text=title)
        table.column(column, width=width)
    table.grid(row=1, column=0, columnspan=4, sticky="nsew", padx=10)
    status = tk.StringVar()

    def describe(name):
        row = modes[name]
        return "NONLINEAR" if row["mode"] == "NONLINEAR" else f"ELASTIC × {row['factor']:g}"

    def fill():
        for name, row in groups.items():
            x0, x1, y0, y1 = row["plan"]
            values = (name, KIND_LABELS[row["kind"]], len(row["objects"]), f"{x0:g}–{x1:g}, {y0:g}–{y1:g}",
                      f"{row['storeys'][0]:g} to {row['storeys'][1]:g}", describe(name))
            if table.exists(name):
                table.item(name, values=values)
            else:
                table.insert("", "end", iid=name, values=values)
        changed = sum(row["mode"] != "NONLINEAR" for row in modes.values())
        status.set(f"{changed} of {len(groups)} sets are elastic. Save to apply to the next nonlinear model build.")

    mode_var = tk.StringVar(value="ELASTIC")
    factor_var = tk.StringVar(value="0.15")
    ttk.Label(win, text="Mode").grid(row=2, column=0, sticky="e", padx=(10, 4), pady=8)
    ttk.Combobox(win, state="readonly", values=sets_module.MODES, textvariable=mode_var, width=14).grid(
        row=2, column=1, sticky="w")
    ttk.Label(win, text="Stiffness factor (0–1]").grid(row=2, column=2, sticky="e", padx=4)
    ttk.Entry(win, textvariable=factor_var, width=8).grid(row=2, column=3, sticky="w")

    def apply():
        try:
            names = table.selection()
            if not names:
                raise ValueError("Select one or more sets first.")
            trial = {name: (dict(mode="NONLINEAR") if mode_var.get() == "NONLINEAR"
                            else dict(mode="ELASTIC", factor=float(factor_var.get()))) for name in names}
            sets_module.validate_selection(trial, groups)
            merged = {**modes, **trial}
            sets_module.object_factors(merged, groups)
        except ValueError as error:
            messagebox.showerror(LABEL, str(error), parent=win)
            return
        modes.update(trial)
        fill()

    def reset():
        for name in modes:
            modes[name] = dict(mode="NONLINEAR")
        fill()

    def save():
        try:
            _same_case(case)
            sets_module.save_selection(case.root, modes, groups)
        except (OSError, ValueError) as error:
            messagebox.showerror(LABEL, str(error), parent=win)
            return
        status.set("Saved Wall_Set_Modes.json. Rebuild the nonlinear model to use it; "
                   "existing results do not change.")

    actions = ttk.Frame(win)
    actions.grid(row=3, column=0, columnspan=4, sticky="w", padx=10, pady=4)
    for text, command in (("Apply to selected sets", apply), ("Reset all to nonlinear", reset), ("Save", save)):
        ttk.Button(actions, text=text, command=command).pack(side="left", padx=4)
    ttk.Label(win, textvariable=status, wraplength=760).grid(row=4, column=0, columnspan=4, sticky="w",
                                                             padx=10, pady=(0, 10))
    win.columnconfigure(0, weight=1)
    win.rowconfigure(1, weight=1)
    fill()
    return win
