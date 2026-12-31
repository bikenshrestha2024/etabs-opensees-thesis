"""[REF docs/source/docs/validation/20261231_REVIEW62/word62.py.md]
Rebuild Review 62 from the repository root with Python 3.12 and python-docx 1.2.0.
Use --tables for a flat Review 62 folder or its grouped offline draft directory.
The published tables in Reviews 57–61 and NONLINEAR_STRENGTH stay in place.
All 33 source CSVs are pinned with an aggregate hash after line normalization.
The output must be a new file. No solver or live file access.
"""

import argparse
import csv
import hashlib
import io
import zipfile
from pathlib import Path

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
LAYOUTS = ("M0", "M2", "M4", "M5", "M6")
GITHUB = "https://github.com/bikenshrestha2024/etabs-opensees-thesis/"
NBC = (
    "https://giwmscdnone.gov.np/media/files/"
    "NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=78"
)
AISC = "https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180"
MANDER = "https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)"
EVIDENCE = "e934f549aa4b14e967f6d3b24299ec56ba94e39e79035ff9fb52af5b6efd40a9"


def require(condition, item):
    """[REF docs/source/docs/validation/20261231_REVIEW62/word62.py.md]"""
    if not condition:
        raise ValueError(f"Evidence mismatch for {item}")


def only(rows):
    """[REF docs/source/docs/validation/20261231_REVIEW62/word62.py.md]"""
    (row,) = rows
    return row


def collect(root):
    """[REF docs/source/docs/validation/20261231_REVIEW62/word62.py.md] Validate the archived summaries against recorded states and review tables."""
    groups = {
        "Interaction": ["ColumnEnvelope", "ColumnCages", "ColumnDemand"],
        "Restraint/Tables": ["RestraintBounds", "BeamRestraint", "WallRestraint"],
        "Joints/Data": ["JointSummary", "JointDirections", "JointCages"],
        "Wall": ["PlateSummary", "PlateFlags", "HeaderSummary"],
    }
    paths = {}
    for folder, names in groups.items():
        for key in names:
            name = key + "62.csv"
            paths[key] = (
                root / name if (root / name).is_file() else root / folder / name
            )

    for key in ["Elastic", "Inputs"]:
        paths[key] = STUDY / "REVIEW_57" / ("T3_" + key + "57.csv")
    for key in ["ColumnBasis", "BeamChanges", "WallPartition", "Snapshot"]:
        paths[key] = STUDY / "REVIEW_61" / (key + "61.csv")
    for key in ["References", "Six_Legs"]:
        paths[key] = STUDY / "NONLINEAR_STRENGTH" / (key + ".csv")
    for m, rev in zip(LAYOUTS, (60, 59, 58, 59, 59), strict=True):
        for key in ("Window", "Peaks", "Device"):
            if key == "Device" and m in ("M0", "M5"):
                continue
            paths[m + key] = STUDY / f"REVIEW_{rev}/{m}{key}{rev}.csv"

    signature = hashlib.sha256()
    tables = {}
    for key, path in sorted(paths.items()):
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        signature.update(key.encode("ascii") + hashlib.sha256(raw).digest())
        tables[key] = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    require(len(paths) == 33 and signature.hexdigest() == EVIDENCE, "source CSVs")
    for key in [
        "PlateSummary",
        "HeaderSummary",
        "ColumnEnvelope",
        "ColumnBasis",
        "WallPartition",
    ]:
        require(tuple(r["layout"] for r in tables[key]) == LAYOUTS, key)
    for m, c, w in zip(
        LAYOUTS, tables["ColumnBasis"], tables["WallPartition"], strict=True
    ):
        snap = only(x for x in tables["Snapshot"] if x["layout"] == m)
        model = only(x for x in tables["Inputs"] if x["layout"] == m)
        run = only(tables[m + "Window"])
        require(
            run["states"] == c["states"] == w["states"] == snap["states"]
            and run["job"] == c["job"] == w["job"] == model["job"]
            and model["model_sha256"] == run["model"] == snap["model_sha256"]
            and run["finished_sha256"]
            == snap["finished_sha256"]
            == c["finished_sha256"]
            and snap["axis"] == "XY"
            and run["relaxed"] == "0"
            and c["confined_time_status"] == "ARGMAX_NOT_EXPORTED"
            and all(
                x["over"] == "0" for x in tables[m + "Peaks"] if x["role"] == "Screen"
            ),
            m,
        )
    require(
        sum(int(x["within_bound"]) for x in tables["PlateSummary"]) == 1872,
        "plate cuts",
    )
    require(len(tables["JointDirections"]) == 900, "joint map")
    require(sum(int(x["zones"]) for x in tables["BeamRestraint"]) == 1778, "beam zones")
    require(
        sum(int(x["sampled_over_nominal"]) for x in tables["HeaderSummary"]) == 382,
        "headers",
    )
    return tables


