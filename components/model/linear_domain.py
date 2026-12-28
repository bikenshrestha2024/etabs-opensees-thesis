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
from components.nonlinear_time_history import wall_steel_plates
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
from components.shared.shell_actions import ELASTIC_SHELLS


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def read_domain(ops, model, plan, hosts, supports, *, beams=False):
    """Compare the source plus the replay plan with the actual OpenSees domain.

    [REF https://openseespydoc.readthedocs.io/en/latest/src/outputcmds.html]
    [REF docs/source/components/model/linear_domain.py.md]
    """
    expected = {int(k): xyz for k, xyz in model["nodes"].items()}
    masters = {g["master_tag"]: g["master_xyz"] for g in model["diaphragms"]}
    slaves = {n: g["master_tag"] for g in model["diaphragms"] for n in g["slave_node_tags"]}
    _require(len(slaves) == sum(len(g["slave_node_tags"]) for g in model["diaphragms"]),
             "Repeated diaphragm assignment")
    extra = {int(k): xyz for k, xyz in plan.get("new_nodes", {}).items()}
    beam_nodes, beam_members, headers = {}, {}, set()
    if beams:
        from components.model.r90_line_beams import line_inventory
        beam_nodes, beam_members, headers = line_inventory(model, plan)
        _require(not extra.keys() & beam_nodes.keys(), "Duplicate beam and wall node")
        extra.update(beam_nodes)
    fixed = {n: [1, 2, 3, 4, 5, 6] for n in supports}
    fixed.update({n: [3, 4, 5] for n in masters})
    _require(len(expected | masters | extra) == len(expected) + len(masters) + len(extra), "Duplicate node")
    expected.update(masters)
    expected.update(extra)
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
                "coupling" if tag in beam_nodes else "wall return" if tag in extra else "diaphragm" if tag in slaves else "structural")
        nodes.append(dict(node=tag, x_m=xyz[0], y_m=xyz[1], z_m=xyz[2], role=role,
                          source_master=slaves.get(tag, ""), fixed=" ".join(map(str, fixed.get(tag, [])))))

    inventory = {}
    for i, frame in enumerate(model["frames"], FRAME_SOLVER_TAG_BASE):
        if str(frame["object"]) not in hosts:
            inventory[i] = (frame["category"], frame["object"], frame["nodes"])
    for i, shell in enumerate(model["shells"], FRAME_SOLVER_TAG_BASE + len(model["frames"])):
        if shell["category"] == "SHEAR WALL" and str(shell["object"]) in headers:
            continue
        inventory[i] = (shell["category"], shell["object"], shell["nodes"])
    for split in plan.get("splits", []):
        group, source, parent = inventory.pop(split["parent"])
        _require(parent == split["parent_nodes"], "Incorrect shell parent")
        for tag, child in split["children"]:
            _require(tag not in inventory, f"Duplicate split {tag}")
            inventory[tag] = (group, source, child)
    parts = wall_steel_plates.wall_parts(model, plan)
    for tag, (index, wall) in wall_steel_plates.elastic_members(model["shells"], parts).items():
        _require(tag not in inventory, f"Duplicate plate {tag}")
        inventory[tag] = (wall_steel_plates.GROUP, model["shells"][index]["object"], inventory[wall][2])
    for link in plan.get("connectors", []):
        _require(link["tag"] not in inventory, "Duplicate wall connector")
        inventory[link["tag"]] = (link["kind"], "", link["nodes"])
    _require(not inventory.keys() & beam_members.keys(), "Duplicate coupling element")
    inventory.update(beam_members)
    actual = sorted(ops.getEleTags())
    _require(set(actual) == inventory.keys(), "OpenSees element inventory changed")
    rows, adjacent = [], {n: set() for n in expected}
    for tag in actual:
        group, source, original = inventory[tag]
        conn, kind = list(ops.eleNodes(tag)), ops.eleType(tag)
        _require(conn == original and len(set(conn)) == len(conn) and set(conn) <= expected.keys(),
                 f"OpenSees connectivity differs at {tag}")
        if tag in beam_members:
            kind_for = {"COUPLING BEAM": "ElasticTimoshenkoBeam3d", "elastic joint": "ZeroLength",
                        "jamb tie": "ASDEmbeddedNodeElement", "transfer arm": "ElasticBeam3d"}
            _require(kind == kind_for[group], f"Unexpected coupling element at {tag}")
        elif group in ("wall-slab", "wall-corner"):
            _require(kind == "ASDEmbeddedNodeElement", f"Unexpected connector type at {tag}")
        elif len(conn) == 4:
            _require(kind in ELASTIC_SHELLS, f"Unexpected shell type at {tag}")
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
              'COUPLING BEAM':'#cb5300','SHEAR WALL':'#047362','wall-corner':'#8448aa','wall-slab':'#ae6102'};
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
  if(kind.startsWith('Shell'))ctx.closePath();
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


