"""Build the four-page T3 scope and evidence report, leaving archived results unchanged.

[REF docs/source/docs/validation/20261230_REVIEW57/note57.py.md]
[REF ../20261230_REVIEW56/note.py, README_column.md, README_diagonal.md, README_wall.md]
"""

import argparse
import csv
import io
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "20261230_REVIEW56"))
from note import _table


def read(src, name, count):
    with (src / (name + "57.csv")).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != count:
        raise ValueError(name)
    return rows


def maximum(rows, key):
    return max(float(r[key]) for r in rows)


def build(root):
    plan = read(root, "Critical", 133)
    selected = [x for x in plan if x["selected"] == "1"]
    if [x["layout"] for x in selected] != [f"M{i}" for i in range(7)] or sum(
        bool(x["P36_peak"]) for x in plan
    ) != 48:
        raise ValueError("Window selection")
    if any(x["rank"] != "1" or x["axis"] != "XY" or x["part"] != "1" for x in selected):
        raise ValueError("Expected first-ranked XY part 1")
    col = read(root, "ColumnClaude", 9)
    if (
        sum(int(x["states"]) for x in col) != 23972
        or sum(int(x["samples"]) for x in col) != 2884
    ):
        raise ValueError("Column clocks")
    wall = read(root, "WallComponents", 3375)
    ctrl = max(wall, key=lambda r: float(r["M45_RC"]))
    if (
        ctrl["storey"] != "2"
        or ctrl["job"] != "OutriggerBeamsT1_M2_Loma-Prieta_XY_ULS_1"
    ):
        raise ValueError("Signed wall peak")
    dg = read(root, "DiagonalChecks", 100)
    jamb = read(root, "Jamb", 50)
    if not all(int(x["fy"]) == (440 if int(x["t_mm"]) == 150 else 335) for x in jamb):
        raise ValueError("Thickness strength")
    results = read(root, "Decision", 13)
    if results[-1]["status"] != "HOLD":
        raise ValueError("Decision changed")
    doc = Document()
    meta = doc.core_properties
    meta.title = "Trial 3 building checks and saved member evidence"
    meta.subject = "Damped outriggers M0–M6 | Review 57"
    meta.author = "OpenSees Studio"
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
        h.paragraph_format.keep_with_next = True
    sec = doc.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11)
    sec.top_margin = sec.left_margin = sec.bottom_margin = sec.right_margin = Inches(1)
    p = sec.header.paragraphs[0]
    p.style = "Normal"
    p.paragraph_format.tab_stops.add_tab_stop(Inches(6.5), WD_TAB_ALIGNMENT.RIGHT)
    run = p.add_run("DAMPED OUTRIGGER STUDY     /     M0 TO M6\tREVIEW 57")
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor.from_string("233B50")
    foot = sec.footer.paragraphs[0]
    foot.alignment = 1
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    foot._p.append(field)

    def p(txt):
        doc.add_paragraph(txt)

    def note(s):
        t = doc.add_paragraph()
        t.paragraph_format.space_before = Pt(5)
        r = t.add_run(s)
        r.font.size = Pt(10.5)
        r.font.color.rgb = RGBColor.from_string("344F63")

    def title(txt):
        h = doc.add_heading(txt, 1)
        if len(doc.tables):
            h.paragraph_format.page_break_before = True

    def sub(txt):
        doc.add_heading(txt, 2)

    def table(widths, labels, values):
        assert abs(sum(widths) - 6.5) < 0.001
        _table(doc, widths, labels, values)
        for row in doc.tables[-1].rows:
            row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for j, cell in enumerate(doc.tables[-1].rows[0].cells):
            cell.paragraphs[0].alignment = (
                doc.tables[-1].rows[1].cells[j].paragraphs[0].alignment
            )

    title("Seven Trial 3 building checks")
    p(
        "The authorized nonlinear time-history trial covers one short ultimate limit state (ULS) window per layout. Keep M45 concrete and the 55/36 mm plate schedule for these checks. Wall shear, coupling beam and column comparisons still prevent an overall pass."
    )
    sub("Which interval governs each layout?")
    kinds = {
        "beam_shear_torsion": "Beam shear and torsion",
        "wall_shear_pier": "Wall pier shear",
        "damper_force": "Damper force",
    }
    table(
        [0.66, 1.17, 1.56, 2.12, 0.99],
        ["Case", "Motion", "Record time (s)", "Governing P36 check", "P36 ratio"],
        [
            [
                r["layout"],
                r["event"],
                f"{float(r['start_s']):.3f}–{float(r['end_s']):.3f}",
                kinds[r["P36_kind"]],
                f"{float(r['P36_peak']):.5f}",
            ]
            for r in selected
        ],
    )
    note(
        "All seven windows use XY, part 1. Ratios come from the earlier P36 models with a 36 mm plate throughout. M5 exceeded unity at the storey 2 Y12 pier."
    )
    p(
        "The ranking uses 48 comparable building intervals across 133 planned combinations. Adding nine later intervals to the ranking leaves all seven choices unchanged. Gorkha XY has the highest mean screen across the seven layouts, 0.87752. Each layout still uses its own governing interval."
    )
    sub("How to read the Studio queue")
    p(
        "The separate T3 queue is limited to these seven windows. Keep the P36, Trial F, L5R40 and common Trial 1 starts on hold. A finished interval confirms solver completion. Member acceptance requires its own checked evidence."
    )
    note(
        "Sources   Critical57.csv lists the ranking, record IDs and missing comparisons. Decision57.csv supplies the Studio review. This report defines the trial scope and contains no T3 nonlinear results."
    )

    title("What goes into the T3 models")
    p(
        "The seven layouts use a common reinforced concrete frame with Fe550 reinforcement. Each 600 mm gross wall has a central plate continuous through the pier height. Coupling beams span the wall openings."
    )
    table(
        [1.35, 2.16, 2.99],
        ["Component", "Storeys or count", "Trial 3 assignment in mm"],
        [
            ["Main beams", "342 typical", "650 × 1,050"],
            ["Upper beams", "330 on 14–24", "650 × 950"],
            ["Belt and cap", "50 on 12–13, 28 on 25", "950 × 1,150"],
            ["Columns", "450 on 1–25", "1,300 × 1,300, four cages"],
            ["Wall piers", "45 on 1–5", "55 plate, 545 net RC"],
            ["Wall piers", "180 on 6–25", "36 plate, 564 net RC"],
            ["Coupling", "100 on 1–25", "600 × 1,500, clear span 2,000"],
            ["Steel braces", "Where fitted on 13 or 25", "CHS 406.4 × 20"],
        ],
    )
    note(
        "Elastic checks reach 0.99993 in the M6 cap beams and 0.80605 in M1 braces. The shallower upper beams need their own nonlinear response."
    )
    sub("Dampers on the selected motions")
    p(
        "Each device uses Cd = 5,200 kN·(s/m)^0.4, α = 0.4 and axial stiffness 362,478 kN/m. M6 uses the same coefficient at storeys 13 and 25. The study compares force and travel against 3,000 kN and ±125 mm per device."
    )
    table(
        [0.63, 1.34, 1.37, 1.58, 1.58],
        ["Case", "Devices", "Motion", "Force (kN)", "Travel (mm)"],
        [
            [
                r["layout"],
                "40 on 13, 25" if r["layout"] == "M6" else "20 on 13",
                r["event"],
                f"{float(r['reduced_T1_full_force_kN']):,.2f}",
                f"{float(r['reduced_T1_full_stroke_mm']):.2f}",
            ]
            for r in selected
            if r["layout"] in {"M2", "M4", "M6"}
        ],
    )
    note(
        "Forces and travel are full-motion peaks from reduced T1 damper tests. They can occur at different times and outside the selected windows. The other layouts have no dampers."
    )
    p(
        "The broader set of 432 reduced tests reached 2,643.65 kN. For each T3 device, verify signed work, travel, velocity and force at matching times. Check braces where fitted and receiver beams at the same steps."
    )
    note(
        "Sources   FINAL_SIZES/Final_Sizes.csv and Layouts.csv, Critical57.csv. The dampers and transfer restraints are idealized for the numerical study."
    )

    title("Column results depend on the comparison")
    p(
        "All 450 T3 column assignments match the four cages in the nine completed intervals. M45 denotes the cube grade. The model uses 36 MPa for the unconfined cover and 56.41–62.64 MPa peak strength inside the hoops. All four confined curves reach their peak before crushing."
    )
    table(
        [2.10, 0.93, 3.47],
        ["Comparison", "Peak use", "What controls the result"],
        [
            [
                "Confined bending",
                f"{maximum(col, 'M45_confined_use'):.5f}",
                "Gorkha XY, storey 14, column 8 foot",
            ],
            [
                "Design strength",
                f"{maximum(col, 'design_use'):.5f}",
                "Gorkha XY, storey 2, column 1009 foot",
            ],
            [
                "Net section at 0.002",
                f"{maximum(col, 'base_net002'):.5f}",
                "Kocaeli YX, base of column 985",
            ],
            [
                "Axial force / (0.80 P₀)",
                f"{maximum(col, 'all_axial_080P0_use'):.5f}",
                "Stored axial histories at every step",
            ],
        ],
    )
    note(
        "The first two rows use 2,884 sampled times across nine intervals. The base and axial comparisons use 23,972 stored times. The 32 design exceedances cover 20 distinct ends on 15 columns."
    )
    p(
        "The confined comparison uses peak bending resistance at the concurrent axial force. The net-section comparison stops at 0.002 extreme compression and subtracts concrete displaced by steel. Its maximum occurs at 4.355 s, between sampled member times."
    )
    p(
        "The separate 1,400 mm M50 option changes the tie layout to let each proposed core reach its peak before cutoff. Its gross compression reference still reaches 1.26386. The trial retains the 1,300 mm M45 columns."
    )
    sub("Coupling beams at the openings")
    table(
        [1.02, 1.55, 1.10, 1.30, 1.53],
        ["Storeys", "Bars per slope", "Angle", "Elastic use", "Saved actions"],
        [
            [
                level,
                bars,
                angle,
                f"{maximum(group, 'elastic'):.5f}",
                f"{maximum(group, 'sample'):.5f}",
            ]
            for a, b, level, bars, angle in [
                (1, 10, "1–10", "14Ø32", "24.75°"),
                (11, 17, "11–17", "10Ø32", "27.75°"),
                (18, 24, "18–24", "6Ø36", "29.00°"),
                (25, 25, "25", "12Ø32", "10.15°"),
            ]
            for group in [[x for x in dg if a <= int(x["storey"]) <= b]]
        ],
    )
    note(
        "Saved actions apply prior simultaneous force samples to the new diagonal capacities. The elastic screen covers all 100 openings. The roof projection, crossing width and restraint details remain open."
    )
    note(
        "Sources   ColumnClaude57.csv, ColumnBase57.csv and DiagonalChecks57.csv. See NBC 105:2025 Annex A §§4.2–4.3 and 5.5. The prior confined bending table identifies the governing end but omits its peak time."
    )

    title("What the wall and plate must carry")
    p(
        "The numerical model assumes full bond and shared in-plane movement. Concrete and steel can still carry different proportions of shear at different instants. The steel plate occupies part of the 600 mm thickness, so concrete area is counted only on the remaining width."
    )
    sub("Storey 2 of the earlier M2 model")
    p(
        f"At {float(ctrl['record_s']):.3f} s in Loma Prieta XY, the 4 m X12 pier carried {float(ctrl['V']):,.2f} kN. The concrete and reinforcing bars carried {float(ctrl['Vr']):,.2f} kN, the plate {float(ctrl['Vp']):,.2f} kN and the link zero. The RC shear stress was 6.849 MPa against the 4.159 MPa comparison, giving {float(ctrl['M45_RC']):.5f}."
    )
    table(
        [1.15, 1.53, 1.78, 2.04],
        ["Storeys", "Vertical web", "Horizontal web", "Boundary bars"],
        [
            ["1–5", "Ø25 at 150", "Ø20 at 100", "Ø36"],
            ["6–25", "Ø20 at 150", "Ø20 at 125", "Ø25"],
        ],
    )
    note(
        "T3 uses one curtain on each face. Dimensions are in mm. The mesh comparison reaches 0.89747 at the routine’s 500 MPa default and 1.08128 with 415 MPa credit. Neither ratio establishes the concrete shear limit."
    )
    sub("Alternative transfer through a thicker plate")
    saved = maximum([r for r in jamb if r["basis"] == "Saved"], "control")
    protected = maximum([r for r in jamb if r["basis"] == "Protected"], "control")
    p(
        f"The steel transfer alternative reaches {saved:.5f} under saved loads and {protected:.5f} under the protected link force. It assumes 440 MPa yield only for the 150 mm jamb plate and 335 MPa at the other plate thicknesses. This check requires redistribution between the wall and steel."
    )
    p(
        "Keeping the old concrete shear while replacing the 55 mm plate with 150 mm leaves 450 mm of concrete and raises the M45 ratio to 1.99452. At that instant, the concrete would have to shed 5,956 kN. The thicker plate remains a separate option."
    )
    p(
        "The earlier plate interaction reference reaches 1.64333. Even when the assumed transfer zone stays below unity, the wall still needs to show how axial force, shear and bending redistribute under cyclic loading."
    )
    sub("Evidence needed for a decision")
    p(
        "For each selected window, verify simultaneous signed concrete, plate and link actions on all 375 cuts. Review shear, interaction, strains, drifts and member histories together. Keep missing data and above-limit references visible."
    )
    note(
        "Sources   WallElastic57.csv, WallComponents57.csv, Jamb57.csv and JambLevels57.csv. NBC 105:2025 Annex A §5.2 supplies the RC comparison. The transfer study is a numerical sensitivity."
    )
    return doc


def main(src, dest):
    doc = build(src)
    buf = io.BytesIO()
    doc.save(buf)
    test = Document(buf)
    if (
        len(test.tables) != 6
        or sum(p.style.name == "Heading 1" for p in test.paragraphs) != 4
    ):
        raise ValueError("Structure")
    if dest.exists():
        prior = Document(dest)

        def content(d):
            return [p.text for p in d.paragraphs], [
                [c.text for row in t.rows for c in row.cells] for t in d.tables
            ]

        if content(prior) != content(test):
            raise ValueError("Existing document differs")
    else:
        with dest.open("xb") as f:
            f.write(buf.getvalue())
    print(dest, len(test.tables), "tables")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--destination", type=Path)
    args = parser.parse_args()
    main(args.source, args.destination or args.source / "Depth650_Review_57.docx")
