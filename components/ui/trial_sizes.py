"""Read trial sections from the selected run's own model and reinforcement.

[REF docs/source/components/ui/trial_sizes.py.md]
"""
from __future__ import annotations

from bisect import bisect_left
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from itertools import accumulate, groupby
import json
import math
from pathlib import Path
from typing import NamedTuple

from components.ui import trial_t3_reports


class _Item(NamedTuple):
    floor: int
    family: str
    member: str
    size: str
    zone: str = ""
    detail: str = ""


def _require(ok, what):
    if not ok:
        raise ValueError(f"Check {what}")


def _read(path, digest):
    data = path.read_bytes()
    _require(sha256(data).hexdigest() == digest, f"{path.name} against its saved SHA-256")
    return json.loads(data)


def _stamp(path):
    s = path.stat()
    return s.st_size, s.st_mtime_ns, s.st_ctime_ns


def _pair(a, b):
    return f"{float(a):g} × {float(b):g}"


def _ranges(floors):
    spans = []
    for _, group in groupby(enumerate(sorted(set(floors))), lambda row: row[1] - row[0]):
        values = [n for i, n in group]
        spans.append(str(values[0]) if len(values) == 1 else f"{values[0]}–{values[-1]}")
    return ", ".join(spans)


def _summary(items):
    groups = defaultdict(set)
    for row in items:
        groups[row.family, row.size].add((row.floor, row.member))
    for (family, size), keys in sorted(groups.items(), key=lambda g: (_FAMILIES.index(g[0][0]), -len(g[1]), g[0][1])):
        yield family, size, _ranges(floor for floor, member in keys), len(keys)


_FAMILIES = ("Beam", "Column", "Shear wall", "Steel plate", "Coupling beam", "Brace", "FVD", "Slab")


@lru_cache(maxsize=18)
def _geometry(path, model_id, config_id, stamp, *, with_headers=False):
    # Cache only member coordinates and sizes. The large mesh is dropped here.
    model = _read(path, model_id)
    _require(model["config_sha256"] == config_id, "model / config match")
    nodes = model["nodes"]
    def height(row):
        return round(1000 * (max(nodes[str(n)][2] for n in row["nodes"]) - model["base_z_m"]))
    frames = {}
    for r in model["frames"]:
        key = r["category"], str(r["object"])
        if key[0] == "BRACE":
            size = tuple(round(x * 1000, 5) for x in r["properties"].get("round_m", []))
        else:
            size = tuple(round(r["physical_" + k + "_m"] * 1000, 5) for k in ("width", "depth"))
        z = height(r)
        if key in frames:
            previous, old_size = frames[key]
            _require(old_size == size, f"inconsistent sections on {key}")
            z = max(z, previous)
        frames[key] = z, size
    slabs, plates, headers = set(), set(), defaultdict(list)
    for r in model["shells"]:
        props = r["properties"]
        if r["category"] == "FLOOR":
            slabs.add((height(r), str(r["object"]), round(1000 * props["thickness"], 5)))
        elif r["category"] == "SHEAR WALL" and props.get("steel_plate_m"):
            plates.add((height(r), round(1000 * props["steel_plate_m"], 5), round(1000 * props["thickness"], 5)))
        elif with_headers and r["category"] == "SHEAR WALL":
            headers[r["object"]].extend((nodes[str(n)][0], nodes[str(n)][2], props["thickness"]) for n in r["nodes"])
    if with_headers:
        return frames, slabs, plates, headers
    return frames, slabs, plates


def _bars(section):
    fibres = json.loads(section["fibres_y_z_mm_area_mm2"])
    sizes = Counter(round(math.sqrt(4 * a / math.pi), 2) for y, z, a in fibres)
    _require(len(fibres) == int(section["bars"]), "bar count")
    bars = " + ".join(f"{n}Ø{d:g}" for d, n in sorted(sizes.items(), reverse=True))
    return f"{bars}   ·   links Ø{float(section['link_mm']):g} @ {float(section['pitch_mm']):g}"


def _frame_rows(bars, frames, floor, cfg):
    info = {}
    seen = set()
    for zone in bars["frame_map"]:
        kind, member = zone["kind"], str(zone["member"])
        key = kind, member
        z, size = frames[key]
        section = bars["sections"][zone["matched_id"]]
        _require(kind == section["kind"] and size == (float(section["width_mm"]), float(section["depth_mm"])),
                 f"model / bars on {kind} {member}")
        expected = (cfg["beam_widths_mm"][member], cfg["beam_depths_mm"][member]) if kind == "BEAM" else tuple(cfg["core_trial"]["columns_mm"])
        _require(size == expected, f"section schedule for {member}")
        if zone["matched_id"] not in info:
            info[zone["matched_id"]] = _bars(section)
        seen.add(key)
        yield _Item(floor(z), kind.title(), member, _pair(*size), zone["zone"], info[zone["matched_id"]])
    _require(seen == {key for key in frames if key[0] in ("BEAM", "COLUMN")}, "frame coverage")


