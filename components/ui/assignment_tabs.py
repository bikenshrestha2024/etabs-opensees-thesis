"""Read-only assignment drawings inside a Depth650 Studio notebook.

[REF docs/source/components/ui/assignment_tabs.py.md]
"""

from __future__ import annotations

import csv
import hashlib
import io
import math
import re
import tkinter as tk
from collections import Counter
from pathlib import Path
from tkinter import ttk

from components.ui import assignment_geometry as geo
from components.ui.output_folder import open_folder

VERSIONS = ("P36 · saved", "Taper17 · trial", "5 levels · preview")
LAYOUTS = tuple(f"M{k}" for k in range(7))
FLOORS = ("All", *(str(k) for k in range(1, 26)))
COMPONENTS = {"WALL": "Shear wall", "COLUMN": "Column", "BEAM": "Beam", "COUPLING": "Coupling beam"}
COLOURS = {
    "BEAM": "#7992a5",
    "COLUMN": "#456580",
    "WALL": "#638a94",
    "PLATE": "#b53745",
    "COUPLING": "#784eaa",
    "CHS": "#057468",
    "FVD": "#d46904",
    "SLAB": "#adbdca",
    "HOST": "#777682",
}
LAYERS = {
    "All active": ("SLAB", "BEAM", "COLUMN", "WALL", "COUPLING", "PLATE", "CHS", "FVD"),
    "Plates + legs": ("PLATE", "CHS", "FVD"),
    "Plates only": ("PLATE",),
    "Wall + headers": ("WALL", "COUPLING"),
    "CHS + FVD": ("CHS", "FVD"),
    "CHS only": ("CHS",),
    "FVD only": ("FVD",),
    "Replaced hosts": ("HOST", "FVD"),
    "Frame": ("BEAM", "COLUMN"),
    "Slabs": ("SLAB",),
}
INK, TEAL, PAPER = "#20394c", "#087567", "#f6fafc"
BOLD = ("Segoe UI", 10, "bold")


def _plate(row, version):
    if version == 2:
        return ([55, 55, 50, 45, 40] + [36] * 20)[int(row["storey"]) - 1]
    return int(float(row[("applied_plate_mm", "trial_plate_mm")[version]]))


def _schedule(version):
    return (
        "P36 throughout",
        "1–2  P55    3–4  P45    5–25  P36",
        "1–2  P55    3  P50    4  P45    5  P40    6–25  P36",
    )[version]


def _draw_cage(canvas, row, steel, bars, plate):
    """Section in local axes. Exaggerate only fine marks to keep bars visible at small scales."""
    canvas.delete("all")
    w, h = max(canvas.winfo_width(), 100), max(canvas.winfo_height(), 95)
    member = row["component"]
    width, depth = float(row["width_or_thickness_mm"]), float(row["depth_or_length_mm"])
    if member == "Shear wall":
        width, depth = depth, width
    if member == "Coupling beam":
        width = 2000  # clear opening on this audited model
    scale = min((w - 68) / width, (h - 36) / depth)
    cx, cy = (w + 32) / 2, h / 2 + 10
    half, rise = width / 2, depth / 2

    def point(x, y):
        return cx + x * scale, cy - y * scale

    def rectangle(x, y, b, d, **style):
        canvas.create_rectangle(*point(x, y), *point(b, d), **style)

    def bar(x, y, d):
        a, b = point(x, y)
        r = max(1.8, scale * d / 2)
        canvas.create_oval(a - r, b - r, a + r, b + r, fill="#0d566d" if d < 40 else "#92324c", outline="")

    rectangle(-half, rise, half, -rise, fill="#dfe9ee", outline="#617b8b")
    canvas.create_text(cx, cy - rise * scale - 12, text=f"{width:g} mm", fill=INK)
    canvas.create_text(cx - half * scale - 7, cy, text=f"{depth:g}", anchor="e", fill=INK)
    if bars:
        inset = 25 if member == "Beam" else 40
        rectangle(-half + inset, rise - inset, half - inset, -rise + inset, outline=TEAL, width=1.5)
        for x, y, d in bars:
            bar(x, y, d)
    elif member == "Shear wall":
        # Diagram of nominal web and boundary zones only. Do not imply a fabricated hoop path.
        d, pitch = map(float, re.search(r"Web Ø([\d.]+)@([\d.]+)", steel).groups())
        end = re.search(r"end (\d+)Ø([\d.]+) in ([\d.]+)", steel)
        bound = 0
        if end:
            count, diam, bound = map(float, end.groups())
            for sign in (-1, 1):
                rectangle(sign * (half - 32), rise - 35, sign * (half - bound), 35 - rise, outline=TEAL, width=1.5)
                for i in range(int(count / 2)):
                    for y in (rise - 78, 78 - rise):
                        bar(sign * (half - 70 - i * (bound - 140) / max(1, count / 2 - 1)), y, diam)
        for y in (rise - 62, 62 - rise):
            canvas.create_line(*point(48 - half, y), *point(half - 48, y), fill=TEAL)
            n = 1 + math.floor((width - 2 * bound - 140) / pitch)
            for i in range(n):
                bar((i - (n - 1) / 2) * pitch, y, d)
        canvas.create_line(*point(-half, 0), *point(half, 0), fill=COLOURS["PLATE"], width=max(2, scale * plate))
    else:
        angle = math.radians(float(re.search(r"at ([\d.]+)°", steel)[1]))
        dy = math.tan(angle) * half
        for sign in (-1, 1):
            canvas.create_line(
                *point(-half, sign * dy), *point(half, -sign * dy), fill=TEAL if sign == 1 else INK, width=4
            )


