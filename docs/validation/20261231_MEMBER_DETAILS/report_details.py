"""Excel, Word and pictures: strengths, cover, bars, hoops, stress and strain, and hysteresis of every member, M0 to M6.

    python -B docs/validation/20261231_MEMBER_DETAILS/report_details.py <outputs folder> <report folder>

The data come from the tables of build_details.py, the recorded loops from the finished runs. No solver runs here. [REF README.md beside this file]
"""
from __future__ import annotations

import collections
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import numpy as np

from components.nbc105 import member_details as details
from components.nonlinear_time_history import member_loops
from components.nonlinear_time_history.member_histories import SavedHistories
from components.nonlinear_time_history.report_tables import Column as C, Table
from components.nonlinear_time_history.run_report import _Book, _Word
from components.ui import member_drawings as drawings
from components.ui.member_details_tab import finished, label

NAME = "Member_Details_M0-M6"
PICKS = (("Beam", "M5", 13, "START"), ("Beam", "M0", 1, "START"), ("Column", "M5", 1, "START"), ("Shear wall", "M6", 1, "START"), ("Coupling beam", "M0", 5, "START"), ("Coupling beam", "M0", 25, "START"),
         ("Steel brace", "M5", 13, "START"), ("Damper", "M6", 13, "START"))
SOURCES = (
    ("IS 456:2000", "§6.1.1, Table 2 and §38.1(c)", "The grade is the strength of a 150 mm cube after 28 days. Design stress 0.67 fck / 1.5", ""),
    ("IS 456:2000", "§26.4", "Clear cover to the outer bars, here the hoops", ""),
    ("IS 1786:2008", "Table 3", "Bars of grade Fe550, yield strength 550 MPa", ""),
    ("NBC 105:2025", "Annex A §4.1.1 to §4.1.3, pp. 60–64", "Bars and hoops of beams", ""),
    ("NBC 105:2025", "Annex A §4.3, pp. 67–70", "Hoops that confine columns, wall ends and diagonal cages", ""),
    ("NBC 105:2025", "Annex A §5.1 to §5.4, pp. 76–78", "Wall bars in two curtains, and wall ends", ""),
    ("NBC 105:2025", "Annex A §5.5, pp. 78–80, and Fig. 5-1", "Diagonal bars, main bars, side bars and stirrups of the coupling beams", ""),
    ("NBC 105:2025", "Annex A §4.2.3(d), p. 65", "Hoop legs of a column at most 300 mm apart, each at a main bar", ""),
    ("IS 456:2000", "§26.1.1", "Bars in contact as a pair. Bars over 32 mm only in columns", ""),
    ("ACI 318-25", "§25.6.1, p. 543", "Pairs of bars, and the hoop around them", ""),
    ("ACI 318-25", "§18.10.7.4(c), p. 368", "Bars around a coupling beam: 0.002 bw s in both directions, at most 305 mm apart", ""),
    ("Mander, Priestley and Park 1988, J. Struct. Eng. 114(8), 1804–1826", "Eqs. 5, 22–24 and 29", "Strength and strain of concrete inside hoops", "https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)"),
    ("Naish, Fry, Klemencic and Wallace 2013, ACI Struct. J. 110(6), Part II", "Table 5, p. 1074", "Points of the shear hinge of diagonally reinforced coupling beams", "https://doi.org/10.14359/51686161"),
    ("ANSI/AISC 342-22", "Table C3.4, pp. 38–39", "Shortening and extension limits of the braces", ""),
    ("OpenSees documentation", "Concrete01, Concrete04, ConcreteCM, Steel02, SteelMPF, Pinching4 and ViscousDamper", "The material commands behind every curve of this report", "https://opensees.github.io/OpenSeesDocumentation/"))
USE = (("Cube strength", "45 MPa", "Names the grade M45. Not used as a stress"), ("Cylinder strength, unconfined", "36 MPa", "NLTHA, cover concrete and wall web. 0.8 × cube"), ("Confined strength", "39.6 to 63.4 MPa", "NLTHA, concrete inside the hoops of beams, columns and wall ends"),
       ("Design stress", "20.1 MPa", "Gravity, ESM and MRSM. 0.67 × cube / 1.5"))


