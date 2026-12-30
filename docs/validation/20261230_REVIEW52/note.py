"""Write the saved-history sizing report. [REF docs/source/docs/validation/20261230_REVIEW52/note.py.md]"""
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
    p.add_run("DAMPED OUTRIGGER STUDY     /     M0 TO M6   /   REVIEW 52                    30 DEC 2026").font.size=Pt(9)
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

    levels=_rows(root/"WallLevels52.csv")
    gorkha=_rows(root/"Gorkha52.csv")
    base=_rows(root/"BaseOptions52.csv")
    summaries=_rows(root/"Reviewed52.csv")
    fvd=_rows(Path.cwd()/"REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_51/DamperEnvelope.csv")[:4]
    assert len(levels)==25 and len(gorkha)==3 and len(base)==54 and len(summaries)==9
    assert sum(int(r['states']) for r in summaries)==23972 and all(r['source']=='T1 full' for r in fvd)
    def v(r,k,d=5):
        return f"{float(r[k]):,.{d}f}"
    def section(text):
        doc.add_page_break()
        doc.add_heading(text,1)
    doc.add_heading("Damped outriggers and cap truss",1)
    para("Keep the common Trial 1 dimensions for comparison. The saved results support one damper coefficient at both levels. They do not establish that every member passes. Plate and column alternatives below use existing actions. No new analysis ran and no model assignment changed.")
    doc.add_heading("Common frame and device schedule",2)
    _table(doc,[1.38,2.18,2.94],["Family","Model input, mm","Decision from the evidence"],[
        ["Typical beam","650 × 1,050","Keep through storey 24 where assigned."],
        ["Receivers","950 × 1,150","28 each at S13 and S25. Keep both."],
        ["Columns","1,300 × 1,300","Lower storeys remain open. See page 3."],
        ["Wall","600 gross, including steel","Use net concrete and signed shear shares."],
        ["Plate","55 S1–5, 36 S6–25","Combined action exceeds unity. Page 3 gives the fixed-force alternative."],
        ["Coupling beam","600 × 1,500, clear 2,000","Check diagonal shear independently of hinge rotation."],
        ["Braces","CHS 406.4 × 20","Retain as the comparison case. A 21 mm wall did not clear M5 compression."],
        ["Dampers","20 devices per active level","Cd 5,200, α 0.4. Compare each leg to 3,000 kN and ±125 mm."]])
    doc.add_heading("Which results count",2)
    para("The inventory contains 48 earlier P36 windows and nine revised building windows. Two M6 axial stiffness sensitivities are separate. The three interrupted Kocaeli YX checks for M2, M4 and M6 have no completion receipts. Their progress values are excluded from every design comparison.")
    para("Of 923 earlier numerical screens, the M5 Gorkha XY whole-pier shear check reached 1.05182. The nine revised windows had 180 screens within their project limits. They also contain 104 references above unity, two separately reported Kocaeli column flags and 22 recorded gaps. The two Kocaeli reviews did not report a gap count.")
    note("Research scope • M45 concrete, Fe550 reinforcement, 32 physical supports. Wall mesh restraints remain part of the numerical model. No full-suite compliance or construction release is implied.")

    section("Beams and brace demand")
    para("The common reinforcement schedule contains 1,778 zones on 750 beam positions. The seven layouts give 12,446 elastic comparisons. The largest uses below are the maxima over layouts. Beam coordinates and cases are in BeamLevels.csv.")
    _table(doc,[.88,2.92,1.77,.93],["Storey","Count × width/depth in mm","Governing zone","Use"],[
        ["12","10 × 1100/1150, 10 × 650/1050, 8 × 900/1150, 2 × 800/1050","M2 · 312 start","0.92239"],
        ["13","28 × 950/1150, 2 × 900/1150","M2 · 1110 end","0.98672"],
        ["14–24","30 × 650/1050 per storey","M2 · 310 start, S14","0.94374"],
        ["25","28 × 950/1150, 2 × 650/1050","M6 · 517 end","0.99661"]])
    para("S13 is governed by bending and S25 by links. S23 and S24 still reach 0.90039 and 0.89257. A smaller section would change stiffness, reinforcement fit and force distribution. These results provide no verified upper-storey reduction.")
    doc.add_heading("What the two brace thicknesses change",2)
    para("For 36 receivers, a 4,700 mm clear span gives a 1,175 mm depth limit under NBC 105 Annex A §4.1.1(c). The 1,150 mm depth leaves 25 mm. At the assumed 30% residual brace compression, link use was 0.98622 with 20 mm tubes. At 21 mm it rose to 1.03764 before 74 zones on 26 cap beams were tightened to 75 mm pitch, then fell to 0.98758.")
    para("AISC 341 §F2.3 supplies a supplementary post-buckling comparison. Its 30% value is a ceiling. With zero residual compression and the same installed links, all 56 receiver positions exceed the comparison for each thickness. This sensitivity differs from the layout-specific frame checks.")
    _table(doc,[1.4,1.07,1.42,1.23,1.38],["M5 Gorkha","Y drift %","CHS comp.","Plate ref.","Column PMM"],
        [[r["variant"],f"{100*float(r['drift_y']):.5f}",v(r,"compression_ref"),v(r,"plate_ref"),v(r,"pmm")] for r in gorkha])
    note("The interval spans 41.785–49.285 s. The three M5 models differ in reinforcement or dimensions. B21 has no FVD. Its 3,128 saved states include the initial state. No convergence tolerance was relaxed. Thirteen of 56 receiver beams exceeded the bar-yield reference, which warrants a deformation check.")

    section("Plate sharing and column alternatives")
    para("The plate and concrete share motion in the model. Signed plate, concrete and link shear sum to total shear within 2 × 10⁻¹¹ kN at the 375 cuts over 23,972 saved states. At the B21 governing pier on S6 the plate carried 41.21% and concrete 58.79%. At the S1 peak-shear cuts the steel share ranged from 56.39% to 64.31%. A single percentage would misstate demand.")
    doc.add_heading("Plate thickness at fixed simultaneous forces",2)
    _table(doc,[.86,1,1.09,1.08,1.22,1.25],["Storey","Old mm","Old ref.","New mm","New ref.","Stress ref."],
        [[r["storey"],v(r,"installed_mm",0),v(r,"ref"),v(r,"grid_mm",0),v(r,"grid_ref"),v(r,"grid_stress")] for r in levels[:7]]+
        [["8–25","36",f"{max(float(x['ref']) for x in levels[7:]):.5f}","36",f"{max(float(x['grid_ref']) for x in levels[7:]):.5f}",f"{max(float(x['grid_stress']) for x in levels[7:]):.5f}"]])
    para("The largest installed interaction is 1.64333 in M5 L5R40 Kocaeli XY. A uniform 55 mm plate leaves S1–3 unchanged. The previous 75/65/40 option at S1/S2/S6 still reaches 1.08356 at S3. The new option rounds up to 5 mm while retaining existing thickness elsewhere. The stress case uses 335 MPa with 5% higher actions, against 345 MPa nominal. Neither assumption verifies a material grade.")
    para("Keep the gross width at 600 mm. The steel replaces concrete once. The fixed-force comparison does not include changes to mass, cracking, composite load sharing or coupling demand. AISC 341 §H6 supplies context for encased walls. Equivalence to its complete wall system has not been established.")
    doc.add_heading("Columns at the saved forces",2)
    para("Across 2,595,600 simultaneous column samples, 195 exceeded unity. The 28Ø36 option at columns 193 and 199 gives conservative bounds 0.81558 and 0.87687. In M5, even the largest 1,300 mm cage leaves column ends 240, 985 and 1010 above unity in at least one interval.")
    note("At S1, a 1,700 mm square with 12Ø36 + 44Ø40 gave sampled PMM 0.65460, bound 0.93320 and axial reference 0.95239. The 0.40 fck Ag reference flags 121 positions on S1–12. At S12 the L5R40 envelope implies 1,400.52 mm, while the common beam span permits 1,400 mm. These are different frames. No taper is approved.")

    section("Damper choice and remaining checks")
    para("Retain one Maxwell model per active leg with Cd = 5,200 kN·(s/m)^0.4, α = 0.4 and K = 362,478.46 kN/m. M2 and M4 each have 20 legs at S13. M6 has 20 at S13 and 20 at S25. Retained CHS counts are 0, 36 and 72 respectively.")
    _table(doc,[1.1,1.27,1.16,1.23,1.74],["Layout","Force kN","Travel mm","Work kJ","Force driver"],
       [[r['layout']+' / S'+r['level'],v(r,'force_check_kN',2),v(r,'travel_check_mm',2),v(r,'work_kJ',2),r['force_event']]for r in fvd])
    para("The 96-mode study contains 432 full-motion reduced runs and 19 time-step refinements. The table uses checked force and one-sided travel. Northridge XY governs piston travel and Gorkha XY governs individual work. M2 at Cd 5,800 raised checked force to 2,922.94 kN for about 0.46 mm less travel. A legacy M2 fixed-speed sensitivity at 1.20 reached 3,065.51 kN.")
    para("The M2 common Loma Prieta XY building window reached 2,322.73 kN and 41.93 mm with margins, versus earlier P36 building maxima of 2,684.40 kN and 48.89 mm. Terminal travel includes the spring. M2 used 276 paired member samples over 2,249 states. No completed common M4 or M6 building window supports a final decision.")
    doc.add_heading("Why acceptance remains open",2)
    para("The M2 coupling hinge screen was 0.19275 while the diagonal shear reference was 1.14945. The separate elastic gross-depth shear comparison flags 68, 60 and 60 coupling beams in M2, M4 and M6. Dynamic joint results and some simultaneous actions between samples are unavailable. Four short S1 piers per layout have Ø20 at 125 mm installed versus 150 mm in the elastic summary.")
    note("NBC 105:2025 §§9.3.2–9.3.3 and Annex A govern the record and member review. AISC 341-22 §§F2.3 and H6, PEER TBI 2017 §4.6.5.7 and NIST GCR 11-917-11 provide supplementary checks. OpenSeesPy ViscousDamper and eleResponse document the constitutive model and queries. See the Review 52 guide for links, formulae and limits.")
    note("Records • Windows.csv gives identity and coverage. The workbook separates the models. Studio and IFC exchanges carry the tested geometry only. No new trial, changed queue control or live BIM edit was made.")
    doc.save(root/'Depth650_Review_52.docx')


if __name__=='__main__':
    _make(Path(sys.argv[1]))
