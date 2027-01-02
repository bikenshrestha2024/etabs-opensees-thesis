"""Tab of the run form: every curve and value of one nonlinear run, and the list of results that codes, guidelines and papers ask for.

The curves are those of ``components.nonlinear_time_history.result_book`` with three more: the earthquake with its scale factor, and the seven
layouts side by side. The run is read beside the form and nothing is solved.
[REF docs/source/components/ui/response_curves.py.md] [REF docs/validation/20270102_NLTHA_OUTPUTS/README.md]
[REF NBC105-2025 §9.3, printed pp. 45-48] [REF PEER 2017/06 TBI v2.03, §7.8, printed pp. 7-3 to 7-4]
"""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

import numpy as np

from components.nbc105.constants import GRAVITY_M_S2
from components.nonlinear_time_history import result_book as book
from components.nonlinear_time_history.soil_c_nltha_suite import register_rows
from components.ui import size_results, table_filters

ROOT = Path(__file__).resolve().parents[2]
SCALING = ROOT / "docs/validation/20270102_RECORD_SCALING"
REQUIRED = ROOT / "docs/validation/20270102_NLTHA_OUTPUTS/Outputs.csv"
SETS = ROOT / "docs/validation/20261231_FINAL_RUNS/QuickResults/Sets"
EARTHQUAKE = "Earthquake, spectrum and scale factor"
TOP, BASE = "Top storey displacement, velocity and acceleration over time", "Base shear and overturning moment over time"
LAYERS = {"M0 to M6: storey drift": ("Drift", "Largest storey drift (%)", 2.5), "M0 to M6: floor displacement": ("Movement", "Largest floor displacement (mm)", None),
          "M0 to M6: storey shear": ("Storey_Shear", "Largest storey shear (MN)", None)}
CURVES = (("Base shear against roof displacement", None), (EARTHQUAKE, None), (TOP, None), (BASE, None), *((name, None) for name in LAYERS), *((title, draw) for _, title, draw in book.FIGURES if title != "Base shear against roof displacement"))
SHEET = 9.2, 5.6
COLUMNS = {"Layout": 50, "Earthquake": 88, "Direction": 62, "Part": 36, "Bars": 54, "Top X (mm)": 74, "Top Y (mm)": 74, "Highest D/C": 78}
DRIFT_SOURCE, MOTION_SOURCE = "NBC 105:2025 main code §5.5.3, p. 37", "NBC 105:2025 main code §9.3.2.2, pp. 46–47"
REPORTED = "PEER 2017/06 §7.8, pp. 7-3 to 7-4"


def _rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


@lru_cache(1)
def records():
    """{(earthquake, component): fit and scale factor of the record}. [REF docs/validation/20270102_RECORD_SCALING/README.md]"""
    return {(r["event"], r["component"]): r for r in _rows(SCALING / "Records.csv")}


@lru_cache(1)
def required():
    """The results that codes, guidelines and papers ask for, each with its source and its place in this form. [REF docs/validation/20270102_NLTHA_OUTPUTS/README.md]"""
    return tuple(_rows(REQUIRED))


def components(direction):
    """Component that acts in X and in Y. [REF docs/source/components/ui/response_curves.py.md]"""
    return ("A", "B") if direction == "XY" else ("B", "A")


def scale_rows(event, direction):
    """Component, peak and scale factor of both directions as (group, item, value, source). [REF docs/source/components/ui/response_curves.py.md]"""
    known, registered = records(), register_rows()
    out = []
    for axis, c in zip("XY", components(direction)):
        name = Path(registered[event, c]["source_filename"]).stem.removeprefix("Matched_")
        out += [(f"Record in {axis}", f"component {c}, {name}"), (f"Largest acceleration in {axis}", f"{float(known[event, c]['peak_g']):.3f} g"),
                (f"Mean of record / NBC target in {axis}", f"{float(known[event, c]['mean_record_over_target']):.3f}"), (f"Factor still needed in {axis}", f"{float(known[event, c]['factor_still_needed']):.3f}")]
    return [("Earthquake", item, value, MOTION_SOURCE) for item, value in (*out, ("Scale factor taken", "1.00 in X and in Y"), ("Why 1.00", "the records are already matched to C(T) / Ωu, soil C, Z 0.35, I 1.0, Ωu 1.4"))]


