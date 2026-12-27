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
cards=rows('Views/U800/Manifest.csv')
h=rows('Plate/Headers.csv')
body=[]
for state in ['ULS','SLS']:
 for m in w:
  name=m['layout']
  u={r['axis']:r for r in p if r['state']==state and r['layout']==name}
  ms=[r for r in s if r['layout']==name and r['state']==state]
  v=next(r for r in cards if r['layout']==name)
  assert len(ms)==6 and v['model_sha256']==m['model_sha256']
  peak=max(at(r,'peak_drift_pct') for r in ms)
  head=max(at(r,'use') for r in h if r['layout']==name)
  text=f"""<tr><th scope="row">{name}</th><td>{v['CHS']} / {v['FVD']}</td><td>{at(m,'active_Table5_kN'):,.0f}</td>"""
  for ax in ['X','Y']:
   r=u[ax]
   text+=f"""<td>{at(r,'rayleigh_s'):.3f}</td><td>{at(r,'used_s'):.3f}</td><td>{at(r,'ESM_kN'):,.0f}</td>"""
  text+=f"""<td><span class="bar" style="--amount:{100*peak/at(u['X'],'limit_pct'):.2f}%">{peak:.3f}%</span></td><td class="{'red' if head>1 else ''}">{head:.4f}</td></tr>"""
  body.append(text)