def floor_weights(stories):
    """Seismic weight of every floor in kN from the rows of the saved story table.

    [REF NBC105-2025 §5.2 Table 5-1, printed p. 30; docs/source/components/model/portable_linear.py.md]
    """
    from components.nbc105.constants import NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as SHARE

    parts = dict(dead="dead_load_kN", other_live="other_live_load_kN", storage_live="storage_live_load_kN")
    return [sum(SHARE[k] * float(v[name]) for k, name in parts.items()) for v in stories]


def _plated_reference(case, state, weights_path):
    """Use matching first-order site and weight ledgers before any standalone response exists.
    [REF docs/validation/P28_LINEAR.md] Never borrow the older unplated response.
    """
    from components.shared.file_hashing import sha256_file
    from components.nbc105.linear_combination_schedule import FOUNDATION_RECEIPT
    from components.sections import retained_fvd

    # The current building or a pinned older one. The ledger below must carry the same model, settings and weights.
    _require(retained_fvd.study_layout(case), "Unverified plated study")
    ledger = sha256_file(weights_path)
    sources = case.root / "03_ESM" / "RUNS" / ("LINEAR_FOUNDATION_" + state)
    for file in sorted(sources.glob("*/*/02_RESULTS/" + FOUNDATION_RECEIPT), reverse=True):
        data = json.loads(file.read_bytes())
        if (data["model_sha256"] == case.model_sha256 and data["config_sha256"] == case.config_sha256
                and data["story_weight_sha256"] == ledger and data["method"] == "ESM"
                and data["limit_state"] == state and data.get("coupling_beam_basis") == "TBI"
                and len(set(data["physical_supports"])) == 32):
            x, y = (data["esm_axes"][a]["seismic_weight_kN"] for a in "XY")
            _require(abs(x-y) < .001, "Inconsistent weight by direction")
            return data["site"], x
    raise ValueError(f"No matched {state} plated source ledger for {case.root.name}")


