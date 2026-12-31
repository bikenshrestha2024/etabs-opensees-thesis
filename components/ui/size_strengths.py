"""Sizes of every member type and their unconfined and confined strengths on the run form.

The concrete and section strengths come from ``components.nbc105.member_strengths``, which uses the functions that build the nonlinear sections.
Hoops confine concrete only, so the steel members have one strength.
[REF docs/source/components/ui/size_strengths.py.md]
"""
from __future__ import annotations

from collections import Counter
from itertools import accumulate

from components.model import common_sections

ELEMENTS = ("Beams", "Columns", "Shear walls", "Coupling beams", "Steel plate", "Steel braces", "Dampers (FVD)")
COLUMNS = {"Size (mm)": 110, "Property": 290, "Unconfined": 110, "Confined": 130, "Remark": 640}
ALL_SIZES = "All sizes"
SAME, STEEL = "same", "Steel. Hoops act on concrete only."
USE = "Highest use in gravity, ESM and MRSM"


def _mm(*values):
    return " × ".join(f"{v:,.4g}" if v < 1000 else f"{v:,.0f}" for v in values)


def _listed(names):
    return ", ".join(map(str, names[:-1])) + " and " + str(names[-1]) if len(names) > 1 else str(names[0])


def _runs(numbers):
    """14, 15, 16 becomes "14 to 16"."""
    numbers, found = sorted(numbers), []
    for n in numbers:
        if found and found[-1][-1] == n - 1:
            found[-1].append(n)
        else:
            found.append([n])
    return [text for run in found for text in ([f"{run[0]} to {run[-1]}"] if len(run) > 2 else map(str, run))]


def _storey(z_m):
    """Storey whose floor lies at this height."""
    levels = [v / 1000 for v in accumulate(common_sections.STOREY_MM)]
    return min(range(len(levels)), key=lambda k: abs(levels[k] - z_m)) + 1


def size_cells(design, *, braces=(), dampers=None):
    """(member type, size in mm, short note) of every member type. ``braces`` lists the layouts with steel braces and ``dampers`` counts the devices.

    [REF docs/source/components/ui/size_strengths.py.md]
    """
    beams = Counter((b["width_mm"], b["depth_mm"]) for b in design["beams"])
    usual = beams.most_common(1)[0][0]
    other = {}
    for b in design["beams"]:
        if (b["width_mm"], b["depth_mm"]) != usual:
            other.setdefault((b["width_mm"], b["depth_mm"]), set()).add(_storey(b["z_m"]))
    note = "; ".join(f"{_mm(*size)} at storey{'s' if len(at) > 1 else ''} {_listed(_runs(at))}" for size, at in sorted(other.items())) or "every storey"
    each = lambda group, key: sorted({row[key] for row in design[group] if row.get(key)})
    plates, headers, tubes = each("walls", "plate_mm"), design["coupling_beams"], design.get("braces") or ()
    dampers = {k: n for k, n in (dampers or {}).items() if n}
    same = {n: [k for k in dampers if dampers[k] == n] for n in dict.fromkeys(dampers.values())}
    ribs = "no ribs" if common_sections.ROUND_MM and all("ribs" not in b["section"] for b in tubes) else "with ribs"
    legs = common_sections.DAMPER
    return [
        ("Beams", _mm(*usual), note),
        ("Columns", " or ".join(_mm(v, v) for v in each("columns", "size_mm")), "every storey"),
        ("Shear walls", " or ".join(map(_mm, each("walls", "thickness_mm"))), "every pier and storey"),
        ("Steel plate", " or ".join(map(_mm, plates)) or "none", "inside every wall pier" if plates else ""),
        ("Coupling beams", " or ".join(sorted({_mm(1e3 * h["thickness_m"], 1e3 * h["depth_m"]) for h in headers})) or "none",
         "clear span " + " or ".join(_mm(1e3 * v) for v in each("coupling_beams", "span_m")) if headers else ""),
        ("Steel braces", " or ".join(sorted({"Tube " + b["section"].split()[0].replace("*", " × ") for b in tubes})) or "none",
         " · ".join(filter(None, (ribs, ", ".join(braces)))) if tubes else ""),
        ("Dampers (FVD)", f"Cd {legs['Cd']:,.0f} · α {legs['alpha']:g}" if dampers else "none", " · ".join(f"{n} in {_listed(names)}" for n, names in same.items()))]


