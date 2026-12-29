"""Review 40. Offline inspection only. Run in the repository, with sibling outputs."""
import os, sys, json, math, csv, gzip, hashlib, io, collections
from pathlib import Path
if not __debug__:raise RuntimeError("Enable assertions")
for name in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):os.environ[name]='1'
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
out=Path('../outputs')
p=out/'Depth650_4000'
h=out/'Study38'
rev=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050')
pub=rev/'U55_AUDIT'
def sha(f):
    with f.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def read(f):return json.loads(f.read_bytes())
def rows(f):
    with f.open(encoding='utf-8-sig', newline='')as s:return list(csv.DictReader(s))
def save(f,items):
    f.parent.mkdir(exist_ok=True,parents=True)
    o=io.StringIO()
    w=csv.DictWriter(o,fieldnames=list(items[0]),lineterminator='\n')
    w.writeheader();w.writerows(items)
    b=o.getvalue().encode('utf8')
    if f.exists():assert f.read_bytes()==b,f
    else:f.write_bytes(b)
def folder(r):return p/'Cases'/r['layout']/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/r['run']/'NONLINEAR_RC'/r['direction']

import re
r38,r39=rev/'REVIEW_38',rev/'REVIEW_39'
j=out/'Study40'
dest=j/'Office/Release'
dest.mkdir(parents=True,exist_ok=True)
checks=[];modes=[];comp=[];stages=[]
data=rows(j/'Storeys/Storeys.csv')
for name,base,ev,b in [('C36R40',j/'Control',j/'Control',0),('L5R40',j/'Lower5',j/'Lower5',5),('U55R39',out/'Study39/U55',j,25)]:
    root=base/'Cases/M5'
    a=read(base/'Build/BuiltM5.json')
    cfg=root/'OpenSees_Complete_Model_Config_V118.json'
    assert sha(cfg)==a['config_sha256']and sha(root/'OpenSees_Complete_Model_Data_V118.json')==a['model_sha256']
    c=read(cfg)
    assert c['member_scope']['study']==name and c['core_trial']['plate_schedule_mm']==[55]*b+[36]*(25-b)
    assert a['plated_piers']==225 and a['FVD']==0 and a['CHS']==112
    done=ev/'Elastic/baselineReceipt.json';jobs=read(done)
    assert jobs['status']=='FINISHED'and len(jobs['jobs'])==3
    assert all(jobs[k]==a[k]for k in ('config_sha256','model_sha256'))
    g,l,m=jobs['jobs']
    for v in [g,l,m]:
        assert v['status']=='DONE'
        stages.append(dict(study=name,stage=v['key'],status=v['status'],elapsed_s=v['seconds'],receipt_sha256=sha(done),model_sha256=a['model_sha256']))
    assert abs(a['full_D_L_kN']-float(g['results'][0].split()[1].replace(',','')))<0.51
    assert abs(float(g['results'][0].split()[-2]))<.001
    assert len(l['results'])==6
    for text in l['results']:
        assert text.endswith('PASS')and '32 supports' in text
        applied,received=[float(t.replace(',','')) for t in re.findall(r'([\d,]+) kN(?!/)',text)]
        assert applied==received
        checks.append(dict(study=name,pattern=text.split(':')[0][9:],rounded_load_kN=applied,rounded_reaction_kN=received,supports=32,status='PASS'))
    file,=root.glob('04_MODAL/RUNS/ULS/*/02_RESULTS/NBC105_Modal_V111.json')
    q=read(file)
    assert q['model_sha256']==a['model_sha256'] and q['model_config_sha256']==a['config_sha256']
    assert q['limit_state']=='ULS'and q['gravity_profile']=='SEISMIC_SOURCE'and q['seismic_mass_policy']=='SOURCE_DISTRIBUTED'
    assert q['selected_support_case_verification']['actual_supports']==32
    assert len(q['rows'])==q['returned_modes']==q['requested_modes']==96
    mass=dict(X=0.,Y=0.);hit={}
    for i,r in enumerate(q['rows'],1):
        assert r['mode']==i and r['below_33_Hz'] and abs(r['period_s']*r['frequency_Hz']-1)<1e-7
        for ax in 'XY':
            mass[ax]+=r['U'+ax+'_participation_percent']
            assert abs(r['U'+ax+'_cumulative_percent']-mass[ax])<1e-6
            if mass[ax]>=90:hit.setdefault(ax,i)
        modes.append(dict(study=name,mode=i,T_s=r['period_s'],Hz=r['frequency_Hz'],X=r['UX_participation_percent'],Y=r['UY_participation_percent'],sumX=mass['X'],sumY=mass['Y']))
    assert len(hit)==2 and hit==q['first_mode_reaching_target']
    for ax in 'XY':assert abs(q['cumulative_U'+ax+'_percent']-mass[ax])<1e-6
    vol=next(float(z['steel_m3'])for z in rows(j/'IFC40.csv')+rows(r39/'IFC39.csv')if z['model_sha256']==a['model_sha256'])
    if b==0:dead=a['dead_kN'];W=a['active_Table5_kN'];period=q['rows'][0]['period_s']
    refs=[float(r['ref55'if int(r['storey'])<=b else 'ref36'])for r in data]
    whole=[float(r['whole36'])*(36/55 if int(r['storey'])<=b else 1)for r in data]
    comp.append(dict(study=name,levels=b,volume_m3=vol,dead_kN=a['dead_kN'],active_kN=a['active_Table5_kN'],added_kN=a['dead_kN']-dead,
       added_active_kN=a['active_Table5_kN']-W,T1_s=q['rows'][0]['period_s'],T2_s=q['rows'][1]['period_s'],T1_change=q['rows'][0]['period_s']/period-1,
       X_pct=mass['X'],Y_pct=mass['Y'],X90=hit['X'],Y90=hit['Y'],old_whole=max(whole),old_ref=max(refs),model_sha256=a['model_sha256'],modal_sha256=sha(file)))
    print(name, [round(e,6) for e in list(comp[-1].values())[6:13]],flush=True)
