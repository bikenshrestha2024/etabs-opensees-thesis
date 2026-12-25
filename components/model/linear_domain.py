"""Independent OpenSeesPy readback of a converted linear model, in a dedicated worker.

[REF docs/source/components/model/linear_domain.py.md]
"""
import argparse
from collections import Counter
import csv
from datetime import datetime
from html import escape
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from components.model.support_case_contract import PROJECT_PRIMARY_32, require_runtime_support_case
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE


def _require(ok, message):
    if not ok:
        raise ValueError(message)


COUPLING_BEAM_FAMILY = {"LINTEL_BEAM": "COUPLING BEAM", "LINTEL_SHEAR_HINGE": "COUPLING BEAM SPRING",
                        "LINTEL_RIGID_LINK": "COUPLING BEAM LINK", "LINTEL_JAMB_SHEAR_TIE": "COUPLING BEAM TIE"}


def read_domain(ops, model, plan, hosts, supports, beams=None):
    """Compare the source plus the replay plan with the actual OpenSees domain.

    ``beams`` holds the coupling beam elements that replace the shells above the doors.

    [REF https://openseespydoc.readthedocs.io/en/latest/src/outputcmds.html]
    [REF docs/source/components/model/linear_domain.py.md]
    """
    expected = {int(k): xyz for k, xyz in model["nodes"].items()}
    masters = {g["master_tag"]: g["master_xyz"] for g in model["diaphragms"]}
    slaves = {n: g["master_tag"] for g in model["diaphragms"] for n in g["slave_node_tags"]}
    _require(len(slaves) == sum(len(g["slave_node_tags"]) for g in model["diaphragms"]),
             "Repeated diaphragm assignment")
    extra = {int(k): xyz for k, xyz in plan.get("new_nodes", {}).items()}
    fixed = {n: [1, 2, 3, 4, 5, 6] for n in supports}
    fixed.update({n: [3, 4, 5] for n in masters})
    _require(len(expected | masters | extra) == len(expected) + len(masters) + len(extra), "Duplicate node")
    expected.update(masters)
    expected.update(extra)
    beam_nodes = beams["nodes"] if beams else {}
    _require(not expected.keys() & beam_nodes.keys(), "Duplicate node")
    expected.update(beam_nodes)
    tags = sorted(ops.getNodeTags())
    _require(set(tags) == expected.keys(), "OpenSees node inventory changed")
    _require(set(ops.getFixedNodes()) == fixed.keys(), "Unexpected support or master fixity")
    _require(set(ops.getRetainedNodes()) == masters.keys() and set(ops.getConstrainedNodes()) == slaves.keys(),
             "Unexpected diaphragm nodes")
    nodes = []
    for tag in tags:
        xyz = ops.nodeCoord(tag)
        _require(len(xyz) == 3 and math.dist(xyz, expected[tag]) < 1.e-9, f"Node coordinates differ at {tag}")
        if tag in fixed:
            _require(sorted(ops.getFixedDOFs(tag)) == fixed[tag], f"Check fixed DOFs at {tag}")
        if tag in slaves:
            _require(list(ops.getRetainedNodes(tag)) == [slaves[tag]], f"Wrong diaphragm master at {tag}")
            _require(sorted(ops.getConstrainedDOFs(tag)) == [1, 2, 6], f"Check diaphragm DOFs at {tag}")
        role = ("master" if tag in masters else "support" if tag in fixed else
                "wall return" if tag in extra else "coupling beam" if tag in beam_nodes else "diaphragm" if tag in slaves else "structural")
        nodes.append(dict(node=tag, x_m=xyz[0], y_m=xyz[1], z_m=xyz[2], role=role,
                          source_master=slaves.get(tag, ""), fixed=" ".join(map(str, fixed.get(tag, [])))))

    inventory = {}
    for i, frame in enumerate(model["frames"], FRAME_SOLVER_TAG_BASE):
        if str(frame["object"]) not in hosts:
            inventory[i] = (frame["category"], frame["object"], frame["nodes"])
    i = FRAME_SOLVER_TAG_BASE + len(model["frames"])
    for shell in model["shells"]:
        if beams and str(shell["object"]) in beams["plan"]:
            i += beams["keeps_shell_tags"]
            continue
        inventory[i] = (shell["category"], shell["object"], shell["nodes"])
        i += 1
    for split in plan.get("splits", []):
        group, source, parent = inventory.pop(split["parent"])
        _require(parent == split["parent_nodes"], "Incorrect shell parent")
        for tag, child in split["children"]:
            _require(tag not in inventory, f"Duplicate split {tag}")
            inventory[tag] = (group, source, child)
    for link in plan.get("connectors", []):
        _require(link["tag"] not in inventory, "Duplicate wall connector")
        inventory[link["tag"]] = (link["kind"], "", link["nodes"])
    for part in beams["elements"] if beams else ():
        _require(part["tag"] not in inventory, "Duplicate coupling beam element")
        inventory[part["tag"]] = (COUPLING_BEAM_FAMILY[part["category"]], part["object"], part["nodes"])
    actual = sorted(ops.getEleTags())
    _require(set(actual) == inventory.keys(), "OpenSees element inventory changed")
    rows, adjacent = [], {n: set() for n in expected}
    for tag in actual:
        group, source, original = inventory[tag]
        conn, kind = list(ops.eleNodes(tag)), ops.eleType(tag)
        _require(conn == original and len(set(conn)) == len(conn) and set(conn) <= expected.keys(),
                 f"OpenSees connectivity differs at {tag}")
        if group in ("wall-slab", "wall-corner", "COUPLING BEAM TIE"):
            _require(kind == "ASDEmbeddedNodeElement", f"Unexpected connector type at {tag}")
        elif len(conn) == 4:
            _require(kind == "ShellMITC4", f"Unexpected shell type at {tag}")
        elif group == "COUPLING BEAM SPRING":
            _require(kind == "ZeroLength", f"Unexpected spring type at {tag}")
        else:
            _require(len(conn) == 2 and kind in ("ElasticBeam3d", "ElasticTimoshenkoBeam3d", "ForceBeamColumn3d"),
                     f"Unexpected frame type at {tag}")
        for n in conn:
            adjacent[n].update(conn)
        rows.append(dict(element=tag, opensees_type=kind, family=group, source=source,
                         **{f"node_{k+1}": conn[k] if k < len(conn) else "" for k in range(5)}))
    # Count paths through actual structural elements, excluding the rigid-floor ties.
    reached, stack = set(supports), list(supports)
    while stack:
        more = adjacent[stack.pop()] - reached
        reached.update(more)
        stack.extend(more)
    missing = expected.keys() - masters.keys() - reached
    _require(not missing, f"Nodes without a path to a support: {sorted(missing)[:10]}")
    return nodes, rows


