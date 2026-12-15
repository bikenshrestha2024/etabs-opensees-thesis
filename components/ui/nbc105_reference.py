"""Shared NBC reference search and page links. [REF docs/source/components/ui/nbc105_reference.py.md]"""
from __future__ import annotations

from math import isfinite
from pathlib import Path
from importlib import import_module
import webbrowser
from tkinter import StringVar, Tk, Toplevel, filedialog, ttk
from tkinter.scrolledtext import ScrolledText

from components.inputs.output_contract import atomic_json
from components.nbc105.dispatch import annex_operation_input_spec, run_annex_operation

from components.nbc105.constants import NBC105_2025_SOURCE, PRINTED_PAGE_OFFSET


_PDF_PAGES = {25: (46, 48), 26: (47, 49)}
_POST_DUPLICATE_PAGE_OFFSET = PRINTED_PAGE_OFFSET + 2


_DESKTOP_REVIEWS = (
    ("nbc105_part1", "Part 1 · Scope"),
    ("nbc105_part2", "§2 · Principles"),
    ("nbc105_section3", "§3 · Analysis scope"),
    ("nbc105_section4", "§4 · Seismic Hazard"),
    ("nbc105_section5", "§5 · Dynamics"),
    ("nbc105_section6", "§6 · ESM"),
    ("nbc105_section7", "§7 · MRSM"),
    ("nbc105_section8", "§8 · Elastic TH"),
    ("nbc105_section9", "§9 · Nonlinear"),
    ("nbc105_section10", "§10 · Components"),
    ("nbc105_annex_a", "Annex A · RC detailing"),
    ("nbc105_annex_b", "Annex B · Steel detailing"),
    ("nbc105_annex_c", "Annex C · Seismic zoning"),
)


def desktop_references():
    """Return the ordered NBC desktop catalog. [REF docs/source/components/ui/nbc105_reference.py.md]"""
    return tuple((label, import_module(f"components.ui.{name}")) for name, label in _DESKTOP_REVIEWS)


def source_url(page: int, *, occurrence: int = 1) -> str:
    """Map reviewed printed pages to the government PDF.

    [REF docs/source/components/ui/nbc105_reference.py.md]
    """
    if type(page) is not int or (not 1 <= page <= 114 and page not in _PDF_PAGES):
        raise ValueError("Reference page has no reviewed PDF anchor.")
    offset = PRINTED_PAGE_OFFSET if page < 27 else _POST_DUPLICATE_PAGE_OFFSET
    pages = _PDF_PAGES.get(page, (page + offset,))
    if type(occurrence) is not int or not 1 <= occurrence <= len(pages):
        raise ValueError(f"Invalid occurrence for printed page {page}.")
    return f"{NBC105_2025_SOURCE}#page={pages[occurrence - 1]}"


def open_source(page: int, *, occurrence: int = 1):
    """Open the government PDF at the printed page. [REF docs/source/components/ui/nbc105_reference.py.md]"""
    webbrowser.open(source_url(page, occurrence=occurrence))