def _row(size, item, unconfined, confined, remark=""):
    return dict(size=size, item=item, unconfined=unconfined, confined=confined, remark=remark)


def _span(row, key, unit, digits):
    low, high = (row[f"{key}_{end}_{unit}"] for end in ("low", "high"))
    if low is None:
        return "no hoops"
    low, high = f"{low:,.{digits}f}", f"{high:,.{digits}f}"
    return low if low == high else f"{low} to {high}"


def hoop_text(hoops):
    """Hoops written as diameter@spacing in one short phrase. [REF docs/source/components/ui/size_strengths.py.md]"""
    sizes, steps = zip(*([float(v) for v in one.split("@")] for one in hoops.split(", ")))
    ends = lambda values: " to ".join(f"{v:g}" for v in sorted({min(values), max(values)}))
    return f"Hoops {ends(sizes)} mm at {ends(steps)} mm"


def _concrete(row, name="Concrete"):
    """Rows of one concrete table line."""
    size, share = row["size"], "Outside the hoops / inside the hoops. Mander et al. 1988" if row["fcc_low_MPa"] else "The web has no hoops"
    first = f"{name} cylinder strength (MPa)"
    return [_row(size, first[0].upper() + first[1:], f"{row['cylinder_MPa']:.1f}", _span(row, "fcc", "MPa", 1),
                 f"{share}. Cube strength {row['fck_MPa']:.0f}. Gravity, ESM and MRSM use the design stress {row['design_MPa']:.1f}"),
            _row(size, "Strain at that strength (%)", f"{row['peak_pct']:.2f}", _span(row, "ecc", "pct", 2)),
            _row(size, "Strain at which it is lost (%)", f"{row['lost_pct']:.2f}", _span(row, "ecu", "pct", 2), hoop_text(row["hoops"]) if row["fcc_low_MPa"] else "")]


def _highest(rows, key="use"):
    found = [r[key] for r in rows if r.get(key) is not None]
    return f"{max(found):.2f}" if found else "–"


def _bending(row, twice):
    """Moment, axial strength and ductility of one governing section."""
    where = "" if row["direction"] == "Either axis" else ", " + row["direction"].lower()
    where += f", {row['reason']}" if twice else ""
    axial = f", axial {'compression' if row['axial_kN'] > 0 else 'tension'} {abs(row['axial_kN']):,.0f} kN" if row["axial_kN"] else ""
    member = f"Member {row['member']} at {row['z_m']:g} m, {row['reason']}{axial}"
    times = lambda value: "–" if value is None else f"{value:.1f}"
    return [_row(row["size"], f"Moment strength{where} (kN·m)", f"{row['plain_kNm']:,.0f}", f"{row['confined_kNm']:,.0f}", f"{member}. Factored design strength {row['design_kNm']:,.0f}"),
            _row(row["size"], f"Bending beyond yield{where} (times)", times(row["plain_ductility"]), times(row["confined_ductility"]), f"Last curvature over yield curvature. Ends by {row['ended_by']}")]


