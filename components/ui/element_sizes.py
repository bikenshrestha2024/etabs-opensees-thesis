"""Display physical sizes from a loaded linear model, including omitted FVD hosts.
[REF docs/source/components/ui/element_sizes.py.md]
"""
from bisect import bisect_left
from collections import defaultdict
from html import escape
import json
from pathlib import Path
import webbrowser

from components.model import damper_hosts
from components.shared.file_hashing import sha256_file


def mm(metres):
    """Metres as text in millimetres. [REF docs/source/components/ui/element_sizes.py.md]"""
    return f"{round(metres*1000,3):g}"


def inventory(case):
    """One row per source object, family and storey, before meshing refinements. [REF docs/source/components/ui/element_sizes.py.md]"""
    data = case.payload
    cfg = json.loads(case.config_path.read_bytes())
    trial = cfg.get("core_trial",{})
    headers = set(map(str,trial.get("beam_shell_objects",[])))
    levels = sorted(g["master_xyz"][2] for g in data["diaphragms"])
    omitted = set(map(str,damper_hosts.trial_hosts(case.root,case.model_sha256,case.config_sha256,cfg)))
    devices = []
    if omitted:
        path = damper_hosts.review_path(case.root,case.model_sha256)
        devices = json.loads(path.read_bytes())["proposed"]
        if {str(v["source_frame"]) for v in devices} != omitted or len(devices)!=len(omitted):
            raise ValueError("Review the proposed device locations")
    groups = {}
    skipped = set()
    plates = {str(m["object"]): m["properties"].get("steel_plate_m") for m in data["shells"]}
    for collection in ("frames","shells"):
        for m in data[collection]:
            key,family = str(m["object"]),m["category"]
            if family=="BRACE" and key in omitted:
                skipped.add(key)
                continue
            xyz = [data["nodes"][str(n)] for n in m["nodes"]]
            height = max(p[2] for p in xyz)
            level = bisect_left(levels,height-1.e-6)+1
            if level>len(levels):
                raise ValueError(f"No storey for {family} {key}")
            props = m["properties"]
            if collection=="frames":
                section = props["section"].replace("*"," × ")
                if family in ("COLUMN","BEAM") and m.get("physical_width_m") and m.get("physical_depth_m"):
                    section = mm(m["physical_width_m"])+" × "+mm(m["physical_depth_m"])
                label = {"COLUMN":"Column","BEAM":"Beam","BRACE":"Brace"}.get(family,family)
                spec = props["section"]
            else:
                label = "Coupling" if family=="SHEAR WALL" and key in headers else {
                    "FLOOR":"Slab","SHEAR WALL":"Wall"}.get(family,family)
                section = mm(props["thickness"])
                spec = props.get("material","")
            info = groups.setdefault((level,label,key,section,spec),[0,set()])
            info[0] += 1
            info[1].update(m["nodes"])
    if skipped!=omitted:
        raise ValueError("Device host does not match this model")
    rows = []
    for (level,label,key,section,spec),(count,nodes) in groups.items():
        xyz = [data["nodes"][str(n)] for n in nodes]
        spans = [max(t)-min(t) for t in zip(*xyz)]
        if label=="Coupling":
            section += " × "+mm(spans[2])
            spec += " · clear span "+mm(max(spans[:2]))+" mm"
        if label=="Wall":
            spec += " · panel extent "+mm(max(spans[:2]))+" mm"
            if plates.get(key):
                spec += f" · steel plate {mm(plates[key])} mm"
        rows.append((level,label,key,section,spec,count))
    for v in devices:
        p = v["parameters"]
        rows.append((int(v["storey"]),"FVD",str(v["source_frame"]),
                     f"Cd {p['Cd']:g} · α {p['alpha']:g} · K {p['K']:,.3f}",
                     f"{v['axis']} · {v['bay']} · proposed, host omitted",0))
    for r in cfg.get("anchored480",{}).get("ends",[]):
        rows.append((int(r["storey"]),"Stub",r["beam"]+" "+r["end"],
                     str(r["common_extension_mm"]),"Extension beyond face · load only",0))
    return sorted(rows)


def lines(rows):
    """Compact permanent header in both GUI frameworks. Show absences explicitly. [REF docs/source/components/ui/element_sizes.py.md]"""
    sizes = defaultdict(set)
    for _,label,_,size,_,_ in rows:
        sizes[label].add(size)
    def show(label):
        return label+" "+(" / ".join(sorted(sizes[label])) or "none")
    first = "mm   ·   "+"   ·   ".join(map(show,("Beam","Column","Wall","Coupling","Slab")))
    devices = sum(row[1]=="FVD" for row in rows)
    second = show("Brace")+(" mm" if sizes["Brace"] else "")+"   ·   "+(f"{devices} proposed "+show("FVD")+" kN/m" if devices else "FVD none")
    if sizes["Stub"]:
        second += "   ·   "+show("Stub")+" mm"
    return first,second


