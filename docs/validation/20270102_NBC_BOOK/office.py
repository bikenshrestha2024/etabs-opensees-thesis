"""Publish the same frozen tables as Form 47. [REF docs/validation/20270102_NBC_BOOK/README.md]"""
from io import BytesIO
from collections import Counter
from pathlib import Path
from textwrap import wrap
from components.ui import nbc_book as book

NAVY, TEAL, BLUE, GOLD = "#143549", "#006961", "#2768A3", "#A04A13"
BAR_COLORS = ("#74588F", BLUE, TEAL, "#B47923")
BAR_FIELDS = tuple(book.bar_label(k) + " D/C" for k in book.SCHEDULES)
REFS = [
    ("Nepal NBC 105:2025", "§§1.2, 3.2, 4–7 and 9.3. Site spectrum, force, drift and nonlinear requirements. Check the printed cross-reference for drift.",
     "https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf"),
    ("PEER TBI 2017", "Sections 2 and 6, Appendix D.11 and Table E-1. Classify each action and protect the outrigger force path. Supplemental guidance.",
     "https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf"),
    ("ASCE/SEI 7-22 · Errata 1", "§16.4.2.1, p. E38. Both combinations include 1.3 Iₑ(Qᵤ − Qₙₛ) plus separate gravity effects. Eq. 16.4-1 also includes 0.2S.",
     "https://ascelibrary.com/doi/pdf/10.1061/9780784415788.err#page=38"),
    ("ANSI/AISC 341-22 · H6", "§H6.5b. Vn = 0.6 Asp Fy, φv = 0.90 for LRFD. Verify system scope, stiffening, buckling, anchorage and edge transfer under H6.",
     "https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180"),
    ("OpenSees · Element Recorder", "Converged step responses are observations from the model. Check time, sign, section and axis before forming a pair.",
     "https://opensees.berkeley.edu/wiki/index.php/Element_Recorder"),
    ("OpenSeesPy · ViscousDamper", "Maxwell series model. Dashpot speed differs from terminal speed.",
     "https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html"),
    ("OpenSeesPy · spectrum", "Modal analysis and response combination are separate operations.",
     "https://openseespydoc.readthedocs.io/en/latest/src/responseSpectrumAnalysis.html"),
    ("NISTIR 6936", "Prototype and production tests for energy dissipation systems. Obtain device-specific evidence.",
     "https://www.nist.gov/publications/guidelines-testing-passive-energy-dissipation-devices"),
    ("Al-Subaihawi et al. · Elsevier 2024", "Hybrid tests coupled a tall building model with a physical viscous damper. A test on another device cannot certify this one.",
     "https://www.sciencedirect.com/science/article/pii/S0141029624009106"),
    ("Yang et al. · MDPI 2026", "Performance targets include displacement and acceleration in an adaptive outrigger. Different control system.",
     "https://www.mdpi.com/2075-5309/16/23/4699"),
    ("Kavyashree and Rao · Springer 2026", "Compares control strategies for damped outriggers. Its response measures inform comparison, without supplying project capacity limits.",
     "https://link.springer.com/article/10.1007/s42452-026-09861-x"),
]
NOTES = {
 "Run plan": "One row per published job. A blank order denotes an original interval outside the main queue. Planned reinforcement is separate from verified results.",
 "Analysis settings": "The published Line bars and Paired settings differ by the reinforcement design file. Compare the file prefixes and setup hashes on Run plan.",
 "Section comparisons": "N, V, M, location and time refer to the new sampled peak only. The earlier and transfer peaks may occur at other times or locations. Pending pairs have no new values. See Basis for assumptions.",
 "Wall envelopes": "Whole pier N–M only at E = 200,000 MPa. Model J2 uses 345 MPa, expected 379.5 and reduced 310.5. Legacy used kN/m² as MPa. The model peak has its own location and time.",
 "Calculation audit": "Recomputed minus saved. Inspect beyond 0.001 kN or 0.000001 for periods and factors. Gravity and weight repeat by case. These tolerances check arithmetic only.",
 "System benchmark": "NBC Table 5-2 rows 20 and 10. Only R and Ω change at the saved period, weight and spectrum. Check the dual system and frame capacity independently.",
 "Native strains": "Direct recorder peaks. Compression and limit are dimensionless. Compare separate material regions. Peaking times and locations can differ.",
 "Motion coverage": "Count each event by schedule. Parts and swapped axes do not add independent records. Both orientations still require full histories.",
 "Member limits": "Separate schedules. Highest recorded screen per member family and layout. An absent family has no ratio.",
 "NLTHA windows": "ULS sizing intervals. Different parts and axis swaps of one event cannot be counted as independent earthquakes.",
 "Drift and shear": "Peak envelopes occur at independent times. Drift D/C uses rounded peak divided by 2.5%, so the last digits can differ.",
 "Transfer review": "One peak per independent comparison and window. Blank means no matched set. A low hinge rotation cannot prove anchorage.",
 "NLTHA checks": "Division = demand / limit. Pier and storey limits already divide strength by 1.3. " + book.WALL_SCREEN,
 "References": "Separate stress, first yield and buckling references. Preserve even small exceedances and review their force paths.",
 "FVD demand": "Envelope values can refer to different devices and instants. Ratios use full precision in the source. Ratings await supplier tests.",
 "Linear checks": "Peaks by layout and method. A member missing from a saved method has no verified ratio here.",
 "Periods": "Compare Rayleigh with the empirical cap. The adopted period uses the saved ESM run. Modal periods are shown separately.",
 "Seismic weights": "Active floor allocation differs from gravity. D + L is on the gravity basis. Mass = Wi / 9.81.",
 "Rayleigh steps": "Elastic trial displacements. Convert millimetres to metres in both terms. The trial force pattern uses Te.",
 "MRSM modes": "E0 modes. Inspect lateral-mode classification, cutoff and mass participation in addition to numerical agreement.",
 "MRSM scaling": "CQC base shear is formed before force scaling. Combine signed modal actions. Do not add separate support maxima.",
 "Gravity": "Support equilibrium is a global check. It does not demonstrate pointwise agreement with an independent model.",
 "ESM factors": "ULS ESM is a reference for this 99.6 m tower. The dual-system assumption requires an independent 25% frame check.",
}


