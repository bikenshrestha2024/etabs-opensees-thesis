import csv,json,sys
from pathlib import Path
root=Path(__file__).resolve().parent
def rows(path):
 with (root/path).open(encoding="utf-8-sig") as f:return list(csv.DictReader(f))
assert all(a['status']=='DONE' for a in rows('Build/Jobs.csv'))
def at(r,k):return float(r[k])
w=rows('Build/Weights.csv')
s=rows('Build/Spectrum.csv')
p=rows('Build/Periods.csv')
e=rows('Ends/FreshStatus.csv')
cards=rows('Views/U700/Manifest.csv')
h=rows('Plate/AngleHeaders.csv')
body=[]
for state in ['ULS','SLS']:
 for m in w:
  name=m['layout']
  u={r['axis']:r for r in p if r['state']==state and r['layout']==name}
  ms=[r for r in s if r['layout']==name and r['state']==state]
  v=next(r for r in cards if r['layout']==name)
  assert len(ms)==6 and v['model_sha256']==m['model_sha256']
  peak=max(at(r,'peak_drift_pct') for r in ms)
  head=max(at(r,'initial_use') for r in h if r['layout']==name)
  text=f"""<tr><th scope="row">{name}</th><td>{v['CHS']} / {v['FVD']}</td><td>{at(m,'active_Table5_kN'):,.0f}</td>"""
  for ax in ['X','Y']:
   r=u[ax]
   text+=f"""<td>{at(r,'rayleigh_s'):.3f}</td><td>{at(r,'used_s'):.3f}</td><td>{at(r,'ESM_kN'):,.0f}</td>"""
  text+=f"""<td><span class="bar" style="--amount:{100*peak/at(u['X'],'limit_pct'):.2f}%">{peak:.3f}%</span></td><td class="{'red' if head>1 else ''}">{head:.4f}</td></tr>"""
  body.append(text)
