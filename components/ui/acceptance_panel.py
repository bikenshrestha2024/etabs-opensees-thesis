"""Read-only acceptance evidence for Form 46. [REF docs/source/components/ui/acceptance_panel.py.md]"""
from __future__ import annotations

import math
import os
from queue import Empty, SimpleQueue
from threading import Thread
import tkinter as tk
from tkinter import ttk

from components.ui import table_filters


def _load():
    from components.ui.acceptance46 import tables
    return tables()


def _report(ext):
    from components.ui.acceptance46 import report
    return report(ext)


def _read(out):
    # No Tk or monitor calls from the background reader.
    try:
        tables = _load()
        if not tables.get("Decision"):
            raise ValueError("No published decision rows.")
        out.put((tables, ""))
    except (OSError, ImportError, KeyError, ValueError, TypeError, RuntimeError, IndexError) as exc:
        out.put(({}, f"Evidence unavailable. {exc}"))


def _cell(value, *, exact=False):
    if value is None or value == "":
        return "—"
    if isinstance(value, float):
        if not math.isfinite(value):
            return "Unavailable"
        return str(value) if exact else f"{value:.10g}"
    return str(value)


def _heading(key):
    # The detailing table's legacy column is built from member_details.DESIGN.
    return "Paired ID" if key == "Latest ID" else key


def _review_row(source, fields):
    # Treat the published project screen and the independent comparisons separately.
    row = {k: source.get(k) for k in fields}
    row["Project check"] = "Pending"
    flags = known = 0
    partial = (row.get("Evidence") == "Quick summary only" or
               str(row.get("Section review", "")).lower().startswith("pending"))
    for key in fields:
        if key.endswith("D/C"):
            try:
                ratio = float(row.get(key))
            except (ValueError, TypeError):
                ratio = math.nan
            if not math.isfinite(ratio):
                if key == "FVD force D/C" and row.get("Layout") in ("M0", "M1", "M3", "M5"):
                    row[key] = "Absent"
                else:
                    row[key] = "Pending"
                    if key != "Project D/C":
                        partial = True
            elif key == "Project D/C":
                row["Project check"] = "Above limit" if ratio > 1 else "Within limit"
            else:
                known += 1
                flags += ratio > 1
        elif key in ("RC pier", "Plate pier", "Opening", "Section review") and not row.get(key):
            row[key] = "Pending"
    row["Refs > 1"] = "Pending" if not known else f"{flags} (partial)" if partial else str(flags)
    return row, flags, partial or not known or row["Project check"] == "Pending"


def _ratio_cell(value):
    try:
        number = float(value)
    except (ValueError, TypeError):
        return _cell(value)
    rounded = f"{number:.5f}"
    # A rounded 1.00000 must never hide which side of the limit was reached.
    if (rounded == "1.00000" and number != 1) or (rounded == "0.00000" and number != 0):
        return _cell(value, exact=True)
    return rounded


def _over(row):
    for key, value in row.items():
        if key.endswith("D/C") or key.startswith(("Tight t at", "Origin index at", "Shear / 0.87")) or key in ("Ratio", "RC ratio", "Plate ratio", "RC before diversion",
                                         "Bound 1.1Fy", "Bound Fy", "Bound 0.9Fy", "Unbraced ratio"):
            try:
                if float(value) > 1:
                    return True
            except (ValueError, TypeError):
                continue
    return False


