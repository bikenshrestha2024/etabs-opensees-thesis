"""Offline verification of the published case ZIPs and Loma Prieta summary. No solver imports."""
import csv, io, gzip, hashlib, json, math, sys, zipfile
from collections import Counter
from pathlib import Path
if not __debug__:raise RuntimeError("Run with assertions enabled")
path=Path(__file__).resolve().parent
root=path.parents[2]
report=root/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17'
evidence=path/'Taper17/Evidence'
def read(name):
 with (report/(name+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def check(z):
 h=json.loads(z.read('Files.json'))
 assert set(z.namelist())==set(h)|{'Files.json'}
 for key,info in h.items():
  assert hashlib.sha256(z.read(key)).hexdigest()==info['included_sha256']
 return h
base=read('Taper17_inputs')
assert len({r['model_sha256']for r in base})==len(base)==7
for r,section in zip(base,read('Sections'),strict=True):
 name=r['layout']; assert r['model_sha256']==section['model_sha256']
 with zipfile.ZipFile(evidence/(name+'.zip'))as z:
  h=check(z)
  mf='OpenSees_Complete_Model_Data_V118.json';cf='OpenSees_Complete_Model_Config_V118.json'
  assert h[mf]['original_sha256']==h[mf]['included_sha256']==r['model_sha256']
  cfg=json.loads(z.read(cf));m=json.loads(z.read(mf))
  assert h[cf]['original_sha256']==r['config']==m['config_sha256']
  assert cfg['member_scope']['layout']==name and cfg['member_scope']['study']=='Taper17'
  assert cfg['storey_heights_mm']==[3800 if i in (13,25) else 4000 for i in range(1,26)]
  assert cfg['core_trial']['plate_schedule_mm']==[55,55,45,45]+[36]*21
  assert cfg['roof_trial']['reinforcement_trial_MPa']==550 and cfg['roof_trial']['roof_live_kPa']==1.5
  c=Counter()
  for s in m['shells']:
   v=s['properties'].get('steel_plate_m')
   if v:
    z0=min(m['nodes'][str(n)][2] for n in s['nodes'])-m['base_z_m']
    assert v==(.055 if z0<7.999 else .045 if z0<15.999 else .036)
    c[v]+=1
  assert c=={.055:256,.045:256,.036:2688}
  assert all(f['physical_width_m']<=f['physical_depth_m'] for f in m['frames']if f['category']=='BEAM')
  assert sum(f['category']=='BRACE' and f['properties'].get('round_m')==[.4064,.02] for f in m['frames'])==int(r['CHS'])
  if int(r['FVD']):
   dv=json.loads(z.read('Inverted_V_Review.json'))
   assert len(dv['proposed'])==int(r['FVD']) and dv['identity']['model_sha256']==r['model_sha256']
  a=json.loads(gzip.decompress(z.read('CandidateSections.json.gz')))
  assert a['model_sha256']==r['model_sha256'] and a['approved'] is False
  assert int(section['beam_zones_revised'])==22 and float(section['max_rho_pct'])<4.4
  del m,a
p=read('Inverted_V')
assert len(p)==188 and all(math.isclose(float(x['leg_m']),math.hypot(3,3.8)) for x in p)
with zipfile.ZipFile(evidence/'M0_gravity.zip')as z:
 check(z)
 g=json.loads(z.read('Direct_OpenSees_Gravity_Summary.json'))
 assert g['ok'] and g['support_count']==32 and abs(g['global_vertical_residual_kN'])<1e-5
 assert math.isclose(g['total_vertical_reaction_kN'],float(base[0]['full_D_L_kN']))
e=read('Loma_energy');dev=read('Loma_devices');m=read('Loma_manifest');rows=read('Loma_response')
assert len(e)==len(m)==14 and sum(int(v['states'])for v in e)==38822
assert len(dev)==160 and all(float(x['work_kJ'])>0 for x in dev)
assert len(read('Loma_floor_profiles'))==700
for d in e:
 k=(d['layout'],d['direction'])
 def matches(r):return (r['layout'],r['direction'])==k
 assert sum(matches(x) for x in m)==1 and next(x for x in m if matches(x))['model_sha256']==next(x for x in base if x['layout']==k[0])['parent']
 assert {x['axis'] for x in rows if matches(x) and x['extent']=='as_saved'}=={'X','Y'}
 assert math.isclose(sum(float(x['work_kJ'])for x in dev if matches(x)),float(d['registered_device_kJ']),abs_tol=1e-6)
print("Verified 7 distinct assemblies, 188 inverted V pairs, M0 gravity, 14 original histories and 160 device records.")
