"""Produce the Trial 1 member decision note. [REF docs/source/docs/validation/20261230_T1_INTERACTION/note.py.md]"""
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
    p.add_run("TRIAL 1     /     MEMBER INTERACTION                                      30 DEC 2026").font.size=Pt(9)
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
    runs=_rows(root/"ClosedRuns.csv")
    options=_rows(root/"WallOptions.csv")
    cols=_rows(root/"CommonEnds.csv")
    evidence=_rows(root/"Coverage.csv")
    assert len(evidence)==24 and len(options)==24 and len(cols)==48
    def peak(items,key):
        return f"{max(float(item[key]) for item in items):.6f}"
    doc.add_heading("Two changes for the next trial",1)
    para("The M2 Loma Prieta XY interval exceeded the steel plate interaction reference and the sampled interaction reference at column 193. The following changes bring both below one at the saved forces. Keep building starts held. The revised building response is unknown.")
    _table(doc,[1.78,1.58,1.56,1.58],["M2 location","Installed","Candidate","Result"],[
        ["Plate at S1","55 mm","75 mm","1.343425 → 0.844139¹"],
        ["Column 193 J","20Ø36","28Ø36","1.029974 → 0.765114"],
        ["Column 199 J","20Ø36","28Ø36","0.999790 → 0.743605"]])
    note("¹ Whole-wall maximum for the candidate schedule. Inside the 600 mm wall use 75 mm at S1, 65 at S2, 55 at S3–5, 40 at S6 and 36 at S7–25. The steel displaces concrete. Minimum skin thickness is 262.5 mm. Net wall weight increases by 240.52 kN.")
    doc.add_heading("Why the plate needs more than a shear check",2)
    para("At 8.445 s, the base cut of X6_Z0-2.5_X6-8 carried −27,646.94 kN axial force and +11,154.29 kN·m bending in steel. Plate shear was −3,666.27 kN and net concrete shear was −134.98 kN. They sum to −3,801.24 kN within rounding. The link contribution was zero at that instant. The split varies throughout the record.")
    para("Even omitting shear and the strength reduction, the M2 axial and bending reference reached 1.118606. The 276 saved samples gave 1.342414 for the combined check. All 2,249 states gave 1.343425. The higher result is retained.")
    doc.add_heading("Plate options at the same forces",2)
    body=[]
    for name in ("T1","70-60","75-60","80-60","75-65-S6x40"):
        group=[x for x in options if x["option"]==name]
        x=group[0]
        body.append([" / ".join(x[k] for k in ("S1_mm","S2_mm","S6_mm"))]+
                    [peak(group,key) for key in ("ref_345","ref_335","ref_335_plus5pct")]+[f"{float(x['net_added_kN']):.1f}"])
    _table(doc,[1.66,1.18,1.18,1.32,1.16],["S1 / S2 / S6","345 MPa","335 MPa","335 +5%","Net kN"],body)
    note("Maxima span 9,060 accepted states at 375 cuts per state across M0–M3. The model uses 345 MPa. The last sensitivity reduces strength to 335 MPa and raises concurrent actions by 5%. Storey 6 controls 75/60 and 80/60. The proposed schedule leaves little margin in this sensitivity.")
    doc.add_page_break()
    doc.add_heading("Storey 25 columns",1)
    para("Retain the 1,300 mm square M45 section and compare the existing 28Ø36 Fe550 cage at the two matching positions, columns 193 and 199. M0 and M1 also crossed one at column 193. M0 reached 1.028610 at column 199. Both positions need attention even though M2 stopped just below one at 199.")
    body=[]
    for col in ("193","199"):
        for bars in ("20","24","28"):
            group=[x for x in cols if x["column"]==col and x["bars"]==bars]
            body.append([col,bars]+[peak(items,field) for items in ([z for z in group if z["layout"]=="M2"],group)
                                      for field in ("sample_max","upper_bound")])
    _table(doc,[.84,.62,1.23,1.25,1.30,1.26],["ID","Bars","M2 sample","M2 bound","All sample","All bound"],body)
    note("Each sample uses simultaneous axial force and biaxial moments. The upper bound pairs each recorded axial force with absolute end moment envelopes and checks the near-concentric branch. The envelope moments may occur at different times. A bound above one alone cannot establish an exceedance.")
    para("The 24-bar alternative brings column 193 within the bound. At 199 its bound remains above one in M0 and M2. With 28 bars, the maximum bound across the two targeted columns is 0.876872. These calculations keep forces fixed. They do not predict redistribution in a revised frame.")
    doc.add_heading("What the completed intervals show",2)
    _table(doc,[1.47,1.06,.85,.83,1.15,1.14],["Layout","States","Over¹","Refs²","Plate","PMM"],[
        [r["layout"]+" "+r["variant"],r["states"],r["over"]+"/"+r["screens"],r["references_above"],
        f"{float(r['plate']):.5f}",f"{float(r['pmm']):.5f}"] for r in runs])
    note("¹ Numerical screens over one / available screens. ² Reference groups above one include sampled and all-step checks of the same response. The workbook identifies their locations and gaps. M0–M3 cover Loma Prieta XY from 4.355 to 9.855 s. M5 covers Gorkha XY from 41.785 to 49.285 s with separate reinforcement.")
    para("At storey 2, column 1009 I reached 1.02667 in the original M5 and 1.29823 in L5R40. The larger receivers did not clear this check. The storey 25 change addresses a different location. These two M5 results remain separate from the common study.")
    doc.add_page_break()
    doc.add_heading("What is checked in M2, M4 and M6",1)
    def value(r,k):
        return f"{float(r[k]):.5f}" if r[k] else "—"
    lookup={(r["layout"],r["family"]):r for r in evidence}
    body=[]
    for family in ("Beam","Column","Joint","Shear wall","Steel plate","Coupling beam","Brace","FVD"):
        body.append([family]+[value(lookup[k,family],"elastic_max") for k in ("M2","M4","M6")]+
                    [value(lookup["M2",family],"screen_max")])
    _table(doc,[1.58,1.13,1.13,1.13,1.53],["Family","M2 elastic","M4 elastic","M6 elastic","M2 nonlinear"],body)
    note("These maxima use installed assignments. Dashes indicate no separate ratio. M2 has no steel braces. Elastic wall results include the plate. No building interval has been completed for common M4 or M6. The M2 nonlinear column shows numerical screens only.")
    doc.add_heading("Remaining comparisons",2)
    para("M2 has 23 screens within limits, 11 comparisons above one and four gaps. Besides the targeted checks, beam 462 reached 12.2109 times the yield reference, the net concrete stress reference reached 1.64685 and the coupling diagonal reference reached 1.14945. Review yielding and deformation separately. Paired beam and column histories are sampled. Dynamic joint checks and the sign of device work remain open.")
    para("The M6 elastic beam maximum is 0.99661. A separate zero-residual brace sensitivity gives beam ratios of 1.10593 in M4 and 1.10406 in M6. The amplified column sensitivity reaches 1.13416 and 1.21068, respectively. Retain these alongside the primary checks.")
    doc.add_heading("Held test configuration",2)
    para("Retain 650 × 1,050 mm typical beams, 56 receivers at 950 × 1,150 mm, 600 × 1,500 mm coupling beams and CHS 406.4 × 20 mm braces. M2, M4 and M6 retain 0, 36 and 72 braces. The 20, 20 and 40 dampers use Cd 5,200 kN(s/m)⁰·⁴ and α 0.4. Both M6 levels use the same value.")
    para("The 432 separate tests used nonlinear devices with elastic frames. Kocaeli YX governs storey 13 force. A future building check must repeat Loma Prieta XY for direct comparison and verify critical force and stroke records. No queue was released.")
    note("Sources include ClosedChecks.csv, CommonEnds.csv, Coverage.csv and WallOptions.csv. The study assumes common wall motion and ideal transfer. A section reference cannot establish local plate strain or restraint. Numerical research only.")
    doc.core_properties.title="Trial 1 member checks and fixed-force alternatives"
    doc.core_properties.author="OpenSees thesis study"
    doc.save(root/"T1_INTERACTION.docx")


if __name__=="__main__":
    _make(Path(sys.argv[1]))
