"""Offline, simultaneous six-component end actions at the shared M6 corner.

[REF m6_end_transfer.py audit]
[REF m6_joint_checks.py JointActions.record]
"""

import argparse
import csv
import hashlib
import io
import json
import math
import re
import time
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

if __package__:
    from .m6_end_transfer import (
        FIELDS,
        axis,
        blocks,
        check_projection,
        need,
        projected,
        verify_steps,
    )
else:
    from m6_end_transfer import (
        FIELDS,
        axis,
        blocks,
        check_projection,
        need,
        projected,
        verify_steps,
    )

NODE = 2434
# Drawing order and label anchors for this corner. Geometry and forces come from the run.
LABELS = {
    "AREA:219": ("Floor", 143, 221),
    "AREA:220": ("Floor", 457, 221),
    "AREA:263": ("Floor", 300, 280),
    "FRAME:503": ("Beam", 165, 278),
    "FRAME:511": ("Beam", 435, 278),
    "AREA:16": ("Wall", 357, 138),
    "AREA:17": ("Wall", 362, 331),
    "AREA:557": ("Wall", 243, 138),
    "AREA:558": ("Wall", 238, 331),
    "FRAME:1320": ("FVD", 518, 61),
    "FRAME:1330": ("FVD", 82, 61),
}


def latest(root):
    active = json.loads((root / "SharedPair/Pair.json").read_bytes())
    result = {}
    for name in ("XY", "YX"):
        run = active[name]
        need(re.fullmatch(name + r"(?:_\d+)?", run), "Invalid attempt name")
        steps = [
            int(m[1])
            for p in (root / "End_Transfer").glob(run + "_*/Summary.json")
            if (m := re.fullmatch(run + r"_(\d{6})", p.parent.name))
        ]
        if steps:
            result[name] = (run, max(steps))
    return result


def verified_blocks(path, stop, manifest):
    seen = {}
    yield from blocks(path, stop, seen)
    need(seen[path.name] == manifest, f"Changed prefix digest for {path.name}")


def checked(path, digest):
    raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == digest, f"Changed digest for {path.name}")
    return raw


def geometry(folder, receipt):
    def load(name):
        return json.loads(checked(folder / name, receipt["inputs"][name]))

    data = load("model/OpenSees_Complete_Model_Data_V118.json")
    mapping = load("model/OpenSees_Complete_Element_Map_V118.json")
    scope = load("Native_Assembly_And_Gravity.json")["scope"]
    need(
        scope["orientation"] == folder.name[:2]
        and scope["layout"] == "M6"
        and scope["header_attachment"] == "SHARED_NODES",
        "Wrong shared run",
    )
    corners = {}
    count = Counter()
    for group, prefix in (("frames", "FRAME:"), ("shells", "AREA:")):
        for e in data[group]:
            source = prefix + e["object"]
            nodes = e["nodes"]
            if NODE in nodes:
                need(
                    source in LABELS and source not in corners,
                    "Unexpected incident source",
                )
                tag = mapping[source][count[source]]
                kind, x, y = LABELS[source]
                coords = [data["nodes"][str(n)] for n in nodes]
                if kind in ("Beam", "FVD"):
                    need(len(nodes) == 2 and nodes[0] == NODE, "Unexpected frame order")
                if kind == "FVD":
                    need(
                        receipt["device_channels"][str(tag)]["nodes"] == nodes,
                        "Wrong FVD end",
                    )
                corners[source] = {
                    "tag": tag,
                    "kind": kind,
                    "source": source,
                    "label": [x, y],
                    "nodes": nodes,
                    "xyz": coords,
                    "number": int(e["object"]),
                }
            count[source] += 1
    need(corners.keys() == LABELS.keys(), "Unexpected corner topology")
    return [corners[s] for s in LABELS]


def vector(row):
    return [float(row[k]) for k in FIELDS]


