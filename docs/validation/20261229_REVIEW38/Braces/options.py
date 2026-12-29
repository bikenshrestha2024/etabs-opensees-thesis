"""Compare fixed-action alternative CHS and receiver sensitivities from repo root.
No revised analysis or approval. Run after audit.py with the same destination.
"""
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
def save(name,data):
 with (work/(name+'.csv')).open('x',encoding='utf8',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
  w.writeheader();w.writerows(data)
def compressed(name):
 with gzip.open(repo/f'docs/validation/20261229_REVIEW37/{name}.csv.gz','rt',encoding='utf-8-sig',newline='')as h:return list(csv.DictReader(h))
def near(x,y):assert math.isclose(float(x),float(y),rel_tol=1e-7,abs_tol=1e-7),(x,y)
def section(D,t,fy,K):
 area=math.pi*t*(D-t);rg=math.sqrt((D*D+(D-2*t)**2)/16)
 kr=K*L*1000/rg
 rel=kr/math.pi*math.sqrt(fy/200000)
 phi=.5*(1+.34*(rel-.2)+rel*rel)
 chi=min(1.,1/(phi+math.sqrt(phi**2-rel**2)))
 td=fy*area/1100
 return area,kr,td,td*chi
L=math.hypot(3,3.8)
base=section(406.4,20,345,1)
near(base[3],6839.121227398381)
a0=base[2]*1.1*1.25*3.8/L
r=rows(p/'Beam_RobustChecks.csv')
other=compressed('Shifted/Zones')
g={(d['layout'],d['beam']):d for d in compressed('Beam/LocalActions')}
legs=rows(work/'Legs.csv');windows=rows(work/'Windows.csv');pairs=rows(work/'Pairs.csv')
assert (len(legs),len(windows),len(pairs)) in [(1592,28,796),(1776,30,888)]
dcs=[row for row in rows(p/'Peaks.csv') if row['trial']=='F' and row['member']=='Brace']
assert len(dcs)==50
for row in pairs:
 near(abs((float(row['Nleft_at_V'])+float(row['Nright_at_V']))*3.8/L),row['Vabs_kN'])
 near(abs((float(row['Nleft_at_H'])-float(row['Nright_at_H']))*3/L),row['Habs_kN'])
def stress(z,W,option):
 if option=='wall':
  h=1168;depth=1092;pg=float(z['pull_kN'])
  j=g[z['layout'],z['beam']]
  l,r=float(j['left_m']),float(j['right_m'])
  react=W*max(l,r)/(l+r)+float(j['all_gravity_kN']) if pg else 0.
  v=1.05*max(react,float(z['V_direct_kN']),float(z['V_capacity_kN']))
  old=float(z['stress'])
 else:
  h=1175;depth=min(float(z['effective_mm']),float(z['d_bottom_mm']))
  pg=float(z['unbalance_kN'])
  react=float(z['pull_shear_kN'])+(W-a0)/2 if pg else 0.
  v=1.05*max(react,float(z['V_direct_kN']),float(z['capacity_kN']))
  old=float(z['tau_MPa'])/4
 use=(v+1600*float(z['T_kNm'])/h)*1000/(4*h*depth)
 if pg:near(pg,a0)
 if math.isclose(W,a0):near(use,old)
 return use
results=[]; details=[]
for D,t,fy,K in [(406.4,20,345,1),(406.4,20,345,1.2),(406.4,20,335,1),(406.4,20,350,1),(406.4,18,345,1),(406.4,19,345,1),(406.4,22,345,1),(355.6,20,345,1)]:
 area,kr,td,cd=section(D,t,fy,K)
 W=1.25*td*1.1*3.8/L
 for row in dcs:
  tension=row['check']=='Tension'
  force=float(row['ratio'])*base[2 if tension else 3]
  details.append(dict(D_mm=D,t_mm=t,fy_MPa=fy,K=K,layout=row['layout'],method=row['method'],check=row['check'],member=row['location'],case=row['case'],load_kN=force,use=force/(td if tension else cd)))
 peak=max(details[-len(dcs):],key=lambda q:q['use'])
 results.append(dict(D_mm=D,t_mm=t,fy_MPa=fy,K=K,area_mm2=area,EA_over_base=area/base[0],
  KL_over_r=kr,limit_KL_over_r=6*math.sqrt(200000/fy),Dt=D/t,design_t_kN=td,design_c_kN=cd,
  gross_yield_kN=td*1.1,nominal_c_kN=cd*1.1,local_brace_screen=peak['use'],layout=peak['layout'],member=peak['member'],case=peak['case'],
  pull_kN=W,connection_proxy_kN=1.1*1.25*td*1.1,one_leg_floor_kN=W*3/3.8,
  R1168_stress=max(stress(z,W,'wall')for z in r),Shift55_stress=max(stress(z,W,'other')for z in other),status='HELD'))
save('Options',results);save('Methods',details)
t=[]
for k in sorted({x['layout']for x in windows}):
 w=[q for q in windows if q['layout']==k];b=[q for q in legs if q['layout']==k]
 high=max(w,key=lambda q:float(q['Habs_kN']));down=max(w,key=lambda q:float(q['Vabs_kN']))
 t.append(dict(layout=k,windows=len(w),leg_windows=len(b),pairs=len(b)//2,Nmax_kN=max(float(q['max_N_kN'])for q in b),Nmin_kN=min(float(q['min_N_kN'])for q in b),
  legs_tension_over=sum(int(q['tension_over_yield'])for q in b),legs_compression_over=sum(int(q['compression_over_ref'])for q in b),
  shortening_ref=max(float(q['shortening_ratio'])for q in w),extension_ref=max(float(q['extension_ratio'])for q in w),range_ref=max(float(q['range_ref'])for q in w),
  Vabs_kN=down['Vabs_kN'],V_beam=down['V_beam'],Habs_kN=high['Habs_kN'],H_beam=high['H_beam']))
save('Summary',t)
print([(a['D_mm'],a['t_mm'],a['fy_MPa'],round(a['local_brace_screen'],4),round(a['R1168_stress'],4),round(a['Shift55_stress'],4))for a in results])
print(sum(a['legs_tension_over']for a in t),sum(a['legs_compression_over']for a in t))

