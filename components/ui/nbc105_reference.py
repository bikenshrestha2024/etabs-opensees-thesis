"""Shared NBC reference search and page links. [REF docs/source/components/ui/nbc105_reference.py.md]"""
from __future__ import annotations

import webbrowser
from tkinter import StringVar, ttk

from components.nbc105.constants import NBC105_2025_SOURCE, PRINTED_PAGE_OFFSET


def source_url(page: int) -> str:
    """Map printed pp. 1–16 to the government PDF.

    [REF docs/source/components/ui/nbc105_reference.py.md]
    """
    if type(page) is not int or not 1 <= page <= 16:
        raise ValueError("Reference page is outside printed pages 1–16.")
    return f"{NBC105_2025_SOURCE}#page={page + PRINTED_PAGE_OFFSET}"


def open_source(page: int):
    """Open the government PDF at the printed page. [REF docs/source/components/ui/nbc105_reference.py.md]"""
    webbrowser.open(source_url(page))


def reference_table(panel, rows, term_label):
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
            open_source(rows[int(selection[0])][3])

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
