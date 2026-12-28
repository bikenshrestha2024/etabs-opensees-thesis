"""Read the indexed member checks for completed Depth650 windows.
[REF docs/source/components/ui/member_checks.py.md]
"""
import csv
import hashlib
import io
import math
from collections import Counter
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from components.validation import report_folder

DATA = "STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/MEMBER_CHECKS/MemberChecks.csv"
TITLES = {"OVER": "OVER LIMIT", "REVIEW": "Above reference", "NO DATA": "Missing data",
          "WITHIN": "Within limit", "N/A": "Not installed"}
ORDER = tuple(TITLES)
FIELDS = dict(layout=("Case", 52), earthquake=("Earthquake", 108), direction=("Dir", 44), part=("Part", 46),
              member=("Member", 115), status=("Result", 145), ratio=("D/C", 80), storey=("Storey", 65),
              object=("Object / pier / device", 220), check=("Governing check", 208), time_s=("Record s", 85),
              demand=("Demand", 98), capacity=("Limit / ref.", 98), unit=("Unit", 164), role=("Basis", 98))
FILTERS = dict(member=("Member", 15), layout=("Layout", 5), earthquake=("Earthquake", 14),
               direction=("Dir", 5), status=("Result", 16), role=("Basis", 12))


def _indexed(roots, identities):
    for root in roots:
        path = root / DATA
        if not path.is_file():
            continue
        raw = path.read_bytes()
        if report_folder.index_rows(root).get(DATA, {}).get("sha256") != hashlib.sha256(raw).hexdigest():
            raise ValueError("Member table differs from the report index. Refresh after publication.")
        rows = []
        for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            if row["layout"] not in identities or identities[row["layout"]] != row["model_sha256"]:
                continue
            if not row["source"] or not row["run"] or row["status"] not in TITLES:
                raise ValueError("Incomplete source or check status.")
            if row["status"] not in ("NO DATA", "N/A"):
                r = float(row["ratio"])
                if not math.isfinite(r) or r < 0 or (r > 1) != (row["status"] in ("OVER", "REVIEW")):
                    raise ValueError("Inconsistent ratio or status.")
                if row["status"] == "OVER" and row["role"] != "Screen":
                    raise ValueError("A comparison cannot establish a failed screen.")
            rows.append(row)
        return sorted(rows, key=lambda r: (ORDER.index(r["status"]), -float(r["ratio"] or 0),
                                           r["layout"], r["earthquake"], r["direction"], int(r["part"])))
    raise ValueError("Awaiting the indexed member report for this study.")


def _values(row):
    def display(key):
        val = row[key]
        if key == "status":
            if val == "WITHIN" and row["role"] == "Comparison":
                return "Within reference"
            return TITLES[val]
        if val and key in ("demand", "capacity", "ratio", "time_s"):
            return f"{float(val):,.6g}"
        return val or "—"
    return tuple(display(key) for key in FIELDS)