def _write(path, rows):
    with path.open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _viewer(out, name, nodes, elements):
    """Keep the offline plot and the CSV exports on the same solver readback.

    [REF docs/source/components/model/linear_domain.py.md]
    """
    data = [{n["node"]: [n["x_m"], n["y_m"], n["z_m"], n["role"], n["source_master"]] for n in nodes},
            [[e["element"], e["family"], e["opensees_type"], e["source"],
              [e[f"node_{j}"] for j in range(1, 6) if e[f"node_{j}"] != ""]] for e in elements]]
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    page = """<!doctype html><html lang="en"><meta charset="utf-8"><title>LAYOUT · OpenSees mesh</title>
<style>
body{font:16px/1.5 system-ui;color:#18354c;max-width:1300px;margin:2% auto;padding:0 20px}
h1{font-size:1.55rem;margin:.4em 0}a{color:#006451}select,input,button{font:inherit;padding:.25em}
input{width:8em}label,button{display:inline-block;margin:4px}output{display:block;min-height:3em}
canvas{width:100%;height:60vh;background:#f2f7f9;touch-action:none;cursor:grab}span{margin-right:16px}
</style>
<a href="Mesh.html">All layouts</a> · <a href="LAYOUT_Nodes.csv">Nodes</a> · <a href="LAYOUT_Elements.csv">Elements</a>
<h1>LAYOUT · OpenSees mesh</h1>
<label>Storey <select id="level"><option value="">All</option></select></label>
<label>Family <select id="family"><option value="">All</option></select></label>
<label>View <select id="view"><option>3D</option><option>XY</option><option>XZ</option><option>YZ</option></select></label>
<form style="display:inline"><label><select aria-label="Tag type" id="type"><option>Node</option><option>Element</option></select>
<input id="tag" type="number" min="1" placeholder="Solver tag" required></label><button>Locate</button></form>
<button id="reset">Reset</button>
<output aria-live="polite"></output>
<canvas aria-label="OpenSees wireframe. Drag to rotate in 3D. Use the tag search to select a joint or member."></canvas>
<div id="key"></div>
<p>Drag in 3D to rotate. Storeys include their bounding planes. Locate shows one element or all elements touching a node.
Connector rays show participating nodes only. The linear model excludes damper hosts and gives no viscous damping credit.</p>
<script>
const [points,members]=PAYLOAD;
const get=id=>document.getElementById(id), level=get('level'), family=get('family'), view=get('view');
const out=document.querySelector('output'), canvas=document.querySelector('canvas'), ctx=canvas.getContext('2d');
const colors={'BEAM':'#416580','COLUMN':'#142c55','BRACE':'#af3d15','FLOOR':'#7793a6',
              'SHEAR WALL':'#047362','wall-corner':'#8448aa','wall-slab':'#ae6102','COUPLING BEAM':'#c2187a',
              'COUPLING BEAM LINK':'#d58ab3','COUPLING BEAM TIE':'#d58ab3','COUPLING BEAM SPRING':'#c2187a'};
const heights=[...new Set(Object.values(points).filter(p=>p[3]==='master').map(p=>p[2]))].sort((a,b)=>a-b);
heights.forEach((z,i)=>level.add(new Option((i+1)+' · '+z.toFixed(2)+' m',i+1)));
for(const key of new Set(members.map(e=>e[1]))){
 family.add(new Option(key,key));
 const s=document.createElement('span'); s.textContent='━ '+key; s.style.color=colors[key]||'#112233'; get('key').append(s);
}
let yaw=-.65, pitch=.34, selected=null, visible=[], ids=[], drag=null;
function draw(){
 const w=canvas.clientWidth,h=canvas.clientHeight,r=window.devicePixelRatio||1;
 canvas.width=w*r;canvas.height=h*r;ctx.scale(r,r);
 const a=view.value==='3D'?yaw:view.value==='YZ'?Math.PI/2:0;
 const b=view.value==='3D'?pitch:view.value==='XY'?Math.PI/2:0;
 const uv=new Map();let u0=Infinity,v0=Infinity,u1=-Infinity,v1=-Infinity;
 for(const n of ids){
  const [x,y,z]=points[n],u=x*Math.cos(a)+y*Math.sin(a),v=z*Math.cos(b)+(y*Math.cos(a)-x*Math.sin(a))*Math.sin(b);
  u0=Math.min(u0,u);u1=Math.max(u1,u);v0=Math.min(v0,v);v1=Math.max(v1,v);uv.set(n,[u,v]);
 }
 const scale=Math.min((w-42)/Math.max(.1,u1-u0),(h-42)/Math.max(.1,v1-v0));
 for(const p of uv.values()){p[0]=w/2+(p[0]-(u0+u1)/2)*scale;p[1]=h/2-(p[1]-(v0+v1)/2)*scale}
 for(const [,group,kind,,nn] of visible){
  ctx.beginPath();ctx.moveTo(...uv.get(nn[0]));
  for(const n of nn.slice(1)){
   ctx.lineTo(...uv.get(n));if(kind==='ASDEmbeddedNodeElement')ctx.moveTo(...uv.get(nn[0]));
  }
  if(kind==='ShellMITC4')ctx.closePath();
  ctx.strokeStyle=colors[group]||'#112233';ctx.lineWidth=selected?2:group==='BRACE'?2.4:.8;
  ctx.globalAlpha=selected||family.value||level.value||group==='BRACE'?1:.46;ctx.stroke();
 }
 ctx.globalAlpha=1;
 for(const [n,[x,y]] of uv){
  if(!selected && points[n][3]!=='support')continue;
  ctx.fillStyle=n===selected?.node?'#c43f12':'#172e49';ctx.beginPath();ctx.arc(x,y,selected?4:2,0,Math.PI*2);ctx.fill();
  if(selected){ctx.font='13px system-ui';ctx.fillText(n,Math.min(x+5,w-56),y-6)}
 }
}
function update(){
 const i=Number(level.value),lo=(heights[i-2]??-Infinity)-1e-7,hi=heights[i-1]+1e-7;
 visible=members.filter(([id,f,,,nn])=>selected?
   (selected.node?nn.includes(selected.node):id===selected.element):
   ((!family.value||family.value===f)&&(!i||nn.every(n=>points[n][2]>=lo&&points[n][2]<=hi))));
 ids=new Set(visible.flatMap(e=>e[4]));
 if(selected?.node&&points[selected.node])ids.add(selected.node);
 let message=visible.length+' elements · '+ids.size+' nodes in view';
 if(selected?.node&&ids.size){
  const p=points[selected.node];message='Node '+selected.node+' · ('+p.slice(0,3).join(', ')+') m · '+p[3]+
    (p[4]?' · master '+p[4]:'')+' · connected elements '+(visible.map(e=>e[0]).join(', ')||'none');
 }else if(selected?.element&&visible.length){
  const [id,f,k,source,nn]=visible[0];message='Element '+id+' · '+f+' · '+k+' · nodes '+nn.join(' → ')+(source?' · source '+source:'');
 }else if(selected){message='Tag absent from this linear domain.'}
 out.textContent=message;draw();
}
document.querySelector('form').onsubmit=e=>{
 e.preventDefault();level.value=family.value='';selected={[get('type').value.toLowerCase()]:Number(get('tag').value)};update();
};
level.onchange=family.onchange=()=>{selected=null;update()};
view.onchange=draw;
get('reset').onclick=()=>{level.value=family.value=get('tag').value='';view.value='3D';selected=null;yaw=-.65;pitch=.34;update()};
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,yaw,pitch]};
canvas.onlostpointercapture=()=>drag=null;
canvas.onpointermove=e=>{
 if(!drag||view.value!=='3D')return;
 yaw=drag[2]+(e.clientX-drag[0])*.01;pitch=Math.max(-1.57,Math.min(1.57,drag[3]+(e.clientY-drag[1])*.01));draw();
};
window.onresize=draw;update();
</script></html>"""
    (out / f"{name}.html").write_text(page.replace("LAYOUT", escape(name)).replace("PAYLOAD", payload), encoding="utf-8")


