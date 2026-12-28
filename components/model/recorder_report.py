"""Generate a portable Excel and Word review in the user's Python environment.

[REF docs/source/components/model/recorder_report.py.md]
"""
from io import BytesIO
from pathlib import Path

from components.model.linear_layout_matrix import check
from components.model.outrigger_layout import PRESETS
from components.model.recorder_audit import FRAME, linear, snapshot, station_peaks

NBC = "https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf"
NAVY, TEAL = "173450", "096C69"
LABELS = ["Layout", "Gravity kN", "Reaction kN", "IS piers", "IS beams", "ULS Y drift %", "SLS Y drift %",
          "NBC pier geometry", "NBC pier shear", "NBC walls flagged", "NBC coupling flagged"]
GUIDE = [
    ("SteelBraces", "NBC Annex B §6.1.1. X braces have two limits. V and inverted V braces have an upper limit only. Active steel excludes proposed FVD bays."),
    ("AdjacentCapacity", "Annex B §6.2 sensitivity on the saved reinforcement. Fraction is measured from segment I. P is positive in tension. Columns use biaxial interaction. Beams sum both moment ratios at the same axial force."),
    ("TrialBars", "Alternate cage selection for the same dimensions. Beam longitudinal bars are top / bottom at the critical cut. Verify all other zones and detailing. No change to the saved design."),
    ("SectionRanges", "Open one file per layout and section family. Each minimum and maximum retains its own case. Reopen that case for concurrent static forces. ULS gravity is factored."),
    ("PinActions", "Filter by layout, pin node, member, tag and cut. Frame actions at proposed FVD pins exclude damper force. Verify both ends, the apex beam, pin, anchorage and joint under dynamic loading separately."),
    ("Scope", "Research only. All 49 solved combinations per layout use elastic section actions. Review the separate P-Delta and drift tables."),
    ("Gravity", "Full gravity is 1D + 1L. Gravity in ShearByMethod and Peaks is factored ULS gravity. Check raw files for distributed loads."),
    ("Peaks", "Largest absolute value with saved sign for each component. Use the linked CSV for every station. Peaks need not coincide."),
    ("Frame axes", "P, Vy, Vz in kN. T, My, Mz in kN m. Local I+ and J− cuts. P is positive in tension. Distance along source member in m."),
    ("Openings", "Piers and coupling beams use P, in/out V, twist and in/out M. Check lower cut elevation, left/right jamb or top/bottom. The void has no material."),
    ("Spectrum", "MRSM component CQC envelopes are nonconcurrent. Do not combine peak components into a simultaneous interaction check."),
    ("Shear", "Supplementary IS 16700:2023 §8.5.8, p. 13. Reference uses minimum axial force under ULS gravity and 16 MRSM cases. SLS and ESM are diagnostics."),
    ("NBC 105:2025", "§3.4 Table 3-1, p. 19. Compatibility torsion only. See Annex A §§5.2 and 5.5 for shear and coupling details. Verify design separately."),
    ("DirectPeaks", "Unfactored gravity and standalone MRSM. Pier sets and wall lines overlap. Never add them. Stations count rows, including repeated cuts. Out-of-plane beam moments use global Z."),
    ("Dampers", "No viscous force credit in static or modal checks. Axial FVD force, displacement and velocity require a history. No intrinsic M or T. Verify piston stroke separately."),
    ("Materials", "Cover and core are fibre probes where assigned. Confirm confinement from the bound material file. Elastic stiffness gives no concrete stress-strain history."),
    ("Snapshots", "Histories are separate runs. Member values are sampled. Hinge and FVD rows use accepted steps. Native peaks have no time. File closure alone cannot prove completion."),
    ("Elastic histories", "ElasticFloors uses m, m/s² and dimensionless drift. ElasticDevices lists individual peak force, speed, stroke and energy. Check the original Inputs and Completed files for model and device data."),
    ("Units", "kN, m, s, rad. Stress in kN/m² unless marked MPa. Strain is dimensionless. Storey drift columns ending in pct are already percentages."),
    ("Source", NBC + "#page=39"),
    ("Recorder", "https://opensees.github.io/OpenSeesDocumentation/user/manual/output/ElementRecorder.html")
]


def _nbc_summary(rows):
    """Only total complete, unique NBC design checks. [REF docs/source/components/model/recorder_report.py.md]"""
    if len(rows) != len(PRESETS) or {r["layout"] for r in rows} != set(PRESETS):
        return "Rerun Design for missing or legacy layouts to obtain the full NBC comparison."
    geometry, shear, coupling = (sum(r[key] for r in rows) for key in
                                 ("pier_geometry", "pier_shear", "coupling_flagged"))
    return f"NBC Annex A flags {geometry} pier geometry checks, {shear} pier shear check{'s' if shear != 1 else ''} and {coupling} coupling beams."


def _summary(tables):
    for name in PRESETS:
        g, = [r for r in tables["Gravity"] if r["layout"] == name]
        counts = []
        for kind in ("PIER", "COUPLING_BEAM"):
            row, = [r for r in tables["ShearByMethod"] if r["layout"] == name and r["state"] == "ULS"
                    and r["method"] == "MRSM" and r["kind"] == kind]
            counts.append(row["over_reference"])
        y = [max(r["MRSM_pct"] for r in tables["Direct"] if r["layout"] == name and
                 r["state"] == state and r["axis"] == "Y") for state in ("ULS", "SLS")]
        yield [name, g["load_kN"], g["reaction_kN"], *counts, *y]


