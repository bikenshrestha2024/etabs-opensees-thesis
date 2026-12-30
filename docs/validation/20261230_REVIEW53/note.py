"""Produce the damped layout review. [REF docs/source/docs/validation/20261230_REVIEW53/note.py.md]"""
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
    p.add_run("DAMPED OUTRIGGER STUDY     /     M0 TO M6   /   REVIEW 53                    30 DEC 2026").font.size=Pt(9)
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

    doc.add_heading("Member sizing within the project limits",1)
    para("Use 1,400 mm as the largest column side and Ø40 as the largest longitudinal bar. Drop the 1,700 mm alternative. The following schedule compares options at saved forces. The installed models remain unchanged.")
    doc.add_heading("Column options at M45",2)
    _table(doc,[1,1.65,1.1,1.1,1.65],["Storeys","Square section","Bars","Tie legs¹","Governing PMM"],[
        ["1–12","1,400 mm","56Ø40","8","0.83581"],
        ["13–14","1,300 mm","40Ø40","11","0.98134"],
        ["15–25","1,300 mm","24Ø40","7","0.92048"]])
    note("¹ Ø16 at 75 mm in the comparison. Leg counts apply per checked direction. Steel fractions are 3.59%, 2.97% and 1.78%. The steel-only shear use reaches 0.49207 with the section stress cap. Ties provide shear resistance and confinement. The longitudinal steel carries axial force and bending.")
    para("At S25, 24Ø40 gives conservative interaction ratios of 0.78028 for column 193 and 0.84085 for 199. The corresponding 28Ø36 bounds were 0.81558 and 0.87687. The S25 cage cannot be extended through the outrigger transition at S13–14.")
    doc.add_heading("What changes at the base",2)
    para("For each option, the check aligns 431,496 support states from 18 base columns in nine intervals. It accounts for the nodal gravity lump. With 56Ø40 in 1,400 mm, column 985 controls at 0.83581 in M5 Kocaeli XY. The upper-end bound is 0.82647. Increasing to 60Ø40 reduces these to 0.77543 and 0.80288 but leaves less clear space.")
    para("The largest compression is 49,543 kN in column 1010 under M5 Gorkha XY. At 1,400 mm, the supplementary gross stress ratio is 1.40429 at S1 and 1.00074 at S12. This test is independent of bar count. The S1 denominator would need 63.19 MPa concrete. Using 65 MPa only there gives 0.97220. No M65 response, taper, splice or joint check is claimed.")
    note("Basis • NBC 105:2025 Annex A §§2 and 4.2–4.3. The 0.08 fck threshold concerns applicability. The separate project gross comparison uses 0.40 fck. See ColumnBounds53, ColumnTies53 and ColumnStrength53.")
    doc.add_page_break()
    doc.add_heading("Brace diameter and receiver force",1)
    para("B21 governs the 41 braced intervals. Its maxima are 8,953 kN in tension and 8,568 kN in compression. Compare outside diameter at the same 21 mm wall before changing both dimensions.")
    _table(doc,[1.65,1,1,1.25,1.6],["CHS, mm","T ratio","C ratio","D/t","Decision"],[
        ["406.4 × 21","1.12263","1.19693","19.35","Over both"],
        ["457 × 21","0.992","1.032","21.76","Over in C"],
        ["482.6 × 21","0.93731","0.96532","22.98","Candidate"],
        ["457 × 22","0.94942","0.98789","20.77","Alternative"]])
    note("The conditional tube slenderness comparison uses D/t ≤ 24.58. T and C use the project design references. See BraceOptions53 for all 27 combinations and the separate KL/r check.")
    doc.add_heading("What the receivers must carry",2)
    para("For the 482.6 mm candidate, compare 1,100 × 1,150 mm at S13 and S25. The 56-beam schedule uses 12Ø32 on each end face and at midspan top, 18Ø32 at midspan bottom and six Ø16 legs at 75 mm. At 1,400 mm columns the short spans have no depth margin under the quarter-span check.")
    _table(doc,[1.4,1.2,1.3,1.3,1.3],["Residual C","Down, kN","Horiz., kN","1,300 col.","1,400 col."],[
        ["30%","7,216","10,579","0.93901","0.94735"],
        ["0%","10,308","8,138","1.31788","1.32980"]])
    para("Shear with torsion controls at S13 beam 303, middle zone. Unity requires at least 25.17% or 25.87% residual compression. The 30% assumption in the AISC mechanism is a ceiling. All 56 original B21 receivers exceed the comparison with the larger brace even at 30%. No section within the project grid clears the zero-residual case.")
    para("The largest saved simultaneous downward pull in B21 was 2,651 kN on beam 287. That response used the original braces. The mechanism uses expected strength. Horizontal force distribution remains open because the saved elastic receiver cases have zero axial force.")
    note("Basis • NBC 105:2025 Annex B §6 and supplementary ANSI/AISC 341-22 §F2.3(b). The steel-frame comparisons do not establish the hybrid system classification or replace capacity checks for adjacent RC members.")

    doc.add_page_break()
    doc.add_heading("Coupling beams at the wall openings",1)
    para("Keep the measured rotation. M2 Loma Prieta XY, opening 833 at S15, reached 0.006755 rad against a plateau reference of 0.035047 rad. The ratio is 0.19275. The largest turn ratio in the saved histories is 0.42090 in M5 Chi-Chi XY. No change to hinge capacity or pinching is justified by these values.")
    doc.add_heading("Why the shear ratio exceeds one",2)
    para("The S15 section has 8Ø36 per diagonal at 26.565° and Fe550. The saved 4,005.906 kN is 1.000019 times the model yield force. NBC Annex A §5.5.2 uses 1.74 fy Asd sin α, giving a 3,485.072 kN design comparison. Dividing gives 1.14945. A nonlinear force at yield is a different quantity from factored design shear.")
    para("At the same angle the pure shear calculation needs 9,360 mm² per diagonal, or 10Ø36 by area. Area alone misses combined demand. The synchronized sample ratio reaches 1.23446 at 833 and 1.47899 at opening 715, S8. Increasing bars inside the original depth still gives 1.27077 across the 57 principal intervals.")
    doc.add_heading("Bar layout sensitivity with widened jambs",2)
    _table(doc,[1,1,1.95,1.05,1.5],["Storeys","D, mm","Each diagonal","Angle","Design kN"],[
        ["1–10","1,800","2 × 12Ø32","25.0°","7,097"],
        ["11–17","1,700","2 × 12Ø28","24.6°","5,352"],
        ["18–24","1,500","2 × 12Ø28","19.0°","4,186"],
        ["25","1,600","1 × 12Ø32","12.5°","1,817"]])
    note("Fe500, Ø20 hoops at 75 mm around each group. Anchorage projections use 1.5 development lengths, 1,728 mm for Ø32 or 1,512 mm for Ø28. These groups require local widening. The sampled ratio reaches 0.96022.")
    para("At 600 mm width the deeper Ø36 option gives 0.93572 but needs very tight Ø12 links at 32 mm. The supplementary shear ratio is at least 1.81762. At 1,150 mm width, even the wider layout needs 1,707 mm effective depth at S5. A gross-depth check cannot establish that. Keep the 600 mm jambs unchanged and leave RC coupling open.")
    note("See CouplingPitch and CouplingElastic. The 2 MPa comparison uses the IS 16700:2023 base edition §8.5.8, subject to verification of Amendment 1 of 2025. It is supplementary to the Nepal basis.")
    doc.add_page_break()
    doc.add_heading("What a hinged brace represents",1)
    para("Keep the bending releases for the present idealized comparison. The corotational model uses two fibre elements, Steel02, a bow of L/1,000 and K = 1. The end links transmit translation and restrain torsion at the foot. The two transverse rotations are free. A pin permits internal bending as the tube buckles.")
    _table(doc,[2.05,1.2,1.45,1.8],["Recorded set","Legs","Foot, kNm","Middle, kNm"],[
        ["B21 Gorkha XY","112","0.03071","571.76"],
        ["Seven intervals","636","0.05840","660.07"]])
    note("Component extrema come from separate states. Local J of the first half matches the middle section. The physical upper end lacks its own saved local-force record. These small foot moments describe the model, not measured joint stiffness.")
    doc.add_heading("Evidence on restraint",2)
    para("Jnaid’s OpenSees study of steel outrigger buildings uses Steel02 diagonals and refers back to a model with rotational springs at gussets. Lin and Takeuchi pin vertical buckling-restrained braces between the truss tip and perimeter column while retaining moment transfer at the core. Their device differs from an ordinary CHS diagonal.")
    para("A pin is a useful limiting case. A comparison with finite rotational stiffness is needed to assess the effect of actual restraint. Neither a truss substitution nor an assumed fixed end can justify a lower compression ratio. The present check omits tube fracture and local buckling.")
    doc.add_heading("Scope and model handoff",2)
    para("The review uses 48 older P36 intervals, nine revised intervals and two separate M6 stiffness sensitivities. Three interrupted Kocaeli checks are excluded. No new analysis was run. M4 and M6 still lack a completed matching common building history.")
    para("Keep the 650 × 1,050 mm typical beams, the S12 transition and the 600 mm gross wall for reference. The installed 55/36 mm plate arrangement has a peak combined reference of 1.64333. The graduated option is a fixed-force comparison. Retain Cd 5,200 kN(s/m)^0.4 and α 0.4 at both levels for comparison.")
    note("Sources53 gives the study links. Exchange53 relates the indexed Studio and IFC files to member decisions. Select coupling openings by location and storey. Frame beam 833 is a separate object. Candidate assignments have no revised building response.")
    doc.save(root/'Depth650_Review_53.docx')


if __name__=='__main__':
    _make(Path(sys.argv[1]))
