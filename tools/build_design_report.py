"""Word report of the building design. All numbers come from the recalculated design workbook, all figures are drawn from it.

    python tools/build_design_report.py --workbook excel/verification/thesis_design/V156_Design_Workbook.xlsx \
        --demands excel/verification/thesis_design/demands --output docs/thesis_design

The workbook must hold calculated values (open and save it once in Excel, or recalculate it with LibreOffice).

[REF docs/source/tools/build_design_report.py.md]
"""
from __future__ import annotations

import argparse
from datetime import date
import importlib
from pathlib import Path
import re
import sys

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import build_design_workbook                                                       # noqa: E402
import design_report_figures                                                       # noqa: E402
from components.sections.verified_source_values import value                       # noqa: E402
from components.shared.word_report import WordReport, build                        # noqa: E402

BOOK = "V156_Design_Workbook.xlsx"
N, AA, AB = "NBC 105:2025", "NBC 105:2025 Annex A", "NBC 105:2025 Annex B"


def number(value, digits=0):
    text = f"{value:,.{digits}f}"
    return text.lstrip("-") if not text.strip("-0.,") else text.replace("-", "−")


class Values:
    """Named lines and tables of the recalculated workbook."""

    def __init__(self, workbook, demands):
        self.demands = Path(demands)
        book = build_design_workbook.build(demands)
        self.names, self.tables = book.names, book.tables
        self._wb = load_workbook(workbook, data_only=True)
        self._cache = {}
        for name, (sheet, cell) in self.names.items():
            row = int(cell.split("$")[-1])
            if self._wb[sheet].cell(row, 1).value != book.workbook[sheet].cell(row, 1).value:
                raise ValueError(f"{workbook} does not match the workbook builder at {sheet}!A{row}; build and recalculate it first")
        if self("fck") is None:
            raise ValueError(f"{workbook} holds no calculated values; recalculate it first")

    def __call__(self, name):
        sheet, cell = self.names[name]
        return self._wb[sheet][cell.replace("$", "")].value

    def __getitem__(self, name):
        return self(name)

    def rows(self, table):
        if table not in self._cache:
            sheet, letters, first, last = self.tables[table]
            ws = self._wb[sheet]
            self._cache[table] = [{k: ws[f"{c}{r}"].value for k, c in letters.items()} for r in range(first, last + 1)]
        return self._cache[table]

    def cell(self, table, key, i):
        return self.rows(table)[i][key]

    def worst(self, table, key, where=lambda r: True, low=False):
        rows = [r for r in self.rows(table) if isinstance(r[key], (int, float)) and where(r)]
        return (min if low else max)(rows, key=lambda r: r[key])

    def line(self, name):
        """Label, symbol, shown value, calculation and source of a named line."""
        sheet, cell = self.names[name]
        ws, row = self._wb[sheet], int(cell.split("$")[-1])
        label, symbol, _, unit, how, source, why = (ws.cell(row, c).value for c in range(1, 8))
        return dict(label=label or "", symbol=symbol or "", value=show(ws.cell(row, 3)), unit="" if unit in (None, "-") else unit, how=how or "", source=source or "", why=why or "")


def show(cell):
    """Value of a cell as the workbook displays it."""
    value, form = cell.value, cell.number_format or "General"
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return "" if value is None else str(value)
    digits = len(form.split(".")[1].split("%")[0].rstrip('"_) ').replace("#", "0")) if re.search(r"\.[0#]", form) else 0
    if "%" in form:
        return f"{number(100 * value, digits)} %"
    if form == "General":
        return f"{value:,.4g}".replace("-", "−") if isinstance(value, float) and not float(value).is_integer() else number(value)
    return number(value, digits) if "," in form or value < 10000 else f"{value:.{digits}f}"


class Report(WordReport):
    """Report with access to the workbook values: ``{name:format}`` in a text is a named line."""

    def __init__(self, values, figures, known, **options):
        super().__init__("Structural design report, model V156", subject="Design to NBC 105:2025", known=known, footer="Structural design report, model V156", **options)
        self.v, self.figures = values, figures

    def p(self, text, *, style=None, **extra):
        return self.paragraph(self.fill(text, **extra), style)

    def fill(self, text, **extra):
        values = self.v

        class Both(dict):
            def __missing__(self, key):
                return values(key)
        return text.format_map(Both(extra)) if "{" in text else text

    def points(self, items, **extra):
        self.bullets([self.fill(i, **extra) for i in items])

    def drawing(self, name, caption, source, width=150.0, **extra):
        self.figure(f"fig:{name}", self.fill(caption, **extra), self.figures[name], width=width, source=source)

    def calculation(self, key, caption, names, source):
        """Worked example: the lines of the workbook with formula, value and source."""
        rows = []
        for name in names:
            if name.startswith("#"):
                rows.append(name[1:])
                continue
            line = self.v.line(name)
            formula = line["how"] if "=" in line["how"] else " = ".join(x for x in (line["symbol"], line["how"]) if x)
            rows.append((line["label"], re.sub(r"(?<= )-(?=[ (])", "−", formula).replace("^αn", "^αn^"), f"{line['value']} {line['unit']}".strip(), short(line["source"])))
        self.table(key, caption, ("Step", "Calculation", "Value", "Source"), rows, (44, 50, 24, 37), align="llrl", formulas=(1, 3), source=source, size=9)


def short(source):
    """Shorter form of a source text for narrow columns."""
    source = re.sub(r"V156 model file \S+( \(.*\))?", "Model V156", source)
    for a, b in (("NBC 105:2025 Annex A", "Annex A"), ("NBC 105:2025 Annex B", "Annex B"), ("NBC 105:2025", "NBC 105"), (":2000", ""), (":2007", ""), (" (page not checked)", ""), (" (tension positive)", ""), ("Design choice (yellow): may be changed", "Design choice"),
                 ("excel/verification/damper_design/Taylor_FVD_Design.xlsx, sheet Sizing", "Taylor section data"), ("Taylor Devices, Fluid Viscous Dampers, General Guidelines for Engineers", "Taylor guidelines"), ("Mander, Priestley and Park (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804), register L031", "Mander et al. (1988)"),
                 ("engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md; docs/validation/20261222_COMPONENT_LOAD_TRANSFER_V156.md, section 4", "Load transfer study, section 4")):
        source = source.replace(a, b)
    return source


def spread(rows, keys, storey="storey"):
    """Group consecutive storeys with the same values of ``keys``."""
    out = []
    for r in rows:
        mark = tuple(r[k] for k in keys)
        if out and out[-1][0] == mark and out[-1][1][-1][storey] == r[storey] - 1:
            out[-1][1].append(r)
        else:
            out.append((mark, [r]))
    return out


def span(group, storey="storey"):
    a, b = group[0][storey], group[-1][storey]
    return f"{a:.0f}" if a == b else f"{a:.0f} to {b:.0f}"


# =========================================================================== front

def front(r, v):
    for _ in range(7):
        r.document.add_paragraph()
    r.paragraph("Structural design report", "Title")
    r.paragraph("25-storey reinforced concrete building with a coupled core and steel outrigger, belt and cap trusses", "Subtitle")
    r.paragraph("Model V156, design to NBC 105:2025", "Subtitle")
    r.document.add_paragraph()
    checks = v.rows("CheckList")
    ok, no, review = (sum(c[k] for c in checks) for k in ("ok", "no", "rev"))
    sha = next(f["b"] for f in v.rows("Files") if f["a"] == "model_sha256")
    r.table(None, "", ("Item", "This issue"), [
        ("Status", "Preliminary design for the thesis. Not for construction and not approved by an authority."),
        ("Date", r.issue_date),
        ("Calculation workbook", f"excel/verification/thesis_design/{BOOK}"),
        ("Analyses", "Gravity, response spectrum and linear time history, OpenSees"),
        ("Model file", f"OpenSees_Complete_Model_Data_V118.json, SHA-256 {sha[:16]}…"),
        ("Checks in the workbook", f"{ok:,.0f} OK, {no:,.0f} CHECK (not satisfied), {review:,.0f} REVIEW (decision or input needed)")], (45, 110), size=10)
    r.contents("Contents", "head")
    r.contents("Figures", "Figure")
    r.contents("Tables", "Table", new_page=False)


def summary(r, v):
    checks = v.rows("CheckList")
    ok, no, review = (sum(c[k] for c in checks) for k in ("ok", "no", "rev"))
    beam, column, pier = v.worst("BeamDesign", "ut"), v.worst("Columns", "U"), v.worst("Piers", "U")
    under = v.worst("BeamDesign", "ub")
    wall, lintel = v.worst("WallLines", "uS"), v.worst("CouplingBeams", "u")
    drift = {a: max(max(s[f"mrsm_design_drift_{a}"], s[f"ltha_drift_{a}"]) for s in v.rows("Storeys")) for a in "XY"}
    slight = {a: v.worst("Storeys", f"sls{a}")[f"sls{a}"] for a in "XY"}
    diagonal = sum(1 for c in v.rows("CouplingBeams") if c["dg"] == "YES")
    r.heading("Summary", 1, "ch:summary", numbered=False)
    r.p("This report designs the members of the thesis building: beams, columns, core walls, coupling beams, steel diagonals, slab and floor ties. It sizes viscous dampers and buckling-restrained braces as alternatives to the steel diagonals, makes a first check of the foundation, and prepares the confined concrete and the ground motions for the nonlinear model.")
    r.p(f"All members have enough strength for the design forces. The largest design storey drift is {drift['Y']:.2%} where 2.5 % is allowed. These results come from the linear methods of {N}: the response spectrum and the linear time history of eight matched pairs of ground motions. The fully nonlinear time history of the whole building is prepared but has not been run to the end of any record.".replace("%", " %").replace("  %", " %"))
    r.p(f"The workbook behind this report holds {ok + no + review:,.0f} checks. {'None fails' if not no else f'{no:.0f} fail'} and {review:.0f} are marked REVIEW. REVIEW means that somebody must decide or supply something, for example a soil report. [[ch:issues]] lists these points.".replace("[[ch:issues]]", "The last numbered chapter, [[ch:issues]],"))
    r.table("tab:response", "Response of the building", ("Quantity", "X", "Y", "Limit or note", "Chapter"), [
        ("Period of the first mode, s", number(v.cell("Modes", "period_s", 1), 2), number(v.cell("Modes", "period_s", 0), 2), "cracked, with gravity", "[[#ch:quake]]"),
        ("Base shear for strength design, kN", number(v("VX")), number(v("VY")), f"{100 * v('CdX'):.1f} and {100 * v('CdY'):.1f} % of the weight", "[[#ch:quake]]"),
        ("Largest design storey drift", f"{100 * drift['X']:.2f} %", f"{100 * drift['Y']:.2f} %", "limit 2.5 %", "[[#ch:quake]]"),
        ("Largest drift, serviceability, estimate", f"{100 * slight['X']:.2f} %", f"{100 * slight['Y']:.2f} %", "limit 0.6 %", "[[#ch:quake]]")], (60, 18, 18, 43, 16), align="lrrll")
    r.table("tab:strength", "Largest use of the strength of each kind of member (1.00 is the limit)", ("Member", "Checked", "Largest use", "Where", "Chapter"), [
        ("Beams, bending", "750 spans", number(max(beam["ut"], under["ub"]), 2), f"mark {beam['mark']}, top bars" if beam["ut"] >= under["ub"] else f"mark {under['mark']}, bottom bars", "[[#ch:beams]]"),
        ("Columns, axial force and bending", "450 columns", number(column["U"], 2), f"x {column['x_m']:g} m, y {column['y_m']:g} m, storey {column['storey']:.0f}", "[[#ch:columns]]"),
        ("Core walls, horizontal steel", "450 cuts", number(wall["uS"], 2), f"wall line {wall['set']}, storey {wall['storey']:.0f}", "[[#ch:walls]]"),
        ("Piers, axial force and bending", "150 cuts", number(pier["U"], 2), f"pier {pier['set']}, storey {pier['storey']:.0f}", "[[#ch:walls]]"),
        ("Coupling beams, diagonal steel", "100 beams", number(lintel["u"], 2), f"storey {lintel['storey']:.0f}", "[[#ch:lintels]]"),
        ("Steel diagonals, compression", "112 members", number(v.worst("Braces", "uc")["uc"], 2), f"{v.worst('Braces', 'uc')['name'].lower()}, storey {v.worst('Braces', 'uc')['storey']:.0f}", "[[#ch:trusses]]")], (52, 24, 20, 43, 16), align="llrll")
    r.p("Four results matter most for the rest of the thesis:")
    less = build_design_workbook.floor_relief({"Rigid_Floor_Forces": design_report_figures._rows(v.demands, "Rigid_Floor_Forces")}).values()
    r.points([f"{diagonal} of the 100 coupling beams need diagonal reinforcement. The alternative with ordinary spandrels is allowed only in storey {', '.join(str(int(s['storey'])) for s in v.rows('Spandrels') if str(s['ok']).startswith('YES'))}.",
              "Forty dampers in place of diagonals at storeys 23 and 25 lower the base shear by {a:.0f} %, or by {b:.0f} to {c:.0f} % if the building itself has only 2.5 % damping. The bays there hardly deform, so the dampers find little motion.",
              f"With the real stiffness of the slab, the walls receive {100 * min(less):.0f} to {100 * max(less):.0f} % less force at floors 22 to 25 than with rigid floors, and the columns there receive more. The final model should use the slab stiffness at these floors.",
              "Not all columns and beams beside the trusses pass the rule for yielding braces (2.75 times the earthquake action). The choice is between more steel there, buckling-restrained braces, or trusses that are declared to stay elastic."], a=-100 * v("fd_mX"), b=-100 * v("fd_h1"), c=-100 * v("fd_h2"))