# --- rows ---

def frame_rows(family):
    """One row for each zone of a beam or for each column."""
    out, sections, saved = [], details.sections(), details.curves()
    for m in (m for m in details._all_members() if m["family"] == family):
        for zone in ("start", "middle", "end") if family == "Beam" else ("start",):
            name = m[zone]
            if not name:
                continue
            s, core, loop = sections[name], saved["sections"][name], saved["loops"][name]
            faces = details.bar_text(s)
            level, earlier = details.beam_level(m) if family == "Beam" else (0., 0.), details.bar_text(details.running_section(m, zone.upper()))
            up = details.leg_places(s, level)[1]
            out.append(dict(member=m["member"], storey=m["storey"], zone=zone.title(), x1=m["x1_m"], y1=m["y1_m"], x2=m["x2_m"], y2=m["y2_m"], length=m["length_m"], width=s["width_mm"], depth=s["depth_mm"], cover=s["cover_mm"],
                            top=faces["top"], bottom=faces["bottom"], side=faces["side"], steel=s["As_mm2"] / s["width_mm"] / s["depth_mm"], hoop=f"Ø{s['link_mm']:g} at {s['pitch_mm']:g}", legs_y=s["legs_y"], legs_z=s["legs_z"],
                            level_top=level[0], level_bottom=level[1], was_top=earlier["top"], was_bottom=earlier["bottom"], stirrup=up[-1] - up[0] + s["link_mm"], cube=details.CUBE, cylinder=saved["concrete"]["cylinder_MPa"], fcc=core["fcc"], gain=core["fcc"] / saved["concrete"]["cylinder_MPa"], ecc=core["ecc"], ecu=core["ecu"],
                            axial=loop["axial_kN"], curvature=1e3 * loop["yield_curvature"], plus=max(loop["moment"]), minus=min(loop["moment"])))
    return out


def wall_rows():
    out, saved = [], details.curves()
    for m in (m for m in details._all_members() if m["family"] == "Shear wall"):
        w, core, made = details.wall(m["member"]), saved["walls"][m["member"]], details.wall_end(m)
        out.append(dict(member=m["member"], storey=m["storey"], length=w["length_mm"], thickness=w["thickness_mm"], plate=m["plate_mm"], concrete=w["thickness_mm"] - m["plate_mm"], cover=details.WALL_COVER, vertical="Ø{:g} at {:g}".format(*w["web_bars"]),
                        horizontal="Ø{:g} at {:g}".format(*w["horizontal_bars"]), end_zone=w["end_zone_mm"], ends="{:g}Ø{:g}".format(*w["end_bars"]), hoop=f"Ø{w['end_hoops']['hoop_mm']:g} at {w['end_hoops']['spacing_mm']:g}", link=w["end_hoops"]["link_mm"], ties=f"{len(made['hoops'])} hoops, {len(made['ties'])} ties", small=len(made["small"]),
                        web=w["web_ratio"], level=w["horizontal_ratio"], end=w["end_ratio"], cube=details.CUBE, cylinder=saved["concrete"]["cylinder_MPa"], fcc=core["fcc"], ecc=core["ecc"], ecu=core["ecu"]))
    return out


