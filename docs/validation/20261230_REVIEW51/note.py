"""Produce the damped layout review. [REF docs/source/docs/validation/20261230_REVIEW51/note.py.md]"""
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
    p.add_run("DAMPED OUTRIGGER STUDY     /     M2, M4, M6   /   REVIEW 51                    30 DEC 2026").font.size=Pt(9)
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
    rows=_rows(root/"DamperEnvelope.csv")
    summary=[r for r in rows if r['source']=='T1 full']
    assert len(summary)==4
    doc.add_heading("Damper sizing for the revised frame",1)
    para("Keep one numerical damper model at both levels. Use Cd = 5,200 kN·(s/m)^0.4, α = 0.4 and series stiffness 362,478 kN/m. Compare each device against 3,000 kN and ±125 mm. The available device checks are within those limits. Whole-building acceptance remains open.")
    doc.add_heading("What governs the device",2)
    _table(doc,[1.18,1.20,1.05,1.16,0.92,0.99],
           ["Location","Force driver","Peak kN","Check kN","± mm¹","Work kJ"],
           [[r["layout"]+"  S"+r["level"],r["force_event"],f"{float(r['force_kN']):,.1f}",
              f"{float(r['force_check_kN']):,.1f}",f"{float(r['travel_check_mm']):.2f}",
              f"{float(r['work_kJ']):,.1f}"] for r in summary])
    note("¹ Checked one-sided piston displacement. Northridge XY governs travel and Gorkha XY governs individual work. Peak force, speed, travel and work can occur in different legs and at different times.")
    para("These results cover eight full earthquake pairs in both directions, three coefficients and three property factors. The 432 reduced runs use 96 elastic modes and nonlinear devices. Nineteen half-step checks test numerical sensitivity. M6 has two device levels in each run.")
    doc.add_heading("Why retain 5,200",2)
    sweep=[r for r in _rows(root/"Coefficients.csv") if r["layout"]=="M2"]
    _table(doc,[1.1,1.25,1.25,1.45,1.45],["Cd","Check kN","± mm","Drift %²","Worst %"],
           [[f"{int(r['Cd']):,}",f"{float(r['force_check_kN']):,.1f}",f"{float(r['travel_check_mm']):.2f}",
             f"{float(r['nominal_pct']):.4f}",f"{float(r['worst_pct']):.4f}"] for r in sweep])
    note("² M2 at nominal properties. The largest drift across the property range occurs at 0.85 × Cd under Kobe XY. These are original-step results.")
    para("Increasing Cd to 5,800 reduces nominal M2 drift by only 0.0064 percentage points while adding 279 kN of checked force. Lowering Cd to 4,800 cuts force but increases drift and stroke. Only 5,200 has a completed common Trial 1 building comparison. It remains the baseline for the three matched checks.")
    note("Basis • DamperEnvelope.csv, Coefficients.csv and DamperSources.csv. Screen force uses the larger of measured force and 1.15 × Cd × (1.30 × peak piston speed)^0.4. Screen travel uses 1.30 × peak movement + 10 mm. These are project assumptions.")
    doc.add_page_break()
    doc.add_heading("What the building records establish",1)
    para("M2 Loma Prieta XY covered 4.355 to 9.855 seconds of the record. Its 20 dampers reached 1,818.55 kN peak force and 24.56 mm end-to-end movement. With the project margins the demands are 2,322.73 kN and 41.93 mm. Terminal movement includes series flexibility. Terminal work sign remains unverified.")
    data=[r for r in rows if r["source"]=="P36 NLTHA"]
    doc.add_heading("Earlier P36 building intervals",2)
    _table(doc,[1.12,1.48,1.1,1.58,1.22],["Location","Force driver","Check kN","Travel driver","± mm"],
           [[r["layout"]+"  S"+r["level"],r["force_event"],f"{float(r['force_check_kN']):,.1f}",
             r["terminal_event"],f"{float(r['travel_check_mm']):.2f}"] for r in data])
    note("These 520 leg histories cover 20 distinct intervals. Both M6 rows share the same six intervals. The earlier frame and plate schedule differ from Trial 1. The largest demands remain below the screening limits.")
    para("An older reduced M2 model reached 2,937.78 kN with the original margin. A separate fixed-speed sensitivity at 1.20 × Cd reaches 3,065.51 kN. That exceedance belongs to the earlier structure. The same sensitivity gives 2,758.59 kN for the revised full-record M2 model.")
    doc.add_heading("The three targeted building checks",2)
    para("Kocaeli YX governs storey 13 force in all three revised layouts. The separate runs use the prepared 2.125–7.625 s interval and a 0.0025 s initial step. Member forces are requested at every accepted state to recover simultaneous column moments and beam shear with torsion. No partial peaks enter this report.")
    para("The short window may miss a full-record peak. NBC 105:2025 §9.3.2.3 requires both component orders. Sections 9.3.2.4 and 9.3.3 address time step and response evaluation. This targeted test alone cannot establish compliance. Separate earthquake drivers still matter at the cap, for stroke and for work.")
    note("Sources • Nepal NBC 105:2025 §§9.3.2–9.3.3, printed pp. 46–48. OpenSeesPy ViscousDamper and eleResponse documentation. The review guide links the primary sources. The initial seismic preload is distinct from a gravity-only full dead plus live case.")
    doc.add_page_break()
    doc.add_heading("Member review and remaining evidence",1)
    data=_rows(root/"Reviews.csv")
    assert len(data)==8
    _table(doc,[1.12,1.39,.73,.5,.61,.58,.81,.76],
           ["Trial","Motion","Checks","Over","Refs¹","Gaps","Plate","PMM"],
           [[r[k] for k in ("trial","motion","screens","over","references_above","gaps","plate_NMV","sampled_PMM")] for r in data])
    note("¹ Reference ratios above one. The two Kocaeli rows report column PMM separately and omit a gap count. A dash means unavailable. The eight reviews include other layouts to reconcile Studio. Only M2 here has dampers.")
    doc.add_heading("Why the building remains open",2)
    para("M2 has 23 screens within limits. Its plate shear ratio is 0.27850, yet concurrent axial force, bending and shear reach 1.343425. Column 193 at end J reaches 1.029974 in 276 sampled states. Another 1,973 states lack paired end moments. Dynamic joint response and beam shear with concurrent torsion also need evidence.")
    para("Changing plates at storeys 1, 2 and 6 to 75, 65 and 40 mm gives 0.84414 in M2 under saved forces. Changing columns 193 and 199 to 28Ø36 gives sampled M2 ratios 0.76511 and 0.74361. These alternatives alter stiffness. They are untested in the revised response and remain outside the current models.")
    para("The installed 600 mm walls contain 55 mm plates at storeys 1–5 and 36 mm above. Four short first-storey piers per model have Ø20 at 125 mm versus 150 mm in elastic summaries. The separate gross coupling-beam shear comparison exceeds unity for 68, 60 and 60 members in M2, M4 and M6. Sensitivity checks also flag receiver beams and columns in M4 and M6.")
    note("Common sizes in mm • Typical beams 650 × 1,050, 56 receivers 950 × 1,150, columns 1,300 square, coupling beams 600 × 1,500. M2, M4 and M6 have 0, 36 and 72 remaining CHS 406.4 × 20 braces and 20, 20 and 40 dampers. See Sections.csv for exceptions and Flags.csv for individual comparisons.")
    target=root/"Depth650_Review_51.docx"
    assert not target.exists()
    doc.save(target)


if __name__=="__main__":
    _make(Path(sys.argv[1]))
