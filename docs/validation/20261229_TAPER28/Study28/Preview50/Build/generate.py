"""Assemble Preview50 in an empty results directory. Call from repository root."""
from pathlib import Path
import csv,os,sys,json,math,shutil,hashlib
from collections import Counter,defaultdict
import psutil,time
sys.path.insert(0,str(Path.cwd()))
os.environ['OPENSEES_LINTEL_FY_MPA']='550'
from components.model import outrigger_layout as L,damper_hosts as dh,common_sections as CS
from components.model.assembly import prepare_complete_export
from components.model.input_identity import geometry_sha256
from components.model.run_all_checks import study_site_values,FOLDER,SITE
from components.inputs.output_contract import atomic_json
from components.shared.file_hashing import sha256_file as sha
from components.nonlinear_time_history import wall_steel_plates as wp
from components.ui.opensees_studio_case import load_case
root=Path(__file__).resolve().parents[1]
parent=root.parent.parent/'Depth650_4000'
levels=[3.8 if i in (13,25) else 4. for i in range(1,26)]
plates=[55,55,50,45,40]+[36]*20
def read(p):return json.loads(p.read_bytes())
def rows(p):
 with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def save(p,data):
 with p.open('w',encoding='utf-8',newline='')as f:
  w=csv.DictWriter(f,list(data[0]),lineterminator='\n');w.writeheader();w.writerows(data)
def verifydevices(src,dest,oldhash,model,cf,mi):
 if not cf['outrigger_layout']['damped']:return []
 ci=sha(dest/L.CONFIG)
 ref=read(dh.review_path(src,oldhash))
 assert ref['identity']['model_sha256']==oldhash and ref['identity']['config_sha256']==sha(src/L.CONFIG)
 assert ref['layout']==src.name and ref['selected']==CS.DAMPER
 proposed=ref['proposed']
 steel={r['object'] for r in model['frames'] if r['category']=='BRACE' and r['properties'].get('round_m')!=[.4064,.02]}
 assert {x['source_frame'] for x in proposed}==steel and len(steel)==len(proposed)
 review=dict(active=False,identity=dict(model_sha256=mi,config_sha256=ci,source_edb_sha256=None),layout=src.name,proposed=proposed,selected=CS.DAMPER,grid=[],sources={},archive='',scope='Preview50 numerical comparison only. Replace host diagonals. No parallel elastic brace.')
 path=dh.review_path(dest,mi)
 path.parent.mkdir(parents=True,exist_ok=True)
 atomic_json(path,review)
 assert set(dh.trial_hosts(dest,mi,ci,cf))==steel
 return proposed
