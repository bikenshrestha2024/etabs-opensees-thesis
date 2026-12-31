"""Tab of the run form: strengths, cover, bars, hoops, drawings and curves of every member, M0 to M6.

The tab only reads. The data come from ``member_details``, the drawings from ``member_drawings`` and the recorded loops from the files of
finished runs. It draws nothing until it is opened.

[REF docs/source/components/ui/member_details_tab.py.md]
"""
from __future__ import annotations

import os
from pathlib import Path

from components.nbc105 import member_details as details
from components.nonlinear_time_history import member_loops
from components.ui import member_drawings as drawings

LAYOUTS = tuple(f"M{k}" for k in range(7))
NO_RUN = "Calculated only"
REPORT = Path(__file__).resolve().parents[2] / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/MEMBER_DETAILS"
WIDTHS = {"Layout": 5, "Type": 14, "Storey": 5, "Member": 27, "Zone": 9, "View": 18, "Earthquake run": 24}


def finished(outputs):
    """Finished runs with these sizes: the ones of the queue and the earlier ones. [REF docs/source/components/ui/member_details_tab.py.md]"""
    from components.ui import run_queue

    root = Path(outputs, run_queue.QUEUE)
    return [dict(r, root=root) for r in run_queue.board(root) if r["state"] == "DONE"] + run_queue.finished_before(outputs)


def label(run):
    """Short name of a run. [REF docs/source/components/ui/member_details_tab.py.md]"""
    return f"{run['layout']} {run['event']} {run['orientation']}" + (f" part {run['part']}" if run["part"] > 1 else "")