for n,rs in [('M5',comp),('Modes',modes),('Stages',stages),('Gravity',checks)]:save(dest/(n+'.csv'),rs)
for n,path in dict(IFC=r39/'IFC.csv',IFC40=j/'IFC40.csv',Native=j/'Native/Tables/Matched.csv',Panel=j/'Panel/Tables/Summary.csv',
    Storeys=j/'Storeys/Storeys.csv',CaseStoreys=j/'Storeys/CaseStoreys.csv',Crosscheck=j/'Storeys/Crosscheck.csv').items():
    save(dest/(n+'.csv'),rows(path))
sizing=rows(r39/'Sizing.csv')
for r in sizing:
    if 'REVIEW_39/' not in r['source']:continue
    if r['check']=='H6 applicability':
        r.update(check='Wall shear sharing',status='REVIEW',action='Common node motion assumed for thesis. Recover total, RC, plate and link forces together. No imposed percentage.',source='REVIEW_40/Native.csv')
    elif r['check']=='Congested receiver sensitivity':
        r.update(check='Receiver model',status='REVIEW',action='Full transfer assumed in analysis. Check actual section response at 287, 295, 321 and 331.',source='REVIEW_40/M5.csv')
    elif r['check']=='Device qualification':
        r.update(check='Uniform FVD',status='REVIEW',action='Cd 5200, alpha 0.4 per unit. Compare force, stroke and work with new demand.')
cs=rows(dest/'CaseStoreys.csv')
for lm in sorted({s['layout']for s in cs}):
    model=next(s['model_sha256']for s in sizing if s['model']=='P36'and s['layout']==lm)
    for z in range(1,26):
        cases=[s for s in cs if s['layout']==lm and int(s['storey'])==z]
        assert len(cases)==6
        for k,leg in [('ref36','36 mm saved'),('ref55','55 mm fixed force')]:
            avail=[s for s in cases if s[k]]
            lead=max(avail,key=lambda s:float(s[k]))
            sizing.append(dict(model='P36',layout=lm,method='NLTHA',member='Steel plate',check='N-M-V ref. '+leg,status='REVIEW',
                ratio=lead[k],location=f"Storey {z} {lead['event']} {lead['axis']} {lead[k+'_cut']}",source='REVIEW_40/CaseStoreys.csv',
                action=f"{len(avail)}/6 sampled histories. Original forces. Test 55 mm on floors 1–5 and 36 mm above. Building response pending.",model_sha256=model))
assert len(sizing)==3136
save(dest/'Sizing.csv',sizing)
