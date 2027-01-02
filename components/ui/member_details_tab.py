"""Tab of the run form: strengths, cover, bars, hoops, drawings and curves of every member, M0 to M6.

The tab only reads. The data come from ``member_details``, the drawings from ``member_drawings`` and the recorded loops from the files of
finished runs. It draws nothing until it is opened.

[REF docs/source/components/ui/member_details_tab.py.md]
"""
from __future__ import annotations

from functools import lru_cache
import json
import math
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


@lru_cache(maxsize=2)
def _ledger(design_path, model_path, digest, stamps):
    """Cache two saved installations. File stamps invalidate a replaced ledger."""
    from components.ui.trial_sizes import _read
    design = _read(design_path, digest)
    model = json.loads(model_path.read_bytes())
    if model["design_sha256"] != digest:
        raise ValueError("Section ledger and bar file differ")
    frames = {(x["kind"], x["member"], x["zone"] or "START"): x for x in design["frame_map"]}
    if len(frames) != len(design["frame_map"]):
        raise ValueError("Ambiguous member zone")
    sections = {s["section_tag"]: s for s in model["layouts"] if s["kind"] in ("BEAM", "COLUMN")}
    return frames, model["frame_section"], sections, design["sections"]


def installed(run, member, zone):
    """Bind a frame zone to the finished model, original design and plotted law. [REF docs/source/components/ui/member_details_tab.py.md]"""
    from components.ui import run_queue
    from components.ui.trial_sizes import _stamp
    folder, identity, schedule = run_queue._selection(run["root"], run)
    design = folder / "Reinforcement_Design.json"
    model = folder / "NONLINEAR_RC" / run["orientation"] / "Designed_Reinforcement_In_Model.json"
    frames, tags, sections, cages = _ledger(design, model, identity["config"]["expected_reinforcement_sha256"],
                                            (_stamp(design), _stamp(model)))
    entry = frames[member["family"].upper(), member["member"], zone]
    tag, = {tags[str(i)] for i in entry["indices"]}
    core = sections[tag]
    s = details.section_of_row(cages[entry["matched_id"]])
    # The seven initial intervals had a third set of zones. Read their ledger directly.
    law = details.curves()["sections"].get(s["id"])
    if ((schedule in ("latest", "paired") and s != details.scheduled(member, zone, schedule))
            or core["kind"] != s["kind"] or not core["core_confined"] or s["id"] != entry["matched_id"]
            or len(s["bars"]) != core["bars"] or s["link_mm"] != core["hoop_mm"] or s["pitch_mm"] != core["spacing_mm"]
            or core["cover_law"][0] != "Concrete01" or core["core_law"][0] != "Concrete04"
            or core["fck_MPa"] != details.CUBE or core["fco_MPa"] != details.curves()["concrete"]["cylinder_MPa"]
            or not 0 < core["eps_cc"] < core["eps_cu"]
            or law is not None and any(not math.isclose(core[k], law[q], rel_tol=1e-6)
                   for k, q in (("fcc_MPa", "fcc"), ("eps_cc", "ecc"), ("eps_cu", "ecu")))):
        raise ValueError("Saved section differs from the plotted law")
    return schedule, s, core


@lru_cache(maxsize=2)
def _wall_ledger(zones, model, digest, stamps):
    """Assign the recorded end-panel material tags by pier, keeping web panels separate."""
    ledger = json.loads(model.read_bytes())
    if ledger["design_sha256"] != digest:
        raise ValueError("Wall ledger belongs to a different design.")
    tags = {r["panel_tag"]: r for r in ledger["layouts"] if r["kind"] == "WALL_END_ZONE"}
    piers = {}
    for panel in json.loads(zones.read_bytes())["panels"]:
        ends = ledger["wall_edge_panels_by_shell"][str(panel["shell_index"])]
        piers.setdefault(panel["pier_id"], set()).update(ends)
    return tags, piers


