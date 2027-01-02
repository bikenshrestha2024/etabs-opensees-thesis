"""Excel, Word and pictures: strengths, cover, bars, hoops, stress and strain, and hysteresis of every member, M0 to M6.

    python -B docs/validation/20261231_MEMBER_DETAILS/report_details.py <outputs folder> <report folder> [loops.csv]

The data come from the tables of build_details.py, the recorded loops from the finished runs. No solver runs here. [REF README.md beside this file]
"""
from __future__ import annotations

import collections
import importlib
import csv
from functools import lru_cache
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import numpy as np

from components.nbc105 import member_details as details
verify_curves = importlib.import_module("docs.validation.20261231_MEMBER_DETAILS.verify_curves")
from components.nonlinear_time_history.member_histories import SavedHistories
from components.nonlinear_time_history.report_tables import Column as C, Table
from components.nonlinear_time_history.run_report import _Book, _Word
from components.ui import member_drawings as drawings, run_queue
from components.ui.member_details_tab import finished, installed, label
from components.ui.trial_sizes import _read

NAME = "Member_Details_M0-M6"
PICKS = (("Beam", "M5", 13, "START"), ("Beam", "M0", 1, "START"), ("Column", "M5", 1, "START"), ("Shear wall", "M6", 1, "START"), ("Coupling beam", "M0", 5, "START"), ("Coupling beam", "M0", 25, "START"),
         ("Steel brace", "M5", 13, "START"), ("Damper", "M6", 13, "START"))
