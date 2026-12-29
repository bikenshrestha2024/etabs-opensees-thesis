"""M5 brace axial vectors at the actual wall peak. Evidence remains a load-path diagnostic."""
from pathlib import Path
import csv,json,math,collections,gzip,psutil,os,hashlib
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else: os.nice(15)
repo=Path.cwd()
out=repo.parent/'outputs'
pub=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'
p=pub/'REVIEW_37';u=pub/'U55_AUDIT'
def read(a):return json.loads(a.read_bytes())
def rows(f):
 with f.open(encoding='utf-8-sig',newline='')as h:return list(csv.DictReader(h))


import sys
if not __debug__:raise RuntimeError('Enable assertions')
work=Path(sys.argv[1])
peak=next(r for r in rows(p/'ReviewChecks.csv') if r['status']=='OVER')
assert peak['layout']=='M5'and peak['earthquake']=='Gorkha' and peak['direction']=='XY' and peak['storey']=='2'
tag=peak['run']
start=float(next(r['start_s']for r in rows(p/'Response.csv') if r['run']==tag))
target=float(peak['time_s'])-start
d=out/'Depth650_4000/Cases/M5'
model=d/'OpenSees_Complete_Model_Data_V118.json'
assert hashlib.sha256(model.read_bytes()).hexdigest()==peak['model_sha256']
m=read(model);xyz=m['nodes']
def get(path):
 with path.open(encoding='utf-8-sig')as f:
  rr=[r for r in csv.DictReader(f)if abs(float(r['time_s'])-target)<1e-8]
  assert len(rr)==1
  return rr[0]
folder=d/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/tag/'NONLINEAR_RC/XY'
trace=get(folder/'Brace_History.csv')
assert abs(float(get(folder/'Step_Performance.csv')['time_s'])-target)<1e-8
cols=get(folder/'Column_Axial_History.csv')
s=collections.defaultdict(list)
for b in m['frames']:
 if b['category']=='BRACE':
  lo,hi=sorted(b['nodes'],key=lambda n:xyz[str(n)][2])
  n=float(trace['B'+str(b['object'])+'_N_kN'])
  vec=[n*(y-x)/b['length'] for x,y in zip(xyz[str(lo)],xyz[str(hi)])]
  s[lo].append((str(b['object']),vec))
ci={min(b['nodes'],key=lambda n:xyz[str(n)][2]):str(b['object'])for b in m['frames'] if b['category']=='COLUMN'}
details=[]
for node,items in sorted(s.items()):
 x,y,z=xyz[str(node)]
 story=13 if z==48 else 25
 assert z in (48,95.8)
 col=ci.get(node)
 details.append(dict(record_s=target+start,node=node,x_m=x,y_m=y,z_m=z,legs=' '.join(k for k,_ in items),
   X_kN=sum(v[0]for _,v in items),Y_kN=sum(v[1]for _,v in items),Z_kN=sum(v[2]for _,v in items),
   column=col,compression_kN=cols[f'C{col}_S{story}_N_kN']if col else None,
   in_plan_above_target=int(x==12 and 6<=y<=12),basis='P36 M5 axial projection at lower node'))
assert sum(len(r)for r in s.values())==112
with (work/'M5AtPeak.csv').open('x',newline='',encoding='utf8')as f:
 w=csv.DictWriter(f,fieldnames=list(details[0]),lineterminator='\n')
 w.writeheader();w.writerows(details)
print([r for r in details if r['in_plan_above_target']])
