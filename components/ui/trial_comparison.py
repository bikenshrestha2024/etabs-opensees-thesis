"""Live, read-only section comparison with one column per active trial.

[REF docs/source/components/ui/trial_comparison.py.md]
"""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import NamedTuple

from components.ui import table_filters, trial_t3_reports
from components.ui.trial_sizes import _ranges, _schedule, _signature

_FAMILIES = ("Beam", "Coupling beam", "Diagonals", "Column", "Shear wall", "Steel plate", "Brace", "FVD")
_NAMES = {"Coupling beam": "Coupling beam size", "Diagonals": "Coupling beam diagonals"}
_BAR_FAMILIES = ("Beam", "Column", "Shear wall", "Coupling beam")


class _Row(NamedTuple):
    family: str
    where: str
    values: tuple

    @property
    def different(self):
        """Ignore unavailable inputs when comparing known values."""
        return len(set(self.values) - {None}) > 1


def _counts(items, diagonals=False):
    if items is None:
        return None
    members = defaultdict(dict)
    for r in items:
        if r.family in _FAMILIES:
            # One concrete beam can have several reinforcement zones.
            objects = members[r.family, r.floor]
            size = r.size
            if r.family == "Coupling beam" and r.detail.endswith(" mm clear"):
                size += f", clear span {float(r.detail.removesuffix(' mm clear').rpartition(' ')[2]):,.0f} mm"
            if objects.setdefault(r.member, size) != size:
                raise ValueError(f"Conflicting sections on {r.member}")
            if diagonals and r.family == "Coupling beam":
                members["Diagonals", r.floor][r.member] = r.detail or "Unknown"
    return {key: "\n".join(f"{s}  ({n})" for s, n in sorted(Counter(group.values()).items(), key=lambda v: (-v[1], v[0])))
            for key, group in members.items()}


def _rows(columns, *, diagonals=False):
    data = [_counts(items, diagonals) for items in columns]
    families = [f for f in _FAMILIES if diagonals or f != "Diagonals"]
    for family in families:
        floors = sorted({s for col in data if col for k, s in col if k == family})
        groups = defaultdict(list)
        for s in floors or [0]:
            absent = "None" if family in ("Brace", "FVD") else None
            values = tuple(col.get((family, s), absent) if col is not None else None for col in data)
            groups[values].append(s)
        for values, storeys in groups.items():
            yield _Row(family, _ranges(storeys) if floors else "All", values)


def _bar_changes(columns):
    data = [None if items is None else {(r.family, r.floor, r.member, r.zone): r.detail for r in items
                                        if r.family in _BAR_FAMILIES} for items in columns]
    keys = {key for col in data if col for key in col}
    for key in sorted(keys, key=lambda k: (_BAR_FAMILIES.index(k[0]), *k[1:])):
        family, floor, member, zone = key
        values = tuple(col.get(key, "Absent") if col is not None else None for col in data)
        row = _Row(family, f"S{floor} · {member} {zone}".strip(), values)
        if row.different:
            yield row


def _bar_summary(bars, labels, loaded):
    """Use the first verified column only as a reference for bar counts."""
    if not bars:
        return
    ref = next(i for i, path in enumerate(labels) if path in loaded)
    name = list(labels.values())[ref][0]
    for family, unit in (("Beam", "zones"), ("Column", "columns"), ("Shear wall", "piers"), ("Coupling beam", "beams")):
        rows = [row for row in bars if row.family == family]
        if not rows:
            continue
        values = []
        for j, path in enumerate(labels):
            count = sum(row.values[j] != row.values[ref] for row in rows)
            values.append(f"{count} {unit} changed" if path in loaded else None)
        yield _Row(family + " bars", "vs " + name, tuple(values))


def live_column(name, saved, status, clock, mode):
    """Exclude closed, paused and unowned attempts. [REF docs/source/components/ui/trial_comparison.py.md]"""
    from components.nonlinear_time_history.pilot_control import read_status
    from components.ui.studio_damped_nltha import ACTIVE

    if not mode or status not in (*ACTIVE, "STUCK ON ONE STEP", "NO RECENT UPDATE", "UNKNOWN", "PAUSE REQUESTED"):
        return None
    folder = saved["folder"]
    control = read_status(folder / "Control")
    if not (control.get("live") if control else mode == "Background"):
        return None
    plan = saved["card"]["plan"]
    layout, _, trial = name.partition(" ")
    trial = "L5R40" if trial == "present" else trial
    if trial in ("Trial 1", "Trial 2"):
        trial += " original"
    title = f"{layout} · {trial}"
    motion = f"{plan['event']} {plan['orientation']} · Part {plan.get('peak_part', 1)}"
    return folder, (title, motion, f"{clock} s" if status == "RUNNING" and clock else status)