class MemberDetails:
    """Choices, table and drawing of one member. [REF docs/source/components/ui/member_details_tab.py.md]"""

    def __init__(self, book, outputs, pool):
        import tkinter as tk
        from tkinter import ttk

        self.outputs, self.pool, self.canvas, self.runs, self.ticket, self.figure = Path(outputs), pool, None, {}, 0, None
        self.box = box = ttk.Frame(book, name="member_details", padding=(0, 6))
        choices = ttk.Frame(box)
        choices.pack(fill="x", pady=(2, 4))
        self.values, self.boxes = {}, {}
        for name, width in WIDTHS.items():
            ttk.Label(choices, text=name).pack(side="left", padx=(0, 3))
            self.values[name] = tk.StringVar(box)
            made = self.boxes[name] = ttk.Combobox(choices, textvariable=self.values[name], state="readonly", width=width, height=26)
            made.pack(side="left", padx=(0, 8))
            made.bind("<<ComboboxSelected>>", lambda e, n=name: self.choose(**{n: self.values[n].get()}))
        for text, work in (("Save picture", self.ask), ("Excel", lambda: self.report("xlsx")), ("Word", lambda: self.report("docx"))):
            ttk.Button(choices, text=text, command=work, width=len(text) + 1).pack(side="left", padx=(0, 4))
        self.note = ttk.Label(box, foreground="#435a66", wraplength=1350)
        self.note.pack(fill="x", pady=(0, 4))
        halves = ttk.Panedwindow(box, orient="horizontal")
        halves.pack(fill="both", expand=True)
        left, self.right = ttk.Frame(halves), ttk.Frame(halves)
        halves.add(left, weight=1)
        halves.add(self.right, weight=3)
        self.data = ttk.Treeview(left, columns=("Group", "Item", "Value"), show="headings", height=20)
        for name, width in (("Group", 88), ("Item", 226), ("Value", 270)):
            self.data.heading(name, text=name)
            self.data.column(name, width=width, minwidth=width, anchor="w", stretch=name == "Value")
        for way, side, fill, view in (("horizontal", "bottom", "x", self.data.xview), ("vertical", "right", "y", self.data.yview)):
            bar = ttk.Scrollbar(left, orient=way, command=view)
            bar.pack(side=side, fill=fill)
            self.data.configure(**{fill + "scrollcommand": bar.set})
        self.data.pack(fill="both", expand=True)
        self.data.tag_configure("odd", background="#edf5f8")
        self.box.bind("<Map>", lambda e: self.open())

    def open(self):
        """Fill the tab when it is seen for the first time, and look for newly finished runs each time. [REF docs/source/components/ui/member_details_tab.py.md]"""
        self.runs = {label(r): r for r in finished(self.outputs)}
        if self.values["Layout"].get():
            self._list_runs()
            return
        self.boxes["Layout"]["values"] = LAYOUTS
        self.choose(Layout="M0", View="Overview")

    def _pick(self, name, options):
        """Offer the options and keep the present choice when it is one of them."""
        box = self.boxes[name]
        box.configure(values=options, state="readonly" if len(options) > 1 else "disabled")
        if self.values[name].get() not in options:
            self.values[name].set(options[0])
        return self.values[name].get()

    def _list_runs(self):
        layout = self.values["Layout"].get()
        self._pick("Earthquake run", (NO_RUN, *(name for name, r in self.runs.items() if r["layout"] == layout)))

    def choose(self, **wanted):
        """Set one or more choices and show the member. [REF docs/source/components/ui/member_details_tab.py.md]"""
        for name, value in wanted.items():
            self.values[name].set(value)
        layout = self.values["Layout"].get()
        family = self._pick("Type", tuple(f for f in details.FAMILIES if details.members(layout, f)))
        storey = int(self._pick("Storey", tuple(map(str, details.storeys(layout, family)))))
        self._pick("Member", tuple(m["member"] for m in details.members(layout, family, storey)))
        member = self.member()
        self._pick("Zone", details.ZONES if family == "Beam" and member["middle"] else ("START", "END") if family == "Beam" and member["end"] else ("START",))
        self._pick("View", drawings.views(family))
        self._list_runs()
        self.show()

    def member(self):
        """The chosen member. [REF docs/source/components/ui/member_details_tab.py.md]"""
        v = {k: x.get() for k, x in self.values.items()}
        return next(m for m in details.members(v["Layout"], v["Type"], int(v["Storey"])) if m["member"] == v["Member"])

    def show(self):
        """Fill the table and draw. A recorded loop is read beside the form. [REF docs/source/components/ui/member_details_tab.py.md]"""
        member, zone = self.member(), self.values["Zone"].get()
        self.data.delete(*self.data.get_children())
        group, shade = None, False
        for row in details.rows(member, zone):
            shade = shade if row[0] == group else not shade
            group = row[0]
            self.data.insert("", "end", values=row, tags=("odd",) if shade else ())
        self.ticket += 1
        run = self.runs.get(self.values["Earthquake run"].get())
        if run and self.values["View"].get() in ("Overview", "Hysteresis"):
            self.note.configure(text=f"Reading the recorded loop of {label(run)}.")
            work = self.pool.submit(self._loop, run, member, zone)
            self._wait(work, self.ticket, run)
        else:
            self.say()
            self.draw(None)

    @staticmethod
    def _loop(run, member, zone):
        place = member_loops.folder(run["root"], run["name"], run["orientation"])
        return place and member_loops.read(place, member, zone, label(run))

    def _wait(self, work, ticket, run):
        if ticket != self.ticket:
            return                                                            # another member was chosen meanwhile
        if not work.done():
            self.box.after(120, self._wait, work, ticket, run)
            return
        loop = None if work.exception() else work.result()
        self.say("" if loop else f"{label(run)} has no record of this member, so only the calculated loop is shown.")
        self.draw(loop)

    def say(self, text=""):
        """Show a message, or what the strengths mean. [REF docs/source/components/ui/member_details_tab.py.md]"""
        self.note.configure(text=text or "Grade M45 is the cube strength. NLTHA uses the cylinder strength: 36 MPa in the cover and the higher confined strength inside the hoops. "
                                         "Gravity, ESM and MRSM use the design stresses. Drawings show the bars as they have to be built. A row names every place where the running NLTHA differs. Hooks, laps and end plates belong to the detailing.")

    def draw(self, loop):
        """Draw the chosen view. [REF docs/source/components/ui/member_details_tab.py.md]"""
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

        view = self.values["View"].get()
        self.figure = drawings.figure(self.member(), self.values["Layout"].get(), view, self.values["Zone"].get(), loop)
        if self.canvas:
            self.canvas.get_tk_widget().destroy()
        self.canvas = FigureCanvasTkAgg(self.figure, master=self.right)
        widget = self.canvas.get_tk_widget()
        widget.configure(width=400, height=300)                               # the pane decides the size, not the figure
        widget.bind("<Configure>", lambda e, f=self.figure, c=self.canvas, s=drawings.SHEET.get(view, drawings.ONE): self.fit(f, c, s, e.width, e.height), add="+")
        widget.pack(fill="both", expand=True)

    @staticmethod
    def fit(figure, canvas, sheet, width, height):
        """Scale letters and lines with the pane, so that the sheet looks the same in every window. [REF docs/source/components/ui/member_details_tab.py.md]"""
        dpi = max(min(width / sheet[0], height / sheet[1]), 30.)
        figure.set_dpi(dpi)
        figure.set_size_inches(width / dpi, height / dpi, forward=False)
        canvas.draw_idle()

    def report(self, kind):
        """Open the Excel or Word file with all members."""
        path = REPORT / f"Member_Details_M0-M6.{kind}"
        if path.is_file():
            os.startfile(str(path))
        else:
            self.say(f"Not found: {path}")

    def ask(self):
        """Choose a file and save the drawing. [REF docs/source/components/ui/member_details_tab.py.md]"""
        from tkinter import filedialog

        if self.figure is None:
            return
        member = self.member()
        path = filedialog.asksaveasfilename(parent=self.box, defaultextension=".png", initialfile=f"{self.values['Layout'].get()}_{member['family']}_{member['member']}_{self.values['View'].get()}.png".replace(" ", "_"),
                                            filetypes=[("Picture", "*.png"), ("Drawing", "*.svg"), ("PDF", "*.pdf")])
        if path:
            self.save(path)

    def save(self, path):
        """Save the drawing. [REF docs/source/components/ui/member_details_tab.py.md]"""
        self.figure.savefig(path, dpi=200)
        self.note.configure(text=f"Saved: {path}")