def _key(r):
    return r["Layout"], r["State"], r["Axis"]


def summary(t):
    out = []
    for layout in book.LAYOUTS:
        w = {r["Item"]: r["Weight (kN)"] for r in t["Weight totals"] if r["Layout"] == layout}
        record = {"Layout": layout, "D + L (kN)": w["Full D + L"], "Active W (kN)": w["Active W"]}
        for family, column, key in (("Periods", "T", "Adopted (s)"), ("ESM factors", "V", "Base shear (kN)"),
                                    ("MRSM scaling", "CQC", "CQC (kN)")):
            for axis in "XY":
                row, = [r for r in t[family] if _key(r) == (layout, "ULS", axis) and r.get("Eccentricity","E0") == "E0"]
                record[column + axis + (" (s)" if column == "T" else " (kN)")] = row[key]
        for bars in book.SCHEDULES:
            values = [r["D/C"] for r in t["NLTHA windows"] if r["Layout"] == layout and r["Bars"] == bars and r["D/C"] is not None]
            record[book.bar_label(bars) + " D/C"] = max(values, default=None)
        out.append(record)
    return out


def _expressions(t):
    # Formula addresses are local to each unfiltered table. Cached values are the independently evaluated Python results.
    from xlsxwriter.utility import xl_col_to_name
    ranges = {}
    for name in ("Rayleigh steps", "ESM storeys", "MRSM modes"):
        for i, r in enumerate(t[name], 5):
            lo, hi = ranges.get((name, _key(r)), (i, i))
            ranges[name, _key(r)] = lo, i
    factors = {_key(r): i for i,r in enumerate(t["ESM factors"],5)}
    scales = {(_key(r),r["Eccentricity"]): i for i,r in enumerate(t["MRSM scaling"],5)}
    def expr(name, r, i):
        if name == "System benchmark":
            src = factors[_key(r)]
            return {"Period (s)": f"'ESM factors'!H{src}", "C or Cs": f"'ESM factors'!K{src}",
                    "Dual Cd": f"F{i}/(G{i}*H{i})", "Dual V (kN)": f"I{i}*E{i}",
                    "Wall Cd": f"F{i}/(K{i}*L{i})", "Wall V (kN)": f"M{i}*E{i}",
                    "Change (kN)": f"N{i}-J{i}", "Change (%)": f"100*O{i}/J{i}"}
        if name == "Calculation audit":
            return {"Force factor": f"MAX(1,G{i}/H{i})"}
        if name == "Native strains":
            return {"Reference ratio": f"F{i}/G{i}"}
        if name == "Load breakdown":
            return {"Dead (kN)": f"SUM(C{i}:K{i})", "Full D + L (kN)": f"L{i}+M{i}"}
        if name == "Wall areas":
            return {"Awi (m²)": f"(D{i}-E{i})*F{i}", "Aw term (m²)": f"G{i}*(0.2+MIN(H{i},I{i})^2)"}
        if name == "Gravity":
            return {"Applied (kN)": f"D{i}*G{i}+E{i}*H{i}+F{i}*I{i}", "Balance (kN)": f"K{i}-J{i}"}
        if name == "Seismic weights":
            return {"W (kN)": f"D{i}+0.3*E{i}+0.6*F{i}+0*G{i}", "Mass (t)": f"I{i}/9.81"}
        if name == "Empirical periods":
            return {"H^0.75": f"C{i}^0.75", "Empirical (s)": f"E{i}*F{i}", "Cap (s)": f"1.25*G{i}"}
        if name == "Periods":
            return {"Cap (s)": f"1.25*D{i}", "Adopted (s)": f"MIN(E{i},'Rayleigh totals'!K{i})"}
        if name == "Rayleigh steps":
            return {"W d² (kN m²)": f"F{i}*(H{i}/1000)^2", "F d (kN m)": f"G{i}*H{i}/1000"}
        if name == "Rayleigh totals":
            a, b = ranges["Rayleigh steps", _key(r)]
            return {"ΣW d² (kN m²)": f"SUM('Rayleigh steps'!I{a}:I{b})",
                    "ΣF d (kN m)": f"SUM('Rayleigh steps'!J{a}:J{b})",
                    "Held twist (s)": f"2*PI()*SQRT(G{i}/(I{i}*H{i}))"}
        if name == "ESM factors":
            if r["Soil"] != "C":
                raise ValueError("Review spectrum formulas for changed site")
            return {"Ch": f"IF(H{i}<=1,2.5,IF(H{i}<=4,2.5/H{i},10/H{i}^2))",
                    "k": f"MAX(1,MIN(2,0.75+0.5*H{i}))",
                    "C": f"I{i}*F{i}*G{i}", "C or Cs": f'IF(B{i}="ULS",J{i},0.2*J{i})',
                    "Cd": f"K{i}/(L{i}*M{i})", "Base shear (kN)": f"N{i}*O{i}", "Drift factor": f"L{i}*T{i}"}
        if name == "ESM storeys":
            a, b = ranges[name, _key(r)]
            source = factors[_key(r)]
            return {"Wi hi^k": f"F{i}*E{i}^'ESM factors'!R{source}", "Fraction": f"G{i}/SUM(G${a}:G${b})",
                    "Force (kN)": f"H{i}*'ESM factors'!P{source}", "Shear (kN)": f"SUM(I{i}:I${b})",
                    "Drift D/C": f"N{i}/O{i}"}
        if name == "MRSM modes":
            a, _ = ranges[name, _key(r)]
            src = factors[_key(r)]
            return {"Cumulative (%)": f"SUM(G${a}:G{i})",
                    "Effective W (kN)": f"G{i}/100*'ESM factors'!O{src}",
                    "Ch": f"IF(E{i}<0.1,1+15*E{i},IF(E{i}<=1,2.5,IF(E{i}<=4,2.5/E{i},10/E{i}^2)))",
                    "C": f"J{i}*'ESM factors'!F{src}*'ESM factors'!G{src}",
                    "C or Cs": f'IF(B{i}="ULS",K{i},0.2*K{i})',
                    "Cd": f"L{i}/('ESM factors'!L{src}*'ESM factors'!M{src})",
                    "Cd Wi (kN)": f"M{i}*I{i}", "Difference (kN)": f"O{i}-N{i}"}
        if name == "MRSM scaling":
            return {"Force factor": f"MAX(1,I{i}/J{i})", "Scaled shear (kN)": f"J{i}*L{i}"}
        if name == "MRSM storeys":
            src = scales[_key(r),r["Eccentricity"]]
            return {"Shear (kN)": f"G{i}*'MRSM scaling'!L{src}", "Drift D/C": f"K{i}/L{i}"}
        if name in ("Drift and shear", "NLTHA checks"):
            numerator, denominator, target = {
                "Drift and shear":("Peak (%)","ULS limit (%)","Drift D/C"),
                "NLTHA checks":("Demand","Limit","Division")}[name]
            a, b = [xl_col_to_name(list(r).index(k)) for k in (numerator, denominator)]
            return {target: f"{a}{i}/{b}{i}"}
        return {}
    return expr