def _native_body(lines, patterns):
    """Keep long numeric tables readable without compiling 40,000 individual load statements."""
    from itertools import groupby
    for op, group in groupby(lines, key=lambda line: line.partition("(")[0]):
        calls = list(group)
        if op in {"ops.node", "ops.mass", "ops.load"} and len(calls) > 30:
            yield "    for row in json.loads('''["
            for i, call in enumerate(calls):
                yield "        [" + call[len(op)+1:-1] + ("]," if i+1 < len(calls) else "]")
            yield "    ]'''):"
            yield f"        {op}(*row)"
        else:
            for call in calls:
                if op == "ops.pattern":
                    tag = int(call.split(",")[1])
                    yield f"    # {patterns[tag]!r} (nodal forces and moments)"
                yield "    " + call


def _write_tcl(path, blocks, builds, devices, info):
    """Tcl Plain patterns own their load blocks. Accept only the flat tokens used by these elastic domains.
    [REF docs/source/components/model/linear_domain.py.md]
    """
    import re
    safe = re.compile(r"ops\.([A-Za-z0-9]+)\(([A-Za-z0-9_., '+-]*)\)")
    def command(line):
        match = safe.fullmatch(line)
        _require(match, "Unexpected Tcl model argument")
        return match[1] + " " + match[2].replace("'", "").replace(",", "")

    with path.open("x", encoding="utf-8", newline="\n") as stream:
        def emit(line):
            print(line, file=stream)

        emit(f"# {info['layout']} | kN, m, s | elastic structure | model SHA-256 {info.get('model_sha256', '')}")
        emit("# Before source, set modelCase to gravity, uls or sls and linearOnly to 1 to omit FVDs.")
        emit("# Builds a new domain, clearing any current model. No analysis.")
        emit("if {![info exists modelCase]} {set modelCase gravity}")
        emit("if {![info exists linearOnly]} {set linearOnly 0}")
        for lines, name in blocks.items():
            emit("proc " + name + " {} {")
            pattern = False
            for line in lines:
                if pattern and not line.startswith("ops.load("):
                    emit("    }")
                    pattern = False
                if line.startswith("ops.pattern("):
                    tag = int(line.split(",")[1])
                    emit("    # " + info["patterns"][tag])
                    emit("    " + command(line) + " {")
                    pattern = True
                else:
                    emit(("        " if pattern else "    ") + command(line))
            if pattern:
                emit("    }")
            emit("}")
        emit("switch -- $modelCase {")
        for key, (structure, loads) in builds.items():
            emit(f"    {key} {{{structure}; {loads}}}")
        emit('    default {error "Choose gravity, uls or sls"}')
        emit("}")
        if devices:
            emit("if {!$linearOnly} {")
            for line in devices:
                emit("    " + command(line))
            emit("}")
        emit('puts "Built ' + info["layout"] + ' $modelCase [llength [getNodeTags]] nodes [llength [getEleTags]] elements"')


