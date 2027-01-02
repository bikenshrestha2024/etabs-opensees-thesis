"""Studio 47. [REF docs/source/components/ui/nbc_view.py.md]"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

from components.ui import nbc_book as book

TEAL, BLUE, GOLD = "#07566b", "#2875a7", "#ac5018"
DEFAULTS = {"Member limits": "D/C", "NLTHA checks": "D/C", "NLTHA windows": "D/C", "References": "Reference ratio",
            "Native strains": "Reference ratio", "Calculation audit": "Force factor", "System benchmark": "Dual V (kN)",
            "Drift and shear": "Peak (%)", "Linear checks": "D/C", "FVD demand": "Force D/C",
            "Section comparisons": "Reference ratio", "Wall envelopes": "Model Fy D/C", "Run plan": "Window (s)",
            "Transfer review": "Reference ratio", "Motion coverage": "Windows",
            "Seismic weights": "W (kN)", "Periods": "Adopted (s)", "Rayleigh steps": "d (mm)",
            "ESM storeys": "Shear (kN)", "MRSM storeys": "Shear (kN)",
            "MRSM modes": "Cumulative (%)", "ESM factors": "Base shear (kN)", "Gravity": "Applied (kN)"}
FILTERS = ("Bars", "Planned bars", "State", "Axis", "Eccentricity", "Method", "Interval", "Region", "Action")
HINTS = {"Member limits": "Peak by installed bar schedule. Select a row to read the design checks still needed.",
         "Native strains": "Direct material peaks can occur at different times and locations. Use cover or web limits outside confinement.",
         "Section comparisons": "Forces and time belong to the new peak only. The earlier and transfer peaks can occur elsewhere. Select a row for strength and sign conventions.",
         "Wall envelopes": "Whole pier N–M only. Corrected E = 200,000 MPa. Model J2 uses 345 MPa. Legacy uses the wrong modulus. See Transfer review for shear.",
         "Calculation audit": "Arithmetic only. Inspect differences beyond 0.001 kN or 0.000001 for time in seconds and factors.",
         "System benchmark": "NBC Table 5-2 rows 20 and 10 at fixed weight, spectrum and period. Confirm system eligibility separately.",
         "NLTHA windows": "One paired ULS interval per row. Parts and swaps are not independent earthquakes.",
         "NLTHA checks": book.WALL_SCREEN,
         "Run plan": "Published plan only. Blank order identifies an original interval. Planned bars enter member peaks only after installation is verified.",
         "Analysis settings": "Line bars and Paired share the published analysis inputs. The reinforcement files differ.",
         "FVD demand": "Peaks can belong to different devices. Force and displacement are separate checks.",
         "Periods": "Compare the empirical cap, saved static Rayleigh period and modal period separately.",
         "Seismic weights": "Active mass excludes restrained translations. Full gravity retains the full live load.",
         "ESM factors": "ULS ESM is a benchmark for this tower. See Method checks for applicability.",
         "MRSM scaling": "Inspect both signs of eccentricity. Force scaling does not increase drift.",
         "MRSM modes": "Modal mass and the 90% cutoff refer to one direction."}


def formatted(v):
    """Format cells without hiding small modal participation. [REF docs/source/components/ui/nbc_view.py.md]"""
    if v is None or v == "":
        return "—"
    if isinstance(v, float):
        return f"{v:,.8g}" if 0 < abs(v) < .0001 else f"{v:,.7f}".rstrip("0").rstrip(".")
    return str(v)


def linked(layout, label):
    """Locate verified reports and local model views by layout. [REF docs/source/components/ui/nbc_view.py.md]"""
    if layout not in book.LAYOUTS:
        raise ValueError("Unknown layout")
    from components.ui.studio_results import _verified
    if label in ("Excel", "Word"):
        ext = "xlsx" if label == "Excel" else "docx"
        path = book.REPORT / f"{book.BOOK}.{ext}"
        key = path.relative_to(book.PUBLIC).as_posix()
        matches = [r for r in book.sizes._rows(book.PUBLIC / "INDEX.csv")
                   if r["file"] == key and r["state"] == "public copy"]
        if len(matches) == 1 and _verified(path, matches[0]["sha256"]):
            return path
        raise ValueError("Report missing or different from the indexed edition.")
    rel = {"Revit IFC": f"Revit/Member_data/T3_{layout}_data.ifc",
           "Studio Py": f"Studios/Beam_{layout}_OpenSeesPy.osmodel",
           "Studio Tcl": f"Studios/Beam_{layout}_Tcl.ospj"}[label]
    hashes = json.loads((book.STORE / "Views.json").read_bytes())
    for root in (book.ROOT.parent, Path.home() / "Documents/ChatGPT/Opensees"):
        path = root / "outputs/OutriggerBeams/T3" / rel
        if _verified(path, hashes.get(rel)):
            return path
    raise ValueError("The matching local model view is unavailable. Geometry and member data are separate from results.")


class Viewer:
    """Read-only tables, charts and calculation details. [REF docs/source/components/ui/nbc_view.py.md]"""
    def __init__(self, win):
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        from matplotlib.figure import Figure
        self.win = win
        win.title(f"OpenSees Studio  |  {book.TITLE}")
        win.geometry(f"{min(1510, win.winfo_screenwidth()-40)}x{min(914, win.winfo_screenheight()-115)}")
        win.minsize(860, 572)
        frame = ttk.Frame(win, padding=12)
        frame.pack(fill="both", expand=True)
        bar = ttk.Frame(frame)
        bar.pack(fill="x")
        ttk.Label(bar, text=book.TITLE, foreground=TEAL, font=("Segoe UI", 15, "bold")).pack(side="left")
        from components.ui import matched62
        ttk.Button(bar, text="M0 comparison", command=lambda: matched62.show(win)).pack(side="left", padx=6)
        for key in ("Revit IFC", "Studio Tcl", "Studio Py", "Word", "Excel"):
            ttk.Button(bar, text=key, width=10, command=lambda k=key: self.open(k)).pack(side="right", padx=2)
        self.scope = ttk.Label(frame, text=book.NOTICE, foreground=GOLD, wraplength=1110)
        self.scope.pack(anchor="w", pady=(4, 9))
        selector = ttk.Frame(frame)
        selector.pack(fill="x")
        self.layout = self.combo(selector, "Layout", 6, self.load, book.LAYOUTS)
        self.section = self.combo(selector, "Table", 24, self.reset)
        self.metric = self.combo(selector, "Chart", 21, self.draw)
        ttk.Button(selector, text="Reload", command=self.load).pack(side="left", padx=6)
        self.filters = ttk.Frame(frame)
        self.filters.pack(fill="x", pady=(7, 3))
        self.note = ttk.Label(frame, foreground=TEAL, wraplength=1050)
        self.note.pack(anchor="w", pady=4)
        split = ttk.Panedwindow(frame, orient="vertical")
        split.pack(fill="both", expand=True)
        top = ttk.Frame(split)
        self.grid = ttk.Treeview(top, show="headings", height=9, selectmode="browse")
        self.grid.grid(row=0, column=0, sticky="nsew")
        self.grid.bind("<<TreeviewSelect>>", self.detail)
        self.grid.tag_configure("odd", background="#eaf3f6")
        self.grid.tag_configure("over", background="#ffe9cc", foreground="#873413")
        sy = ttk.Scrollbar(top, command=self.grid.yview)
        sy.grid(row=0, column=1, sticky="ns")
        sx = ttk.Scrollbar(top, orient="horizontal", command=self.grid.xview)
        sx.grid(row=1, column=0, sticky="ew")
        self.grid.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        top.rowconfigure(0, weight=1)
        top.columnconfigure(0, weight=1)
        split.add(top, weight=4)
        low = ttk.Panedwindow(split, orient="horizontal")
        box = ttk.Frame(low)
        self.fig = Figure(figsize=(7, 2.6), dpi=95, layout="constrained")
        self.canvas = FigureCanvasTkAgg(self.fig, master=box)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        low.add(box, weight=3)
        details = ttk.Frame(low, padding=(10, 0))
        ttk.Label(details, text="Selected calculation", foreground=TEAL, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.info = tk.Text(details, width=41, height=9, wrap="word", relief="flat", padx=8, pady=6,
                            font=("Segoe UI", 10), foreground="#193648")
        self.info.tag_configure("key", foreground=TEAL, font=("Segoe UI", 10, "bold"))
        scroll = ttk.Scrollbar(details, command=self.info.yview)
        self.info.configure(yscrollcommand=scroll.set, state="disabled")
        scroll.pack(side="right", fill="y")
        self.info.pack(fill="both", expand=True)
        low.add(details, weight=2)
        split.add(low, weight=5)
        self.load()

    def combo(self, holder, title, width, callback, choices=()):
        ttk.Label(holder, text=title).pack(side="left", padx=(0, 4))
        box = ttk.Combobox(holder, width=width, values=choices, state="readonly")
        box.pack(side="left", padx=(0, 9))
        if choices:
            box.current(0)
        box.bind("<<ComboboxSelected>>", lambda e: callback())
        return box

    def open(self, label):
        try:
            path = linked(self.layout.get(), label)
            if label in ("Excel", "Word"):
                os.startfile(path)
            else:
                # Reveal rather than auto-start a model application or script.
                import subprocess
                subprocess.Popen(["explorer.exe", "/select,", str(path)])
        except (ValueError, OSError, KeyError) as exc:
            messagebox.showwarning(book.TITLE, str(exc), parent=self.win)

    def load(self):
        prev = self.section.get()
        try:
            self.tables = {k: book.displayed(rows) for k, rows in book.tables(self.layout.get()).items()}
            self.scope.configure(text=book.NOTICE + "\n" + book.section_summary(self.tables))
            self.tables["Acceptance guide"] = book.policy()
        except (OSError, ValueError, KeyError, IndexError) as exc:
            self.scope.configure(text=book.NOTICE)
            self.tables = {"Unavailable": [{"Problem": str(exc)}]}
        self.section.configure(values=tuple(self.tables))
        self.section.set(prev if prev in self.tables else next(iter(self.tables)))
        self.reset()

    def reset(self):
        self.source = self.tables[self.section.get()]
        for w in self.filters.winfo_children():
            w.destroy()
        self.filter_boxes = {}
        for key in FILTERS:
            options = list(dict.fromkeys(str(r[key]) for r in self.source if key in r and r[key]))
            if len(options) > 1:
                box = self.combo(self.filters, key, {"Interval": 24, "Region": 14, "Bars": 11, "Action": 17, "Planned bars": 21}.get(key, 9), self.fill, ["All", *options])
                self.filter_boxes[key] = box
                if key == "Action" and self.section.get() == "Section comparisons":
                    box.set(options[0])
                if key in ("State", "Axis", "Eccentricity") and self.section.get() not in ("Calculation audit", "System benchmark"):
                    box.set(next((x for x in ("ULS", "X", "E0") if x in options), options[0]))
        columns = list(self.source[0]) if self.source else []
        numeric = [k for k in columns if any(isinstance(r.get(k), (int, float)) for r in self.source)]
        self.metric.configure(values=numeric)
        pref = DEFAULTS.get(self.section.get())
        fallback = "" if self.section.get() in ("Section comparisons", "Wall envelopes") else next(iter(numeric), "")
        self.metric.set(pref if pref in numeric else fallback)
        self.grid.delete(*self.grid.get_children())
        self.grid.configure(columns=columns)
        for k in columns:
            self.grid.heading(k, text=k)
            width = max(len(k), max(len(formatted(r.get(k))) for r in self.source))
            self.grid.column(k, width=min(390, max(92, 8 * width + 18)), stretch=False,
                             anchor="e" if k in numeric else "w")
        self.fill()

    def fill(self):
        self.grid.delete(*self.grid.get_children())
        self.rows = [r for r in self.source if all(box.get() in ("All", str(r.get(k))) for k, box in self.filter_boxes.items())]
        for i, r in enumerate(self.rows):
            over = r.get("Arithmetic") == "Inspect" or any(
                (k.endswith("D/C") or k in ("Reference ratio", "Earlier peak", "Transfer peak"))
                and isinstance(v, (int, float)) and v > 1 for k, v in r.items())
            self.grid.insert("", "end", iid=str(i), values=[formatted(v) for v in r.values()],
                             tags=("over" if over else "odd" if i % 2 else "even",))
        hint = HINTS.get(self.section.get(), "Scroll across for all columns. Select a row for its values and calculation basis.")
        if not self.rows:
            hint = "No FVD in this layout." if self.section.get() == "FVD demand" and self.layout.get() in ("M0","M1","M3","M5") else "No matching evidence."
        self.note.configure(text=f"{len(self.rows)} rows   ·   " + hint)
        if self.rows:
            self.grid.selection_set("0")
        self.detail()
        self.draw()

    def detail(self, event=None):
        picked = self.grid.selection()
        self.info.configure(state="normal")
        self.info.delete("1.0", "end")
        if picked:
            for name, value in self.rows[int(picked[0])].items():
                self.info.insert("end", name + "   ", "key")
                self.info.insert("end", formatted(value) + "\n")
        self.info.configure(state="disabled")

    def draw(self):
        self.fig.clear()
        ax = self.fig.add_subplot()
        field = self.metric.get()
        rows = [r for r in self.rows if isinstance(r.get(field), (float, int)) and math.isfinite(r[field])]
        if not rows:
            ax.set_axis_off()
            note = "Read the selected row for details." if self.rows else self.note.cget("text")
            if self.rows and self.section.get() in ("Section comparisons", "Wall envelopes"):
                note = "The selected comparison is pending. See Evidence for coverage."
            ax.text(.04, .82, note,
                    transform=ax.transAxes, color=TEAL)
        else:
            horizontal = self.section.get() in ("Seismic weights", "ESM storeys", "MRSM storeys", "Rayleigh steps")
            mode = self.section.get() == "MRSM modes"
            section = self.section.get()
            series = {"Section comparisons": (("Reference ratio", "Reference ratio"), ("Earlier peak", "Earlier peak"),
                                               ("Transfer peak", "Transfer peak")),
                      "Wall envelopes": (("Expected D/C", "379.5 MPa"), ("Model Fy D/C", "345 MPa"),
                                         ("Reduced Fy D/C", "310.5 MPa"))}.get(section, ())
            if field in dict(series):
                for (column, label), offset, color in zip(series, (-.25, 0, .25), (TEAL, BLUE, GOLD)):
                    values = [(i, r[column]) for i, r in enumerate(rows) if r[column] is not None]
                    ax.bar([i + offset for i, _ in values], [v for _, v in values], .24, color=color, label=label)
                labels = [f"{r['Interval']} · {r['Action']}" if self.filter_boxes.get("Action") and self.filter_boxes["Action"].get() == "All"
                          else r["Interval"] for r in rows]
                ax.set_xticks(range(len(rows)), labels, rotation=25, ha="right", fontsize=7)
                ax.axhline(1, color=GOLD, linestyle="--")
                ax.set_ylabel("Reference ratio")
                ax.legend(fontsize=8, ncol=3)
            elif self.section.get() == "System benchmark" and field in ("Dual V (kN)", "Wall V (kN)"):
                for offset, column, color, label in ((-.18, "Dual V (kN)", TEAL, "Dual · row 20"),
                                                       (.18, "Wall V (kN)", BLUE, "Wall · row 10")):
                    ax.bar([i + offset for i in range(len(rows))], [r[column] for r in rows], .35, color=color, label=label)
                ax.set_xticks(range(len(rows)), [f"{r['State']} {r['Axis']}" for r in rows])
                ax.set_ylabel("Base shear (kN)")
                ax.legend(fontsize=8, ncol=2)
            elif horizontal or mode:
                groups = {}
                for r in rows:
                    groups.setdefault(" ".join(str(r[k]) for k in ("State", "Axis", "Eccentricity") if k in r), []).append(r)
                for name, sub in groups.items():
                    x, y = [r[field] for r in sub], [int(r["Mode" if mode else "Storey"]) for r in sub]
                    ax.plot(*( (y, x) if mode else (x, y)), ".-", label=name or field, linewidth=1.25)
                if len(groups) > 1:
                    ax.legend(fontsize=7, ncol=2)
                if mode and field == "Cumulative (%)":
                    ax.axhline(90, color=GOLD, linestyle="--")
                ax.set(xlabel="Mode" if mode else field, ylabel=field if mode else "Storey")
            else:
                labels = [" · ".join(str(r[k]) for k in ("Bars", "Earthquake", "Member", "Interval", "Region") if k in r) or
                          " ".join(str(r[k]) for k in ("State", "Axis", "Eccentricity") if k in r)
                          or str(i+1) for i, r in enumerate(rows)]
                colors = {"Original": "#74588f", "Earlier": BLUE, "Paired": "#b47923", "Unverified": GOLD}
                ax.bar(range(len(rows)), [r[field] for r in rows],
                       color=[colors.get(r.get("Bars", r.get("Planned bars", "").split(" · ")[0]), TEAL) for r in rows])
                if len(rows) <= 24:
                    ax.set_xticks(range(len(rows)), labels, rotation=28, ha="right", fontsize=7)
                else:
                    ax.set_xlabel("Table row with a value")
                if field.endswith("D/C") or field == "Reference ratio":
                    ax.axhline(1, color=GOLD, linestyle="--")
                ax.set_ylabel(field)
            ax.set_title(self.layout.get() + "   /   " + self.section.get(), loc="left", fontsize=10, color=TEAL)
            ax.grid(alpha=.18)
            ax.set_axisbelow(True)
            ax.spines[["top", "right"]].set_visible(False)
        self.canvas.draw_idle()


def launch(parent=None):
    """Open a read-only book without solver commands. [REF docs/source/components/ui/nbc_view.py.md]"""
    win = tk.Tk() if parent is None else tk.Toplevel(parent)
    win.title(book.TITLE)
    win.viewer = Viewer(win)
    if parent is None:
        win.mainloop()
    return win
