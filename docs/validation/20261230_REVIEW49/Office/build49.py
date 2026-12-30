"""Rebuild the Review 49 brief and workbook inputs in a separate staging directory.

Usage: python -B build49.py <REVIEW_48> <REVIEW_49>
Input tables are frozen numerical observations. This program starts no analysis.
"""
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

if not __debug__:
    raise RuntimeError("Enable assertions to verify the recorded inputs")
r48, r49 = map(Path, sys.argv[1:])
name = "Depth650_Review_49"
hashes = {}


def rows(root, stem):
    data = (root / (stem + ".csv")).read_bytes()
    hashes[stem] = hashlib.sha256(data).hexdigest()
    return list(csv.DictReader(data.decode("utf-8-sig").splitlines()))


def keyed(records):
    result = {r["key"]: r for r in records}
    assert len(result) == len(records)
    return result


audit, = rows(r48, "L5Audit")
pub, = rows(r48, "L5Published")
summary, = rows(r48, "L5CutSummary")
cuts = rows(r48, "L5Cuts")
floors = rows(r48, "L5Floors")
inventory = keyed(rows(r48, "L5Inventory"))
raw = keyed([r for r in rows(r48, "L5Checks") if r["role"] != "Coverage"])
assert pub["id"] == summary["job"] == "L5R40_M5_Kocaeli_YX_ULS_1"
assert audit["model_sha256"] == pub["model_sha256"] == summary["model_sha256"] == (
    "a6a4ca9b488e0e9761b261fac168522a95740c7d12e3a5a536f2c8163ea133c0"
)
assert audit["full_record"] == "False" and pub["status"] == "TRUNCATED_DIAGNOSTIC"
assert audit["start_s"] == "2.125" and audit["end_s"] == "7.625" and pub["relaxed"] == "0"
assert audit["fvd"] == audit["unread_elements"] == audit["unavailable_responses"] == "0"
assert int(summary["state_cut_pairs"]) == int(pub["states"]) * len(cuts) == 2359 * 375
assert len(cuts) == len({c["cut"] for c in cuts}) and len(floors) == 50
assert set(inventory) == set(raw) and len(raw) == 28
for k, row in raw.items():
    assert row["model_sha256"] == audit["model_sha256"] and row["source"] == pub["id"]
    assert row["ratio"] == inventory[k]["peak"]
    assert row["role"] == inventory[k]["role"]
    assert math.isclose(float(row["demand"]) / float(row["capacity"]), float(row["ratio"]), rel_tol=1e-7)
for row in cuts:
    assert float(row["net_mm"]) + float(row["plate_mm"]) == 600
    assert float(row["plate_mm"]) == (55 if int(row["storey"]) <= 5 else 36)
    assert abs(sum(float(row[k + "_V_kN"]) for k in ("rc", "plate", "link")) - float(row["total_V_kN"])) < 1e-7

labels = {
    "drift": "Floor drift", "column_shear": "Shear", "column_yield": "Bar yield strain",
    "beam_shear": "Shear", "beam_yield": "Bar yield strain", "wall_core": "Confined end strain",
    "beam_core": "Confined core strain", "beam_cover": "Cover strain", "column_core": "Confined core strain",
    "column_cover": "Cover strain", "column_axial": "Compression with gravity",
    "beam_shear_torsion": "Shear with concurrent torsion", "beam_uncapped": "Shear with uncapped torsion",
    "wall_shear_angle": "Pier shear angle", "wall_shear_bars": "Horizontal bar strain",
    "wall_shear_struts": "Diagonal concrete strain", "wall_aci_concrete": "Vertical end concrete strain",
    "wall_aci_bars": "Vertical end bar strain", "coupling_design_ref": "Diagonal design shear",
    "coupling_shear": "Hinge shear at yield", "coupling_turn": "Post-yield hinge rotation",
    "brace_shortening": "Post-buckling shortening", "brace_extension": "Post-yield extension",
    "brace_fracture": "Deformation range", "brace_tension": "Nominal tension",
    "brace_design_tension": "Design tension", "brace_compression": "Nominal compression",
    "brace_design_compression": "Design compression", "storey_screen": "Storey shear",
    "pier_screen": "Whole pier shear", "plate_screen": "In-plane shear",
    "plate_nmv": "Axial force, moment and shear", "rc_stress": "Net concrete shear stress",
}
details = {k: [r["member"], labels[k], r["role"], float(r["ratio"]), int(r["storey"]), r["object"],
               int(inventory[k]["entries"]), int(inventory[k]["above_one"]), int(inventory[k]["distinct_above"])]
           for k, r in raw.items()}