def write_native(path, models, devices, info):
    """One portable Python file per layout. Only exact duplicate blocks are shared.
    [REF docs/source/components/model/linear_domain.py.md]
    """
    from pprint import pformat
    blocks, builds = {}, {}
    for key, commands in models.items():
        index = next(i for i, line in enumerate(commands) if line.startswith("ops.timeSeries("))
        builds[key] = tuple(blocks.setdefault(tuple(part), f"_{name}_{key}")
                            for name, part in (("structure", commands[:index]), ("loads", commands[index:])))
    _write_tcl(path.with_suffix(".tcl"), blocks, builds, devices, info)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        def emit(line=""):
            print(line, file=stream)

        emit('"""Direct OpenSeesPy model in kN, m, s. Building wipes the current domain.')
        emit('Elastic frame and shell structure with PDelta. No analysis or ground motion.')
        emit('Default installs reviewed FVD links where present. Use --linear for the host-free linear domain.')
        emit('Gravity applies full D + L. ULS and SLS select stiffness and seismic preload only.')
        emit('"""')
        emit("import json\nimport openseespy.opensees as ops\n")
        emit("MODEL = " + pformat(info, width=108))
        for lines, name in blocks.items():
            emit(f"\n\ndef {name}():")
            for line in _native_body(lines, info["patterns"]):
                emit(line)
        if devices:
            emit("\n\ndef _dampers():")
            for line in _native_body(devices, {}):
                emit(line)
        emit('\n\ndef build(case="gravity", *, linear=False):')
        emit('    """Build in the active Python process and return the tag map. Loads are not solved."""')
        emit('    choices = {')
        for key, (structure, loads) in builds.items():
            emit(f"        {key!r}: ({structure}, {loads}),")
        emit('    }')
        emit('    if case not in choices:')
        emit('        raise ValueError("Choose gravity, uls or sls")')
        emit('    structure, loads = choices[case]')
        emit('    structure()')
        emit('    loads()')
        if devices:
            emit('    if not linear:')
            emit('        _dampers()')
        emit('    return MODEL')
        emit("""
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("gravity", "uls", "sls"), default="gravity")
    parser.add_argument("--linear", action="store_true", help="omit FVD links for linear checks")
    args = parser.parse_args()
    build(args.case, linear=args.linear)
    print(MODEL["layout"], args.case, len(ops.getNodeTags()), "nodes,", len(ops.getEleTags()), "elements")
    for tag, name in MODEL["patterns"].items():
        print(tag, name, -sum(ops.getNodeLoadData(tag)[2::6]), "kN down")
""")


