"""Create Trial3_Review61.xlsx from the five archived runs and the two Review 61 tables.

[REF docs/source/docs/validation/20261231_REVIEW61/excel61.py.md]
From the repository root run with bundled Python, passing an Office directory
containing a node_modules junction to the bundled @oai/artifact-tool, then
the bundled node executable and spreadsheet container_tools directory.
Use --columns and --walls to override the published Review 61 source paths.
"""

import argparse
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile
from xml.etree import ElementTree as ET

BASE = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
RUNS = {"M0": 60, "M2": 59, "M4": 58, "M5": 59, "M6": 59}
PINS = {
    "Members.csv": "d5516d7e050c0dece7d8c39695773781e9ef3c6435498b59070e9d87eb928170",
    "References.csv": "ae3edc2ff0994a762733dd1f15ce51c9321c1d3913d08aa4439c740d6d1e2a99",
    "Six_Legs.csv": "b9b5901865f178abf1b965ff1558d4594ed20f08a2854424ac347229ea97bd04",
    "Column_Strength.csv": "5ea9738d7f60543ee7531480eb0dfe24d14f135e66f2cd71c6018f926fc6bfca",
    "ColumnBasis61.csv": "56b98b09af7277b2c372572c87b9a2c3a01218cb6ed7b288c6ece724b50cf4b4",
    "WallPartition61.csv": "f904d9508ab2e2dfff4cce303d01036307907cdd63f7b26c4cd235c6459fd5e7",
}


def _rows(path):
    data = path.read_bytes()
    if path.name in PINS and sha256(data).hexdigest() != PINS[path.name]:
        raise ValueError(f"Source version changed: {path.name}")
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def _data(args):
    columns = {r["layout"]: r for r in _rows(args.columns)}
    walls = {r["layout"]: r for r in _rows(args.walls)}
    strength = {r["run"]: r for r in _rows(BASE / "FINAL_SIZES/Column_Strength.csv")}
    common = BASE / "NONLINEAR_STRENGTH"
    members = _rows(common / "Members.csv")
    refs = _rows(common / "References.csv")
    links = _rows(common / "Six_Legs.csv")
    payload = []
    for layout, rev in RUNS.items():

        def read(name):
            return _rows(BASE / f"REVIEW_{rev}/{layout}{name}{rev}.csv")

        c, w = columns[layout], walls[layout]
        (s,) = read("WallSummary")
        (win,) = read("Window")
        checks = {r["check"]: r for r in read("Peaks")}
        assert c["job"] == s["job"] == w["job"] == win["job"]
        assert c["finished_sha256"] == win["finished_sha256"]
        assert c["states"] == s["states"] == w["states"] == win["states"]
        assert c["frames"] == s["samples"] == w["member_samples"]
        assert s["cuts"] == w["cuts"] == "375" and not c["confined_record_s"]
        a = strength[c["job"]]
        assert a["M45_confined_use"] == c["confined_reported"] and a[
            "design_use"
        ] == str(round(float(c["design_peak"]), 5))
        (name,) = [k for k in members[0] if k.startswith(layout + " ")]
        (link,) = [r for r in links if r["run"] == name and r["storey"] == "13"]

        def check(key):
            return float(checks[key]["use"]) if key in checks else "Absent"

        braces = read("Brace") if layout in ("M4", "M5", "M6") else []
        devices = read("Device") if layout in ("M2", "M4", "M6") else []
        assert len(braces) == {"M4": 36, "M5": 112, "M6": 72}.get(layout, 0)
        assert len(devices) == {"M2": 20, "M4": 20, "M6": 40}.get(layout, 0)
        assert all(r["job"] == c["job"] for r in braces + devices)
        if devices:
            assert (
                abs(
                    max(float(d["with_margin_kN"]) for d in devices) / 3000
                    - check("damper_force")
                )
                < 1e-6
            )
        if braces:
            assert (
                abs(
                    max(float(d["post_buckling_use"]) for d in braces)
                    - check("brace_shortening")
                )
                < 1e-6
            )
        ratios = [
            check("drift"),
            check("beam_core"),
            check("beam_shear_torsion"),
            float(refs[0][name]),
            check("column_core"),
            check("column_shear"),
            float(c["design_peak"]),
            float(c["plain_reported"]),
            float(c["confined_reported"]),
            check("column_axial"),
            float(a["axial_use"]),
            check("wall_core"),
            float(s["pier_screen"]),
            float(s["RC_stress_reference"]),
            float(members[10][name]),
            float(w["RC_peak_ratio"]),
            float(s["plate_screen"]),
            float(members[11][name]),
            float(s["NMV_reference"]),
            float(refs[6][name]),
            float(s["rotation_screen"]),
            check("coupling_shear"),
            float(s["diagonal_shear_ref"]),
            float(s["sampled_combined_ref"]),
            check("brace_compression"),
            check("brace_tension"),
            check("brace_shortening"),
            check("brace_extension"),
            check("damper_force"),
            check("damper_stroke"),
        ]

        def brace_count(field):
            return sum(float(b[field]) > 1 for b in braces) if braces else "Absent"

        scope = [
            name.split(" ", 1)[1].removesuffix(" XY"),
            rev,
            float(win["start_s"]),
            float(win["end_s"]),
            int(w["states"]),
            int(w["member_samples"]),
            c["design_column"] + "/" + c["design_end"],
            int(c["design_storey"]),
            float(c["design_record_s"]),
            int(c["design_above"]),
            int(c["samples_above"]),
            int(w["varying_link_cuts"]),
            float(w["RC_peak_MPa"]),
            float(w["expected_MPa"]),
            int(s["NMV_above"]),
            int(s["yielded"]),
            int(s["header_design_over"]),
            int(s["header_combined_over"]),
            len(braces),
            brace_count("nominal_compression"),
            brace_count("nominal_tension"),
            max((float(b["shortening_mm"]) for b in braces), default="Absent"),
            float(checks["brace_shortening"]["demand"]) if braces else "Absent",
            len(devices),
            max((float(d["with_margin_kN"]) for d in devices), default="Absent"),
            max((float(d["with_margin_mm"]) for d in devices), default="Absent"),
            link["beam"],
            float(link["use_now"]),
            float(link["use_six_legs"]),
        ]
        payload.append(dict(layout=layout, ratios=ratios, scope=scope))
    return payload