def reference_table(panel, rows, term_label, *, second_occurrences=()):
    """Show searchable reference rows with printed page links.

    [REF docs/source/components/ui/nbc105_reference.py.md]
    """
    # Rows contain the displayed term, an optional ASCII search key, details, and the printed page.
    query = StringVar(panel)
    note = StringVar(panel)
    top = ttk.Frame(panel)
    top.pack(fill="x", pady=(0, 7))
    ttk.Label(top, text="Search").pack(side="left")
    ttk.Entry(top, textvariable=query).pack(side="left", fill="x", expand=True, padx=6)
    table_frame = ttk.Frame(panel)
    table_frame.pack(fill="both", expand=True)
    table = ttk.Treeview(table_frame, columns=("term", "page"), show="headings", selectmode="browse")
    table.heading("term", text=term_label)
    table.heading("page", text="Printed page")
    table.column("page", width=100, stretch=False, anchor="center")
    scroll = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    table.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")

    def open_page():
        selection = table.selection()
        if selection:
            index = int(selection[0])
            open_source(rows[index][3], occurrence=2 if index in second_occurrences else 1)

    page_button = ttk.Button(top, text="Open selected code page", command=open_page, state="disabled")
    page_button.pack(side="right")
    ttk.Label(panel, textvariable=note, justify="left", wraplength=710).pack(anchor="w", pady=(8, 0))

    def select(_event=None):
        selection = table.selection()
        page_button.configure(state="normal" if selection else "disabled")
        if selection:
            term, _, meaning, _ = rows[int(selection[0])]
            note.set(f"{term}\n{meaning}")

    def filter_rows(*_args):
        search = query.get().casefold().strip()
        table.delete(*table.get_children())
        for i, (term, key, meaning, page) in enumerate(rows):
            if search in f"{term} {key} {meaning}".casefold():
                table.insert("", "end", iid=str(i), values=(term, page))
        matches = table.get_children()
        if matches:
            table.selection_set(matches[0])
        else:
            note.set("No matching entries.")
        select()

    table.bind("<<TreeviewSelect>>", select)
    query.trace_add("write", filter_rows)
    filter_rows()


def _label(key):
    for suffix, unit in (("_mm2", "mm²"), ("_mpa", "MPa"), ("_kn", "kN"), ("_mm", "mm"),
                         ("_m", "m"), ("_deg", "degrees"), ("_percent", "%")):
        if key.casefold().endswith(suffix):
            return f"{key[:-len(suffix)].replace('_', ' ').capitalize()} ({unit})"
    return key.replace("_", " ").capitalize()


def calculate_annex(annex, checks, choices, labels, integers, required_overrides, operation, fields, evidence=""):
    """Evaluate an Annex A rule and preserve its inputs and exact source anchor.

    [REF docs/source/components/ui/nbc105_reference.py.md]
    """
    title, page, _ = checks[operation]
    spec = annex_operation_input_spec(annex, operation)
    inputs = {}
    for key in spec["template"]:
        raw = fields.get(key, "").strip()
        if not raw:
            if key in spec["required"] or key in required_overrides:
                raise ValueError(f"Enter {labels.get(key, _label(key))}.")
            continue
        try:
            if key in choices:
                value = choices[key][raw]
            elif key in integers:
                value = int(raw)
            else:
                value = float(raw)
                if not isfinite(value):
                    raise ValueError("nonfinite input")
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Enter a valid value for {labels.get(key, _label(key))}.") from exc
        inputs[key] = value
    result = run_annex_operation(annex, operation, inputs)
    return {**result, "review": title, "printed_page": page, "source_url": source_url(page),
            "inputs": {**spec["template"], **inputs}, "project_evidence": evidence.strip() or None}


def _summary(value, indent=""):
    if isinstance(value, dict):
        return "\n".join(f"{indent}{_label(key)}  {_summary(item, indent + '    ')}"
                         for key, item in value.items() if key != "scope")
    if type(value) is bool:
        return "Yes" if value else "No"
    if value is None:
        return "Not available"
    if isinstance(value, float):
        return format(value, ",.7g")
    if isinstance(value, list):
        return ", ".join(item.replace("_", " ").lower() for item in value) if value else "None"
    return str(value)


