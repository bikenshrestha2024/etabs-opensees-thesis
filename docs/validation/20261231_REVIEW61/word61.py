"""[REF docs/source/docs/validation/20261231_REVIEW61/word61.py.md]
Build only the Review 61 Word comparison from checked tables. No analysis.

Run from the repository root with Python 3.12 and python-docx 1.2.0.
Use --columns and --walls for nonstandard paths, --output for a fresh DOCX.
Existing files are never replaced. The rendered data snapshot must match.
"""

import argparse
import csv
import hashlib
import io
import json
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
EVIDENCE = "97c6ee391b60a029cd95fd7985397cddedd0cb335a5c6b39cdf1cc98f531292d"


def require(condition, item):
    """[REF docs/source/docs/validation/20261231_REVIEW61/word61.py.md]"""
    if not condition:
        raise ValueError(f"Evidence mismatch for {item}")


def only(rows):
    """[REF docs/source/docs/validation/20261231_REVIEW61/word61.py.md]"""
    (row,) = rows
    return row


def check_bars(receivers, read):
    """[REF docs/source/docs/validation/20261231_REVIEW61/word61.py.md]"""
    directory = Path("docs/validation/20261230_FINAL_SIZES/Tables")
    sections = {x["id"]: x for x in read(directory / "Sections.csv")}
    ids = {r["beam"] for r in receivers if r["storey"] == "13"}
    require(len(ids) == 28, "storey 13 receiver count")
    changes, gaps = [], []
    for row in read(directory / "Map.csv"):
        if row["kind"] != "BEAM":
            continue
        section = sections[row["matched_id"]]
        legs = int(section["legs_y"])
        if row["member"] in ids:
            require(
                legs == 6
                and float(section["link_mm"]) == 16
                and float(section["pitch_mm"]) == 100,
                "six-leg schedule",
            )
            changes.append((row["member"], row["zone"]))
        y = [x[1] for x in json.loads(section["fibres_y_z_mm_area_mm2"])]
        if min(y.count(max(y)), y.count(min(y))) < legs:
            gaps.append(row["member"])
    require(
        len(set(changes)) == 84 and len(gaps) == 770 and len(set(gaps)) == 416,
        "beam tie counts",
    )


