"""Form 46 publication from the frozen review. [REF docs/source/docs/validation/20270102_FORM46/office46.py.md]"""
from io import BytesIO
from pathlib import Path
import re
import sys

import xlsxwriter
from xlsxwriter.utility import xl_col_to_name
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from components.ui import acceptance46 as ac
from components.ui import review55

NBC = "https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf"
SOURCES = (
    ("NBC 105:2025  §§5.5.3, 9.3  /  drift, input and evaluation", NBC+"#page=69"),
    ("NBC 105:2025  Annex A §§4.3, 5.3, 5.5  /  detailing and diagonal steel", NBC+"#page=102"),
    ("PEER TBI 2017  /  action classification and modelling, Appendix E",
     "https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf#page=144"),
    ("OpenSeesPy  /  ViscousDamper, spring in series", "https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html"),
    ("OpenSees  /  material-tagged fibre selection", "https://github.com/OpenSees/OpenSees/blob/master/SRC/material/section/FiberSection3d.cpp#L461-L463"),
    ("AISC 341-22  /  §H6.5c plate restraint, subject to applicability", "https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180"),
    ("NIST  /  Guidelines for testing passive energy dissipation devices",
     "https://www.nist.gov/publications/guidelines-testing-passive-energy-dissipation-devices"))
NAVY, TEAL, MIST, RUST = "133449", "09675E", "E8F4F3", "97430F"
MORE = (
    ("Taylor Devices 20870  /  metric specifications, p. 1",
     "https://www.taylordevices.com/custom/pdf/brochures/Taylor%20Devices%20FVD%20Dimensions_Metric.pdf"),
    ("Taylor Devices  /  US specifications and rating comparison",
     "https://www.taylordevices.com/custom/pdf/brochures/Taylor%20Devices%20FVD%20Dimensions.pdf"),
    ("Taylor Devices  /  dynamic testing and shipment reports",
     "https://www.taylordevices.com/products/fluid-viscous-damper/"),
    ("AISC 341-22  /  Table D1.1 and §F2.6c, brace connections",
     "https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=129"),
    ("Swanson et al. 2025  /  cyclic testing of round HSS braces",
     "https://files.ssrcweb.org/proceedings/2025/Swanson_et_al_SSRC_2025.pdf#page=10"),
    ("Elchalakani et al. 2003  /  fixed-end CHS tests",
     "https://doi.org/10.1061/(ASCE)0733-9445(2003)129:4(507)"),
    ("OpenSeesPy  /  fatigue parameters and damage accumulation",
     "https://openseespydoc.readthedocs.io/en/latest/src/Fatigue.html"),
    ("OpenSees  /  J2 plasticity and material parameters",
     "https://opensees.github.io/OpenSeesDocumentation/user/manual/material/ndMaterials/J2Plasticity.html"))
NOTES = [
    "Decision covers 55 intervals. See Action checks for 41 detailed runs and Later screens for 14 further reviews.",
    "Calculation audit covers all 1,334 project ratios. Matches checks arithmetic. Amber flags exceedances or evidence gaps.",
    "Wall envelopes correct the plate modulus. Whole wall D/C uses 345 MPa and excludes shear. See page 14.",
    "Signed transfer includes axial tension only. Check compression and anchorage separately. Blanks mean absent or pending.",
    "Current detailing tables describe the Paired schedule. The earlier group includes seven original and twelve six-leg windows.",
    "Opening review combines 41 windows. Net RC shear, Diagonal equilibrium and fixed-size studies cover 55.",
    "Wall shear uses a single resisting path. No added plate plus concrete capacity or redistribution is credited.",
    "Coupling rotation is the project criterion. The combined force sensitivity flags a separate transfer review.",
    "All sizes and bars are unchanged. Read Installed schedule to identify the exact reinforcement used by each run.",
    "The modal diagnostic uses the largest horizontal mass increment as a period proxy. Directional T1 remains unverified.",
    "See Cover response, Beam routing and Routing strength. All alternate paths are studies with no capacity credit.",
    "Blue numeric cells use worksheet formulas. The workbook is a fixed review. Rebuild from evidence after any change.",
    "See Native strains for measured peaks. Frame fibres lists each member. Three M1 beam covers exceed 0.006."
]