def node(tag, **attrs):
    """[REF docs/source/docs/validation/20261231_REVIEW62/word62.py.md]"""
    element = OxmlElement("w:" + tag)
    for key, value in attrs.items():
        element.set(qn("w:" + key), str(value))
    return element


def comparison(data):
    """[REF docs/source/docs/validation/20261231_REVIEW62/word62.py.md]"""
    doc = Document()
    doc.core_properties.title = "Trial 3 member checks across five layouts"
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
    head.add_run("OpenSees Studio     /     Damped outriggers     /     Review 62")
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
    here = base + "REVIEW_62/"

    def cite(code):
        return code + "62.csv", here + code + "62.csv"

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

    text("Trial 3 member checks across five layouts", "Title")
    text(
        "All 102 project screens stayed within limits. Separate strength comparisons still flag "
        "M2 plate interaction, coupling beams in all five layouts, braces and columns. "
        "These short earthquake intervals cannot establish overall member acceptance."
    )
    window_rows = []
    for m in LAYOUTS:
        run = only(data[m + "Window"])
        window_rows.append(
            [
                m,
                at("Snapshot", m)["event"],
                run["start_s"] + "–" + run["end_s"],
                f(run, "states", ",.0f"),
                *[format(100 * float(run[k]), ".3f") for k in ("drift_X", "drift_Y")],
            ]
        )
    grid(
        [
            "Case",
            "Earthquake",
            "Record time (s)",
            "States",
            "X drift (%)",
            "Y drift (%)",
        ],
        [0.60, 1.23, 1.54, 0.83, 1.15, 1.15],
        window_rows,
        (0, 1),
    )
    source(
        *[(f"Review {i}", base + f"REVIEW_{i}") for i in (58, 59, 60)],
        "Window and Peaks tables",
    )
    text(
        "The XY intervals cover 13,868 saved states at the ultimate limit state. Drift is the peak "
        "between adjacent storeys. M1, M3 and full-record performance remain unreviewed."
    )
    section("Column compression and biaxial bending")
    text(
        "Each layout has 450 columns, 1,300 mm square. M45 denotes 45 MPa cube strength. "
        "The model assumes a factor of 0.80, giving 36 MPa before confinement. "
        "The four column cages give confined core peaks of 56.41–62.64 MPa."
    )
    grid(
        [
            "Case",
            "Peak load\n(kN)",
            "Over\n30,420 kN",
            "Over\n39,200 kN",
            "Load /\n0.80 P₀",
            "Design\nPMM",
            "Confined\nPMM",
        ],
        [0.55, 1, 1, 1, 0.95, 0.95, 1.05],
        [
            [
                r["layout"],
                f(r, "max_compression_kN", ",.0f"),
                r["over_reference"],
                r["over_ceiling"],
                f(r, "cap_080P0_use"),
                f(at("ColumnBasis", r["layout"]), "design_peak"),
                f(r, "sampled_confined_PMM_reported"),
            ]
            for r in data["ColumnEnvelope"]
        ],
    )
    source(
        cite("ColumnEnvelope"),
        cite("ColumnDemand"),
        ("ColumnBasis61.csv", base + "REVIEW_61/ColumnBasis61.csv"),
    )
    text(
        "Counts use the project’s 0.40 fck Ag factored-design reference at recorded forces. Even at "
        "M50 and 1,400 mm square, 14 M5 and seven M6 columns exceed it. The load ratio uses "
        "each cage’s axial strength P₀ with plain concrete and steel."
    )
    text(
        "PMM combines axial load and bending about both axes. The sampled design check flags "
        "21 column ends across the five layouts. None also exceeds the 30,420 kN reference. "
        "The archived confined peaks have no recorded times and cannot clear the design flags."
    )
    source(
        ("NBC 105:2025 Annex A §1.2, p. 55 (cube strength)", nbc(55)),
        cite("ColumnCages"),
    )

    section("Beam–column joint shear", True)
    text(
        "Each layout has 450 joints in two directions. For each reviewed layout, 864 of 900 "
        "directions have a column above the joint. Its lower-end shear envelope bounds the "
        "column term. No direct history of joint shear or distortion was available."
    )
    text(
        "The last four columns show required link area divided by assumed available area. "
        "The base case credits the main beam bars in both loading directions. The side-bar "
        "test includes the more heavily reinforced half of each beam end. Both use Fe550 ties."
    )
    joint_rows = []
    for i in range(7):
        m = f"M{i}"
        x, y = [at("JointSummary", m, direction=d) for d in "XY"]
        joint_rows.append(
            [
                m,
                f(x, "T3_elastic_combined_max_both_axes"),
                *[
                    f(r, s) if r[s] else "Pending"
                    for s in ("base_max_link_use", "side_max_link_use")
                    for r in (x, y)
                ],
            ]
        )
    grid(
        [
            "Case",
            "Elastic peak\nboth axes",
            "Base X",
            "Base Y",
            "Side bars X",
            "Side bars Y",
        ],
        [0.55, 1.20, 1.10, 1.10, 1.27, 1.28],
        joint_rows,
    )
    source(
        cite("JointSummary"),
        cite("JointDirections"),
        ("Elastic checks", base + "REVIEW_57/T3_Elastic57.csv"),
    )
    text(
        "The elastic peak includes the separate column-to-beam moment check. For shear, the "
        "bound adds the magnitude of possible adverse column shear to 1.25 fy Ast. Ast uses "
        "one beam face for exterior loading or opposite top and bottom bars for interior loading."
    )
    section("The highest bound occurs at storey 13 in M4")
    text(
        "In X, beams 403 and 1110 meet columns 149 below and 148 above. With a 950 × 1,300 mm "
        "effective area and no confinement increase, joint resistance is 8,285 kN against an "
        "upper demand of 10,139 kN. This needs 3,372 mm² of the assumed 10,179 mm² of links."
    )
    text(
        "The side-bar test needs about 528.5 MPa of tie strength. At 415 MPa, four X "
        "directions exceed unity above columns 9, 29, 129 and 149 in each interval. Crediting "
        "three or four confining faces at 1.2 or 1.5 lowers the Fe550 side-bar maximum to 0.365165."
    )
    text(
        "The ratio for minimum confinement reaches 0.93757 at a 300 mm cell. This assumes "
        "the weaker adjacent cage continues through the depth of the shallowest beam. Actual "
        "tie continuity and confinement at the beam faces remain unverified."
    )
    text(
        "The 36 roof directions have no upper column. Setting column shear to zero cannot bound "
        "a reversal. The roof waiver covers moment capacity only."
    )
    source(
        ("NBC 105:2025 Annex A, Eq. 4.3.3 and §§4.4.1.1–4.4.1.3, 4.4.4", nbc(68)),
        cite("JointCages"),
    )

    section("Beam and wall restraint", True)
    text(
        "The fixed-strain comparison assumes at least one working outer hoop in each direction. "
        "It divides recorded compression strains by a lower bound on the terminal strain under "
        "that assumption. The archived beam values use corner bars. Wall values cover web and "
        "end panels. Separate samples can refer to different locations."
    )
    bounds = []
    for m in LAYOUTS:
        beam, wall = [
            at("RestraintBounds", m, region=r) for r in ("BEAM", "WALL_END_ZONE")
        ]
        bounds.append(
            [
                m,
                *[
                    f(r, k)
                    for r in (beam, wall)
                    for k in (
                        "native_over_conditional_limit_floor_upper",
                        "sample_over_conditional_limit_floor_upper",
                    )
                ],
            ]
        )
    grid(
        [
            "Case",
            "Beam bound\nrecorded",
            "Beam bound\nsampled",
            "Wall bound\nrecorded",
            "Wall bound\nsampled",
        ],
        [0.6, 1.47, 1.48, 1.47, 1.48],
        bounds,
    )
    source(cite("RestraintBounds"), cite("BeamRestraint"), cite("WallRestraint"))
    text(
        "The largest bound is 0.97250 for M2 beam samples. Strain at peak concrete stress "
        "occurs before the terminal limit. A ratio below one can include post-peak response. "
        "The wall limit is a reporting threshold. The wall material model does not stop there."
    )
    text(
        "The model assumes two reinforcement curtains in a 600 mm wall. The six pier groups "
        "represent 450 boundary ends. Restraint through the central plate remains unverified. "
        "On 416 beams, 770 of 1,778 zones have fewer outer bars than hoop legs. Another 554 "
        "zones lack exact opposite alignment under the straight-leg assumption."
    )
    source(
        ("Mander et al. (1988), Eqs. 5, 22–24 and 29", MANDER),
        ("Project model", "docs/validation/20261231_REVIEW60"),
    )
    section("Receiver beams, braces and dampers")
    text(
        "The new schedule changes only 28 storey 13 receivers from four to six Ø16 legs at 100 mm. "
        "The beams remain 950 × 1,150 mm. At the same forces, M5 beam 287 changes from "
        "0.91206 to 0.82305 in shear and torsion. The revised hoops and proposed support bars "
        "have no matching nonlinear result."
    )
    text(
        "At the cap truss, M6 beam 608 reached 0.999933 in the elastic check with 30% residual "
        "brace compression. That leaves little margin. Zero residual compression remains open."
    )
    text(
        "The CHS 406.4 × 20 mm braces in M4, M5 and M6 exceeded the compression reference. "
        "M5 peaked at 1.08784. M0 and M2 had no braces."
    )
    p = text("The dampers used Cd = 5,200 kN(s/m)")
    p.add_run("0.4").font.superscript = True
    p.add_run(
        " and α = 0.4 throughout M2, M4 and both M6 levels. "
        "M2 had the highest terminal force (2,059 kN) and travel (23.80 mm) in these intervals."
    )
    source(
        ("Beam changes", base + "REVIEW_61/BeamChanges61.csv"),
        ("Strength tables", base + "NONLINEAR_STRENGTH"),
        ("Review 57", base + "REVIEW_57"),
        "Device tables in Reviews 58–59",
    )

    section("Wall and steel plate interaction", True)
    text(
        "At 1.1 Fy, 1,872 of 1,875 cuts stay within unity. One M2 cut at the base exceeds unity "
        "at 4.3425 s. Two cuts remain open at storey 1, one in M0 and one in M2. "
        "At 0.9 Fy, 29 cuts exceed unity. The plate yield stress Fy is 345 MPa."
    )
    grid(
        [
            "Case",
            "0.9 Fy\nall states",
            "Cuts over 1\nat 0.9 Fy",
            "1.1 Fy\nsampled",
            "1.1 Fy\nlower bound",
            "1.1 Fy\nupper bound",
        ],
        [0.55, 1.09, 1.19, 1.09, 1.29, 1.29],
        [
            [
                r["layout"],
                f(r, "original_09_peak"),
                r["over_09"],
                f(r, "sampled_11", ".6f"),
                f(r, "expected_lower"),
                f(r, "expected_upper"),
            ]
            for r in data["PlateSummary"]
        ],
    )
    source(
        cite("PlateSummary"),
        cite("PlateFlags"),
        ("M2 sampled checks", base + "REVIEW_59/M2Peaks59.csv"),
    )
    text(
        "M2 at 0.9 Fy reached 1.49658 sampled and 1.49698 across all states. The 1.1 Fy bounds "
        "use 13 concurrent states per cut and the all-state peak. With r = 0.9 / 1.1, moment "
        "and squared axial terms scale by at most r and r² respectively."
    )
    text(
        "The fully bonded model uses 55 mm at storeys 1–5 and 36 mm above. Total shear minus "
        "plate includes reinforced concrete (RC) and links. RC alone peaked at 0.73163 on net "
        "area. The stiffening effect of encasement against plate buckling remains unverified."
    )
    source(
        ("WallPartition61.csv", base + "REVIEW_61/WallPartition61.csv"),
        ("AISC 341-22 §§H6.5b and H6.5c (buckling benchmark)", AISC),
    )
    section("Coupling beam forces govern over rotation")
    text(
        "For 600 × 1,500 mm beams, 382 of 500 sampled combined checks exceed nominal strength. "
        "The project uses |V| + 2|M| / L + |N| tan α at one instant for shear V, moment M, axial "
        "force N, span L = 2 m and diagonal angle α."
    )
    grid(
        [
            "Case",
            "Rotation\nratio",
            "Design\nratio",
            "Nominal\nratio",
            "Over nominal\nout of 100",
            "Beam /\nstorey",
            "Time (s)",
        ],
        [0.5, 0.91, 0.85, 0.94, 1.27, 1.02, 1.01],
        [
            [
                r["layout"],
                f(r, "peak_rotation_ratio"),
                f(r, "sampled_combined_design"),
                f(r, "sampled_combined_nominal"),
                r["sampled_over_nominal"],
                r["combined_beam"] + " / " + r["storey"],
                f(r, "record_s", ".3f"),
            ]
            for r in data["HeaderSummary"]
        ],
    )
    source(
        cite("HeaderSummary"), ("NBC 105:2025 Annex A §5.5(2)–(3), Table 4.3", nbc(78))
    )
    text(
        "Times identify combined peaks. Rotation has a separate limit. Design strength is 0.87 "
        "of nominal. Table 4.3 stops at Fe500, so anchoring Fe550 diagonals for 1.5 times their "
        "development length within 1,920 mm remains unverified."
    )

    return doc


def main():
    """[REF docs/source/docs/validation/20261231_REVIEW62/word62.py.md] Produce a deterministic DOCX and check the native tables before writing."""
    parser = argparse.ArgumentParser(description=__doc__)
    published = STUDY / "REVIEW_62"
    default = published if (published / "JointSummary62.csv").is_file() else HERE.parent
    parser.add_argument("--tables", type=Path, default=default)
    parser.add_argument("--output", type=Path, default=HERE / "Trial3_Review62.docx")
    args = parser.parse_args()
    stream = io.BytesIO()
    comparison(collect(args.tables)).save(stream)
    result = io.BytesIO()
    with zipfile.ZipFile(stream) as src, zipfile.ZipFile(result, "w") as dst:
        for name in sorted(src.namelist()):
            entry = zipfile.ZipInfo(name, (2026, 12, 31, 0, 0, 0))
            entry.create_system = 0
            dst.writestr(entry, src.read(name), compress_type=zipfile.ZIP_DEFLATED)
    require(len(Document(result).tables) == 6, "native tables")
    data = result.getvalue()
    with args.output.open("xb") as target:
        target.write(data)
    print(args.output.name, len(data), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