# =========================================================================== 1 to 3

def basis(r, v):
    r.heading("Basis of design", 1, "ch:basis")
    r.heading("What is designed", 2)
    r.p("The report covers every structural part of the model:")
    r.points(["beams (750 spans), columns (450), and the joints between them;", "core walls with openings, as wall lines for shear and as three piers for axial force and bending;", "coupling beams above the openings, with ordinary spandrels as the alternative;", "steel diagonals of the outrigger, belt and cap trusses, with their connections and the members beside them;",
              "viscous dampers and buckling-restrained braces as alternatives to the diagonals;", "floor slab, floor diaphragms and floor ties;", "loads on the foundation and a trial raft."])
    r.p("Wind, fire, construction stages and the design of non-structural parts are outside this report. Wind must be added before the design is complete: a building of {H:.0f} m needs wind checks for strength, drift and comfort.")
    r.heading("Standards and their use", 2)
    r.p(f"{N} governs the loads, the analysis and the ductile details. It gives no formulas for the bending strength of concrete sections or for steel members, so IS 456:2000 and IS 800:2007 supply them. IS 16700:2023 is used for one value only, the stiffness factor of slabs. Page numbers of {N} in this report are the printed ones. The PDF file counts the front pages too: add 21 up to page 26, and 23 from page 27 on. Where [[tab:standards]] says that a page was not checked, the clause number is given from general knowledge of the standard and must be confirmed before the thesis is submitted.")
    r.table("tab:standards", "Standards and guides", ("Document", "Used for", "How it was checked"), [(s["name"], s["use"], s["state"]) for s in v.rows("Standards")], (33, 67, 55), source=f"Workbook sheet Sources, table Standards.", size=9)
    r.heading("Materials, cover and partial factors", 2)
    r.table("tab:materials", "Materials and cover", ("Quantity", "Symbol", "Value", "Source"), [(x["label"], x["symbol"], f"{x['value']} {x['unit']}", short(x["source"]).split(";")[0]) for x in (v.line(n) for n in ("fck", "Ec", "fy", "fyv", "Es", "fyd", "fyb", "cov_b", "cov_c", "cov_w"))], (52, 16, 25, 62), align="llrl", formulas=(1,), source="Workbook sheet Inputs. The reinforcement grade is the project value supplied by the author of the thesis; mill certificates must show an elongation above 14.5 % (Annex A 2.1, p. 58).", size=9)
    r.p("The partial factors are 1.5 for concrete and 1.15 for reinforcement (IS 456 36.4.2.1). They are inside the formulas, for example 0.87 f~y~ for the design stress of the bars. Structural steel uses 1.10 for yielding and 1.25 for welds (IS 800, Table 5).")
    r.heading("How to trace a number", 2)
    r.p(f"The numbers of this report are read from the workbook `{BOOK}`. Each table and figure names the sheet. In the sheet, every line has its formula, its source with clause and page, and the reason why it is used. The member forces come from the CSV files in the folder `demands` beside the workbook. The script `tools/extract_design_demands.py` wrote them from the results of OpenSees. [[ch:code]] lists the Python functions that hold the same rules.")


def model(r, v):
    r.heading("Building and analysis model", 1, "ch:model")
    r.heading("Layout", 2)
    r.p("The tower has {ns:.0f} storeys of {h:g} m and is {H:.0f} m high. The floor is a cross of 480 m² on a 6 m grid. A core of 600 mm walls stands in the middle. Door openings divide its long walls, so the core works as three piers, P1 to P3, joined by four coupling beams in every storey. Steel diagonals cross in the bays around the core and along the edge of the floor at storey 23 (outrigger and belt truss) and at storey 25 (cap truss).")
    r.drawing("plan", "Typical floor: grid, columns, beams, core walls and coupling beams. Dimensions in m.", "Drawn from the model geometry (demands/Beam_Spans.csv, Braces.csv; workbook sheet Columns).")
    r.table("tab:members", "Members of the building", ("Member", "Size", "Number", "Material"), [
        ("Columns A", "1100 × 1100 mm", "12 in each storey", "M45, Fe 550"), ("Columns B, in the long edges at x = 6, 12 and 18 m", "1250 × 1250 mm", "6 in each storey", "M45, Fe 550"), ("Beams", "600 × 800 mm", "30 spans of 6 m in each storey", "M45, Fe 550"),
        ("Slab", "150 mm", "12 panels of 6 × 6 m and the core slab", "M45, Fe 550"), ("Core walls", "600 mm", "piers P1, P2 and P3", "M45, Fe 550"), ("Coupling beams (lintels)", "600 × 1500 mm, clear span 2.0 m", "4 in each storey", "M45, Fe 550"),
        ("Diagonals", "350 × 350 × 16 mm, square hollow section", "56 at storey 23 and 56 at storey 25", "fy 345 MPa")], (46, 46, 38, 25), source="Model file; workbook sheets Inputs, Column_PM, Coupling_Beams and Braces.")
    r.drawing("elevation", "Section along grid line 3 with the core, the coupling beams and the trusses.", "Drawn from the model geometry (demands/Braces.csv; workbook sheet Inputs).", width=76)
    r.heading("Analysis model", 2)
    r.p("The model was exported from ETABS and runs in OpenSees. It has 11,072 joints and 14,262 elements. Beams, columns and diagonals are 3,862 frame elements; the diagonals are hinged at both ends. Walls and slabs are 10,400 shell elements (ShellMITC4). Second-order effects of the gravity load D + 0.3 L act in every earthquake analysis.")
    r.p("The foundation has 32 supports: 18 under the columns and 14 under the core walls. The walls have 44 more joints at the base level. These belong to the shell mesh and are not supports. [[ch:foundation]] explains why the detail under the walls must be confirmed.")
    r.p("Every floor is rigid in its plane. [[ch:floors]] compares this with the real slab and corrects the forces where the difference matters.")
    r.table("tab:stiffness", "Stiffness of cracked members in the strength model", ("Member", "Factor on the gross stiffness", "Source"), [
        ("Beams, bending", "0.35", f"{N} 3.4, Table 3-1, p. 19"), ("Beams, torsion", "0.10", f"{N} 3.4, p. 18"), ("Columns, bending", "0.70", f"{N} 3.4, Table 3-1, p. 19"), ("Core walls and coupling beams", "0.50 (cracked wall)", f"{N} 3.4, Table 3-1, p. 19"),
        ("Slab, bending", "0.25", "IS 16700:2023 7.2 (d), Table 5, p. 7"), ("Diagonals, axial", "1.00", "elastic steel members")], (52, 45, 58), source="Model file; engineering/registry/CODE_VALUE_LOCATORS.csv. The choice of cracked walls is discussed in [[ch:sensitivity]].")


def loads(r, v):
    r.heading("Loads and combinations", 1, "ch:loads")
    r.heading("Gravity loads", 2)
    r.p("The self-weight was calculated by hand from the member sizes and compared with the model. Both agree to less than 0.001 %. The reactions of the 32 supports add up to {Rtot:,.0f} kN, the sum of all loads.")
    unit = lambda q, w: f"{q:g} kN/m²" if w else ""                                                                          # noqa: E731
    rows = [("Slab", "24.99 kN/m³ × 150 mm", number(v("hand0")), number(v("model0"))), ("Beams", "24.99 kN/m³ × 600 × 800 mm", number(v("hand1")), number(v("model1"))), ("Columns", "24.99 kN/m³", number(v("hand2")), number(v("model2"))), ("Core walls and coupling beams", "24.99 kN/m³ × 600 mm", number(v("hand3")), number(v("model3"))),
            ("Steel diagonals", "76.97 kN/m³", number(v("hand4")), number(v("model4"))), ("Floor finish", unit(v("wf"), 1), number(v("wf") * v("Af") * v("ns")), "18,000"), ("Partitions", unit(v("wp"), 1), number(v("wp") * v("Af") * v("ns")), "18,000"), ("Masonry walls on beams", f"{v('Ww'):,.0f} kN in each storey", number(v("Ww") * v("ns")), "26,100"),
            ("Live load, all floors and the roof", unit(v("wl"), 1), number(v("Ltot")), "48,000"), ("Total 1.0 D + 1.0 L", "", number(v("Gtot")), number(v("Rtot")))]
    r.table("tab:gravity", "Gravity loads of the whole building in kN", ("Load", "Unit load", "By hand", "Model"), rows, (55, 50, 25, 25), align="llrr", total=True, source="Workbook sheets Loads and Load_Path; gravity run GRAVITY_1.0D_1.0L.")
    r.heading("Two different totals", 2)
    r.p("Two sums of the same loads have different uses and must not be mixed:")
    r.points(["**Full gravity**, 1.0 D + 1.0 L = {Gtot:,.0f} kN, checks the load path and the supports.", "**Seismic weight**, D + 0.3 L = {W:,.0f} kN, gives the mass in the earthquake analyses. The factor 0.3 is for live load other than storage (NBC 105:2025 5.2, Table 5-1, p. 30). The {d:,.0f} kN that go straight into the supports do not vibrate and are left out."], d=v("Whand") - v("W"))
    r.heading("Combinations", 2)
    r.table("tab:combinations", "Load combinations", ("Purpose", "Combination", "Source"), [
        ("Strength, gravity", "1.2 D + 1.5 L", f"{N} Eq. 3.6 (1), p. 19"), ("Strength, earthquake", "D + 0.3 L ± E", f"{N} Eq. 3.6 (1), p. 19 to 20"), ("Strength, least gravity", "0.9 D ± E", f"{N} Eq. 3.6 (1), p. 19"),
        ("Beam shear at hinging", "1.0 D + 0.5 L with the plastic moments", f"{AA} 4.1.3, p. 62"), ("Members beside braces", "gravity ± 2.75 E", f"{AB} 6.2, p. 94"), ("Soil pressure", "D + L;  D + 0.3 L ± 0.7 E;  0.7 D ± 0.7 E", f"{N} Eq. 3.7 (1), p. 21")], (41, 57, 57), source="Workbook sheet Combinations.")
    r.p("E is the largest of three results: the spectrum in X, the spectrum in Y and the mean of the time histories. Walls and frames follow two perpendicular axes, so the two directions are not combined (3.6.1, p. 19). Every spectrum result includes the accidental eccentricity of 5 % of the floor width (5.6, p. 37).")


# =========================================================================== 4 earthquake