def _primitives(data, name, storey, layer):
    """Use closed panel outlines, member axes and actual device work points in metres."""
    kinds = LAYERS[layer]
    for part in data["frames"] + data["panels"] + data["layouts"][name]["legs"]:
        if storey != "All" and part["storey"] != int(storey):
            continue
        k = part["kind"]
        if k in ("FVD", "CHS"):
            if "HOST" in kinds and k == "FVD":
                yield "HOST", part, part["host"]
            if k in kinds:
                yield k, part, (part["a"], part["b"])
            continue
        if k not in kinds and not (k == "WALL" and "PLATE" in kinds):
            continue
        c, size = part["centre"], part["size"]
        axis = 0 if size[0] > size[1] else 1

        def corner(i, j, c=c, axis=axis, size=size):
            p = c.copy()
            p[axis] += i * size[axis] / 2
            p[2] += j * size[2] / 2
            return p

        if k == "BEAM":
            points = (corner(-1, 1), corner(1, 1))
        elif k == "COLUMN":
            points = (corner(0, -1), corner(0, 1))
        elif k == "SLAB":
            points = [
                (c[0] + i * size[0] / 2, c[1] + j * size[1] / 2, c[2] + size[2] / 2)
                for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)]
            ]
        else:
            points = [corner(i, j) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)]]
        if k in kinds:
            yield k, part, points
        if k == "WALL" and "PLATE" in kinds:
            yield "PLATE", part, points


def _view(items, width, height, yaw, tilt, zoom, offset):
    """Orthographic projection with one common fit scale."""
    a, b = math.radians(yaw), math.radians(tilt)
    u, v, s, t = math.cos(a), math.sin(a), math.cos(b), math.sin(b)

    def project(x, y, z):
        return (x * u + y * v, (x * v - y * u) * t - z * s)

    entries = [(k, p, [project(*pt) for pt in points]) for k, p, points in items]
    xs, ys = zip(*(q for _, _, verts in entries for q in verts))
    fit = zoom * min((width - 32) / max(0.01, max(xs) - min(xs)), (height - 32) / max(0.01, max(ys) - min(ys)))
    dx = width / 2 + offset[0] - fit * (max(xs) + min(xs)) / 2
    dy = height / 2 + offset[1] - fit * (max(ys) + min(ys)) / 2
    order = LAYERS["All active"]
    for k, p, verts in sorted(entries, key=lambda item: order.index(item[0]) if item[0] in order else -1):
        yield k, p, [(dx + fit * x, dy + fit * y) for x, y in verts]


