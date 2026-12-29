"""Read one completed P36 Kocaeli interval. No solver, queue or network access. Run from the repository root, with the original sibling outputs available."""
from pathlib import Path
import os, sys, gzip, io, csv, json, math, hashlib, collections
if not __debug__:
    raise RuntimeError("Assertions must be enabled")
sys.dont_write_bytecode=True
for k in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
repo=Path.cwd()
out=repo.parent/'outputs'
import argparse
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('layout',choices=['M'+str(i)for i in range(7)])
ap.add_argument('axis',choices=['XY','YX'])
ap.add_argument('target',help='New result subdirectory inside Study42/Acquisition')
ap.add_argument('--replay',action='store_true',help='Compare against archived Review 41')
a=ap.parse_args()
layout,axis=a.layout,a.axis
parent=out/'Study42/Acquisition'
dest=parent/a.target
assert parent.is_dir() and dest.parent==parent and dest.resolve()==dest and not dest.exists()
rev=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'
prior=rev/('REVIEW_38' if a.replay else 'REVIEW_41')
assert a.replay==((layout,axis)==('M0','XY'))
h=out/'Study38'
base_case=out/'Depth650_4000'
case=base_case/'Cases'/layout
build=base_case/'Build'
original=case/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'
isolated=out/'Study42/Kocaeli'/f'{layout}_{axis}'
pattern=f'{layout}_Kocaeli_{axis}_ULS_*'
runs=list(original.glob(pattern))+list(isolated.glob(pattern))
if not runs or not (runs[0]/'Completed.json').is_file():
    raise SystemExit('Waiting for Completed.json. No output written.')
run,=runs
assert run.resolve()==run and not (run/'Failed.json').exists()
d=run/'NONLINEAR_RC'/axis

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def verify(path,expected):
    assert sha(path)==expected,path

def read(path):
    return json.loads(path.read_bytes())

def records(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))

