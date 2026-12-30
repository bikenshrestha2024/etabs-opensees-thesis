"""Bind reviewed M5 Kocaeli XY controls and report snapshots. Offline only."""
import csv, json, hashlib, sys, io, math
from pathlib import Path
from collections import Counter
assert __debug__
root=Path.cwd()
sys.path.insert(0,str(root))
from components.ui import plate_comparison as pc
out=root.parent/'outputs'
home=out/'Study45'
a=out/'Study42'
job='L5R40_M5_Kocaeli_XY_ULS_1'
L=a/'Trials/Runs'/job
P=a/'Kocaeli/M5_XY'
M=home/'Members'/job
C=home/'CutCheck'/job
D=a/'Acquisition/Report45'
T=home/'Tables/Ready45'
rev=root/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def rows(p):
    with p.open(encoding='utf-8-sig',newline='')as fp:return list(csv.DictReader(fp,strict=True))
def single(p):
    r,=rows(p)
    return r
tables={}
def save(name,rs):
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,fieldnames=list(rs[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rs)
    assert name not in tables
    tables[name]=buf.getvalue().encode()
p36=read(P/'Finished.json')
l5=read(L/'Finished.json')
pr=P/p36['run']
lr=L/l5['run']
inputs=read(lr/'Inputs.json')
orig=read(pr/'Inputs.json')
ident=read(L/'Identity.json')
published,=(home/'Archive'/job).glob('*.zip.verified.json')
verified=read(published)
reg=rows(rev/'REVIEW_42/TrialWindows.csv')[0]
assert reg['id']==job and reg['model_sha256']==inputs['model_sha256']!=orig['model_sha256']
assert verified['model_sha256']==inputs['model_sha256'] and verified['finished_sha256']==sha(L/'Finished.json')
assert ident['binding']['job_sha256']==reg['job_sha256'] and verified['job']==job
assert orig['records']==inputs['records']==ident['records']
assert [s['source_sha256'] for s in inputs['records']]==[ident['job']['source_x_sha256'],ident['job']['source_y_sha256']]
assert orig['layout']==inputs['layout']=='M5' and not orig['devices'] and not inputs['devices']
for k in ['event','orientation','start_s','duration_s','dt_s','tolerance','peak_part','damping_percent','beam_axial','braces','coupling_beams']:
    assert orig['plan'][k]==inputs['plan'][k],k
meta=[]
for family,path,done in [('P36',pr,p36),('L5R40',lr,l5)]:
    cfg=read(path/'Nonlinear_RC_Config.json')
    assert cfg['scale']==1.0 and cfg['orientations']==['XY']
    assert [sha(Path(cfg[k]))for k in ('x_path','y_path')]==[r['source_sha256']for r in inputs['records']]
    mod=read(path/'NONLINEAR_RC/XY/Nonlinear_Initial_Modal_Audit.json')
    assert mod['model_sha256']==read(path/'Inputs.json')['model_sha256']
    assert mod['mode_count']==40 and min(mod[f'Tn90_{key}_mass_percent'] for key in 'XY')>=90
    gate=done['gate']
    summary=read(path/'NONLINEAR_RC/XY/Case_Summary.json')
    assert done['completed_sha256']==sha(path/'Completed.json')
    assert gate==summary['completion_gate']
    assert gate['status']=='TRUNCATED_DIAGNOSTIC' and abs(gate['achieved_time_s']-7.5)<1e-8
    diag=summary['diagnostics']
    assert diag['failed_attempts']==diag['bisections'] and not diag.get('relaxed_tolerance_steps')
    assert diag['accepted_test_tolerance']==1e-7 and diag['final_relaxed_tolerance'] is None
    assert gate['time_monotonic'] and gate['accepted_channels_finite'] and not gate['full_record_completed']
    assert read(path/'NONLINEAR_RC/XY/Energy_Balance.json')['status']=='PASS'
    meta.append(dict(study=family,run=path.name,modal_count=mod['mode_count'],T1_s=mod['model_period_T1_s'],
        x_mass_pct=mod['Tn90_X_mass_percent'],y_mass_pct=mod['Tn90_Y_mass_percent'],motion_scale=cfg['scale'],
        source_x=ident['job']['source_x_sha256'],source_y=ident['job']['source_y_sha256'],model_sha256=summary['model_sha256'],inputs_sha256=sha(path/'Inputs.json'),
        completed_sha256=done['completed_sha256'],summary_sha256=sha(path/'NONLINEAR_RC/XY/Case_Summary.json'),
        states=gate['accepted_states'],bisections=diag['bisections'],tolerance=diag['accepted_test_tolerance'],relaxed=0,
        **{key:summary[key]for key in single(D/'Motion.csv') if key not in ('layout','run')}))
assert meta[0]['model_sha256']==orig['model_sha256'] and meta[1]['model_sha256']==inputs['model_sha256']
assert meta[0]['inputs_sha256']==single(D/'Solver.csv')['inputs_sha256']
save('Response45',meta)
save('L5Published',[dict(id=job,job_sha256=reg['job_sha256'],model_sha256=reg['model_sha256'],run=lr.name,
    completed_sha256=l5['completed_sha256'],signed_sha256=l5['signed']['data_sha256'],archive_sha256=verified['sha256'],
    archive_url=verified['url'],bytes=verified['bytes'],states=meta[1]['states'],cuts=l5['signed']['peak_matches'],
    elapsed_s=l5['gate']['achieved_time_s'],relaxed=0,status=l5['gate']['status'])])
members=rows(M/'Governing.csv')
cuts=single(C/'Summary.csv')
assert cuts['job']==job and int(cuts['states'])==meta[1]['states'] and int(cuts['cuts'])==375
assert {r['model_sha256'] for r in members}=={reg['model_sha256']}
save('L5Checks',members)
impact=rows(T/'Impact.csv')
def waiting(r):return r['study']=='L5R40' and r['layout']=='M5' and r['axis']=='XY' and r['method']=='NLTHA'
assert sum(map(waiting,impact))==7 and all(r['status']in ('NA','PENDING') for r in impact if waiting(r))
impact=[r for r in impact if not waiting(r)]
def append(member,check,role,ratio,place,basis):
    status={'Screen':('WITHIN','OVER'),'Comparison':('REFERENCE','REVIEW')}[role][float(ratio)>1] if ratio!='' else ('NA' if member=='FVD' else 'MISSING')
    impact.append(dict(study='L5R40',layout='M5',method='NLTHA',axis='XY',member=member,check=check,ratio=ratio,status=status,location=place,basis=basis))
for r in members:
    if r['status']=='SEPARATE':continue
    where=' / '.join(s for s in ['S'+r['storey'] if r['storey'] else '',r['object']] if s)
    append(r['member'],r['check'],r['role'],r['ratio'],where,r['basis']or r['remark'])
for family,name,kind,field,place in [
    ('Shear wall','Whole pier shear','Screen','pier_screen','pier_cut'),
    ('Steel plate','In-plane shear','Screen','plate_screen','plate_cut'),
    ('Steel plate','Concurrent N, M and V','Comparison','NMV_reference','NMV_cut'),
    ('Shear wall','Net concrete shear stress','Comparison','RC_stress_reference','RC_cut'),
    ('Shear wall','Storey shear','Screen','storey_screen','storey')]:
    append(family,name,kind,cuts[field],cuts[place],'All accepted states, signed RC + embedded plate + jamb link. See L5Cuts.csv.')
assert len([r for r in impact if waiting(r) and r['status']=='WITHIN'])>=1
assert len({tuple(r[k]for k in ['study','layout','method','axis','member','check'])for r in impact})==len(impact)
assert len(list(pc.impact_rows(impact)))==len(impact)
save('Impact',impact)
ifcs=[]
for name,table,folder in [('P36','REVIEW_43/IFC.csv',''),('L5R40','REVIEW_40/IFC40.csv','Plate40')]:
    rec,=[i for i in rows(rev/table)if i['file']==name+'_M5.ifc']
    assert rec['model_sha256']==meta[len(ifcs)]['model_sha256']
    from zipfile import ZipFile
    source='20261229_TAPER28/RevitIFC.zip' if name=='P36' else '20261229_REVIEW40/Plate40_IFC.zip'
    with ZipFile(root/'docs/validation'/source) as z:
        assert hashlib.sha256(z.read(rec['file'])).hexdigest()==rec['sha256']
    path=Path('REPORTS/AssignmentIFC')/folder/rec['file']
    assert sha(out/'Depth650_4000/Cases'/path)==rec['sha256']
    ifcs.append(dict(study=name,layout='M5',file=path.as_posix(),sha256=rec['sha256'],
        model_sha256=rec['model_sha256'],plate_m3=rec['steel_m3'],scope='Assignment geometry only',review='45'))
save('Coordination45',ifcs)
print('Matched input motion, two distinct models',len(impact),'impact checks')
outdir=home/'Pair'
outdir.mkdir()
for name,b in tables.items():
    with (outdir/(name+'.csv')).open('xb')as fp:fp.write(b)
