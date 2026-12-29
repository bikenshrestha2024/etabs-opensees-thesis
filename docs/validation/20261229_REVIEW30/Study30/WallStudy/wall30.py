"""Extend the 31 archived P36 windows, using the registered completed windows only.

Run python -B ../outputs/Study30/WallStudy/wall30.py from the solver checkout.
No model, controller, prior report or run is changed. The strength comparison
uses recorded P36 actions only. Trial thicknesses are not new model results.
"""
from collections import Counter
from pathlib import Path
import csv
import hashlib
import json
import math
import os

import psutil
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
if os.name=='nt':
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
import numpy as np

if not __debug__:
    raise RuntimeError('Assertions required')
here=Path(__file__).resolve().parent
out=here.parents[1]
root=out/'Depth650_4000/Cases'
src=out.parent/'kobe-y-drift-nltha-speed/components'
repo=src.parent
assert Path.cwd().resolve()==repo
archive=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_28'
results=here.parent/'Composite'
assert results.resolve().parent==here.parent and results.resolve()!=archive
results.mkdir(exist_ok=True)
import sys,subprocess
sys.path.insert(0,str(repo))
from components.nonlinear_time_history import composite_shear as composite
schedules={'p36':(36,36,36,36,36),'taper17':(55,55,45,45,36),
           'fifth40':(55,55,45,45,40),'fifth45':(55,55,45,45,45)}
short=['36','17','40','45']
tag='Fixed P36 actions. Trial comparison only.'
# Source model steel basis. The same nominal yield for thicker trial plate is an assumption.
assert 'BRACE_FY, BRACE_GAMMA, BRACE_ALPHA = 345.' in (src/'nbc105/reinforcement_design.py').read_text(encoding='utf8')
code=(src/'nonlinear_time_history/wall_steel_plates.py').read_text(encoding='utf8')
assert 'BRACE_FY as FY' in code and 'STRENGTH_FACTOR, SHEAR_YIELD = .9, .6' in code
fy=345.
phi=.9

def read(p):
    return json.loads(p.read_bytes())

