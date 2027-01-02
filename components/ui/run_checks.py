"""Every member check of all finished runs in one table, with filters for each column and the clause of each check.

The tabs "Interaction and joints" and "Dampers" of the run form are this table with another start group. It reads ``Checks.csv``, which the publisher
renews after every finished run, and starts nothing. A D/C ratio of 1.00 is the limit.
[REF docs/source/components/ui/run_checks.py.md] [REF docs/validation/20261231_FINAL_RUNS/README.md]
"""
from __future__ import annotations

import csv
import json

from components.ui import size_results, table_filters
from components.validation import check_sources

COLUMNS = {"Layout": 54, "Earthquake": 92, "Direction": 66, "Part": 40, "Bars": 72, "Member": 108, "Check": 270, "D/C": 82, "Result": 100, "Storey": 52, "Element": 130, "Code or source": 480}
FILTERS = "Layout", "Earthquake", "Direction", "Bars", "Member", "Check", "Storey", "Result"
GROUPS = {
    "Interaction and joints": ("both_axes_use", "axial_use", "joint_shear", "wall_core", "wall_shear_pier", "plate_use", "plate_strain"),
    "Dampers": ("damper_force", "damper_stroke"),
    "Published references": (),
    "All members": (),
}
WORDS = {"Interaction and joints": "Axial force with bending, joints, and the walls with their steel plates", "Dampers": "Force and stroke with their margins", "All members": "Every check"}
WORDS["Published references"] = "References from individual run pages"


def _responses(data):
    """A duplicate run cannot identify which reinforcement schedule was used."""
    runs = {}
    for row in data.get("Response", ()):
        key = row.get("run")
        if key:
            runs[key] = row if key not in runs else None
    return runs


def _bars(run, row):
    if not run or any(str(run.get(k)) != str(row[k]) for k in ("layout", "event", "direction", "part")):
        return "—"
    return size_results.bar_name((run.get("bars") or "").strip())


def rows(data):
    """One row per check and run, the highest ratio first. [REF docs/source/components/ui/run_checks.py.md]"""
    out = []
    runs = _responses(data)
    for r in data["Checks"]:
        use = size_results._ratio(r)
        out.append({"key": r["check"], "run": r["run"], "use": -1 if use is None else use, "Layout": r["layout"], "Earthquake": r["event"], "Direction": r["direction"], "Part": r["part"],
                    "Bars": _bars(runs.get(r["run"]), r), "Member": r["member"], "Check": size_results.PLAIN.get(r["check"], r["compared"]),
                    "D/C": "—" if use is None else f"{use:.5f}" if abs(use - 1) < 0.005 else f"{use:.2f}",
                    "Result": "Open" if use is None else "FAIL" if use > 1 else "PASS", "Storey": r["storey"], "Element": r["place"],
                    "Code or source": check_sources.short(r["check"]) if r["check"] in check_sources.SOURCES else ""})
    return sorted(out, key=lambda r: -r["use"])


def _pages(source):
    if source.name == "Sizes":
        return source.parent / "Runs"
    local = source.parent / "Site" / "docs/validation/20261231_FINAL_RUNS/QuickResults/Runs"
    return local if local.is_dir() else size_results.FOLDER.parent / "Runs"


def _references(data, folder):
    """Join individual published side values by run, motion, interval and part. Never add them to governing checks."""
    runs = _responses(data)
    indexes = {}
    for r in data["Checks"]:
        indexes.setdefault(r["run"], {})[r["check"]] = size_results._ratio(r)
    found = {}
    for file in folder.glob("*/Values.json"):
        try:
            v = json.loads(file.read_bytes())
            key = f"OutriggerBeamsT3_{v['layout']}_{v['event'].replace(' ', '-')}_{v['direction']}_ULS_{v['part']}"
            run = runs.get(key)
            if not run or v["full_record"] is not False or any(str(v[k]) != str(run[k]) for k in ("layout", "event", "direction", "part")):
                continue
            if any(float(v[k]) != float(run[k]) for k in ("start_s", "length_s")):
                continue
            if key in found:
                found[key] = []  # conflicting editions cannot be distinguished
                continue
            with (file.parent / "Checks.csv").open(encoding="utf-8-sig", newline="") as stream:
                page = list(csv.DictReader(stream))
            # Some page comparisons (e.g. residual wall shear) now also
            # govern the summary. Match shared ratios at CSV precision.
            index = indexes.get(key, {})
            shared = [r for r in page if r["check"] in index]
            if not shared or len({r["check"] for r in page}) != len(page):
                continue
            if any(index[r["check"]] is None or size_results._ratio(r) is None or
                   abs(index[r["check"]] - float(r["use"])) > 0.00000501 for r in shared):
                continue
            entries = []
            for row in page:
                if row["counts"] != "side value" or row["check"] in index:
                    continue
                use = size_results._ratio(row)
                entries.append({"reference": True, "key": row["check"], "run": key, "use": -1 if use is None else use,
                                "Layout": v["layout"], "Earthquake": v["event"], "Direction": v["direction"], "Part": str(v["part"]),
                                "Bars": _bars(run, v), "Member": row["member_kind"], "Check": row["title"], "D/C": "—" if use is None else f"{use:.5f}",
                                "Result": "Open" if use is None else "Review >1" if use > 1 else "Reference",
                                "Storey": row["storey"], "Element": row["member"], "Code or source": row["basis"]})
            found[key] = entries
        except (OSError, KeyError, TypeError, AttributeError, ValueError, csv.Error):
            continue
    return sorted((r for entries in found.values() for r in entries), key=lambda r: -r["use"])