def table(data,fields=None):
    text=io.StringIO(newline='')
    writer=csv.DictWriter(text,fieldnames=fields or list(data[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(data)
    return text.getvalue().encode('utf-8')

def put(name,blob):
    target=dest/name
    assert target.parent.resolve()==dest and not target.is_symlink()
    if target.exists():
        assert target.read_bytes()==blob,target
        return
    with target.open('xb')as stream:
        stream.write(blob)

def save(name,data):
    put(name+'.csv',table(data))

def append(name,add,count):
    old=prior/(name+'.csv')
    rows=records(old)
    before=old.read_bytes()
    assert len(rows)==count and before.endswith(b'\n')
    fields=list(rows[0])
    assert all(set(v)==set(fields) for v in add)
    new=table(add,fields).split(b'\n',1)[1]
    put(old.name,before+new)
    dst=dest/old.name
    data=records(dst)
    assert dst.read_bytes().startswith(before) and data[:count]==rows and len(data)==count+len(add)
    return dict(file=old.name,previous_rows=count,added=len(add),total=len(data),
                preserved_bytes=len(before),preserved_sha256=sha(old),verified_prefix=True)

files=('ReviewChecks','Sources','Windows')
expected=['554e28dedddf53ce88abdd4986bdc6001205041924c8acbe466027886851afa8',
'fabf76eaa621d49d00b8870b71bef56271d3a2d1cc8161b5abcaeabe7bf9f5c3',
'ff70e01f16a9c1789d9de4de975a73c41ea1d8475d5f167f500a5b18c33ddf38'] if a.replay else [
'71769746a0a19310340f62707b96ca0f37b8fb99ef81ea6232a9a55d2c64500d',
'16b2f8935f77142fe46879890f88a489a5d53c37643bb2ee9fa3cb372e501e81',
'55cc1649a9eb3f6c383d81942075235be4772015afc071b784765fd300220de1']
for file,digest in zip(files,expected,strict=True):
    verify(prior/(file+'.csv'),digest)
for path,expected in [
 (h/'Wall/Mapping.csv','24db4d5e3741629f33cf59cb41a65b9950a277936abb59be36e3489a252905e9'),
 (build/'QuickChecks.csv','1cd9c5e17b303b45dcbf0c7bec6d0e76ba17b00e6e797bcd4719e8bbe5647b62'),
 (build/'InstalledDesigns.csv','03dd25ddd14ee7d6c0484575d30451d7c7fb71f5791c72f0fc1ed989556c5a51'),
 (h/'partition.py','9d0a7952e6e890c56db842a1fd71cb6ac43bb2e6325062b2235fefb555a276d1'),
 (h/'P36/beam_strains.py','4b834260addb288996b27addb78d4e19b7a2615bba1561d09a19beef447d8519'),
 (h/'P36/member_checks.py','33635078b95da10d6a8260a1575654e982665583270078bbc4d1b5502abb8906')
]:
    verify(path,expected)
sys.path[:0]=[str(repo),str(h),str(h/'P36')]
import partition as pt, member_checks as mc, beam_strains as bs
from components.ui.member_checks import _wall_display
import numpy as np
end=read(run/'Completed.json')
card=read(run/'Inputs.json')
plan=card['plan']
summary=read(d/'Case_Summary.json')
gate=read(d/'Accepted_History_Completion_Gate.json')
assert end['status']=='NONLINEAR_RC_PROCESS_FINISHED' and not (run/'Failed.json').exists()
assert gate==summary['completion_gate']==end['summary']['cases'][0]['completion_gate']
assert summary['status']=='COMPLETED_TRUNCATED_TRIAL' and gate['status']=='TRUNCATED_DIAGNOSTIC'
assert gate['time_monotonic'] and gate['accepted_channels_finite'] and not gate['full_record_completed']
official,=[x for x in records(build/'QuickChecks.csv')if (x['layout'],x['event'],x['orientation'],x['part'])==(layout,'Kocaeli',axis,'1')]
installed,=[x for x in records(build/'InstalledDesigns.csv')if x['layout']==layout]
verify(repo/'REPORTS/STUDIES/Peak_Times_8_Earthquakes/Intervals.json',official['intervals_sha256'])
duration=float(official['duration_s'])
start=float(official['start_s'])
stop=float(official['end_s'])
assert duration==(7.5 if axis=='XY' else 5.5) and start==2.125 and stop==start+duration
assert gate['requested_duration_s']==duration and abs(gate['achieved_time_s']-duration)<1e-7
assert summary['orientation']==end['orientation']==axis and end['event']==summary['pair_id']=='Kocaeli'
assert summary['record_start_s']==start and math.isclose(summary['full_record_duration_s'],29.99)
manifest=case.parent/'Nonlinear_Queue/Jobs_20261227_215729_771800.json'
verify(manifest,'dc731ea4aa40b9302cd9635514a4614ddaaf5430a663b0e7160dd9f02c209f5d')
job,=[j for j in read(manifest)if j['name']==layout and j['plan']['event']=='Kocaeli' and j['plan']['orientation']==axis]
assert plan==dict(job['plan'],start_s=start,duration_s=duration)
assert plan['peak_window'] and plan['peak_part']==1 and plan['beam_axial']==1e-5
assert (card['layout'],plan['event'],plan['orientation'],plan['limit_state'])==(layout,'Kocaeli',axis,'ULS')
assert len(card['devices'])==end['devices']==int(installed['devices'])
assert all(x['parameters']['Cd']==5200 and x['parameters']['alpha']==.4 and x['cd_factor']==1 for x in card['devices'])
if layout=='M6':assert sorted(x['storey']for x in card['devices'])==[13]*20+[25]*20
cfg=read(run/'Nonlinear_RC_Config.json')
verify(case/'OpenSees_Complete_Model_Config_V118.json',installed['config_sha256'])
assert card['config_sha256']==installed['config_sha256']
for name,digest in [('Reinforcement_Design.json','expected_reinforcement_sha256'),('Wall_Boundary_Zones.json','expected_boundary_sha256'),('Coupling_Beam_Strength.json','coupling_beam_demand_sha256')]:
    verify(run/name,cfg[digest])
assert cfg['expected_reinforcement_sha256']==installed['design_sha256']
assert cfg['orientations']==[axis] and cfg['pair_id']=='Kocaeli' and cfg['scale']==1 and cfg['record_start_s']==start
assert cfg['duration_s']==duration and cfg['convergence_tolerance']==1e-7 and cfg['final_relaxed_tolerance'] is None
assert cfg['beam_axial_stiffness_ratio']==1e-5 and cfg['inherent_damping_ratio']==.025
assert cfg['member_histories'] and cfg['full_recorders'] and cfg['all_members_nonlinear'] and cfg['energy_balance']
assert cfg['dt_s']==plan['dt_s']==read(d/'NLTHA_Resolved_Integration_Step.json')['applied_dt_s']==.0025
assert cfg['transient_system']==summary['transient_system']=='Pardiso'
pair=sorted(card['records'],key=lambda rec:rec['component'])
assert card['records']==(pair if axis=='XY' else pair[::-1])
assert [v['source_sha256']for v in pair]==['6a76407e56538def78b5f94a7f1e97fae19cec11342ec6e87c6fef8767551bb4','c76a1d6c3bea5cf10094565d4ed83249507145c44e428036d0cf0a1970aaaaea']
for field,v in zip(('x_path','y_path'),pair,strict=True):
    verify(Path(cfg[field]),v['source_sha256'])
if run.parent==isolated:
    identity=read(isolated/'Identity.json')
    assert identity==read(isolated.parent/'Inspected'/isolated.name/'Identity.json')
    verify(run/'Inputs.json',identity['input_sha256'])
else:
    queue=read(case.parent/'Nonlinear_Queue/20261227_215741/Status.json')
    state,=[x for x in queue['jobs']if x['layout']==layout and x['pair']=='Kocaeli' and x['direction']==axis]
    logfile=Path(state['log'])
    text=logfile.read_text('utf8',errors='replace')
    assert [Path(line[9:].strip()) for line in text.splitlines()if line.startswith('[OUTPUT] ')]==[run]
    assert 'relaxed_steps=0' in text and 'RELAXED_TOLERANCE' not in text

mid=sha(case/'OpenSees_Complete_Model_Data_V118.json')
assert mid==card['model_sha256']==summary['model_sha256']==end['model_sha256']==job['model_sha256']==installed['model_sha256']==cfg['expected_model_sha256']==official['model_sha256']
assert all(r['model_sha256']==mid for r in records(prior/'Windows.csv') if r['layout']==layout)
for name,expected in summary['response_artifacts_sha256'].items():
    verify(d/name,expected)
diag=summary['diagnostics']
states=int(gate['accepted_states'])
assert diag['accepted_steps']+1==states and states>=round(duration/.0025)+1
assert diag['accepted_test_tolerance']==plan['tolerance']==summary['convergence_tolerance']==1e-7
assert diag['failed_attempts']==diag['bisections'] and diag['final_relaxed_tolerance'] is None
assert diag['recovery_strategy']=='KRYLOV_ONLY' and diag['attempts']==diag['failed_attempts']+diag['accepted_steps']
if diag['failed_attempts']:
    attempts=records(d/'Rejected_Steps.csv')
    assert len(attempts)==diag['failed_attempts'] and all(float(z['tolerance'])==1e-7 for z in attempts)
clock=d/f'BaseShear_RoofDisplacement_{axis}.csv'
samples=records(clock)
times=[float(r['time_s'])for r in samples]
assert len(times)==states and all(math.isfinite(float(v))for r in samples for v in r.values())
assert times[0]==0 and all(j>i for i,j in zip(times,times[1:])) and abs(times[-1]-duration)<1e-7
integration=records(d/'Step_Performance.csv')
assert len(integration)==states-1
for z,t0,t1 in zip(integration,times[:-1],times[1:],strict=True):
    assert z["time_s"]==format(t1,'.6g') and z["dt_s"]==format(t1-t0,'.6g')
    assert float(z['last_correction'])<=1e-7 and float(z['dt_s'])<=.0025001
index=read(d/'Member_History_Index.json')
n,rem=divmod((d/'Member_History.f32').stat().st_size,4*index['columns'])
assert rem==0 and index['step_s']==.02 and n==1+round(duration/index['step_s'])
pgroup,=[r for r in index['groups']if r['category']=='PIER']
assert pgroup['channels']==('V_kN N_kN M_kNm V_OUT_kN M_OUT_kNm T_kNm V_PLATE_kN N_PLATE_kN M_PLATE_kNm V_OUT_PLATE_kN M_OUT_PLATE_kNm T_PLATE_kNm').split()
base=dict(layout=layout,earthquake='Kocaeli',direction=axis,part=1,run=run.name,model_sha256=mid,
          inputs_sha256=sha(run/'Inputs.json'),archive_sha256='')
source=dict(base,member_sha256=sha(d/'Member_History.f32'),index_sha256=sha(d/'Member_History_Index.json'),
            clock_sha256=sha(clock),envelope_sha256=sha(d/'Wall_Pier_Section_Forces.json'),start_s=start,end_s=stop,
            signed_states=n,accepted_states=states,plate_channels=6)
cuts,t,arr=pt.history(source,d)
assert len(cuts)==375 and t[0]==0 and abs(t[-1]-duration)<1e-7
ledger=[]
common={k:base[k] for k in ['layout','earthquake','direction','run']}
for c in cuts:
    key=f"{c['pier']}@{c['z_m']:g}"
    vals=arr[key]
    x=pt.partition(c,t,vals)
    assert x['basis']=='Simultaneous recorder'
    length={'X6-12':6,'X10-14':4,'X16-18':2,'X6-8':2}[c['pier'].split('_')[-1]]
    design=1.3*abs(x['total_kN'])
    residual=x['total_kN']-x['plate_kN']-x['rc_kN']-x['link_kN']
    assert abs(residual)<1e-4 and c['peak_shear_time_s'] in times
    ledger.append(dict(**common,cut=key,peak_record_s=2.125+c['peak_shear_time_s'],**x,
        width_m=length,project_kN=design,dc36=design/(.9*.6*345*36*length),
        old_dc55=design/(.9*.6*345*55*length),old_dc55_335=design/(.9*.6*335*55*length),
        residual_kN=residual))
assert len(set(r['cut'] for r in ledger))==375
critical=max(ledger,key=lambda x:x['dc36'])
dest.mkdir()
save('PeakLedger',ledger)
save('Governing',[critical])
save('Coverage',[dict(common,direct=375,saved=0,incomplete_link=0,unsaved=0,accepted=len(times),signed=n)])
hashes=[]
beams=list(bs.rows(d,hashes))
assert len(beams)==3300 and len(hashes)==1
by_beam={}
for v in beams:
    member=v['member']
    if member not in by_beam or v['yield_ratio']>by_beam[member]['yield_ratio']:
        by_beam[member]=v
assert len(by_beam)==750
yielded=[r for r in beams if r['yield_ratio']>=1]
peak=max(beams,key=lambda r:r['yield_ratio'])
save('BeamPeaks',list(by_beam.values()))
save('BeamSources',hashes)
save('BeamWindows',[dict(peak,segments=3300,segments_at_yield_or_above=len(yielded),
                        beams_at_yield_or_above=len(set(v['member']for v in yielded)))])
put('BeamStrains.csv.gz',gzip.compress(table(beams),compresslevel=5,mtime=0))
# Explicit finished case only. Do not use the frozen dispatcher's state or scan other events.
models={r['layout']:r for r in records(repo/mc.REPORTS/'TAPER17/Taper17_inputs.csv')}
values,raw=mc.finished(repo,run,models)
assert raw[2]==6 and mc.identity(values)==('Kocaeli',axis,1,layout)
memberrows=list(mc.collect(values,raw,run.name,models,{},{}))
mc.peak_times(run,values,memberrows,{})
fields=list(records(prior/'ReviewChecks.csv')[0])
checks=[]
for item in memberrows:
    row={k:'' if item.get(k) is None else str(item[k]) for k in fields}
    row.update(method='NLTHA',state='ULS',run=run.name)
    if row['key']=='wall_bars_concrete':
        row.update(check='RC bars, extrapolation',remark='Above the RC stress ceiling the formula cannot size the wall. See the factored RC stress check.')
    if row['key']=='column_axial':
        row['basis']='Axial reference 0.40 fck Ag. Check concurrent axial load and both moments.'
    row=_wall_display(row)
    if row['key']=='wall_shear_pier':
        q=critical
        assert math.isclose(float(row['ratio']),q['dc36'],rel_tol=1e-5)
        row['remark']=f"At peak, signed kN on {q['cut']} total {q['total_kN']:.2f}, plate {q['plate_kN']:.2f}, RC {q['rc_kN']:.2f}, link {q['link_kN']:.2f}. "+row['remark']
    checks.append(row)
checks.append(dict(checks[0],member='Beam',key='beam_yield',check='All beams, first yield',time_source='',
    ratio=peak['yield_ratio'],demand=abs(peak['signed_peak_strain']),capacity=peak['yield_strain'],unit='strain',
    time_s='',storey=peak['storey'],object=f"{peak['member']} / {peak['element']} {peak['end']}-{peak['bar']}",
    basis='Absolute peak strain divided by Fy/E. Yield is a reference. Cyclic capacity and rotation need separate checks.',
    remark='Envelope only. Peak time unavailable.',status='REVIEW' if peak['yield_ratio']>1 else 'WITHIN',
    source='BeamStrains.csv.gz',role='Comparison'))
assert len(set(row['member']for row in checks))==7
for row in checks:
    assert row['model_sha256']==mid and row['run']==run.name
    if row['time_s']!='':assert 2.125<=float(row['time_s'])<=stop+1e-5
    if row['ratio']!='':
        ratio=float(row['ratio'])
        assert math.isfinite(ratio) and ratio>=0 and (ratio>1)==(row['status']in ('OVER','REVIEW'))
        if row['demand']!='' and row['capacity']!='':
            assert math.isclose(abs(float(row['demand']))/float(row['capacity']),ratio,rel_tol=2e-5,abs_tol=1e-7)
    if row['key']=='wall_bars_concrete':
        assert not row['ratio'] and row['status']=='NO DATA'
save('NewChecks',checks)
assert len(checks)==27+4*bool(int(installed['brace_count']))+bool(int(installed['devices']))
assert len({row['key']for row in checks})==len(checks)
for member,number in [('FVD',int(installed['devices'])),('Brace',int(installed['brace_count']))]:
    assert all((row['status']=='N/A')==(not number)for row in checks if row['member']==member)
assert len(raw[1])==int(installed['devices'])
idx=f"window_{int(official['rank']):02}_{layout}"
receipt=build/'Verified'/(idx+'.json')
url=''
if receipt.is_file():
    asset=read(receipt)
    assert asset['kind']=='window' and asset['name']==idx+'.zip' and asset['axis']==axis and asset['event']=='Kocaeli'
    assert asset['model']==mid and asset['states']==states and asset['member_sha256']==source['member_sha256']
    assert abs(asset['accepted_s']-duration)<1e-7
    source['archive_sha256']=base['archive_sha256']=asset['sha256']
    url=asset['url']
old_n=42 if a.replay else 43
old_c=1884 if a.replay else 1911
frozen=[append('Sources',[source],old_n),append('Windows',[dict(base,archive_url=url)],old_n),append('ReviewChecks',checks,old_c)]
save('Preserved',frozen)
allrows=records(dest/'ReviewChecks.csv')
assert len({tuple(r[k] for k in 'layout method member check run key object storey'.split()) for r in allrows})==len(allrows)
assert len(set(r['run'] for r in records(dest/'Windows.csv')))==old_n+1
assert set(r['run']for r in records(dest/'Windows.csv'))==set(r['run']for r in records(dest/'Sources.csv'))
assert len(set((r['layout'],r['earthquake'],r['direction'],r['part'])for r in records(dest/'Windows.csv')))==old_n+1
save('Motion',[{k:summary[k]for k in records(rev/'REVIEW_41/Motion.csv')[0]}])
save('Solver',[dict(**common,inputs_sha256=sha(run/'Inputs.json'),completed_sha256=sha(run/'Completed.json'),
         summary_sha256=sha(d/'Case_Summary.json'),config_sha256=sha(run/'Nonlinear_RC_Config.json'),
         gate_sha256=sha(d/'Accepted_History_Completion_Gate.json'),step_sha256=sha(d/'Step_Performance.csv'),
         state_count=states,accepted_s=gate['achieved_time_s'],attempts=diag['attempts'],bisections=diag['bisections'],
         tol=diag['accepted_test_tolerance'],relaxed=False,full=False,archive_verified=bool(url))])
print(run.name,collections.Counter((r['role'],r['status'])for r in checks),'pier',critical['dc36'])
target=dest
from partition import rows
g={r['pier']:(int(r['storey']),int(float(r['width_m'])*1000))for r in rows(h/'Wall/Mapping.csv') if r['profile']=='P36'}
assert len(g)==225 and set(l for z,l in g.values())=={2000,4000,6000}
ix={r['run']:r for r in allrows if r['key']=='plate_use'}
def evaluate(a,w,b):
    tau=abs(a[:,6])*1000/(w*b)
    left=1-3*(tau/(.9*345))**2
    assert left.min()>0
    sig=.9*345*np.sqrt(left)
    return np.abs(a[:,8])*4e6/(sig*b*w**2)+(a[:,7]*1000/(sig*b*w))**2
records=[];series=[];review=[]
for s in [source]:
    by=arr
    group=collections.defaultdict(list)
    for c in cuts:
        name=c['pier'];key=name+'@'+format(c['z_m'],'g')
        z,w=g[name]
        a=by[key].astype(float)
        total=max(c['shear_kN'],key=abs)
        own=max(c['plate_shear_kN'],key=abs)
        cap=.9*.6*345*w*36/1000
        r=dict(layout=s['layout'],event=s['earthquake'],axis=s['direction'],storey=z,cut=key,width_mm=w,
          whole_peak_s=float(s['start_s'])+c['peak_shear_time_s'],total_kN=total,steel_peak_kN=own,
          whole36=abs(total)*1.3/cap,web36=abs(own)/cap,whole55=abs(total)*1.3/cap*36/55,web55=abs(own)/cap*36/55)
        for b in (36,55):
            y=str(b)
            if a.shape[1]>=9:
                check=evaluate(a,w,b);k=int(check.argmax())
                for tag,val in zip(['ref','s','V','N','M'],[check[k],t[k]+float(s['start_s']),*a[k,6:9]]):r[tag+y]=float(val)
            else:
                for tag in ['ref','s','V','N','M']:r[tag+y]=None
        group[z].append(r);records.append(r)
    assert len(group)==25 and len(cuts)==375
    for z,cc in sorted(group.items()):
        assert len(cc)==15
        sub={k:cc[0][k]for k in ['layout','event','axis','storey']}
        for tag in ('whole36','web36','ref36','ref55'):
            a=max(cc,key=lambda r:r[tag]or 0.)
            sub[tag]=a[tag];sub[tag+'_cut']=a['cut']if a[tag]!=None else ''
        series.append(sub)
    best=max(records[-375:],key=lambda r:r['ref36']or 0)
    old=ix[s['run']]
    if best['ref36']is None:assert old['status']=='NO DATA'
    else:assert abs(float(old['ratio'])-best['ref36'])<2.e-5,(s['run'],old['ratio'],best)
    review.append(dict(layout=s['layout'],event=s['earthquake'],axis=s['direction'],native=old['ratio'],recovered=best['ref36'],cut=old['object'],signed_states=len(t),channels=s['plate_channels']))
envelope=[]
for z in range(1,26):
    cc=[r for r in records if r['storey']==z]
    known=[r for r in cc if r['ref36'] is not None];assert len(cc)==len(known)==15
    line=dict(storey=z)
    for tag in ['whole36','web36','ref36','ref55']:
        a=max(known if tag.startswith('ref') else cc,key=lambda r:r[tag])
        line[tag]=a[tag];line[tag+'_case']=' '.join([a[k]for k in ['layout','event','axis','cut']])
    for tag in ['whole36','ref36','ref55']:
        line[tag+'_over']=sum((r[tag]or 0)>1 for r in cc)
    envelope.append(line)
print('Plate interaction',review[0]['recovered'],review[0]['cut'],flush=True)
for n,rs in [('Storeys',envelope),('CaseStoreys',series),('Crosscheck',review)]:save(n,rs)
o=io.StringIO();w=csv.DictWriter(o,fieldnames=list(records[0]),lineterminator='\n');w.writeheader();w.writerows(records)
with (target/'SignedPeaks.csv.gz').open('xb')as f:f.write(gzip.compress(o.getvalue().encode(),mtime=0))

if layout=='M0' and axis=='XY':
    published=rev/'REVIEW_41'
    archive=repo/'docs/validation/20261229_REVIEW41'
    filenames=['Sources.csv','Windows.csv','ReviewChecks.csv','NewChecks.csv','Motion.csv','Governing.csv','Coverage.csv','BeamWindows.csv']
    for label in filenames:
        verify(dest/label,sha(published/label))
    verify(dest/'CaseStoreys.csv',sha(published/'KocaeliXY.csv'))
    for label in ['BeamStrains.csv.gz','SignedPeaks.csv.gz','Crosscheck.csv','BeamPeaks.csv','BeamSources.csv','PeakLedger.csv','Preserved.csv']:
        verify(dest/label,sha(archive/label))
    print('Matched 16 archived files by SHA-256')
save('Evidence',[dict(file=f.name,bytes=f.stat().st_size,sha256=sha(f))for f in sorted(dest.iterdir())])