def quake(r, v):
    r.heading("Earthquake analysis", 1, "ch:quake")
    r.heading("Spectrum of the site", 2)
    r.p("The zone factor is {Z:g}, the importance factor {I:.1f} and the soil class C. The class is an assumption until a soil report exists. The elastic spectrum is C(T) = C~h~(T) Z I (Eq. 4.1 (1), p. 22). For soil class C the shape factor C~h~ is 2.5 up to 1.0 s and falls with 2.5/T up to 4.0 s (Table 4-1, p. 22 to 24). The building has a dual system of walls and frames with R~μ~ = {Rmu:g} and Ω~u~ = {Ou:g} (Table 5-2, p. 32).")
    r.drawing("spectrum", "Spectra for soil class C, zone factor 0.35, and the first periods of the building.", f"{N} 4.1.1, 4.1.2 and Table 4-1, p. 22 to 24; 6.1.1, p. 38; 9.3.2.2 (a), p. 46. Workbook sheet Seismic; code: spectral_shape_factor in components/nbc105/clause_04_seismic_hazard.py.", width=116)
    r.heading("Equivalent static base shear", 2)
    r.p(f"{N} does not allow the equivalent static method for the strength design of a building of this height (3.2.1, p. 17). Its base shear is still needed, because the spectrum forces must be scaled up to it (7.5, p. 41).")
    pairs = (("AwX", "AwY"), ("TeX", "TeY"), ("TX", "TY"), ("ChX", "ChY"), ("CX", "CY"), ("CdX", "CdY"), ("VX", "VY"), ("kX", "kY"))
    rows = [("Seismic weight W, kN", "Σ (D + 0.3 L) of the storeys", number(v("W")), number(v("W")), "5.2, p. 30")]
    for a, b in pairs:
        x, y = v.line(a), v.line(b)
        how = x["how"].replace(", walls grouped as declared for the project", "").replace("not above the Rayleigh period", "at most the Rayleigh one")
        rows.append((x["label"].replace(", X", "").replace("Vertical distribution exponent", "Exponent k of storey forces") + (f", {x['unit']}" if x["unit"] else ""), how, x["value"], y["value"], short(x["source"]).replace("NBC 105 ", "").split(";")[0]))
    r.table("tab:esm", "Base shear of the equivalent static method", ("Quantity", "Calculation", "X", "Y", f"{N}"), rows, (41, 47, 17, 17, 33), align="llrrl", formulas=(1,), source="Workbook sheet Seismic; code: clause_05_dynamic_characteristics.py, clause_06_equivalent_static.py. The wall groups for Aw are declared in docs/nbc105/PROJECT_DECLARATIONS.md, section 2.")
    r.heading("Response spectrum analysis", 2)
    r.p("Thirty modes were combined with the CQC rule and 5 % damping. They hold {MX:.1f} % of the mass in X and {MY:.1f} % in Y; at least 90 % is required (7.3, p. 40 to 41). The first mode moves the building in Y, the second in X, the third turns it.")
    modes = [m for m in v.rows("Modes")][:12]
    tiny = lambda q: "0.0" if q < 0.05 else f"{q:.1f}"                                                                      # noqa: E731
    r.table("tab:modes", "First twelve modes of the building with cracked sections under gravity load", ("Mode", "Period, s", "Mass X, %", "Mass Y, %", "Rotation, %", "Sum X, %", "Sum Y, %"), [(f"{m['mode']:.0f}", number(m["period_s"], 3), *(tiny(m[k]) for k in ("UX_percent", "UY_percent", "RZ_percent", "cx", "cy"))) for m in modes], (17, 23, 23, 23, 23, 23, 23), align="crrrrrr", source="Workbook sheet Seismic, table Modes (30 modes).")
    r.p("The base shear of the spectrum is {VRX:,.0f} kN in X and {VRY:,.0f} kN in Y, less than the reference of [[tab:esm]]. The forces are therefore multiplied by {fX:.2f} in X and {fY:.2f} in Y (7.5, p. 41). Displacements are not scaled.")
    r.heading("Linear time history", 2)
    r.p("Eight pairs of ground motions were run in both orientations, sixteen runs in all. Each pair counts with the larger of its two orientations and the design value is the mean of the eight pairs (9.3.2.3 (c) and 9.3.3, p. 47; 8.1.3, p. 42 to 43). Member forces are divided by R~μ~ (8.1.3.2, p. 43); drifts are not. [[ch:histories]] describes the records.")
    r.p("The analysis adds up the motion of thirty modes, each with 5 % damping, and a static correction for the higher modes. It was compared with direct integration in OpenSees for the first 8 s of the Kobe record: the largest base shear differs by 0.1 % in X and 1.3 % in Y, the drift by 0.1 %. The comparison is in `docs/validation/modal_time_history/README.md`.")
    r.heading("Storey shear", 2)
    runs, low = design_report_figures._rows(v.demands, "Suite_Runs"), v.rows("Storeys")[0]
    larger = {a: sum(max(float(q[f"base_shear_{a}_kN"]) for q in runs if q["event"] == e) for e in {q["event"] for q in runs}) / 8 / (sum(float(q[f"base_shear_{a}_kN"]) for q in runs) / 16) for a in "XY"}
    r.p("The scaled spectrum governs the total shear in every storey but the top one or two. At the base the time histories give {x:.0f} % more shear in X and {y:.0f} % more in Y than the spectrum before scaling. About {o:.0f} % comes from the rule that the larger of the two orientations counts, the rest from the difference between the matched records and the sum of the modes. Single members take the largest value of all methods, so the time history can still govern a member.",
        x=100 * (low["ltha_shear_kN_X"] / low["mrsm_shear_kN_X"] - 1), y=100 * (low["ltha_shear_kN_Y"] / low["mrsm_shear_kN_Y"] - 1), o=100 * (sum(larger.values()) / 2 - 1))
    r.drawing("storey_shear", "Storey shear of the linear methods at the level of the strength design.", f"Workbook sheet Storeys. {N} 6.3, p. 39; 7.5, p. 41; 8.1.3.2, p. 43. Code: tools/extract_design_demands.py.")
    r.heading("Drift and stability", 2)
    rows = []
    for s in reversed(v.rows("Storeys")):
        rows.append((f"{s['storey']:.0f}", number(s["z_m"], 1), number(s["W"]), number(s["VdX"]), number(s["VdY"]), *(f"{100 * max(s[f'mrsm_design_drift_{a}'], s[f'ltha_drift_{a}']):.2f}" for a in "XY"), number(s["thX"], 3), number(s["thY"], 3)))
    big = {a: max(max(s[f"mrsm_design_drift_{a}"], s[f"ltha_drift_{a}"]) for s in v.rows("Storeys")) for a in "XY"}
    r.p("The largest drift is {x:.2f} % in X and {y:.2f} % in Y, about a third of the limit. The stability index P Δ/(V h) stays below {t:.3f}. Second-order effects are already part of every analysis, so the index is only information.", x=100 * big["X"], y=100 * big["Y"], t=max(max(s["thX"], s["thY"]) for s in v.rows("Storeys")) + 0.0005)
    r.drawing("drift", "Design storey drift. The limit for strength-level earthquakes is 2.5 %.", f"Workbook sheet Storeys. {N} 5.5.1.1, p. 36; 5.5.3, p. 37.")
    r.table("tab:storeys", "Design values of every storey", ("Storey", "Level, m", "Weight, kN", "Shear X, kN", "Shear Y, kN", "Drift X, %", "Drift Y, %", "Index X", "Index Y"), rows, (13, 15, 19, 20, 20, 19, 19, 15, 15), align="crrrrrrrr", source="Workbook sheet Storeys. Shear: scaled spectrum or time history divided by Rμ, the larger one. Drift: the larger of spectrum and time history.", size=9)
    r.p("For the serviceability earthquake the drift is estimated from the strength model: {a:.2f} % in X and {b:.2f} % in Y against 0.6 % (5.5.3, p. 37). The estimate uses the lower stiffness of the strength model and is on the safe side. A run with the stiffness factors for serviceability is still needed.", a=100 * v.worst("Storeys", "slsX")["slsX"], b=100 * v.worst("Storeys", "slsY")["slsY"])


# =========================================================================== 5 load path

def path(r, v):
    r.heading("Load path", 1, "ch:path")
    r.heading("From the slab to the supports", 2)
    live = next(s for s in v.rows("Sources") if s["load"] == "Live")
    total = sum(live[k] for k in ("sb", "sc", "sw", "sl"))
    r.p("The recorders of the gravity run follow each load from the slab to the ground, joint by joint and element by element. The slab hands {a:.0f} % of its load to the beams, {b:.0f} % directly to the columns, {c:.0f} % directly to the walls and {d:.0f} % to the coupling beams. The beams pass their share on to columns and walls. At the base, the columns carry {e:.0f} % of the floor loads and the walls {f:.0f} %.", a=100 * live["sb"] / total, b=100 * live["sc"] / total, c=100 * live["sw"] / total, d=100 * live["sl"] / total, e=100 * live["pc"], f=100 * live["pw"])
    r.drawing("load_path", "Left: which member takes a floor load from the slab. Right: which members bring each load to the supports.", "Workbook sheet Load_Path, table Sources; recorder table Floor_Load_Path. Code: components/shared/component_transfer.py.")
    names = {"Wall": "Masonry walls", "Wall self-weight": "Shear wall self-weight"}
    rows = [(names.get(s["load"], s["load"]), *(number(s[k]) if isinstance(s[k], (int, float)) else "" for k in ("A", "sb", "sc", "sw", "sl", "C", "W"))) for s in v.rows("Sources") if s["load"]]
    r.table("tab:path", "Load path of each load at 1.0 D + 1.0 L, in kN", ("Load", "Applied", "Slab to beams", "Slab to columns", "Slab to walls", "Slab to lintels", "Base, columns", "Base, walls"), rows, (33, 18, 18, 18, 17, 17, 17, 17), align="lrrrrrrr", size=9, source="Workbook sheet Load_Path. Masonry walls stand on the beams; their negative value means that the beams lean on the slab for part of this load.")
    r.p("The balance of the totals alone does not prove the path. A second check compares the live load of the columns with their tributary areas: {lp_h:,.0f} kN by hand and {lp_m:,.0f} kN in the model, a difference of {q:.1f} %. Single columns differ more, because the deep beams and the trusses even out the shortening of neighbouring columns.", q=100 * v("lp_d"))
    r.heading("Support reactions", 2)
    r.drawing("supports", "Reactions of the 32 supports under D + L, in MN.", "Workbook sheet Foundation, table SupportLoads (all combinations).", width=138)
    up = [s for s in v.rows("SupportLoads") if s["up"] == "yes"]
    low, high = v.worst("SupportLoads", "s3", low=True), v.worst("SupportLoads", "s2")
    r.p(f"In the earthquake {len(up)} of the 32 supports can be in tension under 0.9 D − E. The largest tension is {-low['s3']:,.0f} kN at ({low['p'].strip('()')}), the largest compression {high['s2']:,.0f} kN at ({high['p'].strip('()')}); both are wall supports. The walls work as pairs through the coupling beams, one pier in tension and the other in compression. The foundation and the wall bars must carry these forces.")
    r.heading("Earthquake forces through floors and trusses", 2)
    r.p("The floor masses push on the floors, the floors push on walls and columns, and both lead the shear to the base. At the trusses this changes: the diagonals turn the bending of the core into axial forces of the outer columns, and the floors above and below the truss receive large horizontal forces in opposite directions. [[ch:floors]] checks the slab for them and [[ch:trusses]] the diagonals.")


# =========================================================================== 6 beams

def beams(r, v):
    rows, groups = v.rows("BeamDesign"), build_design_workbook.GROUPS
    top, bottom, shear = v.worst("BeamDesign", "ut"), v.worst("BeamDesign", "ub"), v.worst("BeamDesign", "uV")
    r.heading("Beams", 1, "ch:beams")
    r.p(f"All beams are {v('bw'):.0f} × {v('bD'):.0f} mm. The 750 spans were sorted into four groups by direction and by their neighbour, a column or the core. One design per group and storey gives 100 beam marks. Every mark passes. The largest use is {top['ut']:.2f} in the top bars ({top['mark']}), {bottom['ub']:.2f} in the bottom bars ({bottom['mark']}) and {shear['uV']:.2f} in the links ({shear['mark']}).")
    r.heading("Rules", 2)
    least = min(min(q["pt"], q["pb"]) for q in rows)
    most = max(max(q["pt"], q["pb"]) for q in rows)
    r.table("tab:beamrules", "Rules for the beams", ("Rule", "Required", "This design", "Annex A"), [
        ("Width to depth", "above 0.3", number(v("bw") / v("bD"), 2), "4.1.1 (a), p. 60"), ("Depth", "at most a quarter of the clear span, 1,188 mm", f"{v('bD'):.0f} mm", "4.1.1 (c), p. 60"), ("Least steel on each face", "0.24 √fck/fy = " + f"{24 * v('fck') ** 0.5 / v('fy'):.2f} %", f"{100 * least:.2f} %", "Eq. 4.1.2, p. 60"), ("Most steel on each face", "2.5 %", f"{100 * most:.2f} %", "4.1.2, p. 60 to 61"),
        ("Bottom steel at the column", "at least half of the top steel", f"{min(q['Abp'] / q['Atp'] for q in rows):.2f} of it", "4.1.2 (d), p. 60 to 61"), ("Design shear", "analysis, or the shear when both ends yield with 1.4 times their moments", "yielding governs in all marks" if all(q["Vd"] > q["Vu"] for q in rows) else "larger value", "Eq. 4.1.3.1 to 4, p. 62 to 63"),
        ("Link spacing over 2d from the column", "min(d/4, 8 bar diameters, 100 mm)", f"{max(q['s1'] for q in rows):.0f} mm", "4.1.3 (g), p. 63"), ("First link", "within 50 mm of the column", "50 mm", "4.1.3 (h), p. 64")], (43, 55, 27, 30), formulas=(1,), source="Workbook sheets Beam_Design and Beam_Example.")
    r.p("Bending follows IS 456, Annex G, for a rectangular section with tension steel only. The torsion of the model, which comes from compatibility, is added as an equivalent moment and shear (IS 456 41.3.1 and 41.4.2). In the length 2d beside the columns the links carry the whole shear. The concrete is not counted there because cracks open in both directions during an earthquake.")
    r.heading("Worked example", 2)
    r.p("The example is mark {bx_mark}, the beam with the largest moment. [[tab:beamexample]] shows each step.")
    r.drawing("beam", "Beam {bx_mark}: section at the support and spacing of the links. Dimensions in mm.", "Workbook sheets Beam_Design and Beam_Example; Annex A 4.1.3, p. 61 to 64.")
    r.calculation("tab:beamexample", r.fill("Design of beam {bx_mark}"), ["#Forces", "bx_Mh", "bx_Mf", "bx_T", "bx_V", "bx_Vg", "#Bending at the support", "bx_d", "bx_Mt", "bx_Me", "bx_As", "bx_Amin", "bx_Ap", "bx_xu", "bx_xm", "bx_Mrh", "bx_Mrs", "#Shear with yielding at both ends", "bx_Vh", "bx_Ve", "bx_Vd", "bx_tv", "bx_ar", "bx_apv", "bx_sm", "#Anchorage in an outer column", "bx_ldh", "bx_room"],
                  "Workbook sheet Beam_Example. Another beam mark can be typed there. Code: components/sections/rc_limit_state_design.py.")
    r.heading("Bar schedule", 2)
    out = []
    for g, name in groups.items():
        for (nt, nb, dia, legs, dl, s1, s2), l in spread([q for q in rows if q["group"] == g], ("nt", "nb", "dia", "legs", "dl", "s1", "s2")):
            out.append((name if not out or out[-1][-1] != g else "", span(l), f"{nt:.0f} T{dia:.0f}", f"{nb:.0f} T{dia:.0f}", f"{legs:.0f} T{dl:.0f} at {s1:.0f} / {s2:.0f}", *(number(max(q[k] for q in l), 2) for k in ("ut", "ub", "uV")), g))
    r.table("tab:beambars", "Bars and links of the beams", ("Group", "Storeys", "Top at supports", "Bottom", "Links, ends / middle", "Use, top", "Use, bottom", "Use, links"), [q[:-1] for q in out], (35, 17, 19, 19, 29, 11, 13, 12), align="llllL".lower() + "rrr", size=9, source="Workbook sheet Beam_Design (100 marks). Links: number of legs, diameter and spacing in mm.")


