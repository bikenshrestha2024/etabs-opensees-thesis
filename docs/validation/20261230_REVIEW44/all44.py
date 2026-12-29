"""Separate EA sensitivity reports using the same P36 numerical checks as the original windows."""
import csv, hashlib, json, math, sys, os
from pathlib import Path
from collections import Counter
import psutil
if not __debug__:raise RuntimeError("Enable assertions")
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
here=Path(__file__).resolve().parent
out=here.parent
repo=Path.cwd()
assert here==repo.parent/'outputs/Study44'
def get(f):return json.loads(f.read_bytes())
def rows(f):
    with f.open(encoding='utf-8-sig',newline='') as fp:return list(csv.DictReader(fp))
def save(name,data):
    with (here/(name+'.csv')).open('x',encoding='utf8',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
def sha(f):
    with f.open('rb')as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
lib=out/'Study38/P36'
assert sha(lib/'member_checks.py')=='33635078b95da10d6a8260a1575654e982665583270078bbc4d1b5502abb8906'
assert sha(lib/'beam_strains.py')=='4b834260addb288996b27addb78d4e19b7a2615bba1561d09a19beef447d8519'
sys.path[:0]=[str(repo),str(lib)]
import member_checks as mc, beam_strains as bs
from components.nonlinear_time_history import record_demands, report_tables, result_book, run_health, run_page
from components.ui.member_checks import _wall_display
held=out/'Study21/Held/YX'
old=out/'Depth650_4000/Cases/M6/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/get(held/'Identity.json')['source']
new,=held.glob('M6_Loma-Prieta_YX_ULS_*')
models={r['layout']:r for r in rows(repo/mc.REPORTS/'TAPER17/Taper17_inputs.csv')}
prior=repo/mc.REPORTS/'REVIEW_43'
baseline={r['key']:r for r in rows(prior/'ReviewChecks.csv') if r['run']==old.name}
fields=list(next(iter(baseline.values())))
assert get(new/'Inputs.json')==dict(get(old/'Inputs.json'),plan=dict(get(old/'Inputs.json')['plan'],beam_axial=1.0))
receiver=[]
import numpy as np
import gzip,io
from unittest.mock import patch
details=[];summary=[];flags=[]
for run_dir,ea in [(old,1e-5),(new,1.0)]:
    run=result_book.load_run(run_dir)
    end=get(run_dir/'Completed.json')
    design=get(run_dir/'Reinforcement_Design.json')
    model_file=out/'Depth650_4000/Cases/M6'/report_tables.MODEL
    assert end['status']=='NONLINEAR_RC_PROCESS_FINISHED' and end['beam_axial']==ea
    assert sha(model_file)==design['model_sha256']==end['model_sha256']==get(held/'Identity.json')['model_sha256']
    with patch.object(report_tables,'payload',return_value=get(model_file)):
        values=record_demands.member_rows(run,design)
    checks={r['key']:r for r in rows(here/'MemberYX.csv')if float(r['EA'])==ea}
    for key in sorted({r['check'] for r in values}):
        batch=[r for r in values if r['check']==key]
        w=max(batch,key=lambda r:r['use'])
        assert all(math.isfinite(x['use']) for x in batch)
        info=checks.get(key,{})
        if info and info['ratio']:assert math.isclose(float(info['ratio']),w['use'],rel_tol=1.e-5),key
        over=[r for r in batch if r['use']>1]
        summary.append(dict(EA=ea,channel=key,role=info.get('role','Drift' if key=='drift'else'Additional reference'),
                            entries=len(batch),above_one=len(over),distinct_objects=len(set((r['storey'],r['member'])for r in over)),
                            peak=w['use'],storey=w['storey'],member=w['member']))
    names,ch,vals=run['members'].group('BEAM')
    tags,=[g['tags'] for g in run['members'].index['groups'] if g['category']=='BEAM']
    lim=record_demands.shear_strengths(design)
    sizes={record_demands.FRAME_TAG+t:r for r in design['beams']for t in r['segments']}
    states={int(r['element']):r for r in run['states']if r['category']=='BEAM'}
    assert len(tags)==len(set(tags))==len(states)==len(sizes)==3300 and set(tags)==set(sizes)==set(states)
    assert len(set(names))==750
    for k,(tag,name) in enumerate(zip(tags,names,strict=True)):
        b=sizes[tag]
        width=b['width_mm']
        cap=record_demands.cracking_torque(width,b['depth_mm'],b['fck_MPa'])
        y,z,t=(np.array(vals[:,k,ch.index(c)],float)for c in ('VY','VZ','T'))
        v=np.hypot(y,z)
        eq=v+1.6*np.minimum(abs(t),cap)*1000/width
        raw=v+1.6*abs(t)*1000/width
        i=int(np.argmax(eq))
        e=states[tag]
        assert str(name)==e['member']
        r=dict(EA=ea,storey=e['storey'],beam=name,tag=tag,width_mm=width,depth_mm=b['depth_mm'],
               limit_kN=lim[tag],shear_bound_kN=e['shear_kN'],bound_ratio=float(e['shear_kN'])/lim[tag],
               sampled_shear_ratio=max(v)/lim[tag],record_s=4.355+float(run['members'].time[i]),
               Vy_kN=y[i],Vz_kN=z[i],torque_kNm=t[i],cap_kNm=cap,combined_kN=eq[i],
               combined_ratio=eq[i]/lim[tag],uncapped_ratio=max(raw)/lim[tag])
        details.append(r)
        if max(r['bound_ratio'],r['combined_ratio'])>1:flags.append(r)
    for key,metric in [('beam_shear','bound_ratio'),('beam_shear_torsion','combined_ratio')]:
        assert math.isclose(max(r[metric]for r in details if r['EA']==ea),float(checks[key]['ratio']),rel_tol=1e-7)
    print(ea,[(s['channel'],s['entries'],s['above_one'],s['distinct_objects'])for s in summary if s['EA']==ea and s['role']=='Screen' and s['above_one']])
    print('Beam segments above capped / raw',sum(r['combined_ratio']>1 for r in details if r['EA']==ea),sum(r['uncapped_ratio']>1 for r in details if r['EA']==ea))
save('ChannelsYX',summary)
save('BeamFlagsYX',flags)
a=io.StringIO()
w=csv.DictWriter(a,fieldnames=list(details[0]),lineterminator='\n')
w.writeheader();w.writerows(details)
with (here/'BeamSegmentsYX.csv.gz').open('xb')as dst:dst.write(gzip.compress(a.getvalue().encode(),compresslevel=6,mtime=0))
