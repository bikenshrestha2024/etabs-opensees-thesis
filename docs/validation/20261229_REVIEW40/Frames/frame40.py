"""Offline, non-dispatching RC fibre input extractor. Use python -B frame40.py NEW_FOLDER."""
import os,math,json,gzip,hashlib,csv,sys
from pathlib import Path
from collections import defaultdict,Counter
if not __debug__:raise RuntimeError('Use assertions')
def read(f):return json.loads(f.read_bytes())
def rows(f):
 with f.open(encoding='utf-8-sig',newline='')as s:return list(csv.DictReader(s))
def sha(f):
 with f.open('rb')as s:return hashlib.file_digest(s,'sha256').hexdigest()
def raw(a):return json.dumps(a,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(a):return hashlib.sha256(raw(a).encode()).hexdigest()
def save(f,items):
 with f.open('x',newline='',encoding='utf8')as s:
  w=csv.DictWriter(s,list(items[0]),lineterminator='\n')
  w.writeheader();w.writerows(items)
def geom(f):
 with f.open('rb')as src:
  prefix,sep,_=src.read(10*2**20).partition(b'  "gravity":')
  assert sep
  return json.loads(prefix+b'"gravity":{}}')
def near(x,y):assert abs(x-y)<1e-7,(x,y)
def physical(f):
 return tuple(round(f['physical_'+k+'_m']*1000)for k in ('width','depth'))
def ident(q):
 shape,pts=q[:4],q[4]
 return digest((shape,q[5:],sorted(pts)))
def signature(q):
 return (q[0],*[float(v)for v in q[1:4]],sorted(tuple(round(v,8)for v in p)for p in q[4]),*[float(v)for v in q[5:]])
def match(q,record):
 kind,B,D,fc,pts,cover,hoop,pitch,*_=q
 assert (kind,B,D,fc,hoop,pitch,len(pts),True)==tuple(record[k]for k in ('kind','width_mm','depth_mm','fck_MPa','hoop_mm','spacing_mm','bars','core_confined'))
 near(sum(A for y,z,A in pts)/B/D,record['steel_ratio'])
 for a,limit in enumerate(record['fibre_points_m']['STEEL']):near(max(p[a]for p in pts)/1000,limit)
def row_record(code,sec):
 kind,w,h,fc,pts,cover,hoop,pitch,tie,nx,nz=sec
 return dict(id=code,kind=kind,width_mm=w,depth_mm=h,fck_MPa=fc,fy_MPa=550,cover_mm=cover,link_mm=hoop,
   pitch_mm=pitch,tie_bar_mm=tie,legs_y=nx,legs_z=nz,bars=len(pts),
   As_mm2=round(sum(t[2]for t in pts),6),fibres_y_z_mm_area_mm2=raw(pts))
def read_sections(folder,payload,*,legacy=False):
 """Return a map of zero-based frame index to the eleven arguments before torsion.
 Does not modify the payload. Refuses a cage without its paired geometry."""
 folder=Path(folder)
 check=read(folder/'Digest.json')
 for name in ('Sections.csv','Map.csv'):
  if sha(folder/name)!=check[name]:raise ValueError('Mechanical table drift')
 sections={}
 for q in rows(folder/'Sections.csv'):
  sec=(q['kind'],float(q['width_mm']),float(q['depth_mm']),float(q['fck_MPa']),
    [tuple(pt) for pt in json.loads(q['fibres_y_z_mm_area_mm2'])],
    *[float(q[v])for v in ('cover_mm','link_mm','pitch_mm','tie_bar_mm')],int(float(q['legs_y'])),int(float(q['legs_z'])))
  assert float(q['fy_MPa'])==550 and len(sec[4])==int(q['bars']) and q['id']not in sections
  sections[q['id']]=sec
 result={};column='witness_id' if legacy else 'matched_id'
 for q in rows(folder/'Map.csv'):
  sec=sections[q[column]];tags=json.loads(q['ordered_nodes'])
  ids=json.loads(q['indices'])
  assert len(tags)==len(ids)>0
  for i,nn in zip(ids,tags):
   f=payload['frames'][i]
   assert i not in result and str(f['object'])==q['member'] and f['category']==q['kind']==sec[0]
   assert f['nodes']==nn and (sec[1],sec[2])==physical(f), (q['member'],q['zone'],'wrong geometry')
   result[i]=sec
 assert len(result)==3750 and set(result)=={i for i,f in enumerate(payload['frames'])if f['category']in ('BEAM','COLUMN')}
 return result

def arm_inputs(folder,model_file,model_digest,plate_mm,*,legacy=False):
 """Material and boundary input data, no demand, resistance, approval or runner."""
 from components.nonlinear_time_history import wall_boundary_mapping as wm
 folder=Path(folder);model_file=Path(model_file)
 assert plate_mm in (36,55) and (not legacy or plate_mm==36)
 assert sha(model_file)==model_digest
 g=geom(model_file)
 frame=read_sections(folder,g,legacy=legacy)
 check=read(folder/'Digest.json')
 assert sha(folder/'WallAndHeader.json')==check['WallAndHeader.json']
 rc=read(folder/'WallAndHeader.json')
 for w in rc['walls']:
  w.update(plate_mm=float(plate_mm),net_mm=600.-plate_mm)
 src=wm.node_derived_pier_layout(g,model_digest)
 ids={i for r in src['piers']for i in r['source_shell_indices']}
 assert ids=={i for i,s in enumerate(g['shells'])if s['properties'].get('steel_plate_m')} and len(ids)==3200
 for i in ids:
  t=g['shells'][i]['properties']
  assert t['thickness']==.6 and t['steel_plate_m']==plate_mm/1000
 assert {r['id']for r in src['openings']}=={r['beam']for r in rc['coupling_beams']}
 rc['boundaries']=wm.designed_boundary_manifest(g,model_digest,rc['walls'])
 assert sha(model_file)==model_digest
 return frame,rc

def build(dest):
 for v in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[v]='1'
 if os.name=='nt':
  import psutil
  psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
 else:os.nice(15)
 repo=Path.cwd()
 sys.path.insert(0,str(repo))
 from components.nonlinear_time_history import depth650_sections as dp, wall_boundary_mapping as wm
 out=repo.parent/'outputs'; pub=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'
 p=pub/'REVIEW_37'
 wits=rows(pub/'REVIEW_38/Windows.csv')
 assert len(wits)==42
 sets={r['layout']:r for r in rows(pub/'REVIEW_39/Assembled.csv')}
 trial={q['layout']:q for q in rows(out/'Study33/Cages/Summary.csv')}
 robust=defaultdict(list)
 for r in rows(p/'RobustFit_Bars.csv'):
  b=r['beam'];zone=r['zone']
  zone=r['wall_end']if zone=='WALL' else ('START'if r['wall_end']=='END'else 'END')if zone=='EXTERIOR' else 'MIDDLE'
  # Grid pitch in Study37 was 508/6. Recover the analytic grid, not rounded CSV.
  u=float(r['u_mm']);di=float(r['dia'])
  if di==40:
   loc=round(6*u/508)*508/6
   assert abs(loc-u)<.001
   u=loc
  robust[b,zone].append((u,float(r['relative_z_mm']),math.pi*di**2/4))
 routes={(r['beam'],r['end']):r for r in rows(p/'Routing_Routes.csv')}
 shift={k for k,z in routes};assert len(shift)==36 and len(robust)==12
 def overlay(q):
  key=q['beam'],q['zone']
  if key in robust:
   return 'R1168',('BEAM',1168.,1168.,45.,robust[key],40.,16.,75.,40.,8,5)
  if key[0]in shift:
   if key[1]=='MIDDLE':
    assert q['inward_mm']==0 and q['top']==[5,40,1] and q['bottom']==[13,40,1]
    mid=dict(q,width_mm=1175,depth_mm=1175,top_effective_mm=1114,bottom_effective_mm=1114)
    return 'Shift55-middle',dp._beam(mid,25.)
   r=routes[key]
   i,j,t,b,h=[float(r[v])for v in ('inner_mm','outer_mm','top_mm','bottom_mm','side_offset_mm')]
   pts=[(x,587.5-z,math.pi*400)for x in (-j,-i,0.,i,j)for z in (t,b)]
   pts.extend((x,587.5-float(r[s]),math.pi*100)for x in (-h,h)for s in ('row1_mm','row2_mm','row3_mm'))
   return 'Shift55-end',('BEAM',1175.,1175.,45.,pts,25.,16.,75.,40.,8,5)
  return 'TrialF',dp._beam(q,25.)
 sections={};index=[];sources=[];history=[]
 def code(sec):
  z=signature(sec)
  assert len(z[4])==len(set((v[0],v[1])for v in z[4]))
  assert all(min(z[1]/2-abs(x),z[2]/2-abs(y))-math.sqrt(a/math.pi)+1e-6>=z[5]+z[6] for x,y,a in z[4])
  # Keep the original numerical precision and order in the section catalogue.
  id0=ident(z)[:16]
  if id0 in sections:assert signature(sections[id0])==z
  else:sections[id0]=sec
  return id0
 wall_keys=('pier','stack','z_m','length_mm','thickness_mm','end_zone_mm','fck_MPa','end_hoops','end_bars','horizontal_bars',
            'web_bars','web_ratio','horizontal_ratio','end_ratio')
 header_keys=('beam','diagonal_bars','diagonal_provided_mm2','diagonal_angle_deg','diagonal_hoops_mm','design_strength_kN','fck_MPa')
 for name in sorted(sets):
  ref=sets[name];src=trial[name]
  cfg=out/'Study39/U55/Cases'/name
  filename='OpenSees_Complete_Model_Data_V118.json'
  fresh=cfg/filename;orig=out/'Depth650_4000/Cases'/name
  f=out/'Study33/Cages'/name/'FrameSections.json.gz'
  cc=out/'Cage17'/name/'CandidateSections.json.gz'
  assert sha(f)==src['frame_sha256'] and sha(cc)==src['cage17_sha256'] and sha(fresh)==ref['model_sha256']
  t=json.loads(gzip.decompress(f.read_bytes()));c17=json.loads(gzip.decompress(cc.read_bytes()))
  assert t['trial']=='F'and t['layout']==name and t['approved']is False and t['steel_fy_MPa']==550
  data=geom(fresh);old_digest=sha(orig/filename)
  runs=[w for w in wits if w['layout']==name]
  assert len(runs)==6
  modelhashes=set();designhashes=set()
  for w in runs:
   dr=orig/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/w['run']
   path=dr/'Reinforcement_Design.json';z=dr/'NONLINEAR_RC'/w['direction']/'Designed_Reinforcement_In_Model.json'
   ledger=read(z)
   assert sha(dr/'Inputs.json')==w['inputs_sha256'] and old_digest==w['model_sha256']
   assert ledger['design_sha256']==sha(path) and ledger['frame_elements']==3750
   assert ledger['frame_cores_confined']=={'BEAM':True,'COLUMN':True} and ledger['steel_fy_MPa']==550
   assert ledger['pier_ends_confined_beyond_the_design']==132 and ledger['wall_shells_with_steel_plate']==3200
   modelhashes.add(digest(ledger));designhashes.add(ledger['design_sha256'])
   history.append(dict(layout=name,run=w['run'],model=old_digest,design=ledger['design_sha256'],installed=sha(z),boundary=sha(dr/'Wall_Boundary_Zones.json')))
  assert len(modelhashes)==len(designhashes)==1
  a=read(path);assert a['model_sha256']==old_digest
  m=read(dr/'Wall_Boundary_Zones.json')
  recreated=wm.designed_boundary_manifest(data,ref['model_sha256'],a['walls'])
  assert raw(dict(m,model_sha256=ref['model_sha256']))==raw(recreated)
  def fields(items,keys):return [{k:r[k]for k in keys}for r in items]
  common=dict(steel_fy_MPa=a['steel_fy_MPa'],witness_rebar_law=ledger['steel_law'],confine_all_ends=True,
    walls=fields(a['walls'],wall_keys),coupling_beams=fields(a['coupling_beams'],header_keys))
  assert common['walls']==fields(c17['walls'],wall_keys)
  assert common['coupling_beams']==fields(c17['coupling_beams'],header_keys)
  assert len(common['walls'])==225 and len(common['coupling_beams'])==100
  key=digest(common)
  if not index:canonical=common
  else:assert key==digest(canonical)
  layouts={int(q['section_tag']):q for q in ledger['layouts']if 'section_tag'in q}
  binding=[]
  for member,group in [('BEAM','beams'),('COLUMN','columns')]:
   for old,new in zip(a[group],t[group],strict=True):
    label=member.lower()
    assert old[label]==new[label]
    v=old[label]
    zone=old.get('zone','')
    if member=='BEAM':
     ids=old['segments'];assert ids==new['segments']and zone==new['zone']
     before=dp._beam(old,25)
     trialf=dp._beam(new,25)
     points=t['beam_bar_centres_mm'][v+'_'+zone]
     assert sorted((round(x,7),round(y,7),round(A,7))for x,y,A in trialf[4])==sorted((round(x,7),round(y,7),round(math.pi*d*d/4,7))for x,y,d in points)
     source,after=overlay(new)
    else:
     ids=[old['segment']];assert ids==[new['segment']]
     before=dp._column(old,40);source='TrialF';after=trialf=dp._column(new,40)
    nodes=[]
    for i in ids:
     gm=data['frames'][i];nodes.append(gm['nodes'])
     assert gm['category']==member and str(gm['object'])==v
     assert physical(gm)==after[1:3],(physical(gm),after[1:3])
     match(before,layouts[ledger['frame_section'][str(i)]])
    binding.append(dict(kind=member,member=v,zone=zone,indices=raw(ids),ordered_nodes=raw(nodes),source=source,witness_id=code(before),
      trialF_id=code(trialf),matched_id=code(after),width_change=int(before[1:3]!=after[1:3]),
      bar_change=int(signature(before)[4]!=signature(after)[4]),hoop_change=int(before[6:8]!=after[6:8]or before[9:]!=after[9:])))
  assert len(binding)==2228
  if not index:index=binding
  else:assert binding==index
  sources.append(dict(layout=name,legacy_model=old_digest,r39_model=ref['model_sha256'],frame=sha(f),cage17=sha(cc),common_wall_header=key,
    boundary_panels=len(recreated['panels']),witness_windows=len(runs),width_changes=sum(x['width_change']for x in binding),
    bar_changes=sum(x['bar_change']for x in binding),hoop_changes=sum(x['hoop_change']for x in binding),
    total_changed=sum(x['witness_id']!=x['matched_id']for x in binding),receiver_zones=sum(x['source']!='TrialF'for x in binding)))
  print(name,'verified',flush=True)
  del data,a,ledger,m,recreated,t,c17
 assert len(sources)==7
 dest.mkdir(parents=True,exist_ok=False)
 save(dest/'Sources.csv',sources);save(dest/'Witnesses.csv',history)
 save(dest/'Map.csv',index)
 save(dest/'Sections.csv',[row_record(k,q)for k,q in sections.items()])
 (dest/'WallAndHeader.json').write_text(raw(canonical)+'\n',encoding='utf8')
 (dest/'Digest.json').write_text(raw({n:sha(dest/n)for n in ('Sections.csv','Map.csv','WallAndHeader.json')})+'\n',encoding='utf8')
 print('templates',len(sections),sources[0])
if __name__=='__main__':build(Path(sys.argv[1]))