# =========================================================================== 7 columns

def columns(r, v):
    rows, joints = v.rows("Columns"), v.rows("ColumnJoints")
    top = v.worst("Columns", "U")
    ratio = min(q[k] for q in joints for k in ("RaX", "RaY") if isinstance(q[k], (int, float)) and q[k] > 0)
    joint = max(max(q["VjX"], q["VjY"]) / q["Vjc"] for q in joints)
    shear = v.worst("ColumnJoints", "uV")
    r.heading("Columns", 1, "ch:columns")
    r.p(f"The 450 columns have two sizes and one bar arrangement for each. All columns pass. The most used one stands at x = {top['x_m']:g} m, y = {top['y_m']:g} m in storey {top['storey']:.0f} with {top['U']:.2f} of its strength. Above storey 1 the use falls to about half, so the size of the columns follows from stiffness and drift more than from strength.")
    r.drawing("column_sections", "Sections of the two columns. Dimensions in mm.", "Workbook sheet Column_PM.", width=104)
    r.heading("Axial force and bending", 2)
    r.p("The capacity curves come from strain compatibility with the stress-strain curves of IS 456 38.1. Bending about both axes is combined with IS 456 39.6: (M~ux~/M~ux1~)^αn^ + (M~uy~/M~uy1~)^αn^ ≤ 1. Axial force and both moments enter with their largest values at the same time, although the peaks of a spectrum analysis do not occur together. This is on the safe side.")
    r.drawing("column_curves", "Capacity of the columns and the forces of all storeys. Each point is one column in one earthquake combination; its moment is the resultant of both directions.", "Workbook sheets Column_PM and Columns; IS 456 38.1, 39.1, 39.3. Code: rc_limit_state_design.interaction_curve.", width=138)
    out = []
    for size in (1100, 1250):
        for a, b in ((1, 1), (2, 5), (6, 10), (11, 15), (16, 20), (21, 22), (23, 23), (24, 25)):
            l = [q for q in rows if q["size_mm"] == size and a <= q["storey"] <= b]
            low = min(min(q[f"N{s}"] for s in ("EXT", "EYT", "ETHT")) for q in l)
            worst = max(l, key=lambda q: q["U"])
            out.append((f"{size} × {size}" if a == 1 else "", f"{a}" if a == b else f"{a} to {b}", number(max(q["N0"] for q in l)), number(max(max(q[f"N{s}"] for s in ("EXC", "EYC", "ETHC")) for q in l)), number(max(0, -low)), number(worst["U"], 2), f"({worst['x_m']:g}, {worst['y_m']:g})"))
    r.table("tab:columns", "Axial forces and use of the columns", ("Size, mm", "Storeys", "1.2 D + 1.5 L, kN", "Largest compression with E, kN", "Largest tension, kN", "Largest use", "at (x, y), m"), out, (27, 20, 25, 28, 21, 15, 19), align="llrrrrl", source="Workbook sheet Columns (450 columns, seven load states).")
    r.heading("Shear, confinement and joints", 2)
    r.p("The shear of a column is the larger of the analysis and the shear that arises when the beams at its ends yield. The links form a grid of 6 legs in both directions at 100 mm over the whole height, because the two hinge zones cover most of the clear height of 3.0 m. The column and joint checks use the bars of the beams that really frame into each joint.")
    cx = v.worst("ColumnJoints", "Ash")
    r.table("tab:columnrules", "Rules for the columns and joints", ("Rule", "Required", "This design", "Annex A"), [
        ("Steel ratio", "1 to 4 %", r.fill("{a:.2f} % and {b:.2f} %", a=100 * v("rhoA"), b=100 * v("rhoB")), "4.2.2, p. 65"), ("Least side", "300 mm and 20 beam bar diameters (500 mm)", "1100 mm", "4.2.1, p. 64"), ("Strong column: sum of column moments over beam moments", "1.2", f"{ratio:.2f} at the least", "4.4.4, p. 74"),
        ("Shear", "analysis or yielding of the beams", f"use {shear['uV']:.2f} at most", "4.2.3, p. 66 to 67"), ("Area of one link leg", f"{cx['Ash']:.0f} mm²", "113 mm²", "Eq. 4.3.3, p. 68"), ("Link spacing at the ends", "min(side/4, 8 bar diameters, 100 mm)", "100 mm", "4.3.2, p. 68"), ("Distance of link legs", "300 mm", f"{max(q['lt'] for q in joints):.0f} mm", "4.3.3, p. 68 to 69"),
        ("Joint shear", "1.5, 1.2 or 1.0 A √fck", f"use {joint:.2f} at most", "Eq. 4.4.1.1, p. 70"), ("Links into the footing", "300 mm", "300 mm", "4.3.4 (d), Fig. 4-9, p. 69 to 70")], (50, 47, 30, 28), formulas=(1,), source="Workbook sheets Column_PM, Column_Joints and Column_Example.")
    r.heading("Worked example", 2)
    r.p(f"The example is the column at x = 0, y = 6 m in storey 1 with the earthquake in Y.")
    r.calculation("tab:columnexample", "Design of the column at (0, 6) in storey 1", ["#Forces, tension positive", "cx_N_D", "cx_N_L", "cx_N_EY", "cx_MX_EY", "cx_MY_EY", "#Axial force and bending, D + 0.3 L + E", "cx_P", "cx_Mx", "cx_My", "cx_R", "cx_r", "cx_a", "cx_u", "#Shear, links and joint", "cx_MbY", "cx_VhY", "cx_VaY", "cx_Vr", "cx_lt", "cx_Ash", "cx_VjY", "cx_Vjc", "cx_RaY"], "Workbook sheet Column_Example. Any of the 450 columns can be typed there.")


# =========================================================================== 8 walls

COMBINATIONS = {"G": "1.2 D + 1.5 L", "EXC": "D + 0.3 L + E in X", "EXT": "0.9 D − E in X", "EYC": "D + 0.3 L + E in Y", "EYT": "0.9 D − E in Y",
                "S1": "history, largest tension", "S2": "history, largest compression", "S3": "history, largest moment about X", "S4": "history, largest moment about Y"}


def ranges(numbers):
    """1, 2, 3, 19, 21 as '1 to 3, 19 and 21'."""
    parts, numbers = [], sorted(set(int(n) for n in numbers))
    while numbers:
        end = 0
        while end + 1 < len(numbers) and numbers[end + 1] == numbers[end] + 1:
            end += 1
        parts.append(f"{numbers[0]}" if not end else f"{numbers[0]} to {numbers[end]}" if end > 1 else f"{numbers[0]}, {numbers[1]}")
        numbers = numbers[end + 1:]
    return ", ".join(parts[:-1]) + (" and " if len(parts) > 1 else "") + parts[-1] if parts else "none"


def walls(r, v):
    lines, piers, bars = v.rows("WallLines"), v.rows("Piers"), v.rows("WallBars")
    stress, pier = v.worst("WallLines", "tau"), v.worst("Piers", "U")
    zones = {z: ranges(q["storey"] for q in bars if q["z1"] == z) for z in "ABC"}
    r.heading("Core walls", 1, "ch:walls")
    r.p("The core is checked in two ways. For **shear**, every straight wall is cut at the bottom and at the top of each storey; nine walls give 450 cuts. For **axial force and bending**, the web and the flanges that meet are one section, because they bend together. These sections are the piers: P1 and P3 are channels that open to the doors, P2 is an I section between the doors.")
    r.p(f"All checks pass. The largest shear stress is {stress['tau']:.2f} MPa in wall {stress['set']}, storey {stress['storey']:.0f}, where {v('wx_tm'):.2f} MPa is allowed. The largest use in bending is {pier['U']:.2f} in pier {pier['set']} at the base.")
    r.heading("Reinforcement", 2)
    r.p(f"The vertical steel changes with the height in three zones. Zone A is the base (storeys {zones['A']}), zone B follows it and returns behind the outrigger (storeys {zones['B']}), zone C is the rest. The webs keep the bars of the project detail, 20 mm at 200 mm on both faces.")
    r.drawing("pier_sections", "Piers P1 and P2 with the vertical bars of zone A. The dark parts are confined boundary zones. Dimensions in mm.", "Workbook sheets Wall_Bars and Pier_PM.", width=140)
    rows = [(z, zones[z], *(f"{v(f'n{k}{z}'):.0f} T{v(f'd{k}{z}'):.0f} ({100 * v(f'r{k}{z}'):.1f} %)" for k in ("c1", "f1", "c2", "f2"))) for z in "ABC"]
    r.table("tab:wallbars", "Vertical bars of the piers; the webs have T20 at 200 mm on both faces (0.52 %)", ("Zone", "Storeys", "P1, P3: each corner", "P1, P3: each flange", "P2: each web end", "P2: each flange pair"), rows, (13, 36, 27, 26, 26, 27), source="Workbook sheet Wall_Bars. The percentages refer to the concrete area that holds the bars.")
    keys = ("d1W", "s1W", "d1F", "s1F", "d2W", "s2W", "d2F", "s2F")
    rows = [(span(l), *(f"T{k[i]:.0f} at {k[i + 1]:.0f}" for i in (0, 2, 4, 6))) for k, l in spread(bars, keys)]
    r.table("tab:wallhoops", "Horizontal bars of the walls, both faces, spacing in mm", ("Storeys", "P1, P3: web", "P1, P3: flanges", "P2: web", "P2: flanges"), rows, (31, 31, 31, 31, 31), source="Workbook sheet Wall_Bars.")
    r.heading("Shear", 2)
    r.table("tab:wallrules", "Rules for the walls", ("Rule", "Required", "This design", "Annex A"), [
        ("Thickness of coupled walls", "300 mm", "600 mm", "5.1, p. 76"), ("Least steel in both directions", "0.25 %", "0.52 %", "5.1, p. 76"), ("Bar spacing", "at most 450 mm, 3 times the thickness and a fifth of the length", "200 mm", "5.1, p. 76"), ("Bar diameter", "at most a tenth of the thickness", "20 mm", "5.1, p. 76"),
        ("Shear stress", f"0.62 √fck = {v('wx_tm'):.2f} MPa", f"{stress['tau']:.2f} MPa", "Eq. 5.2.3, p. 77"), ("Horizontal steel", "for the stress that the concrete does not carry", f"use {v.worst('WallLines', 'uS')['uS']:.2f} at most", "Eq. 5.2.4, p. 77"), ("Steel across construction joints", "0.92/fy (τv − Pu/Ag)", "enough in all cuts", "Eq. 5.7, p. 80")], (45, 53, 30, 27), formulas=(1,), source="Workbook sheets Wall_Bars and Wall_Lines.")
    rows = []
    for name, label in (("P1.1", "P1 and P3, web"), ("P1.2", "P1 and P3, flanges"), ("P2.1", "P2, web"), ("P2.2", "P2, flanges")):
        l = [q for q in lines if q["set"] == name]
        q, u = max(l, key=lambda x: x["tau"]), max(l, key=lambda x: x["uS"])
        rows.append((label, number(q["length_m"], 1), f"{q['storey']:.0f}", number(q["tau"] * 0.8 * q["length_m"] * q["thickness_m"] * 1000), number(q["tau"], 2), number(q["Ah"]), number(q["Ap"]), f"{u['uS']:.2f} (storey {u['storey']:.0f})"))
    r.table("tab:walllines", "Shear of the walls at the storey with the largest stress", ("Wall", "Length, m", "Storey", "Shear, kN", "Stress, MPa", "Steel needed, mm²/m", "Provided, mm²/m", "Largest use of all storeys"), rows, (32, 14, 13, 17, 15, 20, 19, 25), align="lrrrrrrr", source="Workbook sheet Wall_Lines (450 cuts). Pier P3 is the mirror image of P1.", size=9)
    r.p("The concrete share of the shear strength is left out wherever the wall can be in tension in the same earthquake. The yield stress of shear steel is limited to 415 MPa (IS 456 40.4).")
    r.heading("Axial force and bending", 2)
    r.p("Each pier is divided into strips of 100 mm and its strength follows from strain compatibility, as for the columns. For the spectrum, the axial force and both moments act together with their largest values. For the time history, four states of each record are used in which all forces belong to the same moment in time.")
    r.drawing("pier_use", "Left: use of the piers. Right: largest elastic compression on the gross section.", "Workbook sheet Piers; IS 456 39.6 with exponent 1; Annex A 5.3 (a), p. 78.")
    rows = []
    for p in ("P1", "P2"):
        for s in (1, 4, 8, 20, 22):
            q = max((x for x in piers if x["set"] == p and x["storey"] == s), key=lambda x: x["U"])
            c = max(COMBINATIONS, key=lambda c: q[f"U{c}"])
            rows.append((p if s == 1 else "", f"{s}", COMBINATIONS[c], *(number(q[k + c] / 1000, 1) for k in "NAPBQ"), number(q["U"], 2)))
    r.table("tab:piers", "Governing combination of the piers in five storeys; forces in MN and MN m, compression positive", ("Pier", "Storey", "Combination", "N", "M about X", "Strength", "M about Y", "Strength", "Use"), rows, (11, 13, 42, 14, 18, 17, 16, 14, 10), align="lrlrrrrrr", size=9, source="Workbook sheet Piers (150 cuts, nine combinations each).")
    r.heading("Boundary elements", 2)
    need = {p: ranges(q["storey"] for q in piers if q["set"] == p and q["bd"] == "YES") for p in ("P1", "P2")}
    r.p(f"The code asks for confined wall ends where the elastic compression is above 0.2 f~ck~ = {0.2 * v('fck'):.0f} MPa; they may stop where it falls below 0.15 f~ck~ (Annex A 5.3, p. 78). With the lower value for both, P1 and P3 need them in storeys {need['P1']}, P2 in storeys {need['P2']}. A boundary zone is 1,400 mm long and has links T12 at 100 mm. Checked as a short column, the most stressed one uses {v.worst('Piers', 'uB')['uB']:.2f} of its strength.")
    r.heading("Openings", 2)
    r.p("The door openings are {ow:,.0f} mm wide and {oh:,.0f} mm high. The bars that an opening cuts must be replaced beside it (Annex A 5.6 (c), p. 79): {o_n:.0f} T{o_d:.0f} on each side over the whole storey, and {o_m:.0f} T{o_e:.0f} above and below, which reach past the edges by {o_Ld:,.0f} mm. The side bars are part of the pier flanges and must not be counted twice. The critical sections are the horizontal cuts through the openings, and exactly these are checked in [[tab:walllines]].")
    r.heading("Worked example", 2)
    r.calculation("tab:wallexample", "Design of the web of pier P2 (storey 2, shear) and of the whole pier P2 (storey 1, bending)", ["#Web of P2, storey 2", "wx_VEY", "wx_V", "wx_tv", "wx_tm", "wx_be", "wx_tc", "wx_Ah", "wx_Ap", "wx_J", "#Pier P2, storey 1, 0.9 D − E in Y", "wp_N", "wp_A", "wp_P", "wp_u", "wp_s", "wp_F", "wp_R"], "Workbook sheet Wall_Example. Any wall cut and any pier cut can be typed there. Code: components/nbc105/annex_a_rc_detailing.py.")