def actions(elements, rows, total):
    incident = [r for r in rows if int(r["node"]) == NODE]
    by_tag = {int(r["element"]): r for r in incident}
    need(
        len(incident) == len(by_tag) == 11
        and by_tag.keys() == {e["tag"] for e in elements},
        "Expected exactly 11 incident ends",
    )
    need(
        all(by_tag[e["tag"]]["source"] == e["source"] for e in elements),
        "Wrong source at node",
    )
    values = [vector(by_tag[e["tag"]]) for e in elements]
    for col, expected in zip(zip(*values, strict=True), vector(total), strict=True):
        need(abs(math.fsum(col) - expected) < 1e-8, "Joint sum mismatch")
    return values


def read_run(root, run, steps):
    name = f"{run}_{steps:06d}"
    folder = root / "SharedPair" / run
    audit = root / "End_Transfer" / name
    receipt = json.loads((audit / "Summary.json").read_bytes())
    stop = receipt["through_s"]
    need(
        receipt["committed_steps"] == steps > 0
        and receipt["orientation"] == run[:2]
        and receipt["projected_actions"] == 2 * steps,
        "Mismatched summary",
    )
    elements = geometry(folder, receipt)

    def table(filename):
        raw = checked(audit / filename, receipt["output_sha256"][filename])
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            if int(r["node"]) == NODE:
                yield r

    def snapshot(filename):
        return verified_blocks(
            folder / filename, stop, receipt["csv_prefixes"][filename]
        )

    (joint,) = table("Joint_Summary.csv")
    need(
        int(joint["ends"]) == 11
        and int(joint["FVD_ends"]) == 2
        and int(joint["diaphragm_storey"]) == 24
        and math.dist([float(joint[k]) for k in ("x_m", "y_m", "z_m")], [18, 12, 91.2])
        < 1e-7,
        "Wrong corner or floor",
    )
    timeline = []
    for t, rows in snapshot("Committed_Iterations.csv"):
        (row,) = rows
        timeline.append((t, float(row["dt_s"])))
    verify_steps(timeline)
    need(
        len(timeline) == steps and abs(timeline[-1][0] - stop) < 1e-9,
        "Missing accepted steps",
    )
    rows = list(table("Projected_FVD.csv"))
    links = {(float(r["time_s"]), int(r["tag"])): r for r in rows}
    need(len(links) == len(rows) == 2 * steps, "Missing or duplicate FVD projection")
    samples = []
    for (t, _), (at, rows), total in zip(
        timeline, snapshot("Joint_Actions.csv"), table("Joint_Sums.csv"), strict=True
    ):
        need(
            at == t == float(total["time_s"]) and len(rows) == receipt["ends_per_step"],
            "Joint times or counts disagree",
        )
        values = actions(elements, rows, total)
        basics = {}
        for e, v in zip(elements, values, strict=True):
            if e["kind"] == "FVD":
                row = links[t, e["tag"]]
                q = float(row["basic_kN"])
                need(row["end"] == "i", "Incorrect damper sign convention")
                check_projection(projected(axis(*e["xyz"]), q, 0), v)
                check_projection(vector(row), v)
                basics[e["tag"]] = q
        samples.append({"t": t, "v": values, "total": vector(total), "q": basics})
    return {
        "receipt": name,
        "elements": elements,
        "samples": samples,
        "gravity": float(joint["gravity_kN"]),
        "mass": float(joint["mass_t"]),
        "sha": receipt["csv_prefixes"]["Joint_Actions.csv"]["sha256"],
    }


