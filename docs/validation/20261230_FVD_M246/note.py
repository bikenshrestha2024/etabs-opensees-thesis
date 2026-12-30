"""Produce the two-page M2, M4 and M6 engineering note. [REF FVD_M246/README.md]"""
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
    normal.font.size=Pt(12)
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
    p.add_run("DAMPED OUTRIGGER STUDY     /     M2, M4 AND M6                                  30 DEC 2026").font.size=Pt(9)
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
    doc.add_heading("Damper selection for the revised frame",1)
    p=doc.add_paragraph()
    p.add_run("Retain Cd = 5,200 kN(s/m)⁰·⁴ and α = 0.4 per leg. ").bold=True
    p.add_run("Use the same values on both M6 levels. Model the series spring at 362,478.46 kN/m. Compare each leg with the study limits of 3,000 kN and ±125 mm. Revised-frame validation remains open.")
    doc.add_heading("What the completed nonlinear records show",2)
    summary=_rows(root/"Review/Summary.csv")
    _table(doc,[.88,1.30,.83,.88,1.43,1.18],["Level","Force driver","Peak kN","Check kN","Travel driver","Check mm"],[
        [r["layout"]+" / "+r["level"],r["force_event"],f"{float(r['force_kN']):,.1f}",f"{float(r['force_check_kN']):,.1f}",
         r["travel_event"],f"{float(r['travel_check_mm']):.2f}"] for r in summary])
    note("Each row covers 20 devices. The P36 frame has a 36 mm plate throughout. Force includes a factor of 1.15 × 1.30⁰·⁴ in the check column. The travel check uses 1.30 × terminal movement plus 10 mm.")
    para("M2 leg 710005 reached 2,101.7 kN during Kocaeli XY. Leg 710013 reached 29.92 mm of terminal movement during Gorkha XY. Removing the spring extension at each step gives an estimated 27.72 mm peak dashpot movement. No direct piston measurement is available.")
    para("All 520 device histories met the two study limits. Replaying the recorded end motions in OpenSeesPy reproduced the signed force within 0.000001 kN. Estimated work peaked at 171.1 kJ on one M2 leg in Loma Prieta YX. The recorder sign remains unverified.")
    doc.add_heading("Why keep the present coefficient",2)
    para("In the eight-earthquake study, raising Cd to 5,800 lowered the worst nominal drift from 0.9160% to 0.9103%. Replaying the nonlinear end motions at that higher coefficient raised the M2 force check to 2,980.1 kN, leaving only 19.9 kN below the limit. The present coefficient leaves 315.6 kN. The replay holds motion fixed, so changing Cd could also change the building response.")
    para("The 96-mode model uses elastic members and nonlinear dampers. Kobe YX governs M2 piston speed. Kocaeli YX governs M4 and M6. Halving the integration step to 0.00125 s changed peak force by at most 0.0032% across 18 checks.")
    note("Sources include the P36 records in Reviews 45 and 46, the Depth650 eight-pair sizing workbook and the OpenSees ViscousDamper material definition. The factors and limits are research assumptions.")
    doc.add_page_break()
    doc.add_heading("What remains to be tested on Trial 1",1)
    para("Use the common reinforcement set. The 56 receiver beams are 950 × 1,150 mm at storeys 13 and 25. Typical beams are 650 × 1,050 mm, columns are 1,300 mm square and coupling beams are 600 × 1,500 mm. The 600 mm gross walls contain a 55 mm plate on storeys 1–5 and a 36 mm plate above. The model assumes full bond and rigid transfer at the assigned nodes.")
    base=Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TRIAL1_M0_M6")
    data=[r for r in _rows(base/"Result.csv") if r["layout"] in ("M2","M4","M6")]
    doc.add_heading("Elastic checks on the revised sizes",2)
    _table(doc,[.69,.93,1.,.97,.96,1.00,.95],["Layout","Beam","Column","Joint","Wall","Coupling","Brace"],
           [[r["layout"]]+[f"{float(r[k]):.4f}" if r[k] else "Absent" for k in ("beams","columns","joints","walls","coupling","braces")] for r in data])
    note("Ratios use the published Trial 1 elastic combinations. The wall ratio includes composite action. Separate steel interaction and nonlinear acceptance remain open. M6 beam 517 is close to unity.")
    para("M2 replaces all 20 host braces with dampers. M4 retains 36 CHS 406.4 × 20 mm braces and has 20 dampers. M6 retains 72 braces and has 40 dampers. The 21 mm brace trial belongs to M5. The two Studio formats and the three IFC exports agree on all 188 installed legs.")
    para("The zero residual brace compression sensitivity flags 22 M4 and 40 M6 beam checks. A separate 2.75 amplification comparison flags eight columns at storey 12 in each layout. Keep these scenarios separate from the primary elastic ratios.")
    doc.add_heading("Matched progress and critical records",2)
    c=_rows(root/"Review/Comparison.csv")
    _table(doc,[2.78,1.19,1.22,1.31],["M2 Loma Prieta XY","P36","Trial 1","Change"],
           [[label,f"{float(r['P36']):,.2f}",f"{float(r['T1']):,.2f}",f"{float(r['change_pct']):+.2f}%"]
            for r,label in zip([c[0],c[1],c[3]],["Peak force (kN)","Terminal travel (mm)","Signed terminal work (kJ)"])])
    note("Both intervals stop here at 4.55 of 5.50 s. The mode count changes from 40 to 96 and the frame changes. These differences cannot be attributed to the dampers alone.")
    para("Test Kocaeli XY and YX in all three layouts, Kobe YX in M2, Gorkha XY for travel and Loma Prieta XY for M6. Both Kocaeli directions lack M6 nonlinear results. The independent queue is held for new starts. Verify simultaneous forces, device work and all member families before a full-record release.")
    note("See the workbook tabs Members, Tests and Reduced, plus the signed force replay and sensitivity tables. Numerical research only.")
    doc.core_properties.title="Damper selection for M2, M4 and M6"
    doc.core_properties.author="OpenSees thesis study"
    doc.save(root/"FVD_M246.docx")


if __name__=="__main__":
    _make(Path(sys.argv[1]))