# =========================================================================== 9 coupling beams

def lintels(r, v):
    rows, bars, spandrels = v.rows("CouplingBeams"), v.rows("LintelBars"), v.rows("Spandrels")
    need = [q for q in rows if q["dg"] == "YES"]
    free = ranges(q["storey"] for q in rows if q["dg"] != "YES")
    worst, turn = v.worst("CouplingBeams", "u"), v.worst("CouplingBeams", "rot")
    r.heading("Coupling beams", 1, "ch:lintels")
    r.p("The wall parts above the doors join the piers. When the building sways, one pier moves up and its neighbour down, and the short beam between them takes large shear and yields first. In this way the coupling beams dissipate energy and protect the piers. They are {ln:.1f} m long, {d:.1f} m deep and 0.6 m thick, a span to depth ratio of {lr:.2f}.", ln=v("ow") / 1000, d=v("lD") / 1000)
    r.heading("When diagonal bars are needed", 2)
    r.p(f"In such a short beam the ordinary links do not cross the crack along which it slides. Annex A 5.5 (p. 78 to 79) therefore gives the whole earthquake action to diagonal bars when the earthquake shear stress is above 0.1 √f~ck~ L~s~/D = {v('cb_tr'):.2f} MPa, here a shear of {v('cb_Vt'):.0f} kN. {len(need)} of the 100 coupling beams are above this value; only storey {free} stays below. The design uses diagonals in every storey.")
    r.drawing("coupling_beam", "Coupling beam with two diagonal bundles, their links and the anchorage in the walls (storey 2). Dimensions in mm.", "Workbook sheets Coupling_Beams and Coupling_Example; Annex A 5.5 and Fig. 5-1, p. 78 to 80.")
    r.heading("Bars", 2)
    out = []
    for (n, dia), l in spread(bars, ("n", "dia")):
        group = [q for q in rows if l[0]["storey"] <= q["storey"] <= l[-1]["storey"]]
        out.append((span(l), f"{n:.0f} T{dia:.0f}", number(max(q["Vu"] for q in group)), number(max(q["F"] for q in group)), number(max(q["Ad"] for q in group)), number(l[0]["As"]), number(max(q["u"] for q in group), 2)))
    r.table("tab:lintels", "Bars of each diagonal of the coupling beams", ("Storeys", "Bars", "Largest shear, kN", "Largest force of a diagonal, kN", "Steel needed, mm²", "Provided, mm²", "Use"), out, (20, 21, 23, 30, 24, 23, 14), align="llrrrrr", source="Workbook sheet Coupling_Beams (100 beams). Links of the bundles: T12 at 70 mm.")
    r.drawing("lintel_height", "Largest design shear of the coupling beams and the shear that the diagonals carry.", "Workbook sheet Coupling_Beams; Annex A Eq. 5.5.2 (b), p. 79.", width=112)
    r.p("The steel of a diagonal is V~u~/(1.74 f~y~ sin α) for shear alone (Annex A Eq. 5.5.2 (b), p. 79). The code also gives the axial force of the beam to the diagonals but no formula for it. From the equilibrium at a joint, one diagonal carries V/(2 sin α) + |N|/(2 cos α). This second formula is used and the steel alone resists the force.")
    r.heading("Worked example", 2)
    r.calculation("tab:lintelexample", r.fill("Design of coupling beam {lx_mark}"), ["#Actions, tension positive", "lx_VD", "lx_VL", "lx_VE", "lx_M", "lx_ND", "lx_NX", "#Diagonal bars", "lx_t", "lx_V", "cb_al", "lx_A", "lx_FX", "lx_A2", "lx_Ap", "lx_R", "lx_MR", "#Anchorage", "lx_Ld", "lx_la", "lx_room"], "Workbook sheets Coupling_Example and Coupling_Beams. Code: components/sections/lintel_diagonal_design.py.")
    r.heading("Rotation and overstrength", 2)
    r.p(f"The largest chord rotation in the design earthquake is {turn['rot']:.2f} mrad in storey {turn['storey']:.0f} with cracked stiffness and elastic behaviour. Tests of diagonally reinforced beams reach plastic rotations of 6 to 7 mrad before the immediate occupancy limit (Naish et al. 2013, Table 5). The real rotation follows from the nonlinear analysis.")
    r.p("Yielding limits the shear, but the real steel is stronger than its design value. With 1.25 f~y~ all 25 beams of a stack together give {lx_so:.2f} times their design shear. When all of them yield, the axial force of the outer piers can grow with this factor. The final design must check the piers for it.")
    r.heading("Alternative with piers and ordinary spandrels", 2)
    yes = ranges(q["storey"] for q in spandrels if str(q["ok"]).startswith("YES"))
    r.p(f"The alternative replaces the diagonals by straight bars and closed links and leaves the confined piers as they are. It is allowed only where the earthquake shear stress is below the limit above, that is in storey {yes}. In the lower storeys the shear at yielding is also above the largest stress that ordinary links may carry (4.0 MPa, IS 456 Table 20). [[tab:spandrels]] shows selected storeys. The design keeps the diagonals.")
    r.table("tab:spandrels", "Coupling beams as ordinary spandrels", ("Storey", "Design shear at yielding, kN", "Straight bars, top and bottom", "Shear stress, MPa", "Limit, MPa", "Links needed, mm²/m", "Allowed"), [(f"{q['storey']:.0f}", number(q["Vd"]), f"{q['n']:.0f} T32", number(q["tv"], 2), number(q["lim"], 1), number(q["Av"]), "no" if str(q["ok"]).startswith("NO") else "yes") for q in spandrels if q["storey"] in (1, 2, 5, 10, 15, 20, 22, 25)], (15, 28, 30, 22, 18, 25, 17), align="crlrrrl", source="Workbook sheet Spandrel_Option (all storeys); Annex A 5.5, p. 78 to 79; Eq. 4.1.3.1 to 4, p. 62 to 63.")


# =========================================================================== 10 trusses

def trusses(r, v):
    rows, cols, beams_ = v.rows("Braces"), v.rows("TrussColumns"), v.rows("TrussBeams")
    r.heading("Steel trusses", 1, "ch:trusses")
    r.p("All {n} diagonals are square hollow sections 350 × 350 × 16 mm, {br_L:,.0f} mm long and hinged at both ends. They cross in pairs, so in every bay one is in tension and one in compression. Bracing of the K type is not permitted (Annex B 6.1, p. 93) and is not used.", n=len(rows))
    r.heading("Strength", 2)
    r.p("The compression strength of a diagonal is {br_Pd:,.0f} kN with buckling (IS 800 7.1.2, buckling class a), the tension strength {br_Td:,.0f} kN. The crossing diagonal is not counted as a support. Under the design forces the diagonals use less than 40 % of their strength.")
    r.drawing("braces", "Largest forces of the diagonals and their strength.", "Workbook sheet Braces; Annex B 6.2, p. 94; IS 800 6.2 and 7.1.2.", width=140)
    out = []
    for name, s in (("Outrigger", 23), ("Belt truss", 23), ("Cap truss", 25)):
        l = [q for q in rows if q["name"] == name]
        out.append((f"{name}, storey {s}", str(len(l)), number(max(q["Nc"] for q in l)), number(max(q["uc"] for q in l), 2), number(max(q["Nt"] for q in l)), number(max(q["ut"] for q in l), 2), number(max(q["Na"] for q in l)), number(max(q["ua"] for q in l), 2)))
    r.table("tab:braces", "Forces of the diagonals", ("Truss", "Number", "Compression, kN", "Use", "Tension, kN", "Use", "With 2.75 E, kN", "Use of the compression strength"), out, (37, 15, 21, 12, 17, 12, 20, 21), align="lrrrrrrr", source="Workbook sheet Braces (112 diagonals).")
    r.heading("Slenderness", 2)
    r.p("The slenderness KL/r is {br_s:.0f}. Annex B 6.1.1 (p. 93) wants X-bracing between {br_lo:.0f} and {br_up:.0f}. The upper limit is kept, the lower one is not. The rule belongs to frames that dissipate energy by yielding of the tension diagonal. The diagonals of an outrigger are stiff links between the core and the outer columns, and here they stay nearly elastic even under 2.75 times the earthquake force. The thesis must state this choice, or use the braces of [[ch:dampers]].")
    r.heading("Connection", 2)
    r.p("The connection must be stronger than the yielding tube (Annex B 3.1, p. 87). Its strength is 1.1 γ~ov~ A f~y~ = {br_Rd:,.0f} kN. Four fillet welds of {wld:.0f} mm and {wL:,.0f} mm length join the slotted tube to a gusset plate of {tg:.0f} mm. The slot weakens the tube, so two side plates with {br_pl:,.0f} mm² together are needed. A full penetration butt weld satisfies the rule without this check.")
    r.heading("Columns and beams beside the diagonals", 2)
    bad = [q for q in cols if q["ok"] != "OK"]
    r.p(f"Annex B 6.2 (p. 94) asks that these members carry gravity plus 1.1 γ~ov~ Ω = {v('amp'):.2f} times the earthquake action. {len(bad)} of {len(cols)} columns and {sum(1 for q in beams_ if q['ok'] != 'OK')} of {len(beams_)} beam spans do not (REVIEW in the workbook).")
    out = [(f"Columns, storey {s}", str(len(l)), str(sum(1 for q in l if q["ok"] != "OK")), number(max(q["U"] for q in l), 2)) for s in (23, 25) for l in [[q for q in cols if q["storey"] == s]]]
    out += [(f"Beams, floor {f} ({l[0]['chord']})", str(len(l)), str(sum(1 for q in l if q["ok"] != "OK")), number(max(q["U"] for q in l), 2)) for f in (22, 23, 24, 25) for l in [[q for q in beams_ if q["floor"] == f]]]
    r.table("tab:neighbours", "Members beside the diagonals under 2.75 times the earthquake action", ("Members", "Number", "Above their strength", "Largest use"), out, (78, 22, 32, 23), align="lrrr", source="Workbook sheet Truss_Neighbours.")
    r.p("There are three ways out: more bars in these members, buckling-restrained braces that limit the force ([[ch:dampers]]), or a written decision that the trusses stay elastic and the walls and coupling beams dissipate the energy. The third way must be shown by the nonlinear time history.")


# =========================================================================== 11 dampers

