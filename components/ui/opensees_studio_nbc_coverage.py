"""NBC 105:2025 coverage register form for the converter and both Studios.

[REF docs/source/components/ui/opensees_studio_nbc_coverage.py.md]
"""

from components.nbc105.coverage_view import coverage_summary, open_totals

ACTION = "NBC105_COVERAGE_REGISTER"
LABEL = "NBC 105:2025 coverage register (open items)"


def open_coverage(parent, case=None):
    """Show every indexed NBC 105:2025 section, its test and approval, and the open mandatory gates.

    [REF docs/source/components/ui/opensees_studio_nbc_coverage.py.md]
    """
    import tkinter as tk
    from tkinter import messagebox, ttk

    try:
        summary = coverage_summary()
    except (OSError, ValueError, KeyError) as error:
        messagebox.showerror(LABEL, f"The NBC 105:2025 register could not be read.\n{error}", parent=parent)
        return None
    win = tk.Toplevel(parent)
    win.title(LABEL)
    ttk.Label(win, text=open_totals(summary), font=("Segoe UI", 10, "bold"), wraplength=980).grid(
        row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(10, 2))
    ttk.Label(win, text=summary["explanation"], wraplength=980, justify="left").grid(
        row=1, column=0, columnspan=2, sticky="w", padx=10)
    left = ttk.LabelFrame(win, text="Clause or annex")
    left.grid(row=2, column=0, sticky="nsew", padx=10, pady=8)
    groups = ttk.Treeview(left, columns=("n", "tested", "reg"), show="tree headings", height=14, selectmode="browse")
    groups.heading("#0", text="Group")
    groups.heading("n", text="Sections")
    groups.heading("tested", text="With test")
    groups.heading("reg", text="Register rows (tested / manual)")
    groups.column("#0", width=110)
    groups.column("n", width=70)
    groups.column("tested", width=70)
    groups.column("reg", width=190)
    for row in summary["groups"]:
        register = "" if row["register_rows"] is None else (
            f"{row['register_rows']} ({row['register_tested'] or 0} / {row['register_manual'] or 0})")
        groups.insert("", "end", iid=row["group"], text=row["title"], values=(row["sections"], row["with_test"], register))
    groups.pack(fill="both", expand=True)
    right = ttk.LabelFrame(win, text="Indexed sections (all approvals OPEN unless shown)")
    right.grid(row=2, column=1, sticky="nsew", padx=(0, 10), pady=8)
    table = ttk.Treeview(right, columns=("id", "title", "page", "approval", "test"), show="headings", height=14)
    for column, title, width in (("id", "ID", 80), ("title", "Title", 300), ("page", "Page", 50),
                                 ("approval", "Approval", 110), ("test", "Test", 230)):
        table.heading(column, text=title)
        table.column(column, width=width)
    table.pack(fill="both", expand=True)
    evidence = tk.StringVar(value="Select a section to see the evidence it still needs.")
    ttk.Label(win, textvariable=evidence, wraplength=980, justify="left").grid(
        row=3, column=0, columnspan=2, sticky="w", padx=10)
    gates = ttk.LabelFrame(win, text="Mandatory gates (all open)")
    gates.grid(row=4, column=0, columnspan=2, sticky="ew", padx=10, pady=8)
    ttk.Label(gates, justify="left", wraplength=980,
              text="  ·  ".join(g["name"].replace("_", " ").title() for g in summary["gates"])).pack(anchor="w", padx=6, pady=4)
    notes = {row["id"]: row for row in summary["sections"]}

    def show_group(_event=None):
        picked = groups.selection()
        for item in table.get_children():
            table.delete(item)
        if not picked:
            return
        for row in summary["sections"]:
            if row["group"] == picked[0]:
                table.insert("", "end", iid=row["id"], values=(row["id"], row["title"], row["page"], row["approval"],
                                                               row["test"] or "—"))

    def show_evidence(_event=None):
        picked = table.selection()
        if picked:
            row = notes[picked[0]]
            evidence.set(f"{row['id']} · {row['title']} · module {row['module'] or '—'} · needs: {row['evidence']}")

    groups.bind("<<TreeviewSelect>>", show_group)
    table.bind("<<TreeviewSelect>>", show_evidence)
    win.columnconfigure(0, weight=1)
    win.columnconfigure(1, weight=2)
    win.rowconfigure(2, weight=1)
    groups.selection_set("5")
    return win
