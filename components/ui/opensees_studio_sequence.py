"""Guided full-analysis sequence for the converter and both Studios.

[REF docs/source/components/ui/opensees_studio_sequence.py.md]
"""

from components.model import analysis_sequence as sequence
from components.nbc105 import stage_checks
from components.ui.opensees_studio_inputs import LINEAR_COMBINATIONS_ACTION, LINEAR_COMBINATIONS_LABEL

ACTION = "ANALYSIS_SEQUENCE"
LABEL = "Full analysis sequence (gravity → nonlinear time history)"
_STATE_TEXT = {"SAVED": "Saved run", "READY": "Ready", "BLOCKED": "Blocked"}


def open_sequence(parent, case):
    """List the stages in run order with their saved runs, and open any stage's own form.

    [REF docs/source/components/ui/opensees_studio_sequence.py.md]
    """
    import tkinter as tk
    from tkinter import messagebox, ttk

    from components.ui import opensees_studio_outrigger as outrigger
    from components.ui import opensees_studio_wall_sets as wall_sets_ui
    from components.ui.opensees_studio_module import _launch_analysis, _same_case
    from components.ui.opensees_studio_pilot import PILOT_ACTION, PILOT_LABEL

    win = tk.Toplevel(parent)
    win.title(LABEL)
    setup, note = tk.StringVar(), tk.StringVar()
    ttk.Label(win, textvariable=setup, wraplength=860, justify="left").grid(
        row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(10, 4))
    columns = ("step", "stage", "needs", "runs", "state", "purpose")
    table = ttk.Treeview(win, columns=columns, show="headings", height=7, selectmode="browse")
    for column, title, width in zip(columns, ("#", "Stage", "Needs", "Saved runs", "State", "Purpose"),
                                    (30, 250, 120, 80, 90, 420), strict=True):
        table.heading(column, text=title)
        table.column(column, width=width)
    table.tag_configure("SAVED", foreground="#256442")
    table.tag_configure("READY", foreground="#095D8C")
    table.tag_configure("BLOCKED", foreground="#9C2C24")
    table.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=10)
    detail = tk.Text(win, height=9, width=120, wrap="word", state="disabled")
    detail.grid(row=4, column=0, columnspan=2, sticky="nsew", padx=10, pady=(0, 10))
    token = None
    current = {"next": None}

    def show_checks(_event=None):
        picked = table.selection()
        if not picked:
            return
        try:
            result = stage_checks.stage_checks(case.root, picked[0])
        except (OSError, ValueError) as error:
            text = f"NBC checks could not be read: {error}"
        else:
            lines = [f"NBC 105:2025 checks for {picked[0]} (register clauses)"]
            lines += [f"  §{c['id']} p.{c['page']} {c['title']} [{c['approval']}{', test' if c['has_test'] else ''}]"
                      for c in result["clauses"]]
            lines += ["Receipt screens"] + [f"  §{s['clause']} {s['item']}: {s['value']} -> {s['state']}"
                                            for s in result["screens"]] if result["screens"] else \
                ["Receipt screens: none defined for this stage; clauses stay open."]
            text = "\n".join(lines + [result["disclaimer"]])
        detail.configure(state="normal")
        detail.delete("1.0", "end")
        detail.insert("end", text)
        detail.configure(state="disabled")

    table.bind("<<TreeviewSelect>>", show_checks)

    def refresh():
        nonlocal token
        try:
            result = sequence.plan(case.root)
        except OSError as error:
            note.set(f"Could not read the export folders: {error}")
            return
        info = result["setup"]
        setup.set(f"Model setup · outrigger layout: {info['layout']} · wall sets: {info['wall_sets']}")
        for row in result["rows"]:
            needs = ", ".join(row["needs"]) or "—"
            values = (row["number"], row["title"], needs, row["saved_runs"], _STATE_TEXT[row["state"]], row["purpose"])
            if table.exists(row["stage"]):
                table.item(row["stage"], values=values, tags=(row["state"],))
            else:
                table.insert("", "end", iid=row["stage"], values=values, tags=(row["state"],))
        current["next"] = result["next"]
        later = [row for row in result["rows"] if row["recommended"] and row["state"] != "BLOCKED"]
        hint = f"Next stage: {result['next']}." if result["next"] else "Every stage has a saved run."
        if later:
            hint += " Recommended first: " + "; ".join(f"{row['stage']} after {', '.join(row['recommended'])}" for row in later[:2]) + "."
        note.set(hint + " “Saved run” means a stage folder has content. It is not a solver pass or acceptance.")
        token = win.after(5000, refresh)

    def open_stage(stage):
        try:
            case_now = _same_case(case)
            _launch_analysis(win, case_now, stage)
        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror(LABEL, str(error), parent=win)

    def selected_stage():
        picked = table.selection()
        if not picked:
            messagebox.showinfo(LABEL, "Select a stage first.", parent=win)
            return None
        return picked[0]

    def open_selected():
        stage = selected_stage()
        if stage:
            open_stage(stage)

    def open_next():
        if current["next"]:
            open_stage(current["next"])

    actions = ttk.Frame(win)
    actions.grid(row=2, column=0, columnspan=2, sticky="w", padx=10, pady=6)
    for text, command in (("Open selected stage", open_selected), ("Open next stage", open_next),
                          (LINEAR_COMBINATIONS_LABEL, lambda: open_stage(LINEAR_COMBINATIONS_ACTION)),
                          (outrigger.LABEL, lambda: open_stage(outrigger.ACTION)),
                          (wall_sets_ui.LABEL, lambda: open_stage(wall_sets_ui.ACTION)),
                          (PILOT_LABEL, lambda: open_stage(PILOT_ACTION)),
                          ("Refresh", lambda: (win.after_cancel(token) if token else None, refresh()))):
        ttk.Button(actions, text=text, command=command).pack(side="left", padx=3)
    ttk.Label(win, textvariable=note, wraplength=860, justify="left").grid(
        row=3, column=0, columnspan=2, sticky="w", padx=10, pady=(0, 10))
    win.columnconfigure(0, weight=1)
    win.bind("<Destroy>", lambda event: win.after_cancel(token) if event.widget is win and token else None)
    refresh()
    return win
