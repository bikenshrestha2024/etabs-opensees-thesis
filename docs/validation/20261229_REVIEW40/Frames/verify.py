"""Verify legacy fibre placement and matched-table reuse without running any saved script."""
import os,sys,re,math,hashlib
from pathlib import Path
from collections import Counter
import frame40 as f
if __name__!='__main__':raise RuntimeError('Verification script is standalone')
for v in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[v]='1'
if os.name=='nt':
 import psutil
 psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:os.nice(15)
repo=Path.cwd();sys.path.insert(0,str(repo))
from components.nonlinear_time_history import wall_boundary_mapping as wm
from components.nonlinear_time_history import wall_steel_plates as wp
out=repo.parent/'outputs';dest=Path(sys.argv[1])
def clean(pts):return sorted(tuple(round(v,7)for v in pt)for pt in pts)
def script_check(script,history,sec):
 # Read only section and fibre numeric literals. Never import or evaluate the export.
 current=None;found={};h=hashlib.sha256()
 tag_rx=re.compile(rb"ops\.section\('Fiber', (3[0-9]{5}),")
 tags={int(v)for v in history['frame_section'].values()}
 with script.open('rb')as fd:
  for ln in fd:
   h.update(ln)
   if ln.startswith(b'ops.section('):
    m=tag_rx.match(ln)
    current=int(m.group(1))if m and int(m.group(1))in tags else None
    if current:
     assert current not in found
     found[current]=[]
   if current and ln.startswith(b'ops.fiber('):
    y,z,a,t=ln.split(b'(',1)[1].split(b')',1)[0].split(b',')
    assert int(t)==history['bar_material_tag']
    found[current].append((float(y)*1000,float(z)*1000,float(a)*1e6))
 assert set(found)==tags
 found={k:clean(v)for k,v in found.items()}
 unique=set()
 for idx,tag in history['frame_section'].items():
  if tag in unique:continue
  assert found[int(tag)]==clean(sec[int(idx)][4]),(tag,idx)
  unique.add(tag)
 return h.hexdigest(),len(tags),sum(len(x)for x in found.values())
def geometric_p36(g):
 # Temporary in-memory geometry-only test, never a mass model.
 for p in g['shells']:
  a=p['properties']
  if a.get('steel_plate_m'):
   assert a['steel_plate_m']==.055
   a['steel_plate_m']=.036
def mechanical(rows):
 return f.digest({k:f.signature(v)for k,v in rows.items()})
evidence=[];audit=[]
wits=f.rows(dest/'Witnesses.csv')
for r in f.rows(dest/'Sources.csv'):
 m=r['layout'];case=out/'Depth650_4000/Cases'/m
 fname='OpenSees_Complete_Model_Data_V118.json'
 old,oldrc=f.arm_inputs(dest,case/fname,r['legacy_model'],36,legacy=True)
 future=out/'Study39/U55/Cases'/m/fname
 new,rc=f.arm_inputs(dest,future,r['r39_model'],55)
 assert f.raw(dict(oldrc['boundaries'],model_sha256=r['r39_model']))==f.raw(rc['boundaries'])
 assert all(w['net_mm']==545 for w in rc['walls']) and all(w['net_mm']==564 for w in oldrc['walls'])
 assert len(new)==len(old)==3750
 diff=Counter(new[i][0]for i in sorted(old)if f.signature(old[i])!=f.signature(new[i]))
 g=f.geom(future)
 rejected=False
 try:f.read_sections(dest,g,legacy=True)
 except AssertionError:rejected=True
 assert rejected
 geometric_p36(g)
 same=f.read_sections(dest,g)
 assert same==new
 # Boundary geometry must be independent of plate thickness.
 assert f.raw(wm.designed_boundary_manifest(g,r['r39_model'],oldrc['walls']))==f.raw(rc['boundaries'])
 del g
 assert wp.E==200e6 and wp.FY==345
 for w in rc['walls']:
  rat=[w[u] for u in ('horizontal_ratio','web_ratio')]+[w['end_ratio']if w['end_bars']else w['web_ratio']]
  for thick in [36,55]:
   result=wp.concrete_only(600.,thick,*rat)
   for gross,net in zip(rat,result[1:],strict=True):f.near(600*gross,(600-thick)*net)
 audit.append(dict(layout=m,legacy_frame_hash=mechanical(old),matched_frame_hash=mechanical(new),geometry_probe_equal=(new==same),
    mismatched_legacy_rejected=rejected,changed_beam_elements=diff['BEAM'],changed_column_elements=diff['COLUMN'],
    boundary_panels=len(rc['boundaries']['panels']),plate_fy_MPa=wp.FY,plate_E_MPa=wp.E/1000))
 h0=None
 for w in wits:
  if w['layout']!=m:continue
  root=case/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/w['run']
  folder=root/'NONLINEAR_RC'/w['run'].split('_')[2]
  summary=folder/'Designed_Reinforcement_In_Model.json'
  assert f.sha(summary)==w['installed']
  h=f.read(summary)
  if h0 is None:
   h0=h
   for i in old:
    tag=h['frame_section'][str(i)]
    assert old[i]==old[next(int(j)for j,t in h['frame_section'].items()if t==tag)]
  else:assert h==h0
  sha,tags,bars=script_check(folder/'Direct_OpenSeesPy_Model.py',h,old)
  evidence.append(dict(layout=m,run=w['run'],script=sha,section_tags=tags,bars_across_unique_sections=bars))
 print(m,diff,tags,bars,flush=True)
assert len(evidence)==42 and len(audit)==7
assert len({r['matched_frame_hash']for r in audit})==1
assert not any('openseespy' in k for k in sys.modules)
for name,data in [('ScriptAudit',evidence),('Probe',audit)]:
 p=dest/(name+'.csv')
 if p.exists():assert f.rows(p)==[{k:str(v)for k,v in q.items()}for q in data]
 else:f.save(p,data)