for key, col, member, role in [
        ("storey_screen", "storey_screen", "Shear wall", "Screen"),
        ("pier_screen", "pier_screen", "Shear wall", "Screen"),
        ("plate_screen", "plate_screen", "Steel plate", "Screen"),
        ("plate_nmv", "NMV_reference", "Steel plate", "Comparison"),
        ("rc_stress", "RC_stress_reference", "Shear wall", "Comparison")]:
    data = floors if key == "storey_screen" else cuts
    peak = max(data, key=lambda c: float(c[col]))
    flagged = [r for r in data if float(r[col]) > 1]
    assert float(peak[col]) == float(summary[col])
    details[key] = [member, labels[key], role, float(peak[col]), int(peak["storey"]), peak.get("cut", peak.get("axis")),
                    len(data), len(flagged), len({r["pier"] for r in flagged})]
flags = ["beam_yield", "column_axial", "coupling_design_ref", "coupling_shear", "brace_design_tension",
         "brace_compression", "brace_design_compression", "plate_nmv", "rc_stress"]
screens = sorted((k for k, v in details.items() if v[2] == "Screen"), key=lambda k: -details[k][3])
other = sorted(set(details) - set(screens) - set(flags))
assert len(screens) == 18 and screens[0] == "beam_shear_torsion" and len(other) == 6
assert {k for k, v in details.items() if v[3] > 1} == set(flags)
assert [details[k][8] for k in flags] == [481, 98, 88, 87, 9, 10, 16, 6, 32]
assert [details[k][7] for k in flags] == [938, 98, 88, 87, 9, 10, 16, 6, 33]
cuts_flag = [c for c in cuts if max(float(c[x]) for x in ("NMV_reference","RC_stress_reference")) > 1]
assert len(cuts_flag) == 39
assert all(float(c["plate_mm"]) == 55 for c in cuts_flag if float(c["NMV_reference"]) > 1)
cuts_flag.sort(key=lambda c: (int(c["storey"]), c["cut"]))
cut_rows = [[c["cut"], int(c["storey"]), float(c["plate_mm"]), float(c["net_mm"]), float(c["pier_screen"]),
             float(c["plate_screen"]), float(c["NMV_reference"]), float(c["NMV_record_s"]),
             float(c["RC_stress_reference"]), float(c["rc_record_s"])] for c in cuts_flag]
source = [details[k] for k in flags + screens + other]
references = keyed(rows(r49, "References"))
coverage = keyed(rows(r49, "Coverage"))
assert set(coverage) == set(details) | {"damper_absent"} and coverage["damper_absent"]["status"] == "N/A"
assert set(references) == set(flags)
for k, group in details.items():
    for v in [coverage[k]] + ([references[k]] if k in flags else []):
        assert float(v["peak"]) == group[3]
        assert [int(v[col]) for col in ("entries", "above_one", "distinct_above")] == group[6:]
    assert group[2] == coverage[k]["role"]
assert [round(float(references[k]["record_s"]),4) for k in flags[1:]] == [4.285,4.195,4.195,4.1875,4.635,4.635,4.3625,5.2325]
assert references["beam_yield"]["record_s"] == ""
reference_data = [[references[k]["unit"], float(references[k]["demand"]), float(references[k]["capacity"]),
                   float(references[k]["record_s"]) if references[k]["record_s"] else None] for k in flags]
beams = rows(r49, "BeamCrosscheck")
gaps = rows(r49, "ProbeGaps")
assert len(gaps) == 20 and len({r["member"] for r in gaps}) == 16
assert {r["member"] for r in beams} == {"259","279","798","813"}
beam_data = [[r["member"], r["element"], int(r["storey"]), float(r["native_ratio"]), float(r["material_ratio"]),
              float(r["bar_sample_ratio"]),float(r["sample_record_s"])] for r in beams + gaps]
