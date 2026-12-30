"""Produce the paired M5 Gorkha note. [REF docs/source/docs/validation/20261230_REVIEW50/note.py.md]"""
import csv
from pathlib import Path
import sys

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def _rows(p):
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def _table(doc, widths, labels, body):
    table=doc.add_table(rows=0,cols=len(widths))
    table.autofit=False
    for c,w in zip(table.columns,widths):
        c.width=Inches(w)
    for i,r in enumerate([labels]+body):
        row=table.add_row()
        if i==0:
            row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for j,(cell,value,w) in enumerate(zip(row.cells,r,widths,strict=True)):
            cell.width=Inches(w)
            fill=OxmlElement("w:shd")
            fill.set(qn("w:fill"),"233B50" if i==0 else "E9F1F5" if i%2 else "F6F8FA")
            cell._tc.get_or_add_tcPr().append(fill)
            p=cell.paragraphs[0]
            p.paragraph_format.space_before=Pt(3)
            p.paragraph_format.space_after=Pt(3)
            p.paragraph_format.line_spacing=1
            p.alignment=0 if j==0 or (i and not value[0].isnumeric()) else 2
            run=p.add_run(value)
            run.bold=i==0
            run.font.size=Pt(10.5)
            if not i:
                run.font.color.rgb=RGBColor.from_string("FFFFFF")