def _wall_match(run, member, law):
    from components.ui import run_queue
    from components.ui.trial_sizes import _stamp
    try:
        folder, identity, _ = run_queue._selection(run["root"], run)
        zones = folder / "Wall_Boundary_Zones.json"
        model = folder / "NONLINEAR_RC" / run["orientation"] / "Designed_Reinforcement_In_Model.json"
        tags, piers = _wall_ledger(zones, model, identity["config"]["expected_reinforcement_sha256"],
                                   (_stamp(zones), _stamp(model)))
        tag, = piers[member["member"]]
        return all(math.isclose(tags[tag][k], law[q], rel_tol=1e-6)
                   for k, q in (("fcc_MPa", "fcc"), ("eps_cc", "ecc"), ("eps_cu", "ecu")))
    except (OSError, KeyError, IndexError, ValueError, TypeError, AttributeError):
        return False


def property_rows(member, zone, run):
    """Return the displayed schedule and all table values. [REF docs/source/components/ui/member_details_tab.py.md]"""
    rows = details.rows(member, zone)
    frame = member["family"] in ("Beam", "Column")
    schedule = details.DESIGN
    drawing = {}
    prefix = []
    if run and frame:
        try:
            schedule, section, core = installed(run, member, zone)
        except (OSError, KeyError, IndexError, ValueError, TypeError, AttributeError):
            return "unverified", [("Run", "Earthquake", label(run)), ("Run", "Installed section", "Unverified. No saved section attributed.")], {}
        drawing = dict(installed_section=section["id"], installed_core=core)
        prefix = [("Run", "Earthquake", label(run)), ("Run", "Installed section", f"{schedule} · {section['id']}"),
                  ("Run", "Concrete01 cover", f"{core['fco_MPa']:.2f} MPa"),
                  ("Run", "Concrete04 core", f"{core['fcc_MPa']:.3f} MPa"),
                  ("Run", "Peak and limit, core", f"{100*core['eps_cc']:.4f} % and {100*core['eps_cu']:.4f} %")]
        if schedule == "earlier" or section["id"] != details.section_of(member, zone):
            # Placement and the construction drawings belong to the bars of new runs only.
            faces = details.bar_text(section)
            rows = [r for r in rows if r[0] == "Size"]
            rows += details._concrete(dict(fcc=core["fcc_MPa"], ecc=core["eps_cc"], ecu=core["eps_cu"])) + details._bar_steel()
            rows.append(("Cover", "Model cover", f"{section['cover_mm']:g} mm"))
            rows.extend(("Bars", "Around the edge" if member["family"] == "Column" else k.title(), v)
                        for k, v in faces.items() if v)
            loop = details.curves()["loops"].get(section["id"])
            rows += [("Bars", "Total", f"{len(section['bars'])} bars, {section['As_mm2']:,.2f} mm²"),
                     ("Hoops", "Size and spacing", f"Ø{section['link_mm']:g} at {section['pitch_mm']:g} mm"),
                     ("Hoops", "Legs", f"{section['legs_y']} across the width, {section['legs_z']} over the depth")]
            if loop:
                rows += [("Section curve", "Yield curvature", f"{1e3 * loop['yield_curvature']:.2f} per km"),
                         ("Section curve", "Largest moment", f"{max(loop['moment']):,.1f} and {min(loop['moment']):,.1f} kN·m"),
                         ("Section curve", "Axial force", f"{loop['axial_kN']:,.1f} kN")]
            else:
                rows.append(("Section curve", "Calculated loop", "Unavailable for this installed section"))
            rows += details._place(member)
    display = []
    family = member["family"]
    law = None
    if run and not frame:
        prefix.append(("Run", "Earthquake", label(run)))
    if frame and run:
        law = {"fcc": core["fcc_MPa"], "ecc": core["eps_cc"], "ecu": core["eps_cu"]}
    elif frame or family == "Shear wall":
        law = drawings.core_of(member, zone)
    if family == "Shear wall":
        assigned = bool(run and _wall_match(run, member, law))
        drawing["wall_assignment"] = "Assigned" if assigned else "Reference"
        if run:
            prefix.append(("Run", "Wall end law", "Peak stress and strains match the assigned end panels."
                           if assigned else "Unverified. Strengths shown for reference only."))
        display.append(("Hoops", "Drawing", "The two-hoop detail is a drawing reference. It does not establish the simulated confinement."))
    for group, item, value in rows:
        if group == "Damper":
            if item == "Force law":
                d = details.curves()["damper"]
                value = f"F = {d['Cd']:,.0f} · sign(v) · |v|^{d['alpha']:g} kN, v is dashpot velocity in m/s"
            elif item == "Rated force and stroke":
                item = "Force and stroke targets"
            elif item == "Speed at the rated force":
                item = "Dashpot speed at target force"
        if group == "Section curve" and item == "Axial force":
            item = "Local Y test, constant compression"
        if item == "In runs before 1 January 2027":
            item = "Earlier schedule"
        if group == "Concrete" and item == "Cylinder strength, unconfined":
            base = details.curves()["concrete"]["cylinder_MPa"]
            if family == "Shear wall":
                value = f"{base:g} MPa in cover and web. Confinement applies at wall ends."
            elif family == "Coupling beam":
                value = f"{base:g} MPa reference. Shear hinge uses force and rotation."
        if group == "Concrete" and law:
            plain = details.curves()["concrete"]
            if item == "Confined strength inside the hoops":
                value = f"{law['fcc']:.3f} MPa, {law['fcc']/plain['cylinder_MPa']:.3f} × cylinder"
                if family == "Shear wall":
                    item = drawing["wall_assignment"] + " wall end law"
            elif item in ("Strain at the strength", "Strain limit"):
                a, b = ("eps_c0", "ecc") if item == "Strain at the strength" else ("eps_lost", "ecu")
                value = f"{100*plain[a]:.4f} % unconfined, {100*law[b]:.4f} % confined"
        if group == "Concrete" and item == "Elastic modulus":
            item = "Reference elastic modulus"
            if frame:
                concrete = details.curves()["concrete"]
                tangent = core["core_law"][4] / 1000 if run else 2 * concrete["cylinder_MPa"] / concrete["eps_c0"]
                display.append(("Concrete", "Concrete04 initial tangent", f"{tangent:,.0f} MPa"))
        if group == "Cover" and item == "Clear cover to the hoop" and " in the model, as built " in value:
            model, cover = value.split(" in the model, as built ")
            display.append((group, item, model + " in the model"))
            item, value = "Drawn hoop cover", cover
        display.append((group, item, value))
    return schedule, prefix + display, drawing