def spreadsheet(path, t, overview):
    import xlsxwriter
    formula = _expressions(t)
    with xlsxwriter.Workbook(path, {"constant_memory": True, "strings_to_formulas": False, "strings_to_urls": False}) as wb:
        def fmt(**kw):
            return wb.add_format({"font_name":"Calibri", "font_size":10, "valign":"vcenter", **kw})
        title = fmt(bold=True, font_size=15, bg_color=NAVY, font_color="white")
        sub = fmt(bg_color="#E5F2F1", font_color=TEAL, text_wrap=True)
        link = fmt(underline=1, font_color=BLUE)
        header = fmt(bg_color=TEAL, bold=True, font_color="white", text_wrap=True)
        alert = fmt(font_color=GOLD, bg_color="#FFEADB", bold=True)
        formats = {}
        for odd in (0,1):
            for kind in ("text","number","count","formula"):
                opts = {"text_wrap":True} if kind == "text" else {"num_format":"#,##0" if kind=="count" else "#,##0.0000000"}
                formats[odd,kind] = fmt(font_color=TEAL if kind=="formula" else NAVY, bg_color="#F0F6F8" if odd else "#FFFFFF", **opts)
        start = wb.add_worksheet("Overview")
        start.hide_gridlines(2)
        start.set_column(0, 12, 16)
        start.set_column(0, 0, 21)
        start.set_row(0, 35)
        start.merge_range("A1:M1", "47    /    NBC 105:2025     •     M0–M6 calculation book", title)
        start.set_row(1, 30)
        start.merge_range("A2:M2", f"{len(t['NLTHA windows'])} published windows   /   {len(t['NLTHA checks'])} project checks   /   Design open.   " + book.section_summary(t), sub)
        start.merge_range("A3:M3", "ULS   ·   V = ESM benchmark   ·   CQC = unscaled MRSM at zero eccentricity   ·   Original, Earlier, Line bars and Paired are separate. Blank means no verified peak.", sub)
        start.set_row(3, 31)
        start.write_row(3, 0, list(overview[0]), header)
        for i,r in enumerate(overview,4):
            start.set_row(i, 21)
            for j,v in enumerate(r.values()):
                start.write(i,j,v,formats[i%2, "number" if j else "text"])
        for i, (label, indices, y, loc) in enumerate((
                ("ULS reference and modal shear", (5,6,7,8), "Base shear (kN)", "A13"),
                ("Short-window project peaks", (9,10,11,12), "D/C", "G13"))):
            chart = wb.add_chart({"type":"column"})
            for col, color in zip(indices, BAR_COLORS if i else (TEAL, BLUE, "#D59137", "#7593A4"), strict=True):
                # The overview rows have been streamed out of memory. Supply the chart caches
                # alongside the live references so previews can show every point before Excel opens.
                field = list(overview[0])[col]
                chart.add_series({"name":["Overview",3,col], "name_data":[field],
                                  "categories":["Overview",4,0,10,0], "categories_data":[r["Layout"] for r in overview],
                                  "values":["Overview",4,col,10,col], "values_data":[r[field] for r in overview],
                                  "fill":{"color":color}, "border":{"none":True}})
            chart.set_title({"name":label,"name_font":{"size":12}})
            chart.set_y_axis({"name":y,"min":0, **({"max":1} if i and all((r[k] or 0)<=1 for r in overview for k in BAR_FIELDS) else {})})
            chart.set_legend({"position":"bottom","font":{"size":8}})
            chart.set_size({"width":535,"height":282})
            start.insert_chart(loc,chart)
        start.merge_range("A28:M28","Calculation sheets   /   Select a link. Teal numbers are formulas. Empty cells retain missing or inapplicable evidence.",header)
        for i,k in enumerate(t):
            start.write_url(28+i//3, 4*(i%3), "internal:'"+k+"'!A1", link, k)
        start.freeze_panes(4,1)
        start.set_landscape()
        start.fit_to_pages(1,1)
        for name, rows in t.items():
            if not rows:
                raise ValueError(f"No data for {name}")
            rows = book.displayed(rows)
            ws = wb.add_worksheet(name)
            ws.hide_gridlines(2)
            ws.freeze_panes(4,1)
            ws.set_landscape()
            ws.fit_to_pages(1,0)
            ws.repeat_rows(0,3)
            fields = list(rows[0])
            ws.set_row(0,30)
            ws.set_row(1,33)
            ws.merge_range(0,0,0,max(4,len(fields)-1),name+"     /     NBC 105:2025   •   T3",title)
            ws.merge_range(1,0,1,max(4,len(fields)-1),NOTES.get(name, "Saved M0–M6 results. Use filters to compare like cases. See Acceptance guide and Sources for scope."),sub)
            ws.write_url(2,0,"internal:Overview!A1",link,"Overview")
            ws.set_row(3,35)
            ws.write_row(3,0,fields,header)
            widths = []
            for j,k in enumerate(fields):
                width = min(64, max(15, len(k)+3, max((len(str(r[k]))+2 for r in rows if isinstance(r[k],str)),default=0)))
                widths.append(width)
                ws.set_column(j,j,width)
                if k.endswith("D/C") or k in ("Reference ratio", "Earlier peak", "Transfer peak"):
                    ws.conditional_format(4,j,len(rows)+3,j,{"type":"cell","criteria":">","value":1,"format":alert})
                if k == "Arithmetic":
                    ws.conditional_format(4,j,len(rows)+3,j,{"type":"text","criteria":"containing","value":"Inspect","format":alert})
            for i,r in enumerate(rows,4):
                if list(r)!=fields:
                    raise ValueError("Inconsistent headers "+name)
                expr = formula(name,r,i+1)
                lines = max([1]+[len(wrap(v,max(8,widths[j]-5))) for j,v in enumerate(r.values()) if isinstance(v,str)])
                ws.set_row(i, min(250, 8+15*lines))
                for j,(k,v) in enumerate(r.items()):
                    if k in expr and v is not None:
                        ws.write_formula(i,j,"="+expr[k],formats[i%2,"formula"],v)
                    elif k=="URL":
                        ws.write_url(i,j,v,link,"Open source")
                    else:
                        kind = "count" if isinstance(v,int) else "number" if isinstance(v,float) else "text"
                        ws.write(i,j,v,formats[i%2,kind])
            ws.autofilter(3,0,len(rows)+3,len(fields)-1)

def report(path,t,overview):
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.opc.constants import RELATIONSHIP_TYPE
    from matplotlib.figure import Figure

    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.27), Inches(11.69)
    s.top_margin, s.bottom_margin = Inches(.82), Inches(.72)
    s.left_margin, s.right_margin = Inches(.74), Inches(.74)
    body = doc.styles["Normal"]
    body.font.name, body.font.size = "Calibri", Pt(10.5)
    body.font.color.rgb = RGBColor.from_string(NAVY[1:])
    body.paragraph_format.space_after = Pt(6)
    body.paragraph_format.line_spacing = 1.08
    header = s.header.paragraphs[0]
    header.add_run("STRUCTURAL REVIEW     /     M0–M6                                       NBC 105:2025      •      47").bold = True
    foot = s.footer.paragraphs[0]
    foot.add_run("Trial 3    /    Research calculations    •    Design acceptance open                                  ").font.size = Pt(9)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"),"PAGE")
    foot._p.append(field)

    def heading(label,title,first=False):
        p=doc.add_paragraph()
        p.paragraph_format.page_break_before = not first
        a=p.add_run(label.upper())
        a.bold=True
        a.font.color.rgb=RGBColor.from_string(TEAL[1:])
        p=doc.add_paragraph()
        a=p.add_run(title)
        a.font.size=Pt(22)
        a.bold=True

    def note(head,txt):
        p=doc.add_paragraph()
        p.add_run(head+"  ").bold=True
        p.add_run(txt)

    def table(labels,items,widths):
        grid=doc.add_table(rows=0,cols=len(labels))
        grid.autofit=False
        for col,w in zip(grid.columns,widths):
            col.width= Inches(w)
        for i,values in enumerate([labels,*items]):
            row=grid.add_row()
            tr=row._tr.get_or_add_trPr()
            tr.append(OxmlElement("w:cantSplit"))
            if not i:
                tr.append(OxmlElement("w:tblHeader"))
            for cell,txt,w in zip(row.cells,values,widths,strict=True):
                cell.width= Inches(w)
                shade=OxmlElement("w:shd")
                shade.set(qn("w:fill"), NAVY[1:] if not i else ("ECF3F6" if i%2 else "F8FAFB"))
                cell._tc.get_or_add_tcPr().append(shade)
                p=cell.paragraphs[0]
                p.paragraph_format.space_before=Pt(3)
                p.paragraph_format.space_after=Pt(3)
                if i and w<1.15:
                    p.alignment=2
                run=p.add_run(str(txt))
                run.font.size=Pt(9)
                run.bold=not i
                if not i:
                    run.font.color.rgb=RGBColor.from_string("FFFFFF")
        doc.add_paragraph().paragraph_format.line_spacing=Pt(2)

    def graphic(sets, ylabel, limit=False):
        f=Figure(figsize=(7,2.65),layout="constrained")
        ax=f.add_subplot()
        width = .75 / len(sets)
        for n,(name,field) in enumerate(sets):
            vals=[row[field] if row[field] is not None else float("nan") for row in overview]
            color = BAR_COLORS[n] if limit else (TEAL, BLUE)[n]
            ax.bar([i + width*(n-(len(sets)-1)/2) for i in range(7)],vals,width*.94,color=color,label=name)
        ax.set_xticks(range(7),book.LAYOUTS)
        ax.set_ylabel(ylabel,fontsize=9)
        ax.tick_params(labelsize=9)
        ax.set_axisbelow(True)
        ax.grid(axis="y",color="#E0E8EB")
        ax.spines[["top","right","left"]].set_visible(False)
        ax.legend(frameon=False,fontsize=8,ncol=len(sets),loc="lower center",bbox_to_anchor=(.5,1.01))
        if limit:
            ax.axhline(1,color=GOLD,linestyle="--")
        buffer=BytesIO()
        f.savefig(buffer,format="png",dpi=160)
        buffer.seek(0)
        doc.add_picture(buffer,width=Inches(6.67))
        f.clear()

    groups=Counter(r["Arithmetic"] for r in t["NLTHA checks"])
    inside=Counter(r["Screen"] for r in t["NLTHA windows"])
    heading("01     /     Engineering decision","NBC 105 calculation book",True)
    note("Use D/C for each action.","A value at or below one addresses the chosen limit only. Classify the action and verify its demand, capacity, material basis and performance objective before accepting it.")
    note("Form 46",f"{len(t['NLTHA windows'])} published short ULS windows. {inside['Inside']} inside the project limits, {inside['Over']} over and {inside['Incomplete']} incomplete. No full-record suite decision follows from these windows.")
    note("Section review",book.section_summary(t)+". See chapter 7 for scope.")
    counts = Counter(r["Bars"] for r in t["NLTHA windows"])
    graphic([(f"{book.bar_label(k)} ({counts[k]})",book.bar_label(k)+" D/C") for k in book.SCHEDULES],"Peak project D/C",True)
    note("Read by schedule.",f"{counts['original']} original and {sum(counts[k] for k in book.SCHEDULES if k != 'original')} later windows have verified schedules. {counts['unverified']} await verification. Blank means no verified result. The earthquake sets differ.")
    table(("Decision","Evidence required"),[
        ("Force-controlled","Protect shear, axial load paths, joints, connections, anchorage and collectors against the applicable force demands."),
        ("Deformation-controlled","Compare strain, rotation and shortening with substantiated cyclic limits for the actual detailing and load history."),
        ("Global and devices","Check stability, transient drift, residual response, acceleration and the qualified device and support envelopes.")],(1.8,4.97))
    note("Arithmetic check",f"{groups['Matches']} saved ratios reproduce by division at the displayed precision. {groups['Summary only']} rows lack separate operands in the joined tables. {groups['Inspect']} need investigation. A normalized demand divided by one does not independently validate capacity.")
    note("Scope","Companion workbook sheets allow selection by layout, state, axis, bar schedule and interval. Empty cells preserve missing or inapplicable data.")

    heading("02     /     Nonlinear evidence","What remains open")
    table(("Family","Independent action to verify"),[(k,v) for k,v in book.DECISIONS.items()],(1.39,5.38))
    peaks = []
    for name in ("Net RC", "Plate N-M-V", "Coupling transfer"):
        rows = [r for r in t["Transfer review"] if r["Comparison"] == name and r["Reference ratio"] is not None]
        high = max(rows, key=lambda r: r["Reference ratio"])
        peaks.append(f"{name} {high['Reference ratio']:.5f} in {high['Layout']} {high['Interval']}, S{high['Storey']} ({len(rows)} windows)")
    note("Transfer references",". ".join(peaks)+". Verify load paths separately from project limits.")
    covers = [f"{r['Layout']} {r['Region'].split()[0]} {r['Location']} S{r['Storey']} at {r['Reference ratio']:.5f}"
              for r in t["Native strains"] if r["Region"].endswith("cover") and r["Reference ratio"] >= 1]
    note("Cover strain",f"{len(covers)} direct peak ratios at or above the unconfined cutoff. " +
         ", ".join(covers[:4]) + ". Inspect local damage and bar restraint. See Native strains for separate core and web peaks.")
    note("Concrete","Uniform M45 is the cube grade. The model assigns 36 MPa to plain cover and webs. The confined core applies to the frame interaction model and the end-zone concrete law. The gross axial comparison uses 0.80[0.85 × 36(Ag − As) + 550As] in N for areas in mm².")
    note("Dampers","The project uses a Maxwell spring with Cd = 5,200 and α = 0.4. At 3,000 kN the dashpot speed is 0.253 m/s and the spring extends 8.28 mm. Check the assumed ±125 mm stroke and 3,000 kN rating with actual tests. The brace force path must also address at least the observed 8,570.63 kN tension and applicable capacity design actions.")

    heading("03     /     Gravity and seismic mass","From floor loads to active weight")
    table(("Layout","D + L, kN","Before exclusion","Excluded, kN","Active W, kN"),
          [(m,*[f"{next(r['Weight (kN)'] for r in t['Weight totals'] if r['Layout']==m and r['Item']==k):,.2f}" for k in
                 ("Full D + L","Before support exclusion","Excluded at fixed supports","Active W")])for m in book.LAYOUTS],(.78,1.45,1.62,1.4,1.52))
    note("M0 gravity","306,323.989 kN dead + 46,080.000 kN live + 720.000 kN roof = 353,123.989 kN. The workbook compares the downward magnitude with the sum of 32 vertical reactions. Global balance cannot establish individual support equivalence.")
    note("M0 seismic mass","NBC §5.2 Table 5-1 gives D + 0.30Lother + 0.60Lstorage + 0Lroof. Before exclusion the weight is 320,147.989 kN. Subtracting 2,274.093 kN at restrained points gives 317,873.896 kN. Divide each active floor weight by 9.81 m/s² for mass in tonnes.")
    note("Allocation","The gravity base row is not identical to the excluded mass. The active distribution reallocates part of the dead load to level 1. Load breakdown, Weight totals and Seismic weights reconcile the two allocations.")
    note("Load combinations","The Gravity sheet separates full gravity, the factored benchmark and the two preload profiles. Load combinations lists the saved coefficients and resultant reactions. Directions, eccentricity and signs remain separate.")
    note("System factors","The saved dual composite wall classification uses Rμ = 3.5, Ωu = 1.4 and Ωs = 1.2 under Table 5-2 row 20. Confirm the independent 25% moment-frame requirement, force paths and detailing. A damper alone does not establish a ductility factor.")

    heading("04     /     Periods and ESM","Which period sets the shear?")
    note("Empirical method","At H = 99.6 m, use Aw = Σ Awi[0.2 + (Lwi/H)²], kt = 0.075/√Aw and Te = kt H^0.75 for the selected concrete wall system. The workbook lists the alternative structural classes for comparison.")
    note("Rayleigh check","TR = 2π√[Σ(Wi di²)/(9.81 ΣFi di)]. The trial pattern uses Te. Convert the held-twist static displacement to metres. The adopted period is the smaller of the saved Rayleigh period and 1.25Te.")
    table(("M0 state","Axis","Te, s","Cap, s","TR, s","Used, s","Modal, s"),
          [(r["State"],r["Axis"],*[f"{r[k]:.5f}" for k in ("Empirical (s)","Cap (s)","Rayleigh (s)","Adopted (s)","Modal (s)")])
           for r in t["Periods"] if r["Layout"]=="M0"],(1,.61,.94,1,1,1,1.18))
    note("X-wall assumption","The adopted Aw groups each X wall line across its openings and subtracts the openings from concrete area. Verify this grouping and the use of overall wall thickness in a plated section. The modal eigenperiod is a separate result.")
    note("M0 X at ULS","The saved site uses soil C, Z = 0.35 and I = 1. C = 1.300219 × 0.35 × 1 = 0.455077. Cd = C/(3.5 × 1.4) = 0.092873. V = Cd W = 29,521.835 kN using unrounded values. At SLS the design coefficient uses 0.2C/Ωs.")
    note("Storey distribution","Fi = V Wi hi^k / Σ(Wj hj^k). For M0 X at ULS, k = 1.71138. The first floor receives 13.013 kN and the first-storey shear sums all floor forces. Use the ESM storeys sheet for the drift case, P–Δ response and amplification.")
    note("Applicability","The tower exceeds the NBC §3.2.1 height and period limits for standalone ULS ESM. ESM provides the §7.5 force reference. SLS ESM is permitted.")

    heading("05     /     MRSM","From modal mass to design forces")
    graphic([("ESM benchmark","VX (kN)"),("Unscaled CQC","CQCX (kN)")],"ULS X shear (kN)")
    table(("ULS E0","Vx, kN","CQC X, kN","Scale X","Vy, kN","CQC Y, kN","Scale Y"),
          [(r["Layout"],*[v for a in "XY" for v in (f"{r['V'+a+' (kN)']:,.0f}",f"{r['CQC'+a+' (kN)']:,.0f}",f"{r['V'+a+' (kN)']/r['CQC'+a+' (kN)']:.4f}")])for r in overview],
          (.79,1,1.11,.88,.98,1.1,.9))
    note("Modal participation","Use the direction-specific modal weight and spectrum to obtain Vi. Review the 90% threshold, lateral mode classification and the 33 Hz rule. M0 ULS X first reaches 90% in mode 8. A classification marked REVIEW_MODE_SHAPE needs interpretation.")
    note("Combination","CQC = √(Σi Σj ρij Vi Vj). Preserve signed modal terms. Use max(1, VESM / VCQC) on forces under §7.5. For M0 X this is 1.27500. Displacements keep a §7.5 multiplier of 1.0. The separate drift amplification still applies.")
    note("Scope","Check E0 and both eccentricity signs independently. The linear models omit damper hosts. The device contribution needs nonlinear history evaluation. See MRSM modes, MRSM scaling and MRSM storeys.")

    heading("06     /     Arithmetic and system choice","How the system factors affect shear")
    audit = t["Calculation audit"]
    matched = sum(r["Arithmetic"] == "Matches" for r in audit)
    note("Reconciliation",f"{matched} of {len(audit)} direction, limit state and eccentricity cases match. The arithmetic tolerances are 0.001 kN for forces and 0.000001 for periods in seconds and multipliers. Design acceptance stays open.")
    note("Calculation audit","Review full gravity equilibrium, the sum of active weights, the Rayleigh calculation and the period cap. Compare Cd W with saved shear and the sum of floor forces. Use the saved CQC shear to check §7.5 force scaling and the separate displacement multiplier of one.")
    note("Table 5-2","Row 20 assumes a dual system with a composite wall. Row 10 models the same wall category as a structural wall system. This comparison holds each saved period, weight and spectrum fixed and changes only ductility and overstrength.")
    benchmark = t["System benchmark"]
    table(("M0 case","Dual R / Ω","Wall R / Ω","Dual V, kN","Wall V, kN","ΔV, %"),
          [(f"{r['State']} {r['Axis']}", f"{r['Dual R']:g} / {r['Dual Ω']:g}", f"{r['Wall R']:g} / {r['Wall Ω']:g}",
            f"{r['Dual V (kN)']:,.2f}", f"{r['Wall V (kN)']:,.2f}", f"{r['Change (%)']:.3f}")
           for r in benchmark if r["Layout"] == "M0"],(1.,1.15,1.12,1.32,1.32,.86))
    note("Force benchmark","ULS uses C(T)W / (Rμ Ωu). SLS uses Cs(T)W / Ωs. Check frame capacity and system eligibility independently. Do not apply the percentage change to NLTHA demands, device ratings or member D/C.")
    table(("Layout", "Original", "Earlier", "Line bars", "Paired", "Checks", "Verified division", "No operands"),
          [(m, *[sum(r["Layout"] == m and r["Bars"] == k for r in t["NLTHA windows"]) for k in book.SCHEDULES],
            sum(r["Layout"] == m for r in t["NLTHA checks"]),
            *[sum(r["Layout"] == m and r["Arithmetic"] == k for r in t["NLTHA checks"]) for k in ("Matches","Summary only")])
           for m in book.LAYOUTS],(.66,.74,.7,.83,.72,.76,1.26,1.0))
    note("Record identity","The four schedule counts are verified short windows. NLTHA windows retains both the published label and the installed table hash. A missing operand leaves the division blank.")

    heading("07     /     Section comparisons","Whole walls and signed beam forces")
    sections = t["Section comparisons"]
    matched = [r for r in sections if r["Evidence"] == "Matched"]
    pairs = Counter(r["Evidence"] for r in t["Wall envelopes"])
    note("Publication",f"{pairs['Matched']} intervals have both comparisons, corrected wall envelopes and verified schedules. "
         f"Pending checks cover {pairs['Pending pair']} pairs, {pairs['Pending schedule']} schedules and "
         f"{pairs['Pending wall envelope']} corrected wall envelopes. Each action uses its matched intervals.")
    by_schedule, controls = [], []
    for action, *_ in book.SECTIONS.values():
        cases = [r for r in matched if r["Action"] == action]
        for bars in book.SCHEDULES:
            rows = [r for r in cases if r["Bars"] == bars]
            if rows:
                by_schedule.append((action, book.bar_label(bars), len(rows), sum(r["Reference ratio"] > 1 for r in rows),
                                    f"{max(r['Reference ratio'] for r in rows):.5f}",
                                    f"{max(r['Earlier peak'] for r in rows):.5f}"))
        if cases:
            high = max(cases, key=lambda r:r["Reference ratio"])
            location = str(high["Location"]) if high["Storey"] is None else f"S{high['Storey']} · {high['Location']}"
            controls.append((f"{high['Layout']} {high['Interval']}", location,
                             f"{high['Local time (s)']:.4f}",*[f"{high[k]:,.1f}" for k in ("N (kN)","V (kN)","M (kN·m)")]))
    table(("Comparison","Bars","Runs","Over 1","Peak","Earlier peak"),by_schedule,(1.73,1.0,.72,.85,1.06,1.41))
    note("Earlier peaks","The separate sampled peaks use the plate alone or treat compression as tension. Check all-step wall cuts separately.")
    if controls:
        table(("Interval","Peak location","Time, s","N, kN","V, kN","M, kN·m"),controls,(1.39,1.62,.74,1.,1.,1.02))
        note("Peak samples","Each row gives concurrent forces at local time. N is positive in compression for piers and in tension for coupling beams.")
    corrected = [r for r in t["Wall envelopes"] if r["Evidence"] == "Matched"]
    if corrected:
        values = []
        for fy,k in ((379.5,"Expected D/C"), (345,"Model Fy D/C"), (310.5,"Reduced Fy D/C")):
            ratios = [r[k] for r in corrected if r[k] is not None]
            values.append(f"{fy} MPa at {max(ratios):.5f} ({len(ratios)} windows)" if ratios else f"{fy} MPa pending")
        note("Corrected N–M peaks",", ".join(values)+". Legacy calculations used 200,000,000 kN/m² as MPa, overstating E by 1,000.")
    note("Wall",book.SECTION_BASIS["wall_section"])
    note("Beam",book.SECTION_BASIS["coupling_signed"]+" The sampled numerator is |V| + 2|M|/L + max(N, 0) tan θ.")

    heading("08     /     Job and schedule identity","Planned and installed reinforcement")
    plans = t["Run plan"]
    note("Run plan",f"The published plan lists {len(plans)} intervals, including {sum(r['Order'] is None for r in plans)} original runs outside the main queue. "
         "Each ordered job has an earthquake, both horizontal records, an interval, a scale and a setup hash. The plan gives no evidence of completion by itself.")
    table(("Schedule", "Planned", "Verified", "Awaiting review", "Plan only"),
          [(label,len(group),*[sum(r["Evidence"] == status for r in group) for status in
           ("Installed","Published · verification pending","Plan only")]) for label in book.SCHEDULES.values()
           for group in [[r for r in plans if r["Planned bars"] == label]]],(2.02,.98,.94,1.64,1.09))
    note("Schedule assignment","Use the individual job. The second part of Hector Mine XY can use different bars between layouts. "
         "The original intervals and the later six-leg set both carried the earlier summary label. Their installed table hashes separate them.")
    setup = {(r["Layout"],r["Setting"]):r for r in t["Analysis settings"] if r["Group"] == "Files"}
    table(("Layout", "Model", "Line bars design", "Paired design"),
          [(m,setup[m,"Model"]["Line bars"],setup[m,"Bars"]["Line bars"],setup[m,"Bars"]["Paired"])
           for m in book.LAYOUTS],(.73,1.87,2.11,2.06))
    note("File identity","The table shows the first twelve SHA-256 characters. The workbook lists the setup hash per job. "
         "Compare the full reinforcement table hash in NLTHA windows for each verified interval.")
    note("Settings",f"The Analysis settings sheet compares {len(t['Analysis settings'])} input entries. "
         "Only the reinforcement design file differs between the Line bars and Paired columns. Original intervals have no queue setup hash.")
    note("Design scope","Paired adds reinforcement beside wall openings and strengthens selected receiver beams. "
         "Only recorded paired analyses can contribute a paired project peak. Earlier force comparisons and isolated proof runs stay separate.")
    note("Wall shear",book.WALL_SCREEN + " The saved limit already divides strength by 1.3. Residual RC and jamb shear uses net concrete area. See chapter 9 for conditions.")

    heading("09     /     Basis and further evidence","Before an overall acceptance decision")
    note("NBC 105:2025 §§1.2 and 9.3","Retain NBC minimum forces. Verify 3D behaviour, gravity, P–Δ, inherent torsion, hysteresis, degradation and damping. Use hazard-compatible paired components, the lower fitted factor for both and both axis permutations.")
    note("Records","Check the target C(T)/Ωu from Tn to √Rμ × T1 and the factor range 0.33–3. Check Δt ≤ min(record step, T1/100, Tn, 0.01 s). Evaluate full independent records. Below seven take maxima, above seven take means. Resolve exactly seven with the authority.")
    note("Drift","The printed §9.3.3.1 refers to §5.6. Numerical limits appear in §5.5.3 at 2.5% ULS and 0.6% SLS. Confirm the cross-reference. A short-window end displacement is not residual drift.")
    note("Evidence","Use the links below for interpretation. The cited tests and control systems cannot certify the installed project or supply its missing capacity limits.")
    for title,detail,url in REFS:
        p=doc.add_paragraph()
        hyp=OxmlElement("w:hyperlink")
        hyp.set(qn("r:id"),p.part.relate_to(url,RELATIONSHIP_TYPE.HYPERLINK,is_external=True))
        r=OxmlElement("w:r")
        pr=OxmlElement("w:rPr")
        color=OxmlElement("w:color")
        color.set(qn("w:val"),BLUE[1:])
        pr.append(color)
        pr.append(OxmlElement("w:b"))
        r.append(pr)
        text=OxmlElement("w:t")
        text.text=title
        r.append(text)
        hyp.append(r)
        p._p.append(hyp)
        p.add_run("   "+detail).font.size=Pt(9)
    doc.save(path)


def export(target,t):
    target = Path(target)
    target.mkdir(exist_ok=True,parents=True)
    overview = summary(t)
    t["Sources"] = [dict(Source=a, Scope=b, URL=c) for a,b,c in REFS]
    spreadsheet(target/(book.BOOK+".xlsx"),t,overview)
    report(target/(book.BOOK+".docx"),t,overview)