def publish(root, selection):
    need(selection, "Waiting for an audited Joint_Actions prefix")
    bundle = {case: read_run(root, *pair) for case, pair in selection.items()}
    payload = json.dumps(bundle, allow_nan=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    page = HTML.replace("__DATA__", payload)
    need(latest(root) == selection, "Active evidence changed during rendering")
    target = root / "Corner_2434.html"
    tmp = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=root, delete=False
        ) as f:
            tmp = Path(f.name)
            f.write(page)
        tmp.replace(target)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    print(target, selection, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("load_path", type=Path)
    p.add_argument(
        "--watch",
        action="store_true",
        help="Update on new verified receipts every 30 s",
    )
    args = p.parse_args()
    previous = None
    while True:
        try:
            selection = latest(args.load_path)
            if previous != selection:
                publish(args.load_path, selection)
                previous = selection
        except (OSError, ValueError, KeyError) as err:
            if not args.watch:
                raise
            print("Snapshot retained.", err, flush=True)
        if not args.watch:
            return
        time.sleep(30)


HTML = r"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>Joint 2434 · M6 Kobe</title>
<style>
*{box-sizing:border-box}
:root{--ink:#162f48;--soft:#4f6679;--line:#d4dfe6;--neg:#006f71;--pos:#ab4919;--sel:#e7f3f5}
body{margin:0;background:#f2f5f7;color:var(--ink);font:15px/1.45 'Segoe UI',Arial,sans-serif;
 font-variant-numeric:tabular-nums}
main{width:min(1280px,96%);margin:0 auto;padding:26px 0}
header,.line,.control,nav,.readout{display:flex;align-items:center;gap:12px}
header,.line,.readout{justify-content:space-between}
header{margin-bottom:20px;flex-wrap:wrap}
h1,h2,p{margin:0}h1{font-size:clamp(27px,3vw,38px);letter-spacing:-.035em;line-height:1.22}
h2{font-size:18px;letter-spacing:-.02em}
small,.muted,footer{color:var(--soft);font-size:13px}.kicker{font-size:12px;font-weight:700;letter-spacing:.11em;color:var(--neg)}
button,input{font:inherit;color:inherit;cursor:pointer;touch-action:manipulation}
button{border:1px solid var(--line);background:white;font-weight:600;border-radius:5px;min-height:34px;padding:3px 12px}
button:disabled{cursor:default;color:#657684;background:#f4f6f8}
button:hover:enabled{background:#e4edef}
button[aria-pressed=true],button[aria-pressed=true]:hover{background:var(--ink);border-color:var(--ink);color:white}
button:focus-visible,input:focus-visible,summary:focus-visible{outline:3px solid #168aab;outline-offset:2px}
nav{gap:5px}header button{min-width:110px;line-height:1.2;padding:8px}
header button span{display:block;font-size:12px;font-weight:400;margin-top:4px}
section,article{background:white;border:1px solid var(--line);border-radius:9px;padding:16px 20px}
.control{gap:9px}.control input{width:100%;accent-color:var(--neg);margin:0;min-width:42px;height:32px}
.control button{min-width:36px;font-size:23px;line-height:1}
output{font-size:24px;font-weight:600;min-width:103px;white-space:nowrap}
#step{min-width:135px;text-align:right}
.grid{display:grid;grid-template-columns:1fr 1.12fr;gap:16px;margin:16px 0}
article{min-width:0}.view{margin:0 -6px}svg{display:block;width:100%;height:auto;overflow:visible}
.member{cursor:pointer}.member path,.member rect{vector-effect:non-scaling-stroke}
.member:hover .shape,.member.active .shape{stroke:#102a42;stroke-width:3;fill-opacity:.96}
.member:hover rect,.member.active rect{stroke:#102a42;fill:#102a42}
.member:hover text,.member.active text{fill:white}
.member text{font-size:15px;font-weight:650;fill:#14344b;pointer-events:none}
.shape{stroke:#658398;stroke-linejoin:round}
.member.active path.rod,.member:hover path.rod{stroke-width:9}
#detail{border-top:1px solid var(--line);padding-top:11px}
#detail h2{font-size:17px}#path{font-size:13px;color:var(--soft);min-height:20px}
#vector{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:4px;margin:10px 0}
#vector div{padding:4px 0 5px;text-align:center;border-radius:4px;font-weight:600;font-size:14px}
#vector span{display:block;color:var(--soft);font-weight:400;font-size:12px}
#trace{height:66px;margin:8px 0 4px;background:#f4f8fa;border-radius:4px}
#traceFoot,.readout{font-size:12px;color:var(--soft)}
.sectionhead{flex-wrap:wrap;gap:7px;margin-bottom:13px}#axes button{padding:3px 10px}
.row{display:grid;grid-template-columns:104px 70px 1fr 100px;align-items:center;gap:8px;padding:0 8px}
.row :last-child{text-align:right}
.head{font-size:12px;color:var(--soft);padding-bottom:7px;border-bottom:1px solid var(--line)}
.legend{display:flex;justify-content:space-between}
.neg{color:var(--neg)}.pos{color:var(--pos)}
button.row{width:100%;font-weight:400;min-height:39px;border-radius:0;border:0;text-align:left}
button.row[aria-pressed=true],button.row[aria-pressed=true]:hover,#vector .chosen{background:var(--sel);color:var(--ink)}
button.row[aria-pressed=true]{box-shadow:inset 3px 0 var(--neg);font-weight:600}
button.split{border-top:1px solid var(--line)}
.tag{font-size:13px;color:var(--soft)}
.bar{position:relative;height:100%}.bar:before{content:"";position:absolute;left:50%;height:100%;border-left:1px solid #afc1cd}
.bar i{position:absolute;top:calc(50% - 6px);height:12px;border-radius:2px}
.bar i.neg{background:var(--neg);right:50%}.bar i.pos{background:var(--pos);left:50%}
.total{font-size:16px;font-weight:650;border-top:2px solid var(--ink);padding:11px 8px 2px}
.scope{display:grid;grid-template-columns:1fr 1fr;gap:22px;font-size:14px;color:var(--soft)}
.scope strong{color:var(--ink)}
footer{padding:12px 1px;overflow-wrap:anywhere}summary{cursor:pointer}
#audit{line-height:1.8}#motion{display:inline-block;margin-left:12px}
#coords{font-size:13px;color:var(--soft);margin-top:6px}table{width:100%;text-align:right}
th,td{padding:3px 6px}th:first-child,td:first-child{text-align:left}tr.current{background:var(--sel);color:var(--ink)}
@media(max-width:1050px){.row{grid-template-columns:95px 60px 1fr 84px;gap:4px;font-size:14px}
 #vector div{font-size:12px}#vector span{font-size:11px}article{padding:14px}}
@media(max-width:880px){main{max-width:660px}.grid,.scope{grid-template-columns:1fr}.scope{gap:8px}
 #step{min-width:0}#motion{display:block;margin:0}.control{flex-wrap:wrap}
 .control input{flex:1}#step{flex-basis:100%}#vector div{font-size:14px}}
@media(max-width:520px){main{padding:14px 0}.grid{gap:10px;margin:10px 0}section,article{padding:12px}
 .row{grid-template-columns:83px 52px 1fr 77px;padding:0 3px;gap:3px;font-size:13px}
 .head,.tag{font-size:11px}.head{padding-bottom:6px}.legend{font-size:0}.legend span:before{font-size:15px;content:"−"}
 .legend .pos:before{content:"+"}#vector{grid-template-columns:repeat(3,1fr)}
 .control{gap:5px}output{font-size:20px;min-width:88px}.control button{padding:2px 5px}
 #step{font-size:12px}.member text{font-size:17px}.readout{flex-wrap:wrap;gap:3px}
 .view{margin:4px -8px}nav{gap:4px}#axes button{padding:3px 11px}
 .total{padding:9px 3px}.line{gap:4px}.line small{font-size:12px}}
</style>
<main>
<header>
 <div><div class="kicker">M6 EDGE &nbsp; / &nbsp; KOBE &nbsp; / &nbsp; SHARED NODES</div>
 <h1>Joint 2434</h1>
 <div>Storey 24 <span id="motion" class="muted">Global X 18.0 m &nbsp; Y 12.0 m &nbsp; Z 91.2 m</span></div></div>
 <nav aria-label="Ground motion orientation" id="runs"></nav>
</header>
<section class="control" aria-label="Accepted samples">
 <output id="stamp" for="slider"></output>
 <button id="back" aria-label="Previous accepted step">‹</button>
 <input type="range" id="slider" min="0" step="1" aria-label="Accepted time step">
 <button id="forward" aria-label="Next accepted step">›</button>
 <span id="step" class="muted"></span>
</section>
<div class="grid">
 <article><div class="line"><h2>Connected members</h2><small>11 ends · global axes</small></div>
 <div class="view">
 <svg id="plan" viewBox="0 0 600 376" aria-label="Axonometric view of three floor shells, four wall shells, two beams and two fluid viscous dampers"></svg>
 </div>
 <div id="detail"><div class="line"><h2 id="selected"></h2><small id="end"></small></div>
 <div id="path"></div><div id="vector"></div>
 <div class="readout"><b id="lineLabel"></b><span id="range"></span></div>
 <svg id="trace" viewBox="0 0 600 76" preserveAspectRatio="none" aria-label="Selected end history"></svg>
 <div class="line" id="traceFoot"><span id="first"></span><span id="last"></span></div>
 <details id="coords"><summary>Global node coordinates (m)</summary>
 <table><thead><tr><th>Node</th><th>X</th><th>Y</th><th>Z</th></tr></thead><tbody id="nodes"></tbody></table></details>
 </div></article>
 <article><div class="line sectionhead"><h2>Signed end actions</h2>
 <nav id="axes" aria-label="Global component"></nav></div>
 <div class="row head"><span>Member</span><span>Tag</span>
 <div class="legend"><span class="neg">− Negative</span><span class="pos">+ Positive</span></div>
 <span id="units"></span></div>
 <div id="list"></div>
 <div class="line total"><span>Sum of 11 ends</span><span id="total"></span></div>
 <small id="scale"></small>
 </article>
</div>
<section class="scope">
 <p><strong>Reading the joint.</strong> Select a member in the drawing or list. The bars show global OpenSees resisting actions at the same accepted time. Forces exerted on the joint have the opposite sign. The drawing clips the two inclined damper chords for clarity.</p>
 <p><strong>Scope of the sum.</strong> Includes the frozen seismic gravity state and both damper forces. Excludes inertia, Rayleigh damping and multi-point constraint forces. The diaphragm couples UX, UY and RZ. The sum alone cannot establish dynamic equilibrium or design adequacy.</p>
</section>
<footer><details><summary id="summary"></summary><div id="audit"></div></details></footer>
</main>
<script>
const data=__DATA__, $=id=>document.getElementById(id);
const names=['Fx','Fy','Fz','Mx','My','Mz'],unit=a=>a<3?'kN':'kN·m';
const sec=t=>Number(t.toFixed(8)).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:8})+' s';
const signed=v=>Math.abs(v)<1e-10?'0.000':(v<0?'−':'+')+(Math.abs(v)<.0005?Math.abs(v).toExponential(1):Math.abs(v).toFixed(3));
const title=e=>e.kind+' '+e.number;
let run, mode, step, member=9, component=2;
function button(parent,text,click){
 const b=document.createElement('button'); b.textContent=text; b.onclick=click; $(parent).append(b); return b;
}
for(const key of ['XY','YX']){
 const b=button('runs',key,()=>chooseRun(key)), detail=document.createElement('span');
 const r=data[key]; b.disabled=!r;b.id='run'+key;
 detail.textContent=r?'Verified to '+sec(r.samples.at(-1).t):'Awaiting audit'; b.append(detail);
}
names.forEach((name,i)=>button('axes',name,()=>{component=i;select(member)}));
function point(coords){
 const [x,y,z]=coords;
 return [300+98*(x-18-y+12),222+45*(x-18+y-12)-150*(z-91.2)];
}
function drawing(){
 let svg='';
 const order=[6,8,5,7,0,1,2,3,4,9,10], colors={Floor:'#c5e6e5',Wall:'#cad9e7',Beam:'#45698a',FVD:'#a6562e'};
 for(const i of order){
  const e=run.elements[i], xyz=e.xyz.map(v=>v.slice()), rod=xyz.length===2;
  if(e.kind==='FVD')xyz[1]=xyz[1].map((v,k)=>xyz[0][k]+.39*(v-xyz[0][k]));
  const d='M'+xyz.map(point).join(' L')+(rod?'':' Z');
  const [x,y]=e.label;
  svg+='<g class="member" data-i="'+i+'"><title>'+title(e)+' · tag '+e.tag+'</title>';
  if(rod){
   svg+='<path class="shape rod" d="'+d+'" style="stroke:'+colors[e.kind]+'" stroke-width="6"/>';
   if(e.kind==='FVD'){
    const [u,v]=point(xyz[1]),a=Math.atan2(v-222,u-300)*180/Math.PI;
    svg+='<path d="M-30 0H30" stroke="#733b1f" stroke-linecap="round" stroke-width="15" transform="translate('+(300+.63*(u-300))+' '+(222+.63*(v-222))+') rotate('+a+')"/>';
    svg+='<text x="'+x+'" y="'+(y+33)+'" text-anchor="middle" style="fill:#654429">to '+e.nodes[1]+'</text>';
   }
  }else svg+='<path class="shape" d="'+d+'" fill="'+colors[e.kind]+'" fill-opacity=".88"/>';
  svg+='<rect x="'+(x-45)+'" y="'+(y-14)+'" width="90" height="28" rx="4" fill="#fff" stroke="#9eb2be"/>';
  svg+='<text text-anchor="middle" x="'+x+'" y="'+(y+5)+'">'+title(e)+'</text></g>';
 }
 svg+='<circle cx="300" cy="222" r="9" fill="#162f48" stroke="white" stroke-width="3"/>';
 svg+='<text x="300" y="203" text-anchor="middle" font-size="17" font-weight="700" fill="#142e45">2434</text>';
 svg+='<g transform="translate(66,331)" fill="#284962" font-size="15" font-weight="600"><path d="M0 -35V0L32 15M0 0L-32 15" fill="none" stroke="#284962" stroke-width="2"/><text x="-5" y="-41">Z</text><text x="35" y="22">X</text><text x="-46" y="22">Y</text></g>';
 $('plan').innerHTML=svg;
 $('plan').querySelectorAll('.member').forEach(g=>g.onclick=()=>select(Number(g.dataset.i)));
}
function chooseRun(key){
 const prior=run?.samples[step]?.t;
 run=data[key];mode=key;
 const last=run.samples.length-1;
 step=prior===undefined?last:Math.max(0,run.samples.findLastIndex(s=>s.t<=prior));
 $('slider').max=last;
 for(const name of ['XY','YX'])$('run'+name).setAttribute('aria-pressed',name===key);
 $('list').replaceChildren();
 run.elements.forEach((e,i)=>{
  const b=button('list','',()=>select(i));
  b.className='row'+(i && run.elements[i-1].kind!==e.kind?' split':'');
  b.innerHTML='<span>'+title(e)+'</span><span class="tag">'+e.tag+'</span><span class="bar"><i></i></span><span></span>';
 });
 $('summary').textContent=key+' · '+run.samples.length+' accepted samples · '+run.receipt+' · Audit details';
 $('audit').textContent='End_Transfer/'+run.receipt+'/Summary.json · Joint_Actions.csv prefix SHA-256 '+run.sha+
  '. Nodal mass '+run.mass.toFixed(5)+' t. Applied gravity '+signed(run.gravity)+' kN. All six sums and both damper projections checked to 10⁻⁸ in the displayed units. Refresh the page after a new export.';
 drawing(); select(member);
}
let maxBar;
function select(i){
 member=i;
 const a=component, e=run.elements[i], samples=run.samples, f=names[a], u=unit(a);
 [...$('axes').children].forEach((b,j)=>b.setAttribute('aria-pressed',j===a));
 [...$('list').children].forEach((b,j)=>b.setAttribute('aria-pressed',j===i));
 $('plan').querySelectorAll('.member').forEach(g=>g.classList.toggle('active',Number(g.dataset.i)===i));
 $('selected').textContent=title(e)+' · '+e.tag;
 $('end').textContent=e.nodes.length===2?'End i':'Corner '+(e.nodes.indexOf(2434)+1)+' of 4';
 $('nodes').innerHTML=e.nodes.map((n,j)=>'<tr class="'+(n===2434?'current':'')+'"><td>'+n+'</td>'+
    e.xyz[j].map(x=>'<td>'+x.toFixed(4)+'</td>').join('')+'</tr>').join('');
 $('units').textContent=f+' ('+u+')';
 const history=samples.map(s=>s.v[i][a]);
 const lo=Math.min(...history), hi=Math.max(...history);
 maxBar=samples.reduce((m,s)=>Math.max(m,...s.v.map(v=>Math.abs(v[a]))),0);
 $('scale').textContent='Common bar scale ±'+maxBar.toFixed(2)+' '+u+' across all verified '+mode+' steps.';
 $('range').textContent=signed(lo)+' to '+signed(hi)+' '+u;
 $('first').textContent=sec(samples[0].t);$('last').textContent=sec(samples.at(-1).t);
 const x=t=>6+588*(t-samples[0].t)/(samples.at(-1).t-samples[0].t||1);
 const y=v=>hi===lo?38:68-60*(v-lo)/(hi-lo);
 $('trace').innerHTML=(lo<0&&hi>0?'<path d="M0 '+y(0)+'H600" stroke="#849aaf" stroke-dasharray="4 4"/>':'')+
  '<path fill="none" stroke="#216977" stroke-width="2.2" d="M'+samples.map((s,j)=>[x(s.t),y(history[j])]).join(' L')+'"/>'+
  '<line id="cursor" y1="0" y2="76" stroke="#203950" stroke-width="1"/><circle id="dot" r="5" fill="#162f48"/>';
 samples.forEach((s,j)=>s.cursor=[x(s.t),y(history[j])]);
 render();
}
function render(){
 const a=component,e=run.elements[member],s=run.samples[step];
 $('stamp').textContent=sec(s.t);$('slider').value=step;
 $('slider').setAttribute('aria-valuetext',sec(s.t));
 $('step').textContent='Step '+(step+1)+' of '+run.samples.length;
 $('back').disabled=step===0; $('forward').disabled=step===run.samples.length-1;
 [...$('list').children].forEach((b,i)=>{
  const n=s.v[i][a],bar=b.querySelector('i'),sign=n<0?'neg':'pos';
  bar.style.width=(50*Math.abs(n)/(maxBar||1))+'%';bar.className=sign;
  b.lastChild.className=Math.abs(n)<1e-10?'':sign;
  b.lastChild.textContent=signed(n); b.title=title(run.elements[i])+' · '+names[a]+' = '+n+' '+unit(a);
 });
 $('total').textContent=signed(s.total[a])+' '+unit(a);
 $('path').textContent=e.kind==='FVD'?'2434 → '+e.nodes[1]+' · axial q '+signed(s.q[e.tag])+' kN · i action = −q × unit chord':
    'Nodes in element order   '+e.nodes.join(' → ');
 $('vector').innerHTML=s.v[member].map((v,i)=>'<div class="'+(i===a?'chosen':'')+'" title="'+v+'"><span>'+names[i]+' '+unit(i)+'</span>'+signed(v)+'</div>').join('');
 $('lineLabel').textContent=title(e)+' · '+names[a]+' history';
 for(const attr of ['x1','x2'])$('cursor').setAttribute(attr,s.cursor[0]);
 $('dot').setAttribute('cx',s.cursor[0]);$('dot').setAttribute('cy',s.cursor[1]);
}
$('slider').oninput=e=>{step=+e.target.value;render()};
$('back').onclick=()=>{step--;render()};
$('forward').onclick=()=>{step++;render()};
chooseRun(data.XY?'XY':'YX');
</script></html>"""

if __name__ == "__main__":
    main()
