"""Replay both endpoint cuts in each target segment from the signed ESM SLS static CSVs only."""
import csv,json,gzip,hashlib,math,os,psutil
from pathlib import Path
if os.name=='nt': psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
if not __debug__ or psutil.virtual_memory().available<=1.55*2**30: raise RuntimeError('Check memory or assertions')
here=Path(__file__).resolve().parent
out=here.parents[2]
case=out/'Taper17/Cases/M6'
base=out/'Cage17/M6'
def rows(p):
 with p.open(encoding='utf-8-sig',newline='') as f:yield from csv.DictReader(f)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,data):
 with (here/p).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=data[0])
  w.writeheader()
  w.writerows(data)
record,=rows(here.parent/'Models.csv')
mp=case/'OpenSees_Complete_Model_Data_V118.json'
sp=base/'CandidateSections.json.gz'
assert sha(mp)==record['model_sha256'] and sha(sp)==record['sections_sha256'] and record['layout']=='M6'
p=json.loads(mp.read_bytes())
sec=json.loads(gzip.decompress(sp.read_bytes()))
targets={(r['beam'],r['zone']):r for r in rows(base/'Beams.csv') if float(r['strength_use'])>1}
assert set(targets)=={('795','END'),('798','START'),('799','START'),('802','END')}
info={}
for b in sec['beams']:
 key=(b['beam'],b['zone'])
 if key not in targets:continue
 i,=b['segments']
 fr=p['frames'][i]
 v=fr['nodes'][0 if b['zone']=='START' else 1]
 assert str(fr['object'])==b['beam'] and b['Mr_hogging_kNm']==b['Mr_sagging_kNm']
 wall=sorted(str(q['object']) for q in p['shells'] if q['category']=='SHEAR WALL' and v in q['nodes'])
 assert wall and not any(q['category']=='COLUMN' and v in q['nodes'] for q in p['frames'])
 info[str(i+100001)]=(b,v,wall)
data=[]
for rec in rows(here.parent/'Sources.csv'):
 if not rec['action'].startswith('ESM_SLS_') or not rec['path'].endswith('/Native_Member_Actions.csv'):continue
 f=case/rec['path']
 assert sha(f)==rec['sha256'] and rec['model_sha256']==record['model_sha256'] and rec['config_sha256']==record['config_sha256']
 for x in rows(f):
  if x['tag'] not in info:continue
  b,v,wall=info[x['tag']]
  assert x['combination']==rec['action'] and x['scope']=='CONCURRENT_SIGNED_STATIC_ACTIONS' and x['object']==b['beam']
  M,T=map(float,(x['My_kNm'],x['T_kNm']))
  mr=b['Mr_hogging_kNm']
  def ratio(k):return (k*abs(M)+abs(T)*(1+b['depth_mm']/b['width_mm'])/1.7)/mr
  data.append(dict(layout='M6',method='ESM_SLS',beam=b['beam'],zone=b['zone'],node=v,xyz_m=p['nodes'][str(v)],wall_shells=' '.join(wall),
       action=rec['action'],tag=x['tag'],cut=x['cut'],station_m=x['station_m'],My_kNm=M,T_kNm=T,Mr_kNm=mr,raw=ratio(1),selector_1p005=ratio(1.005),review_1p05=ratio(1.05),
       source_sha256=rec['sha256'],model_sha256=record['model_sha256'],section_sha256=record['sections_sha256']))
assert len(data)==64
control=[]
for key,old in sorted(targets.items()):
 r=[x for x in data if (x['beam'],x['zone'])==key]
 assert len(r)==16
 x=max(r,key=lambda a:a['review_1p05'])
 assert x['action'].replace('_POS_','_PM_').replace('_NEG_','_PM_')==old['critical_flex']
 assert math.isclose(float(old['moment_use']),x['review_1p05'],rel_tol=1e-12)
 assert x['raw']==max(a['raw'] for a in r) and x['selector_1p005']==max(a['selector_1p005'] for a in r)
 control.append(x)
 print(key,x['node'],x['action'],x['cut'],x['raw'],x['selector_1p005'],x['review_1p05'])
save('Signed.csv',data)
save('Governing.csv',control)
