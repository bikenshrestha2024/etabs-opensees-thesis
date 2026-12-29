"""Reproduce the fixed P36 force bounds and the separate Preview50 M0 audit."""
import csv, json, hashlib, math, gzip, os, sys
from collections import Counter, defaultdict
from pathlib import Path
assert __debug__
repo=Path.cwd()
assert (repo/'components/model/run_all_checks.py').is_file()
out=repo.parent/'outputs'
base=out/'Study29'
live=out/'Depth650_4000/Cases'
trial=out/'Study28/Preview50'
dest=base/'Reports'
evidence=base/'Evidence'
prev=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_28'
for path in (dest,evidence):path.mkdir(exist_ok=True,parents=True)
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def rows(p):
    with p.open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def save(p,data):
    p.write_bytes((json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode())
def write(p,data):
    with p.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
def same(a,b,eps=1e-8):
    assert math.isclose(float(a),float(b),rel_tol=eps,abs_tol=eps),(a,b)
def calc(v,n,m,t,L,fy):
    """Project in-plane interaction only, for kN, kNm, mm and MPa."""
    strength=.9*fy*t*L/1000
    shear=abs(v)/(.6*strength)
    r=1-3*(v/strength)**2
    if r<=0:return math.inf
    reduced=strength*math.sqrt(r)
    return max(shear,(n/reduced)**2+4000*abs(m)/(L*reduced))
def folder(r):
    return live/r['layout']/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/r['run']/'NONLINEAR_RC'/r['direction']
def gauge(level):return (55,55,50,45,40)[level-1] if level<=5 else 36
def envelope():
    cases=rows(prev/'Windows.csv')
    assert len(cases)==len({r['run']for r in cases})==31
    index={(r['run'],r['pier'],float(r['z_m'])):r for r in rows(prev/'CompositeCuts.csv')}
    assert len(index)==11625
    samples={r['run']:r for r in rows(prev/'WallTrial.csv')}
    sources=[]; bounds=[]; cuts=[]; ledger=[]
    for c in cases:
        name=c['run']; d=folder(c)
        path=d/'Wall_Pier_Section_Forces.json'
        native=read(path)
        assert len(native['cuts'])==375
        assert sha(d.parent.parent/'Inputs.json')==c['inputs_sha256']
        design=read(d.parent.parent/'Reinforcement_Design.json')
        assert design['model_sha256']==c['model_sha256']
        wall={r['pier']:r for r in design['walls']}
        sources.append(dict(run=name,sha256=sha(path),model_sha256=c['model_sha256'],samples=native['samples']))
        sub=[]
        for raw in native['cuts']:
            pier=raw['pier'];z=raw['z_m']
            j=index.pop((name,pier,z))
            width=wall[pier]['length_mm']
            story=int(j['storey']);T=gauge(story)
            assert int(j['states'])==native['samples'] and wall[pier]['plate_mm']==36
            total=max(map(abs,raw['shear_kN']))
            v=max(map(abs,raw['plate_shear_kN']))
            same(total,j['all_step_total_abs_kN']);same(v,j['all_step_plate_abs_kN'])
            ratio=1.3*total/(.9*.6*345*width*36/1000)
            same(ratio,j['screen_ratio'])
            row=dict(run=name,storey=story,pier=pier,z_m=z,L_mm=width,t_mm=T,total_abs_kN=total,V_abs_kN=v,
                     N_abs_kN=None,M_abs_kNm=None,P36_whole=ratio,Preview_whole=ratio*36/T,P36_bound=None,
                     Preview_bound=None,lower_fy_bound=None)
            if 'plate_vertical_kN' in raw and 'plate_moment_kNm' in raw:
                n=max(map(abs,raw['plate_vertical_kN']));m=max(map(abs,raw['plate_moment_kNm']))
                row.update(N_abs_kN=n,M_abs_kNm=m,P36_bound=calc(v,n,m,36,width,345),
                           Preview_bound=calc(v,n,m,T,width,345),lower_fy_bound=calc(v,n,m,T,width,335))
                assert all(math.isfinite(row[k]) for k in ('P36_bound','Preview_bound','lower_fy_bound'))
            sub.append(row)
        assert len({(r['pier'],r['z_m']) for r in sub})==375
        cuts.extend(sub)
        usable=[r for r in sub if r['P36_bound']!=None]
        assert len(usable)==(375 if int(samples[name]['channels'])>=3 else 0)
        best=max(sub,key=lambda r:r['P36_whole'])
        info=dict(layout=c['layout'],event=c['earthquake'],direction=c['direction'],part=c['part'],
                  cuts=len(sub),with_NMV=len(usable),screen_pier=best['pier'],P36_whole=best['P36_whole'],
                  trial_whole=max(r['Preview_whole']for r in sub),sample_P36=None,bound_P36=None,
                  bound_345=None,bound_335=None,location_345=None,run=name)
        if usable:
            peak=max(usable,key=lambda r:r['Preview_bound'])
            info.update(sample_P36=float(samples[name]['p36']),bound_P36=max(r['P36_bound'] for r in usable),
                        bound_345=peak['Preview_bound'],bound_335=max(r['lower_fy_bound']for r in usable),
                        location_345=peak['pier']+'@'+str(peak['z_m']))
            assert info['sample_P36']<=info['bound_P36']+1e-6
        bounds.append(info)
    assert not index and sum(r['with_NMV']for r in bounds)==9375
    write(dest/'WindowBounds.csv',bounds)
    write(evidence/'CutSources.csv',sources)
    with (evidence/'AllStepBounds.json.gz').open('wb') as file:
        file.write(gzip.compress(json.dumps(cuts,separators=(',',':'),allow_nan=False).encode(),mtime=0))
    for level in range(1,26):
        items=[r for r in cuts if r['storey']==level and r['P36_bound']!=None]
        entry=dict(storey=level,trial_mm=gauge(level),cuts=len(items))
        for fy,field in [(345,'Preview_bound'),(335,'lower_fy_bound')]:
            peak=max(items,key=lambda t:t[field])
            def fits(r,t):
                s=1.3*r['total_abs_kN']*1000/(.9*.6*fy*r['L_mm']*t)
                return s<=1 and calc(r['V_abs_kN'],r['N_abs_kN'],r['M_abs_kNm'],t,r['L_mm'],fy)<=1
            required=next(t for t in range(36,121) if all(fits(r,t) for r in items))
            entry.update({f'upper_{fy}':peak[field],f'over_{fy}':sum(r[field]>1 for r in items),
                          f'min_integer_{fy}_mm':required,f'run_{fy}':peak['run'],
                          f'cut_{fy}':peak['pier']+'@'+str(peak['z_m'])})
        ledger.append(entry)
    write(dest/'FloorBounds.csv',ledger)
    print('Total',len(cuts),'peak bounds',[(k,max(r[k]for r in cuts if r[k]!=None))for k in ('P36_whole','Preview_whole','Preview_bound','lower_fy_bound')])
    print([(r['storey'],r['min_integer_345_mm'],r['min_integer_335_mm'])for r in ledger[:7]])

def local():
    m=rows(prev/'M5Pier.csv')[0];case,=[r for r in rows(prev/'Windows.csv')if r['run']==m['run']]
    d=folder(case);raw=read(d/'Wall_Pier_Section_Forces.json')
    cut,=[k for k in raw['cuts'] if k['pier']==m['pier'] and k['z_m']==4.]
    assert cut['link_shear_kN']==[0.,0.]
    total=cut['shear_kN'][1]
    assert total>abs(cut['shear_kN'][0])
    start=read(d/'Case_Summary.json')['record_start_s']
    when=start+cut['peak_shear_time_s']
    same(total,m['wall_kN']);same(when,m['record_s'])
    plane,=[i for i in raw['planes'] if i['piers']==[m['pier']] and i['z_m']==4.]
    same(total,plane['shear_kN']);same(when,start+plane['peak_shear_time_s'])
    sources={n:sha(d/n)for n in ('Wall_Coupling_Targets.json','Wall_Peak_Global_Force.out','Wall_Pier_Section_Forces.json','Wall_Shear_ACI_Checks.csv','Case_Summary.json')}
    modelpath=live/'M5/OpenSees_Complete_Model_Data_V118.json'
    assert sha(modelpath)==m['model']==case['model_sha256']
    model=read(modelpath)
    tags=read(d/'Wall_Coupling_Targets.json')['walls']
    forces=[list(map(float,line.split())) for line in (d/'Wall_Peak_Global_Force.out').read_text().splitlines()]
    assert len(forces)==3 and all(len(f)==24*len(tags)for f in forces)
    picked=[]
    for i,(shell,tag,ids) in enumerate(tags):
        xyz=[model['nodes'][str(n)]for n in ids]
        if not all(abs(x-12)<1e-6 and 6-1e-6<=y<=12+1e-6 for x,y,z in xyz):continue
        if abs(min(z for x,y,z in xyz)-4)>1e-6:continue
        assert sorted(round(z,5) for x,y,z in xyz)==[4,4,8,8]
        assert model['shells'][shell]['properties']['steel_plate_m']==.036
        for j,(x,y,z) in enumerate(xyz):
            if abs(z-4)>1e-6:continue
            pos=24*i+6*j+1
            mn,mx,ab=[line[pos] for line in forces]
            same(max(abs(mn),abs(mx)),ab,2e-6)
            picked.append(dict(target_index=i,source_shell=shell,tag=tag,local_node=j+1,node_id=ids[j],
                x=x,y=y,z=z,Fy_min_kN=mn,Fy_max_kN=mx,Fy_abs_kN=ab))
    assert len(picked)==16 and len(set(r['tag']for r in picked))==8
    assert len({r['node_id']for r in picked})==9
    write(evidence/'M5_RC_nodes.csv',picked)
    vmax=max(map(abs,cut['plate_shear_kN']))
    rc_lo=total-cut['plate_shear_kN'][1]
    # Sum of separate maxima bounds the simultaneous RC resultant. Round outward
    # by 0.02 kN for the 16 rounded decimal force ordinates in this recorder.
    rc_hi=min(total-cut['plate_shear_kN'][0],sum(j['Fy_max_kN'] for j in picked)+.02)
    assert 0<rc_lo<rc_hi<total
    rc_ref=.62*math.sqrt(45)
    area=(600-36)*.8*6000
    lo,hi=rc_lo*1000/area,rc_hi*1000/area
    nmax=max(map(abs,cut['plate_vertical_kN']));mmax=max(map(abs,cut['plate_moment_kNm']))
    rows0=rows(prev/'M5Samples.csv')
    assert len(rows0)==376
    def at(r,t,fy):return calc(*[float(r[k])for k in ('V_PLATE_kN','N_PLATE_kN','M_PLATE_kNm')],t,6000,fy)
    samples=[r for r in rows0 if abs(float(r['record_s'])-when)<.02]
    assert len(samples)==2 and float(samples[0]['record_s'])<when<float(samples[1]['record_s'])
    checks=[]
    for fy in (345,335):
        for t in (36,40,45,50,55):
            cap=.9*.6*fy*t*6000/1000
            peak=max(rows0,key=lambda r:at(r,t,fy))
            value=at(peak,t,fy);upper=calc(vmax,nmax,mmax,t,6000,fy)
            assert upper>=value
            checks.append(dict(t_mm=t,plate_fy_MPa=fy,reference_kN=cap,amplified_total_kN=1.3*total,
                whole=1.3*total/cap,plate_shear=vmax/cap,plate_shear_x13=1.3*vmax/cap,interaction_sample=value,
                sample_time_s=peak['record_s'],interaction_upper=upper,whole_only_min_mm=t*1.3*total/cap,
                comparison='SAMPLED EXCEEDANCE' if value>1 else ('UPPER WITHIN' if upper<=1 else 'UNRESOLVED')))
    same(checks[0]['whole'],m['project_ratio']);same(checks[0]['plate_shear'],m['plate_ratio'])
    assert checks[0]['whole']>1 and checks[0]['interaction_sample']>1 and checks[4]['interaction_upper']<1
    write(dest/'M5GaugeChecks.csv',checks)
    result=dict(run=m['run'],model=m['model'],pier=m['pier'],cut=cut,peak_s=when,plane=plane,link_abs_kN=0,
        lower_RC_kN=rc_lo,upper_RC_kN=rc_hi,steel_min_kN=total-rc_hi,steel_max_kN=total-rc_lo,
        steel_min_share=1-rc_hi/total,steel_max_share=1-rc_lo/total,net_rc_area_mm2=area,
        stress_min_MPa=lo,stress_max_MPa=hi,reference_MPa=rc_ref,min_ratio=lo/rc_ref,max_ratio=hi/rc_ref,
        rounding_allowance_kN=.02,states=raw['samples'],snapshots=len(rows0),bracketing=samples,
        sources=sources,status='P36 SCREEN EXCEEDED / PREVIEW50 RESPONSE UNVERIFIED')
    save(evidence/'M5Peak.json',result)
    print({k:result[k] for k in ('lower_RC_kN','upper_RC_kN','steel_min_share','steel_max_share','min_ratio','max_ratio')})

def modal():
    import zipfile
    root=trial/'Cases/M0'
    solved=read(trial/'Build/SolvedM0.json')
    orig,=root.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json')
    old=read(orig)
    assert sha(orig)==solved['source_sha256']
    assert [(j['key'],j['status'])for j in old['jobs'] if j['status']!='DONE']==[('COMBINATIONS_ULS','FAILED')]
    assert solved['status']=='FINISHED' and len(solved['jobs'])==13 and all(j['status']=='DONE'for j in solved['jobs'])
    retry,=[j for j in solved['jobs'] if j['key']=='COMBINATIONS_ULS']
    assert retry['original_attempt']==next(j for j in old['jobs'] if j['key']==retry['key'])
    assert '--mrsm-only' in retry['command'] and '96'in retry['command']
    built=read(trial/'Build/BuiltM0.json')
    assert sha(root/'OpenSees_Complete_Model_Data_V118.json')==built['model_sha256']==solved['model_sha256']
    assert sha(root/'OpenSees_Complete_Model_Config_V118.json')==built['config']==solved['config_sha256']
    thin=dict(model=solved['model_sha256'],config=solved['config_sha256'],first_status_sha=sha(orig),
        new_status_sha=sha(trial/'Build/SolvedM0.json'),status=solved['status'],acceptance=solved['design_acceptance'],
        original_issue=retry['original_attempt']['results'],updated=[dict(key=j['key'],status=j['status'],seconds=j['seconds'])for j in solved['jobs']])
    save(evidence/'M0Receipt.json',thin)
    supports=[];result=[];stories=[];combos=[];scales=[];arc=[]
    with zipfile.ZipFile(evidence/'M0_Forces.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=5)as package:
        for state,count,n in [('ULS',16,96),('SLS',8,48)]:
            limit=.025 if state=='ULS' else .006
            m,=(root/f'04_MODAL/RUNS/{state}').rglob('NBC105_Modal_V111.json')
            src,=(root/f'05_MRSM/RUNS/{state}').rglob('MRSM_Results_V132.json')
            md=read(m)
            assert md['returned_modes']==96 and md['model_sha256']==thin['model'] and md['model_config_sha256']==thin['config']
            assert all(r['frequency_Hz']<33 for r in md['rows'])
            arc.append(dict(state=state,modal_sha=sha(m),spectrum_sha=sha(src),numeric_sha=md['modal_numeric_sha256'],
                            T1_s=md['rows'][0]['period_s'],first_X=md['first_mode_reaching_target']['X'],first_Y=md['first_mode_reaching_target']['Y']))
            cases=read(src)
            assert set(cases)=={a+'_'+e for a in 'XY' for e in ['E0','Eminus','Eplus']}
            for key,c in cases.items():
                axis=key[0]
                assert c['model_sha256']==thin['model'] and c['limit_state']==state
                assert c['modal_numeric_sha256']==md['modal_numeric_sha256'] and len(c['modal_rows'])==96
                assert c['support_case']=='PHYSICAL_32' and c['gravity_profile']=='SEISMIC_SOURCE'
                same(c['mass_participation_percent'],md[f'cumulative_U{axis}_percent'])
                assert c['mass_participation_percent']>=90 and c['displacement_scale_from_7_5']==1.
                raw=c['unscaled_modal_base_shear_kN'];ref=c['reference_ESM_base_shear_kN'];scale=c['force_scale']
                same(scale,max(1,ref/raw));same(raw*scale,c['scaled_modal_base_shear_kN'])
                hist=c['stories']
                assert sorted(i['story_number']for i in hist)==list(range(1,26))
                roof=max(hist,key=lambda x:x['story_number'])
                same(roof['height_m'],99.60)
                p=max(hist,key=lambda x:x['design_drift_ratio'])
                result.append(dict(layout='M0',state=state,case=key,modes=96,mass_percent=c['mass_participation_percent'],
                    raw_kN=raw,ESM_kN=ref,force_scale=scale,scaled_kN=c['scaled_modal_base_shear_kN'],displacement_scale=1.,
                    max_drift=p['design_drift_ratio'],storey=p['story_number'],limit=limit,drift_ratio=p['design_drift_ratio']/limit,
                    roof_design_mm=1000*roof['design_displacement_m'],support_cqc_error_percent=c['support_cqc_error_percent']))
                stories.extend(dict(state=state,case=key,**k) for k in hist)
            path=root/f'05_MRSM/RUNS/LINEAR_FOUNDATION_{state}'
            ff=sorted(path.rglob('Linear_Combination_Source.json'))
            assert len(ff)==count and len({sha(g)for g in ff})==1
            if state=='ULS':
                side=trial/'Recovery96/ULS/MRSM'
                assert sha(side/'Linear_Combination_Source.json')==retry['receipt_sha256']==sha(ff[0])
                merged=rows(side/'All_32_Support_Combination_Responses.csv')
            card=read(ff[0]);mo=card['modal']
            assert card['model_sha256']==thin['model'] and card['config_sha256']==thin['config']
            assert card['limit_state']==state and card['method']=='MRSM' and card['wall_concrete']=='BESIDE_PLATE'
            assert card['design_acceptance']=='NOT_VERIFIED'
            assert mo['modes']==mo['modes_recovered']==n and mo['highest_frequency_hz']<33 and min(mo['mass_percent'].values())>=90
            ids=set(map(str,card['physical_supports']))
            assert len(ids)==32
            assert not any(token in ff[0].read_bytes()for token in (b'C:',b'D:',b'Users/'))
            package.write(ff[0],state+'/Source.json')
            for key,k in mo['cases'].items():
                ax=key[0]
                v0=k['unscaled_base_shear_kN'];ref=card['esm_axes'][ax]['base_shear_kN']
                same(k['force_scale'],max(1.,ref/v0));same(k['scaled_base_shear_kN'],k['force_scale']*v0)
                scales.append(dict(state=state,case=key,modes=n,mass_percent=mo['mass_percent'][ax],ESM_kN=ref,**k))
            for f in ff:
                folder=f.parent;file,=folder.glob('MRSM*.csv')
                name=file.stem
                block=rows(file)
                assert len(block)==33 and {r['support_tag']for r in block}==ids|{'GLOBAL_RESULTANT'}
                assert all(r['combination']==name for r in block)
                assert all(math.isfinite(float(row[k]))for row in block for k in list(row)[2:8])
                if state=='ULS':
                    assert block==[r for r in merged if r['combination']==name]
                    assert sha(file)==sha(side/file.name)
                supports.extend(block)
                terms={}
                for field,label,cols,expected in [('Native_Wall_Section_Actions.csv','wall',('member','z_low_m','z_high_m','cut'),950),
                                                  ('Native_Member_Component_Envelopes.csv','frame',('tag','cut'),7500)]:
                    source=folder/field
                    entries=rows(source)
                    assert len(entries)==len({tuple(r[k] for k in cols) for r in entries})==expected
                    assert all(r['combination']==name and r['scope']=='CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT' for r in entries)
                    assert all(math.isfinite(float(r[k]))for r in entries for k in list(r)[-6:])
                    if label=='wall':
                        hit=[r for r in entries if r['member']=='Y12_Z4-8_X6-12' and r['cut']=='BOTTOM' and float(r['z_low_m'])==4]
                        assert len(hit)==1
                        terms['M0_Y12_bottom_V_kN']=float(hit[0]['V_in_kN'])
                    terms[label+'_rows']=len(entries);terms[label+'_sha256']=sha(source)
                    package.write(source,state+'/'+name+'/'+field)
                combos.append(dict(state=state,combination=name,modes=n,UX_percent=mo['mass_percent']['X'],UY_percent=mo['mass_percent']['Y'],
                    supports=32,global_rows=1,**terms,source_sha256=sha(f)))
            if state=='ULS':assert len(merged)==33*count
    assert len(combos)==len(set(r['combination']for r in combos))==24
    for name,table in [('M0Spectra',result),('M0Stories',stories),('M0Mass',arc),('M0Combinations',combos),('M0Scale',scales),('M0Supports',supports)]:
        write(dest/(name+'.csv'),table)
    print('Verified combinations',len(combos),'support and global rows',len(supports),'force archive bytes',(evidence/'M0_Forces.zip').stat().st_size)

def queue():
    entries=[];probe={}
    for order,total in enumerate('0156234',1):
        label='M'+total
        b=read(trial/f'Build/Built{label}.json')
        case=trial/'Cases'/label
        assert sha(case/'OpenSees_Complete_Model_Config_V118.json')==b['config']
        assert b['plated_piers']==225
        done=trial/f'Build/Solved{label}.json'
        plans=list(case.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json'))
        status='WAITING';cnt=0;active=''
        if done.exists() or plans:
            state=read(done if done.exists()else plans[0])
            assert state['model_sha256']==b['model_sha256'] and state['config_sha256']==b['config']
            jobs=state['jobs']
            cnt=sum(j['status']=='DONE'for j in jobs)
            active=', '.join(j['key']for j in jobs if j['status']=='RUNNING')
            status='SOLVED' if done.exists()else 'RUNNING'
            if status=='SOLVED':assert cnt==13
            else:assert not any(j['status']=='FAILED'for j in jobs)
            if label!='M0':
                for j in jobs:
                    if j['stage']=='COMBINATIONS':
                        assert j['command'][j['command'].index('--modes')+1]=='96'
            probe[label]=[dict(key=j['key'],status=j['status'],results=[r for r in j['results']if not any(t in r for t in ('Users','C:', 'D:'))])for j in jobs if j['status']!='WAITING']
        entries.append(dict(layout=label,order=order,status=status,stages=cnt,total=13,current=active,
            D_L_kN=b['full_D_L_kN'],seismic_kN=b['active_Table5_kN'],braces=b['CHS'],devices=b['FVD'],
            model=b['model_sha256'],config=b['config']))
    save(evidence/'PreviewStages.json',probe)
    write(dest/'LayoutQueue.csv',entries)
    print([(r['layout'],r['stages'],r['current'])for r in entries])

if __name__=='__main__':
    envelope()
    local()
    modal()
    queue()