def strength_rows(design):
    """Rows of the strength table for every member type. Clears the OpenSees model of this process. [REF docs/source/components/ui/size_strengths.py.md]"""
    from components.nbc105 import brace_end, member_strengths
    from components.nonlinear_time_history import wall_steel_plates as steel

    concrete, moments = member_strengths.concrete_rows(design), member_strengths.moment_rows(design)
    of = lambda name: [r for r in concrete if r["element"] == name]
    rows = {name: [] for name in ELEMENTS}
    for group, name in (("beams", "Beams"), ("columns", "Columns")):
        for line in of(name):
            bent = [r for r in moments if (r["element"], r["size"]) == (name, line["size"])]
            twice = len({r["reason"] for r in bent}) > 1
            rows[name] += [*_concrete(line), *(x for r in bent for x in _bending(r, twice))]
            if bent:
                rows[name].append(_row(line["size"], "Axial strength (kN)", f"{bent[0]['plain_axial_kN']:,.0f}", f"{bent[0]['confined_axial_kN']:,.0f}",
                                       "Whole section with plain concrete / core inside the hoops after the cover is lost"))
            same = [r for r in design[group] if member_strengths._size(group, r) == line["size"]]
            rows[name].append(_row(line["size"], USE, _highest(same), "not used", "The linear checks count no confinement"))
    for line in of("Wall ends"):
        rows["Shear walls"] += _concrete(line, "End zone concrete")
    for line in of("Wall webs"):
        rows["Shear walls"] += _concrete(line, "Web concrete")[:1]
        rows["Shear walls"].append(_row(line["size"], USE, _highest(design["walls"]), "not used", "The linear checks count no confinement"))
    for line in of("Coupling beam diagonals"):
        rows["Coupling beams"] += _concrete(line, "Diagonal cage concrete")
        rows["Coupling beams"][-1]["remark"] += ". The small cages lie outside the tested hoop ratios, so the confined value informs only. The diagonal bars carry the shear"
    if design["coupling_beams"]:
        size = member_strengths._size("coupling_beams", design["coupling_beams"][0])
        rows["Coupling beams"].append(_row(size, USE, _highest(design["coupling_beams"]), "not used", "Shear strength of the diagonal bars"))
    plated = [w for w in design["walls"] if w.get("plate_mm")]
    for size in sorted({w["plate_mm"] for w in plated}):
        same = [w for w in plated if w["plate_mm"] == size]
        short = min(same, key=lambda w: w["length_mm"])
        rows["Steel plate"] += [
            _row(_mm(size), "Yield stress (MPa)", f"{steel.FY:.0f}", SAME, STEEL),
            _row(_mm(size), f"Shear strength in a {_mm(short['length_mm'])} mm pier (kN)", f"{short['plate_shear_kN']:,.0f}", SAME, "0.9 × 0.6 Fy A, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126"),
            _row(_mm(size), USE, _highest(same, "plate_use"), SAME, "Axial force, bending and shear together")]
    tubes = design.get("braces") or []
    for section in sorted({b["section"] for b in tubes}):
        same = [b for b in tubes if b["section"] == section]
        size = section.split()[0].replace("*", " × ")
        ratio, limit = brace_end.wall_ratio([float(v) for v in section.split()[0].split("*")])
        rows["Steel braces"] += [
            _row(size, "Yield stress (MPa)", f"{brace_end.FY:.0f}", SAME, STEEL),
            _row(size, "Steel area (mm²)", f"{same[0]['gross_area_mm2']:,.0f}", SAME),
            _row(size, "Ribs", "not needed" if ratio <= limit else "needed", SAME,
                 f"Diameter over wall {ratio:.1f}, limit {limit:.1f} for a highly ductile brace, ANSI/AISC 341-22 Table D1.1a, p. 9.1-17"),
            _row(size, "Design strength in tension (kN)", f"{min(b['yield_kN'] for b in same):,.0f}", SAME, "Yielding of the whole section"),
            _row(size, "Design strength in compression (kN)", f"{min(b['buckling_kN'] for b in same):,.0f}", SAME, f"Buckling. Slenderness up to {max(b['slenderness'] for b in same):.1f}"),
            _row(size, USE, _highest(same), SAME)]
    legs = common_sections.DAMPER
    rows["Dampers (FVD)"] = [_row("", item, value, SAME, remark) for item, value, remark in (
        ("Damping coefficient Cd (kN·(s/m)^α)", f"{legs['Cd']:,.0f}", "One damper. Fluid device, so confinement does not apply"),
        ("Velocity exponent α", f"{legs['alpha']:g}", "Force = Cd × velocity^α"), ("Stiffness K in series (kN/m)", f"{legs['K']:,.0f}", "Oil column, cylinder and brace"))]
    return rows