def _read_column(folder, outputs, signature):
    info, items = _schedule(folder, outputs)
    if _signature(folder) != signature:
        raise ValueError("Input files changed while reading")
    return items


class Comparison:
    """Compare verified input folders on the existing monitor refresh. [REF docs/source/components/ui/trial_comparison.py.md]"""

    def __init__(self, book, outputs, pool):
        import tkinter as tk
        from tkinter import font, ttk

        self.root, self.pool = Path(outputs), pool
        self.labels, self.jobs, self.data, self.errors = {}, {}, {}, {}
        self.poll = self.resize = None
        self.rows = self.bars = self.totals = ()
        self.width = 160
        self.box = box = ttk.Frame(book, padding=(4, 5))
        tools = ttk.Frame(box)
        tools.pack(fill="x", pady=(0, 4))
        self.summary = ttk.Label(tools, foreground="#09576b")
        self.summary.pack(side="left")
        self.given = ()
        self.bar_sets = {}                                                    # {name of the run: latest or earlier}, given by the run queue
        self.filters = table_filters.Filters(tools, ("Layout", "Earthquake", "Direction", "Bars"), lambda: self.update(self.given))
        self.filters.box.pack(side="left", padx=(14, 0))
        self.changes = tk.BooleanVar(box)
        self.show_bars = tk.BooleanVar(box)
        self.bar_switch = ttk.Checkbutton(tools, text="Show bar changes", variable=self.show_bars, command=self._toggle_bars)
        self.bar_switch.pack(side="right")
        ttk.Checkbutton(tools, text="Differences only", variable=self.changes, command=self._draw).pack(side="right", padx=12)
        self.warning = ttk.Label(box, foreground="#8d4100", wraplength=1120)
        self.note = ttk.Label(box, text="Sizes in mm   ·   Counts in parentheses are per storey   ·   Cd in kN(s/m)^α   ·   "
                                      "Colours group equal values within a row. They do not indicate pass or fail.", wraplength=1160)
        self.note.pack(side="bottom", anchor="w", pady=(4, 0))
        self.normal = font.nametofont("TkDefaultFont", root=box)
        self.bold = self.normal.copy()
        self.bold.configure(weight="bold")
        self.line = self.normal.metrics("linespace")
        self.left = max(178, self.bold.measure("vs M0 · Trial 1 common") + 20)
        self.top = 3 * self.line + 18
        # The headers and the member column stay visible in either scroll direction.
        frame = self.frame = ttk.Frame(box)
        frame.pack(fill="both", expand=True)
        frame.rowconfigure(1, weight=1)
        frame.columnconfigure(1, weight=1)

        def canvas(row, col):
            w = tk.Canvas(frame, highlightthickness=0, background="#ffffff", width=1 if col else self.left,
                          height=1 if row else self.top)
            w.grid(row=row, column=col, sticky="nsew")
            w.bind("<MouseWheel>", lambda event: self._wheel(event))
            return w
        self.corner, self.header = canvas(0, 0), canvas(0, 1)
        self.fixed, self.table = canvas(1, 0), canvas(1, 1)
        self.across = ttk.Scrollbar(frame, orient="horizontal", command=self._x)
        self.down = ttk.Scrollbar(frame, orient="vertical", command=self._y)
        self.down.grid(row=1, column=2, sticky="ns")
        self.across.grid(row=2, column=1, sticky="ew")
        self.table.configure(xscrollcommand=self.across.set, yscrollcommand=self.down.set)
        self.table.bind("<Configure>", self._layout)
        box.bind("<Destroy>", self._close, add="+")

    def _x(self, *args):
        for sheet in (self.table, self.header):
            sheet.xview(*args)

    def _y(self, *args):
        for sheet in (self.table, self.fixed):
            sheet.yview(*args)

    def _wheel(self, event):
        (self._x if event.state & 1 else self._y)("scroll", -1 if event.delta > 0 else 1, "units")
        return "break"

    def _toggle_bars(self):
        self._draw()
        self._y("moveto", self.start_bars if self.show_bars.get() else 0)

    def _layout(self, event):
        if self.resize is not None:
            self.box.after_cancel(self.resize)
        self.resize = self.box.after(70, self._redraw)

    def _redraw(self):
        self.resize = None
        self._draw()

    def _close(self, event):
        if event.widget is self.box:
            for timer in (self.resize, self.poll):
                if timer is not None:
                    self.box.after_cancel(timer)
            for _, future in self.jobs.values():
                future.cancel()

    def update(self, columns, force=False):
        """Reconcile live folders without launching a solver or another watcher. [REF docs/source/components/ui/trial_comparison.py.md]"""
        self.given = tuple(columns)
        named = []
        for path, text in self.given:                                         # text is ("M2 · Final sizes", "Kobe XY · Part 1", time)
            event, _, direction = text[1].partition(" · ")[0].rpartition(" ")
            named.append(dict(pair=(path, text), Layout=text[0].partition(" · ")[0], Earthquake=event, Direction=direction, Bars=self.bar_sets.get(Path(path).parent.name, "—")))
        self.filters.offer(named)
        columns = [r["pair"] for r in self.filters.keep(named)]
        labels = dict(sorted(columns, key=lambda pair: (pair[1][:2], str(pair[0]))))
        changed = list(labels) != list(self.labels)
        self.labels = labels
        for path in self.jobs.keys() - labels.keys():
            self.jobs.pop(path)[1].cancel()
            self.data.pop(path, None)
            self.errors.pop(path, None)
        for path in self.errors.keys() - labels.keys():
            self.errors.pop(path)
        for path in labels:
            try:
                signature = _signature(path)
            except OSError as exc:
                if path in self.jobs:
                    self.jobs.pop(path)[1].cancel()
                self.data.pop(path, None)
                self.errors[path] = f"Missing {Path(exc.filename).name}" if exc.filename else str(exc)
                changed = True
                continue
            job = self.jobs.get(path)
            if job and job[0] == signature and not force:
                continue
            if job:
                job[1].cancel()
            self.data.pop(path, None)
            self.errors.pop(path, None)
            self.jobs[path] = signature, self.pool.submit(_read_column, path, self.root, signature)
            changed = True
        if changed:
            self._rebuild()
        else:
            self._heads()
        if self.poll is None and any(p not in self.data and p not in self.errors for p in self.jobs):
            self.poll = self.box.after(100, self._collect)

    def _collect(self):
        self.poll = None
        changed = waiting = False
        for path, (_, future) in self.jobs.items():
            if path in self.data or path in self.errors:
                continue
            if not future.done():
                waiting = True
                continue
            try:
                self.data[path] = future.result()
            except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, OverflowError) as exc:
                self.errors[path] = str(exc)
            changed = True
        if changed:
            self._rebuild()
        if waiting:
            self.poll = self.box.after(150, self._collect)

    def _rebuild(self):
        columns = [self.data.get(p) for p in self.labels]
        show_diagonals = any(trial_t3_reports.applies(p) for p in self.labels)
        self.rows = list(_rows(columns, diagonals=show_diagonals)) if self.data else []
        self.bars = list(_bar_changes(columns)) if len(self.data) > 1 else []
        self.totals = list(_bar_summary(self.bars, self.labels, self.data))
        self._draw()

    def _heads(self):
        # The L5R40 hold can change while the same trials keep running.
        count = sum(r.different for r in self.rows)
        summary = (f"Assigned sizes   ·   {len(self.labels)} of {len(self.given)} running   ·   {len(self.data)} schedules loaded"
                   f"   ·   {count} rows differ in size or count")
        if any("L5R40" in title for title, _, _ in self.labels.values()) and (self.root / "Study42/Trials/PAUSE_STARTS").exists():
            summary += "     |     L5R40 · New starts held"
        self.summary.configure(text=summary)
        self.header.delete("all")
        for i, (p, (title, motion, clock)) in enumerate(self.labels.items()):
            x = i * self.width
            self.header.create_rectangle(x, 0, x + self.width, self.top, fill="#10495b", outline="#447181")
            for j, line in enumerate((title, motion, clock)):
                self.header.create_text(x + self.width / 2, 8 + (j + .5) * self.line, text=line,
                                        fill="#ffffff" if j != 2 else "#bfe9e8", font=self.bold if j == 0 else self.normal)

    def _draw(self):
        n = len(self.labels)
        self.width = max(158, self.bold.measure("CHS 406.4 × 20  (112)") + 16,
                         self.table.winfo_width() // max(n, 1),
                         max((self.bold.measure(s) + 14 for t in self.labels.values() for s in t), default=0))
        self.corner.delete("all")
        self.corner.create_rectangle(0, 0, self.left, self.top, fill="#093a4a", outline="#447181")
        self.corner.create_text(10, self.top/2, anchor="w", text="Member  /  Storeys", font=self.bold, fill="white")
        self._heads()
        self.table.delete("all")
        self.fixed.delete("all")
        self.bar_switch.configure(text=f"Show bar changes ({len(self.bars)})")
        self.bar_switch.state(["!disabled" if self.bars else "disabled"])
        if self.errors:
            self.warning.configure(text="   |   ".join(f"{self.labels[p][0]} · {why}" for p, why in self.errors.items()))
            self.warning.pack(before=self.frame, anchor="w")
        else:
            self.warning.pack_forget()
        rows = [r for r in self.rows if r.different or not self.changes.get()]
        rows.extend(self.totals)
        first_bar = len(rows)
        if self.show_bars.get():
            rows.extend(self.bars)
        y = 0
        bar_y = 0
        for j, row in enumerate(rows):
            if j == first_bar:
                bar_y = y
            stripe = "#f0f6fa" if j % 2 else "#ffffff"
            palette = ("#e0f1f7", "#ffe5a4", "#ecdfff", "#d7f2e5", "#f8dddd")
            freq = Counter(v for v in row.values if v is not None)
            colors = {v: palette[i % len(palette)] for i, (v, _) in enumerate(freq.most_common())}
            label = f"{_NAMES.get(row.family, row.family)}   ·   {row.where}"
            if j >= first_bar or row.family.endswith(" bars"):
                label = row.family + "\n" + row.where
            text = [self.fixed.create_text(9, y + 4, text=label, width=self.left - 17, anchor="nw",
                                           fill="#74420a" if row.different else "#234554", font=self.bold)]
            cells = []
            for i, (p, value) in enumerate(zip(self.labels, row.values)):
                value_text = value if value is not None else ("Reading…" if p not in self.data and p not in self.errors else "Unavailable")
                bg = stripe
                if value is None:
                    bg = "#e9edf2"
                elif row.different:
                    bg = colors[value]
                cells.append(bg)
                text.append(self.table.create_text((i + .5)*self.width, y+4, anchor="n", justify="center",
                                                   text=value_text, width=self.width-10, fill="#163746",
                                                   font=self.bold if row.different else self.normal))
            end = max((self.table if i else self.fixed).bbox(tag)[3] for i, tag in enumerate(text)) + 4
            for i, bg in enumerate(["#ffdf9e" if row.different else stripe, *cells]):
                view = self.table if i else self.fixed
                x = (i-1)*self.width if i else 0
                cell = view.create_rectangle(x, y, x + (self.width if i else self.left), end, fill=bg, outline="#d9e5eb")
                view.tag_lower(cell)
                view.move(text[i], 0, (end-4-view.bbox(text[i])[3])//2)
            y = end
        if not rows:
            msg = "No running trials" if not n else ("No differences in the displayed sizes and counts" if self.data else
                                                     "Checking saved inputs…" if not self.errors else "No verified schedules available")
            self.table.create_text(18, 22, anchor="nw", text=msg, font=self.bold, fill="#305260")
        self.start_bars = bar_y / max(y, 1)
        if self.width * n > self.table.winfo_width():
            self.across.grid()
        else:
            self.across.grid_remove()
        y = max(y, self.table.winfo_height())                                 # a lower region could be pulled down, with an empty band above the first row
        self.table.configure(scrollregion=(0, 0, self.width*n, y))
        self.fixed.configure(scrollregion=(0, 0, self.left, y))
        self.header.configure(scrollregion=(0, 0, self.width*n, self.top))
        self._x("moveto", self.table.xview()[0])
        self._y("moveto", self.table.yview()[0])
