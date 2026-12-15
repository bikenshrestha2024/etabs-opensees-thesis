"""Shared Section 3 eligibility form. [REF docs/source/components/ui/nbc105_section3.py.md]"""
from __future__ import annotations

from tkinter import StringVar, Tk, Toplevel, ttk

from components.nbc105 import clause_03_scope_of_analysis as section3
from components.ui.nbc105_reference import open_source, reference_table

TITLE = "NBC 105:2025 §3 · Scope of Analysis"
ACTION = "NBC105_SECTION3_SCOPE_OF_ANALYSIS"
STUDIO_DESCRIPTION = "Check ESM eligibility, 3D requirements for linear dynamic analysis and nonlinear alternatives."

_STATUS_LABELS = {
    "PERMITTED": "Permitted under §3.2",
    "NEEDS_INPUT": "More information needed",
    "COMPARISON_ONLY": "ULS comparison only",
    "REQUIRES_3D": "Requires 3D analysis",
    "ALTERNATIVE": "Alternative under §3.2.4",
}
_REGULARITY = {"Unknown": None, "Regular": False, "Irregular": True}
_TORSION = {"Unknown": None, "Yes": True, "No": False}
_DIMENSIONS = {"Unspecified": None, "2D": 2, "3D": 3}


def build_eligibility_panel(panel):
    """Build the shared §3 method eligibility form. [REF docs/source/components/ui/nbc105_section3.py.md]"""
    ttk.Label(panel, text="§3.2 · Use your reviewed project inputs. Leave unverified values blank or unknown.",
              wraplength=760).pack(anchor="w", pady=(0, 8))
    form = ttk.Frame(panel)
    form.pack(fill="x")
    state = StringVar(form, "ULS")
    height = StringVar(form)
    period = StringVar(form)
    regularity = StringVar(form, "Unknown")
    torsion = StringVar(form, "Unknown")
    dimension = StringVar(form, "Unspecified")
    fields = (
        ("Limit state", state, ("ULS", "SLS")),
        ("Height (m)", height, ()),
        ("Natural period (s)", period, ()),
        ("Structural regularity (§5.4)", regularity, tuple(_REGULARITY)),
        ("Torsionally sensitive", torsion, tuple(_TORSION)),
        ("Proposed analysis model", dimension, tuple(_DIMENSIONS)),
    )
    for index, (label, variable, choices) in enumerate(fields):
        row, group = divmod(index, 2)
        column = 2 * group
        ttk.Label(form, text=label).grid(row=row, column=column, sticky="w", pady=3)
        widget = (ttk.Combobox(form, textvariable=variable, values=choices, width=15, state="readonly")
                  if choices else ttk.Entry(form, textvariable=variable, width=18))
        widget.grid(row=row, column=column + 1, sticky="w", padx=(8, 24))

    buttons = ttk.Frame(panel)
    buttons.pack(fill="x", pady=8)
    status = StringVar(panel)
    ttk.Label(panel, textvariable=status, wraplength=760).pack(anchor="w", pady=(0, 5))
    table = ttk.Treeview(panel, columns=("method", "eligibility", "clause"), show="headings",
                         selectmode="browse", height=5)
    for column, heading, width in (("method", "Analysis method", 320), ("eligibility", "Finding", 210),
                                  ("clause", "Clause", 90)):
        table.heading(column, text=heading, anchor="w")
        table.column(column, width=width, anchor="w", stretch=column != "clause")
    table.pack(fill="x")
    note = StringVar(panel)
    ttk.Label(panel, textvariable=note, wraplength=760, justify="left").pack(anchor="w", pady=8)
    details = {}
    results_page = ttk.Button(panel, text="Open selected clause in the code PDF", state="disabled")
    results_page.pack(anchor="w")

    def selected(_event=None):
        selection = table.selection()
        results_page.configure(state="normal" if selection else "disabled")
        note.set(details[selection[0]][0] if selection else "")

    def clear_results(*_):
        details.clear()
        table.delete(*table.get_children())
        selected()
        status.set("Check the current inputs.")

    def check():
        clear_results()
        try:
            report = section3.analysis_method_eligibility(
                limit_state=state.get(), height_m=height.get().strip() or None,
                period_s=period.get().strip() or None, irregular=_REGULARITY[regularity.get()],
                torsionally_sensitive=_TORSION[torsion.get()], model_dimensions=_DIMENSIONS[dimension.get()],
            )
        except ValueError as error:
            status.set(str(error))
            return
        for row in report["methods"]:
            method = row["method"]
            details[method] = (row["note"], row["page"])
            table.insert("", "end", iid=method, values=(row["name"], _STATUS_LABELS[row["status"]], f"§{row['clause']}"))
        checks = report["esm_criteria"]
        if checks:
            findings = {True: "Met", False: "Unmet", None: "Unknown"}
            criteria = [f"{label}  ·  {findings[checks[key]]}" for key, label in section3.ESM_CRITERIA.items()]
            details["ESM"] = ("\n".join([details["ESM"][0], *criteria]), 17)
        status.set(f"{report['limit_state']} method review. Select a method for the basis of its finding.")
        table.selection_set("ESM")
        selected()

    results_page.configure(command=lambda: open_source(details[table.selection()[0]][1]))
    table.bind("<<TreeviewSelect>>", selected)
    for _, field, _ in fields:
        field.trace_add("write", clear_results)
    ttk.Button(buttons, text="Check method eligibility", command=check).pack(side="left")
    ttk.Button(buttons, text="Open §3.2 in the code PDF", command=lambda: open_source(17)).pack(side="left", padx=8)
    check()


def launch(parent=None):
    """Open the common §3 screening and source view. [REF docs/source/components/ui/nbc105_section3.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(TITLE)
    window.geometry("880x640")
    window.minsize(790, 580)
    book = ttk.Notebook(window, padding=8)
    book.pack(fill="both", expand=True)
    eligibility, reference = (ttk.Frame(book, padding=10) for _ in range(2))
    book.add(eligibility, text="Eligibility")
    book.add(reference, text="Section 3 reference")
    build_eligibility_panel(eligibility)
    reference_table(reference, [(f"§{clause} · {topic}", "", note, page)
                                for clause, topic, note, page in section3.SCOPE_TOPICS], "Clause and topic")
    return window


if __name__ == "__main__":
    launch().mainloop()