def _leg_rows(card, config, frames, floor):
    devices = card["devices"]
    supplemental = config["supplemental_fvd"]
    _require(devices == supplemental["devices"] and supplemental["host_policy"] == card["plan"]["host_policy"],
             "FVD assignment")
    braces = {key[1]: data for key, data in frames.items() if key[0] == "BRACE"}
    hosts = {str(d["source_frame"]) for d in devices}
    _require(len(hosts) == len(devices) == len({d["tag"] for d in devices}) and hosts <= braces.keys(), "FVD hosts")
    for member, (z, size) in braces.items():
        if member in hosts and supplemental["host_policy"] == "REPLACE":
            continue
        _require(len(size) == 2, f"CHS dimensions on brace {member}")
        yield _Item(floor(z), "Brace", member, "CHS " + _pair(*size), "", card["plan"]["braces"])
    for d in devices:
        p = d["parameters"]
        host = str(d["source_frame"])
        _require(floor(braces[host][0]) == int(d["storey"]), f"FVD floor for {host}")
        yield _Item(int(d["storey"]), "FVD", str(d["tag"]), f"Cd {p['Cd']:g}   α {p['alpha']:g}",
                    d["axis"], f"{d['bay']}   ·   host {host}   ·   {supplemental['host_policy']}   ·   K {p['K']:,.1f} kN/m")


def _wall_rows(bars, header, plates, floor, levels):
    applied = {(floor(z), t, gross) for z, t, gross in plates}
    for w in bars["walls"]:
        level = levels.index(round(w["z_m"] * 1000)) + 1
        t, gross, net = w["plate_mm"], w["thickness_mm"], w["net_mm"]
        _require((level, t, gross) in applied and t == bars["plate_schedule_mm"][level - 1] and gross == net + t,
                 f"plate and concrete on {w['pier']}")
        v, h, end = w["web_bars"], w["horizontal_bars"], w["end_bars"]
        ends = f"ends {end[0]}Ø{end[1]:g}" if end else "no separate end bars"
        details = f"Web Ø{v[0]:g} @ {v[1]:g}   ·   horizontal Ø{h[0]:g} @ {h[1]:g}   ·   {ends}"
        hoop = w.get("end_hoops")
        if hoop and end:
            details += f"   ·   hoops Ø{hoop['hoop_mm']:g} @ {hoop['spacing_mm']:g}"
        yield _Item(level, "Shear wall", w["pier"], _pair(gross, w["length_mm"]), "", details)
        yield _Item(level, "Steel plate", w["pier"], f"{t:g} mm", "", f"{net:g} mm net concrete in {gross:g} mm gross")
    g = header["geometry"]
    for beam in bars["coupling_beams"]:
        z = float(beam["beam"].split("_Z")[1].split("_")[0])
        n, dia = beam["diagonal_bars"]
        detail = f"{n}Ø{dia:g} diagonal"
        if "diagonal_angle_deg" in beam:
            detail += f" {beam['diagonal_angle_deg']:g}°"
        if beam.get("diagonal_hoops_mm"):
            d, pitch = beam["diagonal_hoops_mm"][:2]
            detail += f"   ·   ties Ø{d:g} @ {pitch:g}"
        yield _Item(floor(round(z * 1000)), "Coupling beam", beam["beam"], _pair(g["tw_m"] * 1000, g["depth_m"] * 1000),
                    "", f"{detail}   ·   {1000 * g['ln_m']:g} mm clear")