def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def export(name,data):
    with (here/('Wall'+name+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def same(a,b):
    assert math.isclose(float(a),float(b),rel_tol=1e-8,abs_tol=1e-8),(a,b)

def score(V,N,M,L,t):
    # Project comparison using simultaneous plate forces and the rectangular plastic section.
    # V and N in kN, M in kNm, t/L in mm. Unchecked effects include out-of-plane transfer.
    area=t*L
    R=phi*fy*np.sqrt(np.maximum(1-3*(1000*V/area/(phi*fy))**2,1e-9))
    A=(N*1000/(R*area))**2
    B=abs(M)*4e6/(R*t*L**2)
    S=abs(V)*1000/(phi*.6*fy*area)
    return np.maximum(A+B,S),A,B,S

def plate_series(path,index,group):
    n=index['columns']
    w=len(group['members'])
    k=1+group['first']
    nch=len(group['channels'])
    assert w==375 and group['channels'][6:9]==['V_PLATE_kN','N_PLATE_kN','M_PLATE_kNm']
    assert k+nch*w<=n and path.stat().st_size%(4*n)==0
    steps=path.stat().st_size//(4*n)
    times=np.empty(steps)
    values=np.empty((steps,w,3))
    with path.open('rb') as f:
        for j in range(steps):
            times[j]=np.frombuffer(f.read(4),dtype='<f4')[0]
            f.seek(4*(k-1),1)
            data=np.frombuffer(f.read(4*nch*w),dtype='<f4')
            values[j]=data.reshape(w,nch)[:,6:9]
            f.seek(4*(n-k-nch*w),1)
    assert np.isfinite(values).all() and np.all(np.diff(times)>0)
    return times,values.transpose(2,0,1)

def bars(r,w):
    # Recalculate the project RC-only check as coded in annex_a_rc_detailing.py.
    # Never use a fallback area when the concrete stress threshold is exceeded.
    thick,length=w['thickness_mm'],w['length_mm']
    dia,spacing=w['horizontal_bars']
    depth=.8*length
    stress=float(r['shear_kN'])*1000/(thick*depth)
    limit=.62*math.sqrt(w['fck_MPa'])
    same(stress,r['stress_MPa'])
    same(limit,r['stress_limit_MPa'])
    prov=2*math.pi*dia**2/4
    same(prov,r['steel_provided_mm2'])
    steel_pct=100*w['vertical_steel_mm2']/(length*thick)
    beta=max(.8*w['fck_MPa']/(6.89*steel_pct),1)
    tc=.85*math.sqrt(.8*w['fck_MPa'])*(math.sqrt(1+5*beta)-1)/(6*beta)
    val=dict(stress_MPa=stress,limit_MPa=limit,diameter_mm=dia,spacing_mm=spacing,
             required_mm2='',provided_mm2=prov,ratio='',trial_spacing_mm='',trial_required_mm2='',trial_ratio='')
    if stress>=limit:
        assert r['screen']=='STRESS_ABOVE_LIMIT' and not r['steel_needed_mm2']
    else:
        need=max(.0025*thick, (stress-tc)*thick/(.87*550))*spacing
        same(need,r['steel_needed_mm2'])
        val.update(required_mm2=need,ratio=need/prov)
        if need>prov:
            assert r['screen']=='MORE_HORIZONTAL_STEEL'
            new={(16,100):90,(20,150):125}[dia,spacing]
            val.update(trial_spacing_mm=new,trial_required_mm2=need*new/spacing,trial_ratio=need*new/spacing/prov)
        else:
            assert r['screen']=='WITHIN_SCREEN'
    return val

inventory=rows(here.parent/'Progress/Windows.csv')
previous=rows(archive/'Windows.csv')
base={r['run']:r for r in previous}
now={r['run']:r for r in inventory}
assert len(now)==len(inventory)==len({(r['layout'],r['earthquake'],r['direction'],r['part']) for r in inventory})
assert len(base)==31 and base.keys()<now.keys() and all(now[k]==v for k,v in base.items())
assert all(len(r['inputs_sha256'])==64 and len(r['archive_sha256']) in (0,64) for r in inventory)
ids=sorted(now.keys()-base.keys())
rank={r['run']:i for i,r in enumerate(inventory)}
def order(data):
    return sorted(data,key=lambda r:rank[r['run']])
def old(s):
    data=rows(archive/('Wall'+s+'.csv'))
    assert all(r['run'] in base for r in data)
    return data
trials=old('Trial')
cuts=old('Cuts')
rc=old('RC')
local=old('Bars')
sources=old('Sources')
blank=Counter(r['pier'] for r in rc if r['RC_status']=='STRESS_ABOVE_LIMIT')
models={m:sha(root/m/'OpenSees_Complete_Model_Data_V118.json') for m in ('M'+str(i)for i in range(7))}
assert all(r['model_sha256']==models[r['layout']] for r in inventory)
joint=rows(archive/'CompositeCuts.csv')
summaries=rows(archive/'CompositeWindows.csv')
for run in ids:
    summary,rows_new=composite.review_window(root,now[run])
    assert len(rows_new)==375 and summary['plate_channels']==6
    summaries.append(summary)
    joint.extend(rows_new)
    layout,event,axis=run.split('_')[:3]
    folder=root/layout/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/run
    d=folder/'NONLINEAR_RC'/axis
    s=read(d/'Case_Summary.json')
    gate=s['completion_gate']
    assert s['orientation']==axis and s['pair_id'].replace(' ','-')==event
    assert s['status']=='COMPLETED_TRUNCATED_TRIAL' and gate['accepted_channels_finite'] and gate['time_monotonic']
    same(gate['achieved_time_s'],gate['requested_duration_s'])
    assert s['diagnostics']['accepted_test_tolerance']<=1e-7 and not s['diagnostics'].get('relaxed_tolerance_steps')
    start=s['record_start_s']
    identity=dict(layout=layout,motion=s['pair_id'],direction=axis)
    config=read(folder/'Inputs.json')
    design=read(folder/'Reinforcement_Design.json')
    built=read(d/'Designed_Reinforcement_In_Model.json')
    assert design['model_sha256']==config['model_sha256']==s['model_sha256']==models[layout]
    assert design['steel_fy_MPa']==built['steel_fy_MPa']==550
    assert set(built['wall_plate_m_by_shell'].values())=={.036}
    assert built['design_sha256']==sha(folder/'Reinforcement_Design.json')
    check=rows(d/'Wall_Pier_Checks.csv')
    walls={r['pier']:r for r in design['walls']}
    screens={r['member']:r for r in rows(d/'Wall_Shear_ACI_Checks.csv') if r['scope']=='PIER'}
    assert set(walls)==set(screens)=={r['pier']for r in check} and len(walls)==225
    states=Counter(r['screen'] for r in check)
    for r in check:
        pier=r['pier'];w=walls[pier];a=screens[pier]
        assert (w['plate_mm'],w['thickness_mm'],w['fck_MPa'])==(36,600,45)
        assert a['decides']=='plate'
        same(w['plate_shear_kN'],phi*.6*fy*36*w['length_mm']/1000)
        same(a['use'],1.3*float(r['shear_kN'])/w['plate_shear_kN'])
        val=bars(r,w)
        item=dict(**identity,storey=a['storey'],pier=pier,**val)
        rc.append(dict(**item,run=run,RC_status=r['screen'],plate_screen=a['use'],shear_kN=r['shear_kN'],
                       plate_kN=w['plate_shear_kN'],width_mm=w['length_mm'],thickness_mm=w['thickness_mm'],
                       Fe_MPa=550,fck_MPa=45,curtains=2,vertical_mm2=w['vertical_steel_mm2']))
        if r['screen']=='STRESS_ABOVE_LIMIT':blank[pier]+=1
        if r['screen']=='MORE_HORIZONTAL_STEEL':
            local.append(dict(**item,blank_windows=0,run=run,basis=tag))
    index=read(d/'Member_History_Index.json')
    group,=[q for q in index['groups']if q['category']=='PIER']
    hpath=d/index['data']
    channels=sum('PLATE' in k for k in group['channels'])
    high=max(screens.values(),key=lambda a:float(a['use']))
    summary=dict(**identity,channels=channels,screen=high['use'],screen_pier=high['member'],
                 **{k:'' for k in schedules},**{'n'+a:'' for a in short},**{'cut'+a:'' for a in short},
                 rc_blank=states['STRESS_ABOVE_LIMIT'],rc_more=states['MORE_HORIZONTAL_STEEL'],run=run,
                 scope=tag,coverage={1:'Plate shear only',3:'In-plane only',6:'Six recorded, three used'}[channels])
    if channels>=3:
        times,(V,N,M)=plate_series(hpath,index,group)
        names=group['members']
        width=np.array([walls[x.split('@')[0]]['length_mm']for x in names])
        storey=np.array([int(screens[x.split('@')[0]]['storey'])for x in names])
        for label,(variant,profile) in zip(short,schedules.items(),strict=True):
            t=np.array(profile+(36,)*20)[storey-1]
            values,axial,bending,shear=score(V,N,M,width,t)
            assert np.isfinite(values).all()
            i,j=np.unravel_index(values.argmax(),values.shape)
            summary[variant]=values[i,j]
            summary['cut'+label]=names[j]
            summary['n'+label]=int((values.max(axis=0)>1.).sum())
            # Keep the window maximum and each additional cut exceeding its reference.
            for col in sorted({int(j),*np.where(values.max(axis=0)>1.)[0]}):
                tick=int(np.argmax(values[:,col]))
                cuts.append(dict(**identity,schedule=variant,governs=col==j,storey=storey[col],cut=names[col],
                    record_s=start+times[tick],width_mm=width[col],plate_mm=t[col],fy_MPa=fy,
                    axial_kN=N[tick,col],moment_kNm=M[tick,col],shear_kN=V[tick,col],
                    axial_term=axial[tick,col],bending_term=bending[tick,col],shear_ratio=shear[tick,col],
                    interaction=values[tick,col],channels=channels,samples=len(times),run=run,basis=tag))
    trials.append(summary)
    files=[folder/a for a in ('Completed.json','Inputs.json','Reinforcement_Design.json')]+[
        d/a for a in ('Case_Summary.json','Designed_Reinforcement_In_Model.json','Wall_Pier_Checks.csv',
                      'Wall_Shear_ACI_Checks.csv','Member_History_Index.json',index['data'])]
    for p in files:
        sources.append(dict(**identity,run=run,model_sha256=models[layout],start_s=start,duration_s=gate['requested_duration_s'],
                            file=p.relative_to(folder).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
    print(layout,event,axis,channels,summary['taper17'],summary['fifth40'],flush=True)
for r in local:
    r['blank_windows']=blank[r['pier']]
n=len(inventory)
assert len(trials)==n and len(rc)==225*n and len(local)==sum(int(row['rc_more']) for row in trials)
assert Counter(int(r['channels']) for r in trials)=={6:n-8,3:2,1:6}
assert len(sources)==9*n and len({(r['run'],r['file']) for r in sources})==9*n
assert len({(r['run'],r['pier']) for r in rc})==225*n
assert len({(r['run'],r['pier'],float(r['z_m'])) for r in joint})==len(joint)==375*n
assert len({r['run'] for r in summaries})==len(summaries)==n
for r in rc:
    if r['RC_status']=='STRESS_ABOVE_LIMIT':assert r['required_mm2']==r['ratio']==''
for r in joint:
    if r['rc_reference_status']=='AT_OR_ABOVE_STRESS_REFERENCE':
        assert r['rc_bars_mm2_per_spacing'] in (None,'')
        assert float(r['rc_peak_stress_MPa'])>=float(r['rc_reference_MPa'])
for r in summaries:
    t,=[x for x in trials if x['run']==r['run']]
    same(t['screen'],r['screen_ratio'])
    if float(t['screen'])>1:print('Above project screen',r['run'],r['pier'],t['screen'])
for name,data in [('Windows',summaries),('Cuts',joint)]:
    with (results/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(order(data))
for name,data in [('Trial',trials),('RC',rc),('Bars',local),('Sources',sources),('Cuts',cuts)]:
    export(name,order(data))
    print(name,len(data))
for key in schedules:
    w=[float(r['interaction']) for r in cuts if r['schedule']==key]
    print(key,max(w),sum(x>1 for x in w))
for f in ('grade30.py','envelope30.py','bounds30.py','sync30.py'):
    subprocess.run([sys.executable,'-B',str(here/f)],check=True)