def _annex_form(panel, annex, checks, choices, labels, required_overrides, evaluate):
    operations = {check[0]: key for key, check in checks.items()}
    choice = ttk.Combobox(panel, values=tuple(operations), state="readonly", width=51)
    choice.pack(anchor="w")
    note = StringVar(panel)
    ttk.Label(panel, textvariable=note, wraplength=865).pack(anchor="w", pady=7)
    grid = ttk.Frame(panel)
    grid.pack(fill="x")
    evidence_row = ttk.Frame(panel)
    evidence_row.pack(fill="x", pady=(9, 1))
    evidence = StringVar(panel)
    ttk.Label(evidence_row, text="Project evidence reference").pack(side="left")
    ttk.Entry(evidence_row, textvariable=evidence).pack(side="left", fill="x", expand=True, padx=7)
    caption = ttk.Frame(panel)
    caption.pack(fill="x", pady=5)
    output = ScrolledText(panel, height=10, wrap="word", state="disabled")
    output.pack(fill="both", expand=True)
    fields, cache = {}, {}
    active = None
    latest = None

    def show(message, receipt=None):
        nonlocal latest
        latest = receipt
        output.configure(state="normal")
        output.delete("1.0", "end")
        output.insert("1.0", message)
        output.configure(state="disabled")
        save.configure(state="normal" if receipt else "disabled")

    def reset(*_):
        status.set("")
        show("")

    def switch(_event=None):
        nonlocal active
        if active is not None:
            cache[active] = {name: value.get() for name, value in fields.items()}
        active = operations[choice.get()]
        for child in grid.winfo_children():
            child.destroy()
        fields.clear()
        note.set(checks[active][2])
        schema = annex_operation_input_spec(annex, active)
        for i, key in enumerate(schema["template"]):
            row, column = divmod(i, 2)
            label = labels.get(key, _label(key))
            if key not in schema["required"] and key not in required_overrides:
                label += " (if applicable)"
            ttk.Label(grid, text=label).grid(row=row, column=column * 2, sticky="w", padx=(0, 8), pady=4)
            field = StringVar(panel, value=cache.get(active, {}).get(key, ""))
            widget = (ttk.Combobox(grid, textvariable=field, values=tuple(choices[key]), state="readonly", width=10)
                      if key in choices else ttk.Entry(grid, textvariable=field, width=12))
            widget.grid(row=row, column=column * 2 + 1, sticky="w", padx=(0, 24), pady=4)
            field.trace_add("write", reset)
            fields[key] = field
        reset()

    def check():
        try:
            receipt = evaluate(active, {key: value.get() for key, value in fields.items()}, evidence.get())
        except (ValueError, OverflowError) as exc:
            show(str(exc))
            return
        result = receipt["result"]
        summary = _summary(result) if isinstance(result, dict) else f"Result  {_summary(result)}"
        show(f"{receipt['review']}\nPrinted page {receipt['printed_page']}\n\n{summary}", receipt)

    def save_review():
        path = filedialog.asksaveasfilename(parent=panel, title=f"Save Annex {annex} review", defaultextension=".json",
                                            filetypes=[("JSON review", "*.json")], initialfile=f"NBC105_Annex_{annex}_Review.json")
        if path:
            try:
                atomic_json(Path(path), latest)
            except OSError as exc:
                status.set(f"Could not save the review. {exc}")
            else:
                status.set("Review saved with inputs, results and source.")

    status = StringVar(panel)
    ttk.Button(caption, text="Calculate", command=check).pack(side="left")
    ttk.Button(caption, text="Open code page", command=lambda: open_source(checks[active][1])
               ).pack(side="left", padx=6)
    save = ttk.Button(caption, text="Save review JSON", command=save_review, state="disabled")
    save.pack(side="left")
    ttk.Label(caption, textvariable=status).pack(side="left", padx=7)
    ttk.Label(panel, text="Reference calculations. Member design and drawing verification require project evidence."
              ).pack(anchor="w", pady=(5, 0))
    choice.bind("<<ComboboxSelected>>", switch)
    evidence.trace_add("write", reset)
    choice.current(0)
    switch()


def open_annex_review(parent, *, annex, title, checks, references, choices, labels, required_overrides, evaluate):
    """Open a source-linked structural detailing review. [REF docs/source/components/ui/nbc105_reference.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(title)
    window.geometry("1080x670")
    window.minsize(930, 555)
    book = ttk.Notebook(window, padding=8)
    book.pack(fill="both", expand=True)
    form = ttk.Frame(book, padding=12)
    reference = ttk.Frame(book, padding=12)
    book.add(form, text="Calculations")
    book.add(reference, text="Code reference")
    _annex_form(form, annex, checks, choices, labels, required_overrides, evaluate)
    reference_table(reference, references, f"Annex {annex} clause and topic")
    return window
