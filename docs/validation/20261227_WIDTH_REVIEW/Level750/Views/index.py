"""Build an offline, searchable IFC–Studio member index beside the verified manifest."""
from pathlib import Path
import csv,json,hashlib,sys
d=Path(sys.argv[1])
def read(file):
    with file.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
rows=[];members={}
for n,r in enumerate(read(d/'Manifest.csv')):
    m=r['layout']; assert m==f'M{n}'
    stem='U750_'+m;root=d/m
    for fn,key in [('Common_'+stem+'.ifc','ifc_sha256'),(stem+'.ospj','ospj_sha256'),(stem+'.osmodel','osmodel_sha256')]:
        assert hashlib.sha256((root/fn).read_bytes()).hexdigest()==r[key]
    def a(file,label):
        assert (root/file).is_file()
        return f'<a href="{m}/{file}">{label}</a>'
    lines=[a('Common_'+stem+'.ifc','Revit IFC'),a(stem+'.osmodel','Python'),a(stem+'.ospj','Tcl'),
           a(stem+'_members.csv','Members'),a(stem+'_supports.csv','Supports'),a(stem+'_geometry_review.csv','Plate junctions')]
    rows.append('<tr><th>'+m+'</th><td>'+r['CHS']+'</td><td>'+r['FVD']+'</td><td>'+f"{int(r['ifc_objects']):,}"+'</td><td>'+f"{int(r['studio_elements']):,}"+'</td><td>'+'</td><td>'.join(lines)+'</td></tr>')
    data=read(root/(stem+'_members.csv'))
    assert len(data)==int(r['ifc_objects'])
    ids=[t for p in data for t in p['studio_tags'].split()]
    assert len(ids)==len(set(ids))==int(r['studio_elements'])
    geo=json.loads((root/(stem+'.ospj')).read_bytes())
    assert geo['units']=='kN-mm-t'
    nodes={r['tag']:tuple(round(r[a]/1000,5) for a in 'xyz') for r in geo['nodes']}
    elements={r['tag']:r['nodes'] for r in geo['elements']}
    def plan(row):
        pts={nodes[node] for tag in row['studio_tags'].split() for node in elements[int(tag)]}
        X,Y,Z=zip(*pts)
        assert min(X)>=-6 and max(X)<=30 and min(Y)>=0 and max(Y)<=18
        if row['family'] in ('BRACE','FVD'):
            lo,hi=sorted(pts,key=lambda p:p[2])
            assert hi[2]>lo[2]
            return list(lo[:2]+hi[:2])
        return [min(X),min(Y),max(X),max(Y)]
    members[m]=[[p['storey'],p['member'],p['family'],p['section'],p['source_objects'],p['ifc_guid'],p['studio_tags'],p['bay'],plan(p)]for p in data]