def storeys(case, rows=None):
    """The same display values as the direct view, grouped by level. [REF docs/source/components/ui/element_sizes.py.md]"""
    from collections import Counter
    grouped = defaultdict(Counter)
    for level,kind,_,size,_,_ in (inventory(case) if rows is None else rows):
        grouped[level,kind][size] += 1
    for level in sorted({z for z,k in grouped}):
        row = dict(layout=case.root.name,storey=level)
        for family in ("Beam","Column","Wall","Coupling","Slab","Brace","FVD","Stub"):
            row[family] = " | ".join(f"{n} @ {size}" for size,n in sorted(grouped[level,family].items()))
        yield row


def strengths(case):
    """Unconfined and confined concrete of the newest saved design as an HTML table, or nothing without a design.

    [REF docs/source/components/nbc105/member_strengths.py.md]
    """
    from components.nbc105.member_strengths import concrete_rows
    from components.nbc105.reinforcement_design import latest_design
    from components.sections import concrete_grade

    saved = latest_design(case.root, case.model_sha256)
    design = json.loads(saved.read_bytes()) if saved else {}
    if not (design.get("steel_fy_MPa") and design.get("cover_mm")):
        return ""
    def span(row, key, digits, unit):
        low, high = (row[f"{key}_{end}_{unit}"] for end in ("low", "high"))
        if low is None:
            return "–"
        low, high = f"{low:.{digits}f}", f"{high:.{digits}f}"
        return low if low == high else f"{low} to {high}"
    body = "".join("<tr>"+"".join(f"<td>{escape(str(v))}</td>" for v in (
        r["element"], r["size"], f"{r['fck_MPa']:.0f}", f"{r['design_MPa']:.1f}", f"{r['cylinder_MPa']:.0f}", span(r, "fcc", 1, "MPa"),
        f"{r['peak_pct']:.2f}", span(r, "ecu", 2, "pct")))+"</tr>" for r in concrete_rows(design))
    return f"""<h2>Unconfined and confined concrete</h2>
<p>{escape(concrete_grade.BASIS_NOTE)} Linear checks (gravity, ESM and MRSM) use the design stress of IS 456:2000 §38.1(c). The nonlinear runs use the unconfined strength outside
the hoops and the confined strength inside them (Mander et al. 1988). Coupling beams get their strength from the diagonal bars alone.</p>
<table id="concrete"><thead><tr><th>Element</th><th>Size (mm)</th><th>Cube strength (MPa)</th><th>Design stress (MPa)</th><th>Unconfined, cylinder (MPa)</th>
<th>Confined, cylinder (MPa)</th><th>Unconfined strain at peak (%)</th><th>Confined crushing strain (%)</th></tr></thead><tbody>{body}</tbody></table>
<h2>Sizes</h2>"""


def page(case, rows):
    """Offline table with filters. No model uploads or extra solver jobs. [REF docs/source/components/ui/element_sizes.py.md]"""
    def options(values):
        return "".join(f"<option>{escape(str(s))}</option>" for s in sorted(set(values)))
    from components.model.common_sections import CASES, FORMER_STUDY
    first,second = map(escape,lines(rows))
    plan = case.root.parent.parent / "index.html"
    floor_link = ""
    if case.root.parent.match(CASES[FORMER_STUDY]) and plan.is_file():
        floor_link = f'<p><a href="{escape(plan.resolve().as_uri())}?model={escape(case.root.name)}">Explore all 25 floor plans</a></p>'

    body = "".join("<tr>"+"".join("<td>"+escape(str(v))+"</td>" for v in row)+"</tr>" for row in rows)
    return f"""<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>{escape(case.root.name)} | Element sizes</title>
<style>body{{margin:2% auto;padding:1rem;max-width:1200px;font:16px/1.5 system-ui;color:#142b42}}
h1{{margin:0}}header{{padding:18px 22px;background:#e7f2f8;border-left:5px solid #006969}}
section{{margin:1.2rem 0}}input,select,button{{padding:7px;font:inherit}}table{{border-collapse:collapse;width:100%}}
th,td{{padding:7px;text-align:left}}th{{position:sticky;top:0;background:#173650;color:white}}tr:nth-child(even){{background:#edf5f6}}
</style><header><h1>{escape(case.root.name)} · Element sizes</h1>
<p>{escape(case.root.parent.name)} · Model {case.model_sha256[:12]}</p><b>{first}</b><br>{second}</header>
<p>Dimensions in mm. Sections show width × depth, shells show thickness and SHS includes wall thickness.
Rows group original model segments or panels by member and storey. FVD identifiers refer to omitted hosts.
Cd uses kN/(m/s)<sup>α</sup> and K uses kN/m. Devices receive no linear damping credit.</p>
{floor_link}{strengths(case)}
<section>Storey <select id="level"><option value="">All</option>{options(r[0] for r in rows)}</select>
Type <select id="kind"><option value="">All</option>{options(r[1] for r in rows)}</select>
<input id="search" aria-label="Filter by member or size" placeholder="Member or size">
<button id="clear">Reset</button> <strong id="count"></strong></section>
<table id="sizes"><thead><tr><th>Storey</th><th>Type</th><th>Object</th><th>Size or device parameters</th>
<th>Assignment</th><th>Parts</th></tr></thead><tbody>{body}</tbody></table>
<script>
const $=id=>document.getElementById(id), fields=['level','kind','search'].map($);
const records=Array.from(document.querySelectorAll('#sizes tbody tr'),r=>[r,r.cells[0].textContent,r.cells[1].textContent,
Array.from(r.cells,c=>c.textContent).join(' ').toLowerCase()]);
function apply(){{
 const [level,kind,search]=fields.map(f=>f.value), words=search.toLowerCase().split(/\\s+/);
 let n=0;
 for(const [row,z,k,s] of records){{
 row.hidden=!!((level && level!==z)||(kind && kind!==k)||!words.every(w=>s.includes(w)));
 if(!row.hidden)n++;
 }}
 $('count').textContent=n+' of '+records.length+' rows';
}}
fields.forEach(f=>f.oninput=apply);
$('clear').onclick=()=>{{fields.forEach(f=>f.value='');apply();}};
apply();
</script></html>"""


