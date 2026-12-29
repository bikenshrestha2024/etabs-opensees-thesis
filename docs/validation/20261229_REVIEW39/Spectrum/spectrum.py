"""Run from repository root. Read archived spectra only. No solver or spectrum generation."""
import io,csv,json,os,math,hashlib,statistics,collections
from pathlib import Path
if not __debug__:raise RuntimeError('Enable assertions')
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:os.nice(15)
out=Path('../outputs');dest=out/'Study39/Spectrum'
source=Path('../engineering-validation-20261206')
s40=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/U55_AUDIT/Sources40.csv')
x=source/'M0_M6_Registered_Input_Verification/matched'
def data(f):return json.loads(f.read_bytes())
def sha(f):
    with f.open('rb')as s:return hashlib.file_digest(s,'sha256').hexdigest()
def rows(f):
    with f.open(encoding='utf-8-sig')as s:return list(csv.DictReader(s))
def save(name,items):
    o=io.StringIO()
    w=csv.DictWriter(o,fieldnames=list(items[0]),lineterminator='\n');w.writeheader();w.writerows(items)
    f=dest/name
    if f.exists():assert f.read_text()==o.getvalue()
    else:f.write_bytes(o.getvalue().encode())
spec=source/'M0_M6_Qualification_Reference_Spectrum.json'
pre=source/'M0_M6_Verified_Motion_Preflight.json'
prov=source/'M0_M6_Qualification_Motion_Provenance.json'
q=data(spec);k=data(pre)
assert sha(prov)==q['motion_provenance_sha256'] and q['oscillator_psa_damping_ratio']==.05
assert not k['original_SeismoMatch_0_33_to_3_scale_logs_verified'] and not k['original_SeismoMatch_lower_of_pair_factor_verified']
grid=q['grid_periods_s'];target=q['target_psa_g']
assert len(grid)==len(target)==144 and grid==sorted(set(grid))
assert grid[0]==.05 and grid[-1]==6
for t,a in zip(grid,target):
    C=.35*1/1.4*(1+15*t if t<.1 else 2.5 if t<=1 else 2.5/t if t<=4 else 10/t**2)
    assert abs(C-a)<1e-12
records={(r['earthquake'],c['component']):c for r in k['records']for c in r['components']}
curves={(s['event'],s['component']):s for s in q['component_spectra_and_windows']}
assert records.keys()==curves.keys() and len(records)==16
for key,r in records.items():
    assert sha(x/r['source_filename'])==r['sha256']==curves[key]['sha256']
    assert len(curves[key]['record_psa_g'])==len(grid)