def collect(args):
    """[REF docs/source/docs/validation/20261231_REVIEW61/word61.py.md]"""
    digests = []

    def read(path):
        # LF-normalized CSV hashes let the same release work with Windows checkouts.
        data = path.read_bytes().replace(b"\r\n", b"\n")
        digests.append(hashlib.sha256(data).digest())
        return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))

    def table(name):
        return read(STUDY / (name + ".csv"))

    inputs = {x["layout"]: x for x in table("REVIEW_57/T3_Inputs57")}
    members = table("NONLINEAR_STRENGTH/Members")
    refs = table("NONLINEAR_STRENGTH/References")
    sampled = only(x for x in refs if x["member"] == "Steel plates")
    remainder = only(
        x for x in members if x["compared"].startswith("Shear in the concrete")
    )
    columns = read(args.columns)
    walls = read(args.walls)
    for data in (columns, walls):
        require(
            tuple(r["layout"] for r in data) == LAYOUTS, "five unique reviewed layouts"
        )
    histories, devices, frames, partitions, interactions = [], [], [], [], []
    for col, wall in zip(columns, walls):
        m = col["layout"]
        model = inputs[m]
        rev = col["source_review"]

        def archived(kind):
            return table(f"REVIEW_{rev}/{m}{kind}{rev}")

        run = only(archived("Window"))
        cut = only(archived("WallSummary"))
        peaks = archived("Peaks")
        require(
            run["job"] == col["job"] == wall["job"] == model["job"] == cut["job"]
            and run["finished_sha256"] == col["finished_sha256"]
            and run["model"] == model["model_sha256"] == cut["model_sha256"]
            and run["states"] == col["states"] == wall["states"] == cut["states"]
            and cut["cuts"] == wall["cuts"] == "375"
            and col["ends"] == "900"
            and col["confined_time_status"] == "ARGMAX_NOT_EXPORTED"
            and not col["confined_record_s"]
            and model["axis"] == "XY"
            and float(run["relaxed"]) == 0
            and float(run["tolerance"]) == 1e-7,
            m,
        )
        screens = [p for p in peaks if p["role"] == "Screen"]
        require(screens and all(int(p["over"]) == 0 for p in screens), m + " screens")
        name = f"{m} {model['event']} XY"
        histories.append(
            [
                m,
                model["event"],
                f"{run['start_s']}–{run['end_s']}",
                f"{int(run['states']):,}",
                str(len(screens)),
                f"{100 * float(run['drift_X']):.3f}",
                f"{100 * float(run['drift_Y']):.3f}",
            ]
        )
        if int(model["FVD"]):
            d = archived("Device")
            require(
                len(d) == int(model["FVD"])
                and float(model["Cd"]) == 5200
                and float(model["alpha"]) == 0.4
                and all(x["job"] == run["job"] for x in d),
                m + " devices",
            )
            devices.append(
                [
                    m,
                    model["FVD"],
                    *[
                        format(max(float(x[k]) for x in d), fmt)
                        for k, fmt in (
                            ("peak_kN", ",.1f"),
                            ("terminal_mm", ".2f"),
                            ("force_use", ".4f"),
                            ("stroke_use", ".4f"),
                        )
                    ],
                ]
            )
        frames.append(
            [
                m,
                f"{col['design_column']} / {col['design_end']}",
                col["design_storey"],
                f"{float(col['design_record_s']):.3f}",
                f"{float(col['design_peak']):.5f}",
                col["design_above"],
                f"{float(col['confined_reported']):.5f}",
            ]
        )
        require(abs(float(wall["expected_MPa"]) - 7.47312) < 1e-5, "RC denominator")
        partitions.append(
            [
                m,
                *[
                    f"{float(v):.5f}"
                    for v in (
                        remainder[name],
                        wall["RC_peak_ratio"],
                        cut["RC_stress_reference"],
                        cut["NMV_reference"],
                        sampled[name],
                    )
                ],
            ]
        )
        interactions.append(
            [
                m,
                *[
                    f"{float(cut[k]):.5f}"
                    for k in (
                        "rotation_screen",
                        "diagonal_shear_ref",
                        "sampled_combined_ref",
                    )
                ],
            ]
        )
    require(sum(int(r[4]) for r in histories) == 102, "screen count")
    require([d[0] for d in devices] == ["M2", "M4", "M6"], "damped layouts")
    receiver = table("REVIEW_59/M5Receiver59")
    check_bars(receiver, read)
    beam = only(
        x
        for x in table("NONLINEAR_STRENGTH/Six_Legs")
        if x["run"] == "M5 Gorkha XY" and x["beam"] == "287"
    )
    require(
        beam["legs_now"] == "4"
        and beam["storey"] == "13"
        and abs(
            float(beam["use_now"])
            - float(
                only(r for r in receiver if r["beam"] == "287")[
                    "sampled_equivalent_use"
                ]
            )
        )
        < 1e-6,
        "beam 287",
    )
    cap = only(
        x
        for x in table("REVIEW_57/T3_Elastic57")
        if x["layout"] == "M6" and x["family"] == "beams"
    )
    require(
        cap["id"] == "608" and round(float(cap["highest"]), 6) == 0.999933, "cap truss"
    )
    require(
        len(digests) == 28
        and hashlib.sha256(b"".join(sorted(digests))).hexdigest() == EVIDENCE,
        "28 source CSVs. Restore the Review 61 snapshot or re-review the narrative.",
    )
    return histories, devices, frames, partitions, interactions, beam


def node(tag, **attrs):
    """[REF docs/source/docs/validation/20261231_REVIEW61/word61.py.md]"""
    element = OxmlElement("w:" + tag)
    for key, value in attrs.items():
        element.set(qn("w:" + key), str(value))
    return element