class Panel:
    """Drop-downs for the member type and its size above a table of unconfined and confined values. [REF docs/source/components/ui/size_strengths.py.md]"""

    def __init__(self, parent):
        import tkinter as tk
        from tkinter import ttk

        self.rows = {name: [] for name in ELEMENTS}
        top = ttk.Frame(parent)
        top.pack(fill="x", pady=(4, 2))
        self.element, self.size, self.note = tk.StringVar(parent, ELEMENTS[0]), tk.StringVar(parent, ALL_SIZES), tk.StringVar(parent, "Reading the design…")
        ttk.Label(top, text="Member type").pack(side="left", padx=(2, 4))
        ttk.Combobox(top, textvariable=self.element, values=ELEMENTS, state="readonly", width=18).pack(side="left")
        ttk.Label(top, text="Size (mm)").pack(side="left", padx=(14, 4))
        self.sizes = ttk.Combobox(top, textvariable=self.size, state="readonly", width=16)
        self.sizes.pack(side="left")
        ttk.Label(top, textvariable=self.note, foreground="#15576b").pack(side="left", padx=14)
        self.box = ttk.Frame(parent, width=1000, height=170)
        self.box.pack(fill="both", expand=True)
        self.box.pack_propagate(False)
        self.table = ttk.Treeview(self.box, show="headings", columns=list(COLUMNS), height=6, style="Compact.Treeview")
        bar, across = ttk.Scrollbar(self.box, command=self.table.yview), ttk.Scrollbar(self.box, orient="horizontal", command=self.table.xview)
        for name, width in COLUMNS.items():
            self.table.heading(name, text=name)
            self.table.column(name, width=width, minwidth=60, stretch=name == "Remark", anchor="w" if name in ("Property", "Remark") else "center")
        bar.pack(side="right", fill="y")
        across.pack(side="bottom", fill="x")
        self.table.configure(yscrollcommand=bar.set, xscrollcommand=across.set)
        self.table.pack(fill="both", expand=True)
        self.element.trace_add("write", self._element)
        self.size.trace_add("write", self._fill)

    def show(self, design, rows=None):
        """Fill the panel from one saved design, or say that there is none. ``rows`` are its finished ``strength_rows``.

        [REF docs/source/components/ui/size_strengths.py.md]
        """
        self.rows = (rows or strength_rows(design)) if design else {name: [] for name in ELEMENTS}
        self.note.set("Same bars and sizes in M0 to M6. Unconfined is the concrete outside the hoops, confined the concrete inside them." if design else "No design is saved for this model.")
        self.usual = {}
        for group, name in (("beams", "Beams"), ("columns", "Columns")) if design else ():
            from components.nbc105.member_strengths import _size
            self.usual[name] = Counter(_size(group, r) for r in design[group]).most_common(1)[0][0]
        self._element()

    def _element(self, *_):
        sizes = list(dict.fromkeys(r["size"] for r in self.rows[self.element.get()] if r["size"]))
        self.sizes.configure(values=[*sizes, ALL_SIZES] if len(sizes) > 1 else sizes or [ALL_SIZES])
        self.size.set(getattr(self, "usual", {}).get(self.element.get()) or (sizes[0] if len(sizes) == 1 else ALL_SIZES))

    def _fill(self, *_):
        self.table.delete(*self.table.get_children())
        for r in self.rows[self.element.get()]:
            if self.size.get() in (ALL_SIZES, r["size"]):
                self.table.insert("", "end", values=(r["size"], r["item"], r["unconfined"], r["confined"], r["remark"]))