def _portable_model(ops, case, settings, hosts, snapshots, models, out):
    """Bind reviewed work points, then replay all three native builds before publication.
    [REF docs/source/components/model/linear_domain.py.md]
    """
    import runpy
    from components.model.direct_script import Script
    from components.model.lintel_beam_hinge import lintel_objects
    from components.nonlinear_time_history.damped_outrigger import install_devices, select_devices
    from components.sections.retained_fvd import selection
    from components.ui.studio_device_workflow import _receipt

    selected = selection(case)
    _require(selected and case.can_launch_analyses, "Select the retained R90 study with matching load audit")
    devices = select_devices(case, json.loads(_receipt(case).read_bytes())) if hosts else []
    _require(len(devices) == len(hosts) == int(selected["legs"]) and
             {str(row["source_frame"]) for row in devices} == set(hosts), "FVD assignment differs")
    nodes, elements = snapshots
    braces = {e["element"]: (e["node_1"], e["node_2"]) for e in elements if e["family"] == "BRACE"}
    _require(len(braces) == int(selected["braces"]), "Steel assignment differs")
    pins = {d["tag"]: (d["node_i"], d["node_j"]) for d in devices}
    _require(len(pins) == len(devices) and len({frozenset(p) for p in (*pins.values(), *braces.values())})
             == len(pins) + len(braces), "Duplicate or overlapping brace and FVD pins")
    headers = {str(k): [] for k in settings["core_trial"]["beam_shell_objects"]}
    register = lintel_objects()
    _require(set(headers) == set(register), "Coupling beam source objects differ")
    for e in elements:
        source = str(e["source"])
        if e["family"] in ("SHEAR WALL", "COUPLING BEAM") and source in headers:
            headers[source].append(e["element"])
    _require(all(headers.values()), "Missing coupling beam elements")
    info = dict(layout=case.root.name, model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                load_audit_sha256=selected["loads"], opensees=ops.version(),
                supports=sorted(PROJECT_PRIMARY_32), brace_pins=braces, dampers=devices,
                coupling_beams={k: dict(story=register[k]["story"], bay=register[k]["bay"], elements=v)
                                for k, v in headers.items()},
                patterns=dict(enumerate(case.payload["unfactored_patterns"], 700001)))
    _require(list(case.payload["gravity"]) == list(info["patterns"].values()), "Load pattern order differs")
    links = Script(ops).start()
    try:
        # Host members have already been omitted during linear assembly.
        install_devices(ops, case.payload, devices, "RETAIN")
    finally:
        links.stop()
    _require(not links.problems, str(links.problems))
    path = out / (case.root.name + ".py")
    with TemporaryDirectory(dir=out) as scratch:
        candidate = Path(scratch) / path.name
        write_native(candidate, models, links.lines, info)
        build = runpy.run_path(str(candidate))["build"]
        for key, original in models.items():
            replay = Script(ops).start()
            try:
                build(key, linear=True)
            finally:
                replay.stop()
            _require(not replay.problems and replay.lines == original, f"{key} changed during replay")
            _require(len(ops.getNodeTags()) == len(nodes) and len(ops.getEleTags()) == len(elements),
                     "Standalone domain count mismatch")
            for tag, name in info["patterns"].items():
                source = case.payload["unfactored_patterns" if key == "gravity" else "gravity"][name]
                tags, data = ops.getNodeLoadTags(tag), ops.getNodeLoadData(tag)
                _require(len(tags) == len(source) and len(data) == 6 * len(tags)
                         and all(list(data[i*6:i*6+6]) == source[str(n)] for i, n in enumerate(tags)),
                         f"{key} nodal loads differ for {name}")
            if pins:
                build(key)
                _require(len(ops.getEleTags()) == len(elements) + len(pins) and
                         all(tuple(ops.eleNodes(tag)) == ends and ops.eleType(tag) == "TwoNodeLink"
                             for tag, ends in pins.items()), "Installed FVD links differ")
        candidate.with_suffix(".tcl").rename(path.with_suffix(".tcl"))
        candidate.rename(path)
    print(f"Verified {path.name}: {len(braces)} steel, {len(devices)} FVD, {len(headers)} coupling beams", flush=True)