SOURCES = (
    ("NBC 105:2025", "§9.3.2.3 and §9.3.3, p. 47", "Swapped horizontal assignments and record statistics. Separate windows do not add independent earthquakes.", "https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=69"),
    ("PEER TBI 2017/06", "Nonlinear response evaluation", "Separate deformation demands from force checks for load transfer.", "https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf"),
    ("Mander, Priestley and Park, 1988", "Observed confined concrete response", "Hoop restraint and compression response. Test specimens differ from these cages.", "https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1827)"),
    ("Naish et al., 2013", "Coupling beams, Part I", "Cyclic tests of reinforced concrete coupling beams. The model idealizes shear slip.", "https://www.concrete.org/publications/internationalconcreteabstractsportal.aspx?id=51686160&m=details"),
    ("Kolozvari et al., PEER 2015/12", "RC wall comparisons", "Shear and flexure interaction in RC. Does not qualify an embedded steel plate.", "https://apps.peer.berkeley.edu/publications/peer_reports/reports_2015/webPEER-2015-12-kolozvari.pdf"),
    ("Uriz and Mahin, PEER 2008/08", "Cyclic brace tests and modelling", "Buckling, degradation and fracture limits. End restraint requires separate evidence.", "https://peer.berkeley.edu/sites/default/files/web_peer808_uriz_patxi_uriz_stephen_a._mahin.pdf"),
    ("ANSI/AISC 341-22", "F2.6c and H6.5 to H6.6", "Comparative guidance on brace connections and composite plate systems. System applicability remains open.", "https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf"),
    ("Konstantinidis et al., PEER 2011/103", "Viscous damper testing", "Device tests and characteristics. No model-specific supplier certificate.", "https://peer.berkeley.edu/sites/default/files/webpeer-2011-103-dimitrios_konstantinidis_james_m._kelly_and_nicos_makris.pdf"),
    ("FEMA P-1050-1", "Chapter 18", "Damper prototype and production testing as comparative guidance.", "https://www.fema.gov/sites/default/files/2020-07/fema_nehrp-seismic-provisions-new-buildings_p-1050-1_2015.pdf#page=128"),
    ("OpenSeesPy", "ViscousDamper", "Spring and nonlinear dashpot in series.", "https://openseespydoc.readthedocs.io/en/stable/src/ViscousDamper.html"),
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


@lru_cache(maxsize=2)
def _baseline(schedule):
    path = details.RUNNING if schedule == "earlier" else details.BARS
    return {(r["kind"], r["member"], r["zone"] or "START"): r["matched_id"] for r in details._rows(path / "Map.csv")}


def _run_inputs(run):
    """Bind the completion receipt and record coverage of actual frame zones against the matching schedule."""
    schedule = run_queue.bars(run["root"], run)
    if run["state"] != "DONE" or schedule not in ("latest", "earlier"):
        raise ValueError(f"{label(run)} has no verified finished bar schedule")
    folder, identity, bound = run_queue._selection(run["root"], run)
    if schedule != bound:
        raise ValueError(f"{label(run)} changed schedule during export")
    design = _read(folder / "Reinforcement_Design.json", identity["config"]["expected_reinforcement_sha256"])
    frame = {(r["kind"], r["member"], r["zone"] or "START"): r["matched_id"] for r in design["frame_map"]}
    baseline = _baseline(schedule)
    if len(frame) != len(design["frame_map"]) or frame.keys() != baseline.keys():
        raise ValueError(f"{label(run)} has missing, duplicated or unexpected frame zones")
    curves = details.curves()
    report = dict(run=label(run), schedule=schedule, zones=len(frame), _frame_ids=frame,
                  changed=sum(v != baseline[k] for k, v in frame.items()),
                  missing=sum(v not in curves["sections"] or v not in curves["loops"] for v in frame.values()))
    return folder / "NONLINEAR_RC" / run["orientation"], report


def _frame_record(run, member, zone, schedule, verified_ids=None):
    """Bind the recorded trace to its installed cage even when a section benchmark is unavailable."""
    bound, s, core = installed(run, member, zone)
    expected = details.running_section(member, zone)["id"] if schedule == "earlier" else details.section_of(member, zone)
    # The original seven T3 runs predate the comparison schedule. Only the independently
    # verified design map may establish an earlier ID that differs from the baseline.
    key = member["family"].upper(), member["member"], zone
    recorded_id = verified_ids.get(key) if verified_ids is not None else expected
    if bound != schedule or s["id"] != recorded_id or (schedule == "latest" and s["id"] != expected):
        raise ValueError(f"{label(run)} {member['family']} {member['member']} {zone} has no matching installed section")
    curves = details.curves()
    if (s["id"] in curves["loops"]) != (s["id"] in curves["sections"]):
        raise ValueError(f"Inconsistent section and benchmark inventory for {s['id']}")
    return dict(section=s["id"], **details.bar_text(s), hoop=f"Ø{s['link_mm']:g} at {s['pitch_mm']:g}",
                legs_y=s["legs_y"], legs_z=s["legs_z"], cube=core["fck_MPa"], cylinder=core["fco_MPa"], fcc=core["fcc_MPa"],
                ecc=core["eps_cc"], ecu=core["eps_cu"])


def measured(run, place, audit):
    """Use the original local recorders. Batch review must never restore or launch a job."""
    if not (place / "Member_History.f32").is_file():
        raise ValueError(f"Missing local member history for {label(run)}")
    h = SavedHistories(place)
    result = verify_curves.trace(run, place, h, audit)
    audit["cover"] = verify_curves.cover_summary(run, place, h, audit)
    return result


def recorded(outputs, coverage=None, audits=None, splits=None):
    """Retain the widest movement for each present family and signed envelopes for all traces."""
    out, made = [], {}
    seen = set()
    for run in finished(outputs):
        place, audit = _run_inputs(run)
        verified_ids = audit.pop("_frame_ids", None)
        if label(run) in seen:
            raise ValueError(f"Duplicate interval label {label(run)}")
        seen.add(label(run))
        values, selected, cuts = measured(run, place, audit)
        schedule = audit["schedule"]
        if coverage is not None:
            coverage.append(audit)
        if audits is not None:
            audits.extend(values)
        if splits is not None:
            splits.extend(cuts)
        for family, (m, zone, found) in selected.items():
            found["schedule"] = schedule
            frame = _frame_record(run, m, zone, schedule, verified_ids) if family in ("Beam", "Column") else {}
            missing = bool(frame and frame["section"] not in details.curves()["loops"])
            if frame:
                m = dict(m, installed_section=frame["section"], schedule=schedule)
            if missing:
                # The location is displayed in the workbook, Word table, CSV and recorded-loop legend.
                found = dict(found, where=found["where"] + " · Cyclic benchmark unavailable")
            x, y = found["scale"] * np.asarray(found["x"]), np.asarray(found["y"])
            made[label(run), family] = m, zone, found
            reference = None
            if not missing and family != "Shear wall" and (not frame or found.get("axis") == "Y"):
                reference = float(max(np.abs(drawings.calculated(m, zone, running=schedule == "earlier")[1])))
            out.append(dict(run=label(run), kind=family, member=m["member"], storey=m["storey"], where=found["where"],
                            movement=found["xlabel"].split(",")[0], x_low=x.min(), x_high=x.max(),
                            force=found["ylabel"].split(", tension")[0], y_low=y.min(), y_high=y.max(),
                            calculated=reference, schedule=schedule, source=found["source"], points=found["samples"],
                            axis=found.get("axis", ""), **frame))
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
        ax.set_title(f"{family} {m['member']}, storey {m['storey']} · {loop['schedule']} schedule", fontsize=9, loc="left", color=drawings.INK, fontweight="bold")
    keep(fig, "09_Recorded_Loops", "Largest movement ranges in the saved intervals. Grey cycles appear only for comparable quantities.")
    return out


# --- Excel ---

class Book(_Book):
    """The tables, a first sheet with the strengths, and native charts of the curves."""

    def _dashboard(self):
        sheet, plain, wrap = self.dashboard, self.style(align="left"), self.style(text_wrap=True, align="left")
        self._title(sheet, "Strengths, cover, bars and curves of every member, M0 to M6", "Drawings show the latest detailing. Run coverage and Recorded loops identify the verified bar set for each interval. Research only.")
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
        for k, (title, names) in enumerate((("Concrete, compression", (("cover", "Unconfined, 36 MPa"), (strong, "Confined, strongest frame core"))), ("Steel", (("bar", "Bars Fe550"), ("plate", "Wall plate 345 MPa"), ("brace", "Brace tube 345 MPa"))))):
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
    note = "Latest schedule, M0 to M6. Confined strength after Mander et al. (1988) with the indicated hoops."
    made = (Table("Strengths", "Concrete strength by member kind", (C("element", "Members", t), C("number", "Number", "0"), C("cover", "Clear cover (mm)", "0"), C("cube", "Cube (MPa)", "0"), C("cylinder", "Cylinder, unconfined (MPa)", "0"), C("low", "Confined, lowest (MPa)", "0.0"),
                  C("high", "Confined, highest (MPa)", "0.0"), C("peak_low", "Strain at strength, from", p), C("peak_high", "to", p), C("limit_low", "Strain limit, from", p), C("limit_high", "to", p), C("gravity", "Design stress, gravity ESM MRSM (MPa)", "0.0")), data["strengths"], note + " Unconfined concrete peaks at 0.20 % and is lost at 0.60 %."),
            Table("Beams", "Beams: every zone with its bars", (C("member", "Beam", t), C("storey", "Storey", "0"), C("zone", "Zone", t), *place, C("length", "Length (m)", u), C("width", "Width (mm)", n), C("depth", "Depth (mm)", n), C("cover", "Cover (mm)", "0"), C("top", "Top", t), C("bottom", "Bottom", t), C("side", "Sides", t), C("level_top", "Top bars below their highest place (mm)", "0"), C("level_bottom", "Bottom bars above their lowest place (mm)", "0"), C("was_top", "Earlier baseline top", t), C("was_bottom", "Earlier baseline bottom", t), C("stirrup", "Stirrup height (mm)", n),
                  *frame, *strong, *strain, *curve), data["beams"], note + " Earlier baseline bars are shown for comparison. Check Run coverage for installed variations."),
            Table("Columns", "Columns", (C("member", "Column", t), C("storey", "Storey", "0"), C("x1", "X (m)", "0.0"), C("y1", "Y (m)", "0.0"), C("length", "Height (m)", u), C("width", "Width (mm)", n), C("depth", "Depth (mm)", n), C("cover", "Cover (mm)", "0"), C("top", "Bars", t), *frame, *strong, *strain, *curve), data["columns"],
                  note + " The moments belong to the largest gravity force of a column with these bars. One bar or one pair stands in every stirrup corner. The earlier schedule puts these bars at different locations."),
            Table("Walls", "Shear walls", (C("member", "Pier", t), C("storey", "Storey", "0"), C("length", "Length (mm)", n), C("thickness", "Thickness (mm)", "0"), C("plate", "Steel plate (mm)", "0"), C("concrete", "Concrete (mm)", "0"), C("cover", "Cover (mm)", "0"), C("vertical", "Vertical bars, two curtains", t),
                  C("horizontal", "Horizontal bars, two curtains", t), C("end_zone", "End length (mm)", "0"), C("ends", "Bars of each end", t), C("hoop", "Hoops of the ends (mm)", t), C("link", "Largest leg distance (mm)", "0"), C("ties", "Hoops and ties of each end", t), C("small", "Small bars Ø12 of each end", "0"), C("web", "Vertical steel", p), C("level", "Horizontal steel", p), C("end", "End steel", p), *strong, *strain), data["walls"], note),
            Table("Coupling beams", "Coupling beams, 600 × 1,500 mm", (C("member", "Beam", t), C("storey", "Storey", "0"), C("span", "Clear span (m)", u), C("bars", "Bars of each diagonal", t), C("angle", "Angle (°)", "0.0"), C("area", "Steel of a diagonal (mm²)", n), C("hoop", "Hoops (mm)", t), C("face", "Diagonal bars from the face (mm)", "0"), C("main", "Main bars", t), C("side", "Side bars", t), C("stirrup", "Stirrups of the beam (mm)", t), C("into", "Bars into the wall (mm)", n),
                  C("vn", "Shear strength (kN)", n), C("held", "Held to rotation (mrad)", "0"), C("after", "Then falls to (kN)", n), C("last", "at rotation (mrad)", "0"), *strong[:2]), data["coupling"], "Beam elements with a shear hinge at midspan. The strength counts the diagonals only. Main and side bars end 150 mm inside the wall. The roof beams have flat diagonals, because no wall stands above them."),
            Table("Braces and dampers", "Steel braces and dampers", (C("kind", "Kind", t), C("member", "Member", t), C("storey", "Storey", "0"), C("layouts", "In layouts", t), *place, C("length", "Length between axes (m)", "0.000"), C("clear", "Clear of column and beam (m)", "0.00"), C("size", "Tube or force law", t), C("strength", "Strength", t)), data["legs"], "Inverted V, hinged at both ends."),
            Table("Run coverage", "Installed bar schedules and calculated curve coverage", (C("run", "Run", t), C("schedule", "Bar schedule", t), C("zones", "Frame zones", n), C("changed", "IDs differing from schedule", n), C("missing", "Zones without curves", n),
                   C("duration", "Interval (s)", "0.000"), C("full", "Full motion (s)", "0.000"), C("accepted", "States incl. t0", n),
                   C("samples", "Member samples", n), C("retries", "Retries", n), C("bisections", "Bisections", n), C("crosscheck", "Roof and shear", t), C("highest", "Highest D/C", "0.00000"), C("governing", "Governing project screen", t)),
                  data["coverage"], "Counts are per interval. One beam zone or one column is a frame zone. All selected frame loops matched their installed sections."),
            Table("Cover and core", "Maximum unconfined cover compression and concurrent core strain",
                  (C("run", "Interval", t), C("schedule", "Bars", t), C("kind", "Family", t), C("storey", "Storey", n),
                   C("member", "Member", t), C("element", "Element", n), C("end", "End", t), C("segments", "Segments", n),
                   C("flagged", "At cutoff or above", n), C("samples", "Samples at cutoff or above", n),
                   C("first", "First crossing (s)", "0.000"), C("at", "Peak time (s)", "0.000"),
                   *(C(k, title, "0.000000") for k, title in (("strain", "Cover strain"), ("limit", "Cover cutoff"), ("ratio", "Cover ratio"),
                        ("core", "Concurrent core strain"), ("core_limit", "Core limit"), ("core_ratio", "Concurrent core ratio")))),
                  data["cover"], "Compression is positive. The cutoff marks loss of cover resistance. Core values are at the same end and time. Sample counts refer to the governing segment."),
            Table("Reference review", "Independent comparisons and exceptions from each interval report",
                  (C("run", "Interval", t), C("schedule", "Bars", t), C("kind", "Family", t), C("key", "Check ID", t),
                   C("check", "Check", t), C("location", "Location", t), C("status", "Review status", t),
                   C("ratio", "Rounded D/C", "0.000"), C("basis", "Basis and reported values", t)), data["references"],
                  "REVIEW is a reference above one. ROUND requires unrounded values. GAP means evidence is missing. OVER is a project screen over one. Code applicability requires independent review."),
            Table("Member screens", "Current interval checks from the Results tables",
                  (C("run", "Interval", t), C("schedule", "Bars", t), C("kind", "Family", t), C("key", "Check ID", t), C("item", "Measure", t),
                   C("storey", "Storey", t), C("member", "Location", t), C("ratio", "D/C", "0.00000")), data["screens"],
                  "The axial check uses 0.80 P0 with unconfined concrete. Biaxial interaction includes the confined core. Separate references, connections and full motions remain open."),
            Table("All traces", "Signed extrema by interval and family on each recorder's clock",
                  (C("run", "Interval", t), C("schedule", "Bars", t), C("kind", "Family", t), C("members", "Members", n),
                   C("traces", "Selected histories", n), C("sign_x", "x both signs", n), C("sign_y", "y both signs", n),
                   C("z_count", "Local Z selected", n), C("source", "Recorder", t), C("points", "States", n),
                   C("abscissa", "x quantity", t), C("ordinate", "y quantity", t),
                   *(col for k in ("x_min", "x_max", "y_min", "y_max") for col in
                     (C(k, k, "0.00000"), C(k+"_pair", "Paired value at "+k, "0.00000"), C(k+"_time", "Elapsed s at "+k, "0.00000"), C(k+"_id", "Location of "+k, t)))),
                  data["audits"], "One widest trace per beam zone or member. Each extreme retains its simultaneous counterpart. Column axis is in the location. Both signs indicate reversal only."),
            Table("Wall transfer", "Independent RC reference, components at total peak and sampled steel plate peak",
                  (C("run", "Interval", t), C("schedule", "Bars", t), C("axis", "Axis", t), C("piers", "Piers", n), C("cuts", "Cuts", n),
                   C("rc_id", "RC reference pier", t), C("rc_ratio", "RC reference ratio", "0.00000"), C("above", "Piers over 1", n),
                   C("total_id", "Total peak pier", t), C("time", "Elapsed s", "0.00000"),
                   *(C(k, k.title()+" (kN)", "0.000") for k in ("total", "rc", "link", "plate")),
                   C("sampled_id", "Plate cut", t), C("sampled", "Sampled plate (kN)", "0.000"), C("sampled_s", "Sample time (s)", "0.00000")),
                  data["splits"], "Only the signed RC, link and plate columns sum to the listed total. The other extremes may occur at other piers and times. Studs and anchorage remain open."),
            Table("Roof pairs", "Simultaneous roof displacement and base shear at each absolute peak",
                  (C("run", "Interval", t), C("schedule", "Bars", t),
                   *(C(a+"_"+k, a+" "+title, "0.00000") for a in "XY" for k, title in
                     (("roof","roof peak (mm)"), ("t","at roof peak (s)"), ("force_at_roof","shear then (kN)"),
                      ("shear","shear peak (kN)"), ("at","at shear peak (s)"), ("roof_at_shear","roof then (mm)")))),
                  data["coverage"], "Elapsed seconds from the start of each short interval. Signs follow the saved building history. These paths include inertia and damping."),
            Table("FVD verification", "Maxwell model checked against the saved terminal histories",
                  (C("run", "Interval", t), C("members", "Devices", n), C("points", "States", n),
                   *(col for k, title in (("error_mm","Max travel error (mm)"), ("work_kJ","Min terminal work (kJ)"),
                       ("terminal_speed","Max terminal speed (m/s)"), ("inferred_speed","Max dashpot speed (m/s)"),
                       ("piston_mm","Max dashpot change (mm)")) for col in (C(k, title, "0.000000"), C(k+"_id", "Device for "+title, t)))),
                  [r for r in data["audits"] if r["kind"] == "Damper" and r["members"]],
                  "Integrate sign(F) × (|F| / 5200)^2.5, then add ΔF/K. K = 362478.461 kN/m. Work includes spring storage. Terminal motion differs from piston travel."),
            Table("Reference tests", "Calculated cycles and material laws",
                  (C("name", "Section or law", t), C("test", "Test", t), C("points", "Points", n), C("units", "x / y units", t),
                   *(C(k, k, "0.000000") for k in ("x_min","x_max","y_min","y_max"))),
                  data["checks"], "Numerical references only. A material cycle does not represent the entire member. No laboratory or supplier acceptance is implied."),
            Table("Recorded loops", "Widest recorded loop of each plotted member kind by interval", (C("run", "Run", t), C("schedule", "Bar schedule", t), C("kind", "Kind", t), C("member", "Member", t), C("storey", "Storey", "0"), C("where", "Place", t), C("movement", "Movement", t), C("x_low", "Low x", "0.00000"), C("x_high", "High x", "0.00000"), C("force", "Response", t), C("y_low", "Low y", "0.000"), C("y_high", "High y", "0.000"),
                  C("axis", "Local axis", t), C("source", "Recorder", t), C("points", "States", n),
                  C("calculated", "Calculated peak magnitude", u), C("section", "Installed section", t), C("top", "Top or column bars", t), C("bottom", "Bottom", t), C("side", "Sides", t), *frame[1:], *strong[:2],
                  C("fcc", "Core, confined (MPa)", "0.00000"), C("ecc", "Core peak strain", "0.00000%"), C("ecu", "Core limit strain", "0.00000%")),
                  data["recorded"], "Paired XY or YX interval. Frame strengths are Concrete01 cover and Concrete04 core. Calculated peak in the force or moment units shown is a cyclic reference only. No calculated peak for local Z or RC panel stress."),
            Table("Stress and strain", "Points of every stress and strain curve", (C("law", "Material", t), C("command", "OpenSees material", t), C("strain", "Strain", "0.000%"), C("stress", "Stress (MPa)", "0.0")), data["laws"], "Concrete in compression, steel in tension. The core numbers are the ones of the file Curves.json."))
    return {x.name: x for x in made}


# --- Word ---

def word(path, data, figures):
    w = _Word(dict(tables={}), figures)
    w.text("Strengths, cover, bars and curves of the members", "Title")
    w.text("The drawings show the latest schedule for M0 to M6. Each finished interval is identified by its saved setup and completion receipt. Recorded beam and column loops use their verified section and concrete strengths.")
    w.heading("Which concrete strength is used")
    w.bullets(["The grade M45 is a cube strength. The nonlinear runs do not use 45 MPa. They use the cylinder strength of 36 MPa for the cover and the higher confined strength inside the hoops.",
               "Gravity, the equivalent static method and the response spectrum method use the design stress of 20.1 MPa.", "The frame core and wall end use their assigned confined laws. Shear transfer still requires independent checks of the RC, links, plate and connections."])
    w.table("Concrete strengths", ("Strength", "Value", "Used for"), USE, (1.1, .8, 2.6), (0, 1, 2))
    span = lambda a, b, f: "not used" if a is None else f"{a:{f}} to {b:{f}}"
    w.table("Concrete strength inside the hoops", ("Members", "Number", "Cover (mm)", "Unconfined (MPa)", "Confined (MPa)", "Strain limit"),
            [(r["element"], str(r["number"]), f"{r['cover']:.0f}", f"{r['cylinder']:.0f}", span(r["low"], r["high"], ".1f"), span(r["limit_low"], r["limit_high"], ".2%")) for r in data["strengths"]], (2.1, .7, .8, 1.1, 1.3, 1.5))
    w.text("The bars are Fe550 with 550 MPa yield strength in the nonlinear runs. Wall plates and brace tubes have 345 MPa.")
    names = [n for n, _, _ in figures]
    for title, picks, lines in (
            ("Beams", names[:2], ["Every beam has at least 25 mm clear cover to the hoops. One bar size with one number of bars runs straight through the whole grid line, at the top and at the bottom. Only the stirrup spacing changes along the line.",
                                  "The bars along Y lie 20 to 40 mm further inside, just under those along X. In storey 12 it is the other way round. The stirrups move with the bars.",
                                  "The largest reported gravity, ESM and MRSM beam ratio with these bars is 0.98. See Recorded loops for the actual bars of each selected section.",
                                  "Storey 1 has less beam steel because the base is fixed and the walls carry most of the load there. The design drift is 0.18 % in storey 1 and 0.65 % in storey 9.", "Every top bar and every bottom bar stands at its own stirrup leg: 4 to 6 legs in beams of 650 mm and 6 to 8 in beams of 950 mm."]),
            ("Columns", names[2:3], ["All columns are 1,300 mm square with 40 mm clear cover. The curves use the gravity force of the column.",
                                          "Every stirrup corner holds one main bar or a pair in contact: 28 pairs with 56 bars, 20 pairs and 8 single bars with 48 bars, single bars in all other columns. All columns of M0 to M6 pass gravity, ESM and MRSM with these places, with a largest use of 0.74.",
                                          "The earlier schedule places the column bars differently. The reported bending strength changes by −3 % to +5 %."]),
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
    w.heading("Which bar schedule was installed")
    counts = collections.Counter(r["schedule"] for r in data["coverage"])
    w.text(f"Of {sum(counts.values())} finished intervals, {counts['earlier']} used the earlier schedule and {counts['latest']} used the latest. The comparison checks the installed section ID of each selected beam and column. Other zones can differ from the baseline for the same schedule.")
    w.table("Intervals with differences or missing calculated curves", ("Run", "Schedule", "Frame zones", "Different IDs", "No curve"),
            [(r["run"], r["schedule"], r["zones"], r["changed"], r["missing"]) for r in data["coverage"] if r["changed"] or r["missing"]], (2.2, 1., 1., 1., .9), (0, 1))
    w.text("Each count covers one interval and includes every beam zone and column. A missing curve leaves the calculated comparison open. It does not erase the recorded response.")
    w.heading("What the saved histories establish")
    coverage = data["coverage"]
    traces = [r for r in data["audits"] if r["members"]]
    w.text(f"Across {len(coverage)} short intervals, the building recorders saved {sum(r['accepted'] for r in coverage):,} states including initial states. Frame and RC panel histories have {sum(r['samples'] for r in coverage):,} timestamps. "
           f"The review covers {sum(r['traces'] for r in traces):,} selected histories. Each beam zone or member contributes the widest recorded movement range among the available channels. Other ends may have larger force peaks.")
    w.text(f"Roof displacement and base shear agree with the summary to its displayed precision in {sum(r['crosscheck']=='Matched' for r in coverage)} intervals. Each peak has its own time and paired coordinate in Roof pairs. The last step of a window cannot establish residual drift. Reversing components or splitting a motion does not create an independent earthquake.")
    w.text(f"Local Z governs {sum(r.get('axis')=='Z' for r in data['recorded'] if r['kind']=='Column')} selected column loops. The calculated section cycles use local Y only. Wall histories pair vertical strain with RC panel stress including bars. Plate shear and the confined concrete material cycle are separate. A reversal alone does not prove yielding.")
    w.text("The M45 frame cover uses Concrete01 and the core uses Concrete04. Wall webs and confined ends use distinct ConcreteCM laws. The drawn pair of wall hoops differs from the original model idealization. The coupling beam uses a Pinching4 shear hinge. Its measured quantity is slip, with rotation based on the 2 m span.")
    if data["screens"]:
        w.heading("Member checks under the current reporting method")
        w.text(f"The workbook lists {len(data['screens']):,} project checks. This comparison uses the current Results tables. Individual historical run reports can use different limits. Reference exceedances and force transfer require separate review.")
        peaks = {}
        for r in data["screens"]:
            if r["key"] not in peaks or r["ratio"] > peaks[r["key"]]["ratio"]:
                peaks[r["key"]] = r
        w.table("Largest demand divided by the specified limit", ("Measure", "Run", "Location", "D/C"),
                [(title, peaks[key]["run"], f"S{peaks[key]['storey']} / {peaks[key]['member']}", f"{peaks[key]['ratio']:.5f}")
                 for key, title in (("beam_shear_expected","Beam shear"), ("axial_use","Column gross axial"), ("both_axes_use","Column biaxial with axial load"),
                                    ("joint_shear","Joint shear"), ("wall_shear_pier","Single pier shear"), ("wall_concrete_share","RC and jamb link share"), ("plate_strain","Plate vertical strain"),
                                    ("coupling_turn","Coupling rotation"), ("brace_shortening","Brace shortening"), ("damper_force","FVD force"), ("damper_stroke","FVD travel")) if key in peaks],
                (2.05, 1.85, 1.7, .9), (0, 1, 2))
        w.text("Gross axial use divides sampled compression by 0.80 P₀ using the unconfined cylinder strength and installed bars. Biaxial interaction separately uses the confined core, cover and steel. Neither replaces the 0.40 fck Ag code comparison.")
    counts = collections.Counter(r["status"] for r in data["references"])
    w.text(f"The interval reports flag {counts['REVIEW']} reference comparisons above unity, {counts['ROUND']} near unity, {counts['GAP']} gaps and {counts['OVER']} project checks over unity. Reference review preserves each reported limit. Resolve applicable code checks even where deformation ratios remain below one.")
    w.heading("Unconfined cover strain")
    flagged = [r for r in data["cover"] if r["flagged"]]
    w.text(f"Checked both ends of {sum(r['segments'] for r in data['cover']):,} frame segments across the saved intervals. {sum(r['flagged'] for r in flagged)} reached the 0.006 unconfined cutoff. Local cover resistance is lost there in the model. The separate core check cannot clear this damage flag.")
    if flagged:
        w.table("Governing segment in each affected family and interval", ("Run and bars", "Member", "End", "Peak (s)", "Cover ratio", "Core ratio then"),
                [(r["run"]+" / "+r["schedule"], f"{r['kind']} {r['member']} S{r['storey']}", r["end"], f"{r['at']:.3f}", f"{r['ratio']:.5f}", f"{r['core_ratio']:.5f}") for r in flagged],
                (2.2, 1.3, .5, .7, .85, 1.), (0, 1))
        w.text("Review cover spalling, confinement and bar restraint at these locations. The ratio at the same end and instant can differ from the maximum confined-core ratio elsewhere.")
    w.heading("Load transfer and device evidence still required")
    w.text("First steel yield, brace buckling and diagonal yield are onset comparisons. Check deformation capacity, fracture and component restraint separately. The 0.005 plate compression limit and 0.010 tension limit are project screening assumptions.")
    for r in data["splits"]:
        if "Hector Mine YX" in r["run"] and r["axis"] == "X" and r["run"].split()[0] in ("M0","M1"):
            w.text(f"{r['run']} has {r['above']} of {r['piers']} X piers above the RC reference. Peak {r['rc_ratio']:.5f} at {r['rc_id']}. The largest total occurs at {r['total_id']} and {r['time']:.4f} s. RC {r['rc']:,.1f}, link {r['link']:,.1f} and plate {r['plate']:,.1f} sum to {r['total']:,.1f} kN.")
    w.text("The wall force split checks arithmetic. Verify shear flow, stud groups on both faces, welds, plate stability, edge effects and base anchorage for the 55 and 36 mm plates. RC wall tests alone cannot qualify this arrangement.")
    braces = [r for r in traces if r["kind"] == "Steel brace"]
    if braces:
        w.text(f"Brace extremes are {max(r['y_max'] for r in braces):+,.2f} and {min(r['y_min'] for r in braces):+,.2f} kN. Check both directions and the applicable expected strength, gusset rotation, welds, pins, concrete breakout and the receiving joint. The model uses 4.841 m between axes. Clear length alone does not establish restraint.")
    devices = [r for r in traces if r["kind"] == "Damper"]
    if devices:
        peak = max(max(abs(r["y_min"]), abs(r["y_max"])) for r in devices)
        move = max(max(abs(r["x_min"]), abs(r["x_max"])) for r in devices)
        w.text(f"The series spring and dashpot reproduce travel changes to {max(r['error_mm'] for r in devices):.6f} mm across {sum(r['members'] for r in devices)} device histories. Peak force {peak:,.2f} kN and terminal travel {move:.3f} mm are independent. Project margins give {peak*1.15*1.30**.4:,.2f} kN and {move*1.3+10:.2f} mm. Obtain supplier curves, thermal limits, cyclic qualification and production tests for the proposed 3,000 kN and ±125 mm device.")
    w.text("The sources below provide modelling and test comparisons. They do not qualify the as-detailed members. Full motions and independent structural review are still required.")
    w.heading("Recorded hysteresis")
    w.text("Orange curves show short, paired-component intervals. Blue or grey curves show comparable calculated cycles. The comparison does not establish member acceptance.").paragraph_format.keep_with_next = True
    w.figure(names[8])
    w.table("Widest recorded loop for each plotted family and interval", ("Run and bars", "Member", "Storey", "Movement", "Range", "Response"),
            [(f"{r['run']}\n{r['schedule']}", f"{r['kind']} {r['member']}", str(r["storey"]), r["movement"], f"{r['x_low']:.3f} to {r['x_high']:.3f}", f"{r['y_low']:,.2f} to {r['y_high']:,.2f} {r['force'].split('(')[-1].rstrip(')')}") for r in data["recorded"]], (1.4, 1.8, .6, 1.2, .9, 1.4), (0, 1, 3))
    w.heading("Installed beam and column sections")
    w.text("Beam bars are listed as top, bottom and sides. Column bars are totals. Hoop legs are listed across the width and over the depth. Concrete01 models the unconfined cover and Concrete04 the confined core. Both strengths are in MPa.")
    w.table("Sections used for the recorded moment comparisons", ("Run and bars", "Member and location", "Bars", "Hoops (mm) and legs", "Cover", "Core", "Calculated peak |M| (kN·m)"),
            [(f"{r['run']}\n{r['schedule']}", f"{r['kind']} {r['member']}\n{r['where']}", " / ".join(r[k] for k in ("top", "bottom", "side") if r[k]),
              f"{r['hoop']}\n{r['legs_y']} × {r['legs_z']}", f"{r['cylinder']:.1f}", f"{r['fcc']:.3f}", ("—" if r["calculated"] is None else f"{r['calculated']:,.1f}")) for r in data["recorded"] if r.get("section")],
            (1.6, 1.6, 1.2, 1.2, .6, .65, 1.1), (0, 1, 2, 3))
    w.heading("What the drawings do not show")
    w.bullets(["They show the bars to scale. Hooks, laps, anchorage and end plates belong to the detailing.", "Orange dots are small bars of 12 mm that hold stirrup corners. They are not counted.", "The calculated loops hold the axial force constant. In the earthquake runs it changes.",
               "This is research output and no design approval."])
    w.heading("Sources")
    w.table("Standards, papers and documentation", ("Source", "Part", "Used for"), [(a + (f". {link}" if link else ""), b, c) for a, b, c, link in SOURCES], (2.2, 1.3, 1.8), (0, 1, 2))
    w.doc.save(str(path))


def references(outputs, coverage):
    """Preserve the independent rounded checks, including exceedances, gaps and near-unity rows."""
    from components.ui import trial_t3_reports as reports
    runs = {label(r): r for r in finished(outputs)}
    saved = []
    for a in coverage:
        run = runs[a["run"]]
        folder = run_queue._selection(run["root"], run)[0]
        try:
            source = reports.read(folder)["rows"]
        except reports.Pending:
            source = [dict(status="GAP", check="Pending interval report")]
        for r in source:
            if r["status"] not in ("REFERENCE", "REVIEW", "ROUND", "GAP", "OVER"):
                continue
            saved.append(dict(run=a["run"], schedule=a["schedule"], kind=r.get("member"), key=r.get("key"),
                              check=r["check"], location=r.get("location"), status=r["status"],
                              ratio=float(r["ratio"]) if r.get("ratio") else None, basis=r.get("basis")))
    return saved


def compare_summary(outputs, coverage):
    """Match the current published reporting method by interval. Preserve any pending result."""
    from components.ui import size_results
    data = size_results.read(outputs / size_results.QUEUE / "Results")
    runs = {label(r): r for r in finished(outputs)}
    screens = []
    for a in coverage:
        run = runs[a["run"]]
        selected = [r for r in data["Response"] if r["run"] == run["name"]]
        if not selected:
            a["crosscheck"] = "Pending"
            continue
        row, = selected
        if (row["layout"], row["event"], row["direction"], int(row["part"]), size_results.bar_name(row["bars"])) != (
                run["layout"], run["event"], run["orientation"], int(run["part"]), a["schedule"]):
            raise ValueError("Summary identity mismatch " + a["run"])
        for axis in "XY":
            if (abs(abs(a[axis+"_roof"]) - float(row[f"top_{axis}_mm"])) > .050001 or
                    abs(abs(a[axis+"_shear"]) - float(row[f"base_shear_{axis}_kN"])) > .500001):
                raise ValueError("Summary peak mismatch " + a["run"])
        group = [r for r in data["Checks"] if r["run"] == run["name"]]
        if len(set(r["check"] for r in group)) != len(group):
            raise ValueError("Duplicate check " + a["run"])
        for r in group:
            if any(row[k] != r[k] for k in ("layout", "event", "direction", "part")) or not np.isfinite(float(r["use"])):
                raise ValueError("Invalid check " + a["run"])
            screens.append(dict(run=a["run"], schedule=a["schedule"], kind=r["member"], key=r["check"], item=r["compared"],
                                storey=r["storey"], member=r["place"], ratio=float(r["use"])))
        a["crosscheck"] = "Matched"
        if group:
            peak = max(group, key=lambda r: float(r["use"]))
            a.update(highest=float(peak["use"]), governing=peak["compared"])
    return screens


def main(outputs, target, loops_csv=HERE / "Tables/Recorded_Loops.csv"):
    target.mkdir(parents=True, exist_ok=True)
    beams, columns, walls = frame_rows("Beam"), frame_rows("Column"), wall_rows()
    coverage, audits, splits = [], [], []
    checks = verify_curves.references(details.curves())
    loops, made = recorded(outputs, coverage, audits, splits)
    if not loops:
        raise ValueError("No completed intervals for this report")
    data = dict(beams=beams, columns=columns, walls=walls, coupling=coupling_rows(), legs=leg_rows(), strengths=strength_rows(beams, columns, walls), laws=law_rows(), recorded=loops, coverage=coverage, audits=audits, splits=splits, checks=checks, screens=compare_summary(outputs, coverage), references=references(outputs, coverage))
    data["cover"] = [row for item in coverage for row in item.pop("cover")]
    figures = pictures(target, made)
    Book(target / f"{NAME}.xlsx", dict(tables=tables(data), plan={}), figures)
    word(target / f"{NAME}.docx", data, figures)
    with loops_csv.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, list(dict.fromkeys(k for r in loops for k in r)))
        writer.writeheader()
        writer.writerows({k: round(float(v), 8 if k in {"ecc", "ecu", "fcc"} else 3) if isinstance(v, (float, np.floating)) else v for k, v in r.items()} for r in loops)
    for name, records in (("Curve_Audit", audits), ("Pier_Audit", splits), ("Clock_Audit", coverage), ("Reference_Audit", checks), ("Member_Screens", data["screens"]), ("Member_References", data["references"]), ("Cover_Audit", data["cover"])):
        with loops_csv.with_name(name + ".csv").open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, list(dict.fromkeys(k for r in records for k in r)))
            writer.writeheader()
            writer.writerows(records)
    print({k: len(v) for k, v in data.items()})


if __name__ == "__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:4]))