base='../../../REPORTS/STUDIES/P36_U700/ALL_LAYOUTS/UNIFORM/20261227_U700/Trial700.'
html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Uniform 700 • M0–M6 building review</title><style>
*{box-sizing:border-box}body{margin:0;background:#f0f4f4;color:#193648;font:16px/1.5 'Segoe UI',sans-serif;font-variant-numeric:tabular-nums}header{background:#113546;color:white;padding:26px 0}main,.page{max-width:1230px;padding:0 24px;margin:auto}h1{font-size:clamp(26px,4vw,39px);margin:7px 0;letter-spacing:-.025em}small{letter-spacing:1.1px;font-weight:600;color:#9fe2d3}h2{font-size:21px;margin:0 0 10px}h3{margin:0;font-size:18px}p{margin:7px 0 12px}a{color:#006757;text-underline-offset:3px}header a{color:white}nav{display:flex;gap:17px;flex-wrap:wrap;font-weight:600;margin:15px 0 0}section,article{background:white;padding:22px;border:1px solid #d4dfdf;border-radius:9px;margin-top:18px}article p{font-size:15px}.hold{padding:6px 12px;border-radius:4px;background:#f8dcc4;color:#7a320e;font-weight:700;float:right}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;text-align:right;white-space:nowrap;font-size:14px}td,th{border-bottom:1px solid #dce6e6;padding:9px 7px}thead{background:#e9f3f1}td:nth-child(5),td:nth-child(8){font-weight:bold}th:first-child{text-align:left}tr:hover{background:#f6faf9}.bar{display:block;background:linear-gradient(90deg,#c6e4e0 var(--amount),transparent 0)}.red{color:#a13513;font-weight:bold}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}select{font:inherit;padding:3px 12px;border:1px solid #9eb7bb;background:white;border-radius:5px;color:#17374b}label{float:right}footer{padding:18px 0 36px;font-size:14px} @media(max-width:730px){.grid{grid-template-columns:1fr;gap:0}.hold,label{float:none;display:block;width:max-content;margin:0 0 8px}main,.page{padding:0 11px}section,article{padding:14px}}
</style>
<header><div class="page"><span class="hold">Hold earthquake tests</span><small>DAMPED OUTRIGGERS &nbsp; / &nbsp; 27 DEC 2026</small><h1>Uniform sections across M0–M6</h1>
<p>700 × 1,000 mm beams · 1,200 mm square columns · M45 · CHS 406.4 × 20 mm · 36 mm encased plate</p>
<nav><a href="@pdf">Review report</a><a href="@xlsx">Excel checks</a><a href="@docx">Word report</a><a href="README.md">Methods and sources</a>VIEWLINK</nav></div></header>
<main><section><label>Limit state &nbsp;<select id="state"><option>ULS</option><option>SLS</option></select></label><h2>Mass, period and drift</h2>
<p>All 91 analysis stages completed. The bars show peak response spectrum drift as a fraction of the selected drift limit. The final column gives the diagonal steel demand divided by the proposed area across both states.</p>
<div class="scroll"><table><thead><tr><th rowspan="2">Model</th><th rowspan="2">CHS / FVD</th><th rowspan="2">Active kN</th><th colspan="3">X direction</th><th colspan="3">Y direction</th><th>MRSM</th><th>Coupling</th></tr><tr><th>Rayleigh s</th><th>Used s</th><th>ESM kN</th><th>Rayleigh s</th><th>Used s</th><th>ESM kN</th><th>Drift</th><th>Steel ratio</th></tr></thead><tbody id="uls">"""+''.join(body[:7])+"""</tbody><tbody id="sls" hidden>"""+''.join(body[7:])+"""</tbody></table></div>
<p id="limit">ULS drift limit 2.5%. The 95 m tower uses ULS ESM for comparison only. The Y ceiling governs all seven layouts.</p>
<nav><a href="Build/Weights.csv">Load balance</a><a href="Build/Periods.csv">Period inputs</a><a href="Build/Spectrum.csv">84 spectra</a><a href="Build/Modal.csv">3,360 modes</a><a href="Build/Jobs.csv">Stage log</a></nav></section>
<div class="grid"><article><h3>116 beam zones and 10 columns remain over</h3><p>The revised common cage reduces 132 beam flags to 116 under the 0.30 residual sensitivity. At M1 storey 12, column 230 needs at least 4.546% Fe500 versus the 4% limit. Even the capped 0.517 comparison leaves six columns over.</p><nav><a href="Frame/U700All/Trials.csv">Six trials</a><a href="Build/BeamCages.csv">Beam bars</a><a href="Build/ColumnCages.csv">Column bars</a><a href="Build/JointBands.csv">Joint routing</a></nav></article>
<article><h3>Brace ends fit only the tested envelope</h3><p>The Ø260 pin stack leaves 9.75 mm at the tightest end. The crosshead model checks steel equilibrium. The welds, RC anchorage, wall load path and shared FVD fittings still need verification. Proposed hardware is outside the global model.</p><nav><a href="Ends/README.md">Receiver checks</a><a href="Ends/FreshStatus.csv">Brace forces</a><a href="Ends/Alternatives.csv">Fit by size</a></nav></article>
<article><h3>Four coupling beams exceed the steel area</h3><p>All four are on M5 level 4. A 0.1° change leaves just 0.202 mm of spare cover. The tested tie paths remain blocked at all 200 jambs. The gross boundary trigger applies at 76 seats and the net sensitivity at 80.</p><nav><a href="Plate/AngleHeaders.csv">700 beam checks</a><a href="Plate/AngleJambs.csv">Jambs</a><a href="Plate/U700_CommonBoundaries.csv">Boundary triggers</a></nav></article>
<article><h3>Average connector demand hides local peaks</h3><p>The dense stud trial reaches a collective index of 0.799 and a first elastic shank index of 3.879 under the steel upper benchmark. Verify how the two concrete leaves and steel web share load before relying on redistribution.</p><nav><a href="Plate/README.md">Plate analysis</a><a href="Plate/Summary.csv">Connector sensitivity</a><a href="Plate/Channels.csv">Channel trial</a></nav></article></div>
<footer>Research geometry only. No eight-record peak tests or full Northridge histories were run on this design.</footer></main>
<script>document.getElementById('state').onchange=function(){const s=this.value==='SLS';document.getElementById('uls').hidden=s;document.getElementById('sls').hidden=!s;document.getElementById('limit').textContent=s?'SLS drift limit 0.6%. Both the mode shapes and the Rayleigh results use the serviceability stiffness.':'ULS drift limit 2.5%. The 95 m tower uses ULS ESM for comparison only. The Y ceiling governs all seven layouts.'}</script></html>"""
(root/'index.html').write_text(html.replace('@pdf',base+'pdf').replace('@xlsx',base+'xlsx').replace('@docx',base+'docx').replace('VIEWLINK',''),encoding='utf8')