def values(run):
    """Largest values of a run as (group, item, value, source). [REF docs/source/components/ui/response_curves.py.md]"""
    time, limit = run["time"], 100 * book.DRIFT_LIMITS[run["plan"]["limit_state"]]
    peak = lambda series: (float(abs(series).max()), float(time[int(abs(series).argmax())]))
    out = []
    for a in book.AXES:
        top, at = peak(run["disp"][a][-1])
        out.append(("Movement", f"Top storey displacement {a}", f"{1e3 * top:,.0f} mm at {at:.2f} s", REPORTED))
    for a in book.AXES:
        drift = run["drift"][a]
        out.append(("Movement", f"Largest storey drift {a}", f"{100 * float(drift.max()):.2f} % in storey {int(drift.argmax()) + 1}, limit {limit:g} %", DRIFT_SOURCE))
        out.append(("Movement", f"Drift at the last step {a}", f"{100 * float(run['end_drift'][a].max()):.2f} % in storey {int(run['end_drift'][a].argmax()) + 1}", "PEER 2017/06 §6.7.3, p. 6-7"))
    twist = run.get("twist")
    if twist is not None and len(twist):
        out.append(("Movement", "Largest floor rotation", f"{1e3 * float(abs(twist).max()):.2f} mrad", REPORTED))
    for a in book.AXES:
        shear, at = peak(run["shear"][a])
        out.append(("Force", f"Largest base shear {a}", f"{shear:,.0f} kN at {at:.2f} s", REPORTED))
    if run["forces"] is not None:
        for a in book.AXES:
            moment, at = peak(book._base_moment(run, a))
            out.append(("Force", f"Largest overturning moment {a}", f"{moment / 1e3:,.0f} MN·m at {at:.2f} s", REPORTED))
    for a in book.AXES:
        most = abs(run["accel"][a]).max(axis=1) / GRAVITY_M_S2
        out.append(("Acceleration", f"Largest floor acceleration {a}", f"{float(most.max()):.2f} g in storey {int(most.argmax()) + 1}", REPORTED))
    energy = run["energy"]
    if energy is not None:
        given = float(energy["input_kJ"][-1])
        for name, label in book.ENERGY:
            if name in energy and abs(energy[name]).max() > 0:
                share = f", {100 * float(energy[name][-1]) / given:.1f} % of the input" if given and name != "input_kJ" else ""
                out.append(("Energy", f"{label} at the end", f"{float(energy[name][-1]) / 1e3:,.2f} MJ{share}", REPORTED))
    error = ((run.get("result") or {}).get("energy_balance") or {}).get("max_relative_error")      # measured against the largest energy. The column in the table divides by almost zero at the first step
    if error is not None:
        out.append(("Energy", "Largest error of the balance", f"{100 * error:.3f} % of the largest energy", "Check of the solution"))
    if run["dampers"]:
        hard, far = max(run["dampers"], key=lambda d: abs(d[3]).max()), max(run["dampers"], key=lambda d: abs(d[2]).max())
        out += [("Dampers", "Largest damper force", f"{abs(hard[3]).max():,.0f} kN", "ASCE 7-22 §18.2.4.6, p. 207"), ("Dampers", "Largest damper stroke", f"{1e3 * abs(far[2]).max():.1f} mm", "ASCE 7-22 §18.2.4.6, p. 207")]
    return out


# --- drawings ---

def _earthquake(run):
    """Ground motion that this run received, and the spectrum of both records against the NBC target."""
    motion, spectra = book._table(run["data"] / "Base_Motion_Audit.csv"), book._table(SCALING / "Spectra.csv")
    if motion is None:
        return None
    event, pair = run["plan"]["event"], components(run["plan"]["orientation"])
    fig, axes = book._figure(2, 2, SHEET)
    fit = records()
    for k, (a, c) in enumerate(zip(book.AXES, pair)):
        ground = motion[f"ground_{a}_m_s2"] / 9.81
        axes[k].plot(motion["time_s"], ground, color=book.COLOURS[k], linewidth=1, label=f"Component {c}, largest {abs(ground).max():.3f} g, scale factor 1.00")
        axes[k].set(xlabel="Time of this run (s)", ylabel=f"Ground acceleration {a} (g)")
        axes[k].margins(y=.2)
        row = fit[event, c]
        axes[k + 2].axvspan(float(row["period_from_s"]), float(row["period_to_s"]), color="#dde6ea", linewidth=0, label="Periods that count, Tn to √Rμ · T1")
        axes[k + 2].plot(spectra["period_s"], spectra["target_g"], color=book.INK, linewidth=1.8, label="NBC target, C(T) / Ωu")
        axes[k + 2].plot(spectra["period_s"], spectra[f"{event} {c}"], color=book.COLOURS[k], linewidth=1.4, label=f"Record in {a}, mean / target {float(row['mean_record_over_target']):.2f}")
        axes[k + 2].set(xlabel="Period (s)", ylabel="Spectral acceleration (g)", xlim=(0, 6), ylim=(0, 1))
    for ax in axes:
        book._legend(ax, loc="upper right")
    return fig