assert {r[0] for r in beam_data[:4] if (r[3]>1) != (r[4]>1)} == {"259","279","813"}
columns, sensitivity = rows(r49, "ColumnSummary")
events = rows(r49, "ColumnFlags")
assert columns["variant"] == "L5R40" and sensitivity["variant"] == "S1-12_1700_fixed_forces"
assert all(int(s["samples"]) == int(s["columns"])*2*int(s["sampled"]) == 248400 for s in (columns,sensitivity))
assert all(int(s["states"]) - int(s["sampled"]) == int(s["missing_states"]) == 2083 for s in (columns,sensitivity))
assert len(events) == int(columns["above_one_samples"]) == 5
assert {r["column"] + r["end"] for r in events} == {"985I"}
assert all(float(r["PMM"]) > 1 for r in events)
assert float(columns["peak_PMM"]) == max(float(r["PMM"]) for r in events)
assert round(float(columns["peak_PMM"]),6) == 1.060988 and round(float(columns["record_s"]),3) == 4.345
assert round(float(sensitivity["peak_PMM"]),6) == 0.862695 and int(sensitivity["retained_below_1pct"]) == 154
column_data = [[r["column"],r["end"],int(r["storey"]),float(r["record_s"]),float(r["compression_kN"]),
                float(r["My_kNm"]),float(r["Mz_kNm"]),float(r["PMM"])] for r in events]
variants = [[variant,r["column"],r["end"],int(r["storey"]),float(r["record_s"]),int(r["samples"]),
             int(r["above_one_samples"]),float(r["peak_PMM"])] for r,variant in
            ((columns,"L5R40"),(sensitivity,"1,700 mm trial"))]