def _recorded_rows(loop):
    """Signed extrema of the plotted history in display units with times measured from interval start."""
    times = loop["time_s"]
    place = loop["where"]
    if loop.get("tag") is not None:
        place += f" · element {loop['tag']}"
    kind = "samples" if loop["source"] == "Member_History.f32" else "accepted steps"
    rows = [("Run", "Recorder", loop["source"]), ("Run", "Location", place),
            ("Run", "Local time", f"{loop['samples']:,} {kind} from {times[0]:.7g} to {times[-1]:.7g} s")]
    for channel, scale in (("x", loop["scale"]), ("y", 1.)):
        values = loop[channel]
        low, high = (fn(range(len(times)), key=values.__getitem__) for fn in (min, max))
        rows.append(("Run", loop[channel + "label"],
                     f"Min {scale*values[low]:.7g} at {times[low]:.7g} s · max {scale*values[high]:.7g} at {times[high]:.7g} s"))
    if "axial_kN" in loop:
        low, high = loop["axial_kN"]
        rows += [("Run", "Axial force", f"{low:,.6g} to {high:,.6g} kN, tension positive"),
                 ("Run", "Section moment", "Local end force negated at I, retained at J")]
        if loop["axis"] == "Z":
            rows.append(("Run", "Axis", "Local Z recorded. Local Y test omitted from plot."))
        if "cover" in loop:
            v = loop["cover"]
            if v is None:
                rows.append(("Run", "Cover strain", "No verified frame strain comparison"))
            else:
                status = "Cover cutoff reached" if v["flagged"] else "Below cover cutoff"
                rows += [
                    ("Run", "Cover strain in selection", f"{status} · {v['strain']:.5%} / {v['limit']:.5%} = {v['ratio']:.5f}"),
                    ("Run", "Cover peak location", f"Element {v['element']} end {v['end']} at {v['at']:.4f} s · independent of plotted curvature range"),
                    ("Run", "Core at cover peak", f"{v['core']:.5%} / {v['core_limit']:.5%} = {v['core_ratio']:.5f} · compression positive"),
                ]
                if v["flagged"]:
                    rows.append(("Run", "Cover review", f"First at {v['first']:.4f} s · {v['samples']} samples on this segment. Check spalling and bar restraint."))
    if "shell_index" in loop:
        rows.append(("Run", "Wall response", "RC panel includes concrete and reinforcing bars. The separate steel plate is excluded."))
    return rows


