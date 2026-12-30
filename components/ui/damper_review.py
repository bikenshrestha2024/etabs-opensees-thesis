"""Damped layouts in the Live trials window. [REF docs/source/components/ui/damper_review.py.md]"""
import csv
import hashlib
import json
import math
import os
from pathlib import Path
from tkinter import font, ttk

from components.ui import plate_comparison, trial_review

_LEVELS = (("M2", "13"), ("M4", "13"), ("M6", "13"), ("M6", "25"))
_LAYOUTS = ("M2", "M4", "M6")
_FAMILIES = ("Beam", "Column", "Joint", "Shear wall", "Steel plate", "Coupling beam", "Brace", "FVD")
_VIEWS = {"Trial 1 · Sizes": "assignment", "Trial 1 · Elastic": "elastic",
          "Trial 1 · Governing": "governing", "P36 · NLTHA": "nonlinear"}
_ERRORS = (OSError, ValueError, KeyError, TypeError, csv.Error)


def _index(folder):
    reports = next(p for p in folder.parents if p.name == "REPORTS")
    entries = {}
    with (reports / "INDEX.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            path = reports / row["file"]
            if path.parent == folder:
                if path.name in entries:
                    raise ValueError(f"Duplicate report entry for {path.name}")
                entries[path.name] = row["sha256"]
    return entries


def _read(folder):
    entries = _index(folder)
    summary = {}
    for row in plate_comparison._verified(folder / "Summary.csv", entries["Summary.csv"]):
        key = row["layout"], (row["level"] or "").removeprefix("S")
        if key in summary or key not in _LEVELS:
            raise ValueError(f"Unexpected or duplicate damper level {key}")
        for field in ("cd", "alpha", "K_kN_m", "windows", "devices", "braces", "force_kN", "travel_mm",
                      "force_check_kN", "travel_check_mm", "speed_m_s", "work_kJ"):
            if row[field] == "" and field in ("speed_m_s", "work_kJ"):
                continue
            x = float(row[field])
            if (not math.isfinite(x) or x < 0 or
                    x == 0 and field in ("cd", "alpha", "K_kN_m", "windows", "devices") or
                    field in ("windows", "devices", "braces") and not x.is_integer()):
                raise ValueError(f"Invalid {field} for {key}")
        summary[key] = row
    if len(summary) != len(_LEVELS):
        raise ValueError("Expected M2 and M4 at 13 and M6 at both 13 and 25")
    if any(float(summary["M6", "13"][k]) != float(summary["M6", "25"][k]) for k in ("cd", "alpha")):
        raise ValueError("M6 requires the same Cd and α at both levels")
    if "Reduced.csv" in entries:
        reduced = {}
        for row in plate_comparison._verified(folder / "Reduced.csv", entries["Reduced.csv"]):
            m = row["layout"]
            if m not in _LAYOUTS or float(row["cd"]) != float(summary[m, "13"]["cd"]):
                continue
            if m in reduced or int(row["runs"]) != 48 or int(row["records"]) != 8:
                raise ValueError("Duplicate or incomplete reduced model results")
            reduced[m] = f"{row['event']} {row['orientation']}"
        if set(reduced) != set(_LAYOUTS):
            raise ValueError("Missing full-motion study")
        for (m, _), item in summary.items():
            item["reduced_driver"] = reduced[m]
    members = {family: {} for family in _FAMILIES}
    for row in plate_comparison._verified(folder / "Members.csv", entries["Members.csv"]):
        family, layout = row["family"], row["layout"]
        if family not in members or layout in members[family] or layout not in _LAYOUTS:
            raise ValueError(f"Unexpected or duplicate member entry for {layout} {family}")
        members[family][layout] = {k: row[k] or "Missing" for k in _VIEWS.values()}
    return [summary[key] for key in _LEVELS], members


def _demand_rows(summary):
    def factored(value, limit):
        x = float(value)
        if x > limit:
            return f"{x:,.2f}  OVER" if round(x, 2) > limit else f">{limit:,.0f}  OVER"
        return f"{x:,.2f}"

    def values(row):
        def peak(key, event, precision=2):
            if not row[key]:
                return "Missing"
            value = f"{float(row[key]):,.{precision}f}"
            return f"{value}  ·  {row[event] or 'Missing'}" if event in row else value

        yield f"{row['devices']} / {row['braces']}"
        yield f"{float(row['cd']):,g}  /  {float(row['alpha']):g}  /  {float(row['K_kN_m']):,.0f}"
        yield row["windows"]
        yield peak("force_kN", "force_event")
        yield factored(row["force_check_kN"], 3000)
        yield peak("travel_mm", "travel_event")
        yield factored(row["travel_check_mm"], 125)
        yield peak("speed_m_s", "speed_event", 4)
        yield peak("work_kJ", "work_event")
        yield row["trial_status"] or "Missing"

    labels = ("Devices / braces", "Cd / α / K (kN/m)", "P36 windows",
              "Peak force (kN) · event", "Factored vs 3,000 kN", "Peak travel (mm) · event",
              "Factored vs ±125 mm", "Terminal speed (m/s)", "Est. dashpot work (kJ)", "Trial at publication")
    yield from zip(labels, *(values(row) for row in summary), strict=True)
    if all("reduced_driver" in r for r in summary):
        yield ("Full record · peak piston speed¹", *(r["reduced_driver"] for r in summary))


def _member_rows(members, view):
    for family, group in members.items():
        yield (family, *(group.get(m, {}).get(view, "Missing") for m in _LAYOUTS))


def _activity(root, rows):
    # Take active status from Studio's existing worker checks. Queue.json can outlive its process.
    active = []
    for case, row in rows:
        state = row["Status"]
        if case not in _LAYOUTS or state in ("Interval done", "Full record"):
            continue
        label = f"{case} {row['Pair']} {row['Dir']} · {state.lower()}"
        if state == "RUNNING":
            if row.get("Time s"):
                label += f" · {row['Time s']} s"
            if row.get("FVD kN") and row.get("Stroke mm"):
                label += f" · partial peaks {row['FVD kN']} kN / {row['Stroke mm']} mm"
        active.append(label)
    try:
        jobs = json.loads((root / "Queue.json").read_bytes())["runs"]
        waiting = {r["layout"] for r in jobs if r["state"] == "WAITING"}
        pending = ", ".join(m for m in _LAYOUTS if m in waiting)
        if pending:
            status = "new starts held" if (root / "PAUSE_STARTS").is_file() else "waiting"
            active.append(f"{status.capitalize()} · {pending}")
    except _ERRORS:
        active.append("Queue unavailable")
    return "Trial 1 common    |    " + ("    |    ".join(active) or "No active damped interval")


def _table(box, headings, height):
    frame = ttk.Frame(box)
    grid = ttk.Treeview(frame, columns=headings, show="headings", height=height, selectmode="browse")
    for heading in headings:
        grid.heading(heading, text=heading)
    for tag, bg, fg in (("over", "#fbd9d4", "#782717"), ("missing", "#fff0cb", "#75400c"),
                        ("stripe", "#ecf4f8", "#163746"), ("plain", "#ffffff", "#163746")):
        grid.tag_configure(tag, background=bg, foreground=fg)
    for side, axis, view in (("bottom", "x", grid.xview), ("right", "y", grid.yview)):
        scroll = ttk.Scrollbar(frame, orient="horizontal" if axis == "x" else "vertical", command=view)
        scroll.pack(side=side, fill=axis)
        grid.configure(**{axis + "scrollcommand": scroll.set})
    grid.pack(fill="both", expand=True)
    return frame, grid


def _fill(grid, rows):
    rows = list(rows)
    grid.delete(*grid.get_children())
    measure = font.nametofont("TkDefaultFont", root=grid).measure
    for i, heading in enumerate(grid["columns"]):
        width = max(measure(v) for v in [heading, *(row[i] for row in rows)]) + 26
        grid.column(heading, width=width, minwidth=width, anchor="center" if i else "w", stretch=bool(i))
    for n, row in enumerate(rows):
        tag = "stripe" if n % 2 else "plain"
        if "Missing" in row:
            tag = "missing"
        if any(v.endswith(" OVER") for v in row):
            tag = "over"
        grid.insert("", "end", values=row, tags=(tag,))
    grid.xview_moveto(0)


class Dampers:
    """Show indexed results without reading any worker history. [REF docs/source/components/ui/damper_review.py.md]"""

    def __init__(self, book, queue):
        self.folder = trial_review._report_root() / "FVD_M246"
        self.book, self.queue = book, queue
        self.rows, self.members = [], {}
        self.box = ttk.Frame(book, padding=6)
        self.loaded = False
        book.bind("<<NotebookTabChanged>>", lambda e: self.follow(self.rows, True), add="+")

    def _build(self):
        bar = ttk.Frame(self.box)
        bar.pack(fill="x")
        for name, ext in (("Word", "docx"), ("Excel", "xlsx")):
            ttk.Button(bar, text=name, command=lambda s=ext: self._open(s)).pack(side="right", padx=3)
        self.live = ttk.Label(bar, foreground="#09576b", wraplength=950)
        self.live.pack(side="left", fill="x", expand=True)
        ttk.Label(self.box, text="P36 short intervals   ·   Separate peaks per device   ·   Cd in kN(s/m)^α"
                  "   ·   ¹ Elastic frame with nonlinear dampers, governing motion for the whole layout.",
                  foreground="#09576b", wraplength=1200).pack(anchor="w", pady=3)
        self.warning = ttk.Label(self.box, foreground="#8d4100", wraplength=1050)
        self.warning.pack(anchor="w")
        split = ttk.Panedwindow(self.box, orient="vertical")
        split.pack(fill="both", expand=True)
        top, self.peaks = _table(split, ("Device demand", *(f"{m} · Storey {z}" for m, z in _LEVELS)), 11)
        split.add(top, weight=3)
        bottom = ttk.Frame(split)
        split.add(bottom, weight=2)
        choose = ttk.Frame(bottom)
        choose.pack(fill="x", pady=5)
        ttk.Label(choose, text="Member checks", foreground="#09576b").pack(side="left")
        self.mode = ttk.Combobox(choose, state="readonly", values=tuple(_VIEWS), width=23)
        self.mode.current(0)
        self.mode.pack(side="left", padx=10)
        self.mode.bind("<<ComboboxSelected>>", lambda e: self._show())
        ttk.Label(choose, text="Elastic results and earlier P36 peaks cannot confirm a Trial 1 NLTHA pass.",
                  foreground="#8d4100").pack(side="left")
        frame, self.checks = _table(bottom, ("Member", *_LAYOUTS), len(_FAMILIES))
        frame.pack(fill="both", expand=True)
        self.loaded = True

    def _open(self, extension):
        path = self.folder / f"FVD_M246.{extension}"
        try:
            if hashlib.sha256(path.read_bytes()).hexdigest() != _index(self.folder)[path.name]:
                raise ValueError(f"Check the indexed copy of {path.name}")
            os.startfile(str(path))
        except _ERRORS as exc:
            self.warning.configure(text=f"Report unavailable · {exc}")

    def _show(self):
        _fill(self.checks, _member_rows(self.members, _VIEWS[self.mode.get()]))

    def show_checks(self):
        """Handle the monitor's member button. [REF docs/source/components/ui/damper_review.py.md]"""
        self.follow(self.rows)
        self.mode.set("P36 · NLTHA")
        self._show()

    def follow(self, rows, force=False):
        """Refresh only the selected view, reloading reports on demand. [REF docs/source/components/ui/damper_review.py.md]"""
        self.rows = rows
        if self.book.select() != str(self.box):
            return
        if not self.loaded:
            self._build()
            force = True
        self.live.configure(text=_activity(self.queue, rows))
        if force:
            try:
                summary, self.members = _read(self.folder)
                _fill(self.peaks, _demand_rows(summary))
                self._show()
                self.warning.configure(text="")
            except _ERRORS as exc:
                self.members = {}
                for table in (self.peaks, self.checks):
                    table.delete(*table.get_children())
                self.warning.configure(text=f"Damper review unavailable · {exc}")