NODE = r"""
import fs from 'node:fs/promises';
import {Workbook, SpreadsheetFile} from '@oai/artifact-tool';
let input = '';
for await (const chunk of process.stdin) input += chunk;
const data = JSON.parse(input);
const book = Workbook.create();
const font = {name:'Helvetica Neue',size:10,color:'#233B50'};
const header = ['Measure', ...data.map(t=>t.layout)];
const R = book.worksheets.add('Ratios'), S = book.worksheets.add('Evidence');
const get = (s,ref)=>s.getRange(ref);
const cell = (s,ref,x)=>get(s,ref).values=[[x]];
function note(s,i,text) {
  book.notes.add({id:s.name+i, target:{cell:{sheetName:s.name,sheetId:s.sheetId,address:'B'+i}},
    authorId:'',createdAt:'',body:{plainText:text}});
}
function init(s,title,scope,n) {
  s.showGridLines=false;
  const last=s===R?'H':'G';
  const block=get(s,'A2:'+last+n);
  block.format.font=font;
  block.format.rowHeight=14;
  block.format.verticalAlignment='center';
  get(s,'A2').format.columnWidth=2.83203125;
  get(s,'B2').format.columnWidth=50;
  get(s,'C2:'+last+'2').format.columnWidth=15;
  get(s,'B2:'+last+'2').format.borders={bottom:{style:'thin',color:'#336B87'}};
  get(s,'B2').format.rowHeight=22;
  get(s,'B2').format.font={...font,bold:true,size:14};
  cell(s,'B2',title);
  cell(s,'B3',s.name);
  cell(s,'B5',scope);
  get(s,'B5').format.font={...font,italic:true};
  get(s,'B6:'+last+'6').values=[s===R?[...header,'Highest']:header];
  get(s,'B6:'+(s===R?'H':'G')+'6').format={fill:'#F2F2F2',font:{...font,bold:true},horizontalAlignment:'center',verticalAlignment:'center'};
  s.freezePanes.freezeRows(6);
}
function group(s,i,title,labels,offset,source,formats={}) {
  const ratios=s===R, end=i+labels.length, tag=ratios?'ratios':'scope';
  cell(s,'A'+i,'x');
  get(s,'A'+i).format.font={...font,color:'#ADC2CF'};
  cell(s,'B'+i,title);
  get(s,'B'+i+':'+(ratios?'H':'G')+i).format={fill:'#DFEBF1',font:{...font,bold:true}};
  get(s,'B'+(i+1)+':G'+end).values=labels.map((lbl,j)=>[lbl,...data.map(r=>r[tag][j+offset])]);
  const block=get(s,'C'+(i+1)+':'+(ratios?'H':'G')+end);
  block.format.horizontalAlignment='right';
  block.setNumberFormat(ratios?'0.00000':'#,##0');
  if (ratios) {
    get(s,'H'+(i+1)+':H'+end).formulas=labels.map((_,j)=>['=MAX(C'+(i+j+1)+':G'+(i+j+1)+')']);
    get(s,'H'+(i+1)+':H'+end).format.font={...font,bold:true};
    block.conditionalFormats.addCustom('AND(COUNT(C'+(i+1)+')=1,C'+(i+1)+'>1)',
      {fill:'#FDEAD2',font:{bold:true,color:'#954018'}});
  }
  for (const [r,fmt] of Object.entries(formats)) get(s,'C'+r+':G'+r).setNumberFormat(fmt);
  note(s,i+1,source);
}
init(R,'Trial 3 member checks across five earthquake windows',
  'Review 61. Ratios above 1 need review against the stated basis. Member acceptance remains open.',43);
group(R,7,'Frame response and column interaction',[
  'Storey drift / 2.5%','Beam core strain / limit','Beam shear with torsion / design strength',
  'Beam shear with torsion / 0.75 hoop strength','Column core strain / limit','Column shear / design strength',
  'Column interaction, design basis','Column interaction, plain M45','Column interaction, confined M45',
  'Column axial force / (0.40 fck Ag)','Column axial force / (0.80 P₀)'],0,
  'Reviews 58–60, Peaks. Final sizes, Column_Strength.csv. Review 61, ColumnBasis61.csv. Nonlinear strength, References.csv.');
group(R,19,'Wall and continuous steel plate',[
  'Confined wall end strain / limit','Whole pier shear / plate resistance','Net RC stress / original reference',
  'Sampled RC plus links / expected strength','RC alone, all states / expected strength',
  'Plate shear / reduced resistance','Plate vertical strain / wall limits','Plate N–M–V, all states at 0.9 Fy',
  'Plate N–M–V, sampled at 1.1 Fy'],11,
  'Reviews 58–60, WallSummary and Peaks. Review 61, WallPartition61.csv. Nonlinear strength, Members.csv and References.csv.');
group(R,29,'Coupling beams, braces and dampers',[
  'Hinge rotation / plateau onset','Coupling shear / hinge yield force','Coupling shear / reduced diagonal strength',
  'Coupling combined reference, sampled','Brace compression / nominal buckling',
  'Brace tension / nominal yield','Post-buckling shortening / allowance','Post-yield extension / allowance',
  'Damper force with margin / 3,000 kN','Damper stroke with margin / 125 mm'],20,
  'Reviews 58–60, Peaks and WallSummary. Original device records in the Device tables. Damper limits from Final_Sizes.csv.');
cell(R,'B40','A reference above 1 can indicate yielding. The strain and rotation checks answer different questions.');
cell(R,'B41','Peak values can occur at different times. The Evidence tab identifies the windows and missing measurements.');
cell(R,'B42','Changing the resistance basis or sampling interval changes the comparison without changing the model response.');
init(S,'Record coverage, force checks and reinforcement changes',
  'Each column covers one part 1 ULS interval in XY. M1 and M3 are outside this five-window comparison.',45);
group(S,7,'Recorded windows and column design peak',[
  'Motion','Source review','Start in record (s)','End in record (s)','States including initial condition',
  'Sampled frames','Column / end at design peak','Storey at design peak','Design peak in record (s)',
  'Column ends above design reference','End samples above design reference'],0,
  'Review 61, ColumnBasis61.csv. The design peak is sampled. The source omits the confined peak time.',
  {10:'0.000',11:'0.000',16:'0.000'});
group(S,19,'Wall cuts and coupling beams',[
  'Cuts with varying link shear out of 375','Peak net RC shear stress (MPa)','Expected RC shear strength (MPa)',
  'Plate interactions above 1 out of 375','Yielded coupling hinges out of 100',
  'Coupling diagonal ratios above 1','Combined coupling ratios above 1'],11,
  'Reviews 58–60, WallSummary. Review 61, WallPartition61.csv.',{21:'0.00000',22:'0.00000'});
group(S,27,'Braces and dampers',[
  'Braces installed','Braces above nominal compression','Braces above nominal tension',
  'Total shortening (mm)','Shortening beyond buckling (mm)','Dampers installed',
  'Force with margin (kN)','Travel with margin (mm)'],18,
  'Reviews 58–60, Brace, Peaks and Device tables. Compression and tension counts can overlap.',
  {31:'0.000',32:'0.000',34:'#,##0.00',35:'0.00'});
group(S,36,'Storey 13 beam shear with torsion',[
  'Critical beam ID','Four legs, recorded force / design strength','Six legs, fixed force / revised strength'],26,
  'Nonlinear strength, Six_Legs.csv and Beam_Ties.csv. Only four legs were present in the finished windows.',
  {38:'0.00000',39:'0.00000'});
cell(S,'B40','The six-leg change applies only to 28 storey 13 beams. The five completed windows used four legs.');
cell(S,'B41','The 770-zone hoop support drawing study is a separate, untested proposal.');
cell(S,'B42','The confined column peak time was not exported. Dynamic joint histories are unavailable.');
cell(S,'B43','The wall model assumes full bond. The signed RC shear excludes plate and coupling link contributions.');
cell(S,'B44','The damper coefficient is 5,200 kN·(s/m)^0.4 at each installed level. The exponent is 0.4.');
cell(S,'B45','Trial 3 used 0.8 × 45 = 36 MPa unconfined. At the 50 MPa cube limit, the same assumption gives 0.8 × 50 = 40 MPa.');
book.recalculate();
console.log((await book.inspect({kind:'table',range:'Ratios!B14:H16',include:'values,formulas',tableMaxRows:3,tableMaxCols:7})).ndjson);
console.log((await book.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:10}})).ndjson);
for (const [s,ref] of [[R,'A1:H42'],[S,'A1:G45']]) {
  const image=await book.render({sheetName:s.name,range:ref,format:'png',scale:1});
  await fs.writeFile(s.name+'.png',new Uint8Array(await image.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(book)).save('Trial3_Review61.xlsx');
"""