def comparison(data):
    """[REF docs/source/docs/validation/20261231_REVIEW61/word61.py.md]"""
    histories, devices, frames, partitions, interactions, beam = data
    doc = Document()
    doc.core_properties.title = "Trial 3 nonlinear response across five layouts"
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
    head.add_run("OpenSees Studio     /     Damped outriggers     /     Review 61")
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
                    if suffix == NBC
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
                node(edge, w=65 if edge in ("top", "bottom") else 80, type="dxa")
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
                r = p.add_run(value)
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
    text("Trial 3 nonlinear response across five layouts", "Title")
    text(
        "All 102 project screens stayed within their limits in five short earthquake intervals. "
        "Member acceptance remains open. Column, brace, wall, plate and coupling beam comparisons "
        "exceeded separate references. The revised beam hoops have no matching nonlinear result."
    )
    section("Scope of the comparison")
    text(
        "Each row covers one critical XY interval at the ultimate limit state. M1 and M3 have "
        "no reviewed result in this comparison. The intervals cannot establish full-record performance."
    )
    grid(
        [
            "Case",
            "Earthquake",
            "Record time (s)",
            "States",
            "Screens",
            "X drift (%)",
            "Y drift (%)",
        ],
        [0.48, 1.08, 1.27, 0.64, 0.69, 1.17, 1.17],
        histories,
        (0, 1),
    )
    source(
        *[(f"Review {n}", base + f"REVIEW_{n}") for n in (58, 59, 60)],
        "Window and Peaks tables",
    )
    text(
        "Drifts are peak interstorey ratios. The largest was 0.942% in M0 against the project "
        "limit of 2.5%. The solver kept the 10⁻⁷ m tolerance throughout all five intervals."
    )
    section("Damper demand was highest in M2 under Kocaeli")
    p = text("The fluid viscous dampers used Cd = 5,200 kN(s/m)")
    p.add_run("0.4").font.superscript = True
    p.add_run(
        " and α = 0.4. M6 used the same coefficient at storeys 13 and 25. "
        "M0 and M5 had no dampers."
    )
    grid(
        [
            "Case",
            "Devices",
            "Terminal force\n(kN)",
            "Terminal travel\n(mm)",
            "Force ratio\nwith margins",
            "Travel ratio\nwith margins",
        ],
        [0.56, 0.8, 1.27, 1.33, 1.27, 1.27],
        devices,
    )
    source(
        ("Trial 3 inputs", base + "REVIEW_57/T3_Inputs57.csv"),
        "Device tables in Reviews 58 and 59",
    )
    text(
        "The ratios include margins against assumed ratings of 3,000 kN and ±125 mm. "
        "Force and travel peaks can occur on different devices at different times. Terminal travel "
        "does not establish internal piston stroke."
    )
    text(
        "For the same Gorkha interval, replacing 40 of M5’s 112 braces with dampers in M6 "
        "reduced X drift by 17.1% and raised Y drift by 4.0%. This compares complete layouts. "
        "The three different motions cannot establish an optimum coefficient."
    )

    section("Beam changes since the recorded runs", True)
    text(
        "All five runs used four-leg hoops in 28 receiver beams at storey 13. Only these "
        "950 × 1,150 mm beams change to six legs in the M0–M6 schedule, still Ø16 at 100 mm."
    )
    text(
        f"In M5, beam 287 reached a shear and torsion ratio of {float(beam['use_now']):.5f}. "
        f"With the same forces, six legs give {float(beam['use_six_legs']):.5f}. "
        "This estimates the change in resistance. A separate model would be needed to test redistribution."
    )
    text(
        "At the cap truss, M6 beam 608 reached 0.999933 in the linear frame check with "
        "30% residual brace compression. It has little margin under that assumption. "
        "The zero-residual case remains unresolved."
    )
    source(
        ("Storey 13 schedule", "docs/validation/20261231_SIX_LEGS"),
        ("Six_Legs.csv", base + "NONLINEAR_STRENGTH/Six_Legs.csv"),
        ("Elastic checks", base + "REVIEW_57/T3_Elastic57.csv"),
    )
    section("Column interaction depends on the strength basis")
    text(
        "The design check combines axial force and biaxial bending at 900 ends of 1,300 mm "
        "square columns per layout. Counts above unity use unconfined design strength."
    )
    grid(
        [
            "Case",
            "Column / end",
            "Storey",
            "Design\ntime (s)",
            "Design\npeak",
            "Ends\nabove 1",
            "Confined\npeak",
        ],
        [0.58, 1.24, 0.67, 1.0, 0.95, 0.89, 1.17],
        frames,
        (0, 1),
    )
    source(
        "ColumnBasis61.csv",
        ("Strength comparisons", base + "NONLINEAR_STRENGTH/Members.csv"),
    )
    text(
        "The time and location identify the sampled design peak. The confined maximum was "
        "reported separately without its time. Its value cannot be assigned to the design peak instant."
    )
    section("Confinement and brace limits")
    text(
        "M45 denotes 45 MPa cube strength. The model assumes a factor of 0.80, giving 36 MPa "
        "before confinement. The M50 cube limit would give 40 MPa on the same basis."
    )
    text(
        "The outer layer has fewer bars than hoop legs in 770 zones on 416 beams. Proposed "
        "support bars require a separate model. Wall boundary restraint also needs verification."
    )
    text(
        "CHS 406.4 × 20 mm braces exceeded the compression reference in M4, M5 and M6. "
        "M5 reached 1.08784 while its post-buckling shortening ratio was 0.21503. "
        "The model omits local buckling and fracture. M0 and M2 had no braces."
    )
    source(
        ("NBC 105:2025 Annex A.1.2, p. 55 (cube strength)", NBC),
        ("Bar schedules", "docs/validation/20261230_FINAL_SIZES/Tables"),
        ("Brace references", base + "NONLINEAR_STRENGTH/References.csv"),
    )

    section("Wall shear and plate interaction", True)
    text(
        "The 600 mm wall has two reinforcement curtains and a bonded central plate, "
        "55 mm through storey 5 and 36 mm above. The plate share varies by location and time."
    )
    text(
        "At 375 cuts, total signed shear includes reinforced concrete (RC), steel plate and "
        "coupling links. The earlier sampled total minus plate therefore includes RC plus links."
    )
    grid(
        [
            "Case",
            "RC + links\nsampled",
            "RC only\nall states",
            "RC stress\nreference",
            "Plate 0.9 Fy\nall states",
            "Plate 1.1 Fy\nsampled",
        ],
        [0.58, 1.12, 1.07, 1.15, 1.29, 1.29],
        partitions,
    )
    source(
        "WallPartition61.csv",
        "WallSummary tables in Reviews 58–60",
        ("Sampled checks", base + "NONLINEAR_STRENGTH"),
    )
    text(
        "The first two ratios use net RC area and 7.473 MPa. Only the second isolates RC "
        "at every saved state. The RC stress reference uses 80% of pier length. Saved extrema "
        "cannot reproduce the sampled history of RC plus links."
    )
    text(
        "Plate interaction combines concurrent axial force, moment and shear. The signed "
        "all-state check uses 0.9 Fy and the sampled check uses 1.1 Fy, with Fy = 345 MPa. "
        "Both exceed unity in M2. Plate shear alone peaked at 0.30992 in M5."
    )
    section("Coupling beam rotation and strength")
    text(
        "The 600 × 1,500 mm coupling beams span 2 m. Their rotation screen measures progress "
        "toward the onset of strength loss. Separate force references exceed unity in every layout."
    )
    grid(
        [
            "Case",
            "Rotation screen",
            "Diagonal shear reference",
            "Sampled combined reference",
        ],
        [0.59, 1.40, 2.05, 2.46],
        interactions,
    )
    source("WallSummary and WallHeaders tables in Reviews 58–60")
    text(
        "The nonlinear shear hinge has no separate confined core. Rotation alone cannot "
        "establish diagonal resistance or transfer into the wall. Perfect bond and restraint "
        "are modelling assumptions. These results do not establish physical design acceptance."
    )
    return doc


def main():
    """[REF docs/source/docs/validation/20261231_REVIEW61/word61.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)

    def default(folder, name):
        published = STUDY / "REVIEW_61" / name
        return published if published.exists() else HERE.parent / folder / name

    parser.add_argument(
        "--columns", type=Path, default=default("Columns", "ColumnBasis61.csv")
    )
    parser.add_argument(
        "--walls", type=Path, default=default("Provenance", "WallPartition61.csv")
    )
    parser.add_argument("--output", type=Path, default=HERE / "Trial3_Review61.docx")
    args = parser.parse_args()
    stream = io.BytesIO()
    comparison(collect(args)).save(stream)
    result = io.BytesIO()
    with zipfile.ZipFile(stream) as src, zipfile.ZipFile(result, "w") as dst:
        for name in sorted(src.namelist()):
            entry = zipfile.ZipInfo(name, (2026, 12, 31, 0, 0, 0))
            entry.create_system = 0
            dst.writestr(entry, src.read(name), compress_type=zipfile.ZIP_DEFLATED)
    require(len(Document(result).tables) == 5, "native tables")
    data = result.getvalue()
    with args.output.open("xb") as target:
        target.write(data)
    print(args.output.name, len(data), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