def build(name):
 assert __debug__ and name in [f'M{i}'for i in range(7)]
 src=parent/'Cases'/name
 dest=root/'Cases'/name
 ref=next(k for k in rows(parent/'Build/InstalledDesigns.csv') if k['layout']==name)
 oldhash=sha(src/L.MODEL);ci=sha(src/L.CONFIG)
 assert oldhash==ref['model_sha256'] and ci==ref['config_sha256']
 old=read(src/L.MODEL);cfg=read(src/L.CONFIG)
 assert cfg['storey_heights_mm']==[round(1000*v)for v in levels] and cfg['roof_trial']['reinforcement_trial_MPa']==550
 assert math.isclose(sum(levels),99.6)
 trial=cfg['core_trial'];mapping={};areas=Counter()
 assert trial['wall_plate_mm']==36
 for s in old['shells']:
  if s['properties'].get('steel_plate_m'):
   assert s['properties']['steel_plate_m']==.036 and s['properties']['thickness']==.6
   z=min(old['nodes'][str(n)][2]for n in s['nodes'])
   i=next(i for i in range(25)if z<sum(levels[:i+1])-1.e-6)
   assert mapping.setdefault(str(s['object']),plates[i])==plates[i]
   areas[i]+=s['area']
 assert math.isclose(sum(areas.values()),3386.4)
 assert set(mapping).isdisjoint(map(str,trial['beam_shell_objects']))
 trial.update(plate_by_object_mm=mapping,plate_schedule_mm=plates,chs_basis='CHS_IS800_PIN_V1',
              brace_assumption='E 200 GPa, K=1 full inverted V leg, IS 800 b sensitivity. Connection review required.')
 cfg['member_scope'].update(study='Preview50',parent=oldhash)
 cfg['roof_trial']['scope']='Preview50 lower-wall plate change. D + L with accessible roof. Fe550.'
 dest.mkdir(parents=True,exist_ok=False)
 for fn in (L.METADATA,L.ASSIGNMENTS,L.MATERIALS,L.TOPOLOGY,L.LOADS):
  if (src/fn).is_file():shutil.copyfile(src/fn,dest/fn)
 atomic_json(dest/L.CONFIG,cfg)
 _,rep=prepare_complete_export(dest)
 if not rep.get('elastic_assembled'):raise ValueError(str(rep.get('assembly_errors'))[:800])
 d=read(dest/L.MODEL)
 assert d['config_sha256']==sha(dest/L.CONFIG)
 for k in ('nodes','supports','diaphragms'):assert d[k]==old[k],k
 for x,y in zip(old['frames'],d['frames'],strict=True):
  if y['properties'].get('chs_basis'):
   assert x['category']=='BRACE' and y['properties']['round_m']==[.4064,.02]
   assert y['properties']['E']==200000000 and math.isclose(x['properties']['E'],210000000)
   assert math.isclose(y['properties']['G'],200000000/2.6)
   x['properties'].update({k:y['properties'][k] for k in ('E','G','chs_basis')})
  assert x==y,(x,y)
 assert geometry_sha256(d)==geometry_sha256(old)
 for x,y in zip(old['shells'],d['shells'],strict=True):
  if x['properties'].get('steel_plate_m'):
   x['properties']['steel_plate_m']=mapping[str(x['object'])]/1000
  assert x==y,(x,y)
 for k in old['unfactored_patterns']:
  if k!='Self Weight':assert d['unfactored_patterns'][k]==old['unfactored_patterns'][k]
 dw=sum(areas[i]*(plates[i]-36)*.001*(wp.WEIGHT-24.992618) for i in areas)
 assert abs(dw-459.82039688)<1.e-6
 assert abs(d['total_downward_load_kN']-old['total_downward_load_kN']-dw)<1.e-5, d['total_downward_load_kN']-old['total_downward_load_kN']
 mi=sha(dest/L.MODEL)
 receipt=read(src/L.RECEIPT);receipt.update(model_sha256=mi,taper_parent=oldhash)
 atomic_json(dest/L.RECEIPT,receipt)
 site=study_site_values(src)
 (dest/FOLDER).mkdir(exist_ok=True,parents=True)
 atomic_json(dest/FOLDER/SITE,site)
 proposed=verifydevices(src,dest,oldhash,d,cfg,mi)
 legmap=defaultdict(list)
 for k in proposed:legmap['FVD',k['node_j']].append(k['node_i'])
 for f in d['frames']:
  if f['category']=='COLUMN':assert f['physical_depth_m']==f['physical_width_m']==1.3
  if f['category']=='BEAM':assert f['physical_width_m']<=f['physical_depth_m']
  if f['category']=='BRACE' and f['properties'].get('round_m')==[.4064,.02]:
   a,b=sorted(f['nodes'],key=lambda n:d['nodes'][str(n)][2]);legmap['CHS',b].append(a)
 pairs=[]
 for (what,node),bis in legmap.items():
  left,right=bis
  A,B,C=[d['nodes'][str(n)]for n in (left,right,node)]
  assert math.isclose(math.dist(A,B),6) and math.isclose(A[2],B[2]) and math.isclose(C[2]-A[2],3.8)
  assert all(math.isclose((A[i]+B[i])/2,C[i],abs_tol=1e-6)for i in (0,1))
  assert sum(node in e['nodes']and e['category']=='BEAM'for e in d['frames'])==2
  pairs.append(dict(layout=name,kind=what,lower_i=left,lower_j=right,apex=node,top_z=C[2],bay_m=6.,rise_m=3.8,leg_m=math.dist(A,C)))
 assert len(pairs)*2==int(ref['brace_count'])+int(ref['devices']),(len(pairs),ref)
 if pairs:save(root/'Build'/f'Pairs{name}.csv',pairs)
 case=load_case(dest)
 import gravity
 r=gravity.inspect(case)
 assert r['layout']==name and r['plated_piers']==225
 assert Counter(a[0]for a in wp.of_piers(d,mi).values())=={55.:18,50.:9,45.:9,40.:9,36.:180}
 save(root/'Build'/f'Source{name}.csv',[r])
 out=dict(**r,net_change_kN=dw,config=sha(dest/L.CONFIG),parent=oldhash,CHS=int(ref['brace_count']),FVD=int(ref['devices']),pairs=len(pairs))
 atomic_json(root/'Build'/f'Built{name}.json',out)
 print(name,mi,dw,len(pairs),flush=True)
if __name__=='__main__':
 if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
 for name in sys.argv[1:]:
  if psutil.virtual_memory().available<2.1*2**30:raise MemoryError('Keep the seven workers clear')
  build(name)
