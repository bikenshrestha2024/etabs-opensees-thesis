"""[REF docs/source/docs/validation/20261231_REVIEW63/word63.py.md]
Rebuild Review 63 from the repository root with Python 3.12, python-docx 1.2.0,
Pillow 12.3.0 and the Windows Times New Roman fonts.
Use --tables for a flat Review 63 folder or its grouped offline draft directory.
The shared tables in FINAL_SIZES, NONLINEAR_STRENGTH and Review 57 stay in place.
All source CSVs are pinned with an aggregate hash after line normalization.
The output must be a new file. No solver or live file access.
"""

import argparse
import csv
import hashlib
import io
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Inches, Pt, RGBColor

ROOT = Path("REPORTS")
STUDY = ROOT / "STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
HERE = Path(__file__).resolve().parent
LAYOUTS = tuple(f"M{i}" for i in range(7))
NEW = ("M1", "M3")
GITHUB = "https://github.com/bikenshrestha2024/etabs-opensees-thesis/"
NBC = (
    "https://giwmscdnone.gov.np/media/files/"
    "NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=78"
)
AISC = "https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180"
EVIDENCE = "612352accb628c3d49c562aa1fa5f433bb37f30dcca4ec1c2008f8a729b8a836"


def require(condition, item):
    """[REF docs/source/docs/validation/20261231_REVIEW63/word63.py.md]"""
    if not condition:
        raise ValueError(f"Evidence mismatch for {item}")


def only(rows):
    """[REF docs/source/docs/validation/20261231_REVIEW63/word63.py.md]"""
    (row,) = rows
    return row


def collect(root):
    """[REF docs/source/docs/validation/20261231_REVIEW63/word63.py.md] Match both windows and check the normalized CSV signature."""
    paths = {
        "ColumnStrength": STUDY / "FINAL_SIZES/Column_Strength.csv",
        "Inputs": STUDY / "REVIEW_57/T3_Inputs57.csv",
        "SixLegs": STUDY / "NONLINEAR_STRENGTH/Six_Legs.csv",
        "Members": STUDY / "NONLINEAR_STRENGTH/Members.csv",
    }

    def use(name, grouped):
        flat = root / (name + "63.csv")
        paths[name] = flat if flat.is_file() else root / grouped

    for m in NEW:
        for kind in ("Window", "Peaks", "Strains"):
            use(m + kind, f"Review/{m}/{m}{kind}63.csv")
        for kind in ("Axial", "Beam", "BraceCounts", "Column", "Coverage"):
            use(m + kind, f"Members/{m}/{m}{kind}63.csv")
        for kind in ("Summary", "Headers", "Yield"):
            use(m + "Wall" + kind, f"Cuts/{m}/{kind}.csv")
    use("JointSummary", "Bounds/JointSummary63.csv")
    use("RestraintBounds", "Bounds/RestraintBounds63.csv")
    use("Decisions", "Summary/Decisions63.csv")

    tables = {}
    signature = hashlib.sha256()
    for name, path in sorted(paths.items()):
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        signature.update(name.encode("ascii") + hashlib.sha256(raw).digest())
        tables[name] = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    require(signature.hexdigest() == EVIDENCE, "published tables")
    for m in NEW:
        run = only(tables[m + "Window"])
        identity = only(r for r in tables["Inputs"] if r["layout"] == m)
        coverage = only(tables[m + "Coverage"])
        signed = only(tables[m + "WallSummary"])
        col = only(r for r in tables["ColumnStrength"] if r["run"] == run["job"])
        require(
            run["job"] == identity["job"] == coverage["job"] == signed["job"]
            and run["model"] == identity["model_sha256"] == signed["model_sha256"]
            and run["states"] == coverage["states"] == signed["states"]
            and signed["samples"] == coverage["matched_samples"] == "376"
            and run["start_s"] == "41.785"
            and run["end_s"] == "49.285"
            and run["relaxed"] == "0"
            and float(run["tolerance"]) == 1e-7
            and signed["cuts"] == "375"
            and signed["headers"] == "100",
            m + " identity",
        )
        ends = tables[m + "Column"]
        require(len(ends) == float(col["ends"]) == 900, "column end count")
        require(
            round(max(float(r["ratio"]) for r in ends), 5) == float(col["design_use"])
            and sum(float(r["ratio"]) > 1 for r in ends)
            == float(col["over_design_use"]),
            m + " design interaction",
        )
        screens = [r for r in tables[m + "Peaks"] if r["role"] == "Screen"]
        require(
            len(screens) == 21 and all(r["over"] == "0" for r in screens),
            m + " screens",
        )
        require(
            len(tables[m + "WallYield"]) == 7 * 375
            and len(tables[m + "Beam"]) == 750
            and len(tables[m + "Axial"]) == 450
            and len(tables[m + "WallHeaders"]) == 100,
            m + " member count",
        )
    return tables


