"""Produce the three-page Trial 1 damper note. [REF docs/source/docs/validation/20261230_FVD_T1/note.py.md]"""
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
    sizes=_rows(root/"Results/Sizing.csv")
    comp=_rows(root/"Results/Matched.csv")
    panels=_rows(root/"Plate/PlateSummary.csv")
    tests=_rows(root/"MembersFinal/MemberChecks.csv")
    checks={r["key"]:r for r in tests}
    assert len(sizes)==12 and len(tests)==len(checks)==46
    assert all(float(q["Cd"])==5200 and q["status"]=="WITHIN" for q in sizes[:4])
    doc.add_heading("One damper setting for M2, M4 and M6",1)
    p=doc.add_paragraph()
    p.add_run("Retain Cd = 5,200 kN(s/m)⁰·⁴ and α = 0.4 per device. ").bold=True
    p.add_run("Use the same spring stiffness of 362,478.46 kN/m at both M6 levels. This is the recommended numerical setting. Member checks remain open.")
    doc.add_heading("What governed the damper selection",2)
    _table(doc,[.83,1.10,1.34,1.14,1.01,1.08],["Level","Peak kN","Force event","Check kN","Check mm","Drift %"],
        [[r["layout"]+" / "+r["level"],f"{float(r['force_kN']):,.1f}",r["force_kN_motion"],
          f"{float(r['force_check_kN']):,.1f}",f"{float(r['travel_check_mm']):.2f}",f"{float(r['drift_pct']):.4f}"] for r in sizes[:4]])
    note("Each row contains 20 dampers. Check values include the study margins. Drift is the nominal maximum for the entire layout. The two M6 rows share the same building response.")
    para("Kocaeli YX governed the storey 13 force and speed checks in every layout. At the M6 cap truss, Kobe XY gave the largest force. Northridge XY controlled the speed allowance there and piston stroke at all four locations. Gorkha XY governed individual device work.")
    doc.add_heading("What changing Cd buys",2)
    _table(doc,[1.24,1.36,1.31,1.23,1.36],["Cd","Max drift %","Check kN","Spare kN","Check mm"],[
        [f"{int(group[0]['Cd']):,}",f"{max(float(q['drift_pct']) for q in group):.4f}",
         f"{max(float(q['force_check_kN']) for q in group):,.1f}",f"{3000-max(float(q['force_check_kN']) for q in group):,.1f}",
         f"{max(float(q['travel_check_mm']) for q in group):.2f}"] for group in (sizes[4:8],sizes[:4],sizes[8:])])
    para("The 4,800 setting gives the most force reserve and slightly higher drift. Moving from 5,200 to 5,800 improves the worst drift by just 0.0064 percentage points and consumes another 279 kN of reserve. Only 5,200 has a completed damped Trial 1 building interval.")
    note("The study compares force with 3,000 kN and travel with ±125 mm. It takes the larger of simulated force and 1.15 Cd times (1.30 × peak piston speed)⁰·⁴. Travel uses 1.30 times peak stroke plus 10 mm. These are numerical assumptions.")
    note("The 432 full-record tests use 96 elastic frame modes and nonlinear Maxwell devices. Nineteen half-step checks changed peak force by at most 0.0063%. The common building queue remains held.")
    doc.add_page_break()
    doc.add_heading("M2 under Loma Prieta XY",1)
    para("Both nonlinear building runs cover 4.355 to 9.855 seconds of the record. Trial 1 finished with 2,249 accepted states, 375 verified wall cuts and no relaxed steps. The frame and mode count changed together, so the difference cannot be assigned solely to the plate or dampers.")
    _table(doc,[2.57,1.32,1.36,1.25],["Measurement","P36","Trial 1","Change"],
        [[label,f"{float(r['P36']):,.{n}f}",f"{float(r['T1']):,.{n}f}",f"{float(r['change_pct']):+.2f}%"]
         for r,label,n in zip(comp,["Peak force (kN)","End travel (mm)","End speed (m/s)","Total terminal work (kJ)"],[2,2,5,2])])
    note("The project checks use 2,322.73 kN and 41.93 mm, or 77.42% and 33.54% of the limits. End travel includes the series spring. The terminal work sign remains unverified.")
    doc.add_heading("Why the plate reference rose above one",2)
    para("The 276 saved samples gave 1.34241 at 8.455 s. Checking every accepted step gives 1.34342 at 8.445 s at the base of X6_Z0-2.5_X6-8. Seven cuts on six piers crossed one at 244 distinct instants.")
    _table(doc,[2.16,1.43,1.43,1.48],["Concurrent shear","Plate kN","Net RC kN","Total kN"],
           [["Storey 1 at 8.445 s","−3,666.27","−134.98","−3,801.24"]])
    para("At this instant the link contribution was zero. The plate carried 96.45% of shear here. This fraction changes with time and location. Plate axial force was −27,646.94 kN and bending moment was 11,154.29 kN·m. Their interaction terms were 0.67868 and 0.66475. Shear alone reached 0.17890 at that instant and peaked at 0.27850 elsewhere in the history.")
    doc.add_heading("Lower-storey plate sensitivity",2)
    _table(doc,[.88,1.40,1.43,1.41,1.38],["Layout","Installed","S1 70","70/60","335 MPa¹"],
        [[r["layout"]]+[f"{float(r[k]):.5f}" for k in ("peak_ref","S1_70","S1_70_S2_60","S1_70_S2_60_335")] for r in panels])
    note("¹ The 70/60 mm option changes only storeys 1 and 2. The first three checks use 345 MPa. The last repeats 70/60 at 335 MPa. All use saved forces. A new wall would change mass, net concrete, stiffness and load sharing. No alternative was installed.")
    doc.add_page_break()
    doc.add_heading("Which members still need review",1)
    para("All 23 recorded M2 screening entries were within their limits. Eleven comparisons exceeded their references. These include different sampling rates for the same plate check. Four evidence gaps remain. M2 has no steel braces after replacement.")
    _table(doc,[1.30,2.13,3.07],["Member","Numerical screen","Separate comparison or gap"],[
      ["Beam","Shear + torsion 0.77650","Yield reference 12.2109 at beam 462. Check cyclic deformation."],
      ["Column","Shear 0.51988","Axial ratio 1.13388. Sampled PMM 1.02997 at 193, end J."],
      ["Wall","Whole pier 0.61727","Net concrete stress reference 1.64685 at a different cut."],
      ["Steel plate","Shear 0.27850","All-step interaction 1.34342."],
      ["Coupling","Rotation 0.19275","Diagonal reference 1.14945 at beam 833."],
      ["FVD","Force 0.77424, travel 0.33543","Check the work sign convention."],
      ["Joints","No dynamic ratio","Elastic checks cannot close this gap."]])
    para("The column check covers 900 ends at 276 times each. Column 193 at storey 25 exceeded one at five samples. The peak occurred at 9.835 s. Its installed 20Ø36 cage gave 1.02997. Testing 24Ø36 at the same forces gave 0.88109. Column 199 reached 0.99979. There are 1,973 unsampled states per end. The beam histories are also sampled.")
    doc.add_heading("Assignments used in the comparison",2)
    para("Typical beams are 650 × 1,050 mm. The 56 receivers are 950 × 1,150 mm. Columns are 1,300 mm square. Gross 600 mm walls contain 55 mm plates through storey 5 and 36 mm above. Coupling beams are 600 × 1,500 mm. The model assumes full bond, common in-plane motion and rigid nodal transfer.")
    para("M2, M4 and M6 retain 0, 36 and 72 CHS 406.4 × 20 mm braces. The two Studio formats and three IFC files agree on all 188 device and steel legs. M4 and M6 still need matched nonlinear building evidence. M6 elastic beam 517 reached 0.99661.")
    note("The corrected M2 linear source gives beam and column maxima of 0.98672 and 0.59679. The inherited M5 file changed neither the 29,340 nonlinear rows nor the damper records. See LinearAudit.csv, MemberChecks.csv and the indexed model hashes. Numerical research only.")
    doc.core_properties.title="Trial 1 damper sizing and M2 wall check"
    doc.core_properties.author="OpenSees thesis study"
    doc.save(root/"FVD_T1.docx")


if __name__=="__main__":
    _make(Path(sys.argv[1]))
