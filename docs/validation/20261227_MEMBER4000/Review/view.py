from pathlib import Path
import csv,json
root=Path(__file__).resolve().parents[1]
def read(p):
    with (root/(p+'.csv')).open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
q=read('Build/Comparison')
s=read('MemberChecks/Summary')
h=read('Build/Sizing')
r=read('Smoke/RCM2_1798367134269620000/FVD')
f=read('Frame/Common/Direct/Storeys')
assert len(q)==28 and len(r)==980 and len(f)==25
def js(rows,keys):return [[v[k]for k in keys.split()]for v in rows]
data=[js(q,'layout state axis used_s ESM_kN spectral_shear_kN spectral_drift_pct active_weight_kN mass_pct'),js(s,'common_wall_use common_CB_use CHS_workpoint plate_use slab_use'),js(h,'CHS FVD'),js(f,'storey beam_id zone outer_inner_top outer_inner_bottom support_use column_id column_cage column_use joint_shear_over_concrete'),js(r,'tag time_s force_kN')]
page="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Member4000 | OpenSees review</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#f4f6f8;color:#152f48;font:16px/1.52 system-ui;font-variant-numeric:tabular-nums}
main{max-width:1060px;margin:auto;padding:20px}header{background:#122e47;color:white}header a{color:#ace9e1}
h1,h2{line-height:1.2;letter-spacing:-.035em}h1{font-size:clamp(26px,4vw,42px);margin:8px 0}h2{font-size:22px;margin:4px 0 14px}
p{margin:10px 0}a{color:#08685e;margin-right:18px}article{background:white;border:1px solid #dbe3e8;border-radius:8px;padding:20px;margin:14px 0}
aside{padding:14px;background:#fff2dc;color:#6b430b;border-left:4px solid #db9a39}button,select{border:1px solid #becdd6;color:inherit;background:white;padding:8px 15px;margin:2px;font:inherit;cursor:pointer;border-radius:5px}
button[aria-pressed=true]{background:#176a65;border-color:#176a65;color:white}
section{display:grid;grid-template-columns:1fr 1fr;gap:16px}
small{color:#407078}label{display:inline-block;margin:0 0 9px}table{width:100%;border-collapse:collapse;font-size:14px}td,th{text-align:right;border-bottom:1px solid #dce5e8;padding:7px}
td:first-child,th:first-child{text-align:left}tr:last-child td{border:0}th{background:#edf3f5}
.scroll{overflow:auto}b{font-weight:650}.title{font-size:13px;letter-spacing:.12em;color:#90d9cf}svg{width:100%;display:block}dl{display:grid;grid-template-columns:auto auto;margin:4px 0}dd{text-align:right;margin:0}dd,dt{padding:6px;border-bottom:1px solid #dce5e8}
@media(max-width:880px){section{display:block}main{padding:15px}article{padding:13px}button{padding:7px 12px}}
</style>
<header><main><b class="title">OPENSEES  /  MEMBER4000</b><h1>Damped outrigger tower</h1>
<p>25 storeys · 4.00 m floor to floor · M45 concrete · Fe550 reinforcement</p>
<a href="Review/Member4000.pdf">Report</a><a href="Review/Member4000.xlsx">Excel</a><a href="Review/Member4000.docx">Word</a><a href="README.md">Methods</a></main></header>
<main><aside><b>Research sizing only.</b> Direct member checks clear the selected limits. The uncapped adjacent-member calculation flags 28 beam zones. Review the separate wall and coupling shear sensitivities. Interface forces transfer ideally in these models.</aside>
<article><h2>Compare layouts</h2><div id="layouts"></div><p id="weight"></p>
<div class="scroll"><table><thead><tr><th>Check</th><th>Period (s)</th><th>ESM (kN)</th><th>Scaled MRSM (kN)</th><th>MRSM drift</th><th>Modal mass</th></tr></thead><tbody id="forces"></tbody></table></div>
<p><small>Periods use the lower of Rayleigh and 1.25 × empirical. ULS static results are for comparison. Scaling explains the matching base shears.</small></p>
<a href="Build/Comparison.csv">All cases</a><a href="Build/Assignments.csv">Floor loads</a><a href="Build/Spectrum.csv">Equilibrium</a></article>
<section><article><h2 id="members">Member checks</h2><dl id="usage"></dl>
<small>The slab check covers gravity panels. P36 is a compatible-strain estimate. Dampers receive no static velocity force credit.</small>
<p><a href="MemberChecks/SideChecks.csv">IS sensitivities</a><a href="MemberChecks/CommonCB.csv">Coupling bars</a></p></article>
<article><h2>Shared direct frame schedule</h2><label>Floor <select id="level"></select></label><dl id="frame"></dl><small>Controlling zones only. Bars show outer + inner rows. A = 20 Ø36 and B = 28 Ø36. The amplified branches use different reinforcement.</small>
<p><a href="Frame/Common/Direct/Beams.csv">Beams</a><a href="Frame/Common/Direct/Columns.csv">Columns</a><a href="FrameResults.csv">Branches</a></p></article></section>
<article><h2>M2 · Northridge XY startup</h2>
<p>Confined RC and 20 nonlinear dampers. All 48 steps completed at 0.0025 s. This plot covers the first 0.120 s of 39.96 s.</p>
<label>FVD tag <select id="device"></select></label> <b id="peak"></b>
<svg id="chart" role="img" aria-label="Signed damper force in kilonewtons versus time" viewBox="0 0 840 190"></svg>
<small>Force in kN against time in seconds. The initial amplitudes cannot establish device sizing.</small>
<p><a href="Smoke/M2_Comparison.csv">Tolerance check</a><a href="Smoke/RCM2_1798367134269620000/FVD.csv">FVD data</a><a href="Smoke/RCM2_1798367134269620000/Signed.json">Full readback</a></p></article>
<a href="Frame/Common/AnnexB/BeamSensitivity.csv">Beam width sensitivity</a><a href="Frame/Common/AnnexB/ShearBounds.csv">Shear flags</a><a href="MemberChecks/CommonWalls.csv">Walls</a></main>
<script>
const [q,s,h,f,r]=DATASET;
const el=id=>document.getElementById(id),pct=x=>x===''?'No CHS':(100*Number(x)).toFixed(2)+'%',num=x=>Number(x).toLocaleString('en-US',{maximumFractionDigits:1});
const pairs=(id,p)=>el(id).innerHTML=p.map(([l,v])=>'<dt>'+l+'</dt><dd><b>'+v+'</b></dd>').join('');
for(let i=0;i<7;i++){let b=document.createElement('button');b.textContent='M'+i;b.onclick=()=>choose(i);el('layouts').appendChild(b)}
function choose(i){[...el('layouts').children].forEach((b,j)=>b.setAttribute('aria-pressed',String(j===i)));
el('weight').textContent='M'+i+'  ·  '+h[i][0]+' CHS braces  ·  '+h[i][1]+' dampers  ·  '+num(q[4*i][7])+' kN seismic weight';
el('forces').innerHTML=q.slice(i*4,i*4+4).map(a=>'<tr>'+[a[1]+' '+a[2],(+a[3]).toFixed(4),num(a[4]),num(a[5]),(+a[6]).toFixed(4)+'%',(+a[8]).toFixed(2)+'%'].map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('');
el('members').textContent='M'+i+' · Member use';pairs('usage',['Wall · 564 mm RC','Coupling · 600 × 1,500','CHS · 406.4 × 20','Plate · 36 mm','Slab · 140 mm'].map((k,j)=>[k,pct(s[i][j])]))}
function floor(){const a=f[+el('level').value-1];pairs('frame',[['Beam · 800 × 1,050',a[1]+' · '+a[2]],['Top / bottom',a[3]+' / '+a[4]],['Beam use',pct(a[5])],['Column · 1,300 square',a[6]+' · '+a[7]],['Column use',pct(a[8])],['Joint / concrete',pct(a[9])]])}
function graph(){const rr=r.filter(x=>x[0]===el('device').value),p=rr.reduce((a,b)=>Math.abs(+a[2])>Math.abs(+b[2])?a:b);
el('peak').textContent='Peak '+(+p[2]).toFixed(3)+' kN at '+(+p[1]).toFixed(4)+' s';
let g='';for(let i=-3;i<=3;i+=1.5){let y=83-i*23;g+='<path d="M55 '+y+'h755" stroke="'+(i?'#ccdbe1':'#677d87')+'"/><text x="46" y="'+(y+5)+'" text-anchor="end">'+i+'</text>'}
for(let j=0;j<=6;j++)g+='<text x="'+(55+j*755/6)+'" y="180" text-anchor="middle">'+(j*.02).toFixed(2)+'</text>';
el('chart').innerHTML=g+'<polyline stroke="#167a72" stroke-width="3" fill="none" points="'+rr.map(a=>(55+755*a[1]/.12)+','+(83-a[2]*23)).join(' ')+'"/>'}
for(let j=1;j<=25;j++)el('level').add(new Option(j,j));el('level').value=3;el('level').onchange=floor;
for(const tag of new Set(r.map(x=>x[0])))el('device').add(new Option(tag,tag));el('device').value='710009';el('device').onchange=graph;
choose(0);floor();graph()
</script></html>"""
(root/'index.html').write_text(page.replace('DATASET',json.dumps(data,ensure_ascii=False)),encoding='utf8')
