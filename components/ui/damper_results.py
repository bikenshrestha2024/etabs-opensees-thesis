"""Tab of the run form: the fluid viscous dampers of M2, M4 and M6 with force and stroke side by side, and their hysteresis curves.

The table comes from ``Dampers.csv``, which the publisher renews after every finished run. The curves are read from the run itself. Nothing is solved.
[REF docs/source/components/ui/damper_results.py.md] [REF docs/source/components/nonlinear_time_history/damper_response.py.md]
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import numpy as np

from components.nonlinear_time_history import damper_response
from components.nbc105 import member_details as details
from components.sections import damper_sizing as sizing
from components.ui import size_results, table_filters

FACTOR = sizing.PROPERTY_MARGIN * sizing.SPEED_SCENARIO ** .4              # 1.277: recorded force to design force
MEANING = ("A damper has two separate limits. Both D/C ratios must be at most 1.00. Compare the design force with 3,000 kN.   "
           "Terminal travel is a proxy for piston stroke, rated ±125 mm.\n"
           f"D/C = design value / rating. Design force = recorded force × {FACTOR:.3f} (damper 15 % stronger and 30 % faster). Design stroke = 1.3 × terminal travel + 10 mm. "
           "End work includes spring storage. ASCE 7-22 §18.2.4.6, p. 207 is conditional. Ratings are project assumptions. Confirm MCER demand and device qualification.")
COLUMNS = {"Layout": 50, "Earthquake": 92, "Direction": 62, "Part": 36, "Bars": 88, "Storey": 48, "Along": 44, "Dampers": 58, "Recorded force (kN)": 122, "Design force (kN)": 110, "Rated force (kN)": 104,
           "Force D/C": 66, "Terminal travel (mm)": 128, "Design stroke (mm)": 116, "Rated stroke (mm)": 110, "Stroke D/C": 70, "End speed (m/s)": 118, "End work (MJ)": 106, "Share of input (%)": 112, "Result": 58}
FILTERS = "Layout", "Earthquake", "Direction", "Part", "Bars", "Storey", "Along", "Result"
VIEWS = "Hysteresis curves of one damper", "Force, stroke and speed over time", "All dampers of this run", "M2, M4 and M6 in every earthquake"
SHEET = 13.6, 4.3                                                             # inches
BLUE, ORANGE, GREEN, INK, MUTED, RED = "#257de0", "#f47230", "#00b894", "#1d3a46", "#6b7f89", "#c92a2a"
LAYOUTS = {"M2": BLUE, "M4": ORANGE, "M6": GREEN}


def _ratio(value):
    if value is None:
        return "—"
    return str(value) if value != 1 and round(value, 2) == 1 else f"{value:.2f}"


def rows(data):
    """Lines of the table, the highest ratio first. [REF docs/source/components/ui/damper_results.py.md]"""
    sources = size_results._unique_responses(data)
    group = lambda r: (r["run"], str(r["storey"]), r["along"])
    copies = Counter(group(r) for r in data.get("Dampers", ()))
    out = []
    for r in data.get("Dampers", ()):
        source = sources.get(r["run"], {})
        bars = source.get("bars")
        if (bars not in size_results.SETS or
                any(str(source.get(k)) != str(r[k]) for k in ("layout", "event", "direction", "part"))):
            bars = None
        v = {k: size_results.number(r.get(k)) for k in ("force_kN", "design_force_kN", "rated_force_kN", "force_use", "stroke_mm", "design_stroke_mm", "rated_stroke_mm", "stroke_use", "speed_m_s", "energy_kJ", "energy_share_percent")}
        show = lambda key, form, scale=1: "—" if v[key] is None else format(v[key] * scale, form)
        for key in ("force_use", "stroke_use"):
            if v[key] is not None and v[key] < 0:
                v[key] = None
        known = [v[k] for k in ("force_use", "stroke_use")]
        highest = max((u for u in known if u is not None), default=-1)
        missing = None in known or not bars or copies[group(r)] != 1
        out.append({"raw": r, "run": r["run"], "use": highest, "damper": r["force_damper"], "stroke damper": r["stroke_damper"],
                    "Layout": r["layout"], "Earthquake": r["event"], "Direction": r["direction"], "Part": r["part"], "Bars": size_results.bar_name(bars),
                    "Storey": r["storey"], "Along": r["along"], "Dampers": r["dampers"],
                    "Recorded force (kN)": show("force_kN", ",.0f"), "Design force (kN)": show("design_force_kN", ",.0f"), "Rated force (kN)": show("rated_force_kN", ",.0f"), "Force D/C": _ratio(v["force_use"]),
                    "Terminal travel (mm)": show("stroke_mm", ".1f"), "Design stroke (mm)": show("design_stroke_mm", ".1f"), "Rated stroke (mm)": show("rated_stroke_mm", ".0f"), "Stroke D/C": _ratio(v["stroke_use"]),
                    "End speed (m/s)": show("speed_m_s", ".3f"), "End work (MJ)": show("energy_kJ", ".2f", 1e-3), "Share of input (%)": show("energy_share_percent", ".1f"),
                    "Result": "FAIL" if highest > 1 else "Open" if missing else "PASS"})
    return sorted(out, key=lambda r: -r["use"])


# --- drawings ---

def _panels(count):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    fig = Figure(figsize=SHEET, layout="constrained", facecolor="white")
    FigureCanvasAgg(fig)
    axes = fig.subplots(1, count, squeeze=False)[0]
    for ax in axes:
        ax.grid(color="#e6ecef", linewidth=.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=8, colors=INK, length=0)
    return fig, axes


def _finish(ax, title, xlabel, ylabel, **legend):
    ax.set_title(title, fontsize=9.5, fontweight="bold", loc="left", color=INK)
    ax.set_xlabel(xlabel, fontsize=8.5, color=INK)
    ax.set_ylabel(ylabel, fontsize=8.5, color=INK)
    ax.margins(y=.16)
    ax.legend(**{"fontsize": 7.5, "frameon": False, "labelcolor": INK, "loc": "upper left", **legend})


def _curves(loop, name):
    fig, (left, middle, right) = _panels(3)
    law = details.curves()["damper"]
    top, far = abs(loop["force_kN"]).argmax(), abs(loop["stroke_mm"]).argmax()
    left.plot(loop["stroke_mm"], loop["force_kN"], color=ORANGE, linewidth=1.2, label=f"Damper {name}, this earthquake")
    left.plot(loop["stroke_mm"][top], loop["force_kN"][top], "o", color=BLUE, markersize=7, markeredgecolor="white", label=f"Largest force {abs(loop['force_kN'][top]):,.0f} kN")
    left.plot(loop["stroke_mm"][far], loop["force_kN"][far], "s", color=GREEN, markersize=7, markeredgecolor="white", label=f"Largest travel {abs(loop['stroke_mm'][far]):.1f} mm")
    _finish(left, "Force and displacement (hysteresis)", "Terminal travel (mm)", "Force (kN)")
    speed = np.linspace(-1.05 * abs(loop["speed_m_s"]).max(), 1.05 * abs(loop["speed_m_s"]).max(), 400)
    middle.plot(loop["speed_m_s"], loop["force_kN"], color=ORANGE, linewidth=.9, label="Recorded, with the spring in line")
    middle.plot(speed, np.sign(speed) * law["Cd"] * abs(speed) ** law["alpha"], color=INK, linewidth=1.8, linestyle="--", label=f"Dashpot only · |F| = {law['Cd']:,.0f} · |v|^{law['alpha']:g}")
    _finish(middle, "Force and speed", "Velocity at ends or dashpot (m/s)", "Force (kN)")
    work = damper_response.work_kJ(loop)
    right.plot(loop["time_s"], work, color=ORANGE, linewidth=1.8, label=f"Signed terminal work · {name}, {work[-1]:,.0f} kJ at the end")
    _finish(right, "Terminal work including spring storage", "Time (s)", "Work (kJ)")
    return fig


def _times(loop, name):
    fig, axes = _panels(3)
    for ax, (key, title, unit, form) in zip(axes, (("force_kN", "Force", "kN", ",.0f"), ("stroke_mm", "Terminal travel", "mm", ".1f"), ("speed_m_s", "Speed between the ends", "m/s", ".3f"))):
        at = abs(loop[key]).argmax()
        ax.plot(loop["time_s"], loop[key], color=ORANGE, linewidth=1.1, label=f"Damper {name}")
        ax.plot(loop["time_s"][at], loop[key][at], "o", color=BLUE, markersize=7, markeredgecolor="white", label=f"Largest {abs(loop[key][at]):{form}} {unit} at {loop['time_s'][at]:.2f} s")
        _finish(ax, title, "Time (s)", f"{title} ({unit})")
    return fig


def _all(loops):
    """Force and stroke of every damper of the run against the values that would use up the rating."""
    fig, axes = _panels(2)
    names = sorted(loops, key=int)
    for ax, (key, title, unit, limit) in zip(axes, (("force_kN", "Largest recorded force of every damper", "kN", sizing.FORCE_LIMIT / FACTOR), ("stroke_mm", "Largest terminal travel of every damper", "mm", (sizing.STROKE_LIMIT - sizing.ALLOWANCE) / sizing.SPEED_SCENARIO))):
        values = [float(abs(loops[n][key]).max()) for n in names]
        ax.bar(range(len(names)), values, width=.7, color=BLUE, label="Recorded in this run")
        ax.axhline(limit, color=RED, linestyle="--", linewidth=1.4, label=f"Recorded value that would give D/C = 1.00: {limit:,.0f} {unit}")
        ax.set_xticks(range(len(names)), names, rotation=90, fontsize=7)
        ax.set_ylim(0, 1.25 * limit)
        _finish(ax, title, "Damper", f"{title.split()[2].capitalize()} ({unit})")
    return fig


def _compare(table):
    """Highest force and stroke ratio of each layout in every earthquake."""
    fig, axes = _panels(2)
    label = lambda r: f"{r['event']}\n{r['direction']} · {r['part']}"
    sets = list(dict.fromkeys(label(r) for r in table))
    for ax, (key, title) in zip(axes, (("force_use", "Force D/C, highest damper"), ("stroke_use", "Stroke D/C, highest damper"))):
        for k, (layout, colour) in enumerate(LAYOUTS.items()):
            values = {}
            for r in table:
                if r["layout"] == layout:
                    value = size_results.number(r.get(key))
                    if value is None or value < 0:
                        continue
                    at = sets.index(label(r))
                    values[at] = max(values.get(at, 0), value)
            if not values:
                continue
            ax.bar([at + .27 * (k - 1) for at in values], list(values.values()), width=.24, color=colour, label=layout)
            for at, v in values.items():
                ax.text(at + .27 * (k - 1), v, _ratio(v), ha="center", va="bottom", fontsize=7, color=INK)
        ax.axhline(1, color=RED, linestyle="--", linewidth=1.4, label="Limit 1.00")
        ax.set_xticks(range(len(sets)), sets, fontsize=7.5)
        ax.set_xlim(-.6, max(len(sets), 2) - .4)
        _finish(ax, title, "Earthquake, direction and part", "D/C ratio", ncols=4, loc="upper center")
        ax.set_ylim(0, max(1.3, 1.3 * max((p.get_height() for p in ax.patches), default=0)))
    return fig


def figure(view, table, loops=None, name=""):
    """The drawing of one view. ``table`` holds the lines of ``Dampers.csv``, ``loops`` the curves of one run. [REF docs/source/components/ui/damper_results.py.md]"""
    if view == VIEWS[3]:
        return _compare(table)
    return _all(loops) if view == VIEWS[2] else (_times if view == VIEWS[1] else _curves)(loops[name], name)


# --- tab ---

class DamperResults:
    """Explanation, filters, table and curves. [REF docs/source/components/ui/damper_results.py.md]"""

    def __init__(self, book, outputs, pool):
        import tkinter as tk
        from tkinter import ttk

        self.outputs, self.pool, self.seen, self.data, self.lines, self.opener = Path(outputs), pool, None, {}, [], None
        self.canvas, self.drawn, self.held, self.ticket = None, None, {}, 0
        self.box = box = ttk.Frame(book, name="damper_results", padding=(0, 6))
        ttk.Label(box, text=MEANING, foreground="#0b5563", wraplength=1440, justify="left").pack(fill="x", pady=(0, 4))
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=(0, 4))
        self.filters = table_filters.Filters(bar, FILTERS, self.fill)
        self.filters.box.pack(side="left")
        ttk.Button(bar, text="All checks of this run", command=self.checks).pack(side="right")
        from components.ui import matched62
        ttk.Button(bar, text="Compare X / Y", command=lambda: matched62.show(box, "FVD axes")).pack(side="right", padx=4)
        self.count = ttk.Label(bar, foreground="#09576b")
        self.count.pack(side="left", padx=8)
        halves = ttk.Panedwindow(box, orient="vertical")
        halves.pack(fill="both", expand=True)
        top, self.low = ttk.Frame(halves), ttk.Frame(halves)
        halves.add(top, weight=2)
        halves.add(self.low, weight=3)
        self.grid = ttk.Treeview(top, columns=tuple(COLUMNS), show="headings", height=9, selectmode="browse")
        for head, width in COLUMNS.items():
            self.grid.heading(head, text=head)
            self.grid.column(head, width=width, minwidth=width, anchor="center", stretch=False)
        for way, side, fill, view in (("horizontal", "bottom", "x", self.grid.xview), ("vertical", "right", "y", self.grid.yview)):
            scroll = ttk.Scrollbar(top, orient=way, command=view)
            scroll.pack(side=side, fill=fill)
            self.grid.configure(**{fill + "scrollcommand": scroll.set})
        self.grid.pack(fill="both", expand=True)
        self.grid.tag_configure("FAIL", background="#fbd9d4", foreground="#782717")
        self.grid.tag_configure("odd", background="#edf5f8")
        self.grid.bind("<<TreeviewSelect>>", lambda e: self.mark())
        self.grid.bind("<Double-1>", lambda e: self.grid.identify_row(e.y) and self.checks())
        pick = ttk.Frame(self.low)
        pick.pack(fill="x", pady=(4, 2))
        self.view, self.damper = tk.StringVar(box, VIEWS[0]), tk.StringVar(box)
        for text, value, options, width in (("Drawing", self.view, VIEWS, 36), ("Damper", self.damper, (), 8)):
            ttk.Label(pick, text=text).pack(side="left", padx=(0, 3))
            made = ttk.Combobox(pick, textvariable=value, values=options, state="readonly", width=width)
            made.pack(side="left", padx=(0, 10))
            made.bind("<<ComboboxSelected>>", lambda e: self.show())
        self.dampers = made
        self.note = ttk.Label(pick, foreground="#435a66")
        self.note.pack(side="left")
        box.bind("<Map>", lambda e: self.open())

    def open(self):
        """Read the table when the tab is seen, and again when a run was added. [REF docs/source/components/ui/damper_results.py.md]"""
        place = size_results.folder(self.outputs)
        stamp = tuple((file, file.stat().st_mtime_ns if file.is_file() else 0)
                      for file in (place / "Dampers.csv", place / "Response.csv"))
        if stamp != self.seen:
            self.seen, self.data = stamp, size_results.read(place)
            self.lines = rows(self.data)
            self.fill()

    def refresh(self):
        """Look for a newly finished run while the tab is on the screen. [REF docs/source/components/ui/damper_results.py.md]"""
        if self.box.winfo_ismapped():
            self.open()

    def fill(self):
        """Show the lines that fit the filters. [REF docs/source/components/ui/damper_results.py.md]"""
        self._clear_plot()
        self.filters.offer(self.lines)
        self.shown = self.filters.keep(self.lines)
        self.grid.delete(*self.grid.get_children())
        for k, r in enumerate(self.shown):
            self.grid.insert("", "end", iid=str(k), values=[table_filters.display(c, r[c]) for c in COLUMNS], tags=("FAIL",) if r["Result"] == "FAIL" else ("odd",) if k % 2 else ())
        over = sum(r["Result"] == "FAIL" for r in self.shown)
        self.count.configure(text=f"{len(self.shown)} lines from {len({r['run'] for r in self.shown})} runs, {over} over the limit")
        if self.shown:
            self.grid.selection_set("0")
        else:
            self.damper.set("")
            self.note.configure(text="No dampers match the filters.")

    def _clear_plot(self):
        """Discard the previous chart and ignore any pending read for its selection."""
        self.ticket += 1
        if self.canvas:
            self.canvas.get_tk_widget().destroy()
        self.canvas = self.drawn = None
        self.dampers.configure(values=(), state="disabled")
        self.note.configure(text="")

    def _marked(self):
        picked = self.grid.selection()
        return self.shown[int(picked[0])] if picked else None

    def chosen(self):
        """The run of the marked line, or None. [REF docs/source/components/ui/damper_results.py.md]"""
        row = self._marked()
        return row and row["run"]

    def mark(self):
        """Take the damper with the largest force of the marked line and draw. [REF docs/source/components/ui/damper_results.py.md]"""
        row = self._marked()
        if row:
            self.damper.set(row["damper"])
            self.show()

    def show(self):
        """Draw the chosen view. The curves are read beside the form. [REF docs/source/components/ui/damper_results.py.md]"""
        self._clear_plot()
        row = self._marked()
        if not row:
            return
        if self.view.get() == VIEWS[3]:
            self.draw(None, row)
        elif row["run"] in self.held:
            self.draw(self.held[row["run"]], row)
        else:
            self.note.configure(text="Reading the recorded curves.")
            folder = size_results.case_folder(self.outputs, row["run"])
            self._wait(self.pool.submit(damper_response.loops, folder) if folder else None, self.ticket, row)

    def _wait(self, work, ticket, row):
        if ticket != self.ticket:
            return                                                            # another line was marked meanwhile
        if work is not None and not work.done():
            self.box.after(100, self._wait, work, ticket, row)
            return
        loops = work.result() if work is not None and not work.cancelled() and not work.exception() else None
        if not loops or row["damper"] not in loops:
            self.note.configure(text="Recorded curves unavailable for this selection. The table stays visible.")
            return
        self.held = {row["run"]: loops}                                       # one run at a time keeps the memory small
        self.draw(self.held[row["run"]], row)

    def draw(self, loops, row):
        """Put one drawing into the window. [REF docs/source/components/ui/damper_results.py.md]"""
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        from components.ui.member_details_tab import MemberDetails

        if loops:
            self.dampers.configure(values=sorted(loops, key=int), state="readonly")
            if self.damper.get() not in loops:
                self.damper.set(row["damper"])
        if self.view.get() == VIEWS[3]:
            self.note.configure(text="Highest ratios for the visible rows of each layout.")
        else:
            self.note.configure(text=f"{row['Layout']} {row['Earthquake']} {row['Direction']}, storey {row['Storey']}, dampers along {row['Along']}. Largest force in damper {row['damper']}, largest travel in damper {row['stroke damper']}.")
        made = figure(self.view.get(), [line["raw"] for line in self.shown], loops, self.damper.get())
        self.canvas = FigureCanvasTkAgg(made, master=self.low)
        widget = self.canvas.get_tk_widget()
        widget.configure(width=600, height=260)
        widget.bind("<Configure>", lambda e, f=made, c=self.canvas: MemberDetails.fit(f, c, SHEET, e.width, e.height), add="+")
        widget.pack(fill="both", expand=True)
        self.drawn = self.view.get(), row["run"], self.damper.get()

    def checks(self):
        """Open every check of the run of the marked line. [REF docs/source/components/ui/damper_results.py.md]"""
        run = self.chosen()
        if run and self.opener:
            self.opener(run)
