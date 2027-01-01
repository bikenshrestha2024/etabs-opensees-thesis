"""Every member check of all finished runs in one table, with filters for each column and the clause of each check.

The tabs "Interaction and joints" and "Dampers" of the run form are this table with another start group. It reads ``Checks.csv``, which the publisher
renews after every finished run, and starts nothing. A D/C ratio of 1.00 is the limit.
[REF docs/source/components/ui/run_checks.py.md] [REF docs/validation/20261231_FINAL_RUNS/README.md]
"""
from __future__ import annotations

from components.ui import size_results, table_filters
from components.validation import check_sources

COLUMNS = {"Layout": 54, "Earthquake": 92, "Direction": 66, "Part": 40, "Member": 108, "Check": 270, "D/C": 52, "Result": 54, "Storey": 52, "Element": 130, "Code or source": 480}
FILTERS = "Layout", "Earthquake", "Direction", "Member", "Check", "Storey", "Result"
GROUPS = {
    "Interaction and joints": ("both_axes_use", "axial_use", "joint_shear", "wall_core", "wall_shear_pier", "plate_use", "plate_strain"),
    "Dampers": ("damper_force", "damper_stroke"),
    "All members": (),
}
WORDS = {"Interaction and joints": "Axial force with bending, joints, and the walls with their steel plates", "Dampers": "Force and stroke with their margins", "All members": "Every check"}


def rows(data):
    """One row per check and run, the highest ratio first. [REF docs/source/components/ui/run_checks.py.md]"""
    out = []
    for r in data["Checks"]:
        use = size_results.number(r["use"])
        out.append({"key": r["check"], "run": r["run"], "use": -1 if use is None else use, "Layout": r["layout"], "Earthquake": r["event"], "Direction": r["direction"], "Part": r["part"],
                    "Member": r["member"], "Check": size_results.PLAIN.get(r["check"], r["compared"]), "D/C": "—" if use is None else f"{use:.2f}",
                    "Result": "—" if use is None else "FAIL" if use > 1 else "PASS", "Storey": r["storey"], "Element": r["place"],
                    "Code or source": check_sources.short(r["check"]) if r["check"] in check_sources.SOURCES else ""})
    return sorted(out, key=lambda r: -r["use"])


def group(found, name):
    """The rows of one group of checks. [REF docs/source/components/ui/run_checks.py.md]"""
    return [r for r in found if not GROUPS[name] or r["key"] in GROUPS[name]]


class RunChecks:
    """Group, filters, table and the full source of the marked check. [REF docs/source/components/ui/run_checks.py.md]"""

    def __init__(self, book, outputs, start, earlier=None):
        import tkinter as tk
        from tkinter import ttk

        self.outputs, self.rows, self.seen, self.opener, self.drawn = outputs, [], None, None, []
        self.box = box = ttk.Frame(book, name=f"run_checks_{start.split()[0].lower()}", padding=(0, 6))
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=(2, 4))
        self.show = tk.StringVar(box, start)
        ttk.Label(bar, text="Show").pack(side="left", padx=(0, 3))
        pick = ttk.Combobox(bar, textvariable=self.show, values=tuple(GROUPS), state="readonly", width=22)
        pick.pack(side="left", padx=(0, 9))
        pick.bind("<<ComboboxSelected>>", lambda e: self.fill())
        if earlier:                                                            # (words of the button, what it opens)
            ttk.Button(bar, text=earlier[0], command=earlier[1]).pack(side="right")
        ttk.Button(bar, text="All checks of this run", command=self.checks).pack(side="right", padx=4)
        self.count = ttk.Label(bar, foreground="#09576b")
        self.count.pack(side="left")
        self.filters = table_filters.Filters(box, FILTERS, self.fill)
        self.filters.box.pack(fill="x", pady=(0, 4))
        self.source = ttk.Label(box, foreground="#09576b", wraplength=1400, justify="left")
        self.source.pack(side="bottom", fill="x", pady=(4, 0))
        frame = ttk.Frame(box)
        frame.pack(fill="both", expand=True)
        self.grid = ttk.Treeview(frame, columns=tuple(COLUMNS), show="headings", height=18, selectmode="browse")
        for name, width in COLUMNS.items():
            words = name in ("Member", "Check", "Element", "Code or source")
            self.grid.heading(name, text=name, anchor="w" if words else "center")
            self.grid.column(name, width=width, minwidth=width, anchor="w" if words else "center", stretch=name == "Code or source")
        for way, side, fill, view in (("horizontal", "bottom", "x", self.grid.xview), ("vertical", "right", "y", self.grid.yview)):
            scroll = ttk.Scrollbar(frame, orient=way, command=view)
            scroll.pack(side=side, fill=fill)
            self.grid.configure(**{fill + "scrollcommand": scroll.set})
        self.grid.pack(fill="both", expand=True)
        self.grid.tag_configure("FAIL", background="#fbd9d4", foreground="#782717")
        self.grid.tag_configure("odd", background="#edf5f8")
        self.grid.bind("<<TreeviewSelect>>", lambda e: self.describe())
        self.grid.bind("<Double-1>", lambda e: self.grid.identify_row(e.y) and self.checks())
        box.bind("<Map>", lambda e: self.open())

    def open(self):
        """Read the table when the tab is seen, and again when a run was added. [REF docs/source/components/ui/run_checks.py.md]"""
        file = size_results.folder(self.outputs) / "Checks.csv"
        stamp = file, file.stat().st_mtime_ns if file.is_file() else 0
        if stamp != self.seen:
            self.seen, self.rows = stamp, rows(size_results.read(file.parent))
            self.fill()

    def refresh(self):
        """Look for a newly finished run while the tab is on the screen. [REF docs/source/components/ui/run_checks.py.md]"""
        if self.box.winfo_ismapped():
            self.open()

    def fill(self):
        """Show the rows that fit the group and the filters. [REF docs/source/components/ui/run_checks.py.md]"""
        mine = group(self.rows, self.show.get())
        self.filters.offer(mine)
        self.drawn = self.filters.keep(mine)
        self.grid.delete(*self.grid.get_children())
        for k, r in enumerate(self.drawn):
            self.grid.insert("", "end", iid=str(k), values=[r[c] for c in COLUMNS], tags=("FAIL",) if r["Result"] == "FAIL" else ("odd",) if k % 2 else ())
        over, runs = sum(r["Result"] == "FAIL" for r in self.drawn), len({r["run"] for r in self.drawn})
        self.count.configure(text=f"{WORDS[self.show.get()]}   ·   {len(self.drawn)} of {len(mine)} checks in {runs} finished runs   ·   {over or 'none'} over 1.00" if self.drawn else
                             "No finished run fits these filters.", foreground="#b42318" if over else "#09576b")
        if self.drawn:
            self.grid.selection_set("0")
        self.describe()

    def _marked(self):
        picked = self.grid.selection()
        return self.drawn[int(picked[0])] if picked else None

    def chosen(self):
        """The run of the marked row, or None. [REF docs/source/components/ui/run_checks.py.md]"""
        row = self._marked()
        return row and row["run"]

    def describe(self):
        """The limit, the clause and the documents of the marked check. [REF docs/source/components/ui/run_checks.py.md]"""
        row = self._marked()
        self.source.configure(text=check_sources.text(row["key"]) if row and row["key"] in check_sources.SOURCES else "")

    def checks(self):
        """Open every check of the run of the marked row. [REF docs/source/components/ui/run_checks.py.md]"""
        run = self.chosen()
        if run and self.opener:
            self.opener(run)
