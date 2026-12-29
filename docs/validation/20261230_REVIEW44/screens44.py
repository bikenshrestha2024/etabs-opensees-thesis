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
output=[]
windows=[]
for folder,ea in [(old,1e-5),(new,1.0)]:
    end=get(folder/'Completed.json')
    assert end['status']=='NONLINEAR_RC_PROCESS_FINISHED' and end['beam_axial']==ea
    assert end['model_sha256']==models['M6']['parent'] and end['orientation']=='YX'
    design=get(folder/'Reinforcement_Design.json')
    assert design['model_sha256']==end['model_sha256']
    run=result_book.load_run(folder)
    # The isolated directory has no parent model. Bind this call only to the original, hash-checked M6 mesh.
    from unittest.mock import patch
    model_file=out/'Depth650_4000/Cases/M6'/report_tables.MODEL
    assert sha(model_file)==end['model_sha256']==get(held/'Identity.json')['model_sha256']
    with patch.object(report_tables,'payload',return_value=get(model_file)):
        worst=run_page.largest(record_demands.member_rows(run,design))
    vals=run_page._values(run,worst)
    assert math.isclose(float(vals['length_s']),7.5) and mc.identity(vals)==('Loma Prieta','YX',1,'M6')
    measures=[]
    for row in worst:
        spec=record_demands.CHECKS[row['check']]
        measures.append(dict(row,member_kind=spec.member,title=spec.title,unit=spec.unit,
                        counts='side value' if spec.side else 'decides',basis=spec.basis))
    legs=report_tables.dampers(run)
    raw=(measures,legs.rows,run_health.saved_plate_forces(folder))
    data=list(mc.collect(vals,raw,folder.name,models,{},{}))
    mc.peak_times(folder,vals,data,{})
    d=folder/'NONLINEAR_RC/YX'
    beams=list(bs.rows(d,[]))
    assert len(beams)==3300 and len(set(b['member']for b in beams))==750
    peak=max(beams,key=lambda r:r['yield_ratio'])
    windows.append(dict(EA=ea,**peak,segments=3300,at_yield=sum(b['yield_ratio']>=1 for b in beams),
                        yielding_beams=len(set(b['member']for b in beams if b['yield_ratio']>=1))))
    receivers=[r for r in rows(prior/'ReviewChecks.csv') if r['run']==old.name and r['key'] in ('receiver_yield','receiver_span')]
    assert len(receivers)==60
    for r in receivers:
        member,rest=r['object'].split(' / ',1)
        subset=[b for b in beams if str(b['member'])==member]
        if r['key']=='receiver_yield':subset=[b for b in subset if str(b['element'])==rest.split()[0]]
        best=max(subset,key=lambda b:b['yield_ratio'])
        if ea==1e-5:assert math.isclose(best['yield_ratio'],float(r['ratio']),rel_tol=2e-5)
        receiver.append(dict(EA=ea,scope=r['key'],storey=best['storey'],member=member,element=best['element'],
                        end=best['end'],bar=best['bar'],strain=best['signed_peak_strain'],ratio=best['yield_ratio']))
    checks=[]
    for item in data:
        r={k:'' if item.get(k) is None else str(item[k]) for k in fields}
        r.update(method='NLTHA',state='ULS',run=folder.name)
        r=_wall_display(r)
        if r['key']=='column_axial':r['basis']='Axial reference at 0.40 fck Ag. Concurrent moments require separate checks.'
        if r['key'] in ('column_core','beam_core'):
            r['basis']='Corner bar compression proxy. See AxialPairYX.csv for native core fibre ratios.'
        if r['key']=='wall_bars_concrete':
            r.update(check='RC area unavailable',remark='RC reference stress above the range of the area calculation.')
        checks.append(r)
    checks.append(dict(checks[0],member='Beam',key='beam_yield',check='All beams, first yield',time_source='',
        ratio=peak['yield_ratio'],demand=abs(peak['signed_peak_strain']),capacity=peak['yield_strain'],unit='strain',
        time_s='',storey=peak['storey'],object=f"{peak['member']} / {peak['element']} {peak['end']}-{peak['bar']}",
        basis='Absolute peak bar strain / yield strain',remark='Envelope only. Peak time unavailable.',
        status='REVIEW' if peak['yield_ratio']>1 else 'WITHIN',source='BeamWindowsYX.csv',role='Comparison'))
    assert len({r['member'] for r in checks})==7 and len({r['key'] for r in checks})==len(checks)
    print(ea,raw[2],Counter((v['status'],v['role'])for v in checks),set(baseline)^set(v['key'] for v in checks))
    for r in checks:
        assert r['run']==folder.name and r['model_sha256']==end['model_sha256']
        if r['time_s']:assert 4.355-1e-6<=float(r['time_s'])<=11.855+1e-6
        if r['ratio']!='':
            x=float(r['ratio'])
            assert math.isfinite(x) and x>=0
            if r['status']!='WITHIN':print(r['key'],r['status'],round(x,6))
            if ea==1e-5 and r['key'] in baseline:
                assert math.isclose(x,float(baseline[r['key']]['ratio']),rel_tol=2e-5,abs_tol=1.e-6),r['key']
        output.append(dict(EA=ea,**r))
save('MemberYX',output)
save('ReceiversYX',receiver)
save('BeamWindowsYX',windows)