def inspect_layout(folder, out, *, scripts=False):
    """Rebuild three unloaded domains. No response or acceptance is inferred.

    [REF docs/source/components/model/linear_domain.py.md]
    """
    import openseespy.opensees as ops
    from components.model.assembly import build_complete_model
    from components.model.damper_hosts import require_hosts
    from components.model.elastic_wall_edges import plan_for_model
    from components.nonlinear_time_history.source_model_handoff import source_file_fingerprints, stage_existing_model_sources
    from components.ui.opensees_studio_case import load_case

    case = load_case(folder)
    settings = json.loads(case.config_path.read_bytes())
    layout = settings["outrigger_layout"]
    _require(layout["variant"] == folder.name, f"Wrong layout in {folder}")
    hosts = require_hosts(folder, model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                          layout=layout)["frames"]
    _require(len(hosts) == {"M2": 20, "M4": 20, "M6": 40}.get(folder.name, 0), "Unexpected FVD hosts")
    plan = settings.get("elastic_wall_edge_plan")
    if plan:
        plan = plan_for_model(plan, case.payload, layout)
    from components.model.lintel_beam_hinge import coupling_beam_parts
    beams = coupling_beam_parts(case.payload, settings)
    profiles = (("GRAVITY_1.0D_1.0L", "ULS"), ("SEISMIC_SOURCE", "ULS"), ("SEISMIC_SOURCE", "SLS"))
    variables = dict(OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
                     OPENSEES_GRAVITY_GUI_MODE="", OPENSEES_GRAVITY_PROFILE="")
    before = {k: os.environ.get(k) for k in variables}
    from components.model.direct_script import Script
    models = {}
    snapshots = None
    try:
        with TemporaryDirectory(prefix="mesh-") as tmp:
            local = Path(tmp) / "model"
            stage_existing_model_sources(folder, local, expected_fingerprints=source_file_fingerprints(folder))
            os.environ.update(variables)
            for profile, state in profiles:
                os.environ["OPENSEES_GRAVITY_PROFILE"] = profile
                recorder = Script(ops).start() if scripts else None
                try:
                    built = build_complete_model(local, mode="elastic", preload=False, limit_state=state, damper_hosts=hosts)
                finally:
                    if recorder:
                        recorder.stop()
                if recorder:
                    _require(not recorder.problems and not built["fvd_parameters"] and
                             built["geometric_transformation"] == "PDelta", "Unexpected native command or device")
                    key = state.lower() if profile == "SEISMIC_SOURCE" else "gravity"
                    models[key] = recorder.lines
                require_runtime_support_case("PHYSICAL_32", built)
                current = read_domain(ops, case.payload, plan or {}, hosts, PROJECT_PRIMARY_32, beams)
                _require(snapshots is None or snapshots == current, f"Mesh differs for {profile} {state}")
                snapshots = current
            if scripts:
                _portable_model(ops, case, settings, hosts, snapshots, models, out)
    finally:
        ops.wipe()
        for key, value in before.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    nodes, elements = snapshots
    _write(out / f"{folder.name}_Nodes.csv", nodes)
    _write(out / f"{folder.name}_Elements.csv", elements)
    _viewer(out, folder.name, nodes, elements)
    counts = Counter(e["opensees_type"] for e in elements)
    return dict(layout=folder.name, opensees=ops.version(), nodes=len(nodes), elements=len(elements),
                frames=sum(e["node_3"] == "" for e in elements), shells=counts["ShellMITC4"],
                connectors=counts["ASDEmbeddedNodeElement"], omitted_hosts=len(hosts), supports=len(PROJECT_PRIMARY_32),
                model=case.model_sha256, config=case.config_sha256)