def save(case,rows):
    """Write a content-specific, model-bound schedule beside the Studio companion. [REF docs/source/components/ui/element_sizes.py.md]"""
    from components.inputs.export_mirror import require_unlinked_export_path
    from tempfile import NamedTemporaryFile
    if sha256_file(case.model_path)!=case.model_sha256 or sha256_file(case.config_path)!=case.config_sha256:
        raise ValueError("The model has changed. Reopen the layout to see its current sizes.")
    dest = require_unlinked_export_path(case.root/"09_SOFTWARE_DIAGNOSTICS"/"OpenSees_Studio")
    dest.mkdir(parents=True,exist_ok=True)
    path = require_unlinked_export_path(dest/f"Sizes_{case.root.name}_{case.model_sha256[:10]}_{case.config_sha256[:8]}.html")
    text = page(case,rows)
    if not path.is_file() or path.read_text(encoding="utf8")!=text:
        with NamedTemporaryFile("w",encoding="utf8",newline="\n",dir=dest,delete=False) as stream:
            tmp = Path(stream.name)
            stream.write(text)
        tmp.replace(require_unlinked_export_path(path))
    return path


def show(case,rows):
    """Open the saved schedule in the browser. [REF docs/source/components/ui/element_sizes.py.md]"""
    webbrowser.open(save(case,rows).as_uri())

def embedded_plate(case):
    """Return the wall plate size in mm for an already plated model. [REF docs/validation/P25_BOUNDARY.md]"""
    from components.nonlinear_time_history.wall_steel_plates import PROPERTY
    plates = {s["properties"].get(PROPERTY) for s in case.payload["shells"]} - {None, 0}
    return " / ".join(f"{1000 * t:g}" for t in sorted(plates))


def open_plated_ifc(case):
    """Only open the exchange for this exact plated case. [REF docs/validation/R90_REVIT.md]"""
    import webbrowser
    from components.ui.opensees_studio_module import _same_case
    from components.ui import common_revit, r90_plated_ifc
    case = _same_case(case)
    from components.ui.p28_panel import _net_study
    if _net_study(case):
        from components.nbc105.chs406_report import asset
        return webbrowser.open(asset(case, "views").as_uri()+"#"+case.root.name)
    trial = case.root.parents[1] / "Revit"                              # a trial building keeps its own file beside its cases
    if (trial / f"{case.root.name}.json").is_file():
        saved = json.loads((trial / f"{case.root.name}.json").read_bytes())
        if (saved["model_sha256"], saved["config_sha256"], sha256_file(trial / saved["file"])) != (case.model_sha256, case.config_sha256, saved["sha256"]):
            raise ValueError("This Revit file belongs to another model. Write it again with studio_and_revit.py.")
        return webbrowser.open(trial.as_uri())
    from components.model.common_sections import CURRENT_STUDY
    if case.root.parent.name == CURRENT_STUDY:
        from components.ui.revit406 import open_current
        return open_current(case)
    report = common_revit.page(case) or r90_plated_ifc.page(case)
    if report is None:
        raise ValueError("No matching Revit files for this model. Run: python -m components.ui.common_revit \"STUDY_FOLDER\"")
    webbrowser.open(report.as_uri())
