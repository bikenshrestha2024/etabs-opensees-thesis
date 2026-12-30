"""Produce the damped layout review. [REF docs/source/docs/validation/20261230_REVIEW55/note.py.md]"""

import csv
import sys
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


def _rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _table(doc, widths, labels, body):
    table = doc.add_table(rows=0, cols=len(widths))
    table.autofit = False
    for c, w in zip(table.columns, widths):
        c.width = Inches(w)
    for i, r in enumerate([labels] + body):
        row = table.add_row()
        if i == 0:
            row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for j, (cell, value, w) in enumerate(zip(row.cells, r, widths, strict=True)):
            cell.width = Inches(w)
            fill = OxmlElement("w:shd")
            fill.set(
                qn("w:fill"), "233B50" if i == 0 else "E9F1F5" if i % 2 else "F6F8FA"
            )
            cell._tc.get_or_add_tcPr().append(fill)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1
            p.alignment = 0 if j == 0 or (i and not value[0].isnumeric()) else 2
            run = p.add_run(value)
            run.bold = i == 0
            run.font.size = Pt(10.5)
            if not i:
                run.font.color.rgb = RGBColor.from_string("FFFFFF")


def _make(root):
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Cambria"
    normal.font.size = Pt(11.5)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.1
    for key, size in [("Heading 1", 18), ("Heading 2", 14)]:
        h = doc.styles[key]
        h.font.name = "Times New Roman"
        h.font.size = Pt(size)
        h.font.color.rgb = RGBColor.from_string("111111")
        h.paragraph_format.space_before = Pt(7)
        h.paragraph_format.space_after = Pt(5)
    sec = doc.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11)
    sec.top_margin = sec.left_margin = sec.bottom_margin = sec.right_margin = Inches(1)
    p = sec.header.paragraphs[0]
    p.add_run(
        "DAMPED OUTRIGGER STUDY     /     M0 TO M6                                  REVIEW 55"
    ).font.size = Pt(9)
    p = sec.footer.paragraphs[0]
    p.alignment = 1
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    p._p.append(field)

    def para(s):
        doc.add_paragraph(s)

    def note(s):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(4)
        p.add_run(s).font.size = Pt(10.5)

    def page(title):
        doc.add_page_break()
        doc.add_heading(title, 1)

    def fig(name, caption):
        doc.add_picture(str(root / "art" / (name + ".png")), width=Inches(6.48))
        note(caption)

    doc.add_heading("Can the wall take the coupling force?", 1)
    para(
        "Hold the revised assignment. A continuous steel header inside the 600 mm wall can carry the recorded in-plane forces in the assumed stress field. The same 1,920 mm jamb cannot yet be credited with developing the yielding force. The diagonal RC alternative also falls short at the base."
    )
    _table(
        doc,
        [1.32, 2.48, 2.7],
        ["Member", "Candidate or constraint", "Result at saved actions"],
        [
            [
                "Main beams",
                "650 × 1,050 typical. Width below depth. Depth ≤ 1,200 mm.",
                "694 ordinary beams within the screen after seven widenings. Peak 0.99934.",
            ],
            [
                "Receivers",
                "56 positions at storeys 13 and 25.",
                "All RC options selected for these positions exceed the zero residual comparison. Steel box remains separate.",
            ],
            [
                "Columns",
                "1,400 square through S12. 1,300 square above.",
                "Peak gross compression 0.95409 with allowances. Largest transverse ratio 0.90416.",
            ],
            [
                "Wall and plate",
                "600 mm gross. Continuous central plate. Two RC leaves.",
                "Ideal composite ratio 0.75245. Recorded RC shear ratio 1.46863.",
            ],
            [
                "Coupling",
                "2,000 mm span. Depth 1,500 to 2,000 mm.",
                "No 1,200 mm cap here. Neither route establishes joint capacity.",
            ],
            [
                "Braces and FVD",
                "CHS 482.6 × 21 option. Cd 5,200 and α 0.4 at both levels.",
                "Same damper setting. Revised load path has no matching building history.",
            ],
        ],
    )
    doc.add_heading("Evidence used", 2)
    para(
        "The coupling review covers 48 earlier P36 intervals, nine revised intervals and two EA1 sensitivities. The nine revised intervals supply the detailed wall and frame checks. The existing T1 elastic combinations provide a separate comparison. No new trial ran."
    )
    note(
        "The ratios compare demand with a specified resistance or reference. A value below one covers only that calculation. Changes in stiffness, weight, load sharing and member actions remain unmeasured. This is a research comparison for OpenSeesPy."
    )
    page("Diagonal RC within the wall")
    para(
        "The 2,000 mm span and the 1,920 mm embedment allowance are different lengths. Each 2 m outer pier leaves 40 mm at each end of the transfer zone. Opposing links share the 4 m central pier in equal halves."
    )
    para(
        "On the original M45 basis, 600 of 700 opening and layout pairs trigger NBC 105 Annex A §5.5. The RC comparison assigns the shear, bending and axial action to the diagonals. Extra hoops confine the cage. They receive no additional credit for that shear."
    )
    doc.add_heading("First storey at 2,000 mm depth with original wall trim", 2)
    _table(
        doc,
        [3.06, 1.72, 1.72],
        ["Each diagonal group", "55 mm plate", "145 mm plate"],
        [
            ["Outer space for each cage", "130.5 mm", "85.5 mm"],
            ["Bars per group", "24Ø32", "38Ø20"],
            ["Hoop and pitch", "Ø10 at 35 mm", "Ø8 at 35 mm"],
            ["Core pitch limit used", "32.63 mm", "21.38 mm"],
            ["Projected spare length", "10.4 mm", "659.7 mm"],
            ["Simultaneous sampled ratio", "0.95608", "1.88336"],
            ["Independent member bound", "1.00216", "1.96537"],
            ["Storey envelope", "1.00371", "1.96851"],
        ],
    )
    para(
        "Neither layout clears the tighter pitch criterion. Offsetting the diagonals to opposite sides of the plate also produces a transverse couple. With 145 mm steel this reaches about 2,356 kN·m against a 291 kN·m side-steel reference."
    )
    para(
        "M0 Loma Prieta XY, beam 722 at 8.455 s, recorded 5,100.58 kN shear with 1,965.55 kN axial magnitude. Even an optimistic geometry without trim or bending gives 1.11046 at the thick plate. With original trim and the heavier plate, the first ten storeys exceed the in-plane envelope."
    )
    para(
        "With the revised wall bars and hoops, only 75.5 mm remains per group at the base. Even the narrowest tested two-column packet needs 81 mm. No revised cage clears the tighter pitch and width checks together."
    )
    note(
        "The Fe550 development sensitivity is 59.4 bar diameters, extrapolated from Fe500 in Table 4.3. This is not a tabulated Fe550 length. Increasing depth from 1,500 to 2,000 mm reduces the minimum nominal vertical opening from 2,300 to 1,800 mm."
    )
    page("An integral steel header")
    para(
        "The alternative keeps one central plate. The 1,300 mm high horizontal steel strip meets the wall plate in its own plane. It replaces the overlapping steel. No RC shear strength or concrete bearing is added to the steel result."
    )
    _table(
        doc,
        [1.66, 1.19, 1.93, 1.72],
        ["Storeys", "Span steel", "Stress bound, mm", "End zone, mm"],
        [
            [
                label,
                str(t) + " mm",
                f"{max(float(x['required_mm']) for x in _rows(root / 'HeaderLevels55.csv') if int(x['header_mm']) == t):.2f}",
                zone,
            ]
            for label, t, zone in [
                ("1–10", 90, "90 to 145"),
                ("11–17", 75, "75"),
                ("18–22", 60, "60"),
                ("23–25", 40, "40"),
            ]
        ],
    )
    fig(
        "header",
        "Figure 1. The dashed line marks unity. The yielding cases assume steel double curvature. They describe a potential strength demand, not yielding observed in the recorded RC header.",
    )
    para(
        "The peak saved ratio is 0.94272 at S6. The isolated receiving-edge traction reaches 0.77838. The assumed elastic field at steel yield exceeds the target at every storey, even using an exact corner lower bound. The receiving wall already has its own axial, bending and shear stresses."
    )
    para(
        "Reducing the strip to 60, 50, 40 and 30 mm in the same bands gives 0.98487 for plastic section strength. The calculated jamb thickness reaches 152.37 mm at the basic steel mechanism, 188.55 mm with amplification and 247.75 mm when chord action is also included. The wall cage study extends only to 145 mm."
    )
    note(
        "The 1,920 mm field passes forces to both edges, except at the roof where the lower edge alone takes them. Edge equilibrium, restraint, transitions and net RC losses still need verification for the combined system."
    )
    page("Other transfer paths and confinement")
    para(
        "A conventional embedded steel link bears on concrete. Even an ideal 600 mm flange in M45 provides 6,316 kN against a 6,858 kN expected-force comparison. This gives 2,038 mm embedment versus 1,920 mm available, before reserving any room for the vertical plate."
    )
    _table(
        doc,
        [2.04, 1.65, 2.81],
        ["Alternative", "Calculation", "Remaining conflict"],
        [
            [
                "Higher wall grades",
                "M70 / M65 / M45",
                "At 10 levels even the full net width falls short. Reserving T1 edge space leaves 22 levels short.",
            ],
            [
                "Twin encased links",
                "6,046 kN section",
                "Expected pair load 8,423 to 8,800 kN exceeds bearing.",
            ],
            [
                "Direct steel posts",
                "T135 0.96385 and N15b 0.98143",
                "These are link section ratios. The existing wall cages leave no continuous route to the posts.",
            ],
        ],
    )
    doc.add_heading("Reinforcement in the 600 × 1,500 mm option", 2)
    para(
        "Each leaf has its own closed Ø16 stirrup at 75 mm pitch, starting 50 mm from the face. Use two layers of two Ø25 bars per leaf at both top and bottom in the clear-span comparison. Combined steel at each chord is 3,927 mm². Nine Ø16 intermediate bars on each long face of each leaf give 126.3 mm vertical pitch."
    )
    para(
        "The minimum calculated gap between the two chord bars is 65.5 mm. The layout reserves 40 mm cover to the outer link. Neither links nor cross ties pierce the wall plate. Chord anchorage, opening trim and bends through the confined jamb remain unresolved. The assumed strip adds about 1,717 kN net of displaced concrete, before rebar changes."
    )
    note(
        "Lam and colleagues give a preliminary plate anchorage correlation. It suggests 1,387 mm for this span and depth. Their plate range and transfer details differ. The estimate cannot validate the thick continuous steel header or replace the expected-strength check."
    )
    page("Wall interaction and load sharing")
    para(
        "The revised profile replaces concrete within the 600 mm gross width. Each of the two leaves has Fe550 Ø22 vertical bars at 100 mm and Ø20 horizontal bars at 75 mm. The boundary length is 20% of the pier length at each end."
    )
    _table(
        doc,
        [1.5, 1.75, 1.65, 1.6],
        ["Storeys", "Centre plate", "Concrete", "Leaf width"],
        [
            ["1", "145 mm", "M70", "227.5 mm"],
            ["2", "110 mm", "M70", "245 mm"],
            ["3", "75 mm", "M70", "262.5 mm"],
            ["4–5", "55 mm", "M70", "272.5 mm"],
            ["6–12", "45 mm", "M65", "277.5 mm"],
            ["13–14", "45 mm", "M45", "277.5 mm"],
            ["15–25", "36 mm", "M45", "282 mm"],
        ],
    )
    fig(
        "walls",
        "Figure 2. The nine revised intervals supply 3,375 cut histories. Ideal interaction uses total concurrent actions. The red series retains the recorded concrete share.",
    )
    para(
        "The adverse steel ratio is 0.97564. The ideal composite end ratio reaches 0.97976 with allowances. Keeping the recorded RC split leaves 181 shear, 22 axial–moment and 167 end flags. The respective peaks are 1.46863, 1.23400 and 1.75885. M2 Loma Prieta XY governs RC shear at S2 and 8.365 s."
    )
    note(
        "The largest required shear shift is 4,219 kN. End zones have 16, 32 or 48 Ø22 per end for 2, 4 or 6 m piers. Separate Ø20 hoops at 50 mm leave 30 mm vertical gap. The prismatic wall steel change adds about 1,737 kN. These figures exclude any new header force redistribution."
    )
    page("Main beams, receivers and columns")
    para(
        "The 1,200 mm cap applies to main beams including receivers. The new RC schedule stays at or below 1,150 mm and keeps width below depth. The 1,500 mm coupling baseline remains separate."
    )
    _table(
        doc,
        [1.71, 1.83, 2.96],
        ["Group", "Width × depth", "Member schedule in mm"],
        [
            [
                "Typical",
                "650 × 1,050",
                "668 ordinary beams. Retain the smaller transition groups in the workbook.",
            ],
            ["S7 to S9", "675 × 1,050", "S7 IDs 650 and 736, S8 ID 649, S9 ID 648."],
            [
                "S12",
                "1,125 × 1,150",
                "IDs 296, 332 and 396. Seven other beams stay at 1,100 × 1,150.",
            ],
            [
                "S13 and S25",
                "950 × 1,150 box",
                "Steel alternative only. 90 mm flanges and 60 mm webs. Zero residual ratio 0.93323.",
            ],
        ],
    )
    para(
        "The RC beams have 4Ø16 per side, first link within 50 mm and Ø12 to Ø20 links at 75 or 100 mm. Use the member-specific 4 to 9 leg arrangements. The smallest assumed gap is 25.81 mm. Beam 389 at S11 reaches 0.99934. Eighteen ordinary beams exceed 0.98, so an upper-storey reduction lacks reserve."
    )
    para(
        "With CHS 406.4 × 20 and 30% retained compression the RC receiver peak is 0.98247. With CHS 482.6 × 21 and zero compression credit all 56 exceed the comparison. Beam 423 reaches 1.73739 in pull flexure and beam 522 reaches 1.61708 in shear with torsion. Both the brace and compression assumption changed."
    )
    _table(
        doc,
        [1.28, 1.66, 1.43, 1.02, 1.11],
        ["Storeys", "Side / grade", "Fe550", "Axial", "P–M–M"],
        [
            ["1–5", "1,400 / M70", "56Ø40", "0.95409", "0.80843"],
            ["6–12", "1,400 / M65", "56Ø40", "0.91436", "0.83675"],
            ["13–14", "1,300 / M45", "52Ø40", "0.85896", "0.94555"],
            ["15–25", "1,300 / M45", "28Ø40", "0.70785", "0.90922"],
        ],
    )
    note(
        "Column axial and biaxial ratios retain the Review 54 assumptions. The transverse update uses Ø16 ties at 75 mm with eight credited legs each way, supplemental restraints and 40 mm cover. It does not include the replacement steel joint reactions."
    )
    page("Interpretation and source trail")
    doc.add_heading("What can be used now", 2)
    para(
        "Use the schedules to compare alternatives. Retain the existing analysis files. The original models use their original materials, cages and hinges. The archived nonlinear plots and their 600 traces are in Review 54. No output curve in that archive represents the revised steel header or stronger concrete."
    )
    para(
        "The common damper setting remains Cd 5,200 kN(s/m)^0.4, α 0.4 and K 362,478 kN/m. M2 and M4 have 20 devices each and M6 has 40, split evenly across S13 and S25. The tube option has saved tension and compression ratios of 0.93731 and 0.96532. No revised M4 or M6 building result verifies this combination."
    )
    doc.add_heading("Assumptions and limits", 2)
    para(
        "All proposed reinforcing bars including links are Fe550, at most Ø40. Structural plates and tubes have their own strengths. The revised wall and frame limit transverse steel credit to 415 MPa. The original trim cases use 550 MPa as an optimistic confinement comparison. Verify ductility for the actual reinforcement. The 40 mm clear cover and 20 mm aggregate are study assumptions. Exposure, fire rating, tolerances, hook bends and placement can require more room."
    )
    para(
        "The 59 archived coupling intervals contain 17,909 sample times for 100 beams. The independent envelopes guard against peaks between samples. A separate 46,200 face records cover 33 T1 combinations for each of seven layouts. Quantities from different windows are only combined as bounds."
    )
    doc.add_heading("Sources and files", 2)
    note(
        "NBC 105:2025, Annex A §§2–5 and Table 4.3. IS 456:2000 §§26, 40 and 41. IS 16700:2023 for supplementary tall-building checks. ANSI/AISC 341-22 §§H4–H5 and commentary for conventional steel and composite paths. Lam et al. (2013), doi.org/10.1155/2013/190430. See Sources in Excel for links."
    )
    note(
        "Decision55 links the Studio table to this review. Exchange55 maps 14,488 existing IFC identities. The notes in docs/validation/20261230_REVIEW55 record assumptions, equations and limitations. No IFC geometry, worker controls or analysis inputs were changed."
    )
    doc.save(root / "Depth650_Review_55.docx")


if __name__ == "__main__":
    _make(Path(sys.argv[1]))