def _workbook(path, book):
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference, ScatterChart, Series
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as letter
    from openpyxl.writer.theme import theme_xml
    wb = Workbook()
    wb.loaded_theme = theme_xml.replace('typeface="Cambria"', 'typeface="Helvetica Neue"').replace(
        'typeface="Calibri"', 'typeface="Helvetica Neue"').encode()
    wb.remove(wb.active)
    calc = wb.calculation
    calc.calcMode, calc.iterate, calc.iterateCount, calc.iterateDelta = "autoNoTable", True, 100, .001
    plain = Font(name="Helvetica Neue", size=10, color=NAVY)
    wb._named_styles["Normal"].font = plain
    bold = Font(name="Helvetica Neue", size=10, bold=True, color=NAVY)
    link = Font(name="Helvetica Neue", size=10, color=TEAL, underline="single")
    title = Font(name="Helvetica Neue", size=14, bold=True, color=NAVY)
    rule = Border(bottom=Side(style="thin", color=TEAL))
    grey = PatternFill("solid", fgColor="E7ECEF")
    mid = Alignment(vertical="center")
    center = Alignment(vertical="center", horizontal="center", wrap_text=True)
    right = Alignment(vertical="center", horizontal="right")

    def sheet(name, heading, columns, rows):
        ws = wb.create_sheet(name)
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
        ws.column_dimensions["A"].width = 2
        ws.freeze_panes = "E6" if name == "PinActions" else "C6"
        ws.row_dimensions[2].height = 26
        ws.row_dimensions[5].height = 36
        ws["B2"], ws["B3"] = heading, name
        ws["B2"].font, ws["B3"].font = title, bold
        ws["B2"].alignment, ws["B3"].alignment = mid, mid
        for j, k in enumerate(columns, 2):
            ws.cell(2, j).border = rule
            cell = ws.cell(5, j, k.replace("_", " "))
            cell.font, cell.fill, cell.alignment = bold, grey, center
            width = min(52, max([16, len(k) + 2] + [len(str(r[j-2])) + 3 for r in rows if isinstance(r[j-2], str)
                                                   and not r[j-2].startswith("=") and k != "file"]))
            ws.column_dimensions[letter(j)].width = 110 if name == "Guide" and j == 3 else width
        for i, row in enumerate(rows, 6):
            for j, v in enumerate(row, 2):
                cell = ws.cell(i, j)
                cell.font, cell.alignment = plain, mid
                if columns[j-2] in {"file", "modal", "ESM", "MRSM"} and v:
                    cell.value, cell.hyperlink, cell.font = "Open source", Path(v).resolve().as_uri(), link
                elif isinstance(v, str) and v.startswith("https://"):
                    cell.value, cell.hyperlink, cell.font = "Open source" if name == "References" else v, v, link
                else:
                    cell.value = v
                    if cell.data_type == "f" and name != "Dashboard":
                        cell.data_type = "s"
                    if cell.data_type == "f" or isinstance(v, (int, float)):
                        cell.alignment = right
                        cell.number_format = ("#,##0" if isinstance(v, int) or (name == "Dashboard" and j in (5, 6))
                                              else "0.0000E+00" if name == "HistoryPeaks" or
                                              (isinstance(v, float) and 0 < abs(v) < .0001) else "#,##0.0000")
                    elif isinstance(v, str) and len(v) > 48:
                        cell.alignment = Alignment(vertical="center", wrap_text=True)
                        ws.row_dimensions[i].height = 66 if name == "References" else 44
        if name != "Dashboard":
            ws.auto_filter.ref = f"B5:{letter(len(columns)+1)}{5+len(rows)}"
        return ws

    dashboard = []
    for i, name in enumerate(PRESETS, 6):
        values = [name]
        for col in "CD":
            values.append(f"=SUMIF(Gravity!$B$6:$B$12,B{i},Gravity!${col}$6:${col}$12)")
        for kind in ("PIER", "COUPLING_BEAM"):
            values.append(f'=SUMIFS(ShearByMethod!$H$6:$H$75,ShearByMethod!$B$6:$B$75,B{i},'
                          f'ShearByMethod!$C$6:$C$75,"ULS",ShearByMethod!$D$6:$D$75,"MRSM",ShearByMethod!$E$6:$E$75,"{kind}")')
        for state in ("ULS", "SLS"):
            values.append(f'=SUMIFS(Direct!$E$6:$E$33,Direct!$B$6:$B$33,B{i},Direct!$C$6:$C$33,"{state}",Direct!$D$6:$D$33,"Y")')
        for col in "CDEF":
            values.append(f'=IF(COUNTIF(NBCDesign!$B$6:$B$12,B{i})=1,SUMIF(NBCDesign!$B$6:$B$12,B{i},'
                          f'NBCDesign!${col}$6:${col}$12),"Review")' if book.get("NBCDesign") else "Rerun Design")
        dashboard.append(values)
    dash = sheet("Dashboard", "M0–M6   /   Gravity balance, ULS MRSM shear and MRSM Y drift", LABELS, dashboard)
    if book.get("Sections"):
        widths = sorted({int(r["width_mm"]) for r in book["Sections"]})
        dash.cell(13, 2, "Wall and coupling widths (mm)   " + ", ".join(map(str, widths)) +
                  "   ·   See Sections for geometry checks.").font = bold
    for name, rows in book.items():
        if rows:
            fields = list(dict.fromkeys(k for r in rows for k in r))
            sheet(name, f"{name}   /   {len(rows):,} records", fields, [[r.get(k) for k in fields] for r in rows])
    sheet("Guide", "Scope, axes and interpretation", ["Topic", "Reading the data"], GUIDE)
    for i, note in enumerate((_nbc_summary(book.get("NBCDesign", [])),
                              "IS shear counts are for comparison only. NBC wall flags can include both geometry and shear.",
                              "Open Peaks for six actions, Diagram for signed beam cuts and Recorders for source CSVs."), 14):
        cell = dash.cell(i, 2, note)
        cell.font, cell.alignment = bold, mid
    chart = BarChart()
    chart.type, chart.title, chart.y_axis.title = "col", "IS shear comparison only · ULS MRSM", "Member count"
    chart.add_data(Reference(dash, min_col=5, max_col=6, min_row=5, max_row=12), titles_from_data=True)
    chart.set_categories(Reference(dash, min_col=2, min_row=6, max_row=12))
    chart.series[0].graphicalProperties.solidFill = NAVY
    chart.series[1].graphicalProperties.solidFill = TEAL
    chart.width, chart.height = 21, 8
    dash.add_chart(chart, "B17")
    if book.get("AdjacentCapacity"):
        flags = sum(r["result"] == "FLAG" for r in book["AdjacentCapacity"])
        dash.cell(33, 2, f"Annex B §6.2 at the full 2.75 E, comparison only   /   {flags} adjoining member and method flags. See AdjacentCapacity and TrialBars.").font = bold
    diagram = wb["Diagram"]
    member = book["Diagram"][0]["member"]
    last = 5 + sum(r["layout"] == "M0" for r in book["Diagram"])
    for slot, (j, channel) in enumerate(zip((8, 9, 10, 11, 12, 13), FRAME)):
        chart = ScatterChart()
        chart.title, chart.x_axis.title = f"M0  ·  Beam {member}  ·  {channel}", "Station (m)"
        chart.legend = None
        series = Series(Reference(diagram, min_col=j, min_row=6, max_row=last),
                        Reference(diagram, min_col=6, min_row=6, max_row=last))
        series.graphicalProperties.line.solidFill = TEAL
        series.smooth = False
        if max(abs(r[channel]) for r in book["Diagram"] if r["layout"] == "M0") < 1e-6:
            chart.y_axis.scaling.min, chart.y_axis.scaling.max = -.001, .001
        chart.series.append(series)
        chart.width, chart.height = 12, 7
        dash.add_chart(chart, ("B" if slot % 2 == 0 else "F") + str(34 + 15 * (slot // 2)))
    wb.save(path)


def _document(path, tables, book):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from matplotlib.figure import Figure
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Inches(1)
    style = doc.styles["Normal"]
    style.font.name, style.font.size = "Times New Roman", Pt(12)
    style.paragraph_format.space_after = Pt(6)
    style.paragraph_format.line_spacing = 1.08
    sec.footer.paragraphs[0].text = "Structural response    /    Research checks                                      "
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    sec.footer.paragraphs[0]._p.append(field)

    def heading(text, size=15):
        p = doc.add_paragraph()
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.bold, run.font.size, run.font.color.rgb = True, Pt(size), RGBColor.from_string(NAVY)

    def table(rows):
        t = doc.add_table(rows=0, cols=len(rows[0]))
        t.style = "Light Shading Accent 1"
        for i, row in enumerate(rows):
            for cell, v in zip(t.add_row().cells, row):
                p = cell.paragraphs[0]
                p.paragraph_format.space_after = Pt(3)
                p.alignment = 1
                r = p.add_run(str(v))
                r.font.size, r.bold = Pt(9 if len(row) > 7 else 11), i == 0
                if i and isinstance(v, str) and v.replace(",", "").replace(".", "").replace("-", "").isdigit():
                    p.alignment = 2
            if not i:
                t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))

    def image(fig):
        stream = BytesIO()
        fig.savefig(stream, format="png", dpi=175, bbox_inches="tight")
        stream.seek(0)
        doc.add_picture(stream, width=Inches(6.4))

    summary = list(_summary(tables))
    heading("M0–M6   /   Structural response", 18)
    doc.add_paragraph(_nbc_summary(book.get("NBCDesign", [])) +
                      f" The IS shear comparison counts {sum(r[3] for r in summary)} piers and "
                      f"{sum(r[4] for r in summary)} coupling beams above reference. These counts do not decide acceptance.")
    heading("Table 1. Full gravity and MRSM results")
    table([["Layout", "Load kN", "Base kN", "IS piers", "IS beams", "ULS Y %", "SLS Y %"]] +
          [[n, f"{l:,.1f}", f"{r:,.1f}", a, b, f"{u:.3f}", f"{s:.3f}"] for n, l, r, a, b, u, s in summary])
    doc.add_paragraph("Full gravity includes all dead and live load. Base is the sum of vertical reactions at 32 physical supports. "
                      "The last two columns give the peak Y edge drift. See Direct in Recorders.xlsx for both directions.")
    fig = Figure(figsize=(7, 2.25))
    ax = fig.subplots()
    for j, color, label in ((3, NAVY, "Piers"), (4, TEAL, "Coupling beams")):
        ax.bar([i + (j - 3.5) * .36 for i in range(7)], [r[j] for r in summary], width=.35, color="#" + color, label=label)
    ax.set_xticks(range(7), list(PRESETS))
    ax.set_ylabel("Checks over reference")
    ax.legend(ncol=2, loc="lower center", bbox_to_anchor=(.5, 1), frameon=False)
    image(fig)
    doc.add_paragraph("Figure 1. ULS MRSM shear counts by layout. The comparison gives no linear damping credit to the FVDs. "
                      "Use time histories to compare energy dissipation.")
    if book.get("Sections"):
        doc.add_page_break()
        heading("Wall sections and opening geometry", 18)
        data = tables["Progress"][0]
        doc.add_paragraph(f'{data["section_review"]} Frame beams are {data["beam_mm"]} mm. '
                          f'Slab thickness is {data["slab_mm"]} mm. The following dimensions come from the M0 cuts. '
                          'See Sections in Excel for every layout.')
        table([["Member", "Count", "L or D mm", "Width mm", "Pier L/t"]] + [
            ["Pier" if r["kind"] == "PIER" else "Coupling", r["members"], f'{r["length_or_depth_mm"]:.0f}',
             f'{r["width_mm"]:.0f}', f'{r["pier_L_over_t"]:.2f}' if r["pier_L_over_t"] else "—"]
            for r in book["Sections"] if r["layout"] == "M0"])
        doc.add_paragraph("NBC Annex A §5.1(3) sets a minimum wall length to thickness ratio of 4. "
                          "The project screens each pier independently. The earlier Fixed G trial used 500 mm for both "
                          "the 2 m end piers and coupling beams to provide a flush seat. Verify classification and reinforcement at each opening. "
                          "Geometry and shear flags can refer to the same member.")
        tension = sum(r["tension_shear_flags"] or 0 for r in book["Sections"])
        other = sum(r["non_tension_shear_flags"] or 0 for r in book["Sections"])
        doc.add_paragraph(f"Of {tension + other} pier shear flags, {tension} involve tension in the checked combinations "
                          f"and {other} occur without tension. See Sections for the breakdown by layout.")
        if book["ShearSummary"]:
            heading("ULS shear comparison against Fixed G")
            lookup = {(r["layout"], r["kind"]): r for r in book["ShearSummary"]}
            table([["Layout", "Prior piers", "Piers", "Prior beams", "Beams"]] + [
                [name] + [lookup[name, kind][field] for kind in ("PIER", "COUPLING_BEAM")
                          for field in ("old_over", "new_over")] for name in PRESETS])
            doc.add_paragraph("Each pair counts checks above the supplementary shear limit. Section changes also "
                              "change self-weight and modal demand. See ShearChanges for individual cuts.")
    doc.add_page_break()
    heading("Shear by method and limit state", 18)
    doc.add_paragraph("Table 2 uses one reference for each member. The axial envelope includes factored gravity and 16 ULS MRSM combinations. "
                      "Peak tension and shear can occur in different cases. ESM and SLS comparisons are diagnostic. Counts overlap across methods.")
    rows = [["State", "Method", "Piers", "Beams", "Max V / limit"]]
    for state, method in (("ULS", "Gravity"), ("ULS", "ESM"), ("ULS", "MRSM"), ("SLS", "ESM"), ("SLS", "MRSM")):
        block = [r for r in book["ShearByMethod"] if r["state"] == state and r["method"] == method]
        counts = [sum(r["over_reference"] for r in block if r["kind"] == k) for k in ("PIER", "COUPLING_BEAM")]
        rows.append([state, method, *counts, f"{max(r['peak_ratio'] for r in block):.3f}"])
    table(rows)
    heading("Peak IS comparison ratios at ULS")
    for kind, label in (("PIER", "Pier"), ("COUPLING_BEAM", "Coupling beam")):
        peak = max((r for r in tables["Core"] if r["kind"] == kind), key=lambda r: r["is_shear_use"])
        doc.add_paragraph(f"{label} {peak['member']} in {peak['layout']} reached {peak['V_kN']:,.1f} kN at the "
                          f"{peak['face'].lower()} cut against {peak['shear_ceiling_kN']:,.1f} kN. At fixed geometry the "
                          f"minimum demand reduction is {peak['required_drop_pct']:.1f}%. The governing case was {peak['case']}.")
    heading("Stiffness and interpretation")
    if tables["Progress"][0].get("compatibility_beams"):
        doc.add_paragraph("This trial applies 0.10 J to 42 candidate RC beam objects. The 100 opening shells use E factors of 0.35 ULS and 0.70 SLS. "
                          "This approximation changes axial and shear stiffness too. Confirm equilibrium torsion and calibrate the shell representation before design.")
    doc.add_paragraph("The supplementary limit for an M45 tension pier or coupling beam is 2 MPa. The pier check uses 0.8 times the length. "
                      "Using gross beam depth understates the stress if the effective depth is smaller. Extra bars alone cannot remove a stress ceiling.")
    doc.add_paragraph("References. DUDBC, NBC 105:2025, §3.4, Table 3-1, p. 19 and Annex A §§5.2, 5.5. BIS, IS 16700:2023, "
                      "§7.2(d) for initial P-Delta and §8.5.8, p. 13 for supplementary shear, with IS 456:2000 Table 20. "
                      "See Guide for links. These research screens do not establish design acceptance.")
    doc.add_page_break()
    heading("Section forces along a beam", 18)
    line = [r for r in book["Diagram"] if r["layout"] == "M0"]
    doc.add_paragraph(f"Figure 2 shows beam {line[0]['member']} in M0 under factored gravity. This member had the largest absolute "
                      "beam My at the saved cuts. Local signs follow the I+ and J− cut convention. Lines connect recorded stations only.")
    fig = Figure(figsize=(7, 5.2), layout="constrained")
    for ax, channel in zip(fig.subplots(3, 2).flat, FRAME):
        ax.axhline(0, color="#859398", lw=.7)
        ax.plot([r["x_m"] for r in line], [r[channel] for r in line], ".-", color="#" + TEAL)
        if max(abs(r[channel]) for r in line) < 1e-6:
            ax.set_ylim(-.001, .001)
        ax.set_title(channel.replace("_", "  /  "), fontsize=10)
        ax.tick_params(labelsize=8)
    fig.supxlabel("Source station (m)", fontsize=10)
    image(fig)
    heading("How to trace an action")
    doc.add_paragraph("Filter Peaks by layout, state and component. Open the source file and match the tag or wall ID, station and cut. "
                      "The largest signed magnitudes in different columns can occur at different locations. MRSM envelopes cannot reconstruct a simultaneous bending diagram.")
    doc.add_paragraph("For shear walls and openings, compare both pier cuts and the left, middle and right coupling stations in Recorders. "
                      "Check shell resultants, floor transfer and joint equilibrium separately. Openings have no material inside the void.")
    if book.get("FVDsizing"):
        heading("R90 damper sizing per leg")
        doc.add_paragraph("Eight motion pairs in both orientations, reduced model. "
                          "The linear analysis takes no viscous credit. The 3,000 kN and 125 mm limits are assumptions. "
                          "Confirm hardware and connections and verify the nonlinear building separately.")
        table([["Layout", "Ribbed steel", "FVDs", "Cd", "α", "K kN/m", "Force kN", "Travel mm"]] + [
            [v["layout"], str(v["steel_braces"]), str(v["legs"])] +
            [f"{v[k]:,.2f}" if v[k] != "" else "–" for k in ("Cd", "alpha", "K", "design_kN", "travel_mm")]
            for v in book["FVDsizing"]])
    if book.get("PinActions"):
        doc.add_page_break()
        heading("Frame demands at inverted-V connections", 18)
        doc.add_paragraph("Each row shows the largest absolute local actions on the frame sides of proposed beam apex pins. "
                          "The columns can govern at different members, ends and cases. Forces are in kN and moments in kN m.")
        data = [["Layout", "State", "Method", "P", "Vy", "Vz", "T", "My", "Mz"]]
        for layout in ("M2", "M4", "M6"):
            rows = [r for r in book["PinActions"] if r["layout"] == layout and r["connection"] == "Apex"]
            for state, method in sorted({(r["state"], r["method"]) for r in rows}):
                selected = [r for r in rows if (r["state"], r["method"]) == (state, method)]
                data.append([layout, state, method] + [
                    f'{max(abs(r[k + end]) for r in selected for end in ("_min", "_max")):,.1f}' for k in FRAME])
        table(data)
        doc.add_paragraph("PinActions identifies both the lower nodes and the shared beam midpoint. Use SectionRanges to "
                          "trace all forces back to the relevant cuts and combinations. Gravity here is factored ULS gravity. "
                          "The linear model omits the replaced braces and adds no damper force. Size devices from axial force, "
                          "velocity, stroke and energy histories. Check support forces at matching time steps.")
        doc.add_paragraph("Use the matched reinforcement design for confined sections. Verify confinement, diagonal bar fit, "
                          "axial interaction, anchorage and steel around each opening before accepting a nonlinear model. "
                          "See NBC 105:2025 Annex A §§5.3–5.6, pp. 78–80, Fig. 5-1.")
    elastic = [r for r in book["Snapshots"] if r["scope"] == "Full elastic tower"]
    if elastic:
        doc.add_page_break()
        heading("Elastic tower   /   Completed histories", 18)
        doc.add_paragraph("These separate tower runs use a different response model from the nonlinear RC cases. "
                          "Read drift at the stated limit state. Each reported maximum can occur at a different time.")
        results = [["Run", "Axis", "State", "Y drift %", "Roof Y mm", "Base Y kN", "FVD kN"]]
        fig = Figure(figsize=(7, 3.8), layout="constrained")
        ax, bx = fig.subplots(1, 2)
        for info in elastic:
            floors = sorted((r for r in book["ElasticFloors"] if r["run"] == info["run"]), key=lambda r: r["storey"])
            devices = [r for r in book["ElasticDevices"] if r["run"] == info["run"]]
            force = max((r["force_kN"] for r in devices), default=None)
            results.append([info["run"], info["orientation"], info["state"], f"{info['Y_drift_pct']:.3f}",
                            f"{1000*floors[-1]['Y_disp']:.1f}", f"{info['Y_base_kN']:,.0f}", f"{force:,.1f}" if force is not None else "—"])
            for panel, key, scale in ((ax, "Y_drift", 100), (bx, "Y_disp", 1000)):
                panel.plot([scale*r[key] for r in floors], [r["storey"] for r in floors], ".-", label=info["orientation"])
            doc.add_paragraph(f"{info['run']}   {info['event']} {info['orientation']}   {info['through_s']:.2f} s   {info['method']}")
        table(results)
        for panel, unit in ((ax, "Y drift (%)"), (bx, "Y displacement (mm)")):
            panel.set(xlabel=unit, ylabel="Storey")
            panel.legend(frameon=False)
        image(fig)
        doc.add_paragraph("Figure 3. Recorded Y response by storey. ElasticDevices lists individual damper demand. "
                          "These historical files may lack wall and opening channels. Verify the recorder inventory before comparison.")
    nonlinear = [r for r in book["Snapshots"] if r["scope"] != "Full elastic tower"]
    if book.get("StoreySizes"):
        doc.add_page_break()
        heading("Member sizes   /   ULS and SLS", 18)
        doc.add_paragraph("Both states share physical sections. StoreySizes gives each floor, MemberSizes gives each source object and Devices lists proposed links. Counts in parentheses refer to source objects. Dimensions are in mm.")
        groups = {}
        for row in book["StoreySizes"]:
            key = tuple(row[k] for k in ("beams", "columns", "slab_mm", "wall_mm", "coupling_width_mm"))
            groups.setdefault(key, set()).add(row["storey"])
        for (beam, col, slab, wall, header), levels in groups.items():
            doc.add_paragraph(f"Storeys {', '.join(map(str, sorted(levels)))}. Frame beams {beam}. Columns {col}. "
                              f"Slab {slab}. Wall web {wall}. Coupling width {header}.")
        table([["Layout", "Storey", "Active steel section and count", "Proposed FVDs"]] + [
            [r["layout"], r["storey"], r["braces"], r["proposed_FVDs"]] for r in book["StoreySizes"]
            if r["braces"] != "—" or r["proposed_FVDs"]])
        doc.add_paragraph("M0 has no truss or damper. FVDs replace selected brace hosts. The linear stages retain host weight and omit the host stiffness. Device ratings, stroke and connections need separate verification.")
    if book.get("MemberChecks"):
        doc.add_page_break()
        heading("Strength checks   /   ULS", 18)
        doc.add_paragraph("Rows flagged by preliminary sizing for gravity plus 16 seismic combinations per method. Each method sizes its own reinforcement. ULS ESM is a comparison. Counts include repeated beam stations and joint directions. Open MemberChecks for the individual records.")
        table([["Layout", "Method", "Beam", "Column", "Pier", "Coupling", "Brace", "Joint"]] + [
            [name, method] + [r["flagged"] for r in book["MemberChecks"] if r["layout"] == name and r["method"] == method]
            for name in PRESETS for method in ("MRSM", "ESM")])
        if book.get("R90Columns"):
            heading("M5 transfer column proposal")
            doc.add_paragraph("Both stacks through storey 12 use 60 D36 and 4 D20 Fe500 bars with D16 links at 100 mm. "
                              "The last column adds the separate full Annex B sensitivity. See R90Columns and R90Joints for the replay.")
            table([["Method", "Column", "Ordinary", "Capped", "Annex B"]] + [
                [r["method"], r["column"]] + [f"{r[k]:.4f}" for k in ("ordinary_use", "capped_use", "envelope_use")]
                for r in book["R90Columns"] if r["storey"] == 12])
        heading("Steel and unverified details")
        outside = sum(r["screen"] == "OUTSIDE" for r in book["SteelBraces"])
        doc.add_paragraph(f"{outside} of {len(book['SteelBraces'])} active steel legs lie outside the NBC Annex B §6.1.1 limits, p. 93. K = 1 with full leg length. Only X braces have a lower limit. Verify applicability, connections and restraint. The brace column above covers axial resistance only.")
        if book["AdjacentCapacity"]:
            heading("Adjoining RC members   /   separate ULS checks")
            doc.add_paragraph("AdjacentCapacity uses the saved steel cage and both moments at the same axial force. Beam ratios use a linear interaction screen. Counts below are flagged members per method.")
            doc.add_paragraph("TrialBars repeats the check after selecting bars for the amplified actions in the same sections. Trial bars are separate from the saved design.")
            table([["Layout", "Method", "Beams", "Columns", "Trial beams", "Trial columns"]] + [
                [layout, method] + [sum(r["family"] == family and r["result"] == "FLAG" and r["layout"] == layout
                                        and r["method"] == method for r in book[source])
                                    for source in ("AdjacentCapacity", "TrialBars") for family in ("BEAM", "COLUMN")]
                for layout in PRESETS for method in ("ESM", "MRSM")
                if any(r["layout"] == layout for r in book["AdjacentCapacity"])])
        doc.add_paragraph("BraceNeighbours gives separate axial and bending peaks with 2.75 times the earthquake effect under Annex B §6.2, p. 94. Applicability to adjoining RC members needs review. Slab strength, torsion, detailing and connections remain open. SLS covers response only.")
    if book.get("OpeningMembers"):
        doc.add_page_break()
        heading("Wall openings   /   2 m and 1.5 m", 18)
        doc.add_paragraph("Both cases keep 480 m² of slab per storey. The central pier grows from 4 to 5 m. "
                          "Each design selects its own reinforcement. The first table counts flags in the combined design.")
        rows = book["OpeningMembers"]
        families = [f for f in dict.fromkeys(r["family"] for r in rows) if f != "FVD"]
        table([["Member", "Objects", "2 m flags", "1.5 m flags"]] + [
            [family] + [sum(r[k] for r in rows if r["family"] == family)
                        for k in ("checked", "flags_2m", "flags_1p5m")] for family in families])
        doc.add_paragraph("Each layout has 750 RC beams. The opening change shifts beam cuts from 1,750 to "
                          "1,850 design zones. Each beam counts once. See OpeningDemands for absolute peaks.")
        doc.add_paragraph("Annex B §6.2 sensitivity. Count adjoining members once across both seismic methods. "
                          "Each cell gives flags at 2 m / 1.5 m.")
        rows = book["OpeningTransfer"]
        table([["Layout", "Saved beam", "Saved column", "Trial beam", "Trial column"]] + [
            [name] + [f'{r["flags_2m"]} / {r["flags_1p5m"]}' for r in rows if r["layout"] == name]
            for name in dict.fromkeys(r["layout"] for r in rows)])
        doc.add_paragraph("Excel includes individual combination counts, member changes and drift. OpeningPins "
                          "compares connected frame forces. Damper force, stroke, energy and connection strength "
                          "remain unverified.")
        doc.add_page_break()
        heading("Wall and coupling beam shear", 18)
        doc.add_paragraph("IS 16700:2023 §8.5.8 and IS 456 Table 20 are separate comparison checks. "
                          "The columns show flags out of 225 piers and 100 coupling beams per layout. "
                          "Gross beam depth gives a lower bound on nominal stress.")
        table([["Layout", "Gap m", "IS pier", "IS beam", "Diagonal sets¹", "Peak V kN"]] + [
            [r["layout"], r["opening_m"], r["IS_piers"], r["IS_coupling"], r["NBC_diagonals"],
             f'{r["max_coupling_V_kN"]:,.1f}'] for r in book["OpeningDetail"]])
        doc.add_paragraph("¹ Number of beams triggering diagonal reinforcement under NBC 105:2025 Annex A "
                          "§5.5, Eqs. 5.5.2(a)–(b), pp. 78–79. The design starts at 33° and lowers the angle for deeper bar groups. "
                          "Verify the actual bar angle, confinement and anchorage under Fig. 5-1. Check all four "
                          "opening edges under §5.6. The IS counts refer to the supplied base edition.")
    if book.get("Transfer"):
        doc.add_page_break()
        heading("M3   /   Storey 13 transfer pier", 18)
        doc.add_paragraph("Pier Y12_Z45.6-49.4_X6-12. Compare the enlarged columns with column-control only. Both use gross beam weight. Other changes use the clear-beam reference. Each trial retains the framing lines and opening dimensions.")
        table([["Study", "Web mm", "Shear kN", "MPa", "NBC ratio", "Change %"]] + [
            [r["study"], r["transfer_mm"], f'{r["shear_kN"]:,.0f}', f'{r["stress_MPa"]:.3f}',
             f'{r["NBC_ratio"]:.3f}', f'{r["change_pct"]:+.2f}'] for r in book["Transfer"]])
        doc.add_paragraph("NBC 105:2025 Annex A §5.2, pp. 76–77. The reported ratio divides shear stress by the wall limit. Each row uses its own envelope of ULS gravity and 16 MRSM combinations. Check geometry, load transfer, diagonal anchorage and the separate IS comparison before adopting a size.")
    if book.get("Sizing"):
        doc.add_page_break()
        heading("M5 section alternatives", 18)
        doc.add_paragraph("Each row is a separate M5 model. The wall dimensions in mm give the end pier, centre pier, "
                          "transverse wall and coupling width in that order. See Sizing for transfer walls and model identifiers.")
        table([["Study", "Frame beam", "Slab", "Wall widths"]] + [
            [r["study"], r["beam_mm"], r["slab_mm"], r["wall_mm"]] for r in book["Sizing"]])
        heading("IS reference counts and maximum shear ratios")
        table([["Study", "Short piers", "Pier flags", "Pier ratio", "Beam flags", "Beam ratio"]] + [
            [r["study"], r["short_piers"], r["pier_over"], f'{r["pier_peak"]:.3f}',
             r["coupling_over"], f'{r["coupling_peak"]:.3f}'] for r in book["Sizing"]])
        doc.add_paragraph("The counts use factored gravity and ULS MRSM. Beam flags refer to coupling beams. "
                          "Check both peak ratios and counts. Each trial needs independent frame, slab, joint and detailing review. "
                          "No pilot is used to fill a missing result for another layout.")
    if nonlinear:
        doc.add_page_break()
        heading("Separate history snapshots", 18)
        doc.add_paragraph("Each row refers to a distinct run. These cases have their own material assignments. Never join two snapshots to extend a history or transfer their capacities to the elastic models.")
        table([["Run", "Axis", "Saved s", "Target s", "Index"]] + [
            [r["run"], r["orientation"], f"{r['through_s']:.3f}", f"{r['target_s']:.2f}", r["status"]] for r in nonlinear])
        for info in nonlinear:
            heading(info["run"] + "   /   " + info["scope"])
            detail = [r for r in book["HistoryPeaks"] if r["run"] == info["run"]]
            for group, channel, label in (("Hinge steps", "V_kN", "Hinge shear"), ("PIER", "V_kN", "Sampled pier shear"),
                                          ("FVD demand", "signed_force_kN", "FVD axial force")):
                peak = max((r for r in detail if r["group"] == group and r["channel"] == channel),
                           key=lambda r: abs(r["signed"]), default=None)
                if peak:
                    doc.add_paragraph(f"{label} at {peak['member']} reached {peak['signed']:,.2f} kN at {peak['time_s']:.3f} s.")
            if "pier_over" in info:
                doc.add_paragraph(f"{info['pier_over']} piers exceeded the NBC stress screen. {info['hinges_at_yield']} hinges "
                                  "reached yield or a later state. Yield alone does not establish failure.")
            doc.add_paragraph(f"Native files include {sum('_Core_' in r['group'] for r in detail)} core and "
                              f"{sum('_Cover_' in r['group'] for r in detail)} cover channel summaries. Check the bindings for confinement.")
            if info.get("state_records"):
                doc.add_paragraph(f"MaterialStates lists {info['state_records']:,} sampled element classifications. "
                                  + ("Beam strains include both curvatures." if info["beam_biaxial"] else
                                     "Beam strains use one saved curvature. Check biaxial response separately."))
        doc.add_paragraph("Native envelopes retain extreme values without their exact time. Binary history peaks depend on sampling interval. "
                          "The device acts axially. Its horizontal and vertical components load the adjoining frame. Verify force sign, stroke, connection details and rating separately.")
    if book.get("References"):
        from docx.opc.constants import RELATIONSHIP_TYPE as RT

        def citation(p, label, link):
            if not link.startswith("https://"):
                p.add_run(label)
                return
            anchor = OxmlElement("w:hyperlink")
            anchor.set(qn("r:id"), p.part.relate_to(link, RT.HYPERLINK, is_external=True))
            run = p.add_run(label)
            run.font.color.rgb, run.underline = RGBColor.from_string(TEAL), True
            anchor.append(run._r)
            p._p.append(anchor)

        for national in (True, False):
            doc.add_page_break()
            heading("NBC 105:2025   /   Clause index" if national else "Supplementary standards and papers", 18)
            if national:
                doc.add_paragraph("Use printed pages across editions. Links open the Kathmandu copy. The References sheet also lists pages in the supplied PDFs.")
            else:
                doc.add_paragraph("IS §7.2(d) and the conventional slab factors are project choices. The IS shear comparison and PEER trial do not determine NBC acceptance.")
            previous = None
            for r in book["References"]:
                if r["title"].startswith("NBC 105:") != national:
                    continue
                if previous != r["title"]:
                    previous = r["title"]
                    p = doc.add_paragraph()
                    p.paragraph_format.keep_with_next = True
                    p.add_run(previous).bold = True
                    p.add_run(" · " + r["authors"])
                p = doc.add_paragraph()
                p.paragraph_format.keep_together = True
                p.add_run(r["topic"] + " · ")
                citation(p, r["clause_or_method"], r["link"])
                if r["printed_pages"]:
                    p.add_run(" · pp. " + r["printed_pages"])
                for k in ("table", "figure", "DOI"):
                    if r[k]:
                        p.add_run(" · " + (k.title() if k != "DOI" else k) + " " + r[k])
    doc.save(path)


def publish(out, tables, histories, *, opening=None):
    """Write paired files only for complete linear inventories. [REF docs/source/components/model/recorder_report.py.md]"""
    check(len(tables.get("ShearByMethod", [])) == 70 and len(tables["Storeys"]) == 700 and
          len(tables["Gravity"]) == 7 and len(tables["Direct"]) == 28 and
          len(tables["Initial"]) == 14 and len(tables["Core"]) == 2275 and
          all(r["ULS_basis_checked"] for r in tables["Initial"]) and
          all(r["status"] in ("SOLVER_OUTPUT", "NOT_APPLICABLE") for r in tables["Combinations"]) and
          all(r["status"] == "Saved" for r in tables["Recorders"]), "Complete the M0–M6 recorder review first")
    stations = list(station_peaks(tables["Recorders"]))
    peaks, line = linear(tables, out)
    if opening:
        from components.model.core_review import opening_study
        opening_study(*opening, tables)
    direct = [dict(layout=r["layout"], state=r["state"], axis=r["axis"], MRSM_pct=r["MRSM_pct"], **{
        k: v for k, v in r.items() if k not in ("layout", "state", "axis", "MRSM_pct")}) for r in tables["Direct"]]
    book = dict(NBCDesign=tables.get("NBCDesign", []), ShearByMethod=tables["ShearByMethod"], Direct=direct, Gravity=tables["Gravity"],
                Peaks=peaks, Diagram=line, DirectPeaks=stations, Snapshots=[], HistoryPeaks=[], MaterialStates=[])
    checks = dict(piers=[], coupling_beams=[], floors=[], devices=[])
    for index, folder in enumerate(dict.fromkeys(Path(f).resolve() for f in histories), 1):
        info, rows = snapshot(folder, f"Run {index}", book["MaterialStates"], checks)
        book["Snapshots"].append(info)
        book["HistoryPeaks"].extend(rows)
    book.update(HistoryPiers=checks["piers"], HistoryHinges=checks["coupling_beams"],
                ElasticFloors=checks["floors"], ElasticDevices=checks["devices"])
    for name in ("OpeningMembers", "OpeningDetail", "OpeningTransfer", "OpeningResponse", "OpeningGroups", "OpeningPins", "OpeningDemands",
                 "StoreySizes", "MemberSizes", "Devices", "MemberChecks", "SteelBraces", "BraceNeighbours", "AdjacentCapacity", "TrialBars", "Transfer",
                 "OpenSeesMesh", "SectionRanges", "PinActions", "References", "Sections", "Sizing", "Storeys", "Initial",
                 "Core", "ShearSummary", "ShearChanges", "Combinations", "Recorders", "DesignFiles", "Sources"):
        book[name] = tables.get(name, [])
    for key in ("R90Columns", "R90Joints"):
        if tables.get(key):
            book[key] = tables[key]
    if tables.get("FVDsizing"):
        book["FVDsizing"] = tables["FVDsizing"]
    _workbook(out / "Recorders.xlsx", book)
    _document(out / "Recorders.docx", tables, book)
    tables["PeakActions"] = peaks
    if book["Snapshots"]:
        tables["HistoryScope"] = book["Snapshots"]