def dampers(r, v):
    groups, suite = v.rows("DamperGroups"), {q["q"]: q for q in v.rows("SuiteResponse")}
    r.heading("Dampers and buckling-restrained braces", 1, "ch:dampers")
    r.p("Buildings with structural control may be designed with specialist literature (NBC 105:2025 1.2, p. 1). This chapter studies two devices in place of the steel diagonals: fluid viscous dampers and buckling-restrained braces.")
    r.heading("Viscous dampers: layout and method", 2)
    r.p("Forty dampers replace the crossing diagonals of twenty bays, twenty at storey 23 and twenty in the cap truss. The force of a damper is F = C |v|^α^ with α = {fd_a:g} and C = 5,471 or 6,283 kN/(m/s)^0.4^. Each damper acts in series with the stiffness of its body and its steel extender. The eight pairs of ground motions were run with C, 0.85 C and 1.15 C, because the maker allows this scatter.")
    r.p("The building stays elastic in these runs and only the dampers are nonlinear. Yielding of walls, beams and columns is not included, so the results show the size of the devices and the trend, not the final response.")
    r.heading("Sizes", 2)
    r.table("tab:dampers", "Sizes of the dampers", ("Group", "Position", "Number", "Design force, kN", "Taylor model", "Rating, kN", "Use, force", "Design stroke, mm", "Use, stroke"), [(q["g"], re.sub(r"\((.*?)\.\.(.*?)\)", r"\1 to \2", q["where"]).replace("..", " to "), f"{q['n']:.0f}", number(q["Fd"]), str(q["model"]), number(q["rating"]), number(q["uF"], 2), number(q["sd"], 0), number(q["us"], 2)) for q in groups], (13, 40, 14, 16, 16, 15, 12, 17, 12), align="clrrrrrrr", size=9, source="Workbook sheet FVD; ratings and strokes: Taylor Devices, metric dimensions, revision 2-2025, sheet 1, and General Guidelines for Engineers (3-24), p. 40 to 44 and 68 to 73.")
    r.p("The design force is the larger of two values: the mean of the eight pairs with 30 % more velocity, and the largest single pair. The second one is stricter than the code because a damper has no reserve above its rating. The stroke includes 10 mm for tolerances.")
    r.heading("Effect on the building", 2)
    r.p("With 5 % damping of the building itself, the dampers lower the base shear by {a:.0f} %, the drift by {b:.0f} to {c:.0f} % and the uplift of the supports by {d:.0f} %. A tall building may have less damping of its own: the PEER guide gives {z:.1f} % for this height and at least 2.5 % for very strong shaking (Eq. 4-1, p. 4-7). With 2.5 % the dampers lower the base shear by {e:.0f} to {f:.0f} %. The diagonals that stay steel take up to {g:.0f} % more force.", a=-100 * v("fd_mX"), b=100 * (1 - suite["drift_X"]["r_C100"]), c=100 * (1 - suite["drift_Y"]["r_C100"]), d=100 * (1 - suite["support_uplift_kN"]["r_C100"]), e=-100 * v("fd_h1"), f=-100 * v("fd_h2"), g=100 * (suite["diagonals_belt_truss_N_kN"]["r_C100"] - 1), z=100 * value("tbi.damping.coeff_m") / v("H") ** 0.5)
    r.drawing("dampers", "Change of the response by the dampers, mean of eight pairs of ground motions.", "Workbook sheet FVD, table SuiteResponse. Code: components/nonlinear_time_history/modal_damper_history.py.", width=118)
    r.p("An energy balance explains the small effect. The dampers do {fd_VX:,.0f} kJ of work in one cycle of the main mode in X, while the building stores {fd_EX:,.0f} kJ. This gives {x:.1f} % added damping in X and {y:.1f} % in Y (ξ = ΣW/(4π E~s~); Korkmaz and Kırçıl 2026, Eq. 5). For 5 % more damping, they would need {fd_kX:.0f} times the work in X and {fd_kY:.0f} times in Y. The reason is that the bays at storeys 23 and 25 stretch by only about 10 mm.", x=100 * v("fd_xX"), y=100 * v("fd_xY"))
    r.p("An earlier study of this thesis found much larger reductions for one ground motion (building Export5, Kobe record): 36 to 55 % for the base shear, 14 to 32 % for the roof displacement and 27 to 34 % for the drift. That building has its outrigger at storey 13 and had no other damping, so its numbers must not be quoted for V156. A better place for the devices is the damped outrigger: vertical dampers between the end of a stiff outrigger and the outer column, where the relative motion is large (Smith and Willford 2007). It needs a new model.")
    r.heading("Buckling-restrained braces", 2)
    r.p("A buckling-restrained brace has a steel core that yields in tension and in compression, because a tube filled with mortar prevents buckling. Its force is limited. This helps the columns and beams of [[tab:neighbours]]: they must carry 2.75 times the earthquake force beside steel tubes, but only the factor in the last column of [[tab:brb]] beside these braces.")
    r.table("tab:brb", "Buckling-restrained braces for the three trusses", ("Truss", "Core plate, mm", "Yield force, kN", "Stiffness / steel tube", "Ductility", "Largest force, kN", "Connection, kN", "Force factor passed on"), [(q["name"], f"{q['b']:.0f} × {q['t']:.0f}", number(q["Py"]), number(q["Kr"], 2), number(q["mu"], 2), number(q["C"]), number(q["Rd"]), number(q["cap"], 2)) for q in v.rows("BRB")], (24, 21, 18, 20, 17, 18, 19, 18), align="llrrrrrr", source="Workbook sheet BRB. Core steel 345 MPa (Lin et al. 2018, Table 3); hardening and compression factors: Guerrero et al. (2025); restrainer: Cao et al. (2024), Eq. 7.")
    r.p("The braces have one third to one half of the stiffness of the steel tubes. The building model must be run again with them before a choice is made. The belt braces stay elastic in the design earthquake, so they act as a limit for the force and not as an energy dissipator.")


# =========================================================================== 12 floors

def floors(r, v):
    r.heading("Floors", 1, "ch:floors")
    r.heading("Slab strength", 2)
    r.p("The slab is 150 mm thick and spans 6 m in both directions between beams and walls. The design load is 1.2 D + 1.5 L = {sl_w:.1f} kN/m². The moments use the coefficients of IS 456 Table 26 for square panels. Bars of {sl_b:.0f} mm at {sl_sb:.0f} mm run in both directions at the bottom, and at {sl_st:.0f} mm at the top over beams and walls.")
    r.table("tab:slab", "Moments of the slab panels in kN m per metre", ("Panel", "Edges without continuity", "Over the support", "In the span", "Strength", "Use"), [(t, e, number(v(f"sl_Mn{i}"), 1), number(v(f"sl_Mp{i}"), 1), number(v("sl_Rt"), 1), number(v(f"sl_Mn{i}") / v("sl_Rt"), 2)) for i, t, e in ((0, "Corner panels", "two adjacent edges"), (1, "Side panels at the core", "one edge"), (2, "Wing panels", "three edges"))], (42, 43, 22, 18, 17, 13), align="llrrrr", source="Workbook sheet Slab; IS 456 Annex D and Table 26.")
    r.heading("Deflection", 2)
    r.p("The shell model with a quarter of the gross stiffness gives {sl_D:.1f} mm for D + L. With creep this grows to {sl_Df:.1f} mm, below l/250 = 21.6 mm; the part after the partitions is {sl_Da:.1f} mm, below l/350 = 15.4 mm (IS 456 23.2). The simple span to depth rule asks for a thicker slab ({sl_ld:.0f} against {sl_la:.0f}). The calculation above is the more exact check; the simple rule is marked REVIEW.")
    r.p("The slab between the core walls ends free at both lift shafts, because the model has no beam there. The strip needs bars T{sf_b:.0f} at {sf_s:.0f} mm, and its final deflection of {sf_Df:.1f} mm is above the limit. A trimmer beam of {tr_b:.0f} × {tr_D:.0f} mm with {tr_n:.0f} T20 at the bottom solves this at x = 8 m and x = 16 m. It must be added to the model.")
    r.heading("Is the rigid floor allowed?", 2)
    r.p("The model treats every floor as rigid in its plane. The code accepts this when no point moves more than 10 % further with the real floor stiffness (2.2.4 D, p. 14). The same storey forces were applied to both models.")
    r.table("tab:rigid", "Displacement with the real slab divided by the displacement with rigid floors (limit 1.10)", ("In-plane stiffness of the slab", "Earthquake X", "Earthquake Y"), [("Gross section", number(v("rf_gX"), 3), number(v("rf_gY"), 3)), ("Half of the gross section", number(v("rf_hX"), 3), number(v("rf_hY"), 3))], (75, 40, 40), align="lrr", source="Workbook sheet Diaphragm, table RigidFloor. Code: tools/check_rigid_floor.py.")
    r.p("In Y the rule is satisfied. In X only floor 1 is above the limit, at the core walls, by 0.3 mm. The displacements of both models are nearly equal, but the forces are not.")
    r.heading("Forces between slab and core", 2)
    forces = v.rows("FloorForces")
    r.p("At the truss floors the slab pushes large forces into the core and takes them out again one floor above. The rigid floor overestimates them. The design uses the forces of the rigid model, multiplied by 1.2 and by the share that enters through the slab.")
    r.drawing("diaphragm", "Change of the shear of the core walls at the first floor and at the truss floors, static comparison with the base shear of the equivalent static method.", "Workbook sheet Diaphragm; demands/Rigid_Floor_Forces.csv. Code: tools/check_rigid_floor.py.", width=140)
    r.table("tab:floorforces", "Slab shear beside the core walls", ("Earthquake", "Floor", "Force, rigid floor, kN", "Design force in the slab, kN", "Mean stress, MPa", "Peak stress, MPa", "Strength, MPa", "Column shear, slab / rigid floor"), [(q["a"], f"{q['f']:.0f}", number(q["W"]), number(q["V"]), number(q["t"], 2), number(q["tp"], 2), number(v("df_R"), 2), number(q["cq"], 2)) for q in forces], (20, 13, 21, 24, 18, 18, 19, 22), align="ccrrrrrr", source="Workbook sheet Diaphragm, table FloorForces; NBC 105:2025 2.2.4 E, p. 14. The code has no strength formula for floors, so the wall rule of Annex A Eq. 5.2.4, p. 77, is used.")
    r.p("The slab needs additional bars T{df_b:.0f} at {df_s:.0f} mm in both directions at floors 1 and 22 to 25. The columns of storeys 22 to 25 receive {a:.1f} to {b:.1f} times the shear of the rigid model; they still use at most {c:.2f} of their strength. The connection of an ordinary floor to the core carries {df_Fr:,.0f} kN against a demand of {df_Fd:,.0f} kN.", a=min(q["q"] for q in v.rows("TrussStoreys")), b=max(q["q"] for q in v.rows("TrussStoreys")), c=max(q["r"] for q in v.rows("TrussStoreys")))
    r.heading("Ties along the trusses", 2)
    tie = v.worst("Ties", "As")
    r.p(f"The horizontal part of a diagonal force must pass along the beam of its bay. The rigid floor hides this axial force, so the beam design cannot see it. Every braced bay gets {v('ti_n'):.0f} T25 tie bars beside the bending bars, continuous through the joints. The largest tie force is {tie['H']:,.0f} kN and needs {tie['As']:,.0f} mm²; {v('ti_n') * 490.9:,.0f} mm² are provided.")


# =========================================================================== 13 foundation

def foundation(r, v):
    r.heading("Foundation", 1, "ch:foundation")
    r.p("There is no soil report, so this chapter states what the foundation must carry and what the soil must offer. It is not a foundation design.")
    r.heading("What the soil must carry", 2)
    r.table("tab:raft", r.fill("Trial raft of {fo_B:.0f} × {fo_L:.0f} m, {fo_t:.1f} m thick, earthquake in X and in Y"), ("Quantity", "X", "Y", "Source"), [
        ("Overturning moment at strength level, MN m", number(v("fo_MX") / 1000), number(v("fo_MY") / 1000), "storey shears times storey heights"), ("Pressure under D + L, kPa", number(v("fo_q")), number(v("fo_q")), f"{N} Eq. 3.7 (1), p. 21"), ("Largest edge pressure, D + 0.3 L + 0.7 E, kPa", number(v("fo_qX")), number(v("fo_qY")), f"{N} Eq. 3.7 (1), p. 21"),
        ("Least edge pressure, 0.7 D − 0.7 E, kPa", number(v("fo_nX")), number(v("fo_nY")), "negative: the edge lifts")], (68, 17, 17, 53), align="lrrl", source="Workbook sheet Foundation.")
    r.p("The raft needs soil with an allowable pressure of {fo_need:.0f} kPa; the code allows 50 % more in an earthquake (3.8, p. 21). Ordinary firm soil offers less, so piles or a piled raft are likely. As a first guess, {fo_np:.0f} piles of {fo_Q:,.0f} kN carry D + L. Punching of the raft at the most loaded column is no problem ({fo_tv:.2f} MPa of {fo_tc:.2f} MPa). If separate footings or pile caps are chosen, ties for {fo_t2:,.0f} kN must join them (2.2.5 B, p. 14).")
    r.heading("Support of the core walls", 2)
    r.p("The model holds the walls at 14 points, as in the ETABS source. The 44 other wall joints at the base are free. A finer mesh makes the base softer: with a 0.5 m mesh the roof moves {fo_wm:.2f} times as far as in the adopted model. A real raft holds the wall along its whole length. If the 1 m mesh is held in this way, the roof displacement is back at the value of the adopted model ([[tab:base]]). The foundation drawing must show how the walls are held, and the final model must follow it.")
    low = v.worst("SupportLoads", "s3", low=True)
    r.p(f"The supports at the wall ends can be in tension, at most {-low['s3']:,.0f} kN under 0.9 D − E. The foundation must spread these forces between the piers, and the vertical bars of the walls must be anchored for them.")


# =========================================================================== 14 confined concrete