def analysis_inputs(case, settings):
    """Freeze only source inputs. The portable runtime recomputes all responses.
    [REF docs/source/components/model/portable_linear.py.md]
    """
    from components.equivalent_static.code_basis import NBC105_LOAD_FACTORS
    from components.nbc105.clause_05_dynamic_characteristics import DRIFT_LIMITS
    from components.nbc105.esm_drift_pdelta import read_story_csv, build_schedule, initial_rows
    from components.nbc105.linear_combination_schedule import _patterns
    from components.model.r90_workflow import linear_reference
    from components.model.outrigger_storey_sweep import SYSTEM
    from components.model.run_all_checks import study_wall_areas
    from components.shared.file_hashing import sha256_file
    path = case.root / "NBC105_ESM_Story_Weights_Assembled_V118.csv"
    stories = sorted(read_story_csv(path), key=lambda row: float(row["height_m"]))
    groups = sorted(case.payload["diaphragms"], key=lambda g: g["master_xyz"][2])
    z = [float(v["height_m"]) for v in stories]
    masters = [int(row["master_node_tag"]) for row in stories]
    weights = floor_weights(stories)
    _require(len(z) == len(groups) == 25 and case.payload["base_z_m"] == 0 and math.isclose(z[-1], 95), "R90 elevations")
    for tag, height, g in zip(masters, z, groups):
        _require(g["master_tag"] == tag and math.dist(g["master_xyz"], [12, 9, height]) < 1.e-7, "Floor identity")
        points = [case.payload["nodes"][str(n)] for n in g["slave_node_tags"]]
        _require([(min(p[i] for p in points), max(p[i] for p in points)) for i in (0, 1)] ==
                 [(-6, 30), (0, 18)], "Plan bounds")
    schedule = {}
    for state in ("ULS", "SLS"):
        if any(s["properties"].get("steel_plate_m") for s in case.payload["shells"]):
            site, weight = _plated_reference(case, state, path)
        else:
            saved = linear_reference(case, state)
            site, weight = saved["site"], saved["scaling"]["X_E0"]["weight_kN"]
        _require(all(site[k] == SYSTEM[k] for k in ("soil", "Z", "I", "rmu", "omegau", "omegas"))
                 and abs(sum(weights)-weight) < .001, "Site or weight mismatch")
        rows = [v for v in build_schedule(case.payload, settings, method="ESM", state=state, zoning=SYSTEM["Z"])
                if v["status"] == "REQUIRES_RESPONSE_BASIS"]
        _require(len(rows) == (16 if state == "ULS" else 8), "Incomplete earthquake schedule")
        if state == "ULS":
            rows.extend(initial_rows(_patterns(case.payload["unfactored_patterns"], settings, {})))
        cases = schedule[state.lower()] = []
        for row in rows:
            a, b = row["Ex_factor"], row["Ey_factor"]
            axis = "X" if a else "Y"
            ecc = {"Eplus": 1, "Eminus": -1}[row[axis+"_eccentricity"]]
            factors = row["load_pattern_factors"]
            dead = {v for k, v in factors.items() if k != "Live"}
            _require(len(dead) == 1 and bool(a) != bool(b), "Unsupported static case")
            cases.append([row["case"], axis, a or b, ecc, dead.pop(), factors.get("Live", 0.)])
    vertical = {k: -sum(v[2] for v in loads.values()) for k, loads in case.payload["unfactored_patterns"].items()}
    areas = study_wall_areas(settings)
    _require(areas, "Missing core wall areas")
    return dict(fullWeight=sum(vertical.values()), liveWeight=vertical["Live"],
                preloadWeight=case.payload["total_downward_load_kN"], masters=masters, z=z, weights=weights, width=[18., 36.], schedule=schedule,
                aw=[areas[k] for k in "XY"], driftLimit={k.lower(): v for k, v in DRIFT_LIMITS.items()},
                strengthGravity=[NBC105_LOAD_FACTORS["strength_gravity"][k] for k in ("DL", "LL")], weights_sha256=sha256_file(path))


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


def _write_tcl(path, blocks, builds, devices, info, analysis):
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
        emit("# Builds a new domain, clearing any current model. Use --run all for linear analysis.")
        emit("if {![info exists modelCase]} {set modelCase gravity}")
        emit("if {![info exists linearOnly]} {set linearOnly 0}")
        for lines, name in blocks.items():
            args = "{first 0}" if name.startswith("_structure") else "{dead 1.} {live 1.}"
            emit("proc " + name + " {" + args + "} {")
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
                    cmd = command(line).replace("geomTransf PDelta ", 'geomTransf [expr {$first ? "Linear" : "PDelta"}] ')
                    if name == "_loads_gravity" and cmd.startswith("timeSeries Linear "):
                        tag = int(cmd.split()[2])
                        cmd += " -factor " + ("$live" if info["patterns"][tag] == "Live" else "$dead")
                    emit(("        " if pattern else "    ") + cmd)
            if pattern:
                emit("    }")
            emit("}")
        if analysis:
            emit('if {[info exists argv] && [lindex $argv 0] eq "--run"} {')
            def values(key, data):
                emit("set " + key + " {" + " ".join(map(str, data)) + "}")
            for key in ("fullWeight", "liveWeight", "preloadWeight"):
                values(key, [float(analysis[key])])
            for key, src in zip(("masters", "weights", "widths", "elevations", "areas"),
                                ("masters", "weights", "width", "z", "aw")):
                values(key, analysis[src])
            values("strengthGravity", analysis["strengthGravity"])
            values("driftLimit", [f"{k} {v}" for k, v in analysis["driftLimit"].items()])
            values("supports", info["supports"])
            for i, key in enumerate(("structures", "loads")):
                values(key, [f"{k} {v[i]}" for k, v in builds.items()])
            for state, cases in analysis["schedule"].items():
                tokens = [" ".join(map(str, row)) for row in cases]
                _require(all(re.fullmatch(r"[ A-Za-z0-9_.+-]+", row) for row in tokens), "Tcl load case")
                values("cases", ["{" + row + "}" for row in tokens])
                emit("dict set schedule " + state + " $cases")
            emit(Path(__file__).with_name("portable_linear.tcl").read_text(encoding="utf8"))
            emit("run95 [lindex $argv 1]")
            emit("exit 0")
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