def explain(name, found):
    """What the group "Interaction and joints" means, in plain words and with its highest values. [REF docs/source/components/ui/run_checks.py.md]"""
    if name != "Interaction and joints":
        return ""
    top = lambda key: next((f"highest {r['use']:.2f}" for r in found if r["key"] == key and r["use"] >= 0), "no value")
    above = sum(r["Result"] == "Review >1" for r in found)
    return ("Interaction: a column or wall carries axial force and bending at the same time. D/C compares both together with the strength of the section.   "
            f"Joint: the block where a beam crosses a column. D/C compares the shear in this block with its strength ({top('joint_shear')}).\n"
            f"{above} yellow row{'s' * (above != 1)} \"Review >1\": no failure. The steel plate in the wall begins to yield there. NLTHA allows yielding, and then the strain of the plate decides. "
            f"That check passes ({top('plate_strain')} of its limit)." if above else
            "Interaction: a column or wall carries axial force and bending at the same time. D/C compares both together with the strength of the section.   "
            f"Joint: the block where a beam crosses a column. D/C compares the shear in this block with its strength ({top('joint_shear')}).")


def group(found, name):
    """The rows of one group of checks. The deciding checks stand before the comparisons. [REF docs/source/components/ui/run_checks.py.md]"""
    mine = [r for r in found if (bool(r.get("reference")) == (name == "Published references")
                                 or name == "Interaction and joints" and r["key"] == "plate_use")
            and (not GROUPS[name] or r["key"] in GROUPS[name])]
    return sorted(mine, key=lambda r: bool(r.get("reference")))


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
        self.words = ttk.Label(box, foreground="#0b5563", wraplength=1440, justify="left")
        self.words.pack(fill="x", pady=(0, 4))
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
        self.grid.tag_configure("review", background="#fff0cc", foreground="#784000")
        self.grid.tag_configure("odd", background="#edf5f8")
        self.grid.bind("<<TreeviewSelect>>", lambda e: self.describe())
        self.grid.bind("<Double-1>", lambda e: self.grid.identify_row(e.y) and self.checks())
        box.bind("<Map>", lambda e: self.open())

    def open(self):
        """Read the table when the tab is seen, and again when a run was added. [REF docs/source/components/ui/run_checks.py.md]"""
        file = size_results.folder(self.outputs) / "Checks.csv"
        published = _pages(file.parent)
        response = file.with_name("Response.csv")
        stamp = tuple((p, p.stat().st_mtime_ns if p.exists() else 0) for p in (file, response, published))
        if stamp != self.seen:
            data = size_results.read(file.parent)
            self.total = len(data["Response"])
            self.rows = sorted(rows(data) + _references(data, published), key=lambda r: -r["use"])
            self.seen = stamp
            self.fill()

    def refresh(self):
        """Look for a newly finished run while the tab is on the screen. [REF docs/source/components/ui/run_checks.py.md]"""
        if self.box.winfo_ismapped():
            self.open()

    def fill(self):
        """Show the rows that fit the group and the filters. [REF docs/source/components/ui/run_checks.py.md]"""
        mine = group(self.rows, self.show.get())
        self.words.configure(text=explain(self.show.get(), mine))
        self.filters.offer(mine)
        self.drawn = self.filters.keep(mine)
        self.grid.delete(*self.grid.get_children())
        for k, r in enumerate(self.drawn):
            tag = {"FAIL": "FAIL", "Review >1": "review", "Open": "review"}.get(r["Result"])
            self.grid.insert("", "end", iid=str(k), values=[r[c] for c in COLUMNS], tags=(tag,) if tag else ("odd",) if k % 2 else ())
        over, runs = sum(r["Result"] == "FAIL" for r in self.drawn), len({r["run"] for r in self.drawn})
        review = sum(r["Result"] == "Review >1" for r in self.drawn)
        gaps = sum(r["Result"] == "Open" for r in self.drawn)
        counts = f"{len(self.drawn)} of {len(mine)} rows in {runs} runs · {over} failures · {review} references above 1 · {gaps} open"
        if self.show.get() in ("Interaction and joints", "Published references"):
            counts += f" · Reference pages for {len({r['run'] for r in mine if r.get('reference')})}/{self.total} runs"
        self.count.configure(text=counts, foreground="#b42318" if over else "#865600" if review or gaps else "#09576b")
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
        if row and row.get("reference"):
            self.source.configure(text="Reference comparison only. " + (row["Code or source"] or "Basis missing"))
        else:
            self.source.configure(text=check_sources.text(row["key"]) if row and row["key"] in check_sources.SOURCES else "")

    def checks(self):
        """Open every check of the run of the marked row. [REF docs/source/components/ui/run_checks.py.md]"""
        run = self.chosen()
        if run and self.opener:
            self.opener(run)