def _make(args):
    if not __debug__:
        raise ValueError("Use Python with assertions enabled")
    data = _data(args)
    target = args.output.resolve()
    f = target / "Trial3_Review61.xlsx"
    if f.exists():
        raise FileExistsError(f)
    subprocess.run(
        [args.node, "--input-type=module", "--eval", NODE],
        check=True,
        cwd=target,
        input=json.dumps(data).encode(),
    )
    _verify(f, args.tools, data)


def _verify(f, tools, data):
    common = ["--middle", "--print-output", "Ratios", "--print-output", "Evidence"]
    style = []
    for name, last in (("Ratios", "H"), ("Evidence", "G")):
        style += [
            "--title",
            f"{name}!B2:{last}2",
            "--gutter",
            name + "!A",
            "--neutral-header",
            f"{name}!B6:{last}6",
        ]
    for tool, flags in (
        ("set_default_font", common),
        ("check_style", common + style),
        ("check_formulas", []),
        ("check_worksheet_order", []),
    ):
        invoke = [sys.executable, "-B", "-X", "utf8"]
        if tool == "set_default_font" and os.name == "nt" and not hasattr(os, "fchmod"):
            # Python on Windows lacks POSIX mode bits on a temporary file descriptor.
            invoke += [
                "-c",
                "import runpy,sys,os;sys.argv.pop(0);"
                "sys.path.insert(0,os.path.dirname(sys.argv[0]));"
                "os.fchmod=lambda fd,mode:None;runpy.run_path(sys.argv[0],run_name='__main__')",
            ]
        subprocess.run(
            [*invoke, str(tools / (tool + ".py")), str(f), *flags], check=True
        )
    with ZipFile(f) as book:
        assert book.testzip() is None
        for i, (tag, offsets) in enumerate(
            (
                ("ratios", [(8, 11), (20, 9), (30, 10)]),
                ("scope", [(8, 11), (20, 7), (28, 8), (37, 3)]),
            ),
            1,
        ):
            root = ET.fromstring(book.read(f"xl/worksheets/sheet{i}.xml"))
            values = {c.get("r"): c.findtext("{*}v") for c in root.iterfind(".//{*}c")}
            assert not root.findall(".//{*}c[@t='e']")
            for row, nums in zip(
                [r for start, n in offsets for r in range(start, start + n)],
                zip(*(d[tag] for d in data)),
                strict=True,
            ):
                numbers = []
                for col, v in zip("CDEFG", nums, strict=True):
                    if isinstance(v, (float, int)):
                        assert abs(float(values[f"{col}{row}"]) - v) < 1e-8
                        numbers.append(v)
                if tag == "ratios":
                    assert abs(float(values[f"H{row}"]) - max(numbers)) < 1e-8
    print(f"Checked {f.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("output", "node", "tools"):
        parser.add_argument(arg, type=Path)
    for arg, name in (
        ("columns", "ColumnBasis61.csv"),
        ("walls", "WallPartition61.csv"),
    ):
        parser.add_argument("--" + arg, type=Path, default=BASE / "REVIEW_61" / name)
    _make(parser.parse_args())