def _formulas(tab):
    tab = {"New pier checks":"Wall and plate", "New coupling checks":"Coupling actions"}.get(tab,tab)
    return {
        "Plate full shear":{"Area (mm²)":"{Plate (mm)}*{L (mm)}",
                            "Vn (kN)":"0.6*{Fy (MPa)}*{Area (mm²)}/1000","φVn (kN)":"0.9*{Vn (kN)}",
                            "Demand (kN)":"{Factor}*ABS({Total V (kN)})","Full shear D/C":"{Demand (kN)}/{φVn (kN)}",
                            "Raw D/C":"ABS({Total V (kN)})/{φVn (kN)}",
                            "Balance (kN)":"{Total V (kN)}-{Plate V (kN)}-{RC V (kN)}-{Link V (kN)}"},
        "Signed transfer":{"Replay kN":"ABS({V (kN)})+2*ABS({M (kNm)})/{Span m}+MAX({N (kN)},0)*TAN(RADIANS({Angle (°)}))",
                           "Replay ratio":"{Replay kN}/{Vn (kN)}","Excess kN":"MAX(0,{Replay kN}-{Vn (kN)})"},
        "Native strains":{"Ratio":"{Compression}/{Limit}"},
        "Cover response":{"Cover D/C":"{Cover strain}/{Cover limit}","Core D/C":"{Core strain}/{Core limit}",
                          "To cutoff (%)":"100*(1-1/{Cover D/C})"},
        "Net RC shear":{"Net (MPa)":"1000*{RC (kN)}/({L (mm)}*(600-{Plate (mm)}))",
                        "RC ratio":"{RC (kN)}/{RC limit (kN)}","Expected D/C":"{Net (MPa)}/{Expected (MPa)}",
                        "Peak vs mean D/C":"{Net (MPa)}/{Mean limit (MPa)}"},
        "Shear transfer":{"Added bound (mm)":"SQRT(3)*1000*{Shift (kN)}/({L (mm)}*379.5)",
                          "Bound 1.1Fy":"({Original need (mm)}+{Added bound (mm)})/{Plate (mm)}",
                          "Bound Fy":"1.1*{Bound 1.1Fy}","Bound 0.9Fy":"{Bound Fy}/0.9",
                          "Initial t ratio":"{Original need (mm)}/{Plate (mm)}","Step ratio":"{Added bound (mm)}/{Plate (mm)}",
                          "Shear coordinate cap":"MIN({Initial t ratio},SQRT(3)*0.54*{Peak shear cap}/1.1)",
                          "Tight t at 1.1Fy":"SQRT({Initial t ratio}^2+2*{Shear coordinate cap}*{Step ratio}+{Step ratio}^2)",
                          "Tight t at Fy":"1.1*{Tight t at 1.1Fy}","Tight t at 0.9Fy":"{Tight t at Fy}/0.9"},
        "Plate interaction":{"No shear D/C":"ABS({Plate M (kNm)})*4E6/({Plate (mm)}*{L (mm)}^2*379.5)+(1000*{Plate N (kN)}/({Plate (mm)}*{L (mm)}*379.5))^2",
                             "Translated M (kNm)":"{Plate M (kNm)}+{Origin rise (m)}*{Plate V (kN)}"},
        "Routing strength":{"Retained":"{Study (kNm)}/{Installed (kNm)}","Loss (%)":"100*(1-{Retained})"},
        "Diagonal equilibrium":{"Pair D/C":"MAX(ABS({Cage A (kN)}),ABS({Cage B (kN)}))/{Each FyA (kN)}",
                                "Reduced chord D/C":"{Hypothetical chord D/C}/0.87",
                                "Trigger MPa":"0.1*SQRT({Cube MPa})*{Span mm}/{Depth mm}",
                                "Gross trigger kN":"{Trigger MPa}*{Width mm}*{Depth mm}/1000",
                                "Lower ΔV kN":"MAX(ABS({V (kN)}-{Initial V (kN)}),{Peak |V| kN}-ABS({Initial V (kN)}))",
                                "Upper ΔV kN":"{Peak |V| kN}+ABS({Initial V (kN)})","Shear / 0.87Vn":"{Shear D/C}/0.87"},
        "Brace cycles":{"Range":"{Max strain}-{Min strain}","Compactness D/C":"{D/t}/{D/t limit}"},
        "Taylor 20870":{"Bound D/C":"(1.3*{Dashpot bound (mm)}+10)/{Stroke ± (mm)}",
                        "Force D/C":"{Force (kN)}*1.15*1.3^0.4/{Rating (kN)}"},
        "Window stability":{"At peak V index":"{Weight above (kN)}*{Drift at peak V}/{Peak V (kN)}",
                            "Separate peak index":"{Weight above (kN)}*{Max drift}/{Peak V (kN)}"},
        "Window verification":{"Hinge D/C":"{Rotation (mrad)}/{Onset (mrad)}"},
        "Brace excursion":{"Ratio":"{Range (mm)}/{Reference (mm)}"},
        "Connection studies":{"Ratio":"{Demand}/{Limit}"},
        "Boundary ties":{"Ratio":"{Required (mm²)}/{One leg (mm²)}"},
        "FVD verification":{"Force D/C":"{Force (kN)}*1.15*1.3^0.4/3000","Stroke D/C":"(1.3*{Travel (mm)}+10)/125",
                            "Inferred (m/s)":"({Force (kN)}/5200)^2.5"},
        "Action checks":{"Division":"{Demand}/{Limit}"},
        "Motion and model":{"Step D/C":"{Largest dt (s)}/{Available bound (s)}"},
        "Modal and damping":{"Step D/C":"{Largest dt (s)}/{Trial bound (s)}"},
        "Energy":{"Closure D/C":"{Peak relative error}/{Numerical tolerance}"},
        "Drift and acceleration":{"Peak drift D/C":"MAX({X drift (%)},{Y drift (%)})/2.5"},
        "Material states":{"Cover D/C":"{Cover strain}/0.006"},
        "Wall and plate":{"RC limit (kN)":"0.8*0.62*SQRT(45)*{L (mm)}*(600-{Installed (mm)})/1000",
                          "RC ratio":"{RC (kN)}/{RC limit (kN)}","RC excess (kN)":"MAX(0,{RC (kN)}-{RC limit (kN)})"},
        "Coupling actions":{"Demand (kN)":"ABS({V (kN)})+2*ABS({M (kN·m)})/2+ABS({N (kN)})*TAN(RADIANS({Angle (°)}))",
                            "Ratio":"{Demand (kN)}/{Vn (kN)}","0.87Vn (kN)":"0.87*{Vn (kN)}",
                            "Reduced D/C":"{Demand (kN)}/{0.87Vn (kN)}"},
        "Opening review":{"Ratio":"{Demand (kN)}/{Vn (kN)}","Reduced D/C":"{Demand (kN)}/{0.87Vn (kN)}"},
        "Brace demands":{"Extension D/C":"MAX(0,{Extension (mm)}-{Yield (mm)})/{Allowance T (mm)}",
                         "Shortening D/C":"MAX(0,{Shortening (mm)}-{Buckling (mm)})/{Allowance C (mm)}"},
        "FVD demands":{"Force D/C":"{Factored (kN)}/3000","Stroke D/C":"{Travel (mm)}/125",
                        "Factored (kN)":"{Force (kN)}*1.15*1.3^0.4","Travel (mm)":"1.3*{Terminal (mm)}+10",
                        "Inferred dashpot (m/s)":"({Force (kN)}/5200)^2.5"}
    }.get(tab,{})