def write_native(path, models, devices, info, *, analysis=None):
    """One portable Python file per layout. Only exact duplicate blocks are shared.
    [REF docs/source/components/model/linear_domain.py.md]
    """
    from pprint import pformat
    blocks, builds = {}, {}
    for key, commands in models.items():
        index = next(i for i, line in enumerate(commands) if line.startswith("ops.timeSeries("))
        builds[key] = tuple(blocks.setdefault(tuple(part), f"_{name}_{key}")
                            for name, part in (("structure", commands[:index]), ("loads", commands[index:])))
    _write_tcl(path.with_suffix(".tcl"), blocks, builds, devices, info, analysis)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        def emit(line=""):
            print(line, file=stream)

        emit('"""Direct OpenSeesPy model in kN, m, s. Building wipes the current domain.')
        emit('Elastic frame and shell structure with PDelta. Use --run all for linear analysis. No ground motion.')
        emit('Default installs reviewed FVD links where present. Use --linear for the host-free linear domain.')
        emit('Gravity applies full D + L. ULS and SLS select stiffness and seismic preload only.')
        emit('"""')
        emit("import json\nimport openseespy.opensees as ops\n")
        emit("MODEL = " + pformat(info, width=108))
        for lines, name in blocks.items():
            args = "first=False" if name.startswith("_structure") else ""
            emit(f"\n\ndef {name}({args}):")
            for line in _native_body(lines, info["patterns"]):
                emit(line.replace("ops.geomTransf('PDelta',", "ops.geomTransf('Linear' if first else 'PDelta',"))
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
        if analysis:
            emit("STRUCTURES = {" + ", ".join(f"{k!r}: {v[0]}" for k, v in builds.items()) + "}")
            emit("INPUT = " + pformat(analysis, width=108))
            source = Path(__file__)
            eigen = source.parents[1] / "shared/eigen_solver.py"
            emit(eigen.read_text(encoding="utf8").split("def solve_eigen(")[0])
            import re
            tags = set()
            for commands in models.values():
                for line in commands:
                    match = re.match(r"ops\.geomTransf\('PDelta',\s*(\d+),", line.strip())
                    if match:
                        if "-jntOffset" in line or "-consistent" in line:
                            raise ValueError("Unsupported PDelta offset or transformation option")
                        tags.add(int(match[1]))
            if tags and any("ops.eleLoad(" in line for cmd in models.values() for line in cmd):
                raise ValueError("Modal recovery requires nodally applied loads")
            emit("PDELTA_TAGS = set(" + repr(sorted(tags)) + ")")
            emit(source.with_name("portable_linear.py").read_text(encoding="utf8"))
        emit("""
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("gravity", "uls", "sls"), default="gravity")
    parser.add_argument("--linear", action="store_true", help="omit FVD links for linear checks")
    if "INPUT" in globals():
        parser.add_argument("--run", choices=("all", "gravity", "uls", "sls"))
    args = parser.parse_args()
    if getattr(args, "run", None):
        run_standalone(args.run)
        raise SystemExit(0)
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
    from components.sections.retained_fvd import study_layout
    from components.ui.studio_device_workflow import _receipt

    selected = study_layout(case)
    _require(selected and case.can_launch_analyses, "Select a study with the current common sections and matching load audit")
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
    beams = any(e["family"] == "COUPLING BEAM" for e in elements)
    for e in elements:
        source = str(e["source"])
        if e["family"] == ("COUPLING BEAM" if beams else "SHEAR WALL") and source in headers:
            headers[source].append(e["element"])
    _require(all(len(tags) == 2 for tags in headers.values()), "Incomplete coupling beam pairs")
    info = dict(layout=case.root.name, model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                load_audit_sha256=selected["loads"], opensees=ops.version(),
                supports=sorted(PROJECT_PRIMARY_32), brace_pins=braces, dampers=devices,
                coupling_shells={k: dict(story=register[k]["story"], bay=register[k]["bay"], elements=v)
                                 for k, v in headers.items()},
                patterns=dict(enumerate(case.payload["unfactored_patterns"], 700001)))
    if beams:
        info["coupling_beams"] = info.pop("coupling_shells")
        info["coupling_basis"] = "TBI elastic beam halves and elastic midspan joint"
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
        write_native(candidate, models, links.lines, info, analysis=analysis_inputs(case, settings))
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


def inspect_layout(folder, out, *, scripts=False, beams=None):
    """Rebuild three unloaded domains. No response or acceptance is inferred.

    ``beams`` left out: coupling beams as the elastic runs of this layout model them, beam elements by default.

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
    if beams is None:
        from components.model.lintel_beam_hinge import coupling_beam_basis
        beams = coupling_beam_basis(settings, "elastic", case.payload) == "TBI"
    profiles = (("GRAVITY_1.0D_1.0L", "ULS"), ("SEISMIC_SOURCE", "ULS"), ("SEISMIC_SOURCE", "SLS"))
    variables = dict(OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
                     OPENSEES_GRAVITY_GUI_MODE="", OPENSEES_GRAVITY_PROFILE="",
                     OPENSEES_LINTEL_BEAM_HINGE="TBI" if beams else "OFF")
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
                _require(built["lintel_basis"] == ("TBI" if beams else ""), "Wrong header representation")
                current = read_domain(ops, case.payload, plan or {}, hosts, PROJECT_PRIMARY_32, beams=beams)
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
                frames=sum(e["node_3"] == "" for e in elements), shells=sum(counts[k] for k in ELASTIC_SHELLS),
                connectors=counts["ASDEmbeddedNodeElement"], omitted_hosts=len(hosts), supports=len(PROJECT_PRIMARY_32),
                coupling="TBI" if beams else "shell",
                model=case.model_sha256, config=case.config_sha256)