def _schedule(folder, outputs):
    identity = json.loads((folder.parent / "Identity.json").read_bytes())
    bind, job = identity["binding"], identity["job"]
    card = _read(folder / "Inputs.json", bind["inputs_sha256"])
    run = json.loads((folder / "Nonlinear_RC_Config.json").read_bytes())
    _require(bind["job"] == job["id"] == folder.parent.name and job["layout"] == card["layout"]
             and job["plan"] == card["plan"], "job / inputs")
    recorded = identity["config"]
    _require(all(run[k] == v for k, v in recorded.items()) and
             all(k in recorded for k in ("expected_reinforcement_sha256", "supplemental_fvd",
                                         "expected_model_sha256", "coupling_beam_demand_sha256")), "run configuration")
    root = Path(run["model_folder"]).resolve()
    _require(root.is_relative_to(outputs.resolve()) and root.name == card["layout"], "trial model location")
    if trial_t3_reports.applies(folder):
        _require(job["study"] == "OutriggerBeamsT3"
                 and root == outputs.resolve() / "OutriggerBeams/T3/Cases" / card["layout"],
                 "Trial 3 study and layout")
    cfg = _read(root / "OpenSees_Complete_Model_Config_V118.json", card["config_sha256"])
    bars = _read(folder / "Reinforcement_Design.json", run["expected_reinforcement_sha256"])
    header = _read(folder / "Coupling_Beam_Strength.json", run["coupling_beam_demand_sha256"])
    for key in ("model_sha256", "config_sha256"):
        _require(card[key] == job[key] == bars[key] == bind[key], key)
    _require(header["model_data_sha256"] == run["expected_model_sha256"] == card["model_sha256"]
             and header["model_config_sha256"] == card["config_sha256"], "header model")
    _require(bars["mechanical_frame_sha256"] == job["frame_sha256"] and bars["table_digest_sha256"] == job["design_table_sha256"]
             and bars["layout"] == card["layout"] and bars["study"] == job["study"], "reinforcement schedule")
    _require(bars["plate_schedule_mm"] == job["plate_schedule_mm"] == cfg["core_trial"]["plate_schedule_mm"], "plate schedule")
    path = root / "OpenSees_Complete_Model_Data_V118.json"
    frames, slabs, plates = _geometry(path, card["model_sha256"], card["config_sha256"], _stamp(path))
    levels = list(accumulate(cfg["storey_heights_mm"], initial=0))
    def floor(z):
        index = bisect_left(levels, z)
        _require(0 < index < len(levels), f"elevation {z} mm")
        return index
    items = list(_frame_rows(bars, frames, floor, cfg))
    items.extend(_wall_rows(bars, header, plates, floor, levels))
    items.extend(_leg_rows(card, run, frames, floor))
    items.extend(_Item(floor(z), "Slab", member, f"{depth:g} mm") for z, member, depth in slabs)
    _require(len(bars["coupling_beams"]) == len(header["lintels"]) and bars["walls"], "wall and coupling coverage")
    _require(len({(r.floor, r.family, r.member, r.zone) for r in items}) == len(items), "duplicate member zones")
    title = (f"{job['study']}  ·  {card['layout']}     Model {card['model_sha256'][:10]}     "
             f"Bars {run['expected_reinforcement_sha256'][:10]}     "
             f"M{header['geometry']['fck_mpa']:g}  /  Fe{bars['steel_fy_MPa']:g}")
    return title, tuple(sorted(items))


def _view(items, reference, detail, family_filter="All", term=""):
    """Match unlike schedules by floor, object and zone. Never count beam zones as beams."""
    if detail:
        def index(data):
            return {(r.floor, r.family, r.member, r.zone): (r.size, r.detail) for r in data}
        left, right = index(items), index(reference or ())
        for key in sorted(left.keys() | right.keys()):
            a, b = left.get(key), right.get(key)
            yield (*key, *(a or ("—", "")), *(b or ("—", ""))), reference is not None and a != b
    else:
        def index(data):
            return {(family, size): (floors, count) for family, size, floors, count in _summary(data)}
        left, right = index(items), index(reference or ())
        for family in _FAMILIES:
            keys = [key for key in dict.fromkeys([*left, *right]) if key[0] == family]
            if not keys and family in ("Brace", "FVD") and family_filter in ("All", family) and not term:
                yield (family, "None in selection", "—", 0, "—", 0), False
            for key in keys:
                a, b = left.get(key, ("—", 0)), right.get(key, ("—", 0))
                yield (*key, *a, *b), reference is not None and a != b


def _prepared(outputs):
    roots = [("L5R40", "Study42/Trials/OtherInspected"), ("L5R40", "Study42/Trials/InspectedV2")]
    roots += [(f"T{arm} common", f"OutriggerBeams/T{arm}/Nonlinear_M0_M6/Prepared") for arm in (1, 2)]
    roots.append(("B21", "OutriggerBeams/B21/Nonlinear/Prepared"))
    roots += [("T3 critical", "OutriggerBeams/T3/Critical/Prepared"), ("Final sizes", "OutriggerBeams/T3/Nonlinear_M0_M6/Prepared")]
    return {f"{name}   ·   {path.parent.name}": path.parent
            for name, root in roots for path in sorted((outputs / root).glob("*/*/Inputs.json"))}