def _excel(path,t):
    with xlsxwriter.Workbook(path,{"constant_memory":True,"strings_to_formulas":False,"strings_to_urls":False}) as wb:
        def fmt(**kwargs):
            return wb.add_format({"font_name":"Calibri","font_size":10,"valign":"vcenter","font_color":"#"+NAVY,**kwargs})
        title=fmt(bold=True,font_color="#FFFFFF",bg_color="#"+NAVY,font_size=15)
        heading=fmt(bold=True,font_color="#FFFFFF",bg_color="#"+TEAL,text_wrap=True)
        note=fmt(bg_color="#FFF2E2",font_color="#"+RUST,bold=True)
        hot=fmt(bg_color="#FFDFBD",font_color="#893500",bold=True)
        stripe=[fmt(bg_color=c) for c in ("#FFFFFF","#"+MIST)]
        num={(i,j):fmt(bg_color=c,font_color="#1556AC" if j else "#"+NAVY,num_format="#,##0.00000000")
             for i,c in enumerate(("#FFFFFF","#"+MIST)) for j in (0,1)}
        first=wb.add_worksheet("Read first")
        first.hide_gridlines(2)
        first.set_column(0,7,18)
        first.set_row(0,34)
        first.merge_range("A1:H1","46    /    NLTHA acceptance    •    M0 to M6     /     02 Jan 2027",title)
        first.merge_range("A2:H2","DESIGN OPEN      •      55 concrete reviews      /      990 project checks plus 344 additional comparisons",note)
        first.set_row(1,26)
        for i,line in enumerate(NOTES,3):
            first.set_row(i,21)
            first.merge_range(i,0,i,7,line,stripe[i%2])
        first.merge_range("A17:H17","Open a table    /    Source links follow the table list",heading)
        for i,(tab,values) in enumerate(t.items(),17):
            first.set_row(i,18)
            first.write_url(i,0,"internal:'"+tab+"'!A1",string=tab)
            first.write(i,2,len(values))
        for i,(name,url) in enumerate(SOURCES+MORE,17+len(t)+1):
            first.write_url(i,0,url,string=name)
        first.freeze_panes(2,0)
        for tab,values in t.items():
            sheet=wb.add_worksheet(tab)
            sheet.hide_gridlines(2)
            sheet.set_tab_color("#"+(RUST if tab in ("Decision","Independent review","Wall and plate","Opening review") else TEAL))
            from components.nonlinear_time_history.bar_pack import display_name
            cols=list(values[0])
            formulas=_formulas(tab)
            sheet.set_row(0,30)
            sheet.merge_range(0,0,0,5,"46    /    "+tab+"    •    "+format(len(values),",")+" rows",title)
            sheet.set_row(1,21)
            message = "Saved short windows only. See Read first for definitions and scope."
            if tab == "Member assessment":
                message = "D/C = project comparison. Ratio = reference. Blank limits require review."
            if tab == "Later screens":
                message = "14 further windows. See Calculation audit for replay status and independent evidence."
            message = {"Frame fibres":"Independent peak strain ratios. Same-end bounds for column rotation.",
                       "Native strains":"Positive compression. Compare each region to its assigned reference.",
                       "Joint layer fit":"Single-layer conflicts in the detailing schedule. Check actual routing.",
                       "Connection studies":"Assumed details only. All connection approvals remain open.",
                       "Brace excursion":"Extrapolated range screen only. Cyclic fracture remains open.",
                       "New pier checks":"Additional Hector Mine windows. RC and plate peaks can differ in time.",
                       "New coupling checks":"Additional Hector Mine windows. Concurrent action sensitivity."}.get(tab,message)
            sheet.merge_range(1,0,1,5,"DESIGN OPEN     •     "+review55.NOTES.get(tab,message),note)
            sheet.write_url(2,0,"internal:'Read first'!A1",string="Contents")
            sheet.set_row(3,37)
            for j,key in enumerate(cols):
                sheet.set_column(j,j,min(105,max(14,len(key)+4,max(len(str(a[key]))+3 for a in values if isinstance(a[key],str))
                                                     if any(isinstance(a[key],str) for a in values) else 19)))
                sheet.write(3,j,"Paired ID" if key=="Latest ID" else key,heading)
                if key == "Status" and tab in ("Member assessment","Calculation audit"):
                    for flag in ("Open", "Missing", "Inspect", "Proxy only", "Verify mapping", "Demand only", "Review", "Summary only", "Rounding"):
                        sheet.conditional_format(4,j,len(values)+3,j,{"type":"text","criteria":"containing","value":flag,"format":hot})
                if key.endswith("D/C") or key.startswith(("Tight t at", "Origin index at", "Shear / 0.87")) or key in ("Ratio","RC ratio","Plate ratio","RC before diversion","Bound 1.1Fy","Bound Fy","Bound 0.9Fy","Unbraced ratio"):
                    sheet.conditional_format(4,j,len(values)+3,j,{"type":"cell","criteria":">","value":1,"format":hot})
            sheet.freeze_panes(4,3)
            sheet.autofilter(3,0,len(values)+3,len(cols)-1)
            sheet.set_landscape()
            sheet.repeat_rows(0,3)
            sheet.fit_to_pages(max(1,len(cols)//7),0)
            letters={k:xl_col_to_name(j) for j,k in enumerate(cols)}
            for i,a in enumerate(values,4):
                refs={k:letter+str(i+1) for k,letter in letters.items()}
                for j,k in enumerate(cols):
                    x=a[k]
                    if k=="Bars" and isinstance(x,str):
                        x=display_name(x)
                    if k in formulas and x is not None:
                        expr=re.sub(r"{([^{}]+)}", lambda match: refs[match[1]], formulas[k])
                        sheet.write_formula(i,j,"="+expr,num[i%2,1],x)
                    else:
                        sheet.write(i,j,x,num[i%2,0] if isinstance(x,float) else stripe[i%2])
        chart=wb.add_chart({"type":"line"})
        for k,c in (("Project D/C","#0C685F"),("Full shear D/C","#133449"),("Net RC D/C","#AE531D"),("Plate N–M–V D/C","#38569A"),("Transfer D/C","#714586")):
            j=list(t["Building review"][0]).index(k)
            chart.add_series({"name":k,"values":["Building review",4,j,len(t["Building review"])+3,j],
                              "values_data":[r[k] for r in t["Building review"]],"line":{"color":c,"width":1.7}})
        chart.set_title({"name":"55 short intervals in Building review order"})
        chart.set_y_axis({"min":0,"name":"Ratio"})
        chart.set_x_axis({"name":"Interval index"})
        chart.set_legend({"position":"bottom"})
        first.insert_chart("D18",chart,{"x_scale":1.28,"y_scale":1.0})
        first.fit_to_pages(1,1)

def _word(path,t):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    d=Document()
    section=d.sections[0]
    section.page_width=Inches(8.27)
    section.page_height=Inches(11.69)
    section.left_margin=section.right_margin=Inches(.79)
    section.top_margin=Inches(.83)
    section.bottom_margin=Inches(.77)
    normal=d.styles["Normal"]
    normal.font.name="Calibri"
    normal.font.size=Pt(11)
    normal.font.color.rgb=RGBColor.from_string(NAVY)
    normal.paragraph_format.space_after=Pt(7)
    normal.paragraph_format.line_spacing=1.1
    def tag(p,text,color=TEAL,size=10):
        r=p.add_run(text)
        r.bold=True
        r.font.size=Pt(size)
        r.font.color.rgb=RGBColor.from_string(color)
    tag(section.header.paragraphs[0],"OPENSEES STUDIO      /      46     •     M0–M6                                      TRIAL 3     /     02 JAN 2027")
    fp=section.footer.paragraphs[0]
    tag(fp,"SAVED ULS WINDOWS      /      DESIGN OPEN                                                PAGE   ",RUST,9)
    field=OxmlElement("w:fldSimple")
    field.set(qn("w:instr"),"PAGE")
    fp._p.append(field)
    def title(n,s):
        if n>1:
            d.add_page_break()
        tag(d.add_paragraph(),f"{n:02d}    /    NONLINEAR RESPONSE HISTORY",TEAL,10)
        tag(d.add_paragraph(),s,NAVY,23)
    def sub(s):
        p=d.add_paragraph()
        p.paragraph_format.space_before=Pt(6)
        tag(p,s,TEAL,14)
    def para(txt):
        d.add_paragraph(txt)
    def table(widths,body):
        tb=d.add_table(rows=0,cols=len(widths))
        tb.autofit=False
        for column,width in zip(tb.columns,widths):
            column.width=Inches(width)
        for i,row in enumerate(body):
            cells=tb.add_row().cells
            for c,s,w in zip(cells,row,widths):
                c.width=Inches(w)
                fill=OxmlElement("w:shd")
                fill.set(qn("w:fill"),TEAL if i==0 else MIST if i%2 else "F2F6F8")
                c._tc.get_or_add_tcPr().append(fill)
                p=c.paragraphs[0]
                p.paragraph_format.space_before=Pt(4)
                p.paragraph_format.space_after=Pt(4)
                r=p.add_run(str(s))
                r.font.size=Pt(10)
                r.bold=i==0
                if not i:
                    r.font.color.rgb=RGBColor.from_string("FFFFFF")
    title(1,"Current sizes and bars retained")
    tag(d.add_paragraph(),"All 1,334 project ratios are within 1.00. Three M1 covers cross their reference. Wall, plate and diagonal transfer remain open. See pages 13–14 for damped layouts and wall strength.",RUST,12)
    para("These checks cover 48 queue runs and seven original intervals. Both horizontal components act together. The schedules cover different motions. Their maxima cannot establish the effect of changing the reinforcement.")
    table([1.64,.72,1.0,1.08,1.16,1.04],[
        ["S13 schedule","Runs","Project","Pier shear","Plate strain","Hinge turn"],
        ["Original four legs","7","0.87665","0.75857","0.40705","0.22147"],
        ["Later six legs","12","0.85349","0.85349","0.38565","0.31058"],
        ["Line bars","36","0.82374","0.81528","0.39573","0.40648"]])
    sub("What the checks establish")
    para("The project compares each force or deformation to its own limit. The table summarizes the 41 detailed intervals. Verify the resistance, load combinations and force path for brittle actions. For ductile actions confirm the applicable strain, rotation or shortening limit and the cyclic model.")
    groups = {}
    for row in t["Action checks"]:
        key = row["Family"]
        if key not in groups or row["D/C"] > groups[key]["D/C"]:
            groups[key]=row
    table([1.32,.87,2.14,2.27],[["Family","Peak D/C","Governing interval","Action"]]+[
        [k,f'{r["D/C"]:.5f}',r["Layout"]+" "+r["Interval"].replace(" part 1",""),r["Action"]]
        for k,r in sorted(groups.items(),key=lambda v:-v[1]["D/C"])])
    sub("How to read the evidence")
    para("Form 47 separates reproducible ratios from summaries without both operands. Review the governing action and limit for each flag. Different comparisons can involve different members, limits and times.")
    para("The saved model dimensions are unchanged. Paired results are estimates on page 15. The 55 short windows cannot establish full-record acceptance.")
    title(2,"Reinforcement in the current schedule")
    para("The model tables for M0–M6 share the same frame, wall and coupling reinforcement. The workbook lists all 2,228 frame zones, 225 wall piers and 100 openings by identifier. It also lists the layouts in which each brace and damper is present.")
    sub("Beams and columns")
    para("Beams are 650 × 1,050 mm, with 650 × 950 mm members on storeys 14–24 and 950 × 1,150 mm members on storeys 12, 13 and 25. Top, bottom and side bars vary by zone. The model cover is 25 mm. Check actual cover against the staggered crossing bars.")
    para("At storey 13 the 28 receiver beam middle zones use 12 sets of 6 × 6 legs Ø16 at 100 mm and 16 sets of 8 × 6 legs Ø12 at 75 mm. Their vertical steel areas per metre agree. The original seven windows had four vertical Ø16 legs at 84 zones where the next schedule had six. See Original beam zones.")
    table([1.08,1.9,1.45,2.18],[["Columns","Edge bars","Hoop legs","Hoop and spacing"],
        ["276","20Ø36","6 × 6","Ø12 at 75 mm"],["112","28Ø36","8 × 8","Ø12 at 75 mm"],
        ["48","48Ø36","8 × 8","Ø12 at 75 mm"],["14","44Ø40 + 12Ø36","8 × 8","Ø10 at 60 mm"]])
    para("All columns are 1,300 mm square with 40 mm cover. Inspect the 14 tight cages, restraint and bar access at the joints.")
    sub("Two curtains in a 600 mm wall")
    table([1.03,1.5,1.63,1.18,1.27],[["Storeys","Vertical","Horizontal","Plate","Net RC"],
        ["1–5","Ø25 at 150","Ø20 at 100","55 mm","545 mm"],
        ["6–25","Ø20 at 150","Ø20 at 125","36 mm","564 mm"]])
    para("Spacing is in mm. The continuous steel plate has Fy = 345 MPa. The 400 mm wall end uses 6Ø36 below and 6Ø25 above, scaled by end-zone length. Check Ø12 hoops at 100 mm on both sides and how the ties are developed through or around the plate.")
    para("For a lower 400 mm jamb, 6Ø36 plus 14Ø25 replacement bars after rounding to pairs give 12,979.49 mm² / (400 × 545) = 5.954%. This arithmetic is within the 6% comparison. Verify actual cut bars, zone and spacing under Annex A §5.3.")
    title(3,"Wall and coupling forces in 41 windows")
    para("The project checks the pier against its plate alone. The largest ratio is 0.85349. The residual RC and jamb-link check peaks at 0.75871. These resistances are never added. For the plate, the project vertical strain comparison peaks at 0.40705.")
    fig,ax=plt.subplots(figsize=(7.4,2.3),layout="constrained")
    for key,color,name in (("Pier shear D/C","#A1491B","Pier shear"),("Plate strain D/C","#146E6A","Plate strain"),
                           ("Hinge rotation D/C","#365299","Hinge rotation")):
        ax.plot(range(7),[max(r[key] for r in t["Decision"] if r["Layout"]=="M"+str(i)) for i in range(7)],
                label=name,color=color,lw=1.8,marker="o",ms=4)
    ax.axhline(1,color="#55606A",ls="--",lw=.9)
    ax.spines[["top","right"]].set_visible(False)
    ax.set_xticks(range(7),[f"M{i}" for i in range(7)])
    ax.set(ylabel="Project D/C",ylim=(0,1.28))
    ax.legend(loc="upper right",ncol=3,fontsize=8,frameon=False)
    image=BytesIO()
    fig.savefig(image,format="png",dpi=185)
    plt.close(fig)
    image.seek(0)
    d.add_picture(image,width=Inches(6.55))
    para("Peaks span different motions and detailing. Of 9,225 pier windows, 1,001 exceed the net RC reference 0.8 L (600 − t) × 0.62√45 / 1,000 kN, with L and t in mm. M3 Gorkha XY reaches 1.70484. The N–M–V reference exceeds unity in 23 and reaches 1.21644 in M5 Northridge XY. Check local yielding, restraint, studs, welds, splices and anchorage.")
    sub("Coupling beams remain 600 × 1,500 mm")
    table([1.21,1.26,1.29,1.33,1.54],[["Storeys","1–10","11–17","18–24","25"],
          ["Each group","14Ø32","10Ø32","6Ø36","12Ø32"],["Hoops, mm","Ø16 at 50","Ø16 at 50","Ø10 at 32","Ø16 at 50"]])
    para("The clear span is 2 m. The schedule has 4Ø20 top and bottom, 9Ø12 each side and four-leg Ø12 stirrups at 150 mm. The hinge comparison is 14.22664 / 35 mrad = 0.40648. These additional bars receive no diagonal strength credit.")
    para("The transfer sensitivity D = |V| + 2|Mmid|/L + |N| tan θ uses concurrent samples. Beam 469 in M3 Chi-Chi YX reaches 6,801.92 kN at 3.04 s. D/Vn = 1.31178 with Vn = 2 As fy sin θ. The sensitivity is separate from NBC Annex A §5.5 and from the hinge rotation check.")
    para("All installed projections fit 1,920 mm. For 28 upper Ø36 groups the outer projection is 1,918.77 mm but length along the bar is 2,138.4 mm. Confirm the anchorage path, wall congestion and cyclic restraint. The Fe550 development estimate extrapolates Table 4.3 beyond Fe500.")
    title(4,"Material and device evidence")
    para("Gravity, ESM and MRSM use 20.1 MPa design concrete stress and 478.5 MPa steel stress. The assigned frame cover is Concrete01 at 36 MPa, based on 0.8 × M45. Confined frame cores use Concrete04. Wall webs retain the plain material basis. The wall boundary values below come from the designed end panels. Fe550 is the reinforcing steel grade.")
    table([1.6,1.31,1.42,2.28],[
        ["Assigned region","Rows","Peak MPa","Check"],
        ["Beam cores","8,547","38.91–63.41","Cutoff after peak"],
        ["Column cores","164","56.41–62.64","Cutoff after peak"],
        ["Wall ends","246","51.37–62.13","Cutoff after peak"],
        ["Wall webs","82","36 basis","No confined credit"]])
    para("Repeated section tags across windows are counted separately. Parameter order does not validate cyclic calibration. Review bar buckling, fatigue, ties, strain localization, biaxial column interaction and hinge-rotation capacities.")
    sub("Beam cover crossings in the sampled histories")
    table([1.2,1.87,1.15,1.25,1.13],[
        ["Layout","Event","Bars","Member","ε / 0.006"],
        ["M1","Northridge XY","Line bars","321","1.06897"],
        ["M1","Northridge YX","Earlier","641","1.00210"],
        ["M1","Gorkha XY","Earlier","287","1.03962"]])
    para("The 0.79145 axial ratio uses 0.80 P0 with 36 MPa plain concrete and Fe550. Confined column interaction reaches 0.73491. The 0.18216 index uses bar strain. Page 7 gives direct fibre extrema from a separate recorder.")
    sub("Brace and damper force paths")
    para("The 1,668 brace rows reach 8,570.63 kN tension and 8,321.05 kN compression. The maximum shortening ratio after buckling is 0.38968. Design the connection and adjacent receiver for the applicable capacity demand, including unbalanced forces, rotation and fracture.")
    para("The 420 initial device rows reach 0.87665 for force and 0.36853 for stroke against assumed 3,000 kN and ±125 mm ratings. The project applies 1.15 × 1.3^0.4 to force and 1.3 times travel plus 10 mm. Peak terminal speed is 0.10825 m/s. Individual window dashpot work reaches 217.87 kJ.")
    para("The series spring permits terminal and dashpot speeds to differ. Dashpot speed is inferred from force using C = 5,200 and α = 0.4. Require test evidence for force, stroke, speed, heating, cycles, energy and support restraint.")
    title(5,"What remains before acceptance")
    para("The simultaneous pairs and saved identities match for the 41 windows. The largest accepted increment is 0.0025 s. Check both components against the lower common scaling factor, hazard target, period range and swap requirements in NBC §9.3.")
    table([1.46,2.02,3.14],[
        ["Review","Recorded evidence","Pending decision"],
        ["Dynamics","90% modal mass in both axes. Peak step ratio 0.50.","Verify directional first periods. Largest mass increment is a diagnostic proxy."],
        ["Damping","2.5% target with structural regions.","Confirm higher-mode damping, exclusions and compatibility with explicit dampers."],
        ["Solver","4,919 rejected attempts before recovery. Peak energy error 0.01649%.","Audit convergence, degradation, pinching and P–Δ. The 5% energy tolerance is numerical."],
        ["Drift","X 0.850%, Y 1.128% at edges. Maximum twist 1.980 mrad.","Verify 2.5% ULS and 0.6% SLS applicability. Short-window end drift cannot give a settled residual."],
        ["Acceleration","X 0.791 g, Y 0.883 g.","Set nonstructural and equipment acceptance criteria and verify floor spectra."],
        ["Restraint","32 active supports. Beam axial ratio 0.00001.","Confirm diaphragm and collector load paths, gravity loads, stability, joints and foundation restraint."]])
    sub("Separate independent motions from intervals")
    para("Complete the required records and axis swaps on consistent inputs before computing the suite statistic. Confirm the exactly-seven case with the authority. Check minimum forces, system classification and frame share. Do not combine maxima as if they were simultaneous.")
    para("Use Building review and Form 47 for the 55-window comparison. Pages 3–5 retain the 41-window detailed edition. Recheck new publications and reanalyse any adopted design change.")
    sub("Technical sources")
    for label,url in SOURCES:
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        p=d.add_paragraph()
        link=OxmlElement("w:hyperlink")
        link.set(qn("r:id"),p.part.relate_to(url,RT.HYPERLINK,is_external=True))
        r=p.add_run(label)
        r.underline=True
        r.font.color.rgb=RGBColor.from_string(TEAL)
        r.font.size=Pt(10)
        link.append(r._r)
        p._p.append(link)
    title(6,"Member assessment")
    para("Project peaks cover all 55 windows. Detailed plastic rotations below come from the first 41.")
    table([1.06,2.09,1.49,1.97],[["Group","Checks","Peak project D/C","Still open"]]+[
        [r["Member"],r["Considerations"],f'{r["Peak project D/C"]:.5f}  ·  {r["Action"]}',r["Follow-up"]]
        for r in t["Assessment overview"]])

    para("Corner bars provide the frame proxies. The web governs the wall index. See page 7 for recorded strains.")
    def rotation(member):
        return max(r["Value"] for r in t["Member assessment"]
                   if r["Member"] == member and r["Consideration"] == "Plastic rotation")
    para(f"Rotations reach {rotation('Beam'):.4f} mrad in beams and {rotation('Column'):.5f} mrad for the mixed-end column envelope. See page 17.")
    if t.get("Later screens"):
        from collections import defaultdict
        latest = t["Later screens"]
        by_run = defaultdict(list)
        for row in latest:
            by_run[row["Run"]].append(row)
        sub(f"Hector Mine   /   {len(latest)} additional comparisons in Later screens")
        header = ["Layout","Axes / part","Checks","D/C"]
        peaks = [[r["Layout"],r["Interval"].replace("Hector Mine ","").replace(" part "," / "),len(rows),f'{r["D/C"]:.5f}']
                 for rows in by_run.values() for r in [max(rows,key=lambda x:x["D/C"])]]
        peaks.sort()
        half = len(peaks)//2
        table([.75,.99,.74,.82]*2,[header*2]+[a+b for a,b in zip(peaks[:half],peaks[half:],strict=True)])
    title(7,"Concrete strain at the recorders")
    para("The 55 closed ULS windows include 128,798 accepted states. Native envelopes retain the extrema at each recorded fibre or panel. A peak gives no time of occurrence or concurrent force. Short windows leave full-record demand open.")
    sub("Peak compression by material")
    lines = [["Region","Locations","Strain","Limit","Ratio","Layout and storey"]]
    for region in ("Beam core","Beam cover","Column core","Column cover","Boundary","Web"):
        group = [r for r in t["Native strains"] if r["Region"]==region]
        x = max(group,key=lambda r:r["Ratio"])
        lines.append([region,f'{sum(r["Readings"] for r in group):,}',f'{x["Compression"]:.7f}',f'{x["Limit"]:.7f}',
                      f'{x["Ratio"]:.5f}',f'{x["Layout"]}   S{x["Storey"]}'])
    table([1.19,.97,1.01,1.01,.89,1.54],lines)
    para("Compression is positive and strain is dimensionless. Each row uses the limit at its highest ratio. Frame results use material-tagged concrete at the four recorded corners of both element ends. Peak core and cover demands can occur separately.")
    sub("Wall mapping verified across 880,000 panel locations")
    para("All five local panel tags per shell agreed with the edge-based assignment in these windows. The unconfined web governed the combined index in all 55. Its 0.006 comparison is a project reference. Only the confined boundary uses the assigned end cutoff. Mixed shells still require panel-by-panel mapping.")
    sub("Three M1 beams exceed the unconfined cover reference")
    bad = [r for r in t["Frame fibres"] if r["Cover D/C"]>=1]
    table([2.18,.9,.9,1.28,1.35],[["Window","Beam","Storey","Cover D/C","Core D/C"]]+[
        [r["Interval"],r["ID"],r["Storey"],f'{r["Cover D/C"]:.5f}',f'{r["Core D/C"]:.5f}'] for r in bad])
    para("Use these direct values for the recorder comparison. The sampled histories on page 4 use different strain estimates. Inspect cover loss, bar support and cyclic capacity at these locations. The column rotation peak lies between 2.07987 and 2.71578 mrad using same-end bounds. Simultaneous axis histories would refine it.")
    title(8,"Transfer and qualification")
    sub("Hector Mine XY   /   part 1 with Line bars")
    table([1.75,1.49,1.58,1.79],[["Window","Net RC shear","Plate N–M–V","Diagonal transfer"]]+[
        [layout+" "+axes+" part "+str(part),*[f'{r[key]:.5f}' for key in ("Net RC D/C","Plate N–M–V D/C","Transfer D/C")]]
        for layout,axes,part in ((f"M{i}","XY",1) for i in range(7))
        for r in t["Building review"] if r["Layout"]==layout and r["Interval"]==f"Hector Mine {axes} part {part}"])
    para("Across 55 windows, 1,106 of 12,375 net RC comparisons, 24 plate interactions and 3,491 of 5,500 diagonal transfer references exceed unity. All 5,500 hinge rotations stayed below modelled degradation onset. Verify anchorage, cyclic damage and joint transfer.")
    sub("Restraint and connections")
    para("At 58 of 2,500 face and end checks on 28 beams, the indicated bars exceed the single-layer spaces. Confirm routing, development and cross-ties. Wall end tie area reaches 0.806 of one leg. Confirm continuity at the steel plate, intermediate buckling restraint, studs, splices, welds and anchorage.")
    table([2.41,1.4,1.4,1.4],[["Receiver study","Full push","30% push","Zero push"]]+[
        [f"{pitch} mm pitch",*[f'{r["Ratio"]:.5f}' for r in t["Connection studies"]
          if r["Group"]=="Receiver study" and r["Check"].startswith(str(pitch))]] for pitch in (125,120)])
    para("This sensitivity assumes a 4,000 × 800 mm embed plate, 575 mm lever arm and studs on both faces. Neither pitch is adopted. Check concrete breakout, pryout, group action, welds, cyclic loading and fit. See page 12 for brace fatigue.")
    sub("Device and building limits")
    para("The 600 FVD observations reach 2,059.07 kN, 27.74 mm terminal travel, 0.1083 m/s terminal speed and 217.87 kJ estimated work. Obtain supplier tests and support details. End kinetic energy ranges from 0.858 to 12.808 MJ. Verify settled residual drift, torsion, P–Δ, gravity support and dynamic stability over complete records.")
    title(9,"Beam 321 and joint routing")
    sub("Two concrete regions at the same member")
    para("M1 Northridge XY, storey 13, beam 321. The start-end bottom cover fibre exceeded the 0.006 compression cutoff. Its confined core stayed below the core cutoff. These are independent peaks. Each comparison uses the limit assigned to that material.")
    table([.68,1.08,1.14,1.15,1.19,1.37],[["Beam","Schedule","Cover","Cover D/C","Core MPa","Core D/C"]]+[
        [r["Beam"],r["Bars"],f'{r["Cover strain"]:.7f}',f'{r["Cover D/C"]:.5f}',f'{r["Core (MPa)"]:.3f}',
         f'{r["Core D/C"]:.5f}'] for r in t["Cover response"]])
    para("For 321 the direct core peak is 0.00501634 against 0.01142310. The M45 cube basis gives a 36 MPa unconfined cylinder in this model. Concrete outside the hoops receives no confinement enhancement. The cover law has zero residual stress at the cutoff. Inspect cover loss and bar support after cycling.")
    para("The sampled reconstruction has 17 retained steps above the reference, first at 5.20 s and highest at 5.30 s. Direct cover strain would have to decrease by 6.38% to meet the reference. The study below does not establish that decrease.")
    sub("A route for all 58 one-layer conflicts")
    para("Keeping column bars fixed, a second layer clears the projected conflicts in 28 beams. The check covers 108 end faces on 18 continuous lines. Minimum projected gaps are 6.2 mm at columns and 5.0 mm at new crossings. These are geometric clearances. Check construction tolerance, aggregate passage, closed hoops, side bars, anchorage and joint shear in three dimensions.")
    table([1.77,2.49,2.35],[["321 • 8Ø32 per face","First layer","Second layer"],
        ["Bar centres, mm","−286, −160, 0, 160, 286","−160, 0, 160"],
        ["Clear vertical gap","42 mm between layers","Ø12 hoops at 75 mm"],
        ["Effective depth","Original 1,061 mm","Study 1,033.25 mm"]])
    para("The 180 zero-axial bending comparisons retain 95.74–99.81% of the original resistance. Beam 321 retains at least 96.09%. Five-bar arrangements shift 10 mm off centre. Review biaxial bending, restraint, confinement and demands before adopting any route.")
    title(10,"Net concrete shear and plate forces")
    para("The earlier schedules and Line bars cover different motions. Keep their maxima separate. The ratios below use the same signed cut histories at the original dimensions.")
    table([3.07,1.16,1.15,1.23],[["Reference","Earlier","Line bars","Over 1"],
        ["Net RC design stress","1.70484","1.60899","1,106"],
        ["Expected single-pier stress","0.75905","0.71637","0"],
        ["Peak divided by mean limit","1.46187","1.37968","278"],
        ["Plate N–M–V","1.12801","1.21644","24"]])
    sub("What changes the wall ratio")
    para("M3 Gorkha XY, storey 6, X6_Z20-22.5_X10-14 at 5.265 s. The RC share of 12,797 kN acts on 4,000 × 564 mm. Its 5.67245 MPa exceeds the 3.327 MPa design comparison. The project’s ACI 318-25 Appendix A implementation caps expected stress at 7.47312 MPa. The 3.88027 MPa reduced mean comparison requires a qualifying record suite. Confined boundary strength cannot replace the web basis.")
    para("None of the 1,106 net RC flags coincides with a plate flag in the same pier and window. Holding N and M fixed and moving only the excess shear to the same centroid gives an upper bound of 0.94506 at 1.1Fy. At Fy, three bounds exceed one. The maximum shift is 6,068 kN. Verify compatibility, cyclic interface shear and spare connector strength before assigning any redistribution.")
    sub("Plate interaction persists without shear")
    para("M5 Northridge XY at 4.760 s, X12_Z0-2.5_X16-18. N = −35,672 kN, M = −9,772 kNm and V = 3,272 kN. All 24 flagged cuts remain over one at zero shear. The governing ratio falls only to 1.19835. Proportional N and M relief at this cut would require about 3,000 kN at one boundary with a 1.2 m lever arm. Existing jamb bars already carry load.")
    para("A rectangular stress block would require 425.07 MPa even at zero shear. The ideal plane-stress J2 longitudinal bound is 398.37 MPa. The same pier’s peak membrane stress is 386.38 MPa. Reconcile nodal moments and edge forces with simultaneous membrane tractions. Separate component peaks cannot establish yielding or failure.")
    title(11,"Coupling transfer and restraint")
    sub("What the hinge comparison leaves open")
    para("All 5,500 hinge comparisons remain below degradation onset. Rotation peaks at 0.40648 of its reference. The separate transfer study uses concurrent saved samples. Ratios above unity identify a load-path question even if rotation is small.")
    table([3.10,1.12,1.12,1.27],[["Force sensitivity","Earlier","Line bars","Over 1"],
        ["N, V and middle moment","1.31178","1.24520","3,491"],
        ["Two diagonals with N and V","1.27800","1.23569","3,481"],
        ["N and V less initial values","1.25512","1.23824","3,354"],
        ["Ideal angle, no cover or cage size","1.02939","1.03675","13"],
        ["Fully developed chords at Fy","1.34999","0.96499","32"],
        ["Fully developed chords at 0.87Fy","1.55172","1.10919","52"]])
    para("With two symmetric diagonals, each group carries N/(2 cos α) ± V/(2 sin α). M6 Northridge XY beam 587 exceeds capacity even with an idealized variable angle. At fixed angles, adding matching bar pairs fails the assumed fit at 90 of 100 openings. For beam 469 the 20Ø32 study cage would be 640 mm deep with negative face cover. Keep the existing 600 × 1,500 mm section and 1,920 mm projection limit under review.")
    para("If the existing 4Ø20 top and bottom plus 9Ø12 at each side were fully developed, they could carry up to 2,502 kN in pure axial action. Four Line bars cases still exceed the reduced N–M comparison. The 150 mm tails receive no credit. Check force transfer into both jambs, splitting, confinement and development under reversal against NBC Annex A §5.5. The diagonal groups still have to transfer shear.")
    sub("Plate restraint at fixed thickness")
    para("Under the ideal long-strip shear study, simple support lines would need spacing no greater than 2,458 mm at 36 mm thickness and 3,756 mm at 55 mm. A 6 m pier would require at least two and one intermediate lines respectively. Check actual restraint after cracking, local buckling, studs, welds and anchorage. Individual stud checks cannot establish continuous support.")
    title(12,"Brace cycles, Taylor devices and drift")
    sub("Round tube and its connections")
    para("The 406.4 × 20 mm tube has D/t = 20.32 versus 24.58 for the assumed A1085 properties and AISC 341-22 highly ductile benchmark. The 2,296 brace observations include a 4.7104% reconstructed surface strain range at one sampled section of M1 brace 1236, Northridge XY. A short segment history cannot qualify cyclic fracture. Obtain full histories and test calibration for KL/r = 35.39, local buckling and end restraint.")
    para("The connection study uses 11,517 kN pull and 10,470 kN push. Under the conditional §F2 benchmark, demonstrate rotation capacity or the applicable flexural resistance of 1,418 kNm. A model pin supplies no evidence of that capacity. Verify receiver concrete, anchors and welds at both ends.")
    sub("Taylor 20870 is a catalogue match")
    para("The metric sheet lists 3,000 kN and ±125 mm. Keep these values pending written confirmation despite the different US listing. Across 600 observations, reconstructed dashpot travel peaks at 26.13 mm. The maximum mismatch against integrated velocity is 0.00067 mm or less. The factored travel bound reaches 0.41770 of stroke.")
    para("Confirm the actual extender length and series stiffness. The assumed 362,478 kN/m derives from an earlier configuration. Request force–velocity data for C = 5,200 and α = 0.4, stroke, cumulative heat, tolerances, pin and clevis details and qualification and production reports.")
    sub("Building response across 2,750 storey directions")
    para("Peak edge drift is 1.128%. Differential twist reaches 0.1944 mrad. Using Form 47 seismic weight above each storey, W times concurrent drift divided by peak shear reaches 0.03563. This is a sensitivity only. Check gravity loads, column stability, P–Δ, torsion and settled residual drift on full records.")
    for label,url in MORE:
        p=d.add_paragraph()
        p.paragraph_format.space_after=Pt(1)
        link=OxmlElement("w:hyperlink")
        link.set(qn("r:id"),p.part.relate_to(url,RT.HYPERLINK,is_external=True))
        r=p.add_run(label)
        r.underline=True
        r.font.color.rgb=RGBColor.from_string(TEAL)
        r.font.size=Pt(9)
        link.append(r._r)
        p._p.append(link)
    title(13,"Damped outriggers and force transfer")
    tag(d.add_paragraph(),"Design open   /   The fifteen M2, M4 and M6 intervals with Line bars all meet the project screen. Full records remain outstanding.",RUST,11)
    sub("Line bars   /   separate maxima by layout")
    table([1.0,.82,1.09,1.09,1.18,1.43],[["Layout","Runs","Project","Net RC","Plate","Coupling"]]+[
        [r["Layout"],str(r["Windows"]),*[f'{r[k]:.5f}' for k in ("Project D/C","Net RC D/C","Plate N–M–V D/C","Transfer D/C")]]
        for r in t["Transfer by schedule"] if r["Layout"] in ("M2","M4","M6") and r["Schedule"].startswith("Line bars")])
    para("Northridge XY governs all three references. Inspect M2 pier X6_Z24-26.5_X16-18, M6 base plate X12_Z0-2.5_X16-18 and M6 opening X6_Z42.5_gap14-16. Twelve of fifteen cross the net RC reference, four cross the plate reference and twelve cross the coupling reference.")
    sub("What can change at the existing sizes")
    para("Capping the original shear coordinate by the recorded peak tightens the plate thickness bound after hypothetical shear diversion to 0.93980 at 1.1Fy. At Fy the bound reaches 1.03377. Both cases above one already exceed the nominal thickness. No transfer is credited.")
    para("Shifting only the origin of the lower nodal resultants up 1.25 m changes the peak plate index from 1.21644 to 1.01865. This diagnostic preserves the base demand. Recover synchronized plate tractions, nodal couples and anchor reactions at the same physical cut.")
    sub("Diagonal action   /   NBC 105:2025 Annex A §5.5.2")
    para("Use 0.1√fck × span/depth as the stress trigger. Multiplying by gross area gives 804.98 kN for this geometry. With the initial sample as baseline, 5,361 of 5,500 shear ranges clearly cross this proxy, 37 are uncertain and 102 lie below it. Establish earthquake actions, effective area and factored shear separately. Where triggered, diagonals alone must carry earthquake shear, bending and axial compression. Verify 1.5 Ld into each wall.")
    sub("Keep the global model simple")
    para("Check connections separately for force, rotation, slip, cyclic degradation and anchorage. Include a calibrated link if flexibility affects response. A 5% stiffness-loss sensitivity requires additional series support stiffness of at least 19 times the assigned spring stiffness. Exclude flexibility already modelled. Verify full-record drift, residuals, stability and device tests before acceptance.")
    title(14,"Wall strength and diagonal forces")
    tag(d.add_paragraph(),"Five wall checks cross unity with the model plate yield stress. All five are from Northridge. The M6 result applies to a damped layout.",RUST,11)
    sub("Whole wall   /   simultaneous N and M")
    para("The earlier section calculation used 200,000,000 kN/m² as MPa. That made the plate 1,000 times too stiff before yield. Using 200,000 MPa changes the peak at 1.1 Fy from 0.98088 to 0.98215. This correction affects the comparison only. The simulation inputs remain unchanged.")
    table([1.23,1.05,1.05,1.05,1.04,1.19],[["Layout","Axes","Time (s)","1.1 Fy","Model Fy","0.9 Fy"]]+[
        [r["Layout"],r["Interval"].split()[1],f'{r["Model time (s)"]:.3f}',*["—" if r[k] is None else f'{r[k]:.5f}' for k in ("Expected D/C","Model Fy D/C","Reduced Fy D/C")]]
        for r in t["Wall envelopes"] if r["Model Fy D/C"]>1])
    para("The time belongs to the 345 MPa peak. Each strength has its own critical sample. The 379.5 and 345 MPa comparisons exceed unity in 0 and 5 of 55 intervals. The 310.5 MPa sensitivity exceeds unity in 17 of the 49 replays. No reduced-strength replay is available for six later windows.")
    para("At M5 XY, 4.76 s, X12_Z0-2.5_X16-18 at the base has N = −40,701 kN (compression positive), M = −10,264 kNm and V = 3,343 kN. The whole-wall N–M check excludes shear. Check simultaneous plate actions, shear transfer and restraint separately.")
    sub("Coupling beam 722   /   M5 Northridge YX")
    para("At 4.74 s, storey 1, the tensile path gives |V| + 2|M|/L + max(N, 0) tan θ = 5,185.3 + 2 × 56.9 / 2 + 1,763.9 tan 24.75° = 6,055.37 kN. The diagonal reference is 5,185.27 kN. The excess is 870.09 kN and the ratio is 1.16780.")
    para("The tensile path exceeds unity in 48 intervals. The absolute axial force comparison peaks at 1.31178 at a different sample. Neither check establishes compression resistance or anchorage. See Signed transfer for the concurrent forces and page 13 for NBC requirements.")
    sub("M4 Hector Mine YX   /   part 2")
    para("The 26 project checks peak at 0.53933. Net RC, plate, diagonal and whole-wall ratios reach 0.71119, 0.40722, 0.86220 and 0.56740. These are separate peaks within the same short interval.")
    title(15,"Paired bars and Hector Mine")
    tag(d.add_paragraph(),"55 completed windows   /   36 Line bars, 12 earlier and 7 original. No Paired result in this edition.",RUST,11)
    sub("What changed in the queue")
    para("XY part 2 runs from 11.18 to 17.18 s. M0–M3 had started with Line bars. M4–M6 will use Paired. The three new assignments keep the dimensions, motions and analysis settings. Compare like schedules separately. Differences across the split cannot isolate the outrigger effect.")
    sub("M6   /   XY part 1   /   Line bars")
    run, = [r for r in t["Building review"] if r["Layout"]=="M6" and r["Interval"]=="Hector Mine XY part 1"]
    para(f'From 5.43 to 8.43 s, damper force governs {run["Checks"]} project checks at {run["Project D/C"]:.5f}. Peak X and Y drifts were 0.4185% and 0.8736%. The solver receipt, member review and publication are separate steps.')
    table([1.45,1.2,1.32,1.35,1.29],[["Net RC","Plate N–M–V","Wall N–M","Tension path","Beam cover"],
          [f"{run[key]:.5f}" for key in ("Net RC D/C","Plate N–M–V D/C","Whole wall D/C","Tension path D/C","Beam cover D/C")]])
    sub("Five comparisons at the existing sizes")
    table([2.43,1.01,1.14,2.03],[["Reference","Recorded","Paired study","Separate project check"]]+[
        [label,f'{r["Recorded D/C"]:.5f}',f'{r["Paired estimate"]:.3f}' if r["Paired estimate"] is not None else "No credit",
         check+f'  {r["Project D/C"]:.5f}']
        for label,check,r in zip(("Net concrete shear","Plate N–M–V","Whole wall at 345 MPa","Shear with axial pull","Unconfined beam cover"),
                                 ("Pier shear","Plate strain","Wall strain","Hinge rotation","Core strain"),t["Paired estimates"],strict=True)])
    para("Wall N–M uses saved forces from 53 windows. The beam study holds curvature fixed. Beam 321 has a reconstructed ratio of 1.06897 and a direct peak of 1.06819. Fresh Paired histories are required to verify both estimates.")
    para("The project checks can govern at other members or times. They do not resolve the three independent load paths. Verify web shear transfer, plate restraint and anchorage, and diagonal force development. NBC 105:2025 §9.3.3.2 also requires assessment of inelastic deformation against material limits.")
    title(16,"Full shear on the steel plate")
    tag(d.add_paragraph(),"55 short windows   /   12,375 pier checks   /   2,750 storey checks",RUST,11)
    para("The plate alone governs every saved shear comparison. The highest pier D/C is 0.85349 at M3 Chi-Chi YX, storey 13. The highest storey D/C is 0.69344. The check assigns no additional concrete resistance.")
    sub("M6 Hector Mine XY part 1   /   storey 6")
    para("Pier Y12_Z20-24_X6-12 has a 36 × 6,000 mm plate. For the stiffened web, Vn = 0.6 × 345 × 216,000 / 1,000 = 44,712 kN. With φ = 0.90, design strength is 40,240.8 kN.")
    table([2.81,2.47,1.33],[["Check","Demand / strength (kN)","Ratio"],
          ["Total shear at 2.6875 s","18,641.53 / 40,240.80","0.46325"],
          ["With project factor 1.3","24,233.99 / 40,240.80","0.60222"],
          ["Separate RC peak at 2.6825 s","13,527.32 / 11,259.48","1.20142"]])
    para("The simultaneous shear is −18,641.53 kN, split into −5,128.70 in steel and −13,512.83 in concrete with zero link force. The model shares demand. The capacity check credits only the steel. The full-shear project peak of 0.62245 for M6 occurs on a different pier at storey 25.")
    para("The RC comparison uses 0.62√45 MPa on 0.8 × 6,000 × 564 mm². Its alternative expected-stress ratio is 0.53491. Review local damage and the interface. The gross-wall equivalent stresses used to express total shear are separate.")
    sub("Conditions before giving the plate credit")
    para("AISC 341-22 H6.5b and Commentary H6.5b use the steel web for shear strength. Verify H6 scope, openings, elastic buckling resistance, encasement, and all-edge force development. Anchors must prevent separation and transfer shear. Boundary actions include expected steel and active concrete.")
    para("ASCE 7-22 §16.4.2.1 applies 1.3 Ie to the seismic increment of the suite mean for force-controlled actions. Check both combinations, gravity and snow where applicable. A factored short-window peak alone cannot establish compliance.")
    for label,url in (("Project calculation basis   /   Board 60, line 21","https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/d9216ff0ca1f25fc27bf90b79581863dbef48f64/docs/validation/20270102_PAIR_BARS/README.md#L21"),
                      ("AISC 341-22   /   H6.5 and H6.6","https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180"),
                      ("ASCE 7-22   /   Errata 1, E38","https://ascelibrary.com/doi/pdf/10.1061/9780784415788.err#page=38")):
        p=d.add_paragraph()
        link=OxmlElement("w:hyperlink")
        link.set(qn("r:id"),p.part.relate_to(url,RT.HYPERLINK,is_external=True))
        r=p.add_run(label)
        r.underline=True
        r.font.color.rgb=RGBColor.from_string(TEAL)
        r.font.size=Pt(9)
        link.append(r._r)
        p._p.append(link)
    title(17,"Calculation audit")
    replay = t["Calculation audit"]
    from collections import Counter
    counts = Counter(r["Status"] for r in replay if r["Project D/C"] is not None)
    para(f'The workbook pairs {len(replay):,} checks and diagnostics with their saved intervals. Of 1,334 project ratios, {counts["Matches"]:,} match within source precision, {counts["Rounding"]} differ in the last digit and {counts["Summary only"]} rely on summaries. Agreement confirms arithmetic only.')
    table([1.22,2.12,3.27],[
        ["Group","Observed peak or bound","Interpretation"],
        ["Beam","Core 0.54063 vs proxy 0.46454","Three cover crossings. Check restraint after cover loss."],
        ["Column","Core 0.17993 vs proxy 0.18216","Axial D/C 0.79159 at all steps vs 0.79145 sampled. Interaction surface unavailable."],
        ["Wall","0.85349 full pier vs 0.30992 allocated","Different demand bases. RC and links count in the project ranking despite a side label in run files."],
        ["Plate","N–M–V 1.21644","16 windows above the interaction reference. The strain check alone cannot close it."],
        ["Coupling","0.40648 rotation vs 1.16780 tension path","48 windows above transfer reference. Check compression and anchorage separately."],
        ["Brace","Compression 1.10608 and tension 1.02324","First buckling and yield. Verify reversals, fatigue and connections for at least 8,571 kN."],
        ["FVD","2,059.07 kN and 27.74 mm","Terminal travel includes the spring. Estimated peak dashpot travel is 26.13 mm."],
        ["Building","0.01649% energy imbalance","Peak absolute imbalance / peak absolute input. Verify residual drift and stability."]])
    sub("Recorder checks")
    para("Column shear combines component envelopes. On M4 Chi-Chi, intermediate rounding changes XY from 0.41475 to 0.41474 and YX from 0.38560 to 0.38561. Same-end column rotation bounds are 2.080–2.716 mrad. The beam local-axis lower bound is 10.502 mrad.")
    para("In M6 Northridge XY the devices receive 2,795.20 kJ of signed terminal work. Estimated dashpot dissipation is 2,716.04 kJ and spring storage changes by 79.24 kJ. Small integration differences remain. Confirm MCER redundancy, support demand and product tests under ASCE 7-22 §§18.2, 18.4 and 18.6.")
    d.save(path)


def export(folder,t):
    """Publish this edition only. Renew the narrative and thresholds for new runs."""
    import hashlib
    # The signed edition stays fixed while new quick summaries arrive asynchronously.
    t = dict(t)
    covered = {r["Run"] for r in t["Window verification"]}
    for name in ("Wall envelopes","Signed transfer","Building review"):
        if len(t[name]) != 55 or {r["Run"] for r in t[name]} != covered:
            raise ValueError("Mismatched section or transfer evidence.")
    if any(r["Section review"] != "Matched" for r in t["Building review"]):
        raise ValueError("Missing section review.")
    if (len(t["Window verification"])!=55 or len(t["Later screens"])!=344
            or {r["Run"] for r in t["New pier checks"]}!={r["Run"] for r in t["Later screens"]}):
        raise ValueError("Refresh the narrative for this additional evidence.")
    incremental = {r["Run"] for r in t["Decision"] if r["Decision"] == "Reviewed window · open"}
    if incremental != {r["Run"] for r in t.get("Later screens", [])}:
        raise ValueError("Missing or mismatched later summary.")
    if {r["Run"] for r in t["Decision"]} != covered or len(t["Decision"]) != len(covered):
        raise ValueError("Missing or duplicate decision")
    t["Member assessment"] = [r for r in t["Member assessment"] if r["Run"] not in incremental]
    digest=hashlib.sha256((ac.STORE/"Manifest.json").read_text(encoding="utf8").encode()).hexdigest()
    if digest!="ca89a1f8a746f1b1cd7d2a20d1e79c3cfe65f45555b155baa27282a7164a2765" or len(t["Decision"])!=55 or any(x["Decision"] not in ("Open", "Reviewed window · open") for x in t["Decision"]):
        raise ValueError("The saved evidence edition changed. Review the narrative before exporting.")
    checks=t["Member assessment"]
    if (len(t["Paired estimates"]) != 5 or len(t["Net RC shear"]) != 12375
            or len(t["Diagonal equilibrium"]) != 5500 or len(t["Taylor 20870"]) != 600
            or sum(x["Checks"] for x in t["Building review"]) != 1334
            or any(x["Status"] != "Within project limit" for x in t["Later screens"])):
        raise ValueError("Changed project results or missing load-path evidence. Refresh the report.")
    if (len(t["Assessment overview"]) != 8 or sum(r["D/C"] is not None for r in checks) != 990
            or any(r["Status"] in ("Missing", "Inspect", "Over limit", "Awaiting review") for r in checks)):
        raise ValueError("Incomplete or changed assessment. Check the project comparisons.")
    folder.mkdir(parents=True,exist_ok=True)
    _excel(folder/(ac.NAME+".xlsx"),t)
    _word(folder/(ac.NAME+".docx"),t)


if __name__=="__main__":
    export(Path(sys.argv[1]),ac.tables())