def verified_script(case):
    """Locate an intact export for this exact configuration without executing it.
    [REF docs/source/components/model/linear_domain.py.md]
    """
    from components.shared.file_hashing import sha256_file
    from components.sections.retained_fvd import study_layout

    if case.root.name not in {f"M{i}" for i in range(7)} or not study_layout(case):
        return None
    for index in sorted((case.root.parent / "OpenSees_Python").glob("*/Domains.csv"), reverse=True):
        with index.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        if (len(rows) != 7 or {row["layout"] for row in rows} != {f"M{i}" for i in range(7)}
                or any(row.get("coupling") != "TBI" for row in rows)):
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
    parser.add_argument("--scripts", action="store_true", help="Write standalone Python and Tcl files and verify the Python replay")
    args = parser.parse_args(argv)
    root = args.layouts.resolve()
    out = root / ("OpenSees_Python" if args.scripts else "OpenSees_mesh") / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    results = [inspect_layout(root / name, out, scripts=args.scripts) for name in PRESETS]
    if args.scripts:
        from components.ui.studio_line_beams import write_pair
        from components.ui.opensees_studio_case import load_case
        for name in PRESETS:
            write_pair(load_case(root / name), out)
    publish_domains(out, results, args.scripts, args.open)


def publish_domains(out, results, scripts, open_index=False):
    """[REF docs/source/components/model/r90_line_beams.py.md]"""
    page = out / "Mesh.html"
    cols = list(results[0])[:-2]
    if scripts:
        from components.shared.file_hashing import sha256_file
        for result in results:
            result["script_sha256"] = sha256_file(out / (result["layout"] + ".py"))
            result["tcl_sha256"] = sha256_file(out / (result["layout"] + ".tcl"))
    rows = []
    for r in results:
        name = r["layout"]
        cells = "".join(f"<td>{escape(str(r[k]))}</td>" for k in cols)
        links = "".join(f'<td><a href="{name}_{k}.csv">{k}</a></td>' for k in ("Nodes", "Elements"))
        if scripts:
            links += (f'<td><a href="{name}.py" download>Python</a> · <a href="{name}.tcl" download>Tcl</a><br>'
                      f'<a href="Beam_{name}_OpenSeesPy.osmodel">Studio Py</a> · <a href="Beam_{name}_Tcl.ospj">Studio Tcl</a></td>')
        rows.append(f'<tr>{cells}{links}<td><a href="{name}.html">Inspect {name}</a></td></tr>')
    heading = "".join(f"<th>{k.replace('_', ' ')}</th>" for k in cols)
    instructions = """<h2>Standalone OpenSeesPy and Tcl · TBI coupling beams</h2>
<p>100 coupling beams use 200 shear-flexible halves with elastic centre joints. No overlapping header shells. The saved shell design reports do not apply to these runs. Studio files are geometry views. Open the companion .cmd from this folder for linked analysis.</p>
<p>In OpenSees Tcl, run <code>source M6.tcl</code>. Set <code>modelCase</code> and <code>linearOnly</code> first to change the defaults. Both scripts wipe the current domain.</p>
<p>Each Python file includes its own nodes, mesh, opening headers, supports and five load patterns.
Use <code>python M6.py</code> to build M6 with dampers or
<code>python M6.py --case uls --linear</code> for the ULS linear domain.
The element totals below exclude FVD links. The omitted host count gives the number of FVDs added by default.
Without --run these commands only build the model.</p>
<h2>Run the standalone linear checks</h2>
<p>In this folder use <code>python M6.py --run all</code> or <code>OpenSees M6.tcl --run all</code>.
Choose M0 through M6 and all, gravity, uls or sls. Each solve writes a new folder.
Python needs the project Conda runtime with PythonSparse, SciPy and threadpoolctl.
Native Tcl ARPACK solves 67 modes and uses the first 40 for mass and response. OpenSeesPy uses 40.</p>
<p>Full D + L gravity is separate from the seismic preload. ULS ESM is a comparison.
Check MRSM drift, mass and scaled forces. Completion alone does not establish design acceptance.</p>""" if scripts else ""
    page.write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>OpenSees mesh</title>
<style>body{{font:16px/1.6 system-ui;color:#19354b;max-width:1100px;margin:4% auto}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:.55em;text-align:right}}
th{{background:#19354b;color:white}}tr:nth-child(even){{background:#eaf3f3}}a{{color:#076859}}</style>
<h1>OpenSees mesh by layout</h1><p>Gravity, ULS and SLS builds matched the converted data and reviewed wall-edge plan.
Every structural node has a path to a physical support through elements. Diaphragm masters are counted separately from supports.</p>
{instructions}
<table><thead><tr>{heading}<th colspan="{3 if scripts else 2}">Solver tags and files</th><th>3D view</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<p><a href="Domains.csv">Model and configuration hashes</a>. The node coordinates are in metres.
Element nodes appear in OpenSees order. These are unloaded builds. Check stiffness, forces, stability and design separately.</p></html>""",
                    encoding="utf-8")
    _write(out / "Domains.csv", results)
    print(page, flush=True)
    if open_index:
        import webbrowser
        webbrowser.open(page.as_uri())


if __name__ == "__main__":
    main()
