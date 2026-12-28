"""Reconcile P36 Gorkha wall signals at a single pier and M4 device work. Read completed histories only."""
from pathlib import Path
import csv,hashlib,json,math,os,psutil
if not __debug__:raise RuntimeError('Enable assertions')
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
import numpy as np
v=Path(__file__).resolve().parent
out=v.parent
live=out/'Depth650_4000/Cases'
p36=out/'Study22/P36'
save=v/'Progress'
pub=Path.cwd()/'docs/validation/20261227_DEPTH650_4000'
def rows(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(n,data):
    with (save/(n+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
def ha(f):
    with f.open('rb')as b:return hashlib.file_digest(b,'sha256').hexdigest()
def readj(p):return json.loads(p.read_bytes())
wins=rows(p36/'Windows.csv')
def getdir(m):
 w=next(r for r in wins if r['layout']==m and r['earthquake']=='Gorkha' and r['direction']=='XY')
 d=live/m/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/w['run']
 assert ha(d/'Inputs.json')==w['inputs_sha256']
 return d/'NONLINEAR_RC/XY'
d=getdir('M5')
pier='Y12_Z4-8_X6-12'

def key(m):return next(r for r in wins if r['layout']==m and r['earthquake']=='Gorkha' and r['direction']=='XY')
def response(m):return next(r for r in rows(save/'Response.csv') if r['run']==key(m)['run'])
w=key('M5')
record=readj(d.parent.parent/'Reinforcement_Design.json')
assert record['model_sha256']==w['model_sha256']
wall,=[r for r in record['walls'] if r['pier']==pier]
fck=wall['fck_MPa']
fy=record['steel_fy_MPa']
dia,spacing=wall['horizontal_bars']
L,t,plate=[wall[k] for k in ('length_mm','thickness_mm','plate_mm')]
assert (fck,fy,dia,spacing,L,t,plate)==(45,550,20,125,6000,600,36)
n,=[r for r in rows(d/'Wall_Pier_Checks.csv') if r['pier']==pier]
check=rows(d/'Wall_Shear_ACI_Checks.csv')
aci,=[r for r in check if float(r['use'])>1]
assert aci['member']==pier and aci['decides']=='plate'
assert n['screen']=='STRESS_ABOVE_LIMIT' and n['steel_needed_mm2']==''
cuts=readj(d/'Wall_Pier_Section_Forces.json')
cut,=[r for r in cuts['cuts'] if r['pier']==pier]
peak=max(map(abs,cut['shear_kN']))
Vp=max(map(abs,cut['plate_shear_kN']))
cap=.9*.6*345*plate*L/1000
ts=cut['peak_shear_time_s']
q=response('M5')
assert cuts['samples']==int(q['steps'])+1 and math.isclose(peak,float(n['shear_kN']))
start=float(q['start_s'])
spacing_area=2*math.pi*(dia/2)**2
effective=.8*L
beta=max(1,.8*fck/(6.89*100*wall['vertical_steel_mm2']/(t*L)))
tc=.85*math.sqrt(.8*fck)*(math.sqrt(1+5*beta)-1)/(6*beta)
area=max(.0025*t*spacing,(peak*1000-tc*t*effective)/(.87*fy*effective/spacing))
assert math.isclose(1.3*peak/cap,float(aci['use'])) and math.isclose(spacing_area,float(n['steel_provided_mm2']))
raw=rows(p36/'MethodChecks.csv')
methods={r['key']:r for r in raw if r['run']==w['run']}
def verify(k,ratio):
    assert math.isclose(float(methods[k]['ratio']),ratio)
verify('wall_shear_pier',1.3*peak/cap)
verify('plate_shear',Vp/cap)
verify('wall_bars',area/spacing_area)
verify('wall_bars_concrete',area/spacing_area)
assert methods['wall_bars']['object']==pier and methods['wall_bars_concrete']['object']==pier
assert math.isclose(ts+start,float(methods['wall_shear_pier']['time_s']))
for k in ('wall_bars','wall_bars_concrete'):
    methods[k].update(check='Bar fallback' if k=='wall_bars' else 'RC bar fallback',
        remark='Same pier as shear flag. RC stress exceeds the limit. Native required area is blank. This full-shear calculation cannot size bars.')
methods['wall_shear_pier']['remark']='Whole pier at z = 4 m against the plate alone, factor 1.3. Recovered plate force has a separate check.'
write('MethodChecks',raw)
h=readj(d/'Member_History_Index.json')
group,=[r for r in h['groups'] if r['category']=='PIER']
channels=group['channels']
assert len([z for z in channels if 'PLATE' in z])==6
first=1+group['first']+group['members'].index(pier+'@4')*len(channels)
a=np.memmap(d/h['data'],mode='r',dtype='<f4').reshape(-1,h['columns'])
times=a[:,0].astype(float)
assert np.all(np.diff(times)>0)
data=a[:,first:first+len(channels)].astype(float)
idx=np.argsort(abs(times-ts))[:2]
assert min(times[idx])<=ts<=max(times[idx])
samples=[dict(record_s=start+tm,window_s=tm,**dict(zip(channels,line)))for tm,line in zip(times,data)]
assert max(abs(z['V_kN'])for z in samples)<=peak*1.000001
assert max(abs(z['V_PLATE_kN'])for z in samples)<=Vp*1.000001
write('M5Samples',samples)
thick=[dict(plate_mm=mm,shear_kN=peak,fy_MPa=345,phiV_kN=.9*.6*345*mm*L/1000,project_factor=1.3,
            use=1.3*peak/(.9*.6*345*mm*L/1000),basis='P36 project screen' if mm==36 else 'Fixed force only',approved=False)for mm in (36,40,45,55)]
write('PlateTrial',thick)
write('M5Pier',[dict(run=w['run'],model=w['model_sha256'],pier=pier,storey=2,record_s=ts+start,samples=len(samples),states=cuts['samples'],
    wall_kN=peak,plate_kN=Vp,plate_capacity_kN=cap,project_ratio=1.3*peak/cap,plate_ratio=Vp/cap,
    RC_MPa=n['stress_MPa'],RC_limit_MPa=n['stress_limit_MPa'],native_status=n['screen'],required_mm2=n['steel_needed_mm2'],
    fallback_mm2=area,provided_mm2=spacing_area,fallback_ratio=area/spacing_area,vertical_mm2=wall['vertical_steel_mm2'],
    time_of_plate_peak_s='',width_mm=L,thickness_mm=t,fc_MPa=fck,fy_MPa=fy,spacing_mm=spacing,diameter_mm=dia)])
m4=getdir('M4')
ledger=readj(m4/'Energy_Balance.json')
legs=rows(pub/'QuickResults/Runs/03_M4_Gorkha_XY/Dampers.csv')
work=sum(float(r['energy_kJ']) for r in legs)
assert len(legs)==len(set(r['tag']for r in legs))==20 and min(float(r['energy_kJ']) for r in legs)>0
assert ledger['status']=='PASS' and math.isclose(work,ledger['final']['device_kJ'],rel_tol=1.e-5)
write('M4Devices',legs)
write('M4Work',[dict(run=key('M4')['run'],model=key('M4')['model_sha256'],legs=len(legs),work_kJ=work,final_input_kJ=ledger['final']['input_kJ'],
     fraction_pct=100*work/ledger['final']['input_kJ'],max_balance_error=ledger['max_relative_error'],balance=ledger['status'])])
write('TraceFiles',[dict(run=f.parent.parent.parent.name if f.parent==d else (key('M4')['run']if f.parent==m4 else w['run']),name=f.name,sha256=ha(f))for f in
    [d.parent.parent/'Reinforcement_Design.json',d/'Wall_Pier_Checks.csv',d/'Wall_Shear_ACI_Checks.csv',d/'Wall_Pier_Section_Forces.json',d/'Member_History_Index.json',d/h['data'],m4/'Energy_Balance.json']])
print('Bracketing saved times',[(samples[i]['record_s'],samples[i]['V_kN'],samples[i]['V_PLATE_kN'])for i in idx])
print('Peak, plate, fallback, M4 work',peak,Vp,area,work)
