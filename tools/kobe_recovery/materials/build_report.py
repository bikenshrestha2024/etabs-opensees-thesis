"""Write the M6 material study and the complete parameter and reference appendices."""

import json
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT as VAlign
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

NAVY = "18374F"
TEAL = "006F68"
AMBER = "984319"
INK = "243F50"


def number(v):
    return (
        format(v, ".9g")
        if isinstance(v, float) and v
        else "0"
        if isinstance(v, float)
        else str(v)
    )


def flag(node, key):
    node.append(OxmlElement("w:" + key))


def link(p, href):
    a = OxmlElement("w:hyperlink")
    a.set(qn("r:id"), p.part.relate_to(href, RT.HYPERLINK, is_external=True))
    run = OxmlElement("w:r")
    pr = OxmlElement("w:rPr")
    for k, v in (("color", TEAL), ("u", "single")):
        t = OxmlElement("w:" + k)
        t.set(qn("w:val"), v)
        pr.append(t)
    text = OxmlElement("w:t")
    text.text = "Open source"
    run.extend([pr, text])
    a.append(run)
    p._p.append(a)


def format_run(run, size=11, bold=False, color=INK):
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)


def grid(doc, labels, widths, items, size=9, refs=False, numeric=()):
    table = doc.add_table(rows=0, cols=len(labels))
    table.autofit = False
    for col, width in zip(table.columns, widths, strict=True):
        col.width = Inches(width)
    for i, values in enumerate([labels, *items]):
        row = table.add_row()
        props = row._tr.get_or_add_trPr()
        flag(props, "cantSplit")
        if i == 0:
            flag(props, "tblHeader")
        for j, (text, cell, width) in enumerate(
            zip(values, row.cells, widths, strict=True)
        ):
            cell.width = Inches(width)
            cell.vertical_alignment = VAlign.CENTER
            href = ""
            if isinstance(text, tuple):
                text, href = text
            shade = OxmlElement("w:shd")
            bg = NAVY if i == 0 else ("EAF4F3" if i % 2 else "F6F9FB")
            if i and "Missing" in values:
                bg = "FCECDF"
            shade.set(qn("w:fill"), bg)
            cell._tc.get_or_add_tcPr().append(shade)
            p = cell.paragraphs[0]
            f = p.paragraph_format
            f.line_spacing = 1.0
            f.space_before = f.space_after = Pt(3.5 if refs or size > 9 else 2.6)
            f.keep_with_next = i == 0
            if j in numeric:
                p.alignment = Align.RIGHT
            format_run(
                p.add_run(str(text)),
                size,
                i == 0 or j == 0,
                "FFFFFF" if i == 0 else TEAL if j == 0 else INK,
            )
            if href:
                p.add_run("   ")
                link(p, href)
    return table


def make_doc(data):
    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width = Inches(11.69)
    sec.page_height = Inches(8.27)
    sec.left_margin = sec.right_margin = Inches(0.75)
    sec.top_margin = Inches(0.70)
    sec.bottom_margin = Inches(0.67)
    sec.header_distance = sec.footer_distance = Inches(0.32)
    for k, sz, col in [
        ("Normal", 11, INK),
        ("Heading 1", 22, NAVY),
        ("Heading 2", 14, TEAL),
    ]:
        sty = doc.styles[k]
        sty.font.name = "Calibri"
        sty.font.size = Pt(sz)
        sty.font.color.rgb = RGBColor.from_string(col)
        sty.paragraph_format.space_before = Pt(6 if k == "Heading 2" else 0)
        sty.paragraph_format.space_after = Pt(6)
        sty.paragraph_format.line_spacing = 1.08
    doc.core_properties.title = "M6 damped outrigger | Material basis and validation"
    doc.core_properties.author = "M6 research project"
    doc.core_properties.subject = "Direct XY and YX, validation checkpoint"
    header = sec.header.paragraphs[0]
    format_run(
        header.add_run(
            "M6     /     NONLINEAR RESPONSE HISTORY                              MATERIAL BASIS     •     KOBE XY AND YX                              20 DEC 2026"
        ),
        9,
        True,
        TEAL,
    )
    footer = sec.footer.paragraphs[0]
    format_run(
        footer.add_run(
            "OPENSEESPY     /     RESEARCH CHECKPOINT              Edition "
            + data["id"][:16]
            + "                     3.45 s of 40.94 s                     Page  "
        ),
        9,
        False,
        NAVY,
    )
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    return doc