p36=out/'Depth650_4000/Cases'
p50=out/'Study28/Preview50/Cases'
sources=rows(s40)+rows(out/'Study38/Extra.csv')
assert len(set((s['layout'],s['earthquake'],s['direction'])for s in sources))==len(sources)==42
models=[];verified=collections.Counter();maxdt=0
layouts=sorted({s['layout'] for s in sources})
for lay in layouts:
    site_files=[]
    for model,root in [('P36 linear',p36),('Preview50 ULS',p50)]:
        modal,=list((root/lay/'04_MODAL/RUNS/ULS').rglob('NBC105_Modal_V111.json'))
        a=data(modal)
        inputs=[f for f in (root/lay/'05_MRSM').rglob('Linear_Combination_Source.json') if 'ULS'in f.as_posix().split('/RUNS/')[-1]]
        assert inputs
        for f in inputs:
            case=data(f);site=case['site']
            assert [site[key]for key in ['soil','I','Z','rmu','omegau']]==['C',1.,.35,3.5,1.4]
            assert case['model_sha256']==a['model_sha256']
        t=[r['period_s']for r in a['rows']]
        for axis in ['X','Y']:
            mass=a['mass_coverage'][axis]['cumulative_percent']
            m=next(i+1 for i,v in enumerate(mass)if v>=90)
            assert m==a['first_mode_reaching_target'][axis]
            i1=next(i for i,r in enumerate(a['rows'])if r['classification_candidate']=='Translation '+axis)
            models.append(dict(model=model,layout=lay,axis=axis,modes=len(t),mode90=m,mass40=mass[39],mass90=mass[m-1],Tn=t[m-1],T1_global=t[0],
                upper=math.sqrt(3.5)*t[0],directional_candidate_T=t[i1],T1_verified='No',modal_sha256=sha(modal)))
    signature={}
    for row in [s for s in sources if s['layout']==lay]:
        path=p36/lay/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/row['run']
        assert sha(path/'Inputs.json')==row['inputs_sha256']
        inputs=data(path/'Inputs.json');event=row['earthquake'];ori=row['direction']
        assert inputs['plan']['damping_percent']==2.5 and inputs['plan']['peak_window']
        rdir=path/'NONLINEAR_RC'/ori
        cmd=data(rdir/'OpenSees_Bidirectional_Input_Commands.json')
        assert cmd['common_pair_scale_dimensionless']==1 and cmd['input_is_preprocessed_matched_record'] and cmd['orientation']==ori
        assert len(cmd['commands'])==len(inputs['records'])==2
        for n,(cc,rc) in enumerate(zip(cmd['commands'],inputs['records'])):
            letter=('AB'if ori=='XY'else'BA')[n];reg=records[event,letter]
            assert cc['global_axis']=='XY'[n] and cc['dof']==n+1
            assert cc['source_component']==rc['component']==letter
            assert cc['source_units']=='g' and cc['path_factor_m_s2']==9.81
            assert cc['path_dt_s']==reg['dt_s']==rc['dt'] and rc['source_sha256']==reg['sha256']
        verified[event,ori]+=1
        dt=data(rdir/'NLTHA_Resolved_Integration_Step.json')
        assert dt['applied_dt_s']==.0025 and not dt['directional_T1_verified']
        modpath=rdir/'Nonlinear_Initial_Modal_Audit.json'
        qn=data(modpath);t=qn['periods_s']
        assert qn['model_sha256']==row['model_sha256']==inputs['model_sha256']
        assert len(t)==qn['mode_count']
        for axis in ['X','Y']:
            mass=qn['cumulative_'+axis+'_percent']
            m=next(i+1 for i,v in enumerate(mass)if v>=90)
            assert m==qn['Tn90_'+axis+'_mode'] and t[m-1]==qn['Tn90_'+axis+'_s']
            check=(m,len(t),round(t[m-1],6),round(t[0],6))
            if axis not in signature:
                models.append(dict(model='P36 NL initial',layout=lay,axis=axis,modes=len(t),mode90=m,mass40=mass[39],mass90=mass[m-1],Tn=t[m-1],T1_global=t[0],
                    upper=math.sqrt(3.5)*t[0],directional_candidate_T='',T1_verified='No',modal_sha256=sha(modpath)))
            assert signature.setdefault(axis,check)==check,(lay,axis,signature,check)
            assert dt['applied_dt_s']<=min(.01,min(rc['dt']for rc in inputs['records']),t[0]/100,t[m-1])
assert len(models)==42
def stats(keys,lo,hi):
    assert grid[0]<=lo<hi<=grid[-1]
    signed=[(100*(curves[k]['record_psa_g'][i]/target[i]-1),t,*k)for k in keys for i,t in enumerate(grid) if lo<=t<=hi]
    a=min(signed);b=max(signed)
    return dict(periods=len(signed)//len(keys),deficit_pct=a[0],deficit_s=a[1],deficit_record=a[2]+' '+a[3],
        excess_pct=b[0],excess_s=b[1],excess_record=b[2]+' '+b[3],mean_abs_pct=statistics.mean(abs(z[0])for z in signed))
for item in models:item.update(stats(records,item['Tn'],item['upper']))
component=[]
for model in sorted({z['model']for z in models}):
    subset=[z for z in models if z['model']==model]
    lo=min(r['Tn']for r in subset);hi=max(r['upper']for r in subset)
    print(model,lo,hi,stats(records,lo,hi))
    for key,r in records.items():
        component.append(dict(model=model,event=key[0],component=key[1],lo=lo,hi=hi,dt=r['dt_s'],end=r['end_s'],
            intervals_XY=verified[key[0],'XY'],intervals_YX=verified[key[0],'YX'],matched_sha256=r['sha256'],original_factor='UNVERIFIED',**stats([key],lo,hi)))
save('Periods.csv',models);save('Motion.csv',component)
print(verified)