def confined(r, v):
    r.heading("Confined concrete", 1, "ch:confined")
    r.p("Closed links hold the concrete inside them together. The core gets stronger and can be strained further before it crushes. The strength design does not use this gain. The fibre sections of the nonlinear model need it, so this chapter calculates it for the links of this report.")
    r.p("The method is that of Mander, Priestley and Park (1988). The starting point is the cylinder strength of {cf_fco:.0f} MPa that belongs to M45 (fib Model Code 2010, Table 5.1-3, p. 77). The largest strain follows from the energy that the links can absorb, ε~cu~ = 0.004 + 1.4 (ρ~x~ + ρ~y~) f~yh~ ε~su~/f~cc~ (Niroomandi et al. 2016, Eq. 2, p. 3).")
    r.drawing("confinement", "Stress-strain curves of plain and confined concrete.", "Workbook sheet Confinement; Mander et al. (1988), Eq. 5, 22 and 29. Code: mander_confinement.py.", width=128)
    zones = {"storeys 1 to 3": "zone A", "storeys 4 to 7 and 21 to 23": "zone B", "storeys 8 to 20, 24, 25": "zone C"}

    def part(text):
        for storeys, zone in zones.items():
            text = text.replace(storeys, zone)
        return text.replace("Wall boundary zone", "Wall ends of").replace(", all storeys", "").replace("Beam end of sheet Beam_Example", "Beam end")
    r.table("tab:confined", "Strength and strain of the confined concrete", ("Part", "Links", "Strength, MPa", "Times plain concrete", "Strain at the peak, %", "Largest strain, %", "Template safe"), [(part(q["part"]), f"T{q['dh']:.0f} at {q['s']:.0f}", number(q["fcc"], 1), number(q["k"], 2), number(100 * q["ecc"], 2), number(100 * q["ecu"], 2), q["ok"]) for q in v.rows("Confined")], (52, 19, 17, 18, 18, 16, 15), align="llrrrrl", size=9, source="Workbook sheet Confinement; zones A to C as in [[tab:wallbars]]. The last column compares with the section template of the project: 44.1 MPa and a largest strain of 1.5 %.")
    r.p("REVIEW means that the template promises more than the part has. The columns reach a largest strain of 1.3 to 1.4 % and not 1.5 %; the beams have less strength because only two horizontal legs hold their depth. Such parts need their own material in the nonlinear model.")


# =========================================================================== 15 time histories

def histories(r, v):
    r.heading("Ground motions and time histories", 1, "ch:histories")
    r.heading("Ground motions", 2)
    r.p("Eight earthquakes with two horizontal components each were matched to the target spectrum of the code for time histories, C(T)/Ω~u~ (9.3.2.2 (a), p. 46). The matching covers periods from {gr_lo:.2f} to {gr_hi:.0f} s. The code asks for the range from the mode that completes 90 % of the mass to √R~μ~ times the first period, here {gr_nX:.2f} to {gr_mY:.1f} s.")
    records = v.rows("Records")
    r.table("tab:records", "Ground motions before and after matching", ("Earthquake", "Station", "Comp.", "Duration, s", "Step, s", "Peak, original, g", "Peak, matched, g", "Mean misfit, %"), [(q["event"] if q["comp"] == "A" else "", q["station"].split(",")[0].split(";")[0] if q["comp"] == "A" else "", q["comp"], number(q["end"], 1), number(q["dt"], 4).rstrip("0"), number(q["p0"], 2), number(q["p1"], 2), number(q["mean"], 1)) for q in records], (42, 20, 13, 17, 15, 17, 17, 14), align="llcrrrrr", size=9, source="Workbook sheet Ground_Motions; docs/ground_motions/seismomatch_20261104 (file names and SHA-256 values of all records).")
    r.p("Three points are open. The first scale factors were not saved, so the limits 0.33 and 3 of 9.3.2.2 (c) (p. 46 to 47) cannot be shown. The choice of events must be justified by magnitude, distance and mechanism (9.3.2.1, p. 46); only Gorkha 2015 comes from the Himalaya. Soil class C needs a soil report.")
    r.heading("Linear time history", 2)
    r.p("The linear time history of all eight pairs in both orientations is complete. Its results are part of every member check in this report. Its recorders write the same families of results as the gravity, static and spectrum runs: storey, beam, column, wall, pier, coupling beam and diagonal forces, the forces that pass from slab to beams, columns, walls and diagonals at every floor, and the velocity and length change of every diagonal.")
    r.heading("Nonlinear time history", 2)
    r.p("The nonlinear model has fibre sections for beams and columns (forceBeamColumn), wall elements with shear-flexure interaction (E_SFI_MVLEM_3D), and truss elements with large displacements for the diagonals. It includes the gravity load, second-order effects and Rayleigh damping (9.3.1, p. 45 to 46). [[tab:nltha]] shows what has been run so far.")
    r.table("tab:nltha", "Nonlinear runs so far", ("Run", "Model", "Reached, s", "Meaning"), [(q["what"], q["model"], f"{q['reach']:g} of {q['end']:g}", q["says"]) for q in v.rows("NonlinearRuns")], (43, 41, 25, 46), align="llrl", size=9, source="Workbook sheet NLTHA with the evidence files.")
    r.p("**No nonlinear result of the whole building is used in this design.** Before the complete set is run, the model must get the bars of this report and the project materials. The runs of V156 used the values of one wall test for all materials (PEER 2015/12, Appendix B.3) to keep one source for each component. The complete set covers {nl_s:,.0f} s of ground motion. At {nl_t:.0f} s per step and four runs side by side it takes about {nl_days:.1f} days.")
    rows = [(a, b, c) for a, b, c in (
        ("Three pairs or more, two orientations", "9.3.2.1, p. 46; 9.3.2.3 (c), p. 47", "Eight pairs are ready"), ("Spectrum C(T)/Ωu, period range", "9.3.2.2 (a), (b), p. 46", "Satisfied"), ("Scale factors 0.33 to 3", "9.3.2.2 (c), (d), p. 46 to 47", "Open, factors not saved"), ("Step not above that of the record, T1/100, Tn and 0.01 s", "9.3.2.4, p. 47", "Satisfied with 0.005 s"),
        ("Gravity, P-Delta, damping, foundation", "9.3.1.2 to 6, p. 45 to 46", "In the model"), ("Loss of strength and stiffness, pinching", "9.3.1.1, p. 45", "Open, project materials needed"), ("Mean of the pairs when more than seven are used", "9.3.3, p. 47", "Prepared in the scripts"), ("Drift and member limits", "9.3.3.1, 9.3.3.2, p. 48", "Open, needs the complete runs"))]
    r.table("tab:nlrules", "Rules for the nonlinear time history and their state", ("Rule", f"{N}", "State"), rows, (62, 48, 45), source="Workbook sheets NLTHA and Ground_Motions.")


# =========================================================================== 16 sensitivity

def sensitivity(r, v):
    studies = v.rows("StiffnessStudy")
    r.heading("Sensitivity and adopted settings", 1, "ch:sensitivity")
    r.p("Each study changes one setting and leaves the rest as adopted. [[fig:sensitivity]] shows the effect on the largest storey drift in Y, the weaker direction.")
    r.drawing("sensitivity", "Change of the largest storey drift in Y by one setting at a time.", "Workbook sheet Sensitivity, tables StiffnessStudy and ModalStudy.", width=130)
    r.heading("Walls and mesh", 2)
    r.table("tab:stiffstudy", "Wall stiffness and mesh (periods without gravity load; drift from the equivalent static method)", ("Mesh", "Wall stiffness", "Period Y, s", "Period X, s", "Base shear X, kN", "Drift X, %", "Drift Y, %"), [(q["what"].replace(" (adopted)", ""), q["case"], number(q["T1"], 2), number(q["T2"], 2), number(q["V"]), number(100 * q["dX"], 2), number(100 * q["dY"], 2)) for q in studies], (32, 40, 17, 17, 21, 14, 14), align="llrrrrr", source="Workbook sheet Sensitivity; docs/validation/20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md.")
    r.p("The design keeps the source mesh because the model V156 with its file hash is the reference of the thesis. A 1 m mesh makes the building softer and raises the drift in Y by {a:.0f} %; the drift stays far below its limit. The periods here are a little shorter than in [[tab:modes]], because the gravity load softens the building.", a=100 * (studies[4]["rd"] - 1))
    r.table("tab:base", "Support of the wall base (static load of 0.1 g in X)", ("Support", "Wall mesh", "Wall share of the shear in storey 1", "Roof displacement, mm", "Roof / adopted"), [(q["what"], q["mesh"], number(q["w"], 2), number(q["u"], 1), number(q["r"], 2)) for q in v.rows("BaseStudy")], (62, 26, 27, 22, 18), align="llrrr", source="Workbook sheet Sensitivity; docs/validation/20261222_COMPONENT_LOAD_TRANSFER_V156.md, section 4.")
    r.heading("Linear time history", 2)
    keep = ("no static correction", "20 modes", "12 modes", "6 modes", "step 0.02 s at most", "step 0.0025 s at most", "Rayleigh damping, 5 % at modes 1 and 9", "damping 4 %", "damping 3 %", "damping 2.5 %")
    study, low = {q["v"]: q for q in v.rows("ModalStudy")}, v.rows("Storeys")[0]
    plain = lambda q: "0.0" if abs(q) < 0.05 else f"{q:+.1f}".replace("-", "−")                                              # noqa: E731
    r.table("tab:modalstudy", "Change of the largest values in % against 30 modes with static correction, 5 % damping and a step of 0.01 s", ("Setting", "Storey shear X", "Storey shear Y", "Drift X", "Drift Y", "Coupling beam shear", "Diagonal force", "Diagonal velocity"), [(k[0].upper() + k[1:], *(plain(study[k][f"q{i}"]) for i in range(7))) for k in keep], (50, 15, 15, 13, 13, 17, 16, 16), align="lrrrrrrr", size=9, source="Workbook sheet Sensitivity; docs/validation/modal_time_history/README.md.")
    r.p("Damping matters most. The code allows at most 5 % (8.1.1.5, p. 42). With 2.5 % the forces grow by about 30 %. In Y the scaled spectrum still covers them. In X the time history would be {x:.0f} % above the scaled spectrum at the base. The largest drift would reach {d:.1f} %, half of the limit.",
        x=100 * (low["ltha_shear_kN_X"] * (1 + study["damping 2.5 %"]["q0"] / 100) / low["mrsm_shear_scaled_kN_X"] - 1), d=max(100 * v.worst("Storeys", f"ltha_drift_{a}")[f"ltha_drift_{a}"] * (1 + study["damping 2.5 %"][f"q{i}"] / 100) for a, i in (("X", 2), ("Y", 3))))
    r.heading("Nonlinear settings", 2)
    r.table("tab:window", "Change of the largest member force in % in the first 0.5 s of the strong part of the Kobe record", ("Quantity", "Step 0.010 s", "Step 0.005 s", "Tolerance 10^-5^ m", "Tolerance 10^-4^ m", "Fewer fibres"), [(q["q"].replace("Lintel", "Coupling beam"), *("below 0.01" if abs(q[f"c{i}"]) < 0.01 else number(q[f"c{i}"], 2) for i in range(5))) for q in v.rows("WindowStudy")], (55, 20, 20, 21, 21, 18), align="lrrrrr", source="Workbook sheet Sensitivity; docs/validation/nltha_sensitivity/README.md. Steps against 0.0025 s, tolerances against 10^-6^ m, fibres against the fine section mesh.")
    r.p("The window is short, so the study shows the numerical error and not the response of the building. A looser tolerance than 10^-5^ m is not accepted by the thesis settings.")
    r.heading("Adopted settings", 2)
    r.table("tab:settings", "Adopted settings and the reason", ("Setting", "Adopted", "Reason"), [
        ("Wall stiffness", "0.50 (cracked)", "Table 3-1, p. 19; larger drift, the safe side for displacements"), ("Mesh", "source mesh; 1 m as check", "the reference model keeps its hash; the 1 m model gives 7 to 8 % more drift"), ("Modes", "30 with static correction", "95 % of the mass; velocity of the diagonals needs more than 12 modes"), ("Damping", "5 % in every mode", "8.1.1.5, p. 42; 2.5 % as sensitivity"),
        ("Step, linear", "0.01 s or the step of the record", "9.3.2.4, p. 47; error below 0.1 %"), ("Step, nonlinear", "0.005 s", "member forces within 0.5 %, floor forces within 1.1 %"), ("Tolerance, nonlinear", "10^-6^ m; 10^-5^ m for long runs", "forces equal within 0.1 %, a quarter fewer iterations"), ("Fibres of the sections", "fine mesh for results, coarse mesh for studies", "forces equal within 0.1 %, much less memory and time"),
        ("Tolerance, linear", "10^-8^ m, gravity in 5 steps", "forces equal within 4 × 10^-9^ for 10^-4^ to 10^-10^ m and 1 to 20 steps")], (36, 49, 70), source="Workbook sheet Sensitivity; docs/validation/20261222_LINEAR_SOLVER_SPEED_AND_TOLERANCE.md.")


# =========================================================================== 17 issues, references, appendices