def coupling_rows():
    out, cage, kinds = [], details.COUPLING_CAGE, collections.Counter(b[3] for b in details.coupling_bars())
    for m in (m for m in details._all_members() if m["family"] == "Coupling beam"):
        b, g, c = details.coupling_beam(m["member"]), details.curves()["hinges"][m["member"]]["points"], drawings.cage(m)
        out.append(dict(member=m["member"], storey=m["storey"], span=m["length_m"], bars="{:g}Ø{:g}".format(*b["diagonal_bars"]), angle=b["diagonal_angle_deg"], area=b["diagonal_provided_mm2"], hoop="Ø{:g} at {:g}".format(*b["diagonal_hoops_mm"]), into=c["reach_mm"], face=details.DIAGONAL_FACE - c["size"] / 2, main="{0}Ø{1:g} top, {0}Ø{1:g} bottom".format(kinds["main"] // 2, cage["main_mm"]),
                        side=f"{kinds['side'] // 2}Ø{cage['side_mm']:g} at each face", stirrup=f"Ø{cage['stirrup_mm']:g} at {cage['stirrup_spacing_mm']:g}, 4 legs",
                        vn=g[0][1], held=1e3 * g[1][0] / m["length_m"], after=g[2][1], last=1e3 * g[2][0] / m["length_m"], cube=details.CUBE, cylinder=details.curves()["concrete"]["cylinder_MPa"]))
    return out


def leg_rows():
    rows = []
    for m in (m for m in details._all_members() if m["family"] in ("Steel brace", "Damper")):
        text = {i: v for _, i, v in details.rows(m)}
        rows.append(dict(kind=m["family"], member=m["member"], storey=m["storey"], layouts=m["layouts"].replace(" ", ", "), x1=m["x1_m"], y1=m["y1_m"], x2=m["x2_m"], y2=m["y2_m"], length=m["length_m"], clear=details.brace_frame(m)["clear_m"], size=text.get("Round tube") or text["Force law"],
                         strength=f"{text['Tension, yield']} tension, {text['Compression, buckling']} compression" if m["family"] == "Steel brace" else text["Rated force and stroke"]))
    return rows


def strength_rows(beams, columns, walls):
    groups = collections.defaultdict(list)
    for r in beams:
        groups[f"Beams {r['width']:g} × {r['depth']:,.0f}"].append(r)
    groups["Columns 1,300 × 1,300"], groups["Wall ends, 600 thick"] = columns, walls
    out = [dict(element=k, number=len({r["member"] for r in v}), cover=v[0]["cover"], cube=45., cylinder=36., low=min(r["fcc"] for r in v), high=max(r["fcc"] for r in v), peak_low=min(r["ecc"] for r in v), peak_high=max(r["ecc"] for r in v), limit_low=min(r["ecu"] for r in v),
                limit_high=max(r["ecu"] for r in v), gravity=details.CONCRETE_FACTOR * 45) for k, v in sorted(groups.items())]
    return out + [dict(element="Coupling beams 600 × 1,500", number=100, cover=40., cube=45., cylinder=36., gravity=details.CONCRETE_FACTOR * 45, low=None, high=None, peak_low=None, peak_high=None, limit_low=None, limit_high=None)]


def law_rows():
    """Points of every stress and strain curve, typical laws first."""
    out = []
    for name, c in details.curves()["laws"].items():
        if not name.startswith("hinge"):
            out += [dict(law=name, command=c["law"][0], strain=e, stress=s) for e, s in zip(c["strain"], c["stress"])]
    return out


def recorded(outputs):
    """The member with the widest loop of each kind in every finished run, against its calculated strength."""
    out, made = [], {}
    for run in finished(outputs):
        place, layout = member_loops.folder(run["root"], run["name"], run["orientation"]), run["layout"]
        histories = SavedHistories(place)
        wanted = {}
        for family, group, channel in (("Beam", "BEAM", "KY"), ("Column", "COLUMN", "KY"), ("Coupling beam", "COUPLING BEAM", "slip_m")):
            names, channels, data = histories.group(group)
            picks = [k for k, c in enumerate(channels) if c == channel or c.startswith(channel + "_") or (family == "Column" and c.startswith("KZ_"))]
            wanted[family] = names[np.ptp(data[:, :, picks], axis=0).max(axis=1).argmax()]
        for family in details.FAMILIES:
            own = details.members(layout, family)
            if not own or family == "Shear wall":
                continue
            if family in wanted:
                own = [m for m in own if wanted[family] in (m["member"], m["source"].split()[-1] if m["source"] else "")]
            best = None
            for m in own:
                for zone in details.ZONES if family == "Beam" else ("START",):
                    if family == "Beam" and not m[zone.lower()]:
                        continue
                    found = member_loops.read(place, m, zone, label(run))
                    if found and (best is None or np.ptp(found["x"]) > np.ptp(best[2]["x"])):
                        best = m, zone, found
            m, zone, found = best
            x, y = found["scale"] * found["x"], found["y"]
            made[label(run), family] = best
            out.append(dict(run=label(run), kind=family, member=m["member"], storey=m["storey"], where=found["where"], movement=found["xlabel"].split(",")[0], x_low=x.min(), x_high=x.max(), force=found["ylabel"].split(",")[0], y_low=y.min(), y_high=y.max(),
                            calculated=float(max(np.abs(drawings.calculated(m, zone, running=True)[1])))))
    return out, made


# --- pictures ---

def pictures(target, made):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from PIL import Image

    matplotlib.rcParams["font.family"] = "Arial"
    out = []

    def keep(fig, name, title):
        FigureCanvasAgg(fig)
        fig.savefig(target / f"{name}.png", dpi=170)
        with Image.open(target / f"{name}.png") as image:                     # flat colours need no full palette
            small = image.convert("RGB").quantize(128)
        small.save(target / f"{name}.png", optimize=True)
        out.append((name, title, target / f"{name}.png"))

    for k, (family, layout, storey, zone) in enumerate(PICKS, 1):
        m = details.members(layout, family, storey)[0]
        keep(drawings.figure(m, layout, "Overview", zone), f"{k:02d}_{family.replace(' ', '_')}_S{storey}", f"{drawings.title(m, layout, zone).replace(' · ', ', ')}: size, bars, place and curves")
    from matplotlib.figure import Figure
    fig = Figure(figsize=(9.8, 10.6), layout="constrained", facecolor="white")
    chosen = {}
    for (run, family), best in made.items():
        if family not in chosen or np.ptp(best[2]["x"]) > np.ptp(chosen[family][2]["x"]):
            chosen[family] = best
    for k, (family, (m, zone, loop)) in enumerate(chosen.items(), 1):
        ax = fig.add_subplot(3, 2, k)
        drawings._hysteresis(ax, m, zone, loop)
        ax.set_title(f"{family} {m['member']}, storey {m['storey']}", fontsize=9, loc="left", color=drawings.INK, fontweight="bold")
    keep(fig, "09_Recorded_Loops", "Widest recorded loop of each member kind in the finished runs, over the calculated loop")
    return out


# --- Excel ---

class Book(_Book):
    """The tables, a first sheet with the strengths, and native charts of the curves."""

    def _dashboard(self):
        sheet, plain, wrap = self.dashboard, self.style(align="left"), self.style(text_wrap=True, align="left")
        self._title(sheet, "Strengths, cover, bars and curves of every member, M0 to M6", "Final sizes of 30 December 2026 with the continuous beam bars of 31 December 2026. Nonlinear runs from 1 January 2027 on have these bars, runs before it the earlier ones. Research output, no design approval.")
        self._header(sheet, 3, ("Concrete strength", "Value", "Where it is used"))
        for line, row in enumerate(USE, 4):
            for k, value in enumerate(row):
                sheet.write(line, k, value, wrap if k == 2 else plain)
        sheet.set_column(0, 0, 34), sheet.set_column(1, 1, 20), sheet.set_column(2, 2, 74)
        self._header(sheet, 10, ("Sheet", "Rows", "Content"))
        for line, table in enumerate(self.tables.values(), 11):
            sheet.write_url(line, 0, f"internal:'{table.name}'!A1", self.style(font_color="#1B64BE", underline=1), table.name)
            sheet.write_number(line, 1, len(table.rows), self.style(num_format="#,##0", align="left"))
            sheet.write(line, 2, table.title, wrap)
        self._curves(12 + len(self.tables))
        sheet.set_landscape(), sheet.fit_to_pages(1, 1)

    def _curves(self, line):
        rows = self.tables["Stress and strain"].rows
        place = collections.defaultdict(list)
        for k, r in enumerate(rows):
            place[r["law"]].append(k + 5)
        strong = max((v for v in details.curves()["sections"].values()), key=lambda v: v["fcc"])["law"]
        for k, (title, names) in enumerate((("Concrete, compression", (("cover", "Unconfined, 36 MPa"), (strong, "Confined, strongest column core"))), ("Steel", (("bar", "Bars Fe550"), ("plate", "Wall plate 345 MPa"), ("brace", "Brace tube 345 MPa"))))):
            chart = self.book.add_chart(dict(type="scatter", subtype="straight"))
            for (name, text), colour in zip(names, ("#6B7F89", "#1F6FB2", "#D9730D") if k == 0 else ("#7A2E12", "#D9730D", "#1F6FB2")):
                a, b = place[name][0], place[name][-1]
                chart.add_series(dict(name=text, categories=f"='Stress and strain'!$C${a}:$C${b}", values=f"='Stress and strain'!$D${a}:$D${b}", line=dict(color=colour, width=2)))
            chart.set_title(dict(name=title, overlay=False, name_font=dict(size=11)))
            chart.set_x_axis(dict(name="Strain", num_format="0.0%", min=0, major_gridlines=dict(visible=False)))
            chart.set_y_axis(dict(name="Stress (MPa)", min=0, major_gridlines=dict(visible=True, line=dict(color="#E6ECEF"))))
            chart.set_legend(dict(position="bottom")), chart.set_size(dict(width=560, height=330))
            self.dashboard.insert_chart(line, 0 if k == 0 else 2, chart, dict(x_offset=5 if k == 0 else 190, y_offset=6))

    def _settings(self):
        return None

    def _literature(self):
        sheet = self.book.add_worksheet("Sources")
        self._title(sheet, "Sources", "NBC 105:2025 is the main standard.")
        self._header(sheet, 3, ("Source", "Part", "Used for", "Link"))
        for line, (source, part, use, link) in enumerate(SOURCES, 4):
            for k, value in enumerate((source, part, use)):
                sheet.write(line, k, value, self.style(text_wrap=True, align="left"))
            if link:
                sheet.write_url(line, 3, link, self.style(font_color="#1B64BE", underline=1), link)
        for k, width in enumerate((52, 44, 60, 60)):
            sheet.set_column(k, k, width)


def tables(data):
    t, n, u, p = "@", "#,##0", "0.00", "0.00%"
    place = (C("x1", "X start (m)", "0.0"), C("y1", "Y start (m)", "0.0"), C("x2", "X end (m)", "0.0"), C("y2", "Y end (m)", "0.0"))
    strong = (C("cube", "Cube (MPa)", "0"), C("cylinder", "Cylinder, unconfined (MPa)", "0"), C("fcc", "Confined (MPa)", "0.0"))
    strain = (C("ecc", "Strain at confined strength", p), C("ecu", "Strain limit", p))
    frame = (C("steel", "Bars / section", p), C("hoop", "Hoops (mm)", t), C("legs_y", "Legs across", "0"), C("legs_z", "Legs over depth", "0"))
    curve = (C("axial", "Axial force (kN)", n), C("curvature", "Yield curvature (1/km)", u), C("plus", "Largest moment + (kN·m)", n), C("minus", "Largest moment − (kN·m)", n))
    note = "Same bars in M0 to M6. Confined strength after Mander et al. (1988) with the hoops of the row and the formula of the model."
    made = (Table("Strengths", "Concrete strength by member kind", (C("element", "Members", t), C("number", "Number", "0"), C("cover", "Clear cover (mm)", "0"), C("cube", "Cube (MPa)", "0"), C("cylinder", "Cylinder, unconfined (MPa)", "0"), C("low", "Confined, lowest (MPa)", "0.0"),
                  C("high", "Confined, highest (MPa)", "0.0"), C("peak_low", "Strain at strength, from", p), C("peak_high", "to", p), C("limit_low", "Strain limit, from", p), C("limit_high", "to", p), C("gravity", "Design stress, gravity ESM MRSM (MPa)", "0.0")), data["strengths"], note + " Unconfined concrete peaks at 0.20 % and is lost at 0.60 %."),
            Table("Beams", "Beams: every zone with its bars", (C("member", "Beam", t), C("storey", "Storey", "0"), C("zone", "Zone", t), *place, C("length", "Length (m)", u), C("width", "Width (mm)", n), C("depth", "Depth (mm)", n), C("cover", "Cover (mm)", "0"), C("top", "Top", t), C("bottom", "Bottom", t), C("side", "Sides", t), C("level_top", "Top bars below their highest place (mm)", "0"), C("level_bottom", "Bottom bars above their lowest place (mm)", "0"), C("was_top", "Top in the running models", t), C("was_bottom", "Bottom in the running models", t), C("stirrup", "Stirrup height (mm)", n),
                  *frame, *strong, *strain, *curve), data["beams"], note + " Every bar runs straight and with one size from the first to the last support of its grid line. Runs before 1 January 2027 have the earlier bars of the two last bar columns."),
            Table("Columns", "Columns", (C("member", "Column", t), C("storey", "Storey", "0"), C("x1", "X (m)", "0.0"), C("y1", "Y (m)", "0.0"), C("length", "Height (m)", u), C("width", "Width (mm)", n), C("depth", "Depth (mm)", n), C("cover", "Cover (mm)", "0"), C("top", "Bars", t), *frame, *strong, *strain, *curve), data["columns"],
                  note + " The moments belong to the largest gravity force of a column with these bars. One bar or one pair stands in every stirrup corner. Runs before 1 January 2027 have the same bars at other places."),
            Table("Walls", "Shear walls", (C("member", "Pier", t), C("storey", "Storey", "0"), C("length", "Length (mm)", n), C("thickness", "Thickness (mm)", "0"), C("plate", "Steel plate (mm)", "0"), C("concrete", "Concrete (mm)", "0"), C("cover", "Cover (mm)", "0"), C("vertical", "Vertical bars, two curtains", t),
                  C("horizontal", "Horizontal bars, two curtains", t), C("end_zone", "End length (mm)", "0"), C("ends", "Bars of each end", t), C("hoop", "Hoops of the ends (mm)", t), C("link", "Largest leg distance (mm)", "0"), C("ties", "Hoops and ties of each end", t), C("small", "Small bars Ø12 of each end", "0"), C("web", "Vertical steel", p), C("level", "Horizontal steel", p), C("end", "End steel", p), *strong, *strain), data["walls"], note),
            Table("Coupling beams", "Coupling beams, 600 × 1,500 mm", (C("member", "Beam", t), C("storey", "Storey", "0"), C("span", "Clear span (m)", u), C("bars", "Bars of each diagonal", t), C("angle", "Angle (°)", "0.0"), C("area", "Steel of a diagonal (mm²)", n), C("hoop", "Hoops (mm)", t), C("face", "Diagonal bars from the face (mm)", "0"), C("main", "Main bars", t), C("side", "Side bars", t), C("stirrup", "Stirrups of the beam (mm)", t), C("into", "Bars into the wall (mm)", n),
                  C("vn", "Shear strength (kN)", n), C("held", "Held to rotation (mrad)", "0"), C("after", "Then falls to (kN)", n), C("last", "at rotation (mrad)", "0"), *strong[:2]), data["coupling"], "Beam elements with a shear hinge at midspan. The strength counts the diagonals only. Main and side bars end 150 mm inside the wall. The roof beams have flat diagonals, because no wall stands above them."),
            Table("Braces and dampers", "Steel braces and dampers", (C("kind", "Kind", t), C("member", "Member", t), C("storey", "Storey", "0"), C("layouts", "In layouts", t), *place, C("length", "Length between axes (m)", "0.000"), C("clear", "Clear of column and beam (m)", "0.00"), C("size", "Tube or force law", t), C("strength", "Strength", t)), data["legs"], "Inverted V, hinged at both ends."),
            Table("Recorded loops", "Widest recorded loop of each member kind in the finished runs", (C("run", "Run", t), C("kind", "Kind", t), C("member", "Member", t), C("storey", "Storey", "0"), C("where", "Place", t), C("movement", "Movement", t), C("x_low", "from", u), C("x_high", "to", u), C("force", "Force", t), C("y_low", "from", n), C("y_high", "to", n),
                  C("calculated", "Largest calculated force", n)), data["recorded"], "Short intervals, one direction. The calculated value is the largest force of the loop under growing cycles with a constant axial force. It is no code limit."),
            Table("Stress and strain", "Points of every stress and strain curve", (C("law", "Material", t), C("command", "OpenSees material", t), C("strain", "Strain", "0.000%"), C("stress", "Stress (MPa)", "0.0")), data["laws"], "Concrete in compression, steel in tension. The core numbers are the ones of the file Curves.json."))
    return {x.name: x for x in made}


# --- Word ---

def word(path, data, figures):
    w = _Word(dict(tables={}), figures)
    w.text("Strengths, cover, bars and curves of the members", "Title")
    w.text("Final sizes of M0 to M6 with the continuous beam bars of 31 December 2026. Sizes, walls, plates, braces, dampers and materials are those of the nonlinear models that are running now. The beam bars are new. Those models still have the earlier ones.")
    w.heading("Which concrete strength is used")
    w.bullets(["The grade M45 is a cube strength. The nonlinear runs do not use 45 MPa. They use the cylinder strength of 36 MPa for the cover and the higher confined strength inside the hoops.",
               "Gravity, the equivalent static method and the response spectrum method use the design stress of 20.1 MPa.", "Confined concrete helps in bending and axial force. The codes do not allow more wall shear for it. There the steel plate carries the shear."])
    w.table("Concrete strengths", ("Strength", "Value", "Used for"), USE, (1.1, .8, 2.6), (0, 1, 2))
    span = lambda a, b, f: "not used" if a is None else f"{a:{f}} to {b:{f}}"
    w.table("Concrete strength inside the hoops", ("Members", "Number", "Cover (mm)", "Unconfined (MPa)", "Confined (MPa)", "Strain limit"),
            [(r["element"], str(r["number"]), f"{r['cover']:.0f}", f"{r['cylinder']:.0f}", span(r["low"], r["high"], ".1f"), span(r["limit_low"], r["limit_high"], ".2%")) for r in data["strengths"]], (2.1, .7, .8, 1.1, 1.3, 1.5))
    w.text("The bars are Fe550 with 550 MPa yield strength in the nonlinear runs. Wall plates and brace tubes have 345 MPa.")
    names = [n for n, _, _ in figures]
    for title, picks, lines in (
            ("Beams", names[:2], ["Every beam has at least 25 mm clear cover to the hoops. One bar size with one number of bars runs straight through the whole grid line, at the top and at the bottom. Only the stirrup spacing changes along the line.",
                                  "The bars along Y lie 20 to 40 mm further inside, just under those along X. In storey 12 it is the other way round. The stirrups move with the bars.",
                                  "All beams of M0 to M6 pass gravity, ESM and MRSM with these bars, with a largest use of 0.98. Nonlinear runs from 1 January 2027 on have them too. Runs before it have the earlier bars, for example 17Ø16 in storey 25. The Excel file names them for every zone.",
                                  "Storey 1 has less beam steel because the base is fixed and the walls carry most of the load there. The design drift is 0.18 % in storey 1 and 0.65 % in storey 9.", "Every top bar and every bottom bar stands at its own stirrup leg: 4 to 6 legs in beams of 650 mm and 6 to 8 in beams of 950 mm."]),
            ("Columns", names[2:3], ["All columns are 1,300 mm square with 40 mm clear cover. The curves use the gravity force of the column.",
                                          "Every stirrup corner holds one main bar or a pair in contact: 28 pairs with 56 bars, 20 pairs and 8 single bars with 48 bars, single bars in all other columns. All columns of M0 to M6 pass gravity, ESM and MRSM with these places, with a largest use of 0.74.",
                                          "The running nonlinear models have the same bars at other places. Their bending strength is 3 % lower to 5 % higher."]),
            ("Shear walls", names[3:4], ["All walls are 600 mm thick with 40 mm clear cover, two curtains and a steel plate in the middle: 55 mm in storeys 1 to 5 and 36 mm above.",
                                               "Each boundary element is 0.2 times the wall length, as NBC 105:2025 Annex A §5.3(2), p. 78, asks: 400, 800 and 1,200 mm in walls of 2, 4 and 6 m. The central part is 1,200, 2,400 and 3,600 mm.",
                                               "The plate divides every wall end. Each side has its own closed hoop Ø12 at 100 mm around the main bars, with a tie at every main bar between the corners. No leg crosses the plate. Small bars Ø12 hold the corners at the plate.",
                                               "The confined strength inside these hoops is 1 to 11 % higher than in the nonlinear models, which have one hoop over the whole thickness. The confined area is smaller. The confined end carries 4 % less to 6 % more force."]),
            ("Coupling beams", names[4:6], ["One diagonal stands near each face, just inside the bars of the pier. Around them the beam has 4Ø20 main bars at the top and at the bottom, 9Ø12 side bars at each face, and stirrups Ø12 at 150 mm with 4 legs, one outer and one inner. The strength counts the diagonals only.", "The diagonals of the roof beams are flat, because no wall stands above them to hold steep bars."]),
            ("Steel braces and dampers", names[6:8], ["Both stand as an inverted V and are hinged at their ends. Of the 4.84 m between the axes, 3.06 m are clear of column and beam. End plates and pins are a sketch."])):
        w.heading(title)
        before = len(w.doc.paragraphs)
        w.bullets(lines)
        for paragraph in w.doc.paragraphs[before:]:
            paragraph.paragraph_format.keep_with_next = True                  # the drawing belongs to these lines
        w.figure(*picks)
    w.heading("Recorded hysteresis")
    w.text("The orange loops are from the finished runs. The runs last only a few seconds and act in one direction.").paragraph_format.keep_with_next = True
    w.figure(names[8])
    w.table("Widest recorded loop in each finished run", ("Run", "Member", "Storey", "Movement", "Range", "Force range"),
            [(r["run"], f"{r['kind']} {r['member']}", str(r["storey"]), r["movement"], f"{r['x_low']:.1f} to {r['x_high']:.1f}", f"{r['y_low']:,.0f} to {r['y_high']:,.0f} {r['force'].split('(')[-1].rstrip(')')}") for r in data["recorded"]], (1.2, 1.9, .5, 1.2, .9, 1.4), (0, 1, 3))
    w.heading("What the drawings do not show")
    w.bullets(["They show the bars to scale. Hooks, laps, anchorage and end plates belong to the detailing.", "Orange dots are small bars of 12 mm that hold stirrup corners. They are not counted.", "The calculated loops hold the axial force constant. In the earthquake runs it changes.",
               "This is research output and no design approval."])
    w.heading("Sources")
    w.table("Standards, papers and documentation", ("Source", "Part", "Used for"), [(a + (f". {link}" if link else ""), b, c) for a, b, c, link in SOURCES], (2.2, 1.3, 1.8), (0, 1, 2))
    w.doc.save(str(path))


def main(outputs, target):
    target.mkdir(parents=True, exist_ok=True)
    beams, columns, walls = frame_rows("Beam"), frame_rows("Column"), wall_rows()
    loops, made = recorded(outputs)
    data = dict(beams=beams, columns=columns, walls=walls, coupling=coupling_rows(), legs=leg_rows(), strengths=strength_rows(beams, columns, walls), laws=law_rows(), recorded=loops)
    figures = pictures(target, made)
    Book(target / f"{NAME}.xlsx", dict(tables=tables(data), plan={}), figures)
    word(target / f"{NAME}.docx", data, figures)
    with (HERE / "Tables/Recorded_Loops.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, list(loops[0]))
        writer.writeheader()
        writer.writerows({k: round(float(v), 3) if isinstance(v, (float, np.floating)) else v for k, v in r.items()} for r in loops)
    print({k: len(v) for k, v in data.items()})


if __name__ == "__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:3]))
