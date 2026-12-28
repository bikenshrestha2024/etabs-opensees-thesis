"""Excel and Word report of the common bars of M0 to M6 and of every check with them.

[REF docs/source/components/nbc105/common_design_report.py.md]

It reads the saved bar design, the load combination check and the elastic member check of each layout. Nothing is designed here.
A layout with other bars or without one of the checks stops the report.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
from typing import NamedTuple

from components.nbc105 import common_design, reinforcement_design as design
from components.nbc105 import rc_section_design as rc

NAME = "Common_Bars"
STEEL = 7.85                                             # t/m3
METHODS = dict(Gravity="Gravity 1.2 DL + 1.5 LL", ESM="ESM, ULS", MRSM="MRSM, ULS", SLS="ESM and MRSM, SLS", LTHA="Elastic time history, mean of the records")
BASIS = (
    ("Load combinations", "1.2 DL + 1.5 LL, DL + 0.3 LL ± E, 0.9 DL ± E for ULS; DL + 0.3 LL ± E for SLS", "NBC 105:2025 §3.6.1, pp. 19–20"),
    ("Frame alone", "Beams and columns also carry 25% of the base shear without walls and braces", "NBC 105:2025 §1.3, p. 3"),
    ("Beams", "Bending with torsion, hoops for the shear of a yielding beam", "NBC 105:2025 Annex A §4.1, pp. 60–64"),
    ("Columns", "Bending about both axes with axial force, columns stronger than beams, hoops", "NBC 105:2025 Annex A §§4.2–4.3, pp. 64–72"),
    ("Beam-column joints", "Joint shear and strong column", "NBC 105:2025 Annex A §4.4, pp. 70–74"),
    ("Walls", "Bending with axial force, end zones, shear limit 0.62√fck", "NBC 105:2025 Annex A §§5.1–5.8, pp. 76–80"),
    ("Steel plates in the walls", "Vn = 0.6 Asp Fy, φ 0.90, without the concrete. Shear with axial force and bending of the plate by its plastic strength", "ANSI/AISC 341-22 §H6.5b, Eq. H6-1, p. 9.1-126"),
    ("Coupling beams", "Diagonal bars for shear, bending and axial force", "NBC 105:2025 Annex A §5.5, pp. 78–79"),
    ("Members beside braces", "G ± 1.1 · 1.25 · θ · E, with θ up to 2.0 and never above brace yield", "NBC 105:2025 Annex B §§6.1–6.2, pp. 93–94"),
    ("Steel braces", "Yield and buckling. Round tubes and tubes with welded ribs: curve b", "IS 800:2007 §§6.2, 7.1.2.1, Table 10, p. 44"),
    ("Elastic time history", "Eight matched pairs, X and Y together, P-Delta, 5% damping, earthquake forces divided by Rμ = 3.5, mean of the records", "NBC 105:2025 §§8.1.1–8.1.3, pp. 42–43"),
    ("Section strength", "Strength of concrete sections in bending and shear", "IS 456:2000 §§38–41"),
)


class Layout(NamedTuple):
    """Everything that is saved for one layout. ``own`` is the last bar design of this layout alone, or None. [REF docs/source/components/nbc105/common_design_report.py.md]"""
    payload: dict
    design: dict
    own: dict | None
    combinations: list
    history: dict | None


def read(folder):
    """{layout: Layout} of M0 to M6. [REF docs/source/components/nbc105/common_design_report.py.md]"""
    from components.linear_time_history import member_check
    from components.nbc105 import combination_checks
    from components.ui.opensees_studio_case import load_case
    from components.ui.studio_damped_nltha import layout_cases

    out = {}
    for name, root, digest in layout_cases(folder):
        saved = design.latest_design(root, digest)
        if saved is None:
            raise ValueError(f"{name} has no bar design. Run the common design first.")
        own = None
        for path in sorted(saved.parents[1].glob(f"*/{design.DESIGN}"), reverse=True):
            found = json.loads(path.read_bytes())
            if found["model_sha256"] == digest and "common_bars" not in found:
                own = found
                break
        checked, history = combination_checks.latest(root, digest), member_check.latest(root, digest)
        checked, history = (one if one and one["design"] == saved.parent.name else None for one in (checked, history))
        out[name] = Layout(load_case(root).payload, json.loads(saved.read_bytes()), own, checked["rows"] if checked else [], history)
    return out


def _method(row):
    return "SLS" if row["state"] == "SLS" else "Gravity" if row["case"].startswith("ULS_GRAVITY") else "ESM" if row["case"].startswith("ESM") else "MRSM"


def uses(layouts):
    """{member group: {layout: {method: highest use}}}. [REF NBC105-2025 §§3.6.1, 8.1.3, printed pp. 19–20, 42–43]"""
    out = {}
    for name, one in layouts.items():
        for row in one.combinations:
            mine = out.setdefault(row["group"], {}).setdefault(name, {})
            mine[_method(row)] = max(mine.get(_method(row), 0.), row["highest_use"])
        for row in (one.history or {}).get("rows", ()):
            out.setdefault(row["group"], {}).setdefault(name, {})["LTHA"] = row["highest_use"]
    return out


def design_uses(layouts):
    """{member group: highest use in the bar design}. It adds the raised force beside braces and the shear of a yielding member to the forces of the layouts.

    [REF NBC105-2025 Annex A §§4.1–4.3, printed pp. 60–70; Annex B §6.2, printed p. 94]
    """
    groups = dict(beams="RC beams", columns="RC columns", walls="Shear wall piers", coupling_beams="Coupling beams", slabs="Slabs", braces="Steel braces", dampers="Dampers")
    out = {}
    for key, group in groups.items():
        found = [row["use"] for one in layouts.values() for row in one.design.get(key) or () if row.get("use") is not None]
        if found:
            out[group] = max(found)
    return out


def steel_t(payload, bars):
    """Tonnes of longitudinal steel in beams, columns, walls and coupling beams, without laps, hoops and horizontal wall bars.

    [REF docs/source/components/nbc105/common_design_report.py.md]
    """
    frames = payload["frames"]
    area = lambda face: face[0] * rc.bar_area(face[1])
    levels = lambda name: [float(v) for v in name.split("_")[1].lstrip("Z").split("-")]
    metre = 1e-6 * STEEL
    return {
        "Beams": metre * sum((area(r["top"]) + area(r["bottom"])) * sum(frames[i]["end"] - frames[i]["start"] for i in r["segments"]) for r in bars["beams"]),
        "Columns": metre * sum(r["steel_ratio"] * r["size_mm"] ** 2 * frames[r["segment"]]["length"] for r in bars["columns"]),
        "Walls": metre * sum(r["vertical_steel_mm2"] * (levels(r["pier"])[1] - levels(r["pier"])[0]) for r in bars["walls"]),
        "Coupling beams": metre * sum(2 * r["diagonal_provided_mm2"] * (r["span_m"] ** 2 + r["depth_m"] ** 2) ** .5 for r in bars["coupling_beams"])}


def _hoops(row):
    from components.nbc105.member_design_table import _links

    return _links(row["hoops"])


def tables(layouts):
    """Tables of the workbook. The bars are listed once, because they are the same in every layout.

    [REF docs/source/components/nbc105/common_design_report.py.md]
    """
    from components.nbc105.case_check import code_uses
    from components.nonlinear_time_history.report_tables import Column, Table

    different = common_design.different_bars({name: one.design for name, one in layouts.items()})
    if different:
        raise ValueError(f"The bars are not the same in all layouts: {different}. Run the common design first.")
    without = [name for name, one in layouts.items() if one.history is None or not one.combinations]
    if without:
        raise ValueError(f"Run the combination check and the elastic member check with these bars for {', '.join(without)}.")
    text = lambda key, header: Column(key, header, "@")
    whole, two = (lambda key, header: Column(key, header, "#,##0")), (lambda key, header: Column(key, header, "0.00"))
    first, found, names = next(iter(layouts.values())).design, uses(layouts), list(layouts)
    face = lambda f: f"{f[0]} T{f[1]:.0f}" + (f" in {f[2]} layers" if f[2] > 1 else "")
    governs = lambda row, key="case": row[key].split()[0]
    result = [dict(group=group, layout=name, **{m: found[group].get(name, {}).get(m) for m in METHODS}, highest=max(found[group][name].values()),
                   result="PASS" if max(found[group][name].values()) <= 1 + 1e-9 else "FAIL") for group in found for name in names if name in found[group]]
    drift = [dict(layout=name, X=one.history["drift"]["X"], Y=one.history["drift"]["Y"], records=len(one.history["records"])) for name, one in layouts.items()]
    steel = [dict(layout=f"{name}, own bars", **steel_t(one.payload, one.own)) for name, one in layouts.items() if one.own]
    steel.append(dict(layout="Common bars, every layout", **steel_t(next(iter(layouts.values())).payload, first)))
    for row in steel:
        row["total"] = sum(v for k, v in row.items() if k != "layout")
    size = lambda a, b: f"{a:.0f} × {b:.0f}"
    pages = [
        Table("Result", "Highest use of every kind of member with the common bars. 1.00 is the limit",
              (text("group", "Member"), text("layout", "Layout"), *(two(k, v) for k, v in METHODS.items()), two("highest", "Highest"), text("result", "Result")), result,
              "Forces of the layout itself. A pass is a number inside its limit, not a design approval."),
        Table("Design rules", "Highest use in the bar design, all layouts together. 1.00 is the limit",
              (text("group", "Member"), two("use", "Highest use"), text("result", "Result")),
              [dict(group=group, use=use, result="PASS" if use <= 1 + 1e-9 else "FAIL") for group, use in design_uses(layouts).items()],
              "The design also raises the earthquake force beside braces (NBC 105:2025 Annex B §6.2, p. 94) and gives beams and columns the shear of their yielding ends (Annex A §§4.1–4.3, pp. 60–70)."),
        Table("Codes", "Walls and coupling beams code by code, highest use in all layouts. 1.00 is the limit",
              (text("rule", "Rule"), text("source", "Source, printed page"), text("role", "Role"), two("use", "Highest use"), text("over", "Over the limit"), text("member", "Member")),
              [dict(rule=rule, source=one["source"], role="Decides" if one["decides"] else "Side value", use=one["use"], over=f"{one['over']} of {one['members']}", member=one["member"])
               for rule, one in code_uses(first).items()], "NBC 105:2025 decides, and AISC 341 for the steel plates, for which NBC has no rule. A side value above 1.00 is no failure."),
        Table("Elastic drift", "Largest storey drift under the records, elastic. The ULS limit is 2.5%", (text("layout", "Layout"), Column("X", "X", "0.00%"), Column("Y", "Y", "0.00%"), whole("records", "Records")), drift),
        Table("Steel weight", "Longitudinal steel in tonnes, without laps, hoops and horizontal wall bars",
              (text("layout", "Bars"), *(whole(k, k) for k in ("Beams", "Columns", "Walls", "Coupling beams")), whole("total", "Total")), steel,
              "Own bars: the last design of each layout alone."),
        Table("Beams", "Bars of every beam zone, the same in M0 to M6",
              (text("beam", "Beam"), Column("z", "Level (m)", "0.0"), text("zone", "Zone"), text("size", "Size (mm)"), text("top", "Top"), text("bottom", "Bottom"), text("hoops", "Hoops"), text("governs", "Governing layout")),
              [dict(beam=r["beam"], z=r["z_m"], zone=r["zone"].capitalize(), size=size(r["width_mm"], r["depth_mm"]), top=face(r["top"]), bottom=face(r["bottom"]), hoops=_hoops(r), governs=governs(r)) for r in first["beams"]]),
        Table("Columns", "Bars of every column storey, the same in M0 to M6",
              (text("column", "Column"), whole("storey", "Storey"), Column("x", "X (m)", "0.0"), Column("y", "Y (m)", "0.0"), text("size", "Size (mm)"), text("bars", "Bars"), Column("ratio", "Steel", "0.00%"), text("hoops", "Hoops"), text("governs", "Governing layout")),
              [dict(column=r["column"], storey=r["storey"], x=r["x_m"], y=r["y_m"], size=size(r["size_mm"], r["size_mm"]), bars=rc.bar_text(r), ratio=r["steel_ratio"], hoops=_hoops(r), governs=governs(r)) for r in first["columns"]]),
        Table("Walls", "Bars of every wall pier, the same in M0 to M6",
              (text("pier", "Pier"), Column("z", "Level (m)", "0.0"), text("size", "Size (mm)"), *((whole("plate", "Steel plate (mm)"),) if plates_of_walls(layouts) else ()), text("web", "Vertical bars, both faces"), text("ends", "End zones"), whole("vertical", "Vertical steel (mm²)"), text("level", "Horizontal bars, both faces"), text("governs", "Governing layout")),
              [dict(pier=r["pier"], z=r["z_m"], size=size(r["length_mm"], r["thickness_mm"]), plate=r.get("plate_mm"), web="T{:.0f} at {:.0f}".format(*r["web_bars"]), ends="{} T{:.0f} each".format(*r["end_bars"]) if r["end_bars"] else "–",
                    vertical=r["vertical_steel_mm2"], level="T{:.0f} at {:.0f}".format(*r["horizontal_bars"]) if r["horizontal_bars"] else "–", governs=governs(r)) for r in first["walls"]]),
        Table("Coupling beams", "Diagonal bars of every coupling beam, the same in M0 to M6",
              (text("beam", "Beam"), Column("z", "Level (m)", "0.0"), text("size", "Size (mm)"), Column("span", "Span (m)", "0.0"), text("bars", "Bars"), text("governs", "Governing layout")),
              [dict(beam=r["beam"], z=r["z_m"], size=size(1e3 * r["thickness_m"], 1e3 * r["depth_m"]), span=r["span_m"], bars=rc.diagonal_text(r), governs=governs(r, "shear_case")) for r in first["coupling_beams"]]),
        Table("Method", "Rules behind the bars and the checks", (text("item", "Item"), text("rule", "Rule"), text("clause", "Clause, printed page")), [dict(item=a, rule=b, clause=c) for a, b, c in _basis(layouts)])]
    return pages


def write(layouts, target):
    """Write the workbook, the figure and the Word report into a new folder. [REF docs/source/components/nbc105/common_design_report.py.md]"""
    from components.nonlinear_time_history.record_demands import _captioned, _grid, _workbook
    from components.nonlinear_time_history.run_report import _Word

    made, target = {t.name: t for t in tables(layouts)}, Path(target)
    target.mkdir(parents=True)
    _workbook(target / f"{NAME}.xlsx", list(made.values()))
    found, names, title = uses(layouts), list(layouts), "Highest use of the common bars under the forces of each layout. 1.00 is the limit"
    grid = _grid(list(found), names, lambda group, name: max(found[group][name].values()) if name in found[group] else None, size=(9.2, 3.2))
    _captioned(grid, title).savefig(target / "Highest_Use.png")
    word = _Word(dict(tables={}), [("Highest_Use", title, target / "Highest_Use.png")])
    failed = [row for row in made["Result"].rows + [dict(r, layout="the bar design") for r in made["Design rules"].rows] if row["result"] == "FAIL"]
    word.text("One bar design for " + names[0] + " to " + names[-1], "Title")
    word.text("Every beam, column, wall, coupling beam and slab has the same size and the same bars in all layouts. The layouts differ only by their outriggers and dampers, so their results can be compared directly.")
    for setup in filter(None, (bars_of_walls(layouts), plates_of_walls(layouts))):
        word.text(setup)
    word.heading("Result")
    word.text("Every member passes every check in every layout." if not failed else "These members do not pass: " + ", ".join(f"{r['group']} in {r['layout']}" for r in failed) + ".")
    word.figure("Highest_Use")
    number = lambda v: "–" if v is None else f"{v:.2f}"
    for group in found:
        word.table(f"{group}, highest use", ("Layout", *METHODS), [(r["layout"], *(number(r[m]) for m in METHODS)) for r in made["Result"].rows if r["group"] == group])
    word.text("Gravity is 1.2 DL + 1.5 LL. ESM and MRSM are the ULS combinations of the static and the spectrum method. SLS holds both methods. LTHA is the mean of the elastic time histories (NBC 105:2025 §8.1.3, pp. 42–43).")
    word.heading("Design rules")
    word.table(made["Design rules"].title, ("Member", "Highest use", "Result"), [(r["group"], number(r["use"]), r["result"]) for r in made["Design rules"].rows], widths=(3, 1.4, 1.4))
    word.text(made["Design rules"].note)
    word.heading("Code by code")
    word.table("Walls and coupling beams, highest use in all layouts. 1.00 is the limit", ("Rule", "Source, printed page", "Role", "Highest use", "Over the limit"),
               [(r["rule"], r["source"], r["role"], number(r["use"]), r["over"]) for r in made["Codes"].rows], widths=(3, 3.6, 1.2, 1.2, 1.4), words=(0, 1, 2))
    word.text(made["Codes"].note)
    word.heading("Steel")
    word.table("Longitudinal steel in tonnes, without laps, hoops and horizontal wall bars", ("Bars", "Beams", "Columns", "Walls", "Coupling beams", "Total"),
               [(r["layout"], *(f"{r[k]:.0f}" for k in ("Beams", "Columns", "Walls", "Coupling beams", "total"))) for r in made["Steel weight"].rows], widths=(3, 1, 1, 1, 1.4, 1))
    word.text("The common bars follow the hardest-worked layout for each member, so they weigh more than any layout alone would need. Do not read the benefit of an outrigger from the steel weight.")
    word.heading("Storey drift")
    word.table("Largest elastic storey drift, mean of the records. Limit 2.5%", ("Layout", "X", "Y"), [(r["layout"], f"{100 * r['X']:.2f}%", f"{100 * r['Y']:.2f}%") for r in made["Elastic drift"].rows])
    word.heading("Method")
    word.table("Rules behind the bars and the checks", ("Item", "Rule", "Clause, printed page"), _basis(layouts), widths=(2, 5, 3.4), words=(0, 1, 2))
    word.heading("Limits of this check")
    word.bullets(["The nonlinear earthquake runs are a separate check (NBC 105:2025 §9.3, pp. 45–48).",
                  "Dampers are left out of the elastic models, because their force depends on speed.",
                  "The records act in one orientation, X with the first and Y with the second component. §9.3.2.3(c), p. 47, asks for both in the nonlinear runs.",
                  "Laps, anchorage in the joints and the crossing of bars have to be drawn and checked."])
    word.doc.save(str(target / f"{NAME}.docx"))
    return target


def check(folder, workers=4, runner=subprocess.call):
    """Run the load combination check and the elastic member check of every layout that has none with its newest bars.

    Each check is a process of its own, so a layout keeps its memory to itself.
    [REF docs/source/components/nbc105/common_design_report.py.md]
    """
    from components.linear_time_history import member_check
    from components.nbc105 import combination_checks
    from components.ui.studio_damped_nltha import layout_cases

    tasks = []
    for name, root, digest in layout_cases(folder):
        bars = design.latest_design(root, digest).parent.name
        for module in (combination_checks, member_check):
            found = module.latest(root, digest)
            if not found or found["design"] != bars:
                tasks.append([sys.executable, "-u", "-m", module.__name__, str(root)])
    with ThreadPoolExecutor(workers) as pool:
        codes = list(pool.map(runner, tasks))
    return not any(codes)


def _basis(layouts):
    plated = any(row.get("plate_mm") for one in layouts.values() for row in one.design["walls"])
    return [row for row in BASIS if plated or not row[0].startswith("Steel plates")]


def plates_of_walls(layouts):
    """The steel plates of the walls in words, or "" without plates. [REF ANSI/AISC 341-22 §H6.5b, Eq. H6-1, printed p. 9.1-126]"""
    walls = next(iter(layouts.values())).design["walls"]
    sizes = sorted({row.get("plate_mm") or 0. for row in walls})
    if not any(sizes):
        return ""
    levels = lambda name: [float(v) for v in name.split("_")[1].lstrip("Z").split("-")]
    tonnes = 1e-6 * STEEL * sum((r.get("plate_mm") or 0.) * r["length_mm"] * (levels(r["pier"])[1] - levels(r["pier"])[0]) for r in walls)
    size = " to ".join(f"{v:g}" for v in dict.fromkeys((sizes[0], sizes[-1])))
    return (f"All shear walls also hold a steel plate of {size} mm in the middle at every storey, {tonnes:,.0f} t in each layout. "
            "The plates are left out above the doors.")


def bars_of_walls(layouts):
    """The one bar setup of all shear walls in words, or "" when each pier has its own bars.

    [REF docs/source/components/nbc105/common_design_report.py.md]
    """
    zones, first = next(iter(layouts.values())).design.get("common_bars", {}).get("wall_bars") or [], 1
    parts = []
    for one in zones:
        where = f"storeys {first} to {one['storeys']}" if one["storeys"] else f"storey {first} and above"
        (web, step), (count, end), (level, gap) = one["web"], one["end_bars"], one["horizontal"]
        parts.append(f"{where}: web {web:.0f} mm at {step:.0f} mm, wall ends {count} bars of {end:.0f} mm for each 400 mm, horizontal {level:.0f} mm at {gap:.0f} mm, end hoops {one['hoop_mm']:.0f} mm")
        first = (one["storeys"] or 0) + 1
    return "All shear walls have the same bars. " + "; ".join(parts) + "." if parts else ""


def publish(folder, target=None):
    """Check what is still unchecked and write the report into the REPORTS folder. [REF docs/source/components/nbc105/common_design_report.py.md]"""
    from components.validation import report_folder

    check(folder)
    first = Path(folder) / "M0"
    made = write(read(folder), target or report_folder.comparison(first, report_folder.BARS, "Bars"))
    if target is None:
        report_folder.write_index(report_folder.reports_root(first))
    print("[OUTPUT]", made, flush=True)
    return made


def main(argv=None):
    """[REF docs/source/components/nbc105/common_design_report.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="Folder that holds M0 to M6")
    parser.add_argument("--target", type=Path, help="New folder for the report")
    args = parser.parse_args(argv)
    publish(args.folder, args.target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
