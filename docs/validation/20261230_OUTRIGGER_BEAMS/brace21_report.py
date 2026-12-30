"""Read-only comparison of M5 input assignments and the prior receiver sensitivity.

[REF docs/source/docs/validation/20261230_OUTRIGGER_BEAMS/brace21_report.py.md]
"""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import brace21 as b
import brace21_links as links

STEM = "B21_Gorkha_XY_Inputs"
SUMMARY_SHA = "25e3d0bc859075716d8718f6f4419379be618e6f2b64020d02e95f790a7cd291"


def _records(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _geometry(path, built):
    model = b.read(path)
    nodes = model["nodes"]
    frames = model["frames"]
    braces = [r for r in frames if r["category"] == "BRACE"]
    levels = Counter(max(nodes[str(n)][2] for n in r["nodes"]) for r in braces)
    b.require(levels == {51.8: 56, 99.6: 56} and len({r["object"] for r in braces}) == 112
              and all(r["properties"]["round_m"] == [.4064, built["brace_mm"][1]/1000] for r in braces),
              "Unexpected installed braces")
    sizes = {(r["physical_width_m"], r["physical_depth_m"]) for r in frames if r["category"] == "BEAM"}
    b.require(sizes == {(.65, 1.05), (.95, 1.15), (.9, 1.15), (1.1, 1.15), (.8, 1.05)}
              and model["total_downward_load_kN"] == built["total_kN"], "Beam or load mismatch")
    walls = [r for r in model["shells"] if r["category"] == "SHEAR WALL"]
    headers = [r for r in walls if "steel_plate_m" not in r["properties"]]
    b.require(len(headers) == 200 and all(r["properties"]["thickness"] == .6 for r in walls)
              and all(round(max(z)-min(z), 5) == 1.5 for z in
                      ([nodes[str(n)][2] for n in r["nodes"]] for r in headers)), "Coupling beam geometry changed")


def _schedule(base, name, digest, model, config, wall):
    built = b.read(base / "Built.json")
    data, cfg = (base / "Cases/M5" / k for k in b.setup.PINNED)
    b.require(b.sha(data) == model == built["model_sha256"] and
              b.sha(cfg) == config == built["config_sha256"], "M5 model or configuration changed")
    _geometry(data, built)
    core = b.read(cfg)["core_trial"]
    b.require(built["layout"] == "M5" and built["brace_mm"] == core["steel_round_mm"] == [406.4, wall]
              and (built["beams"], built["width_mm"], built["depth_mm"]) == (56, 950, 1150)
              and core["columns_mm"] == [1300, 1300] and core["plate_schedule_mm"] == [55]*5+[36]*20,
              "Unexpected M5 sizes")
    path = base / name / "Adapter/Tables"
    b.require(b.sha(path / "Digest.json") == digest and all(
        b.sha(path / file) == sha for file, sha in b.read(path / "Digest.json").items()), "Schedule changed")
    sections = {r["id"]: r for r in _records(path / "Sections.csv")}
    rows = _records(path / "Map.csv")
    mapping = {(r["kind"], r["member"], r["zone"]): (r["indices"], sections[r["matched_id"]]) for r in rows}
    b.require(len(rows) == len(mapping) == 2228 and sum(k[0] == "COLUMN" for k in mapping) == 450,
              "Incomplete or duplicate assignment")
    return built, mapping, b.read(path / "WallAndHeader.json")


def _inputs(outputs):
    ref = b.control(outputs)["job"]
    plan = ref["plan"]
    job, = (j for j in b.read(outputs / "Study42/Trials/Matrix.json")
            if j["id"] == b.JOB.replace(b.STUDY, "L5R40"))
    b.require(all(job[k] == ref[k] for k in ("plan", "motion_x_sha256", "motion_y_sha256", "plate_schedule_mm"))
              and (plan["event"], plan["orientation"], plan["limit_state"]) == ("Gorkha", "XY", "ULS")
              and plan["peak_window"] and ref["design_table_sha256"] == links.TABLE_HASH,
              "Different interval or T1 schedule")
    t1, old, walls = _schedule((outputs / b.COMMON).parent, "Nonlinear_M0_M6", links.TABLE_HASH,
                               ref["model_sha256"], ref["config_sha256"], 20)
    trial, new, copy = _schedule(outputs / b.BASE, "Nonlinear", b.TABLE, b.MODEL, b.CONFIG, 21)
    b.require(old.keys() == new.keys() and walls == copy and t1["parent"] == trial["parent"] and
              len(walls["walls"]) == 225 and all(r["thickness_mm"] == 600 for r in walls["walls"]) and
              len(walls["coupling_beams"]) == 100 and (trial["steel_legs"], trial["dampers"]) == (112, 0),
              "Different M5 assignment inventory")
    cases, zones = links._receivers(), []
    for key, (indices, before) in old.items():
        after = new[key][1]
        b.require(indices == new[key][0], f"Frame indices changed at {key}")
        if key[0] != "BEAM" or key[1:] not in cases:
            b.require(before == after, f"Non-receiver changed at {key}")
            continue
        row = cases[key[1:]]
        pitch = float(row["trial_pitch_mm"])
        b.require(before["id"] == row["cage"] and float(before["pitch_mm"]) == 100
                  and float(after["pitch_mm"]) == pitch and
                  dict(before, id=after["id"], pitch_mm=after["pitch_mm"]) == after,
                  f"Unmatched receiver at {key}")
        zones.append([int(row["storey"]), key[1], key[2], len(json.loads(indices)),
                      float(after["link_mm"]), int(after["legs_y"]), float(before["pitch_mm"]), pitch,
                      float(row["link_area_dc"]), float(row["link_area_after_dc"])])
    changed = [r for r in zones if r[6] != r[7]]
    b.require(len(zones) == 168 and len(changed) == 74 and {r[0] for r in changed} == {25} and
              len({r[1] for r in changed}) == 26 and sum(r[3] for r in changed) == 112, "Wrong link inventory")
    zones.sort(key=lambda r: (r[7], r[0], int(r[1]), ("START", "MIDDLE", "END").index(r[2])))
    path = links.ZONES.with_name("Summary.csv")
    b.require(b.sha(path) == SUMMARY_SHA, "Fixed-force comparison changed")
    screen = {(float(r["thickness_mm"]), float(r["share"])): r for r in _records(path)
              if float(r["diameter_mm"]) == 406.4}
    fields = ("apex_kN", "flexure_dc", "stress_dc", "link_area_dc", "link_area_after_dc",
              "zones_to_75", "beams_over_after")
    sensitivity = [[label] + [float(screen[k][f]) for k in ((20, .3), (21, .3), (21, 0))] for label, f in zip(
        ("Pair pull (kN)", "Flexure D/C", "Concrete stress D/C", "Link area D/C at 100 mm",
         "Link area D/C after changes", "Zones spaced at 75 mm", "Beams over limit after changes"), fields)]
    b.require([r[-1] for r in sensitivity[-2:]] == [168, 56] and sensitivity[-1][2] == 0, "Check residual cases")
    comparison = [
        ["Circular tube braces (mm)", "406.4 × 20", "406.4 × 21", "112 legs on storeys 13 and 25"],
        ["Storey 25 link pitch in 74 zones (mm)", 100, 75, "26 affected receiver beams"],
        ["Link pitch in 94 other zones (mm)", 100, 100, "All remaining receiver zones"],
        ["Receiver beams (mm)", "950 × 1,150", "950 × 1,150", "28 beams on each braced floor"],
        ["Typical beams (mm)", "650 × 1,050", "650 × 1,050", "Other beam sizes stay in place"],
        ["Columns (mm)", "1,300 × 1,300", "1,300 × 1,300", "450 columns"],
        ["Gross wall (mm)", 600, 600, "225 wall piers"],
        ["Steel plate (mm)", "55 / 36", "55 / 36", "Storeys 1–5 / 6–25"],
        ["Coupling beams (mm)", "600 × 1,500", "600 × 1,500", "100 beams with hinges"],
        ["Fluid viscous dampers", 0, 0, "M5 has no dampers"],
        ["Model downward load (kN)", t1["total_kN"], trial["total_kN"], "Total from the model build"],
    ]
    timing = (f'{plan["start_s"]:.3f}–{plan["start_s"]+plan["duration_s"]:.3f} s '
              f'({plan["duration_s"]:g} s), {plan["dt_s"]:g} s step, {plan["damping_percent"]:g}% damping, '
              f'{plan["tolerance"]:g} tolerance')
    return dict(comparison=comparison, sensitivity=sensitivity, zones=zones, timing=timing,
                ids=f'T1 {ref["model_sha256"][:12]} / {links.TABLE_HASH[:12]} and B21 {b.MODEL[:12]} / {b.TABLE[:12]}')


def _word(path, data):
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    doc = Document()
    page = doc.sections[0]
    page.page_width, page.page_height = Inches(8.5), Inches(11)
    page.left_margin = page.right_margin = page.top_margin = page.bottom_margin = Inches(1)
    for key, size in (("Normal", 12), ("Title", 18), ("Heading 1", 15)):
        style = doc.styles[key]
        style.font.name, style.font.size, style.font.color.rgb = "Times New Roman", Pt(size), RGBColor(0, 0, 0)
        style.font.bold = key != "Normal"
        font = style.element.rPr.rFonts
        for k in list(font.attrib):
            if "theme" in k.lower():
                del font.attrib[k]
        for border in style.element.xpath("w:pPr/w:pBdr"):
            border.getparent().remove(border)
        fmt = style.paragraph_format
        fmt.space_before, fmt.space_after, fmt.line_spacing = Pt(10 if size == 15 else 0), Pt(6), 1.1

    def table(rows, widths):
        tab = doc.add_table(rows=0, cols=len(widths))
        tab.autofit = False
        for col, width in zip(tab.columns, widths):
            col.width = Inches(width)
        for i, values in enumerate(rows):
            row = tab.add_row()
            if not i:
                row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
            for j, (cell, value) in enumerate(zip(row.cells, values)):
                cell.width = Inches(widths[j])
                fill = OxmlElement("w:shd")
                fill.set(qn("w:fill"), "D7E4EF" if i == 0 else "F1F5F8" if i % 2 else "FFFFFF")
                cell._tc.get_or_add_tcPr().append(fill)
                p = cell.paragraphs[0]
                p.alignment = 2 if j else 0
                p.paragraph_format.space_after = p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.keep_with_next = i == 0
                run = p.add_run(str(value))
                run.bold, run.font.size = not i, Pt(11)

    doc.add_heading("M5 Gorkha XY trial inputs", 0)
    doc.add_paragraph("B21 increases the wall thickness of 112 steel braces by 1 mm. It tightens links in "
                      "74 zones on 26 beams at storey 25. All 56 receiver beams keep their common Trial 1 size. "
                      "This input snapshot contains no B21 time-history results.")
    doc.add_paragraph("The planned ULS trial follows the common Trial 1 settings for " + data["timing"] + ".")
    table([["Model assignments", "Common Trial 1", "B21"]] +
          [r[:3] for r in data["comparison"][:-1]], (3.0, 1.75, 1.75))
    doc.add_paragraph("The link change covers 112 beam elements. The plate changes from 55 to 36 mm above "
                      "storey 5. The beam, column, wall and coupling-beam longitudinal bars stay unchanged.")
    doc.add_heading("Sensitivity to brace compression after buckling", 1)
    doc.add_paragraph("The earlier calculation held Trial 1 actions fixed and varied the compression retained "
                      "by the buckled brace. With 30% retained, closer links bring the peak link-area demand "
                      "below capacity. With none retained, all 56 beams exceed a limit even with closer links in every zone.")
    table([["Receiver check", "T1 at 30%", "B21 at 30%", "21 mm at 0%"]] +
          [[row[0]] + [format(v, fmt) for v in row[1:]] for row, fmt in
           zip(data["sensitivity"], (",.1f", ".4f", ".4f", ".4f", ".4f", ".0f", ".0f"))],
          (2.96, 1.1, 1.15, 1.29))
    p = doc.add_paragraph()
    note = p.add_run("D/C means demand divided by capacity. The zero-compression case changes all 168 zones. "
                     "The B21 input uses only the 74 listed changes. See the two M5 build records, common Trial 1 "
                     "and B21 schedules, and the M5 brace comparison in Summary.csv and Zones.csv.")
    note.font.size = Pt(10)
    doc.save(path)

_BOOK = r"""
import {Workbook, SpreadsheetFile} from "@oai/artifact-tool";
import fs from "node:fs";
const x = JSON.parse(fs.readFileSync(0, 'utf8')), wb=Workbook.create();
const name="Helvetica Neue", dark="#233B50", pale="#DFEBF3";
function page(tab, title, widths, bottom) {
  const s=wb.worksheets.add(tab), g=(key)=>s.getRange(key);
  s.showGridLines=false;
  const end=String.fromCharCode(65+widths.length);
  const body = g("A2:"+end+bottom);
  body.format.font={name,size:10,color:"#172634"};
  body.format.verticalAlignment="center";
  body.format.rowHeight=14;
  [2.83203125,...widths].forEach((width,i)=>s.getCell(1,i).format.columnWidth=width);
  g("B2").values=[[title]];
  g("B2").format.font={name, size:14, bold:true, color:dark};
  g("B2").format.rowHeight=23;
  g("B2:"+end+"2").format.borders={bottom:{style:"thin",color:"#AAC8D9"}};
  g("B3").values=[[tab]];
  g("B3").format.font.color="#336B87";
  g("B4").format.rowHeight=6;
  return s;
}
const main=page("Comparison","M5 Gorkha XY trial inputs", [35,21,21,44], 35);
const links=page("Receiver zones","Link spacing on the 56 M5 receiver beams", [12,13,15,13,14,10,15,15,16,17],175);
const g=(key)=>main.getRange(key), z=(key)=>links.getRange(key);
function row(view,num,end,text) {
  view("A"+num).values=[["x"]];
  view("A"+num).format.font.color="#B0BCC4";
  view("B"+num).values=[[text]];
  view("B"+num+":"+end+num).format.fill=pale;
  view("B"+num).format.font={name,size:10,bold:true,color:dark};
  view("B"+(num+1)).format.rowHeight=6;
}
function head(view,addr,values) {
  const r=view(addr);
  r.values=[values];
  r.format.fill="#F2F2F2";
  r.format.horizontalAlignment="center";
  r.format.font.bold=true;
}
row(g,5,"E","Planned inputs only. No B21 nonlinear response is included.");
head(g,"B7:E7",["Assignment","Common Trial 1","B21","Scope"]);
g("B8:E18").values=x.comparison;
g("C8:D18").format.horizontalAlignment="right";
g("E8:E18").format.horizontalAlignment="center";
g("C18:D18").setNumberFormat("#,##0.00");
g("D8:D9").format.fill="#FFEEBE";
g("B19").values=[["Added downward load (kN)"]];
g("D19").formulas=[["=D18-C18"]];
g("D19").setNumberFormat("#,##0.00");
g("B19:D19").format.font.bold=true;
g("B20").values=[["Gorkha XY at ULS, "+x.timing+"."]];
g("B21").values=[["The 55 mm plates extend through storey 5. Both models use 36 mm plates above that level."]];
row(g,23,"E","Prior receiver checks with Trial 1 loads. Percentages show compression retained after buckling.");
head(g,"B25:E25",["Measure","T1 at 30%","B21 at 30%","21 mm at 0%"]);
g("B26:E32").values=x.sensitivity;
g("C26:E32").format.horizontalAlignment="right";
g("C26:E26").setNumberFormat("#,##0.0");
g("C27:E30").setNumberFormat("0.0000");
const warn={fill:"#FCE3DD",font:{bold:true,color:"#922E1B"}};
g("C27:E30").conditionalFormats.add("cellIs",{operator:"greaterThan",formula:1,format:warn});
g("C32:E32").conditionalFormats.add("cellIs",{operator:"greaterThan",formula:0,format:warn});
g("B33").values=[["D/C is demand divided by capacity. At 0%, the prior screen tightened all 168 zones. B21 tightens only 74."]];
g("B34").values=[["Sources include both M5 build records, the common Trial 1 job and the brace comparison in Summary.csv."]];
g("B35").values=[["Model and table identifiers, "+x.ids]];
g("B34:B35").format.font={name,size:10,color:"#336B87",italic:true};
z("B5").values=[["Common Trial 1 and B21 schedules, with link-area D/C from Zones.csv for 406.4 × 21 mm at 30% retained compression."]];
z("B6").values=[["Each row is one beam zone. The 74 changed zones appear first. Link diameter and pitch are in mm."]];
head(z,"B7:K7",["Storey","Beam ID","Zone","Elements","Diameter","Legs","T1 pitch","B21 pitch","D/C before","D/C after"]);
z("B8:K175").values=x.zones;
z("C8:C175").format.horizontalAlignment="center";
z("E8:K175").format.horizontalAlignment="right";
z("J8:K175").setNumberFormat("0.00000");
z("I8:I175").conditionalFormats.addCustom("=$I8<>$H8",{fill:"#FFEEBE",font:{bold:true}});
z("J8:K175").conditionalFormats.add("cellIs",{operator:"greaterThan",formula:1,format:warn});
links.freezePanes.freezeRows(7);
wb.recalculate();
const expected = x.comparison[10][2]-x.comparison[10][1];
if (Math.abs(g("D19").values[0][0]-expected)>1e-8) throw Error("Unexpected weight change");
const errors=await wb.inspect({kind:"match",searchTerm:"#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#NULL!|#SPILL!|#CALC!",options:{useRegex:true,maxResults:5}});
console.log(errors.ndjson);
console.log((await wb.inspect({kind:"table",range:"Comparison!B18:E19",include:"values,formulas",tableMaxRows:2,tableMaxCols:4})).ndjson);
if(x.preview) for(const [sheetName,range] of [["Comparison","A1:E35"],["Receiver zones","A1:K16"]]) {
  const pic=await wb.render({sheetName,range,scale:1,format:"png"});
  fs.writeFileSync(sheetName+".png",new Uint8Array(await pic.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(wb)).save(x.book);
"""


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--node", type=Path, required=True)
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    data = _inputs(args.outputs.resolve())
    target = args.target.resolve()
    target.mkdir(parents=True, exist_ok=True)
    book = target / (STEM+".xlsx")
    document = book.with_suffix(".docx")
    if book.exists() or document.exists():
        raise FileExistsError("Choose an empty output folder for the input snapshot")
    with tempfile.TemporaryDirectory(dir=args.scratch) as staging:
        temporary = Path(staging).resolve() / book.name
        subprocess.run([args.node.resolve(), "--input-type=module", "-e", _BOOK], cwd=args.scratch,
                       input=json.dumps(dict(data, book=str(temporary), preview=args.preview)).encode(), check=True)
        _validate(temporary, args.tools)
        _word(temporary.with_suffix(".docx"), data)
        shutil.copyfile(temporary, book)
        shutil.copyfile(temporary.with_suffix(".docx"), document)


def _validate(book, tools):
    flags = ["--middle", "--print-output", "Comparison", "--print-output", "Receiver zones"]
    fmt = ["--title", "Comparison!B2:E2", "--title", "Receiver zones!B2:K2",
           "--gutter", "Comparison!A", "--gutter", "Receiver zones!A", "--neutral-header", "Comparison!B7:E7",
           "--neutral-header", "Comparison!B25:E25", "--neutral-header", "Receiver zones!B7:K7",
           "--result-body", "Comparison!C8:D18"]
    for program, options in (("set_default_font", flags), ("check_style", flags+fmt), ("check_formulas", [])):
        # Windows lacks POSIX mode copying. Both files here are new and use the same folder ACL.
        shim = []
        if sys.platform == "win32" and program == "set_default_font":
            shim = ["-c", "import os,runpy,sys;sys.argv.pop(0);sys.path.insert(0,os.path.dirname(sys.argv[0]));"
                    "os.fchmod=getattr(os,'fchmod',lambda fd,m:None);runpy.run_path(sys.argv[0],run_name='__main__')"]
        subprocess.run([sys.executable, "-B", *shim, tools / (program+".py"), book, *options], check=True)


if __name__ == "__main__":
    _main()