assert len(rows)==7
template="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Level750 · Member review</title>
<style>body{font:15px/1.55 "Segoe UI",sans-serif;background:#eef3f5;color:#152e42;margin:0}main{max-width:1260px;margin:auto;padding:26px}h1,h2{margin:0;font-weight:650;letter-spacing:-.02em}p{margin:4px 0 16px}h1{font-size:30px}h2{font-size:20px}header{background:#13374d;padding:22px 24px;border-radius:10px;color:white}header p{margin:5px 0;color:#c5e3ec}section{margin-top:17px;padding:20px;background:white;border:1px solid #d9e3e8;border-radius:10px}small,aside{color:#52677a;font-size:14px}.note{border-left:4px solid #bf7711;background:#fff7e6;padding:10px 14px;margin-top:14px;color:#744200}.table{overflow:auto}table{width:100%;text-align:left;border-collapse:collapse;white-space:nowrap}td,th{padding:8px 10px;border-bottom:1px solid #e5ecef}thead{background:#e8f1f5;color:#21495e}a{color:#006479;text-underline-offset:3px;font-weight:600}label{display:grid;font-size:14px;font-weight:600;gap:4px}form{display:flex;flex-wrap:wrap;gap:12px;margin:12px 0}select,input,button{border:1px solid #abc1cb;font:inherit;border-radius:5px;padding:7px 11px;background:white;color:#19384b}button:enabled{cursor:pointer;background:#086875;color:white}button:disabled{opacity:.55}footer{padding-top:13px;display:flex;align-items:center;gap:12px}#list td:nth-child(6){font:13px monospace}#list td:last-child{white-space:normal;min-width:170px;font-family:monospace}tr:hover{background:#f4fafc}</style>
<main><header><h1>Level750 · Member review</h1><p>M0–M6 · Fe550 reinforcement · M45 concrete · 750 × 1,000 mm beams · 1,300 mm square columns · 36 mm steel plate</p></header>
<div class="note"><strong>Design hold. Check the beam shear, column interaction and coupling demands before use.</strong> The analysis places the side boxes 2.910 m and crossheads 2.455 m above the lower floor. Geometry does not show complete connections. Review 150 plate junctions per layout. Device axes are provisional. Select a member for its schedule and linear checks. The linked geometry files omit bars and connection hardware.</div>
<section><h2>Open a layout</h2><p>Choose the IFC for Revit or the project for your OpenSees Studio edition. The CSV files list the same elements. <a href="Manifest.csv">Check file hashes</a></p>
<div class="table"><table><thead><tr><th>Layout</th><th>CHS</th><th>FVD</th><th>Objects</th><th>Elements</th><th>Revit</th><th colspan="2">Studio</th><th colspan="3">Indexes and checks</th></tr></thead><tbody>ROWSHERE</tbody></table></div></section>
<section><h2>Find a member</h2><aside>Match a physical member to its IFC GlobalId and both Studio element tags. One coupling beam includes two beam halves and six transfer links.</aside>
<form onsubmit="return false"><label>Layout<select id="model"></select></label><label>Storey<select id="floor"><option value="">All storeys</option></select></label><label>Family<select id="kind"><option value="">All families</option></select></label><label style="flex:1">Member, bay, source, GUID or Studio tag<input id="q" placeholder="Try F403 or 710001"></label></form>
<style>#slab{background:#fbfdfd;border:1px solid #dce7ed;width:100%;max-height:480px;display:block}#slab [data-id],#list tr{cursor:pointer}#slab [data-id]:hover,#slab .pick{stroke:#b51e55!important;stroke-width:.3}#list .pick{background:#ffe9ee}#item{background:#ecf5f6;border-left:4px solid #337585;padding:12px;overflow-wrap:anywhere;margin-bottom:12px}#key{display:flex;flex-wrap:wrap;gap:14px;margin:8px 0;font-size:13px}#key span{border-left:9px solid;padding-left:5px}</style>
<div id="plan"><div id="key"></div><svg id="slab" role="img" aria-label="Member plan in metres" viewBox="-8 -2 40 22"></svg>
<small>Plan in metres. Dots mark upper ends of diagonal legs. Pick a row or shape to trace a member. Filter by family to reach objects behind others. Plate centrelines and devices are schematic.</small></div>
<div id="item" aria-live="polite"></div>
<div class="table"><table><thead><tr><th>Storey</th><th>Member</th><th>Family</th><th>Section or bay</th><th>Source</th><th>IFC GlobalId</th><th>Studio tags</th></tr></thead><tbody id="list"></tbody></table></div>
<footer><button id="back">Previous</button><button id="next">Next</button><span id="range" aria-live="polite"></span></footer></section>
<p style="margin-top:16px"><small>Use the verified solver assembly for demands. These review copies join coupling midpoints and omit nonlinear shear and connector response. An FVD replaces its host steel brace. M2 has dampers only.</small></p></main>
<script>
const data=DATAHERE,details=DETAILHERE;
const by=id=>document.getElementById(id),layout=by('model'),floor=by('floor'),kind=by('kind'),q=by('q');
Object.keys(data).forEach(k=>layout.add(new Option(k,k)));
for(let i=1;i<=25;i++)floor.add(new Option(i,i));
Array.from(new Set(data.M6.map(r=>r[2]))).sort().forEach(f=>kind.add(new Option(f,f)));
layout.value='M6';floor.value='13';let page=0;
const palette={SLAB:'#d5e4ea',BEAM:'#94b1c3',WALL:'#233f55',PLATE:'#e98739',COUPLING:'#9054aa',COLUMN:'#476887',BRACE:'#008374',FVD:'#ce491b'};
const diagram=by('slab'),key=by('key');
for(const [k,c] of Object.entries(palette)){
 const t=document.createElement('span');t.textContent=k;t.style.borderColor=c;key.appendChild(t)
}
function pick(r){
 by('item').textContent=[layout.value,'Storey '+r[0],r[1],r[2],r[3],r[7],'Source '+r[4],'IFC '+r[5],'Studio '+r[6]].filter(Boolean).join('  ·  ');
 const notes=details[(['COLUMN','BEAM'].includes(r[2])?'':layout.value)+r[2]+r[4]];
 if(notes){
   const head=document.createElement('strong');head.style.display='block';head.textContent='Level750 · dimensions in mm · reinforcement Fe550 · beam rows shown outer + inner';by('item').appendChild(head);
   for(const line of notes){const a=document.createElement('div');a.textContent=line;if(line.endsWith('OVER'))a.style.color='#aa3816';by('item').appendChild(a)}
 }
 document.querySelectorAll('[data-id]').forEach(z=>z.classList.toggle('pick',z.dataset.id===r[1]))
}
function draw(items){
 diagram.replaceChildren();by('plan').hidden=!floor.value;
 by('item').textContent=items.length?'Select a member in the plan or table for its design and identifiers.':'No matching members.';
 if(!floor.value)return;
 function make(type,attrs){
  const z=document.createElementNS('http://www.w3.org/2000/svg',type);
  for(const [k,v] of Object.entries(attrs))z.setAttribute(k,v);
  diagram.appendChild(z);return z
 }
 for(let X=-6;X<=30;X+=6)make('text',{x:X,y:19.3,'text-anchor':'middle','font-size':.6,fill:'#3b5664'}).textContent=X;
 for(let Y=0;Y<=18;Y+=6)make('text',{x:-7.3,y:18.2-Y,'text-anchor':'middle','font-size':.6,fill:'#3b5664'}).textContent=Y;
 for(const [k,c] of Object.entries(palette))for(const r of items){
  if(r[2]!==k)continue;
  const [a,b,d,e]=r[8],leg=k==='FVD'||k==='BRACE';let z;
  if(leg){
   z=make('line',{x1:a,y1:18-b,x2:d,y2:18-e,stroke:c,'stroke-width':.42,'stroke-dasharray':k==='FVD'?'.56 .18':'none'});
   make('circle',{cx:d,cy:18-e,r:.26,fill:c,stroke:'#fff','stroke-width':.06,'pointer-events':'none'});
  }else{
   const w={COLUMN:1.3,BEAM:.75,WALL:.6,PLATE:.13,COUPLING:.6,SLAB:0}[k];
   z=make('rect',{x:a-(a===d?w/2:0),y:18-e-(e===b?w/2:0),width:d-a||w,height:e-b||w,fill:c,stroke:'#fff','stroke-width':.045});
  }
  z.dataset.id=r[1];z.onclick=()=>pick(r);const label=document.createElementNS(z.namespaceURI,'title');label.textContent=r[1]+' · '+r[3];z.appendChild(label)
 }
}
function show(change=0){
 const s=q.value.toLowerCase().trim(),arr=data[layout.value].filter(r=>(!floor.value||r[0]===floor.value)&&(!kind.value||r[2]===kind.value)&&(!s||r.slice(0,8).join(' ').toLowerCase().includes(s)));
 page=change?page+change:0;const start=page*20,stop=Math.min(arr.length,start+20);
 draw(arr);by('list').replaceChildren();
 for(const r of arr.slice(start,stop)){const row=by('list').insertRow();row.dataset.id=r[1];row.onclick=()=>pick(r);for(const x of [r[0],r[1],r[2],r[3]+(r[7]?' · '+r[7]:''),r[4],r[5],r[6]])row.insertCell().textContent=x;}
 by('back').disabled=!page;by('next').disabled=stop===arr.length;
 by('range').textContent=arr.length?(start+1)+'–'+stop+' of '+arr.length:'No matching members';
}
for(const ctl of [layout,floor,kind,q])ctl.oninput=()=>show();
by('back').onclick=()=>show(-1);by('next').onclick=()=>show(1);show();
</script></html>"""
page=template.replace('DETAILHERE',__import__('locator').load(d)).replace('ROWSHERE',''.join(rows)).replace('DATAHERE',json.dumps(members,separators=(',',':')).replace('<','\\u003c'))
(d/'index.html').write_text(page,encoding='utf-8')
print('index',len(page),'bytes',sum(map(len,members.values())),'members')