def _make(root):
    doc=Document()
    normal=doc.styles["Normal"]
    normal.font.name="Times New Roman"
    normal.font.size=Pt(11.5)
    normal.paragraph_format.space_after=Pt(6)
    normal.paragraph_format.line_spacing=1.1
    for key,size in [("Heading 1",18),("Heading 2",14)]:
        h=doc.styles[key]
        h.font.name="Times New Roman"
        h.font.size=Pt(size)
        h.font.color.rgb=RGBColor.from_string("111111")
        h.paragraph_format.space_before=Pt(7)
        h.paragraph_format.space_after=Pt(5)
    sec=doc.sections[0]
    sec.page_width=Inches(8.5)
    sec.page_height=Inches(11)
    sec.top_margin=sec.left_margin=sec.bottom_margin=sec.right_margin=Inches(1)
    p=sec.header.paragraphs[0]
    p.add_run("DAMPED OUTRIGGER STUDY     /     M5   /   REVIEW 50                                  30 DEC 2026").font.size=Pt(9)
    p=sec.footer.paragraphs[0]
    p.alignment=1
    field=OxmlElement("w:fldSimple")
    field.set(qn("w:instr"),"PAGE")
    p._p.append(field)
    def para(s):
        doc.add_paragraph(s)
    def note(s):
        p=doc.add_paragraph()
        p.paragraph_format.space_before=Pt(4)
        p.add_run(s).font.size=Pt(10.5)
    rows=_rows(root/"PairChecks.csv")
    checks={r["key"]:r for r in rows}
    models=_rows(root/"Building.csv")
    columns=_rows(root/"ColumnSummary.csv")
    pairs=_rows(root/"BracePairs.csv")
    walls=_rows(root/"PairedCuts.csv")
    assert len(rows)==38 and len(walls)==6 and len(pairs)==112
    assert [r["model"] for r in models]==["L5","T1"]
    assert [r["column"] for r in columns]==["1009","1009"]
    def comparison(key, label):
        row=checks[key]
        return [label]+[f"{float(row[tag+'_ratio']):.5f}" for tag in ("L5","T1")]
    def building(key, label, fmt):
        return [label]+[format(float(m[key]),fmt) for m in models]
    def peaks(level):
        return [max((a for a in pairs if a["storey"]==str(level) and a["model"]==m["model"]),
                    key=lambda r:abs(float(r["down_kN"]))) for m in models]

    doc.add_heading("M5 Gorkha XY | Comparing the two frames",1)
    para("Both models completed the 7.5 s interval and cleared all 18 numerical screens. Each still has 11 references above one. The frame with smaller receivers had lower peak column interaction, while beam yield demand and brace projections increased. Neither model clears the full member review.")
    doc.add_heading("What changed",2)
    para("L5R40 uses 56 enlarged receivers at storeys 13 and 25. Original Trial 1 uses 950 × 1,150 mm receivers. The runs differ in 168 beam zones and 110 pier cages, so the response change cannot be assigned to beam size alone. This comparison excludes the common-bar trial and B21.")
    _table(doc,[3.4,1.55,1.55],["Building response","L5R40","Original T1"],[
        building("gravity_kN","Downward load (kN)",",.0f"),
        building("max_floor_edge_drift_X","Peak edge drift X",".4%"),
        building("max_floor_edge_drift_Y","Peak edge drift Y",".4%"),
        building("peak_base_shear_X_kN","Base shear X (kN)",",.0f"),
        building("peak_base_shear_Y_kN","Base shear Y (kN)",",.0f"),
        building("peak_roof_UY_m","Roof Y displacement (m)",".4f"),
        comparison("column_pmm_sample","Column interaction reference"),
        comparison("beam_yield","Beam yield reference"),
        comparison("pier","Whole pier shear screen")])
    doc.add_heading("Column 1009 governs at storey 2",2)
    para("At 47.125 s both models reach their highest sampled axial and biaxial interaction at end I. L5R40 has 69 samples above one across columns 48, 55, 1003, 1008, 1009 and 1010. Trial 1 has five across 1009 and 1010. The axial comparison alone flags 78 and 74 columns respectively.")
    para("Each model supplies 376 samples at both ends of 450 columns, or 338,400 combinations. The five Trial 1 exceedances are sufficient to keep that reference open even before checking the intervening states.")
    note("Source • GorkhaXY.json, Building.csv, ColumnFlags.csv and ColumnSummary.csv. Peak values can occur at different instants. All times use the original record clock.")

    doc.add_page_break()
    doc.add_heading("Wall load sharing and steel demand",1)
    para("Both walls are 600 mm gross. The centred plate is 55 mm on storeys 1–5 and 36 mm on 6–25. The model assumes full bond and shared motion. Force recovery uses signed actions at the same section and instant, with concrete area reduced for the plate.")
    doc.add_heading("The controlling shear cut is above the transition",2)
    para("Both whole-pier shear ratios peak at storey 6 on Y12_Z20-24_X6-12@20. The table retains both model values at each peak instant. Steel carries about 41% here. The link contribution is zero at these two instants only.")
    _table(doc,[1.1,1.0,1.1,1.1,1.1,1.1],["Model","Time (s)","Steel kN","RC kN","Total kN","Steel %"],[
        [r["model"],format(float(r["time_s"]),".4f"),
         *[format(float(r[key]),",.1f") for key in ("plate_kN","net_RC_kN","total_kN")],
         format(float(r["plate_kN"])/float(r["total_kN"]),".2%")] for r in walls[:4]])
    para("Across the 3,011 shared states, the largest absolute difference in signed shear is 1,864.28 kN at 48.525 s on Y12_Z8-12_X6-12@8. Shear changes from −15,294.05 kN to −13,429.77 kN. The comparison excludes 120 L5R40 and 122 Trial 1 unmatched states without interpolation.")
    doc.add_heading("Different sections govern interaction and shear",2)
    _table(doc,[3.4,1.55,1.55],["Envelope ratio","L5R40","Original T1"],[
        comparison("wall_storey","Storey shear screen"),
        comparison("plate_shear","Steel shear screen"),
        comparison("plate_NMV","Plate interaction reference"),
        comparison("net_RC_stress","Net concrete stress reference"),
        comparison("coupling_design_ref","Coupling diagonal reference"),
        comparison("coupling_shear","Coupling yield reference"),
        comparison("coupling_turn","Coupling rotation screen")])
    para("Plate interaction peaks on the 55 mm base cut X12_Z0-2.5_X16-18@0 at 47.2525 s in both models. Net concrete stress peaks on a different pier at storey 6. Coupling beam 718 governs at storey 5. Its yield reference slightly exceeds one while the rotation screen remains below one.")
    note("Source • PairedCuts.csv, PairChecks.csv and L5Cuts.csv. All 375 cuts use each model’s own accepted states. The assumed plate yield stress is 345 MPa.")

    doc.add_page_break()
    doc.add_heading("Brace and receiver response",1)
    para("Both frames have CHS 406.4 × 20 mm braces. The vertical projection combines the simultaneous axial forces in each brace pair using the original chord geometry. Positive values act downwards. This measures a load component at the receiver. Joint equilibrium needs the other actions too.")
    _table(doc,[1.1,1.1,1.0,1.5,1.8],["Level","Receiver","Model","Time (s)","Downward kN"],[
        [str(level),p["beam"],p["model"],format(float(p["time_s"]),".4f"),format(float(p["down_kN"]),",.2f")]
        for level in (13,25) for p in peaks(level)])
    para("The peak projection rises by 3.09% at level 13 and 30.42% at level 25. Receiver 287 also governs the beam yield reference. Its reference ratio increases from 11.58 to 17.51 even though the combined beam shear and torsion screen changes little.")
    _table(doc,[3.4,1.55,1.55],["Envelope ratio","L5R40","Original T1"],[
        comparison("beam_shear_torsion","Beam shear and torsion screen"),
        comparison("column_shear","Column shear screen"),
        comparison("brace_shortening","Brace shortening screen"),
        comparison("brace_design_tension","Brace design tension reference"),
        comparison("brace_design_compression","Brace compression reference")])
    doc.add_heading("What the recordings cover",2)
    para("The first beam yield proxy moves from member 798 at 45.565 s to member 727 at 44.745 s. No column proxy crossed yield. In L5R40, 20 probes on 16 beams may pick side bars. Beam 287 is outside that list. The earlier elastic flags on 287, 295, 321 and 331 remain separate.")
    para("From 41.785 to 49.285 s the runs retained 3,131 and 3,133 states with 130 and 132 bisections and zero relaxed steps. Beam shear with torsion and column moments lack paired data at 2,755 and 2,757 states. Dynamic joint checks remain open. M5 has no dampers.")
    note("Source • BracePairs.csv, ReceiverActions.csv and PairChecks.csv. Future recording should retain paired actions at every converged step. See OpenSeesPy, Element recorder, section 6.31.3. These are short research intervals only.")
    target=root/"Depth650_Review_50.docx"
    assert not target.exists()
    doc.save(target)


if __name__=="__main__":
    _make(Path(sys.argv[1]))