def brief():
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.left_margin = section.right_margin = section.top_margin = section.bottom_margin = Inches(1)
    doc.core_properties.title = "M5 Kocaeli YX member checks, Review 49"
    doc.core_properties.author = "Depth650 research"
    for title, size, gap in (("Normal",12,0),("Title",18,0),("Heading 1",15,8)):
        style = doc.styles[title]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        style.font.bold = title != "Normal"
        style.font.color.rgb = RGBColor.from_string("000000")
        style.paragraph_format.space_before = Pt(gap)
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.line_spacing = 1.1
        for el in style.element.xpath("./w:rPr/w:rFonts"):
            for att in list(el.attrib):
                if "theme" in att.lower():
                    del el.attrib[att]
        for border in style.element.xpath("./w:pPr/w:pBdr/w:bottom"):
            border.set(qn("w:val"), "nil")
    foot = section.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    foot.add_run("Depth650   Review 49     /     ").font.size = Pt(10)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"),"PAGE")
    foot._p.append(field)

    def table(matrix, widths, numbers):
        t = doc.add_table(rows=0, cols=len(widths))
        t.autofit = False
        for col, w in zip(t.columns, widths):
            col.width = Inches(w)
        for i, values in enumerate(matrix):
            tr = t.add_row()
            if i == 0:
                tr._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
            for j, (cell, val) in enumerate(zip(tr.cells, values, strict=True)):
                cell.width = Inches(widths[j])
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                p = cell.paragraphs[0]
                fmt = p.paragraph_format
                fmt.space_before = fmt.space_after = Pt(3)
                fmt.line_spacing = 1.0
                fmt.keep_with_next = i == 0
                if j in numbers:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                r = p.add_run(str(val))
                r.font.size = Pt(10.5)
                r.bold = i == 0
                if i == 0:
                    r.font.color.rgb = RGBColor.from_string("FFFFFF")
                el = OxmlElement("w:shd")
                el.set(qn("w:fill"),"233B50" if i == 0 else "EEF3F6" if i%2 == 0 else "FFFFFF")
                cell._tc.get_or_add_tcPr().append(el)

    def note(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(5)
        run = p.add_run(text)
        run.italic = True
        run.font.size = Pt(10.5)

    doc.add_paragraph("M5 Kocaeli YX member checks", "Title")
    p = doc.add_paragraph()
    p.add_run("Column 985 exceeded the project limit for combined compression and bending at five sampled times. ").bold = True
    p.add_run("This additional check is separate from the nine reference ratios above one. The 18 original numerical screens stayed within their limits during 2.125–7.625 s of the 29.99 s record. Beam shear with concurrent torsion governed those screens at 0.78602.")
    doc.add_heading("Where the references were exceeded", 1)
    matrix = [["Reference", "Peak ratio", "Storey", "Object", "Rows over", "IDs over"]]
    names = ["Beam bar yield strain", "Column compression", "Coupling diagonal shear", "Coupling shear at yield",
             "Brace design tension", "Brace nominal compression", "Brace design compression",
             "Plate force interaction", "Net concrete shear stress"]
    for key, label in zip(flags,names):
        _, _, _, ratio, floor, obj, rows_, over, distinct = details[key]
        object_id = {"plate_nmv":"X6", "rc_stress":"X12"}.get(key, obj.split(" / ")[0])
        matrix.append([label, f"{ratio:.6f}", floor, object_id, f"{over}/{rows_}", distinct])
    table(matrix, [2.17, .93, .68, .65, 1.25, .82], (1,2,4,5))
    note("Rows count recorded elements or cuts. IDs count distinct members or piers in each row. A member can appear under several references. The workbook lists the full X6 and X12 cut IDs.")
    doc.add_heading("Column 985 requires further review", 1)
    doc.add_paragraph("Compression peaked at 39,981 kN at 4.285 s against a 30,420 kN reference. At 4.345 s the combined ratio at end I reached 1.060988 with 39,469 kN compression and simultaneous moments of 7,934 and 6,600 kN·m. The check covers 276 of 2,359 states at each column end.")
    doc.add_paragraph("Using the same forces with 1,700 mm square columns and revised bars on storeys 1–12 reduced the maximum to 0.862695 at column 148 on storey 14. Simply widening the sections would leave 154 cages below 1% steel. This sensitivity cannot predict the revised building response.")
    doc.add_heading("Two checks on coupling beam 592", 1)
    doc.add_paragraph("The recorded shear of 5,100.746 kN exceeded the diagonal design reference by 14.95% and the hinge yield force by only 0.175 kN. Its rotation after yield reached 12.23 mrad against the 35 mrad comparison limit. Rounding the yield ratio to 1.00 hides the small excess.")
    doc.add_page_break()
    doc.add_paragraph("Brace and wall response", "Title")
    doc.add_paragraph("Across the three brace comparisons, 24 of 112 braces exceeded at least one reference. At storey 13, brace 1228 reached 8,039 kN in tension at 4.1875 s and brace 1367 reached 8,186 kN in compression at 4.6350 s.")
    doc.add_paragraph("The nominal tension ratio of 0.95972 is a separate reference. The largest post-buckling shortening was 2.84 mm on brace 1235, or 0.05636 of the deformation limit. M5 has no fluid viscous dampers.")
    doc.add_heading("Three different wall peaks", 1)
    wall_rows = [["Check","Storey","Plate (mm)","Record (s)","Ratio"]]
    for label, col, clock in [("Whole pier shear","pier_screen","total_record_s"),
                              ("Plate force interaction","NMV_reference","NMV_record_s"),
                              ("Net concrete shear stress","RC_stress_reference","rc_record_s")]:
        c = max(cuts, key=lambda row: float(row[col]))
        wall_rows.append([label, c["storey"], int(float(c["plate_mm"])), f"{float(c[clock]):.4f}", f"{float(c[col]):.6f}"])
    table(wall_rows,[2.43,.75,1.11,1.15,1.06], (1,2,3,4))
    note("Each row uses its own governing cut and time. Wall thickness is 600 mm including the plate.")
    doc.add_paragraph("All six plate interaction flags occurred in the 55 mm plates at storeys 1 and 2. The check combines axial force, moment and shear. Plate shear alone peaked at 0.35261. At storey 8, the net concrete shear stress reached 6.456 MPa against a 4.159 MPa reference.")
    doc.add_paragraph("At the governing storey 25 pier, the 36 mm plate carried 41.41% of the signed shear and reinforced concrete carried 58.59%. This split applies only to that cut at 3.6625 s. All 375 cuts cover 2,359 states. The 276 member snapshots can miss peaks between samples.")
    doc.add_heading("Beam strain depends on the recorder", 1)
    doc.add_paragraph("Beam 798 reached 11.76 times the bar yield strain. Native envelopes flagged 481 beams, reconstructed corner strains flagged 482 and sampled strains at actual bars flagged 480. Combining coordinates from different bars flagged beams 259 and 279. Only the native probe flagged beam 813. Probes missed a steel face on 20 elements in 16 beams at storey 13.")
    doc.add_heading("Gorkha XY comparison remains open", 1)
    doc.add_paragraph("Compare L5R40 with the first Trial 1 reinforcement after both 7.50 s intervals finish and their records match. The later common bars are a separate variant. Four earlier elastic beam flags at storey 13 remain open. The monitor can close. Keep the original Trial 1 terminal open until that solver exits.")
    note("Sources include the L5R40 M5 Kocaeli YX ULS part 1 records in Review 48 and the Review 49 tables References.csv, BeamCrosscheck.csv, ColumnSummary.csv and ColumnFlags.csv.")
    doc.save(name + ".docx")


brief()
Path("data49.json").write_text(json.dumps(dict(source=source, cuts=cut_rows, hashes=hashes, columns=column_data,
                                              variants=variants, beams=beam_data, refs=reference_data),
                                        allow_nan=False),encoding="utf-8")
print(len(flags), "reference groups above one,", len(screens), "screens,", len(cut_rows), "flagged cuts")