def _marked(ax, time, series, colour, label, unit, form):
    """One history with its largest value marked."""
    at = int(abs(series).argmax())
    ax.plot(time, series, color=colour, linewidth=1, label=label)
    ax.plot(time[at], series[at], "o", color=book.INK, markersize=5, label=f"Largest {abs(series[at]):{form}} {unit} at {time[at]:.2f} s")
    ax.set(xlabel="Time of this run (s)", ylabel=f"{label} ({unit})")
    ax.margins(y=.25)
    book._legend(ax, loc="upper right", ncols=2)


def _top(run):
    """Movement of the top storey: recorded displacement and acceleration, and the velocity as the slope of the displacement."""
    fig, axes = book._figure(2, 3, (9.2, 6.6))
    for k, a in enumerate(book.AXES):
        moved = run["disp"][a][-1]
        for row, (series, label, unit, form) in enumerate(((1e3 * moved, "Displacement", "mm", ",.0f"), (np.gradient(moved, run["time"]), "Velocity", "m/s", ".2f"), (run["accel"][a][-1] / GRAVITY_M_S2, "Acceleration", "g", ".2f"))):
            _marked(axes[2 * row + k], run["time"], series, book.COLOURS[k], f"{label} {a}", unit, form)
    return fig


def _base(run):
    """Base shear and, when the storey forces were recorded, the overturning moment at the base."""
    fig, axes = book._figure(2, 2 if run["forces"] is not None else 1, SHEET)
    for k, a in enumerate(book.AXES):
        _marked(axes[k], run["time"], run["shear"][a] / 1e3, book.COLOURS[k], f"Base shear {a}", "MN", ".1f")
        if run["forces"] is not None:
            _marked(axes[2 + k], run["time"], book._base_moment(run, a) / 1e3, book.COLOURS[k], f"Overturning moment {a}", "MN·m", ",.0f")
    return fig


def _layouts(run, name):
    """Profiles of M0 to M6 for the earthquake and direction of this run, when all seven are finished."""
    file, label, limit = LAYERS[name]
    path = SETS / str(run["plan"]["event"]).replace(" ", "-") / f"{file}.csv"
    table = book._table(path) if path.is_file() else None
    way = run["plan"]["orientation"]
    if table is None or any(f"{m}_{way}_X" not in table for m in size_results.LAYOUTS):
        return None
    fig, axes = book._figure(2, 1, SHEET)
    for ax, a in zip(axes, book.AXES):
        for colour, m in zip(("#191919", *book.COLOURS), size_results.LAYOUTS):
            ax.plot(table[f"{m}_{way}_{a}"], table["storey"], color=colour, linewidth=2.2 if m == "M0" else 1.4, linestyle="--" if m == "M0" else "-", label=m)
        if limit:
            ax.axvline(limit, color=size_results.RED, linestyle=":", linewidth=1.4, label=f"Limit {limit:g} %")
        ax.set(xlabel=f"{label}, direction {a}", ylabel="Storey", ylim=(.5, 25.5))
        ax.set_xlim(left=0)
        book._legend(ax, loc="best")
    return fig


def figure(name, run):
    """One curve of a run, or None when the run has no such record. [REF docs/source/components/ui/response_curves.py.md]"""
    if name == EARTHQUAKE:
        return _earthquake(run)
    if name in LAYERS:
        return _layouts(run, name)
    if name in (TOP, BASE):
        return (_top if name == TOP else _base)(run)
    return next(draw for _, title, draw in book.FIGURES if title == name)(run)