class Hand:
    """Zoom and move the drawings of one figure with the mouse. [REF docs/source/components/ui/member_details_tab.py.md]

    The wheel zooms the drawing under the pointer. A drag with the left button moves it, and turns a 3D view. A double click calls ``enlarge`` with its name.
    """

    STEP = 1.25

    def __init__(self, canvas, enlarge):
        self.canvas, self.enlarge, self.free, self.held, self.last = canvas, enlarge, False, None, canvas.figure.axes[0]
        self.links = [canvas.mpl_connect(name, work) for name, work in (("scroll_event", self._wheel), ("button_press_event", self._press),
                                                                        ("motion_notify_event", self._move), ("button_release_event", self._release))]

    def _open_up(self):
        """Keep the places of the drawings on the sheet, and let each one fill its own part of it."""
        if self.free:
            return
        self.free, figure = True, self.canvas.figure
        figure.get_layout_engine().execute(figure)
        figure.set_layout_engine("none")
        for ax in figure.axes:
            for text in ax.texts:                                             # words must not run into the next drawing
                for part in (text, getattr(text, "arrow_patch", None)):
                    if part is not None:
                        part.set_clip_path(ax.patch)
                        part.set_clip_on(True)
            if ax.name != "3d" and ax.get_aspect() != "auto":
                ax.set_adjustable("datalim")
                ax.apply_aspect()

    def zoom(self, factor, ax=None, at=None):
        """Show ``ax`` larger by ``factor`` around the pixel ``at``, or around its middle."""
        self._open_up()
        self.last = ax = ax or self.last
        if ax.name == "3d":
            for low, high, put in ((*ax.get_xlim3d(), ax.set_xlim3d), (*ax.get_ylim3d(), ax.set_ylim3d), (*ax.get_zlim3d(), ax.set_zlim3d)):
                middle, half = (low + high) / 2, (high - low) / 2 / factor
                put(middle - half, middle + half, view_margin=0)
            for part in (*ax.collections, *ax.lines):
                wide = part.get_linewidth()
                part.set_linewidth(wide * factor if isinstance(wide, (int, float)) else [w * factor for w in wide])
        else:
            x, y = ax.transData.inverted().transform(at or ax.transAxes.transform((.5, .5)))
            for (low, high), spot, put in ((ax.get_xlim(), x, ax.set_xlim), (ax.get_ylim(), y, ax.set_ylim)):
                put(spot - (spot - low) / factor, spot + (high - spot) / factor)
        self.canvas.draw_idle()

    def _wheel(self, event):
        if event.inaxes:
            self.zoom(self.STEP ** (1 if event.step > 0 else -1), event.inaxes, (event.x, event.y))

    def _press(self, event):
        if not event.inaxes or event.button != 1:
            return
        self.last = event.inaxes
        if event.dblclick:
            self.enlarge(event.inaxes.get_label())
        elif event.inaxes.name != "3d":                                       # a 3D view turns by itself
            self._open_up()
            self.held = event.inaxes
            self.held.start_pan(event.x, event.y, 1)

    def _move(self, event):
        if self.held:
            self.held.drag_pan(1, None, event.x, event.y)
            self.canvas.draw_idle()

    def _release(self, event):
        if self.held:
            self.held.end_pan()
            self.held = None