class Panel:
    """Filter project screens and reference comparisons in Studio. [REF docs/source/components/ui/member_checks.py.md]"""

    def __init__(self, parent, cases):
        self.frame, self.cases = parent, cases
        self.data, self.source, self.controls = [], None, {}
        top = ttk.Frame(parent)
        top.pack(fill="x")
        for key, (label, width) in FILTERS.items():
            ttk.Label(top, text=label).pack(side="left", padx=(4, 2))
            box = ttk.Combobox(top, width=width, state="readonly", values=("All",))
            box.pack(side="left")
            box.set("All")
            box.bind("<<ComboboxSelected>>", self._filter)
            self.controls[key] = box
        ttk.Button(top, text="All windows", command=self._reset).pack(side="left", padx=6)
        ttk.Button(top, text="Refresh", command=lambda: self.load(self.source)).pack(side="left")
        ttk.Label(parent, text="P36 completed windows   ·   One controlling location per check   ·   D/C above 1 exceeds the stated basis."
                  "   Comparisons need review. Passing a screen alone does not approve a section.").pack(anchor="w")
        self.counts = tk.StringVar(parent)
        self.note = tk.StringVar(parent)
        ttk.Label(parent, textvariable=self.counts, foreground="#145769").pack(anchor="w")
        detail = ttk.Label(parent, textvariable=self.note, justify="left", wraplength=1080)
        detail.pack(side="bottom", anchor="w", fill="x", pady=3)
        parent.bind("<Configure>", lambda e: detail.configure(wraplength=max(320, e.width - 28)), add="+")
        grid = ttk.Frame(parent)
        grid.pack(expand=True, fill="both")
        grid.rowconfigure(0, weight=1)
        grid.columnconfigure(0, weight=1)
        self.table = t = ttk.Treeview(grid, columns=tuple(FIELDS), show="headings", height=6, selectmode="browse")
        for key, (label, width) in FIELDS.items():
            t.heading(key, text=label)
            t.column(key, width=width, stretch=False, anchor="w" if width >= 100 else "center")
        for tag, colors in {"OVER": ("#fce2e2", "#941818"), "REVIEW": ("#fff0cf", "#834305"),
                            "WITHIN": ("#dff4ec", "#155946"), "NO DATA": ("#eee7ff", "#573186"),
                            "N/A": ("#eef2f6", "#495468"), "comparison": ("#ecf3fc", "#274871")}.items():
            t.tag_configure(tag, background=colors[0], foreground=colors[1])
        vert = ttk.Scrollbar(grid, orient="vertical", command=t.yview)
        horiz = ttk.Scrollbar(grid, orient="horizontal", command=t.xview)
        t.configure(xscrollcommand=horiz.set, yscrollcommand=vert.set)
        t.grid(row=0, column=0, sticky="nsew")
        vert.grid(row=0, column=1, sticky="ns")
        horiz.grid(row=1, column=0, sticky="ew")
        t.bind("<<TreeviewSelect>>", self._show)

    def load(self, source):
        """Read only matching model digests, optionally one exact run. [REF docs/source/components/ui/member_checks.py.md]"""
        self.source, self.data = source, []
        try:
            cases = self.cases()
            ids = {name: digest for name, _, digest in cases}
            roots = [Path(root).parent / "REPORTS" for _, root, _ in cases]
            roots.append(Path(__file__).resolve().parents[2] / "REPORTS")
            data = _indexed(dict.fromkeys(roots), ids)
            self.data = [r for r in data if source is None or r["run"] == source]
            for key, box in self.controls.items():
                box["values"] = ("All", *sorted({self._choice(r, key) for r in self.data}))
                if box.get() not in box["values"] or source is not None:
                    box.set("All")
            self._filter()
        except (OSError, ValueError, KeyError, csv.Error, TypeError) as exc:
            self.data = []
            self._filter()
            self.note.set(f"Cannot verify member checks. {exc}")

    def _reset(self):
        for box in self.controls.values():
            box.set("All")
        self.load(None)

    @staticmethod
    def _choice(row, key):
        if key == "status":
            return "Within reference" if row[key] == "WITHIN" and row["role"] == "Comparison" else TITLES[row[key]]
        return row[key]

    def _filter(self, event=None):
        self.table.delete(*self.table.get_children())
        self.note.set("")
        active = {k: b.get() for k, b in self.controls.items() if b.get() != "All"}
        found, windows = Counter(), set()
        for n, row in enumerate(self.data):
            if any(self._choice(row, k) != v for k, v in active.items()):
                continue
            status = row["status"]
            found[status] += 1
            windows.add(row["run"])
            tag = "comparison" if status == "WITHIN" and row["role"] == "Comparison" else status
            self.table.insert("", "end", iid=str(n), values=_values(row), tags=(tag,))
        self.counts.set(f"{len(windows)} windows   ·   {sum(found.values())} rows   ·   {found['OVER']} over limit"
                        f"   ·   {found['REVIEW']} above reference   ·   {found['NO DATA']} missing   ·   "
                        f"{found['WITHIN']} within stated basis   ·   {found['N/A']} absent")
        items = self.table.get_children()
        if items:
            self.table.selection_set(items[0])
            self.table.yview_moveto(0)
            self._show()
        elif self.data:
            self.note.set("No records match these filters.")
        else:
            self.note.set("No verified checks for this selection yet. Running and unreviewed windows have no verdict.")

    def _show(self, event=None):
        selected = self.table.selection()
        if selected:
            r = self.data[int(selected[0])]
            self.note.set("   ·   ".join(s for s in (r["basis"], r["remark"], r["run"]) if s))
