"""Produce the damped layout review. [REF docs/source/docs/validation/20261230_REVIEW56/note.py.md]"""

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
        "DAMPED OUTRIGGER STUDY     /     M0 TO M6                                  REVIEW 56"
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

    doc.add_heading("M50 and the strength inside the hoops", 1)
    para(
        "Keep M50 as the highest concrete grade. With the requested 50 MPa unconfined input, the proposed column core reaches 61.56 MPa at a compressive strain of 0.002. At that strain the cover is at 50 MPa. The proposed wall boundary core reaches 50.76 MPa. The steel plate and wall web require their own checks."
    )
    _table(
        doc,
        [2.45, 1.32, 1.42, 1.31],
        ["Quantity", "Saved M45", "M50 library", "Direct input"],
        [
            ["Unconfined stress at 0.002", "36 MPa", "40 MPa", "50 MPa"],
            ["Column core at 0.002", "See archive", "50.59 MPa", "61.56 MPa"],
            ["S2 wall core at 0.002", "See archive", "47.78 MPa", "50.76 MPa"],
            ["Base section reference", "1.02313", "0.69425", "0.60376"],
        ],
    )
    note(
        "The last row uses the saved 1,300 mm column geometry in the first column and 1,400 mm with 56Ø40 in the other two. Comparing those columns mixes changes in geometry, reinforcement and material. Page 2 isolates confinement."
    )
    doc.add_heading("What still governs", 2)
    para(
        "At M2 storey 2, keeping the recorded force split gives an RC shear ratio of 1.93517 with the steel-link wall. The 1,920 mm steel transfer zone reaches 1.19620 under a linear background stress assumption and 0.93904 if the wall plate redistributes plastically. The latter assumption has no matched building history."
    )
    para(
        "The diagonal RC cages do not fit at the base. Column gross compression and receiver beams at zero brace residual also remain open. Hold the revised assignments."
    )
    note(
        "The nine revised intervals contain 23,972 saved steps. The broader coupling review uses 48 earlier P36 windows, those nine intervals and two separate EA1 sensitivities. No analyses were started. The proposed material inputs were applied only to calculations on saved actions."
    )
    page("How much confinement can be credited?")
    para(
        "The project converts a 50 MPa cube grade to a 40 MPa cylinder input by an assumed factor of 0.8. The direct comparison sets the unconfined cylinder input to 50 MPa. The same M50 code ceiling applies in both comparisons. Neither changes the archived M45 models."
    )
    fig(
        "cores",
        "Figure 1. Calculated compression envelopes for the proposed lower column. Solid curves show confined concrete inside the ties. Dashed curves show the cover. Abrupt drops are the assumed material cutoffs. These curves are independent of the earthquake time histories.",
    )
    _table(
        doc,
        [2.4, 1.46, 1.32, 1.32],
        ["S1 force comparison", "Plain", "Confined", "415 case"],
        [
            ["40 MPa input", "0.74590", "0.69425", "0.70280"],
            ["50 MPa input", "0.63247", "0.60376", "0.61010"],
        ],
    )
    note(
        "The base comparison uses 431,496 concurrent axial and biaxial actions, net concrete and an outer strain of 0.002. The 415 case limits tie stress in the confinement calculation. These are section estimates. No reduction of design actions is implied."
    )
    para(
        "At Ø16 ties spaced 75 mm, the calculated direct-input core peak is 92.52 MPa at a strain of about 0.01050. The largest historical column core strain was 0.001693. At this lower strain the same candidate core stress is 56.05 MPa."
    )
    note(
        "For the 60 mm ties the direct-input peak strain of 0.012124 exceeds the assumed cutoff of 0.012091. The cutoff precedes the peak in 234 of 450 proposed columns including upper M45 sections. Check the material calibration before use."
    )
    page("Two mesh curtains in the 600 mm wall")
    para(
        "Place one vertical and horizontal Fe550 mesh on each side of the continuous central plate. The plate schedule below is the steel-link alternative. The lighter wall-only comparison is separate in WallLevels56."
    )
    _table(
        doc,
        [1.5, 1.46, 1.59, 1.95],
        ["Region", "Plate (mm)", "Vertical per face", "Horizontal per face"],
        [
            ["X, S1–3", "160", "Ø22 at 54.55", "Ø25 at 75"],
            ["X, S4–5 / 6–10", "140 / 125", "Ø22 at 54.55", "Ø25 at 75"],
            ["X, S11–14", "115", "Ø22 at 54.55", "Ø25 at 75"],
            ["X, S15–18 / 19–25", "100 / 85", "Ø25 at 75", "Ø25 at 75"],
            ["Y, S1 / 2", "160 / 125", "Ø22 at 54.55", "Ø25 at 75"],
            ["Y, S3 / 4 / 5", "90 / 70 / 65", "Ø25 at 75", "Ø25 at 75"],
            ["Y, S6–15 / 16–25", "55 / 36", "Ø25 at 75", "Ø25 at 75"],
        ],
    )
    note(
        "Dimensions are in mm. In the web, distribute Ø22 evenly at a maximum of 55. This gives 13,938 mm²/m across both faces versus 13,090 for Ø25 at 75. At S1 a conservative one-tenth limit on the 220 mm concrete leaf gives 22 mm longitudinal bars. Ø40 is the project maximum."
    )
    para(
        "At each end of the 2, 4 and 6 m piers, use 16, 32 and 48 vertical bars respectively in place of the web verticals. Use independent Ø16 hoops at 45 within each leaf. Keep 40 clear outside the horizontal bars and 40 to the plate. The smallest nominal gap is 29 with assumed 20 aggregate. Anchorage, opening reinforcement and hook fit remain open."
    )
    doc.add_heading("Boundary concrete", 2)
    para(
        "Only 26.48% of the net end concrete lies in the modeled hoop cores of the first two X levels. With the direct 50 MPa input at 0.002, the common-strain end reference moves from 0.80864 to 0.80771. Retaining the recorded RC end forces alone still gives 1.24005. A high theoretical core peak cannot be assigned to the whole end."
    )
    note(
        "The 2 m pier has a gross length-to-thickness ratio of 3.33 against a special wall benchmark of 4. Its classification requires review."
    )
    page("Where the wall shear goes")
    para(
        "M2 Loma Prieta XY governs the retained RC shear ratio. At 8.365 s, the storey 2 cut of X12 between grid coordinates 10 and 14 had 13,700.67 kN total shear. The RC carried 11,945.35 kN and the steel 1,755.31 kN in the same direction."
    )
    fig(
        "shear",
        "Figure 2. Recorded shear in the 55 mm plate model. Dashed lines show the calculated M50 limit with a 160 mm plate and 440 mm net RC. The old response is held fixed.",
    )
    _table(
        doc,
        [2.95, 1.15, 1.12, 1.28],
        ["Comparison at the same RC demand", "Plate mm", "Ratio", "Shift kN"],
        [
            ["Original plate, M50 reference", "55", "1.56234", "4,299.55"],
            ["Lighter wall option", "125", "1.79258", "5,281.58"],
            ["Steel-link wall", "160", "1.93517", "5,772.60"],
        ],
    )
    para(
        "Using 0.62√50 MPa over 440 × 3,200 mm gives a 6,172.76 kN RC limit. Leaving a 2% reserve would move 5,896.05 kN, giving 6,049.30 kN in RC and 7,651.36 kN in steel. Axial force and moment must redistribute too."
    )
    note(
        "The previous 1.46863 used a superseded grade and plate. Confinement changes the stress–strain relation inside hoops. The NBC 105 wall shear expression still uses the specified grade. The arithmetic split preserves section forces but cannot establish the interface response or compatibility."
    )
    page("Coupling transfer within 1,920 mm")
    para(
        "A 2,100 mm deep diagonal RC option at S1 reaches 0.96404 with equal sharing. It needs 667 mm at the crossing where 426 mm is clear. A 55/45 imbalance raises the reference to 1.06045. The tested cages do not resolve the lower-storey transfer."
    )
    para(
        "The alternative has a 500 mm central yielding I-link, two 750 mm long end arms 1,800 mm deep and a continuous plate in each jamb. It needs 400 × 80 mm flanges. Clear web sizes are 1,200 × 26 at S1–10, 1,050 × 24 at S11–17, 960 × 21 at S18–22 and 800 × 18 above."
    )
    fig(
        "transfer",
        "Figure 3. Protected end transfer after redistributing axial force, moment and shear. The curves separate two possible stress distributions in the plate, both with the same force resultants.",
    )
    _table(
        doc,
        [3.55, 1.45, 1.5],
        ["Background in the jamb", "Saved shear", "Protected"],
        [
            ["Original steel N and M, shear clipped", "0.84635", "0.98341"],
            ["Reassigned actions, linear stress", "1.02599", "1.19620"],
            ["Reassigned actions, plastic block", "0.76928", "0.93904"],
        ],
    )
    note(
        "The previous header ratio of 0.94272 applied only to saved forces. The new short link reaches 0.94893 on its selected checks. The lower link delivers 8,880.30 kN in the protected comparison. Local stability, restraint, rotation, transition forces and a physical load path remain unverified."
    )
    page("Frame and damper implications")
    _table(
        doc,
        [1.48, 2.26, 2.76],
        ["Member", "Candidate", "Result or limitation"],
        [
            [
                "Columns S1–13",
                "1,400 square, M50, 56Ø40",
                "Eight Ø16 legs at 75, locally 65 at S12 and 60 throughout S13. S13 shear and torsion 0.92423.",
            ],
            [
                "Columns S14 / above",
                "1,300 square, M45, 52Ø40 / 28Ø40",
                "Ø16 at 75 with local 65 at S14 and S25. Check upper material cutoffs.",
            ],
            [
                "Main beams",
                "M45, 650 × 1,050 typical",
                "694 ordinary beams. Seven need widening. Largest screen 0.99934.",
            ],
            [
                "Receivers",
                "950–1,125 × 1,150",
                "All 56 original RC alternatives exceed the zero-residual case. Wider S13 support still reaches 1.61284 in shear with torsion.",
            ],
            [
                "Brace",
                "CHS 482.6 × 21 candidate",
                "Prior compression ratio 0.96532. Receiver and joint response outstanding.",
            ],
            [
                "FVD",
                "Cd 5,200, α 0.4, K 362,478 kN/m",
                "20 in M2 and M4, 40 in M6. Same Cd in kN/(m/s)^α at both levels. No revised M4/M6 building history.",
            ],
        ],
    )
    para(
        "The saved S1 force of 49,543 kN gives 1.26386 against the supplementary 0.4 fck gross stress comparison. The strain-based comparison on page 2 and this stress reference answer different questions. The column and receiver calculations exclude a new building response to added wall weight."
    )
    para(
        "The beam comparison uses four Ø16 side bars on each face. Check 545 beam bar offsets against actual link sizes before exporting fibres. The 100 saved coupling hinge strengths follow the diagonal bars and angle. No automatic strength increase follows from a confined beam core."
    )
    note(
        "The steel-link wall adds 7,706.50 kN relative to the 55/36 plate schedule before the separate steel-bar allowance. The enlarged plate displaces concrete. Review mass, stiffness, force sharing and the lower wall openings together before adoption."
    )
    page("Reading the evidence")
    doc.add_heading("What was measured", 2)
    para(
        "The original material cards applied a single confined material to each end strip. Across nine M45 building intervals, wall end strengths were 50.83–61.47 MPa. The highest recorded wall end compression strain was 0.002154. The critical M2 four-metre pier reached 0.001464 on its strain envelope, compared with a peak strain of 0.006120. Its time need not coincide with maximum shear."
    )
    para(
        "All 750 candidate beams, 450 column locations and 225 pier locations have schedule entries. The signed concrete and plate forces cover M0–M3 Loma Prieta XY, three M5 Gorkha XY variants and M5 Kocaeli XY and YX. Sensitivity rows are never counted as additional earthquakes."
    )
    doc.add_heading("What is calculated", 2)
    para(
        "Wall load sharing is an equilibrium example. With 5% higher actions, 335 MPa steel and added gravity, the ideal wall interaction is 0.72031 and the composite end ratio is 0.98123. The projected redistribution has a projected steel interaction of 0.53642 before adding the separate link stress field."
    )
    para(
        "Portal stresses use the nearest archived cuts. The end depth changes from 1,500 to 1,800 mm. The old model cannot resolve the new edge stresses or cyclic opening rotation. The historic coupling hinges also limited the recorded shear."
    )
    doc.add_heading("Sources and files", 2)
    note(
        "NBC 105:2025 Annex A §§4–5 for detailing and shear. ANSI/AISC 341-22 D1, F3, H5 and H6 for comparison. Mander, Priestley and Park (1988), ASCE 114(8), 1804. OpenSeesPy Concrete04 and ConcreteCM. Cyclic Behavior of Replaceable Steel Coupling Beams, doi.org/10.1061/(ASCE)ST.1943-541X.0001661. See the workbook Sources sheet for links."
    )
    note(
        "Review 54 contains the archived response atlas and curves. Review 56 links 14,488 IFC identities without modifying model geometry. Reproduction notes and equations are in docs/validation/20261230_REVIEW56."
    )
    doc.save(root / "Depth650_Review_56.docx")


if __name__ == "__main__":
    _make(Path(sys.argv[1]))