class AcceptancePanel:
    """Show published results on demand. [REF docs/source/components/ui/acceptance_panel.py.md]"""

    def __init__(self, book):
        self.book = book
        self.tables, self.rows, self.pending, self.timer = {}, [], None, None
        self.box = frame = ttk.Frame(book, padding=7)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(4, weight=1)
        head = ttk.Frame(frame)
        head.grid(row=0, column=0, sticky="ew")
        ttk.Label(head, text="DESIGN OPEN   ·   Short windows only", foreground="#865600",
                  font=("Segoe UI", 12, "bold")).pack(side="left")
        for name, command in (("Word", lambda: self._open("docx")), ("Excel", lambda: self._open("xlsx")),
                              ("Copy row", self._copy), ("Refresh", self.refresh), ("M0 comparison", self._comparison)):
            ttk.Button(head, text=name, command=command).pack(side="right", padx=2)
        ttk.Label(frame, text="Full shear uses the plate alone. Net RC is a separate reference. "
                  "See Plate full shear for the force split. Full records and connections remain open.",
                  foreground="#865600", wraplength=1000).grid(row=1, column=0, sticky="w", pady=4)
        controls = ttk.Frame(frame)
        controls.grid(row=2, column=0, sticky="ew")
        self.filters = {}
        for j, (key, width) in enumerate((("Table", 23), ("Layout", 6), ("Interval", 25), ("Bars", 9))):
            ttk.Label(controls, text=key).grid(row=0, column=2*j, padx=(3, 4))
            combo = ttk.Combobox(controls, state="readonly", width=width)
            combo.grid(row=0, column=2*j+1, sticky="ew")
            combo.bind("<<ComboboxSelected>>", self._filter)
            self.filters[key] = combo
        controls.columnconfigure(1, weight=1)
        controls.columnconfigure(5, weight=1)
        self.table, self.layout, self.interval, self.bars = self.filters.values()
        self.member = ttk.Combobox(head, state="disabled", width=18)
        self.member.set("All")
        self.member.bind("<<ComboboxSelected>>", self._filter)
        ttk.Label(head, text="Member").pack(side="left", padx=(16, 4))
        self.member.pack(side="left")
        self.pages = ttk.Frame(frame)
        self.page = 0
        self.page_note = tk.StringVar(frame)
        ttk.Button(self.pages,text="Previous",command=lambda:self._turn(-1)).pack(side="left")
        ttk.Label(self.pages,textvariable=self.page_note).pack(side="left",padx=5)
        ttk.Button(self.pages,text="Next",command=lambda:self._turn(1)).pack(side="left")
        self.id_label = ttk.Label(self.pages,text="Frame ID")
        self.id_label.pack(side="left",padx=(12,4))
        self.frame_id = tk.StringVar(frame)
        self.frame_id.trace_add("write",lambda *_: self._filter())
        ttk.Entry(self.pages,width=10,textvariable=self.frame_id).pack(side="left")
        ttk.Button(controls, text="Show all", command=self._reset).grid(row=0, column=8, padx=4)
        self.note = tk.StringVar(frame)
        ttk.Label(frame, textvariable=self.note, foreground="#09576b", wraplength=1040).grid(
            row=3, column=0, sticky="w", pady=4)
        grid = ttk.Frame(frame)
        grid.grid(row=4, column=0, sticky="nsew")
        grid.columnconfigure(0, weight=1)
        grid.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(grid, show="headings", selectmode="browse", height=8)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.tag_configure("over", background="#ffedd7", foreground="#833400")
        self.tree.tag_configure("review", background="#fff5d8", foreground="#724706")
        self.tree.tag_configure("alt", background="#ecf5f8")
        self.tree.bind("<<TreeviewSelect>>", self._detail)
        self.tree.bind("<Control-c>", self._copy)
        x = ttk.Scrollbar(grid, orient="horizontal", command=self.tree.xview)
        y = ttk.Scrollbar(grid, orient="vertical", command=self.tree.yview)
        self.tree.configure(xscrollcommand=x.set, yscrollcommand=y.set)
        x.grid(row=1, column=0, sticky="ew")
        y.grid(row=0, column=1, sticky="ns")
        self.detail = tk.Text(grid, height=6, width=40, wrap="word", relief="flat", state="disabled",
                              font=("Segoe UI", 10), padx=6, pady=5)
        self.detail.tag_configure("label", foreground="#09576b", font=("Segoe UI", 10, "bold"))
        bar = ttk.Scrollbar(grid, command=self.detail.yview)
        self.detail.configure(yscrollcommand=bar.set)
        self.detail.grid(row=2, column=0, sticky="ew", pady=(5, 0))
        bar.grid(row=2, column=1, sticky="ns")
        book.add(frame, text="NLTHA acceptance")
        frame.bind("<Destroy>", self._close, add="+")
        book.bind("<<NotebookTabChanged>>", self._selected, add="+")

    def _close(self, event):
        if event.widget is self.box and self.timer is not None:
            self.box.after_cancel(self.timer)
            self.timer = None

    def _selected(self, event=None):
        if not self.tables:
            self.refresh()

    def refresh(self):
        """Reload the active view only. [REF docs/source/components/ui/acceptance_panel.py.md]"""
        if self.pending is not None or self.book.select() != str(self.box):
            return
        self.tables = {}
        self._filter()
        self.note.set("Reading published checks…")
        self.pending = SimpleQueue()
        Thread(target=_read, args=(self.pending,), daemon=True).start()
        self.timer = self.box.after(70, self._finish)

    def _finish(self):
        self.timer = None
        if self.pending is None:
            return
        try:
            self.tables, error = self.pending.get_nowait()
        except Empty:
            self.timer = self.box.after(70, self._finish)
            return
        self.pending = None
        if error:
            self.note.set(error)
            return
        members = ["All", *dict.fromkeys(r["Member"] for r in self.tables.get("Member assessment", []))]
        self.member.configure(values=members)
        if self.member.get() not in members:
            self.member.set("All")
        for key, combo in self.filters.items():
            choices = (list(self.tables) if key == "Table" else
                       ["All", *sorted({str(table_filters.display(key, r[key])) for r in self.tables["Decision"] if r.get(key)})])
            combo.configure(values=choices)
            if combo.get() not in choices:
                combo.set(choices[0])
        self._filter()

    def _reset(self):
        for combo in (self.layout, self.interval, self.bars, self.member):
            combo.set("All")
        self.frame_id.set("")
        self._filter()

    def _turn(self, step):
        self.page = max(0,min(self.page+step,(len(self.rows)-1)//600))
        self._filter(keep_page=True)

    def _filter(self, event=None, *, keep_page=False):
        if not keep_page:
            self.page = 0
        data = self.tables.get(self.table.get(), [])
        options = {k: w.get() for k, w in self.filters.items() if k != "Table" and w.get() != "All"}
        schedule = self.table.get() == "Transfer by schedule"
        summary = self.table.get() == "Building review" or schedule
        from components.ui.matched62 import PROOF_NOTES
        envelope = self.table.get() in PROOF_NOTES or self.table.get() in ("Opening review", "Assessment overview", "Boundary ties",
                                        "Joint layer fit", "Connection studies", "Beam routing", "Routing strength",
                                        "Cage fit", "Plate restraint", "Paired estimates")
        assessment = self.table.get() in ("Member assessment", "Later screens", "Calculation audit")
        fibres = self.table.get() == "Frame fibres"
        field = {"Frame fibres":"ID", "Net RC shear":"Pier", "Diagonal equilibrium":"Beam", "Calculation audit":"Check",
                 "Window stability":"Storey", "Brace cycles":"Brace", "Shear transfer":"Pier",
                 "Plate interaction":"Pier", "Plate full shear":"Pier", "Taylor 20870":"Device", "Cover response":"Beam"}.get(self.table.get())
        paged = field is not None
        if paged:
            self.pages.grid(row=5,column=0,sticky="w",pady=4)
            if self.id_label.cget("text") != field:
                self.id_label.configure(text=field)
                if self.frame_id.get():
                    self.frame_id.set("")
                    return
            if self.frame_id.get().strip():
                options[field] = self.frame_id.get().strip()
        else:
            self.pages.grid_remove()
        by_member = assessment or fibres or self.table.get()=="Native strains"
        self.member.configure(state="readonly" if by_member else "disabled")
        if by_member and self.member.get() != "All":
            options["Member"] = self.member.get()
        detailing = bool(data and "Layouts" in data[0])
        self.layout.configure(state="disabled" if envelope else "readonly")
        for combo in (self.interval, self.bars):
            combo.configure(state="disabled" if envelope or detailing or schedule else "readonly")
        if schedule:
            options = {k: v for k, v in options.items() if k == "Layout"}
        if detailing:
            self.rows = [r for r in data if "Layout" not in options or options["Layout"] in r["Layouts"].split()]
        else:
            self.rows = data if envelope else table_filters.kept(data, options)
        tree = self.tree
        tree.delete(*tree.get_children())
        fields = list(dict.fromkeys(k for r in data for k in r))
        if summary:
            from tkinter import font
            heading = font.nametofont("TkHeadingFont", root=tree)
            body = font.nametofont("TkDefaultFont", root=tree)
            front = ("Layout", "Interval", "Bars", "Schedule", "Windows", "Design", "Project D/C",
                     "Project check", "Refs > 1")
            fields = ([k for k in front if k in fields or k in ("Project check", "Refs > 1")] +
                      [k for k in fields if k not in front])
            reviews = [_review_row(r, fields) for r in self.rows]
            self.rows = [row for row, _, _ in reviews]
        tree.configure(columns=fields)

        def cell(row, key):
            return _ratio_cell(row.get(key)) if summary and key.endswith("D/C") else _cell(table_filters.display(key, row.get(key)))

        for k in fields:
            tree.heading(k, text=_heading(k))
            if summary:
                width = max([heading.measure(k), *(body.measure(v) for v in {cell(r, k) for r in self.rows})])
                tree.column(k, width=max(64, min(440, width + 24)), stretch=False,
                            anchor="e" if k.endswith("D/C") else "w")
            else:
                width = max([len(k), *(len(cell(r, k)) for r in self.rows[:60])])
                tree.column(k, width=min(335, max(84, 8*width+22)), stretch=False)
        count = 0
        start = self.page*600 if paged else 0
        visible = self.rows[start:start+600] if paged else self.rows
        self.page_note.set(f"{start+1 if visible else 0}–{start+len(visible)} of {len(self.rows)}")
        for i, row in enumerate(visible):
            above = _over(row)
            count += above
            review = assessment and row["Status"] not in ("Within screen", "Inside reference", "Absent", "Mapped", "Matches", "Within project limit")
            if summary:
                review = reviews[i][2]
            tree.insert("", "end", iid=str(i), values=[cell(row, k) for k in fields],
                        tags=("over" if above else "review" if review else "alt" if i%2 else "plain",))
        if self.rows:
            tree.selection_set("0")
            tree.focus("0")
            tree.see("0")
            scope = "Filters inactive for this table." if envelope else "Select a row for full details."
            if self.table.get() == "Assessment overview":
                scope = "Reviewed windows combined. Choose Member assessment to filter by member and interval."
            if detailing:
                scope = "Paired detailing. Only the layout filter applies."
            if assessment:
                scope = "D/C = project check. Ratio = separate reference. Yellow rows need evidence."
            if self.table.get() == "Later screens":
                scope = "Project summaries. Check Window verification for available recorder evidence."
            if self.table.get() == "Calculation audit":
                scope = "Matches checks arithmetic only. Blank Project D/C means a separate check. See Finding for limits."
            if self.table.get() in ("New pier checks", "New coupling checks"):
                scope = "Four additional Hector Mine windows. Independent transfer references only."
            if self.table.get() == "Joint layer fit":
                scope = "All rows exceed the spaces for one layer. Check actual placement and bar restraint."
            if self.table.get() == "Connection studies":
                scope = "Hypothetical details only. No changes to the installed schedule."
            if self.table.get() == "Native strains":
                scope = "Compression is positive. Boundary and web use different limits. Select a row for the source."
            if fibres:
                scope = "Current page · Beam rotation about local y. Column bounds use axis envelopes at each end."
            from components.ui.review55 import NOTES
            scope = PROOF_NOTES.get(self.table.get(), NOTES.get(self.table.get(), scope))
            if summary:
                project = sum(r["Project check"] == "Above limit" for r in visible)
                flagged = sum(n for _, n, _ in reviews)
                pending = sum(incomplete for _, _, incomplete in reviews)
                scope = ("Only layout applies. Peaks can come from different motions." if schedule else
                         "Short intervals only. Partial counts cover available references. Each table names what decides above 1.")
                self.note.set(f"{len(visible)} shown   ·   {project} above project limit   ·   "
                              f"{flagged} reference flag{'s' if flagged != 1 else ''}   ·   "
                              f"{pending} partial or pending   ·   {scope}")
            else:
                self.note.set(f"{len(visible)} shown   ·   {count} above reference on screen   ·   {scope}")
        elif self.tables:
            self.note.set("No matching evidence for this selection. Use Show all or select another table.")
        self._detail()

    def _row(self):
        selection = self.tree.selection()
        return self.rows[self.page*600+int(selection[0])] if selection else {}

    def _detail(self, event=None):
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        for key, value in self._row().items():
            self.detail.insert("end", _heading(key) + "    ", "label")
            self.detail.insert("end", _cell(table_filters.display(key, value), exact=True) + "\n")
        self.detail.yview_moveto(0)
        self.detail.configure(state="disabled")

    def _copy(self, event=None):
        row = self._row()
        if row:
            self.box.clipboard_clear()
            self.box.clipboard_append("\t".join(map(_heading, row)) + "\n" + "\t".join(
                _cell(table_filters.display(k, v), exact=True) for k, v in row.items()))
        return "break"

    def _comparison(self):
        from components.ui import matched62
        return matched62.show(self.box)

    def _open(self, ext):
        try:
            from components.ui import matched62
            proof = self.table.get() in matched62.PROOF_NOTES or self.table.get()=="Paired estimates"
            os.startfile(matched62.report(ext) if proof else _report(ext))
        except (OSError, ImportError, KeyError, ValueError, RuntimeError, AttributeError) as exc:
            self.note.set(f"Report unavailable. {exc}")