def main(root):
    data = json.loads((root / "Materials.json").read_bytes())
    tabs = data["tables"]
    rows = data["rows"]
    refs = data["references"]
    val = {x["id"]: x["value"] for x in rows}
    doc = make_doc(data)

    def page(title):
        p = doc.add_heading(title, 1)
        p.paragraph_format.page_break_before = True

    def sub(title):
        doc.add_heading(title, 2)

    def body(text):
        return doc.add_paragraph(text)

    def note(text):
        p = body("")
        p.paragraph_format.space_before = Pt(7)
        format_run(p.add_run(text), 11, True, AMBER)

    doc.add_heading("Which concrete represents the M6 core?", 1)
    note(
        "Keep the current model as a comparison case. Its web concrete reaches 2.21 times the project target in a simulated compression test. A revised law matches the peak but still needs cyclic validation."
    )
    body(
        "The V161 project assignment specifies a 45 MPa compression magnitude [W127]. The active factory takes the 8.09 ksi peak specified for ConcreteCM from PEER 2015/12, Appendix B.3 [W01], and feeds its strength value into a different constitutive law [W02]. That input controls damage initiation. The test below measures the peak produced by the entire law, with transverse stress free to relax."
    )
    sub("Table 1     /     Web concrete at zero transverse stress")
    items = []
    for label, E, threshold, bn, peak, strain in [
        ("Direct · active", "W026", "W024", "W032", "W233", "W234"),
        ("Fitted · trial", "W125", "W238", "W239", "W235", "W236"),
    ]:
        items.append(
            [
                label,
                f"{val[E] / 1000:.3f}",
                f"{val[threshold]:.3f}",
                f"{val[bn]:.6f}",
                f"{val[peak]:.3f}",
                f"{val[strain]:.6f}",
                f"{100 * (val[peak] / val['W237'] - 1):.2f}%".replace(
                    "-0.00%", "0.00%"
                ),
            ]
        )
    grid(
        doc,
        [
            "Web law",
            "E (GPa)",
            "Input (MPa)",
            "Bn",
            "Peak (MPa)",
            "Peak strain",
            "Deviation",
        ],
        [2.15, 1.18, 1.52, 1.14, 1.55, 1.34, 1.31],
        items,
        10,
        numeric=range(1, 7),
    )
    sub("Evidence required before a new tower analysis")
    body(
        "1. Establish the physical target. Reconcile the M45 label with the specified test type, age, cube or cylinder convention, expected strength, drawings and reinforcement. A 45 MPa target in the model is not evidence of measured in-place strength."
    )
    body(
        "2. Reproduce the source example first. Verify units, signs, local axes, strain limits and the material command. Test compression, tension, unloading, biaxial shear and cyclic softening against independent specimens before varying assumptions."
    )
    body(
        "3. Bound each uncertainty with drawings, tests or comparable published data. Compare the pier, an opening and a connected joint at common loading and time steps. Reserve independent cycles or specimens for validation."
    )
    body(
        "4. Freeze the qualified inputs. Compare a fresh XY/YX pair at common times, including force and moment balance, energy, drift and local demand. Only then expand to full-duration records and a matched suite."
    )
    note(
        f"Appendix A lists {len(rows)} records. Use the same ID in the workbook or Materials view to trace the source field, calculation, physical effect and evidence status."
    )
    page("How the wall transfers load through its connections")
    sub("Table 2     /     Assumptions that govern the load path")
    grid(
        doc,
        ["Component", "Current representation", "What the thesis must establish"],
        [1.92, 4.02, 4.25],
        [
            [
                "Piers and jambs",
                "600 mm layered walls. SteelMPF layers use 0.740% in each direction. The target set has 0.838% and 0.524% [W024–W051, W125–W132].",
                "Confirm local axes and bars around every opening. The Matched test changes steel, covers and web together, so it cannot isolate bar effects.",
            ],
            [
                "Boundary zones",
                "FSAM and ConcreteCM in the confined layer. Seven target families span 59.60 to 67.77 MPa [W063–W082, W04–W07].",
                "A cage calculation supplies a strength estimate. Check tie effectiveness, compression strain capacity and mesh dependence before relying on a failure limit.",
            ],
            [
                "Spandrels and coupling beams",
                "Two beam arms meet at a shear spring. The 100 openings use modal demand from the separate steel reference. Eighty exceed the proxy stress trigger [W149–W183].",
                "Verify diagonal groups, anchorage and axial restraint. The Naish table is a secondary transcription. Tsai et al. include 21 restrained specimens among 45 beams [W08–W11, W18].",
            ],
            [
                "Frame and slab",
                "Fibre sections use Concrete01 cover, Concrete04 core and Steel02 bars. Beam and column elements use P–Δ. The 150 mm slab uses ShellDKGQ [F001–F068, W133–W149].",
                "Verify cover strength, ties, joint offsets, torsion and collectors. The beam cover example gives 34.47 MPa in compression [F028]. Model connectivity cannot establish joint shear capacity.",
            ],
            [
                "Steel braces",
                "72 retained axial diagonals with Steel01, 345 MPa yield strength and 1% hardening [F069–F077].",
                "Inspect gussets, member imperfections, out-of-plane buckling and fracture. An axial law alone cannot verify those mechanisms.",
            ],
            [
                "Viscous devices",
                "40 axial Maxwell links at storeys 13 and 25. Nominal Cd = 5,471 kN (s/m)^α, α = 0.4 and K = 362,478 kN/m [F207–F263].",
                "Verify pins, extension stiffness, stroke, available velocity and prototype test data. Use piston speed in the viscous law. Total link work includes spring energy [F11–F13, F16].",
            ],
        ],
        10,
    )
    note(
        "The connectivity audit found a path through 20,730 structural nodes after excluding links, braces and diaphragm ties. It checks topology alone. The local reversal checks how forces move through the assembled joint."
    )
    page("What the connected joint test revealed")
    pic = root / "Window_245_345" / "JointTrial" / "Joint_Cycles.png"
    par = body("")
    par.alignment = Align.CENTER
    par.add_run().add_picture(str(pic), width=Inches(7.50))
    body(
        "Figure 1. Storey 13 reversal under gravity and imposed X displacement. The total cut shear looks similar across the models, while the vertical force imbalance near unloading changes sharply. The lower panels show the opening spring and a device with two support stiffnesses. Source is the saved JointTrial history, with peak drift of 0.020%."
    )
    page("Speed, equilibrium and step refinement")
    sub("Table 3     /     Median solve time for the same 1.60 s joint cycle")
    keep = [
        x
        for x in tabs["Joint tests"]
        if x["Suite"] == "Algorithms"
        and x["Outcome"] == "Completed"
        and x["Drift %"] == 0.02
    ]
    grid(
        doc,
        [
            "Wall",
            "Method",
            "Step (ms)",
            "Solve (s)",
            "Cut shear (kN)",
            "Free force (kN)",
            "Slip 462 (mm)",
        ],
        [1.1, 1.87, 1.08, 1.14, 1.6, 1.76, 1.64],
        [
            [
                x["Wall"].title(),
                x["Solver"],
                str(x["Step ms"]),
                f"{x['Solve s']:.3f}",
                f"{x['Shear kN']:,.1f}",
                f"{x['Free kN']:.6f}",
                f"{x['Slip 462 mm']:.4f}",
            ]
            for x in keep
        ],
        10,
        numeric=range(2, 7),
    )
    body(
        "Three fresh runs per row used the same displacement history. Times exclude assembly, gravity and sampling. With the fitted wall fixed, Krylov–Newton reduced solve time by 33% relative to Newton. The combined reduction relative to Direct Newton was 36%. These percentages apply only to the completed small reversal [A05]."
    )
    sub("Where the imbalance develops")
    body(
        "At node 18544 of pier 392, four adjacent wall cells reproduced the vertical imbalance after commitment. Its onset coincided with a second crack angle at one integration point of cell 118358. Inspect trial stresses immediately before commitment to determine causality. The coincidence does not explain every tower retry [W05, A02]."
    )
    body(
        "At 10 ms with Newton, the separate material study found peak free forces of 88.31 kN for Direct, 82.46 kN for Matched and 0.000231 kN for Fitted. At 5 ms these were 87.63, 83.01 and 0.000237 kN. Even the smallest exceeds the isolated pier comparison level of 0.0001 kN. The connected test needs its own justified criteria."
    )
    sub("Why the faster method remains a candidate")
    body(
        "At 0.060% drift no nominal-stiffness test finished. The fitted Krylov run stopped at 1.030 s on the 10 ms grid and 0.255 s on the 5 ms grid. Two half-stiffness cases finished at 5 ms and failed at 2.5 ms. Inspect beam 379, its end offsets, adjacent slab rotations and the restraints at the cut boundary."
    )
    note(
        "Retain the convergence tolerance, record every rejection and evaluate free forces and moments independently. A smaller solution increment alone cannot qualify the response."
    )
    page("Kobe response at the common checkpoint")
    body(
        "The simultaneous XY and YX trials use the Direct materials. Each orientation reached 3.45 s on the 40.94 s input. Table 4 reports signed largest-magnitude components and absolute centre drift ratios. Peaks in different columns can occur at different times."
    )
    sub("Table 4     /     Original Direct assignment through 3.45 s")
    keys = [
        "Base X kN",
        "Base Y kN",
        "Roof X mm",
        "Roof Y mm",
        "Drift X %",
        "Drift Y %",
        "FVD kN",
    ]
    grid(
        doc,
        [
            "Case",
            "Base X (kN)",
            "Base Y (kN)",
            "Roof X (mm)",
            "Roof Y (mm)",
            "Drift X (%)",
            "Drift Y (%)",
            "FVD (kN)",
        ],
        [0.7, 1.53, 1.53, 1.38, 1.38, 1.22, 1.22, 1.23],
        [
            [x["Input"]] + [format(x[k], ",.4f" if "%" in k else ",.2f") for k in keys]
            for x in tabs["Kobe"]
        ],
        9,
        numeric=range(1, 8),
    )
    sub("The cost of rejected attempts")
    body(
        "From 2.45 to 3.45 s, 136 XY and 80 YX attempts failed. All original targets were eventually reached through subdivision. Rejected attempts consumed about 69% and 62% of outer iterations in that window. Time forecasts based on a short difficult interval can change sharply as the record progresses."
    )
    body(
        "The largest free force and moment magnitudes through 3.45 s were 164.24 kN and 319.21 kN m for XY and 175.21 kN and 465.90 kN m for YX. The energy gaps were below 0.07% in both cases. A small global energy gap can coexist with local imbalance. Check the contributing elements at each peak."
    )
    sub("Device layout and interpretation")
    body(
        "In the six-motion screen, the largest X drift was 0.6360% for B–C and F–G on lines 3 and 4, versus 0.6428% for A–B and G–H. Both arrangements were tested on a reduced tower with nonlinear links. Keep the photographed layout as the baseline. The small difference cannot establish an optimum for the nonlinear tower. See the companion X-bay study, Screen6."
    )
    body(
        "Compare the synchronized base shear and roof displacement loop with the storey deformation, component force–slip cycles, steel and concrete strains and signed link work. Higher modes, inertia and damping also shape the global loop. Confirm yielding at the component level."
    )
    note(
        "The pair is incomplete. The earlier material assignment, the local fitted candidates and the separate layout screens answer different questions. Do not pool their response histories."
    )
    page("Sensitivity evidence and unresolved inputs")
    body(
        "Table 5 lists the changes actually tested, the model in which they were tested and the outstanding checks. Unknown ranges remain open until a defensible lower and upper value can be traced."
    )
    grid(
        doc,
        ["Factor", "Values or alternatives", "Evidence", "Interpretation"],
        [1.63, 3.25, 1.69, 3.62],
        [
            [
                x["Factor"],
                x["Values or alternatives"],
                x["Evidence"],
                x["Interpretation"],
            ]
            for x in tabs["Sensitivity"]
        ],
        9,
    )
    page("Boundary concrete and evidence gaps")
    body(
        "Table 6 summarizes seven diagnostic plane-stress fits. All 3,000 boundary panel assignments map to these families. Each family has four monotonic checks. The two local fitted coupons in Appendix A correspond to families 3 and 6. The remaining fits have no matching connected-joint test."
    )
    names = [
        "family",
        "panels",
        "target_mpa",
        "target_strain",
        "fc_input_kPa",
        "Bn",
        "local_cut_rows",
    ]
    items = []
    for x in tabs["Core fits"]:
        a, b, c, d, e, f, g = [x[k] for k in names]
        items.append([a, b, f"{c:.3f}", f"{d:.6f}", f"{e / 1000:.3f}", f"{f:.6f}", g])
    grid(
        doc,
        [
            "Family",
            "Panels",
            "Peak (MPa)",
            "Peak strain",
            "Input (MPa)",
            "Bn",
            "Local rows",
        ],
        [1.1, 1.02, 1.57, 1.55, 1.67, 1.33, 1.95],
        items,
        10,
        numeric=range(1, 6),
    )
    sub("Evidence still needed")
    body(
        "The six explicit gaps concern opening bars [W023], confined ultimate strain [W082], the diagonal layout [W183], frame detailing and joint verification [F005], brace imperfections and gussets [F077], and device pins [F263]. Obtain the approved details, material records and cyclic test curves before treating these as verified properties."
    )
    body(
        "NBC 105:2025 Annex A supplies detailing checks for the project context [W08]. Confirm the governing edition and applicability. Figure and table numbers are given only where traced. The Naish table and manufacturer dimensions still need original-document checks."
    )
    body(
        "NBC Annex A, pp. 78–79. Equations 5.5.2(a) and (b) reproduce the threshold and diagonal area calculations for all 100 openings. At roof opening 573 the reference shear of 1,655.33 kN gives 3,493.48 mm² per diagonal with 500 MPa and 33° assumed. Confirm factored demand, anchorage in Fig. 5-1 and edge bars under §5.6."
    )
    note(
        "The input used by the damage law is a calibrated parameter. Pressure units in the stored OpenSees cards are kPa. Table 6 converts those values to MPa by dividing by 1,000. Each target uses the compression magnitude."
    )
    page("Appendix A    /    Material and parameter register")
    body(
        "Three digits identify a parameter. Two identify a source in Appendix B. The Basis sheet provides each parameter’s origin, physical influence and file location. Magnitudes shown here use up to nine significant digits. The workbook retains the source values. A default or inactive field is included only for traceability."
    )
    body(
        "The status column distinguishes active settings from project targets, trial results and gaps. Assignment spread refers to variation by location. Untested indicates no supported sensitivity interval. Hinge and panel values are listed individually in the workbook."
    )
    items = []
    for x in rows:
        items.append(
            [
                x["id"],
                x["group"] + "\n" + x["model"],
                x["parameter"].replace("_", " "),
                number(x["value"]) + (" " + x["unit"] if x["unit"] != "—" else ""),
                x["status"],
                x["sensitivity"],
                " ".join(x["refs"]),
            ]
        )
    grid(
        doc,
        [
            "ID",
            "Component and model",
            "Parameter",
            "Value and unit",
            "Status",
            "Sensitivity",
            "Sources",
        ],
        [0.66, 2.03, 1.84, 1.52, 1.32, 1.78, 1.04],
        items,
        9,
    )
    page("Appendix B    /    References and source locations")
    body(
        "An online command is located by section or argument. A missing DOI means none was verified. A reference can document a formulation without supplying this building’s numerical value. The indication of use below and the per-parameter Basis sheet distinguish these roles."
    )
    items = []
    for x in refs:
        citation = (
            x["authors"]
            + " ("
            + x["year"]
            + "). "
            + x["title"]
            + ". "
            + x["venue"]
            + "."
        )
        if x["doi"] and x["doi"] != "—":
            citation += " DOI " + x["doi"]
        items.append([x["id"], (citation, x["url"]), x["locator"], x["use"]])
    grid(
        doc,
        [
            "ID",
            "Source and permanent identifier",
            "Location used",
            "How the evidence applies",
        ],
        [0.65, 4.07, 2.60, 2.87],
        items,
        9,
        refs=True,
    )
    doc.core_properties.comments = data["id"]
    out = root / "outputs" / "M6_Research" / "M6_Material_Report.docx"
    out.parent.mkdir(exist_ok=True, parents=True)
    part = out.with_suffix(".part")
    doc.save(str(part))
    part.replace(out)
    print(out.name, len(rows), len(refs), data["id"])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