class MemberDetails:
    """Choices, table and drawing of one member. [REF docs/source/components/ui/member_details_tab.py.md]"""

    def __init__(self, book, outputs, pool):
        import tkinter as tk
        from tkinter import ttk

        self.outputs, self.pool, self.canvas, self.runs, self.ticket, self.figure = Path(outputs), pool, None, {}, 0, None
        self.hand, self.loop, self.missing = None, None, ""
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
        bar = ttk.Frame(self.right)
        bar.pack(fill="x")
        for text, work in (("+", self.closer), ("\N{MINUS SIGN}", self.farther), ("Whole drawing", self.whole)):
            ttk.Button(bar, text=text, command=work, width=max(len(text) + 1, 3)).pack(side="left", padx=(0, 4))
        ttk.Label(bar, text="Wheel: zoom at the pointer. Drag: move, or turn a 3D view. Double click: one drawing large, and back.", foreground="#435a66").pack(side="left", padx=6)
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
        self.data.tag_configure("run", background="#d9f2ee", foreground="#074d51")
        self.schedule, self.properties, self.cells, self.table_width = details.DESIGN, [], {}, None
        self.data.bind("<Configure>", lambda e: self._fit_table(e.width))
        self.data.bind("<Control-c>", self._copy)
        self.data.bind("<Control-C>", self._copy)
        box.bind("<Configure>", lambda e: self.note.configure(wraplength=max(300, e.width - 10)))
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
        family, self.missing = self._pick("Type", details.FAMILIES), ""
        if not details.members(layout, family):
            self.missing = f"{layout} has no {family.lower()}."
            if "Type" in wanted:
                near = {"Damper": -1}.get(family, 1)                           # M3 and its damped partner M4 stand at the same places
                layout = min((m for m in LAYOUTS if details.members(m, family)), key=lambda m: (abs(int(m[1]) - int(layout[1])), near * int(m[1])))
                self.missing += f" The nearest layout with one is shown: {layout}."
                self.values["Layout"].set(layout)
            else:
                family = details.FAMILIES[0]
                self.values["Type"].set(family)
        storey = int(self._pick("Storey", tuple(map(str, details.storeys(layout, family)))))
        self._pick("Member", tuple(m["member"] for m in details.members(layout, family, storey)))
        member = self.member()
        self._pick("Zone", details.ZONES if family == "Beam" and member["middle"] else ("START", "END") if family == "Beam" and member["end"] else ("START",))
        self._pick("View", drawings.views(family))
        self._list_runs()
        self.show()

    def run(self):
        """The chosen earthquake run, or None. [REF docs/source/components/ui/member_details_tab.py.md]"""
        found = self.runs.get(self.values["Earthquake run"].get())
        return found and found["name"]

    def member(self):
        """The chosen member. [REF docs/source/components/ui/member_details_tab.py.md]"""
        v = {k: x.get() for k, x in self.values.items()}
        return next(m for m in details.members(v["Layout"], v["Type"], int(v["Storey"])) if m["member"] == v["Member"])

    def _copy(self, event):
        values = [self.cells[i] for i in self.data.selection() if i in self.cells]
        if values:
            self.data.clipboard_clear()
            self.data.clipboard_append("\n".join(dict.fromkeys("\t".join(x) for x in values)))
        return "break"

    def _fit_table(self, width, reset=False):
        """Measure in the active theme, wrapping long cells onto continuation lines without changing source values."""
        from tkinter import font, ttk
        if not self.properties or (not reset and self.table_width == width):
            return
        self.table_width = width
        measure = font.Font(self.data, font=ttk.Style(self.data).lookup("Treeview", "font") or "TkDefaultFont").measure
        space = max(420, width - 8)
        widths = [max(map(measure, (name, *values))) + 20 for name, values in zip(("Group", "Item", "Value"), zip(*self.properties))]
        if width > 1 and sum(widths) > space:
            widths[0] = min(widths[0], int(space * .19))
            widths[1] = min(widths[1], int(space * .38))
            widths[2] = space - widths[0] - widths[1]
        for name, pixels in zip(("Group", "Item", "Value"), widths):
            self.data.column(name, minwidth=pixels, width=pixels)

        def wrap(value, pixels):
            available = pixels - 18
            while measure(value) > available:
                end = len(value)
                while end > 1 and measure(value[:end]) > available:
                    end -= 1
                split = value.rfind(" ", 1, end + 1)
                end = split if split > 0 else end
                yield value[:end]
                value = value[end:].lstrip()
            yield value

        from itertools import zip_longest
        previous = self.data.yview()[0] if not reset else 0
        marked = {self.cells[i] for i in self.data.selection() if i in self.cells} if not reset else set()
        self.cells.clear()
        self.data.delete(*self.data.get_children())
        group, shade = None, False
        for row in self.properties:
            shade = shade if row[0] == group else not shade
            group = row[0]
            tags = ("run",) if group == "Run" else ("odd",) if shade else ()
            for line in zip_longest(*(wrap(v, w) for v, w in zip(row, widths)), fillvalue=""):
                item = self.data.insert("", "end", values=line, tags=tags)
                self.cells[item] = row
                if row in marked:
                    self.data.selection_add(item)
        self.data.yview_moveto(previous)
        self.data.xview_moveto(0)

    def show(self):
        """Fill the table and draw. A recorded loop is read beside the form. [REF docs/source/components/ui/member_details_tab.py.md]"""
        member, zone = self.member(), self.values["Zone"].get()
        self.ticket += 1
        run = self.runs.get(self.values["Earthquake run"].get())
        self.schedule, self.properties, self.installed_data = property_rows(member, zone, run)
        self._fit_table(self.data.winfo_width(), reset=True)
        if run:
            self._clear()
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
        if self.schedule == "unverified":
            loop = None
        if loop:
            self.properties[1:1] = _recorded_rows(loop)
            self._fit_table(self.data.winfo_width(), reset=True)
        self.say("" if loop else f"{label(run)} has no record that can be verified for this member. Only reference data are shown.")
        self.draw(loop)

    def say(self, text=""):
        """Show a message, or what the strengths mean. [REF docs/source/components/ui/member_details_tab.py.md]"""
        caption = {"earlier": "Table and curves use earlier bars. Construction drawings show the paired bars of new runs.",
                   "latest": "This run has the latest bars. Construction drawings show the paired bars of new runs.",
                   "unverified": "Section unverified. Design of new runs shown for reference only."}.get(self.schedule, "Drawings show the paired bars of new runs.")
        self.note.configure(text="  ".join(filter(None, (text or self.missing, caption,
            "M45 cube · 36 MPa unconfined cylinder · higher strength inside the hoops. Ctrl+C copies complete rows."))))

    def _clear(self):
        """Prevent the previous drawing being saved or shown while another member loads."""
        if self.canvas:
            self.canvas.get_tk_widget().destroy()
        self.figure = self.canvas = self.hand = self.loop = None

    def draw(self, loop):
        """Draw the chosen view. [REF docs/source/components/ui/member_details_tab.py.md]"""
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

        self._clear()
        self.loop, view = loop, self.values["View"].get()
        try:
            member = dict(self.member(), schedule=self.schedule, **self.installed_data)
            self.figure = drawings.figure(member, self.values["Layout"].get(), view, self.values["Zone"].get(),
                                          loop if self.schedule != "unverified" else None)
        except Exception as error:                                            # the window has no console that could show it
            self.note.configure(text=f"{self.member()['member']} could not be drawn: {error}")
            return
        self.canvas = FigureCanvasTkAgg(self.figure, master=self.right)
        self.hand = Hand(self.canvas, self.enlarge)
        widget = self.canvas.get_tk_widget()
        widget.configure(width=400, height=300)                               # the pane decides the size, not the figure
        widget.bind("<Configure>", lambda e, f=self.figure, c=self.canvas, s=drawings.SHEET.get(view, drawings.ONE): self.fit(f, c, s, e.width, e.height), add="+")
        widget.pack(fill="both", expand=True)

    def closer(self):
        """Show the drawing that was used last larger, at first the upper left one. [REF docs/source/components/ui/member_details_tab.py.md]"""
        if self.hand:
            self.hand.zoom(Hand.STEP)

    def farther(self):
        """Show it smaller. [REF docs/source/components/ui/member_details_tab.py.md]"""
        if self.hand:
            self.hand.zoom(1 / Hand.STEP)

    def whole(self):
        """Draw the view again in its first size. [REF docs/source/components/ui/member_details_tab.py.md]"""
        if self.canvas:
            self.draw(self.loop)

    def enlarge(self, name):
        """One drawing of the overview alone, or the overview again. [REF docs/source/components/ui/member_details_tab.py.md]"""
        single = {"Steel": "Stress and strain", "Steel cycles": "Hysteresis"}.get(name, name)
        self.choose(View="Overview" if self.values["View"].get() != "Overview" else single)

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