# --- tab ---

class ResponseCurves:
    """Runs, values, list of required results and one curve. [REF docs/source/components/ui/response_curves.py.md]"""

    def __init__(self, book_of_tabs, outputs, pool):
        import tkinter as tk
        from tkinter import ttk

        self.outputs, self.pool, self.seen, self.lines, self.shown = Path(outputs), pool, None, [], []
        self.canvas, self.drawn, self.held, self.ticket = None, None, (None, None), 0
        self.box = box = ttk.Frame(book_of_tabs, name="response_curves", padding=(0, 6))
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=(2, 4))
        self.filters = table_filters.Filters(bar, ("Layout", "Earthquake", "Direction", "Bars"), self.fill)
        self.filters.box.pack(side="left", padx=(0, 12))
        ttk.Label(bar, text="Curve").pack(side="left", padx=(0, 3))
        self.curve = tk.StringVar(box, CURVES[0][0])
        made = ttk.Combobox(bar, textvariable=self.curve, values=[name for name, _ in CURVES], state="readonly", width=56, height=32)
        made.pack(side="left")
        made.bind("<<ComboboxSelected>>", lambda e: self.show())
        self.note = ttk.Label(box, foreground="#865600", wraplength=1400, text=size_results.REAL)
        self.note.pack(fill="x", pady=(0, 4))
        halves = ttk.Panedwindow(box, orient="horizontal")
        halves.pack(fill="both", expand=True)
        left, self.right = ttk.Panedwindow(halves, orient="vertical"), ttk.Frame(halves, width=820)
        self.right.pack_propagate(False)

        def share(event):
            if event.width > 400:                                             # the lists ask for more than half of the window
                halves.unbind("<Configure>")
                halves.after_idle(lambda: halves.winfo_exists() and halves.sashpos(0, int(.42 * event.width)))

        halves.bind("<Configure>", share)
        halves.add(left, weight=2)
        halves.add(self.right, weight=3)

        def tree(parent, columns, height):
            frame = ttk.Frame(parent)
            grid = ttk.Treeview(frame, columns=tuple(columns), show="headings", height=height, selectmode="browse")
            for head, width in columns.items():
                wide = width > 100
                grid.heading(head, text=head, anchor="w" if wide else "center")
                grid.column(head, width=width, minwidth=width, anchor="w" if wide else "center", stretch=wide)
            for way, side, fill, view in (("horizontal", "bottom", "x", grid.xview), ("vertical", "right", "y", grid.yview)):
                scroll = ttk.Scrollbar(frame, orient=way, command=view)
                scroll.pack(side=side, fill=fill)
                grid.configure(**{fill + "scrollcommand": scroll.set})
            grid.pack(fill="both", expand=True)
            grid.tag_configure("odd", background="#edf5f8")
            grid.tag_configure("open", background="#fff0cc", foreground="#784000")
            return frame, grid

        frame, self.grid = tree(left, COLUMNS, 8)
        left.add(frame, weight=1)
        pages = ttk.Notebook(left)
        left.add(pages, weight=2)
        frame, self.values = tree(pages, {"Group": 84, "Item": 210, "Value": 250, "Source": 290}, 14)
        pages.add(frame, text="  Values of this run  ")
        frame, self.list = tree(pages, {"Group": 84, "Result": 300, "State": 50, "Code, guideline or paper": 330, "Curve": 300, "Also in": 300}, 14)
        pages.add(frame, text="  Results that codes and papers ask for  ")
        for k, r in enumerate(required()):
            self.list.insert("", "end", values=(r["group"], r["result"], r["state"], r["source"], r["curve"], r["place"]), tags=("open",) if r["state"] == "Open" else ("odd",) if k % 2 else ())
        self.grid.bind("<<TreeviewSelect>>", lambda e: self.show())
        self.list.bind("<<TreeviewSelect>>", lambda e: self.pick())
        box.bind("<Map>", lambda e: self.open())

    def open(self):
        """Read the list of finished runs when the tab is seen, and again when a run was added. [REF docs/source/components/ui/response_curves.py.md]"""
        place = size_results.folder(self.outputs)
        file = place / "Response.csv"
        stamp = place, file.stat().st_mtime_ns if file.is_file() else 0
        if stamp != self.seen:
            self.seen = stamp
            show = size_results._show
            self.lines = [{"run": r["run"], "Layout": r["layout"], "Earthquake": r["event"], "Direction": r["direction"], "Part": r["part"], "Bars": size_results.bar_name(r.get("bars")),
                           "Top X (mm)": show(r["top_X_mm"], ",.0f"), "Top Y (mm)": show(r["top_Y_mm"], ",.0f"), "Highest D/C": show(r["highest_use"], ".2f")} for r in reversed(size_results.read(place)["Response"])]
            self.fill()

    def refresh(self):
        """Look for a newly finished run while the tab is on the screen. [REF docs/source/components/ui/response_curves.py.md]"""
        if self.box.winfo_ismapped():
            self.open()

    def fill(self):
        """Show the runs that fit the filters. [REF docs/source/components/ui/response_curves.py.md]"""
        before = self.chosen()
        self.filters.offer(self.lines)
        self.shown = self.filters.keep(self.lines)
        self.grid.delete(*self.grid.get_children())
        for k, r in enumerate(self.shown):
            self.grid.insert("", "end", iid=r["run"], values=[r[c] for c in COLUMNS], tags=("odd",) if k % 2 else ())
        if self.shown:
            self.grid.selection_set(before if self.grid.exists(before or "") and before else self.shown[0]["run"])

    def chosen(self):
        """The marked run, or None. [REF docs/source/components/ui/response_curves.py.md]"""
        return next(iter(self.grid.selection()), None)

    def pick(self):
        """Show the curve of the marked line in the list of required results. [REF docs/source/components/ui/response_curves.py.md]"""
        picked = self.list.selection()
        name = self.list.item(picked[0])["values"][4] if picked else ""
        if name and name != self.curve.get():
            self.curve.set(name)
            self.show()

    def show(self):
        """Read the marked run beside the form and draw the chosen curve. [REF docs/source/components/ui/response_curves.py.md]"""
        name = self.chosen()
        if not name:
            return
        self.ticket += 1
        if self.held[0] == name:
            self.draw(self.held[1])
            return
        self.note.configure(text="Reading the histories of this run.")
        folder = size_results.case_folder(self.outputs, name)
        self._wait(self.pool.submit(book.load_run, folder) if folder else None, self.ticket, name)

    def _wait(self, work, ticket, name):
        if ticket != self.ticket:
            return                                                            # another run was marked meanwhile
        if work is None or work.done() and work.exception():
            self.note.configure(text="The histories of this run are not on this computer. Its tables are in the tab Results.")
            return
        if not work.done():
            self.box.after(100, self._wait, work, ticket, name)
            return
        self.held = name, work.result()                                       # one run at a time keeps the memory small
        run = self.held[1]
        self.values.delete(*self.values.get_children())
        plan = run["plan"]
        for k, row in enumerate((*values(run), *(scale_rows(plan["event"], plan["orientation"]) if (plan["event"], "A") in records() else ()))):
            self.values.insert("", "end", values=row, tags=("odd",) if k % 2 else ())
        self.draw(run)

    def draw(self, run):
        """Put one curve into the window. [REF docs/source/components/ui/response_curves.py.md]"""
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        from components.ui.member_details_tab import MemberDetails

        if self.canvas:
            self.canvas.get_tk_widget().destroy()
            self.canvas = None
        name = self.curve.get()
        made = figure(name, run)
        self.drawn = self.chosen(), name
        if made is None:
            self.note.configure(text="Comparison needs all seven layouts of this earthquake and direction." if name in LAYERS else f"{run['plan'].get('layout', 'This layout')} has no record for this curve, for example no dampers.")
            return
        self.note.configure(text=size_results.REAL)
        made.suptitle(f"{name} · {self.drawn[0].removeprefix('OutriggerBeamsT3_').replace('_ULS_', ' part ').replace('_', ' ')}", fontsize=10, fontweight="bold", color=size_results.INK)
        width, height = made.get_size_inches()
        self.canvas = FigureCanvasTkAgg(made, master=self.right)
        widget = self.canvas.get_tk_widget()
        widget.configure(width=400, height=300)
        widget.bind("<Configure>", lambda e, f=made, c=self.canvas, s=(width, height): MemberDetails.fit(f, c, s, e.width, e.height), add="+")
        widget.pack(fill="both", expand=True)