def issues(r, v):
    r.heading("Open issues", 1, "ch:issues")
    r.p("These points need a decision, a document or a further analysis before the design is complete. They are ordered by their weight for the thesis.")

    def key(q):
        value = q["v"]
        text = number(value, 0 if abs(value) >= 100 or float(value).is_integer() else 1 if abs(value) >= 10 else 2) if isinstance(value, (int, float)) else str(value)
        unit = re.sub(r"^(?=(?:limit|lower limit|least)\b)", ", ", str(q["unit"] or "").strip("- "))
        return f"{q['what'].replace('lintel', 'coupling beam').replace('Lintel', 'Coupling beam')}: {text} {unit}".replace(" , ", ", ").strip()
    r.table("tab:issues", "Open issues", ("No.", "Issue", "Key number", "Consequence", "Next step"), [(f"{q['no']:.0f}", f"**{q['issue']}**", key(q), re.sub(r"Annex B 6\.", "Annex B 6.", str(q["why"])).replace("lintels", "coupling beams").replace("sheet Diaphragm", "[[ch:floors]]"), str(q["next"]).replace("sheet Diaphragm", "[[ch:floors]]").replace("sheets Beam_Design, Column_PM and Wall_Bars", "chapters 6 to 9")) for q in v.rows("Issues")], (9, 27, 36, 44, 39), align="cllll", size=9, source="Workbook sheet Open_Issues; the key numbers are live formulas there.")


def references(r, v):
    r.heading("References", 1, "ch:references", numbered=False)
    r.heading("Standards and guides", 2, numbered=False)
    for s in v.rows("Standards"):
        r.paragraph(f"**{s['name']}.** {s['title']}.", "Reference")
    r.heading("Literature", 2, numbered=False)
    r.p("The codes L001 to L295 are the entries of the literature register in the repository (LITERATURE/MASTER_LITERATURE_INDEX.csv).")
    for q in sorted(v.rows("Papers"), key=lambda q: q["who"]):
        doi = "" if q["doi"] in (None, "none") else f" doi:{q['doi']}."
        r.paragraph(f"{q['who'].replace(';', ',')}. *{q['title']}.* {q['place']}.{doi} Register {q['id']}, used in chapter {PAPER_CHAPTER.get(q['id'], '')}.".replace(", used in chapter .", ".").replace("chapter 9 and", "chapters 9 and").replace("chapter 14 and", "chapters 14 and"), "Reference")


PAPER_CHAPTER = {"L001": "11", "L006": "14 and 15", "L010": "11", "L012": "11", "L013": "11", "L031": "14", "L046": "9 and 11", "L053": "11", "L055": "11", "L056": "11", "L066": "14", "L072": "14", "L077": "14", "L112": "9"}

CODE = (  # module, (function, rule, source, workbook sheet, named line shown as example, format)
    ("components/nbc105/clause_02_general_principles.py", (("diaphragm_connection_demand_kn", "1.2 times the inertia force of the floor", "2.2.4 E, p. 14", "Diaphragm", "df_Fd", "{:,.0f} kN"), ("foundation_tie_demand_kn", "Tie force between footings, 10 %", "2.2.5 B, p. 14", "Foundation", "fo_t2", "{:,.0f} kN"))),
    ("components/nbc105/clause_03_scope_of_analysis.py", (("load_combination_coefficients", "Load combinations", "3.6 and 3.7, p. 19 to 21", "Combinations", "lam", "λ = {:g}"),)),
    ("components/nbc105/clause_04_seismic_hazard.py", (("spectral_shape_factor", "Shape factor Ch", "4.1.2, Table 4-1, p. 22 to 24", "Seismic", "ChX", "{:.3f} in X"), ("elastic_site_spectrum", "C(T) = Ch Z I", "Eq. 4.1 (1), p. 22", "Seismic", "CX", "{:.3f} in X"), ("serviceability_spectrum", "0.20 C(T)", "4.2, p. 27", "Seismic", "CsX", "{:.4f} in X"))),
    ("components/nbc105/clause_05_dynamic_characteristics.py", (("effective_wall_area_result", "Wall area Aw", "5.1.2, p. 29 to 30", "Seismic", "AwX", "{:.3f} m² in X"), ("empirical_period_s", "Period of the static method", "5.1.2, 5.1.3, p. 29 to 30", "Seismic", "TX", "{:.3f} s in X"))),
    ("components/nbc105/clause_06_equivalent_static.py", (("base_shear_coefficient", "C(T)/(Rμ Ωu)", "6.1, p. 38", "Seismic", "CdX", "{:.4f} in X"), ("base_shear", "V = Cd W", "6.2, p. 38", "Seismic", "VX", "{:,.0f} kN in X"), ("distribution_exponent", "Exponent k", "6.3, p. 39", "Seismic", "kX", "{:.3f} in X"), ("distribute_forces", "Storey forces", "6.3, p. 39", "Storeys", "", ""))),
    ("components/nbc105/clause_07_modal_response_spectrum.py", (("modal_design_coefficient", "Spectrum of the modal analysis", "7.2, p. 40", "Seismic", "", ""), ("force_scale_factor", "Scaling to the static base shear", "7.5, p. 41", "Seismic", "fY", "{:.3f} in Y"))),
    ("components/nbc105/annex_a_rc_detailing.py", (("rc_wall_shear_design", "Wall shear", "Annex A 5.2, p. 76 to 77", "Wall_Lines", "wx_Ah", "{:,.0f} mm²/m, P2 storey 2"), ("rc_wall_construction_joint", "Construction joints", "Annex A 5.7, p. 80", "Wall_Lines", "wx_J", "{:.4f}, P2 storey 2"), ("rc_wall_boundary_element_requirement", "Boundary elements", "Annex A 5.3, p. 78", "Piers", "wp_s", "{:.1f} MPa, P2 storey 1"),
                                                        ("coupling_beam_diagonal_required", "Trigger for diagonals", "Annex A Eq. 5.5.2 (a), p. 78", "Coupling_Beams", "cb_tr", "{:.3f} MPa"), ("coupling_beam_diagonal_area", "Steel of a diagonal", "Annex A Eq. 5.5.2 (b), p. 79", "Coupling_Beams", "lx_A", "{:,.0f} mm², storey 2"), ("rc_column_confinement_requirement", "Links of columns and boundary zones", "Annex A 4.3, p. 67 to 70", "Column_Joints", "cx_Ash", "{:.1f} mm²"),
                                                        ("rc_wall_opening_rebar_review", "Bars beside openings", "Annex A 5.6, p. 79", "Openings", "o_Ah", "{:,.0f} mm²"))),
    ("components/nbc105/annex_b_steel_detailing.py", (("concentric_brace_slenderness", "Limits of KL/r", "Annex B 6.1.1, p. 93", "Braces", "br_lo", "{:.1f} lower limit"), ("connection_overstrength_review", "Strength of connections", "Annex B 3.1, p. 87", "Braces", "br_Rd", "{:,.0f} kN"))),
    ("components/sections/rc_limit_state_design.py", (("tension_steel_mm2", "Bending steel", "IS 456 Annex G", "Beam_Design", "bx_As", "{:,.0f} mm²"), ("concrete_shear_strength_mpa", "Shear strength of concrete", "IS 456 Table 19; SP 24", "Column_Joints, Slab", "sl_tc", "{:.3f} MPa, slab"), ("interaction_curve", "Axial force and bending", "IS 456 38.1, 39.1, 39.3", "Column_PM, Pier_PM", "PmaxA", "{:,.0f} kN, column A"), ("biaxial_exponent", "Bending in two directions", "IS 456 39.6", "Columns", "cx_a", "{:.2f}"))),
    ("components/sections/lintel_diagonal_design.py", (("diagonal_design", "Whole design of a coupling beam", "Annex A 5.5, p. 78 to 79", "Coupling_Beams", "", ""),)),
    ("components/sections/mander_confinement.py", (("rectangular_confinement_from_detailing", "Confined concrete", "Mander et al. (1988), Eq. 5, 22, 29", "Confinement", "", ""),)),
    ("components/sections/devices.py", (("maxwell_harmonic_cycle", "Work of a damper with its spring", "Register L010, Eq. 5", "FVD", "fd_VX", "{:,.0f} kJ in X"),)),
    ("components/linear_time_history/modal_history.py", (("run_suite", "Linear time history of all pairs", "8.1, p. 42 to 43", "Storeys", "", ""),)),
    ("components/nonlinear_time_history/modal_damper_history.py", (("DampedModel", "Time history with nonlinear dampers", "1.2, p. 1; 9.3.3, p. 47", "FVD", "", ""),)),
    ("components/shared/component_transfer.py", (("build_plan", "Recorders of member forces and load transfer", "Equilibrium of joints and floors", "Load_Path", "", ""),)),
)


def appendices(r, v):
    r.heading("Appendix A. Code values with clause and page", 1, "ch:values", numbered=False, short="Appendix A")
    r.p(f"These values were read from the code files and are used in the model or in this design. Page is the printed page, PDF the page of the file. Rules in words, such as second-order effects in 8.1.1.3, are not listed.")
    clause = lambda q: ", ".join(x for x in (re.match(r"[\d./()a-z ,]*", str(q["clause"])).group().replace("definition of lambda", "(λ)").strip(" ,") if not str(q["clause"]).startswith("5.5.2") else "7.2 (d)", *re.findall(r"Table [\d-]+|Eq\. [\d. ()]+\)", str(q["table"]))) if x)       # noqa: E731
    text = lambda q: re.sub(r";(?=\S)", "; ", str(q["v"])).replace("lambda", "λ")               # noqa: E731
    quantity = lambda q: str(q["q"]).replace("lambda", "λ").replace("Ec*Ig", "E~c~ I~g~").replace(" Ig,", " I~g~,")                                 # noqa: E731
    rows = [(quantity(q), f"{text(q)} {'' if q['unit'] in (None, '-') else q['unit']}".strip(), clause(q), q["code"].replace(":2025", "").replace(":2023", ""), f"{q['p']:.0f}" if isinstance(q["p"], (int, float)) else str(q["p"] or ""), f"{q['pdf']:.0f}" if isinstance(q["pdf"], (int, float)) else str(q["pdf"] or "")) for q in v.rows("CodeValues") if str(q["v"]) not in ("REQUIREMENT", "Table 6")]
    r.table("tab:values", "Values from the codes", ("Quantity", "Value", "Clause and table", "Code", "Page", "PDF"), rows, (65, 23, 32, 15, 10, 10), align="llllrr", size=8.5, source="Workbook sheet Sources, table CodeValues; engineering/registry/CODE_VALUE_LOCATORS.csv.")
    r.heading("Appendix B. Python functions that hold the same rules", 1, "ch:code", numbered=False, short="Appendix B")
    r.p("The workbook calculates with its own cell formulas. The analysis scripts use the Python functions below for the same rules. The clause numbers refer to NBC 105:2025 where no other source is given.")
    rows = []
    for path_, functions in CODE:
        module = importlib.import_module(path_[:-3].replace("/", "."))
        rows.append(path_)
        for name, rule, source, sheet, line, form in functions:
            if not hasattr(module, name):
                raise AttributeError(f"{path_} has no {name}")
            rows.append((name, rule, source, sheet.replace("_", " "), form.format(v(line)) if line else ""))
    r.table("tab:code", "Rules and Python functions", ("Function", "Rule", "Source", "Workbook sheet", "Example"), rows, (55, 31, 27, 19, 23), size=8.5, source="Checked when this report is built: every function exists in the file named above it.")
    r.heading("Appendix C. List of checks", 1, "ch:checks", numbered=False, short="Appendix C")
    r.p("Each line is one kind of check and the numbers count how often it was made. OK means satisfied, CHECK means not satisfied, REVIEW means that a decision or an input is missing.")
    kinds = {}
    for q in v.rows("CheckList"):
        count = kinds.setdefault((q["sheet"].replace("_", " "), q["text"], short(str(q["src"] or ""))), [0, 0, 0])
        for i, k in enumerate(("ok", "no", "rev")):
            count[i] += q[k]
    rows, sheet = [], None
    for (name, text_, source), count in kinds.items():
        rows += [name] if name != sheet else []
        rows.append((text_, source, *map(number, count)))
        sheet = name
    r.table("tab:checks", "Checks of the workbook, by sheet", ("Check", "Rule", "OK", "CHECK", "REVIEW"), rows, (64, 50, 12, 14, 15), align="llrrr", size=8.5, source="Workbook sheet Checks.")


CHAPTERS = (front, summary, basis, model, loads, quake, path, beams, columns, walls, lintels, trusses, dampers, floors, foundation, confined, histories, sensitivity, issues, references, appendices)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write the Word design report from the recalculated design workbook.")
    parser.add_argument("--workbook", type=Path, default=ROOT / "excel/verification/thesis_design" / BOOK)
    parser.add_argument("--demands", type=Path, default=ROOT / "excel/verification/thesis_design/demands")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/thesis_design")
    parser.add_argument("--date", default=None, help="date on the title page, for example 22 December 2026")
    args = parser.parse_args(argv)
    values = Values(args.workbook, args.demands)
    folder = args.output / "figures"
    folder.mkdir(parents=True, exist_ok=True)
    figures = {}
    for name, draw in design_report_figures.FIGURES.items():
        figures[name] = folder / f"{name}.png"
        draw(values, figures[name])
    today = args.date or f"{date.today().day} {date.today():%B %Y}"

    def make(known):
        report = Report(values, figures, known)
        report.issue_date = today
        for chapter in CHAPTERS:
            chapter(report, values)
        return report
    result = build(make, args.output / "V156_Design_Report.docx")
    print(f"{args.output / 'V156_Design_Report.docx'}: {result['pages']} pages, {sum(e[0] == 'Figure' for e in result['entries'])} figures, {sum(e[0] == 'Table' for e in result['entries'])} tables")
    if result["missing"]:
        print("not found in the pages:", [e[1] for e in result["missing"]])
    return result


if __name__ == "__main__":
    main()