def _signature(folder):
    paths = [folder.parent / "Identity.json", folder / "Inputs.json", folder / "Nonlinear_RC_Config.json",
             folder / "Reinforcement_Design.json", folder / "Coupling_Beam_Strength.json"]
    return folder, tuple(_stamp(p) for p in paths)


class SizePanel:
    """Selected trial and optional pinned comparison. [REF docs/source/components/ui/trial_sizes.py.md]"""

    def __init__(self, parent, outputs):
        from concurrent.futures import ThreadPoolExecutor
        import tkinter as tk
        from tkinter import ttk

        self.root = Path(outputs)
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="trial-sizes")
        self.pending = self.signature = self.pinned = self.current = self.timer = None
        self.live = None
        self.choices = {}
        self.box = box = ttk.Frame(parent, name="sizes")
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=(6, 3))
        ttk.Label(bar, text="Trial sizes", font=("Segoe UI", 12, "bold"), foreground="#09576b").pack(side="left")
        ttk.Label(bar, text="Run or prepared inputs").pack(side="left", padx=(14, 0))
        self.source = ttk.Combobox(bar, state="readonly", width=44, postcommand=self._choices)
        self.source.set("Selected run")
        self.source.pack(side="left", padx=10)
        self.source.bind("<<ComboboxSelected>>", lambda e: self.select())
        self.pin = ttk.Button(bar, text="Pin for comparison", command=self._pin, state="disabled")
        self.pin.pack(side="left")
        self.changes = tk.BooleanVar(box)
        self.changed = ttk.Checkbutton(bar, text="Changes only", variable=self.changes, command=self._draw)
        self.changed.state(["disabled"])
        self.changed.pack(side="left", padx=8)
        self.title = ttk.Label(box, foreground="#08576a", wraplength=1120)
        self.title.pack(fill="x", pady=(0, 3))
        self.compare = ttk.Label(box, foreground="#805021", wraplength=1120)
        filters = self.filters = ttk.Frame(box)
        filters.pack(fill="x", pady=(2, 5))
        self.detail = tk.BooleanVar(box)
        for name, value in (("Sizes", False), ("Members and bars", True)):
            ttk.Radiobutton(filters, text=name, value=value, variable=self.detail, command=self._draw).pack(side="left")

        def combo(name, choices, width):
            ttk.Label(filters, text=name).pack(side="left", padx=(10, 3))
            widget = ttk.Combobox(filters, width=width, state="readonly", values=("All", *choices))
            widget.current(0)
            widget.pack(side="left")
            widget.bind("<<ComboboxSelected>>", lambda e: self._draw())
            return widget

        self.family = combo("Member", _FAMILIES, 15)
        self.level = combo("Storey", (), 5)
        ttk.Label(filters, text="Find ID").pack(side="left", padx=(10, 3))
        self.search = tk.StringVar(box)
        ttk.Entry(filters, textvariable=self.search, width=15).pack(side="left")
        self.search.trace_add("write", self._find)
        ttk.Button(filters, text="Reset filters", command=self._clear).pack(side="left", padx=7)
        frame = ttk.Frame(box)
        frame.pack(fill="both", expand=True)
        self.grid = tree = ttk.Treeview(frame, show="headings", height=12, selectmode="browse")
        for side, orient in (("bottom", "horizontal"), ("right", "vertical")):
            axis = orient == "horizontal"
            scroll = ttk.Scrollbar(frame, orient=orient, command=tree.xview if axis else tree.yview)
            scroll.pack(side=side, fill="x" if axis else "y")
            tree.configure(**{("x" if axis else "y")+"scrollcommand": scroll.set})
        tree.pack(fill="both", expand=True)
        tree.tag_configure("stripe", background="#edf5f8")
        tree.tag_configure("change", background="#fff0ca", foreground="#673814")
        tree.bind("<Double-1>", self._drill)
        self.note = ttk.Label(box, foreground="#435a66", wraplength=1130)
        self.note.pack(fill="x", pady=(4, 0))
        box.bind("<Destroy>", self._close, add="+")

    def _close(self, event):
        if event.widget is self.box:
            if self.timer is not None:
                self.box.after_cancel(self.timer)
            self.pool.shutdown(wait=False, cancel_futures=True)

    def _choices(self):
        self.choices = {"Prepared   ·   " + k: v for k, v in _prepared(self.root).items()}
        self.source.configure(values=("Selected run", *self.choices))

    def follow(self, name, folder, *, force=False):
        """Follow a row by its complete path, including its trial root. [REF docs/source/components/ui/trial_sizes.py.md]"""
        if self.live != (name, folder):
            self.live = name, folder
            self.source.set("Selected run")
        self.select(force=force)

    def select(self, *, force=False):
        """Read the selected input set without touching the analysis. [REF docs/source/components/ui/trial_sizes.py.md]"""
        choice = self.source.get()
        label, folder = self.live if choice == "Selected run" and self.live else (choice, self.choices.get(choice))
        try:
            signature = _signature(folder) if folder else None
            error = "Select a run or a prepared case."
        except OSError as exc:
            signature, error = None, f"Inputs unavailable · {exc}"
        if signature and signature == self.signature and not force:
            return
        if self.pending is not None:
            self.pending.cancel()
        self.signature, self.current, self.pending = signature, None, None
        self.pin.configure(state="normal" if self.pinned else "disabled")
        self._draw()
        if not signature:
            self.title.configure(text=error)
            return
        self.label = label
        self.title.configure(text=f"{label}    ·    Checking model and reinforcement…")
        self.pending = self.pool.submit(_schedule, folder, self.root)
        if self.timer is None:
            self.timer = self.box.after(60, self._poll)

    def _poll(self):
        self.timer = None
        if self.pending is None:
            return
        if not self.pending.done():
            self.timer = self.box.after(60, self._poll)
            return
        try:
            info, items = self.pending.result()
            self.current = (f"{self.label}    ·    {info}", items)
            self.title.configure(text=self.current[0])
            self.pin.configure(state="normal")
            floors = sorted({x.floor for x in items})
            self.level.configure(values=("All", *floors))
            if self.level.get() not in ("All", *map(str, floors)):
                self.level.current(0)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, OverflowError) as exc:
            self.title.configure(text=f"{self.label}    ·    Sizes unavailable    ·    {exc}")
            self.signature = None
        self.pending = None
        self._draw()

    def _clear(self):
        self.level.current(0)
        self.family.current(0)
        self.changes.set(False)
        self.search.set("")
        self._draw()

    def _find(self, *args):
        if self.search.get():
            self.detail.set(True)
        self._draw()

    def _drill(self, event):
        row = self.grid.identify_row(event.y)
        if row and not self.detail.get():
            self.family.set(self.grid.item(row, "values")[0])
            self.detail.set(True)
            self._draw()

    def _pin(self):
        self.pinned = None if self.pinned else self.current
        if self.pinned:
            self.compare.configure(text="Pinned   ·   " + self.pinned[0])
            self.compare.pack(before=self.filters, fill="x")
            self.changed.state(["!disabled"])
        else:
            self.compare.pack_forget()
            self.changes.set(False)
            self.changed.state(["disabled"])
        self.pin.configure(text="Unpin" if self.pinned else "Pin for comparison",
                           state="normal" if self.pinned or self.current else "disabled")
        self._draw()

    def _draw(self):
        tree = self.grid
        tree.delete(*tree.get_children())
        if not self.current:
            self.note.configure(text="")
            return
        detail = self.detail.get()
        columns = ([("Storey", 65), ("Member", 122), ("Object / pier / device", 181), ("Zone", 78),
                    ("Size mm / FVD", 151), ("Bars mm / assignment", 520),
                    ("Pinned size", 150), ("Pinned bars / assignment", 520)] if detail else
                   [("Member", 140), ("Section mm / FVD", 200), ("Storeys", 156), ("Count", 80),
                    ("Pinned storeys", 156), ("Pinned count", 104)])
        if not self.pinned:
            columns = columns[:-2]
        tree.configure(columns=[k for k, w in columns])
        for k, width in columns:
            tree.heading(k, text=k, anchor="w")
            tree.column(k, width=width, minwidth=width, anchor="w")
        family, level, term = self.family.get(), self.level.get(), self.search.get().strip().lower()
        def subset(dataset):
            return [r for r in dataset[1] if family in ("All", r.family) and level in ("All", str(r.floor))
                    and term in r.member.lower()]
        count = 0
        for values, different in _view(subset(self.current), subset(self.pinned) if self.pinned else None, detail, family, term):
            if not different and self.changes.get():
                continue
            tag = "change" if different else ("stripe" if count % 2 else "")
            tree.insert("", "end", values=values[:len(columns)], tags=(tag,))
            count += 1
        tree.yview_moveto(0)
        tree.xview_moveto(0)
        hint = "Rows show individual zones." if detail else "Unique members. Use Members and bars for reinforcement changes."
        self.note.configure(text=f"{count} rows   ·   {hint}   ·   Cd in kN(s/m)^α   ·   Saved inputs only. Member checks are separate.")