class _Tabs:
    def __init__(self, book, root, layout, model_sha256):
        self.book = book
        self.root = root.parent if root.name in LAYOUTS else root
        self.expected = (layout, model_sha256)
        self.data = None
        self.layout = tk.StringVar(book, value=layout if layout in LAYOUTS else "M0")
        self.version = tk.StringVar(book, value=VERSIONS[0])
        self.level = tk.StringVar(book, value="All")
        self.member = tk.StringVar(book, value="Shear wall")
        self.find = tk.StringVar(book)
        self.changed = tk.BooleanVar(book)
        self.layer = tk.StringVar(book, value="All active")
        self.yaw, self.tilt, self.zoom, self.offset = 34, 21, 1, (0, 0)
        self.drag = self.pending = None
        self.parts = {}
        self.pages = []
        self.strips = []
        for title in ("13   Reinforcement cages", "14   3D assignments"):
            page = ttk.Frame(book, padding=(6, 2))
            self.pages.append(page)
            book.add(page, text=f"  {title}  ")
            line = ttk.Frame(page)
            self.strips.append(line)
            line.pack(fill="x")
            self._combo(line, "Layout", self.layout, LAYOUTS, 4)
            self._combo(line, "Model", self.version, VERSIONS, 17)
            self._combo(line, "Storey", self.level, FLOORS, 4)
        self._cage_page()
        self._scene_page()
        book.bind("<<NotebookTabChanged>>", self._refresh, add="+")
        self._refresh()

    def _combo(self, parent, text, variable, choices, width):
        ttk.Label(parent, text=text).pack(side="left", padx=(7, 3))
        box = ttk.Combobox(parent, width=width, values=tuple(choices), textvariable=variable, state="readonly")
        box.pack(side="left")
        box.bind("<<ComboboxSelected>>", self._refresh)

    def _cage_page(self):
        line = self.strips[0]
        self._combo(line, "Member", self.member, COMPONENTS.values(), 14)
        ttk.Label(line, text="Find").pack(side="left", padx=(7, 3))
        search = ttk.Entry(line, textvariable=self.find, width=10)
        search.pack(side="left")
        search.bind("<KeyRelease>", self._filter)
        ttk.Checkbutton(line, text="Changes only", variable=self.changed, command=self._filter).pack(
            side="left", padx=6
        )
        page = self.pages[0]
        self.note = ttk.Label(page, foreground=TEAL)
        self.note.pack(fill="x", pady=2)
        row = ttk.Frame(page)
        row.pack(fill="both", expand=True)
        self.table = ttk.Treeview(
            row,
            columns=("Floor", "Object / pier", "Zone", "Section mm"),
            height=5,
            show="headings",
            selectmode="browse",
        )
        for key, width in zip(self.table["columns"], (55, 178, 77, 112)):
            self.table.column(key, width=width, minwidth=25, anchor="center")
            self.table.heading(key, text=key)
        self.table.tag_configure("changed", background="#fff0ce", foreground="#855017")
        self.table.bind("<<TreeviewSelect>>", self._section)
        scroll = ttk.Scrollbar(row, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(side="left", fill="y")
        scroll.pack(side="left", fill="y")
        self.cage = tk.Canvas(row, bg=PAPER, width=235, height=138, highlightthickness=0)
        self.cage.pack(side="left", fill="both", expand=True, padx=5)
        self.cage.bind("<Configure>", self._section)
        self.detail = ttk.Label(row, width=34, anchor="w", justify="left", wraplength=310, foreground=INK)
        self.detail.pack(side="left", fill="both", expand=True, padx=6)
        self.detail.bind("<Configure>", lambda e: self.detail.configure(wraplength=max(120, e.width - 2)))

    def _scene_page(self):
        line, page = self.strips[1], self.pages[1]
        self._combo(line, "Show", self.layer, LAYERS, 16)
        for text, cmd in [
            ("3D", lambda: self._fit(34, 21)),
            ("Plan", lambda: self._fit(0, 90)),
            ("Front", lambda: self._fit(0, 0)),
            ("−", lambda: self._scale(0.8)),
            ("+", lambda: self._scale(1.25)),
        ]:
            ttk.Button(line, text=text, width=len(text) + 1, command=cmd).pack(side="left", padx=(4, 0))
        folder = self.root / "REPORTS" / "AssignmentIFC"
        if folder.is_dir():
            ttk.Button(line, text="Revit IFCs", command=lambda: open_folder(folder, parent=page)).pack(
                side="right", padx=4
            )
        self.scene_note = ttk.Label(page, foreground=TEAL)
        self.scene_note.pack(fill="x", pady=2)
        self.scene = tk.Canvas(page, bg=PAPER, width=450, height=150, highlightthickness=0, cursor="crosshair")
        self.scene.pack(side="left", fill="both", expand=True)
        info = ttk.Frame(page, padding=(8, 0))
        info.pack(side="left", fill="y")
        legend = ttk.Frame(info)
        legend.pack(fill="x")
        for i, (k, label) in enumerate(
            [
                ("PLATE", "Plate"),
                ("CHS", "CHS"),
                ("FVD", "FVD"),
                ("COUPLING", "Header"),
                ("COLUMN", "Column"),
                ("BEAM", "Beam"),
                ("WALL", "Wall"),
                ("SLAB", "Slab"),
            ]
        ):
            ttk.Label(legend, text="■ " + label, foreground=COLOURS[k] if k != "SLAB" else "#62748a").grid(
                row=i // 4, column=i % 4, padx=4, sticky="w"
            )
        self.inspect = ttk.Label(info, width=45, foreground=INK, wraplength=345, justify="left")
        self.inspect.pack(anchor="w", pady=4)
        self.scene.bind("<Configure>", self._request_draw)
        self.scene.bind("<ButtonPress-1>", self._start)
        self.scene.bind("<B1-Motion>", self._move)
        self.scene.bind("<ButtonRelease-1>", self._pick)
        self.scene.bind("<MouseWheel>", lambda e: self._scale(1.16 if e.delta > 0 else 1 / 1.16))
        self.scene.bind("<Double-1>", self._open_cage)
        self.scene.bind("<ButtonPress-3>", self._start)
        self.scene.bind("<B3-Motion>", self._pan)

    def _refresh(self, event=None):
        selected = self.book.select()
        if selected not in map(str, self.pages):
            return
        if self.data is None:
            try:
                data = geo.read_snapshot(self.root)
                layout, digest = self.expected
                if digest and digest not in [
                    data["layouts"].get(layout, {}).get(key) for key in ("model_sha256", "trial_model_sha256")
                ]:
                    raise ValueError("The open model differs from the reviewed P36 and Taper17 layouts.")
                if digest and digest == data["layouts"][layout]["trial_model_sha256"]:
                    self.version.set(VERSIONS[1])
                self.rows = {(r["component"], r["object_id"]): r for r in data["sections"]}
                self.data = data
            except (ValueError, OSError, KeyError, TypeError) as exc:
                for label in (self.note, self.scene_note):
                    label.configure(text=str(exc), foreground="#9e243a")
                return
        if selected == str(self.pages[0]):
            self._filter()
        else:
            self.zoom, self.offset = 1, (0, 0)
            self._draw()

    def _context(self):
        idx = VERSIONS.index(self.version.get())
        record = self.data["layouts"][self.layout.get()]
        return (
            "Gorkha XY witness  " + record["model_sha256"][:10],
            "Cage17 trial  " + record["trial_model_sha256"][:10],
            "Preview50 geometry on Cage17  ·  see sizing review for results",
        )[idx]

    def _filter(self, event=None):
        if not self.data:
            return
        selected = self.table.selection()
        self.table.delete(*self.table.get_children())
        chosen = []
        for n, r in enumerate(self.data["sections"]):
            if r["component"] != self.member.get() or self.level.get() not in ("All", r["storey"]):
                continue
            change = r["rebar_changed"] == "1" or (
                r["component"] == "Shear wall"
                and _plate(r, 0) != _plate(r, max(1, VERSIONS.index(self.version.get())))
            )
            if self.changed.get() and not change:
                continue
            if self.find.get().lower().strip() not in (r["object_id"] + " " + r["zone"]).lower():
                continue
            chosen.append((n, r, change))
        zones = ["", "START", "MIDDLE", "END"]
        for n, r, change in sorted(
            chosen, key=lambda v: (int(v[1]["storey"]), v[1]["object_id"].zfill(6), zones.index(v[1]["zone"]))
        ):
            size = f"{float(r['width_or_thickness_mm']):g} × {float(r['depth_or_length_mm']):g}"
            self.table.insert(
                "",
                "end",
                iid=str(n),
                values=(r["storey"], r["object_id"], r["zone"] or "—", size),
                tags=("changed",) if change else (),
            )
        self.note.configure(
            text=f"{len(chosen)} sections   ·   {self._context()}   ·   Gold marks trial changes   ·   Schematic ties and detailing   ·   Read only"
        )
        if chosen:
            key = selected[0] if selected and self.table.exists(selected[0]) else self.table.get_children()[0]
            self.table.selection_set(key)
            self.table.see(key)
        self._section()

    def _section(self, event=None):
        if not self.table.selection() or not self.data:
            self.cage.delete("all")
            self.detail.configure(text="No matching sections. Clear Find or change the storey.")
            return
        i = int(self.table.selection()[0])
        row = self.data["sections"][i]
        v = VERSIONS.index(self.version.get())
        desc = row["trial_rebar" if v else "applied_rebar"]
        index = self.data["indices"][i][min(1, v)]
        bars = self.data["bars"][index] if index is not None else None
        plate = _plate(row, v) if row["component"] == "Shear wall" else None
        _draw_cage(self.cage, row, desc, bars, plate)
        if bars:
            caption = f"{len(bars)} longitudinal bars  ·  red Ø40\nModel centres, schematic perimeter hoop"
        elif plate:
            caption = f"Plan, P{plate} centre plate in red\n{(600 - plate) / 2:g} mm per concrete skin\nWeb spacing shown schematically"
        else:
            desc = re.sub(r"hoop tuple \[([\d.]+), ([\d.]+), (\d+)\]", r"Ø\1@\2, \3 sets", desc)
            caption = "Elevation, 2,000 mm opening\nOne line per diagonal group, no plate"
        self.detail.configure(text=f"{row['component']}  ·  {row['object_id']}  {row['zone']}\n{desc}\n{caption}")

    def _request_draw(self, event=None):
        if self.pending is None:
            self.pending = self.scene.after(32, self._draw)

    def _fit(self, yaw, tilt):
        self.yaw, self.tilt, self.zoom, self.offset = yaw, tilt, 1, (0, 0)
        self._draw()

    def _scale(self, factor):
        self.zoom = max(0.5, min(12, self.zoom * factor))
        self._request_draw()

    def _start(self, event):
        self.drag = (event.x, event.y, self.yaw, self.tilt, self.offset)

    def _move(self, event):
        if self.drag:
            x, y, yaw, tilt, _ = self.drag
            self.yaw, self.tilt = yaw + (event.x - x) / 2, max(-85, min(90, tilt + (event.y - y) / 2))
            self._request_draw()

    def _pan(self, event):
        if self.drag:
            x, y, _, _, (u, v) = self.drag
            self.offset = u + event.x - x, v + event.y - y
            self._request_draw()

    def _draw(self):
        if self.pending is not None:
            self.scene.after_cancel(self.pending)
            self.pending = None
        if not self.data or self.book.select() != str(self.pages[1]):
            return
        canvas = self.scene
        canvas.delete("all")
        self.parts.clear()
        w, h = max(100, canvas.winfo_width()), max(100, canvas.winfo_height())
        items = list(_primitives(self.data, self.layout.get(), self.level.get(), self.layer.get()))
        counts = Counter(k for k, _, _ in items)
        v = VERSIONS.index(self.version.get())
        self.scene_note.configure(
            text=f"{self._context()}   ·   Storey / plate mm    {_schedule(v)}   ·   Read only"
        )
        self.inspect.configure(
            text="   ".join(
                f"{k.title()} {counts[k]}" if k not in ("CHS", "FVD") else f"{k} {counts[k]}"
                for k in LAYERS[self.layer.get()]
            )
            + ("  ·  Dashed hosts carry mass only." if self.layer.get() == "Replaced hosts" else "")
            + "\nDrag to rotate, right-drag to pan, wheel to zoom.\nClick a member for details. Double-click for its cage."
        )
        if not items:
            canvas.create_text(w / 2, h / 2, text="No assignments in this selection.", fill=INK)
            return
        wide = 1 if self.level.get() == "All" else 2
        for k, p, points in _view(items, w, h, self.yaw, self.tilt, self.zoom, self.offset):
            color = COLOURS[k]
            thickness = {
                "CHS": wide + 1,
                "FVD": wide + 2,
                "WALL": wide + 2,
                "COUPLING": wide + 1,
                "COLUMN": wide,
            }.get(k, 1)
            if k == "PLATE":
                plate = _plate(self.rows["Shear wall", p["object_id"]], v)
                thickness = 1 if plate == 36 else 2
                color = {36: "#b53745", 40: "#b8502f", 45: "#ae353b", 50: "#9b2544", 55: "#790733"}[plate]
            item = canvas.create_line(
                points, fill=color, width=thickness, dash=(4, 3) if k == "HOST" else (), tags=(k,)
            )
            self.parts[item] = (k, p)
        # Fixed, labelled direction axes make each view's orientation unambiguous.
        a, b = math.radians(self.yaw), math.radians(self.tilt)
        u, v, s, t = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
        for name, dx, dy in (("X", u, v * t), ("Y", v, -u * t), ("Z", 0, -s)):
            if math.hypot(dx, dy) > 0.18:
                canvas.create_line(42, h - 42, 42 + 24 * dx, h - 42 + 24 * dy, arrow="last", fill=INK)
                canvas.create_text(42 + 34 * dx, h - 42 + 34 * dy, text=name, fill=INK)

    def _pick(self, event):
        if self.drag and math.dist(self.drag[:2], (event.x, event.y)) > 4:
            return
        nearby = self.scene.find_overlapping(event.x - 3, event.y - 3, event.x + 3, event.y + 3)
        found = next((item for item in reversed(nearby) if item in self.parts), None)
        if found is None:
            return
        k, p = self.parts[found]
        key = p["object_id"]
        level = p["storey"]
        text = f"{k} {key}   ·   Storey {level}   ·   {geo.LEVELS[level - 1]:g} m"
        if k == "FVD":
            text += f"\nDevice {p['tag']}  ·  {p['bay']}  ·  Cd {p['Cd']:g}  α {p['alpha']:g}\nHost replaced, mass retained"
        elif k == "CHS":
            text += "\n" + p["section"]
        elif k == "HOST":
            text += "\nDashed original host. Mass only, no active brace."
        elif k in ("PLATE", "WALL"):
            plate = _plate(self.rows["Shear wall", key], VERSIONS.index(self.version.get()))
            text += f"\n{max(p['size'][:2]):g} m pier  ·  P{plate} in 600 mm\n{600 - plate} mm net concrete  ·  Shell {p['source']}"
        else:
            text += "\nGlobal X × Y × Z, mm\n" + " × ".join(f"{1000 * v:g}" for v in p["size"])
        if k in ("CHS", "FVD"):
            text += f"\nInverted V  ·  {math.dist(p['a'], p['b']):.4f} m leg"
        self.inspect.configure(text=text)
        self.scene.delete("pick")
        self.scene.create_line(self.scene.coords(found), width=3, fill="#0c1831", tags="pick", state="disabled")
        return k, p

    def _open_cage(self, event):
        self.drag = None
        selection = self._pick(event)
        if not selection:
            return
        k, p = selection
        member = COMPONENTS.get("WALL" if k == "PLATE" else k)
        if member:
            self.member.set(member)
            self.changed.set(False)
            self.find.set(p["object_id"])
            self.level.set(str(p["storey"]))
            self.book.select(self.pages[0])
            self._filter()
            for key in self.table.get_children():
                if self.data["sections"][int(key)]["object_id"] == p["object_id"]:
                    self.table.selection_set(key)
                    break


def add_assignment_tabs(book, cases_root, layout="M0", *, model_sha256=None):
    """Add lazy diagrams to an existing notebook. [REF docs/source/components/ui/assignment_tabs.py.md]"""
    return _Tabs(book, Path(cases_root), layout, model_sha256)


_SIZING_COLUMNS = {
    "model": ("Model", 94),
    "layout": ("Case", 52),
    "method": ("Method", 108),
    "member": ("Member", 118),
    "status": ("Result", 92),
    "ratio": ("Ratio", 78),
    "location": ("Location", 166),
    "check": ("Check", 210),
    "action": ("Action", 310),
    "source": ("Source", 220),
    "ifc": ("Revit geometry", 154),
}
_STATUS_COLOURS = {
    "OVER": "#fbe1df",
    "REVIEW": "#fff0ce",
    "HOLD": "#ffe5bd",
    "NO DATA": "#ece6f4",
    "WITHIN": "#e0f3ed",
    "N/A": "#f0f2f4",
}


def _read_sizing(roots, layout, model_sha256):
    """Use one numbered review. A missing or damaged newest copy blocks all fallbacks."""
    parent = geo.REVIEW.parent
    prefix = parent.relative_to("REPORTS").as_posix()
    pattern = re.compile(re.escape(prefix) + r"/REVIEW_([0-9]+)/Sizing\.csv")
    candidates = {}
    for root in dict.fromkeys(roots):
        index = root / "REPORTS" / "INDEX.csv"
        entries = {}
        if index.is_file():
            with index.open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    if row["file"].startswith(prefix + "/REVIEW_"):
                        entries.setdefault(row["file"], []).append(row["sha256"])
        keys = set(entries)
        keys.update(p.relative_to(index.parent).as_posix() for p in (root / parent).glob("REVIEW_*/Sizing.csv"))
        for key in keys:
            match = pattern.fullmatch(key)
            if match:
                folder = (index.parent / key).parent
                candidates[folder] = (int(match[1]), entries)
    if not candidates:
        raise ValueError("Awaiting the indexed Depth650 sizing review.")
    newest = max(n for n, _ in candidates.values())
    hashes = {}
    for folder, (n, entries) in candidates.items():
        if n != newest:
            continue
        for name in ("Sizing.csv", "IFC.csv"):
            key = f"{prefix}/{folder.name}/{name}"
            path = folder / name
            if not path.is_file():
                raise ValueError(f"{folder.name} is missing {name}. Refresh after publication.")
            content = path.read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            if entries.get(key) != [digest] or hashes.setdefault(name, digest) != digest:
                raise ValueError(
                    f"{folder.name} {name} differs from the index or another copy. Refresh after publication."
                )
    folder = next(p for p, (n, _) in candidates.items() if n == newest)

    def table(name, required):
        raw = (folder / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != hashes[name]:
            raise ValueError(f"{folder.name} changed during publication. Refresh again.")
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
        if (
            not reader.fieldnames
            or len(set(reader.fieldnames)) != len(reader.fieldnames)
            or required.difference(reader.fieldnames)
        ):
            raise ValueError(f"Invalid {name} header.")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Incomplete {name} record.")
            yield row

    links = {}
    for row in table("IFC.csv", {"profile", "layout", "file", "sha256", "model_sha256"}):
        key = row["profile"], row["layout"]
        if (
            key in links
            or row["layout"] not in LAYOUTS
            or row["file"] != "_".join(key) + ".ifc"
            or not re.fullmatch(r"[a-f0-9]{64}", row["sha256"])
        ):
            raise ValueError(f"Invalid or duplicate IFC entry for {' '.join(key)}.")
        links[key] = row
    rows, identities = [], {}
    fields = (set(_SIZING_COLUMNS) - {"ifc"}) | {"model_sha256"}
    for row in table("Sizing.csv", fields):
        key = row["model"], row["layout"]
        sha = row["model_sha256"]
        link = links.get(key)
        if (
            not link
            or key[0] not in ("P36", "Taper17", "Preview50", "TrialF")
            or not re.fullmatch(r"[a-f0-9]{64}", sha)
            or identities.setdefault(key, sha) != sha
            or (link["model_sha256"] != sha and not (key[0] == "Preview50" and not link["model_sha256"]))
        ):
            raise ValueError(f"Unmatched sizing identity for {' '.join(key)}.")
        if (
            row["status"] not in _STATUS_COLOURS
            or not all(row[k].strip() for k in ("method", "member", "check", "source"))
            or (row["ratio"] and not math.isfinite(float(row["ratio"])))
        ):
            raise ValueError(f"Invalid result or source for {' '.join(key)}.")
        rows.append(dict(row, ifc=link["file"], ifc_sha256=link["sha256"]))
    for (profile, case), digest in identities.items():
        if profile == "TrialF" and identities.get(("Preview50", case)) != digest:
            raise ValueError("Trial F needs its matching Preview50 force model.")
    if not rows:
        raise ValueError("The sizing table has no results.")
    if not model_sha256 or not any(k[1] == layout and sha == model_sha256 for k, sha in identities.items()):
        raise ValueError(f"The open model does not match {folder.name} for {layout}.")
    return folder, rows


class _Sizing:
    def __init__(self, book, root, layout, model_sha256):
        self.root = root.parent if root.name in LAYOUTS else root
        self.expected = (layout, model_sha256)
        self.rows, self.filters = [], {}
        self.page = page = ttk.Frame(book, padding=(6, 2))
        book.add(page, text="  15   Sizing review  ")
        line = ttk.Frame(page)
        line.pack(fill="x")
        for key, width in (("model", 11), ("layout", 4), ("method", 13), ("member", 15), ("status", 10)):
            ttk.Label(line, text=_SIZING_COLUMNS[key][0]).pack(side="left", padx=(5, 2))
            box = ttk.Combobox(line, values=("All",), state="readonly", width=width)
            box.current(0)
            box.pack(side="left")
            box.bind("<<ComboboxSelected>>", self._filter)
            self.filters[key] = box
        ttk.Button(line, text="Refresh", command=self._load).pack(side="left", padx=5)
        self.ifc = ttk.Button(line, text="Locate IFC", command=self._locate, state="disabled")
        self.ifc.pack(side="left")
        self.note = ttk.Label(page, foreground=TEAL)
        self.note.pack(fill="x", pady=2)
        self.detail = ttk.Label(page, foreground=INK, width=1, wraplength=920, justify="left")
        self.detail.pack(side="bottom", fill="x", pady=2)
        self.detail.bind("<Configure>", lambda e: self.detail.configure(wraplength=max(120, e.width - 8)))
        self.table = view = ttk.Treeview(
            page, show="headings", selectmode="browse", height=6, columns=tuple(_SIZING_COLUMNS)
        )
        for key, (title, width) in _SIZING_COLUMNS.items():
            view.heading(key, text=title, anchor="w")
            view.column(key, width=width, stretch=False, anchor="w")
        for tag, colour in _STATUS_COLOURS.items():
            view.tag_configure(tag, background=colour)
        for side, direction in (("bottom", "horizontal"), ("right", "vertical")):
            axis = "x" if side == "bottom" else "y"
            bar = ttk.Scrollbar(page, orient=direction, command=getattr(view, axis + "view"))
            bar.pack(side=side, fill=axis)
            view.configure(**{axis + "scrollcommand": bar.set})
        view.pack(fill="both", expand=True)
        view.bind("<<TreeviewSelect>>", self._selected)
        book.bind(
            "<<NotebookTabChanged>>", lambda _: self._load() if book.select() == str(page) else None, add="+"
        )

    def _load(self):
        self.rows = []
        self.table.delete(*self.table.get_children())
        self.detail.configure(text="")
        self.ifc.configure(state="disabled")
        try:
            roots = [self.root, Path(__file__).resolve().parents[2]]
            self.folder, self.rows = _read_sizing(roots, *self.expected)
        except (OSError, csv.Error, KeyError, TypeError, ValueError) as exc:
            self.note.configure(text=f"Sizing unavailable · {exc}", foreground="#9e243a")
            return
        for key, box in self.filters.items():
            choices = ("All", *sorted({r[key] for r in self.rows}))
            value = box.get()
            box.configure(values=choices)
            box.set(value if value in choices else "All")
        self._filter()

    def _filter(self, event=None):
        if not self.rows:
            return
        self.table.delete(*self.table.get_children())
        chosen = {k: b.get() for k, b in self.filters.items() if b.get() != "All"}
        visible = [(i, r) for i, r in enumerate(self.rows) if all(r[k] == v for k, v in chosen.items())]
        counts = Counter(row["status"] for _, row in visible)
        summary = "   ".join(f"{n} {key}" for key in _STATUS_COLOURS if (n := counts[key]))
        self.note.configure(
            text=f"{self.folder.name}   ·   {len(visible)} checks   {summary}   ·   Research screens only",
            foreground=TEAL,
        )
        for i, row in visible:
            self.table.insert(
                "", "end", iid=str(i), tags=(row["status"],), values=[row[k] or "—" for k in _SIZING_COLUMNS]
            )
        if visible:
            self.table.selection_set(str(visible[0][0]))
        self._selected()

    def _selected(self, event=None):
        selection = self.table.selection()
        self.ifc.configure(state="normal" if selection else "disabled")
        if not selection:
            self.detail.configure(text="")
            return
        row = self.rows[int(selection[0])]
        self.detail.configure(
            text=f"{row['check']}   ·   {row['location']}   ·   {row['action']}\n"
            f"{row['source']}   ·   Model {row['model_sha256'][:12]}   ·   {row['ifc']} (geometry only)"
        )

    def _locate(self):
        selection = self.table.selection()
        if not selection:
            return
        row = self.rows[int(selection[0])]
        path = self.root / "REPORTS" / "AssignmentIFC" / row["ifc"]
        try:
            with path.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != row["ifc_sha256"]:
                    raise ValueError("IFC digest differs from this review.")
        except (OSError, ValueError) as exc:
            self.detail.configure(text=f"Geometry unavailable · {exc}")
            return
        open_folder(path.parent, parent=self.page)


def add_sizing_tab(book, cases_root, layout, *, model_sha256):
    """Show indexed checks on demand. [REF docs/source/components/ui/assignment_tabs.py.md]"""
    from components.ui.plate_comparison import PlateTab

    tab = _Sizing(book, Path(cases_root), layout, model_sha256)
    tab.plates = PlateTab(book, cases_root)
    return tab