base='../../../REPORTS/STUDIES/P36_U800_ROOF/ALL_LAYOUTS/UNIFORM/20261227_U800_ROOF/Roof800.'
html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Uniform 800 • M0–M6 building review</title><style>
*{box-sizing:border-box}body{margin:0;background:#f0f4f4;color:#193648;font:16px/1.5 'Segoe UI',sans-serif;font-variant-numeric:tabular-nums}header{background:#113546;color:white;padding:26px 0}main,.page{max-width:1230px;padding:0 24px;margin:auto}h1{font-size:clamp(26px,4vw,39px);margin:7px 0;letter-spacing:-.025em}small{letter-spacing:1.1px;font-weight:600;color:#9fe2d3}h2{font-size:21px;margin:0 0 10px}h3{margin:0;font-size:18px}p{margin:7px 0 12px}a{color:#006757;text-underline-offset:3px}header a{color:white}nav{display:flex;gap:17px;flex-wrap:wrap;font-weight:600;margin:15px 0 0}section,article{background:white;padding:22px;border:1px solid #d4dfdf;border-radius:9px;margin-top:18px}article p{font-size:15px}.hold{padding:6px 12px;border-radius:4px;background:#f8dcc4;color:#7a320e;font-weight:700;float:right}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;text-align:right;white-space:nowrap;font-size:14px}td,th{border-bottom:1px solid #dce6e6;padding:9px 7px}thead{background:#e9f3f1}td:nth-child(5),td:nth-child(8){font-weight:bold}th:first-child{text-align:left}tr:hover{background:#f6faf9}.bar{display:block;background:linear-gradient(90deg,#c6e4e0 var(--amount),transparent 0)}.red{color:#a13513;font-weight:bold}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}select{font:inherit;padding:3px 12px;border:1px solid #9eb7bb;background:white;border-radius:5px;color:#17374b}label{float:right}footer{padding:18px 0 36px;font-size:14px} @media(max-width:730px){.grid{grid-template-columns:1fr;gap:0}.hold,label{float:none;display:block;width:max-content;margin:0 0 8px}main,.page{padding:0 11px}section,article{padding:14px}}
</style>
<header><div class="page"><span class="hold">Hold earthquake tests</span><small>DAMPED OUTRIGGERS &nbsp; / &nbsp; 27 DEC 2026</small><h1>U800 · Adopted design for M0–M6</h1>
<p>800 × 1,000 mm beams · 1,300 mm square columns · M45 · Fe550 · CHS 406.4 × 20 mm · 36 mm encased plate</p>
<nav><a href="@pdf">Review report</a><a href="@xlsx">Excel checks</a><a href="@docx">Word report</a><a href="README.md">Methods and sources</a>VIEWLINK</nav></div></header>
<main><section><label>Limit state &nbsp;<select id="state"><option>ULS</option><option>SLS</option></select></label><h2>Mass, period and drift</h2>
<p>All 91 analysis stages completed. The bars show peak response spectrum drift as a fraction of the selected drift limit. The last column shows the largest coupling beam steel demand divided by the scheduled area over both states.</p>
<div class="scroll"><table><thead><tr><th rowspan="2">Model</th><th rowspan="2">CHS / FVD</th><th rowspan="2">Active kN</th><th colspan="3">X direction</th><th colspan="3">Y direction</th><th>MRSM</th><th>Coupling</th></tr><tr><th>Rayleigh s</th><th>Used s</th><th>ESM kN</th><th>Rayleigh s</th><th>Used s</th><th>ESM kN</th><th>Drift</th><th>Steel ratio</th></tr></thead><tbody id="uls">"""+''.join(body[:7])+"""</tbody><tbody id="sls" hidden>"""+''.join(body[7:])+"""</tbody></table></div>
<p id="limit">ULS drift limit 2.5%. The 95 m tower uses ULS ESM for comparison only. The empirical cap governs Y in all seven layouts.</p>
<nav><a href="Build/Weights.csv">Load balance</a><a href="Build/Periods.csv">Period inputs</a><a href="Build/Spectrum.csv">84 spectra</a><a href="Build/Modal.csv">3,360 modes</a><a href="Build/Jobs.csv">Stage log</a></nav></section>
<section><h2>Where the gravity load goes</h2>
<p>42 independent load paths balance. Each floor has 480 m². Both finishes and partitions remain on the roof. The assigned wall line loads are additional dead loads, separate from the structural wall and plate.</p>
<div class="scroll"><table><thead><tr><th>Load</th><th>Levels 1–24, each</th><th>Level 25</th><th>Building</th><th>Mass share</th></tr></thead>
<tbody><tr><th>Wall lines · 4 and 7 kN/m</th><td>1,044</td><td>1,044</td><td>26,100</td><td>100%</td></tr>
<tr><th>Finish · 1.5 kPa</th><td>720</td><td>720</td><td>18,000</td><td>100%</td></tr>
<tr><th>Partition · 1.5 kPa</th><td>720</td><td>720</td><td>18,000</td><td>100%</td></tr>
<tr><th>Occupied live · 4 kPa</th><td>1,920</td><td>0</td><td>46,080</td><td>30%</td></tr>
<tr><th>Accessible roof · 1.5 kPa</th><td>0</td><td>720</td><td>720</td><td>0%</td></tr></tbody></table></div>
<p>All forces in kN. Member self-weight adds 246,925 to 248,241 kN. The plate adds 6,048 kN after subtracting displaced concrete. Source support masses are excluded from horizontal participation.</p>
<nav><a href="Build/Components.csv">Member weights</a><a href="Build/Assignments.csv">175 floor assignments</a><a href="Build/AppliedFactors.csv">343 case factors</a><a href="Build/Paths.csv">Support reactions</a></nav></section>
<div class="grid"><article><h3>Frame strength</h3><p>1,786 zones, 450 columns and 900 joint directions yield no strength flags. Beam 403 reaches 3.99444 MPa in shear. Ø36 and Ø40 bars clear the 1,800 local column faces. At 64 perpendicular crossings the gap is below 25 mm and 24 wall bands overlap.</p><nav><a href="Frame/Beams.csv">Beam bars</a><a href="Frame/Columns.csv">Columns</a><a href="Frame/Joints.csv">Joints</a><a href="Frame/README.md">Frame checks</a></nav></article>
<article><h3>Receiver bearing</h3><p>The adverse capacity plus gravity sensitivity exceeds the 30 MPa bearing reference at 28 of 128 stations. The proposed steel hardware would add weight and change force transfer. It is excluded from the solver baseline.</p><nav><a href="Ends/README.md">Receiver details</a><a href="Ends/ColumnReserve.csv">Bearing</a><a href="Ends/Weight.csv">Proposed mass</a></nav></article>
<article><h3>Coupling strength and development</h3><p>All 700 diagonal area checks clear. The largest demand uses 98.96% of area. All 76 confined jambs still have closure conflicts. Fe550 anchorage needs verification.</p><nav><a href="Plate/Headers.csv">Diagonal steel</a><a href="Plate/Jambs.csv">Jambs</a><a href="Plate/Openings.csv">Opening bars</a></nav></article>
<article><h3>Composite wall</h3><p>The 36 mm web is modelled between two 282 mm concrete leaves. The local end connector index reaches 3.499 in the full expected-steel transfer sensitivity. Perfect bond remains an assumption.</p><nav><a href="Plate/README.md">Plate checks</a><a href="Plate/Transfer.csv">Connectors</a><a href="Plate/Buckling.csv">Buckling</a></nav></article></div>
<section><h2>Remaining member checks</h2><p>Per-layout pier sizing, gravity slab strips and pin-length braces reach 99.989%, 99.914% and 85.549%. These checks alone cannot qualify the complete load path. Annex B and IS checks remain separate.</p><nav><a href="Build/Panels.csv">2,450 slabs</a><a href="Build/PierSizing.csv">1,575 piers</a><a href="Build/Braces.csv">296 braces</a><a href="Views/U800/Manifest.csv">Studio &amp; IFC register</a></nav></section>
<footer>Research geometry only. No eight-record peak tests or full Northridge histories were run on this design.</footer></main>
<script>document.getElementById('state').onchange=function(){const s=this.value==='SLS';document.getElementById('uls').hidden=s;document.getElementById('sls').hidden=!s;document.getElementById('limit').textContent=s?'SLS drift limit 0.6%. Both the mode shapes and the Rayleigh results use the serviceability stiffness.':'ULS drift limit 2.5%. The 95 m tower uses ULS ESM for comparison only. The empirical cap governs Y in all seven layouts.'}</script></html>"""
(root/'index.html').write_text(html.replace('@pdf',base+'pdf').replace('@xlsx',base+'xlsx').replace('@docx',base+'docx').replace('VIEWLINK',''),encoding='utf8')