def chart(values):
    """[REF docs/source/docs/validation/20261231_REVIEW63/word63.py.md] Compare seven signed envelopes to the sampled sensitivity, without joining their peaks."""
    scale = 4
    im = Image.new("RGB", (468 * scale, 173 * scale), "white")
    canvas = ImageDraw.Draw(im)
    regular, bold = (
        ImageFont.truetype("times" + face + ".ttf", size=10 * scale)
        for face in ("", "bd")
    )
    blue, rust, ink, line = "#245572", "#95421E", "#182D39", "#D8E0E5"

    def label(x, y, value, color=ink, strong=False, anchor="lm"):
        canvas.text(
            (x * scale, y * scale),
            value,
            font=bold if strong else regular,
            anchor=anchor,
            fill=color,
        )

    def point(v):
        return (33 + (v - 0.80) / 0.75 * 276) * scale

    def mark(x, y, square):
        a, b = x * scale, y * scale
        box = (a - 12, b - 12, a + 12, b + 12)
        if square:
            canvas.rectangle(box, fill=rust)
        else:
            canvas.ellipse(box, fill=blue)

    label(0, 9, "Case", strong=True)
    for key in [0.8, 1.0, 1.2, 1.4]:
        x = point(key)
        label(x / scale, 9, f"{key:.1f}", strong=key == 1, anchor="mm")
        canvas.line(
            (x, 18 * scale, x, 170 * scale),
            fill=ink if key == 1 else line,
            width=5 if key == 1 else 2,
        )
    for x, shape, title, sub in [
        (326, True, "0.9 Fy", "All states"),
        (399, False, "1.1 Fy", "Sampled"),
    ]:
        mark(x, 7, shape)
        label(x + 7, 7, title, rust if shape else blue, True)
        label(x + 7, 18, sub)
    for i, (name, a, b) in enumerate(values):
        y = 31 + i * 21
        label(0, y, name, strong=True)
        canvas.line((33 * scale, y * scale, 309 * scale, y * scale), fill=line, width=2)
        for v, square, x in [(a, True, 376), (b, False, 449)]:
            require(0.80 <= v <= 1.55, "figure range")
            mark(point(v) / scale, y, square)
            label(x, y, f"{v:.6f}", rust if square else blue, anchor="rm")
    output = io.BytesIO()
    im.save(output, "PNG")
    output.seek(0)
    return output


def node(tag, **attrs):
    """[REF docs/source/docs/validation/20261231_REVIEW63/word63.py.md]"""
    element = OxmlElement("w:" + tag)
    for key, value in attrs.items():
        element.set(qn("w:" + key), str(value))
    return element