def verified_script(case):
    """Locate an intact export for this exact configuration without executing it.
    [REF docs/source/components/model/linear_domain.py.md]
    """
    from components.shared.file_hashing import sha256_file
    from components.sections.retained_fvd import selection

    if not selection(case):
        return None
    for index in sorted((case.root.parent / "OpenSees_Python").glob("*/Domains.csv"), reverse=True):
        with index.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        if len(rows) != 7:
            continue
        for row in rows:
            if (row["layout"], row["model"], row["config"]) == (case.root.name, case.model_sha256, case.config_sha256):
                script = index.parent / (case.root.name + ".py")
                tcl = script.with_suffix(".tcl")
                if (script.is_file() and sha256_file(script) == row["script_sha256"]
                        and tcl.is_file() and sha256_file(tcl) == row.get("tcl_sha256")):
                    return script
    return None


def main(argv=None):
    """[REF docs/source/components/model/linear_domain.py.md]"""
    from components.model.outrigger_layout import PRESETS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layouts", type=Path)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--scripts", action="store_true", help="Write standalone R90 Python and Tcl files and verify the Python replay")
    args = parser.parse_args(argv)
    root = args.layouts.resolve()
    out = root / ("OpenSees_Python" if args.scripts else "OpenSees_mesh") / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    results = [inspect_layout(root / name, out, scripts=args.scripts) for name in PRESETS]
    page = out / "Mesh.html"
    cols = list(results[0])[:-2]
    if args.scripts:
        from components.shared.file_hashing import sha256_file
        for result in results:
            result["script_sha256"] = sha256_file(out / (result["layout"] + ".py"))
            result["tcl_sha256"] = sha256_file(out / (result["layout"] + ".tcl"))
    rows = []
    for r in results:
        name = r["layout"]
        cells = "".join(f"<td>{escape(str(r[k]))}</td>" for k in cols)
        links = "".join(f'<td><a href="{name}_{k}.csv">{k}</a></td>' for k in ("Nodes", "Elements"))
        if args.scripts:
            links += f' <a href="{name}.py" download>Python</a> <a href="{name}.tcl" download>Tcl</a>'
        rows.append(f'<tr>{cells}{links}<td><a href="{name}.html">Inspect {name}</a></td></tr>')
    heading = "".join(f"<th>{k.replace('_', ' ')}</th>" for k in cols)
    instructions = """<h2>Standalone OpenSeesPy and Tcl</h2>
<p>In OpenSees Tcl, run <code>source M6.tcl</code>. Set <code>modelCase</code> and <code>linearOnly</code> first to change the defaults. Both scripts wipe the current domain.</p>
<p>Each Python file includes its own nodes, mesh, opening headers, supports and five load patterns.
Use <code>python M6.py</code> to build M6 with dampers or
<code>python M6.py --case uls --linear</code> for the ULS linear domain.
The element totals below exclude FVD links. The omitted host count gives the number of FVDs added by default.
These commands build the domain only. Import the file and call <code>build()</code> before your solver commands.</p>""" if args.scripts else ""
    page.write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>OpenSees mesh</title>
<style>body{{font:16px/1.6 system-ui;color:#19354b;max-width:1100px;margin:4% auto}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:.55em;text-align:right}}
th{{background:#19354b;color:white}}tr:nth-child(even){{background:#eaf3f3}}a{{color:#076859}}</style>
<h1>OpenSees mesh by layout</h1><p>Gravity, ULS and SLS builds matched the converted data and reviewed wall-edge plan.
Every structural node has a path to a physical support through elements. Diaphragm masters are counted separately from supports.</p>
{instructions}
<table><thead><tr>{heading}<th colspan="2">Solver tags</th><th>3D view</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<p><a href="Domains.csv">Model and configuration hashes</a>. The node coordinates are in metres.
Element nodes appear in OpenSees order. These are unloaded builds. Check stiffness, forces, stability and design separately.</p></html>""",
                    encoding="utf-8")
    _write(out / "Domains.csv", results)
    print(page, flush=True)
    if args.open:
        import webbrowser
        webbrowser.open(page.as_uri())


if __name__ == "__main__":
    main()