def comparison(data):
    """[REF docs/source/docs/validation/20261231_REVIEW63/word63.py.md]"""
    doc = Document()
    doc.core_properties.title = "Trial 3 nonlinear response across seven layouts"
    doc.core_properties.author = "OpenSees Studio"
    doc.core_properties.comments = ""
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Inches(1)
    for style, size, before, after, bold in [
        ("Normal", 12, 0, 6, False),
        ("Title", 18, 0, 8, True),
        ("Heading 1", 15, 12, 6, True),
        ("Data", 10.5, 0, 0, False),
        ("Sources", 10, 5, 5, False),
    ]:
        s = (
            doc.styles[style]
            if style in doc.styles
            else doc.styles.add_style(style, WD_STYLE_TYPE.PARAGRAPH)
        )
        s.font.name = "Times New Roman"
        s.font.size, s.font.bold, s.font.color.rgb = Pt(size), bold, RGBColor(0, 0, 0)
        for f in s.element.xpath("./w:rPr/w:rFonts"):
            for key in list(f.attrib):
                if "theme" in key.lower():
                    del f.attrib[key]
        for el in s.element.xpath("./w:pPr/w:pBdr | ./w:rPr/w:spacing"):
            el.getparent().remove(el)
        fmt = s.paragraph_format
        fmt.space_before, fmt.space_after = Pt(before), Pt(after)
        fmt.line_spacing = 1.0 if size < 12 else 1.1
        fmt.keep_with_next = bold
    head = sec.header.paragraphs[0]
    head.style = "Sources"
    head.add_run("OpenSees Studio     /     Damped outriggers     /     Review 63")
    foot = sec.footer.paragraphs[0]
    foot.style = "Sources"
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    foot._p.append(node("fldSimple", instr="PAGE"))

    def source(*items):
        p = doc.add_paragraph(style="Sources")
        p.add_run("Sources  ").bold = True
        for i, item in enumerate(items):
            if i:
                p.add_run(", ")
            if isinstance(item, str):
                p.add_run(item)
            else:
                label, suffix = item
                url = (
                    suffix
                    if suffix.startswith("https://")
                    else GITHUB
                    + ("blob/main/" if suffix.endswith(".csv") else "tree/main/")
                    + suffix
                )
                link = node("hyperlink")
                link.set(
                    qn("r:id"), p.part.relate_to(url, RT.HYPERLINK, is_external=True)
                )
                run = p.add_run(label)
                run.font.color.rgb = RGBColor.from_string("214F70")
                run.underline = True
                link.append(run._r)
                p._p.append(link)
        p.add_run(".")

    def grid(labels, widths, rows, left=(0,)):
        require(abs(sum(widths) - 6.5) < 0.001, labels)
        t = doc.add_table(rows=0, cols=len(labels))
        t.autofit = False
        pr = t._tbl.tblPr
        borders = node("tblBorders")
        for edge in ("top", "bottom", "left", "right", "insideH", "insideV"):
            borders.append(node(edge, val="single", sz=4, color="D9D9D9"))
        pr.insert_element_before(borders, "w:tblLayout", "w:tblLook")
        margins = node("tblCellMar")
        for edge in ("top", "bottom", "left", "right"):
            margins.append(
                node(edge, w=50 if edge in ("top", "bottom") else 80, type="dxa")
            )
        pr.insert_element_before(margins, "w:tblLook")
        for c, width in zip(t.columns, widths):
            c.width = Inches(width)
        for i, values in enumerate([labels, *rows]):
            row = t.add_row()
            rp = row._tr.get_or_add_trPr()
            rp.append(node("cantSplit"))
            if not i:
                rp.append(node("tblHeader"))
            for j, (cell, value) in enumerate(zip(row.cells, values, strict=True)):
                cell.width = Inches(widths[j])
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                cell._tc.get_or_add_tcPr().insert_element_before(
                    node(
                        "shd",
                        fill=(
                            "244966"
                            if not i
                            else ("F1F5F8" if i % 2 == 0 else "FFFFFF")
                        ),
                    ),
                    "w:vAlign",
                )
                p = cell.paragraphs[0]
                p.style = "Data"
                p.paragraph_format.keep_with_next = not i
                p.alignment = (
                    WD_ALIGN_PARAGRAPH.LEFT if j in left else WD_ALIGN_PARAGRAPH.RIGHT
                )
                r = p.add_run(str(value))
                r.bold = not i or not j
                if not i:
                    r.font.color.rgb = RGBColor.from_string("FFFFFF")

    def section(title, new=False):
        p = doc.add_heading(title, level=1)
        if new:
            p.paragraph_format.page_break_before = True
            p.paragraph_format.space_before = Pt(0)

    text = doc.add_paragraph
    base = STUDY.as_posix() + "/"
    here = base + "REVIEW_63/"

    def cite(code):
        return code + "63.csv", here + code + "63.csv"

    def nbc(page):
        return NBC.rsplit("=", 1)[0] + "=" + str(page + 23)

    def f(row, column, fmt=".5f"):
        return format(float(row[column]), fmt)

    def at(key, layout, **where):
        return only(
            row
            for row in data[key]
            if row["layout"] == layout and all(row[k] == v for k, v in where.items())
        )

    def ratio(m, group, entry, fmt=".5f"):
        x = only(
            r for r in data["Decisions"] if r["group"] == group and r["check"] == entry
        )[m]
        return "Absent" if x == "Absent" else format(float(x), fmt)

    def peak(m, metric):
        return only(r for r in data[m + "Peaks"] if r["check"] == metric)

    def column(m):
        return only(
            r for r in data["ColumnStrength"] if r["run"] == at("Inputs", m)["job"]
        )

    text("Trial 3 nonlinear response across seven layouts", "Title")
    text(
        "All 170 checks in the current project list passed. M1 and M3 passed 24 each, up from "
        "21 checks in each original report. Separate checks flagged the M1 beam cover and "
        "confined column interaction. Overall acceptance remains open."
    )
    text(
        "Each layout has one short XY interval at the ultimate limit state. The table gives peak "
        "interstorey drift and separate demand ratios. Different earthquake records prevent "
        "a direct ranking. Project63.csv lists the current checks for these four-leg runs."
    )
    grid(
        [
            "Case",
            "Earthquake",
            "Drift\n(%)",
            "Beam shear\n+ torsion",
            "Wall pier\nshear",
            "Brace\ncompression",
            "Damper\nforce",
        ],
        [0.48, 1.12, 0.65, 1.08, 1.02, 1.17, 0.98],
        [
            [
                m,
                at("Inputs", m)["event"],
                format(float(ratio(m, "Building", "Drift / 2.5%", ".6f")) * 2.5, ".3f"),
                ratio(m, "Beam", "Shear and torsion"),
                ratio(m, "Wall", "Composite pier shear"),
                ratio(m, "Brace", "Compression / buckling"),
                ratio(m, "FVD", "Force"),
            ]
            for m in LAYOUTS
        ],
        (0, 1),
    )
    source(cite("Decisions"), ("Trial 3 inputs", base + "REVIEW_57/T3_Inputs57.csv"))
    text(
        "M2 had the highest damper force and travel ratios, 0.87665 and 0.32752 including "
        "margins. The model uses Cd = 5,200 kN(s/m)ᵅ and α = 0.4 in M2, M4 and at both "
        "M6 levels. These intervals do not establish an optimum coefficient."
    )
    section("M1 and M3 under the same Gorkha motion")
    text(
        "Both cover 41.785–49.285 s with no dampers. M1 saved 3,124 states after 123 step "
        "bisections and M3 saved 3,122 after 121. Both kept the 10⁻⁷ m tolerance. The brace "
        "checks cover every saved state. Sampled comparisons use 376 states in each interval."
    )
    brace_rows = []
    for m in NEW:
        r = only(
            x
            for x in data[m + "BraceCounts"]
            if x["basis"] == "nominal"
            and float(x["threshold"]) == 1
            and x["storey"] == "all"
        )
        brace_rows.append(
            [
                m,
                r["members"],
                r["compression"],
                r["tension"],
                r["both"],
                r["either"],
                ratio(m, "Brace", "Shortening"),
            ]
        )
    grid(
        [
            "Case",
            "Braces",
            "Over in\ncompression",
            "Over in\ntension",
            "Both",
            "Either",
            "Shortening\nratio",
        ],
        [0.55, 0.75, 1.30, 1.05, 0.75, 0.77, 1.33],
        brace_rows,
    )
    source(cite("M1BraceCounts"), cite("M3BraceCounts"), "Window and Peaks tables")
    text(
        "Of the CHS 406.4 × 20 mm braces, 15 of 20 in M1 and 12 of 56 in M3 exceeded nominal "
        "buckling or tensile yield. ‘Either’ counts each brace once. The separate shortening "
        "limit measures post-buckling deformation."
    )

    section("Storey 13 receiver beams", True)
    text(
        "Beam 287 governs the sampled shear and torsion check in M1 and M3 at "
        "47.085 s. The 950 × 1,150 mm receivers used four Ø16 hoop legs at 100 mm. The current "
        "schedule changes only 28 storey 13 receivers to six legs at the same spacing."
    )
    beam_rows = []
    for m in NEW:
        b = only(x for x in data[m + "Beam"] if x["beam"] == "287")
        six = only(
            x
            for x in data["SixLegs"]
            if x["run"].startswith(m + " ") and x["storey"] == "13"
        )
        strain = at(m + "Strains", m, region="BEAM", material="plain")
        require(
            six["beam"] == "287" and six["legs_now"] == "4", m + " four-leg reference"
        )
        beam_rows.append(
            [
                m,
                f(b, "sampled_equivalent_kN", ",.1f"),
                f(b, "sampled_equivalent_use"),
                f(six, "use_six_legs"),
                f(strain, "sampled_max_compression", ".7f"),
                strain["at_limit_or_above"],
            ]
        )
    grid(
        [
            "Case",
            "Beam 287\nequiv. kN",
            "Four legs\ndesign",
            "Six legs\nestimate",
            "Max. cover\nstrain",
            "Pieces at or\nabove 0.006",
        ],
        [0.55, 1.09, 1.05, 1.05, 1.23, 1.53],
        beam_rows,
    )
    source(
        cite("M1Beam"),
        cite("M3Beam"),
        ("Six-leg comparison", base + "NONLINEAR_STRENGTH/Six_Legs.csv"),
    )
    text(
        "Six legs give an estimate at saved forces. Of 3,300 segments, only beam 287, first "
        "segment, end I, crossed the M1 cover marker. At 47.105 s the cover ratio was 1.03962 "
        "and the confined core ratio was 0.47215. See Cover63.csv for both histories."
    )
    section("Restraint changes the strain comparison")
    text(
        "The peak confined core screen using corner bars was 0.46454 in M1 and 0.39868 in M3. "
        "A separate check holds sampled compression fixed and assumes an effective outer hoop "
        "in each direction. The upper bounds are 1.02959 and 0.88421 for beams and 0.25650 and "
        "0.26073 for wall ends. M1’s beam bound is inconclusive. An upper bound above one "
        "does not establish that the limit was crossed."
    )
    source(cite("M1Strains"), cite("M3Strains"), cite("RestraintBounds"))
    section("Beam–column joint shear")
    text(
        "For 864 directions below the roof in each layout, column shear at the lower end of "
        "the upper column bounds the adverse term in the NBC expression. Ratios compare "
        "required horizontal reinforcement with the weaker adjacent cage assumed continuous. "
        "No increase in resistance from beam confinement is credited."
    )
    grid(
        [
            "Case",
            "Main bars X",
            "Main bars Y",
            "Side bars X",
            "Side bars Y",
            "415 MPa X",
        ],
        [0.55, 1.19, 1.19, 1.19, 1.19, 1.19],
        [
            [
                m,
                *[
                    f(at("JointSummary", m, direction=d), key)
                    for key in ("base_max_link_use", "side_max_link_use")
                    for d in "XY"
                ],
                f(at("JointSummary", m, direction="X"), "side_415_max_link_use"),
            ]
            for m in NEW
        ],
    )
    source(
        cite("JointSummary"),
        ("NBC 105:2025 Annex A §§4.4.1.1–4.4.1.3 and 4.4.4", nbc(70)),
    )
    text(
        "At 415 MPa instead of Fe550, the side-bar check puts four X directions "
        "over unity in each layout. The 36 roof directions lack reversal bounds. Reconstructed "
        "joint ratios of 0.35817 in M1 and 0.37071 in M3 use separate capacities. No direct "
        "panel histories were available."
    )

    section("Column interaction at storey 25", True)
    text(
        "At 47.145 s, end J of column 193 governs the sampled design check in M1 and M3. "
        "Seven of 900 ends exceed that reference in each of these two layouts."
    )
    grid(
        [
            "Case",
            "Design\nPMM",
            "Confined\nsum",
            "Confined\ndirectional",
            "Over axial\nreference",
            "Compression\n/ 0.80 P₀",
        ],
        [0.55, 1.02, 1.11, 1.15, 1.24, 1.43],
        [
            [
                m,
                f(column(m), "design_use"),
                f(column(m), "M45_confined_use"),
                f(column(m), "both_axes_use"),
                ratio(m, "Column", "Over axial reference", ".0f"),
                ratio(m, "Column", "Compression / 0.80 P₀"),
            ]
            for m in LAYOUTS
        ],
    )
    source(
        ("Column strengths", base + "FINAL_SIZES/Column_Strength.csv"),
        cite("M1Column"),
        cite("M3Column"),
    )
    text(
        "PMM combines axial force and biaxial bending. At the same axial force, the confined "
        "sum compares |My| + |Mz| to uniaxial capacity. The directional check uses capacity at "
        "the resultant angle. Of these two, only the sum exceeds unity for M1. Neither peak time is available."
    )
    text(
        "The model assumes 0.80 of M45 cube strength, giving 36 MPa before confinement. "
        "M50 gives 40 MPa and an M1 confined sum of 1.00001 at fixed forces."
    )
    text(
        "Counts use the project’s 0.40 fck Ag reference of 30,420 kN for 1,300 mm square columns. "
        "At 1,400 mm and M50, seven M3 columns still exceed 39,200 kN at fixed forces. "
        "The 0.80 P₀ comparison uses each cage’s plain concrete and steel capacity."
    )
    source(
        cite("M1Axial"),
        cite("M3Axial"),
        ("NBC 105:2025 Annex A §1.2 (cube strength)", nbc(55)),
    )
    section("Coupling beam rotation and resistance")
    text(
        "Rotation stayed below the onset of strength loss. Combined demand exceeded nominal "
        "resistance in 70 of 100 beams in M1 and 66 of 100 in M3."
    )
    header_rows = []
    for m in NEW:
        r = max(data[m + "WallHeaders"], key=lambda x: float(x["sampled_combined_ref"]))
        h = only(data[m + "WallSummary"])
        header_rows.append(
            [
                m,
                f(h, "rotation_screen"),
                h["yielded"],
                f(r, "sampled_combined_ref"),
                ratio(m, "Coupling", "N–M–V / nominal"),
                r["beam"] + " / " + r["storey"],
                f(r, "sample_record_s", ".3f"),
            ]
        )
    grid(
        [
            "Case",
            "Rotation\nratio",
            "Yielded",
            "Design\nratio",
            "Nominal\nratio",
            "Beam /\nstorey",
            "Time (s)",
        ],
        [0.5, 0.98, 0.85, 0.9, 1.05, 1.2, 1.02],
        header_rows,
    )
    source(
        cite("M1WallHeaders"),
        cite("M3WallHeaders"),
        ("NBC 105:2025 Annex A §5.5(2)–(3)", nbc(78)),
    )
    text(
        "For the 600 × 1,500 mm beams, combined demand uses |V| + 2|M| / L + |N| tan α at one "
        "instant with span L = 2 m and diagonal angle α. Design strength is 0.87 of nominal. "
        "Times identify combined peaks. Transfer into the wall remains unverified."
    )

    section("Plate interaction under concurrent forces", True)
    text(
        "The 600 mm wall has two reinforcement curtains. Its central plate is 55 mm thick "
        "through storey 5 and 36 mm above, with Fy = 345 MPa. The chart compares interaction "
        "of axial force, bending and shear. The vertical line marks unity."
    )
    values = [
        (
            m,
            float(ratio(m, "Plate", "N–M–V at 0.9 Fy", ".6f")),
            float(ratio(m, "Plate", "N–M–V at 1.1 Fy", ".6f")),
        )
        for m in LAYOUTS
    ]
    p = text(style="Data")
    image = p.add_run().add_picture(chart(values), width=Inches(6.5))
    image._inline.docPr.set(
        "descr",
        "Plate interaction. All seven 0.9 Fy peaks exceed 1. "
        "Only M2 exceeds 1 in the sampled 1.1 Fy comparison.",
    )
    source(
        ("Plate comparisons", here + "Decisions63.csv"),
        ("Earlier all-state bounds", base + "REVIEW_62/PlateSummary62.csv"),
    )
    text(
        "All seven layouts exceed the 0.9 Fy reference. The 1.1 Fy comparison changes both "
        "strength and sampling. M2 reached 1.072198 even at this higher strength. M0 remains "
        "inconclusive at that strength. M2 has a confirmed exceedance."
    )
    section("M1 and M3 histories at 375 cuts per layout")
    text(
        "The two new intervals have exact all-state results for both strengths. Four cuts in M1 "
        "and five in M3 exceed 0.9 Fy. No cut exceeds 1.1 Fy. The peaks on each basis can "
        "occur at different times."
    )
    cut_rows = []
    for m in NEW:

        def value(basis, criterion):
            found = [
                float(r["use"])
                for r in data[m + "WallYield"]
                if r["basis"] == basis and r["criterion"] == criterion
            ]
            require(len(found) == 375, (m, criterion))
            return format(max(found), ".6f")

        cut_rows.append(
            [
                m,
                value("sampled_f32", "NMV_0.9Fy"),
                value("all_f64", "NMV_0.9Fy"),
                value("sampled_f32", "NMV_1.1Fy"),
                value("all_f64", "NMV_1.1Fy"),
                value("all_f64", "RC_only"),
            ]
        )
    grid(
        [
            "Case",
            "0.9 Fy\nsampled",
            "0.9 Fy\nall states",
            "1.1 Fy\nsampled",
            "1.1 Fy\nall states",
            "RC shear\nall states",
        ],
        [0.55, 1.15, 1.15, 1.15, 1.15, 1.35],
        cut_rows,
    )
    source(cite("M1WallYield"), cite("M3WallYield"))
    text(
        "At the same instant, total shear is the sum of reinforced concrete (RC), plate and "
        "coupling links. Subtracting plate alone leaves RC plus links. The table isolates RC "
        "on its net area. A separate stress reference using 80% of pier length reaches 1.67574 "
        "in M1 and 1.70484 in M3."
    )
    text(
        "Full bond is a modelling assumption. The encasement still needs a plate buckling "
        "check before its restraint can be credited under the AISC benchmark."
    )
    source(
        cite("M1WallSummary"),
        cite("M3WallSummary"),
        ("AISC 341-22 §§H6.5b and H6.5c", AISC),
    )
    return doc


def main():
    """[REF docs/source/docs/validation/20261231_REVIEW63/word63.py.md] Produce a deterministic DOCX and check the native tables before writing."""
    parser = argparse.ArgumentParser(description=__doc__)
    published = STUDY / "REVIEW_63"
    default = published if (published / "JointSummary63.csv").is_file() else HERE.parent
    parser.add_argument("--tables", type=Path, default=default)
    parser.add_argument("--output", type=Path, default=HERE / "Trial3_Review63.docx")
    args = parser.parse_args()
    stream = io.BytesIO()
    comparison(collect(args.tables)).save(stream)
    result = io.BytesIO()
    with zipfile.ZipFile(stream) as src, zipfile.ZipFile(result, "w") as dst:
        for name in sorted(src.namelist()):
            entry = zipfile.ZipInfo(name, (2026, 12, 31, 0, 0, 0))
            entry.create_system = 0
            dst.writestr(entry, src.read(name), compress_type=zipfile.ZIP_DEFLATED)
    require(len(Document(result).tables) == 7, "native tables")
    data = result.getvalue()
    with args.output.open("xb") as target:
        target.write(data)
    print(args.output.name, len(data), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
