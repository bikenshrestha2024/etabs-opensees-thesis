"""Read only catalogue-pinned windows. No solver imports. Supply a fresh destination."""
from pathlib import Path
import sys,os,csv,json,hashlib,math,ast,collections,itertools
if not __debug__:raise RuntimeError("Enable assertions")
if os.name=="nt":
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:os.nice(15)
for key in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'): os.environ[key]='1'
import numpy as np
src=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_37')
p=Path('../outputs/Depth650_4000')
target=Path(sys.argv[1])
def read(f):return json.loads(f.read_bytes())
def rows(f):
    with f.open(encoding='utf-8-sig',newline='') as fd:return list(csv.DictReader(fd))
def sha(f):
    with f.open('rb')as fd:return hashlib.file_digest(fd,'sha256').hexdigest()
def save(name,table):
    target.mkdir(parents=True,exist_ok=True)
    with (target/(name+'.csv')).open('x',encoding='utf8',newline='') as fd:
        w=csv.DictWriter(fd,list(table[0]),lineterminator='\n');w.writeheader();w.writerows(table)
def same(a,b):assert math.isclose(float(a),float(b),rel_tol=1e-8,abs_tol=1e-7),(a,b)
def peak(x):return float(np.max(np.abs(x)))
def summary(t,y):return np.sum(.5*(y[1:]+y[:-1])*np.diff(t)[:,None],axis=0)
def folder(r):return p/'Cases'/r['layout']/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/r['run']/'NONLINEAR_RC'/r['direction']
resp=rows(src/'Response.csv')
ids={x['run']:x for x in rows(src/'Windows.csv')}
pier={x['run']:x for x in rows(src/'CompositeWindows.csv')}
margins={(r['run'],r['key']):r for r in rows(src/'ReviewChecks.csv')if r['member']=='FVD'and r['method']=='NLTHA'and r['role']=='Screen'}
legs={(r['layout'],r['source']):r for r in rows(p/'Build/LegsM2M4M6.csv')}
inventory=rows(p/'Build/TrussLocations.csv')
assert len(resp)==len(ids)==len(pier)==40
if len(sys.argv) not in (2,3):raise ValueError('Supply a fresh output directory and optional --add-m6 or --add-yx')
def pier_ratio(d):
    lengths={r['pier']:float(r['length_mm']) for r in rows(d/'Wall_Pier_Checks.csv')}
    cuts=read(d/'Wall_Pier_Section_Forces.json')['cuts']
    assert len(cuts)==375 and len(lengths)==225
    return max(1.3*max(map(abs,r['shear_kN']))/(.9*.6*345*36*lengths[r['pier']]/1000) for r in cuts)
if len(sys.argv)>2:
    assert sys.argv[2] in ('--add-yx','--add-m6') and len(sys.argv)==3
    for layout in (('M5','M6') if sys.argv[2]=='--add-yx'else ('M6',)):
        base=p/'Cases'/layout/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'
        found=[f for f in base.glob(layout+'_Chi-Chi_YX_ULS_*') if (f/'Completed.json').exists()]
        assert len(found)==1,(layout,'require a unique completed case')
        root=found[0];run=root.name;d=root/'NONLINEAR_RC/YX'
        s=read(d/'Case_Summary.json');gate=s['completion_gate'];done=read(root/'Completed.json')
        assert s==done['summary']['cases'][0] and s['status']=='COMPLETED_TRUNCATED_TRIAL'
        assert s['model_sha256']==next(q['model_sha256']for q in ids.values() if q['layout']==layout)
        assert s['orientation']=='YX' and s['limit_state']=='ULS'
        same(s['physical_time_s'],4);same(s['record_start_s'],34.875)
        archive=''
        receipt=p/'Build/Verified'/('window_04_'+layout+'.json')
        if receipt.exists():
            v=read(receipt)
            assert v['event']=='Chi-Chi' and v['axis']=='YX' and v['states']==gate['accepted_states'] and v['model']==s['model_sha256']
            same(v['accepted_s'],4);archive=v['sha256']
        ids[run]=dict(model_sha256=s['model_sha256'],inputs_sha256=sha(root/'Inputs.json'),archive_sha256=archive)
        pier[run]=dict(screen_ratio=pier_ratio(d))
        resp.append(dict(run=run,layout=layout,motion='Chi-Chi',direction='YX',part='1',steps=gate['accepted_states']-1,archive=archive,
            devices=done['devices'],start_s=34.875,length_s=4,edge_X=s['max_floor_edge_drift_X']*100,edge_Y=s['max_floor_edge_drift_Y']*100,
            Vx=s['peak_base_shear_X_kN'],Vy=s['peak_base_shear_Y_kN'],screen=''))
forces=[];runs=[];traces=[];pairs=[];reweight=[];groups=[];keys={}
K=362478.46104403114
C=5200.
alpha=.4
for r in resp:
    run=r['run'];layout=r['layout'];n=int(r['devices'])
    d=folder(r); files=['../../Inputs.json','../../Completed.json','Case_Summary.json','Energy_Balance.json','OpenSees_Bidirectional_Input_Commands.json']
    inp,done,s,e,cmd=[read(d/name)for name in files]
    assert done['status']=='NONLINEAR_RC_PROCESS_FINISHED' and inp['layout']==layout
    assert inp['model_sha256']==s['model_sha256']==done['model_sha256']==ids[run]['model_sha256']
    assert sha(d/files[0])==ids[run]['inputs_sha256']
    assert ids[run]['archive_sha256']==r['archive']
    gate=s['completion_gate'];f=e['final'];plan=inp['plan']
    assert gate['status']=='TRUNCATED_DIAGNOSTIC' and not gate['full_record_completed']
    assert gate['accepted_channels_finite'] and gate['time_monotonic'] and int(r['steps'])+1==gate['accepted_states']
    assert e['status']=='PASS' and e['max_relative_error']<=.05 and f['input_kJ']>0
    assert n==len(inp['devices'])==e['device_element_count']
    assert plan['host_policy']=='REPLACE' and plan['limit_state']=='ULS' and plan['tolerance']==1e-7
    assert plan['beam_axial']==.00001 and plan['damping_percent']==2.5
    same(s['record_start_s'],r['start_s']);same(s['physical_time_s'],r['length_s'])
    k=(layout,r['motion'],r['direction'],r['part'])
    assert k not in keys
    keys[k]=(plan,inp['records'],[(v['source_component'],v['path_dt_s'],v['path_factor_m_s2'],v['global_axis'])for v in cmd['commands']])
    info=dict(layout=layout,motion=k[1],direction=k[2],part=k[3])
    common=dict(**info,devices=n,input_kJ=f['input_kJ'],device_work_kJ=f['device_kJ'],rayleigh_kJ=f['rayleigh_kJ'],max_balance_error=e['max_relative_error'],
        drift_X_pct=float(r['edge_X']),drift_Y_pct=float(r['edge_Y']),base_X_kN=float(r['Vx']),base_Y_kN=float(r['Vy']),
        relative_aX_m_s2=s['peak_floor_relative_accel_X_m_s2'],relative_aY_m_s2=s['peak_floor_relative_accel_Y_m_s2'],
        rotation_rad=s['peak_roof_torsion_rad'],pier_screen=float(pier[run]['screen_ratio']),screen_max=float(r['screen']) if r['screen'] else '')
    for ax in 'XY':
        same(common['drift_'+ax+'_pct'],100*s['max_floor_edge_drift_'+ax])
        same(common['base_'+ax+'_kN'],s['peak_base_shear_'+ax+'_kN'])
    stats={}
    if n:
        files+=['Direct_OpenSeesPy_Model.py','Device_Accepted_Step_History.csv','Device_Demand_Summary.csv','Energy_Balance.csv']
        dev={j['tag']:j for j in inp['devices']}
        ds={int(j['element_tag']):j for j in rows(d/files[-2])}
        assert len(ds)==len(dev)==n and ds.keys()==dev.keys()
        nodes={};mats={};links={}
        with (d/files[-4]).open('r',encoding='utf8')as fd:
            for line in fd:
                if line.startswith(('ops.node(', "ops.uniaxialMaterial('ViscousDamper',", "ops.element('twoNodeLink',")):
                    args=ast.literal_eval(line[line.index('('):line.rindex(')')+1])
                    if line.startswith('ops.node('):nodes[args[0]]=args[1:4]
                    elif line.startswith('ops.uniaxial'):mats[args[1]]=args[2:]
                    else:links[args[1]]=args[2:]
        assert set(mats)==set(dev)
        steps=gate['accepted_states']
        raw=np.loadtxt(d/files[-3],delimiter=',',skiprows=1,usecols=(0,1,2,4,5,6),encoding='utf8')
        assert raw.shape==(steps*n,6) and np.isfinite(raw).all()
        raw=raw.reshape(steps,n,6)
        time=raw[:,0,0]
        assert np.all(raw[:,:,0]==time[:,None]) and np.all(raw[:,:,1:3]==raw[0,:,1:3]) and np.all(np.diff(time)>0)
        assert time[0]==0 and abs(time[-1]-s['physical_time_s'])<1e-8 and np.max(np.diff(time))<=.002500001
        balance=np.loadtxt(d/files[-1],delimiter=',',skiprows=1,usecols=(0,6),encoding='utf8')
        assert np.array_equal(balance[:,0],time)
        tags=list(map(int,raw[0,:,1]));assert set(tags)==set(dev)
        x,v,F=raw[:,:,3],raw[:,:,4],raw[:,:,5]
        assert np.all(F[0]==0)
        xd=x-F/K
        vd=np.sign(F)*(np.abs(F)/C)**(1/alpha)
        dash=summary(time,F*vd)
        work=np.sum(.5*(F[1:]+F[:-1])*np.diff(x,axis=0),axis=0)
        spring=F[-1]**2/(2*K)
        closure=np.cumsum(np.sum(.5*(F[1:]+F[:-1])*np.diff(x,axis=0),axis=1))
        assert np.allclose(closure,balance[1:,1],atol=1e-6,rtol=1e-9)
        same(work.sum(),f['device_kJ'])
        assert min(dash)>0
        items=[]
        for i,tag in enumerate(tags):
            j=dev[tag];s0=ds[tag];l=legs[layout,j['source_frame']]
            assert j['parameters']==dict(K=K,Cd=5200,alpha=.4) and mats[tag]==(K,C,alpha,0.)
            a,b=j['node_i'],j['node_j']
            assert links[tag]==(a,b,'-mat',tag,'-dir',1)
            assert int(j['source_frame'])==raw[0,i,2]==int(s0['source_frame'])
            assert l['model_sha256']==inp['model_sha256'] and (int(l['i']),int(l['j']))==(a,b)
            xyz=nodes[a],nodes[b]
            same(math.dist(*xyz),l['length_m'])
            axis='X' if abs(xyz[0][0]-xyz[1][0])>1e-8 else 'Y'
            assert axis==j['axis']
            floor=j['storey']
            same(xyz[1][2],{13:51.8,25:99.6}[floor])
            same(xyz[1][2]-xyz[0][2],3.8)
            assert int(l['storey'])==floor and int(s0['samples'])==steps
            same(peak(F[:,i]),s0['peak_force_kN']);same(peak(v[:,i]),s0['peak_velocity_m_s']);same(peak(x[:,i]),s0['peak_displacement_m'])
            same(dash[i],s0['maxwell_dashpot_energy_estimate_kNm']);same(work[i],s0['signed_force_displacement_work_kNm']);same(spring[i],s0['maxwell_spring_energy_change_kNm'])
            store=dict(**info,storey=floor,axis=axis,tag=tag,frame=j['source_frame'],bay=j['bay'],F_kN=peak(F[:,i]),travel_mm=1000*peak(x[:,i]),speed_m_s=peak(v[:,i]),
                dash_mm=1000*peak(xd[:,i]),dash_speed_m_s=peak(vd[:,i]),dash_power_kW=peak(F[:,i]*vd[:,i]),dash_kJ=dash[i],terminal_work_kJ=work[i],spring_kJ=spring[i],
                work_error_kJ=work[i]-dash[i]-spring[i],record_peak_force_s=time[np.argmax(abs(F[:,i]))]+s['record_start_s'])
            items.append(store)
        forces.extend(items)
        def hi(k):return max(q[k] for q in items)
        cond=sorted(set(j['storey']for j in dev.values()))
        assert cond==[int(j['upper_level'])for j in inventory if j['layout']==layout and int(j['FVD'])]
        for floor in cond:
            for axis in 'XY':
                g=[q for q in items if q['axis']==axis and q['storey']==floor]
                ix=[tags.index(q['tag'])for q in g]
                assert len(g) in (8,12)
                groups.append(dict(**info,storey=floor,axis=axis,count=len(g),dash_kJ=dash[ix].sum(),dash_share=dash[ix].sum()/dash.sum(),per_device_kJ=dash[ix].mean(),
                    F_kN=peak(F[:,ix]),peak_total_absolute_kN=peak(abs(F[:,ix]).sum(axis=1)),
                    peak_simultaneous_power_kW=peak((F[:,ix]*vd[:,ix]).sum(axis=1))))
        rated=hi('F_kN')*1.15*1.3**alpha; travel=hi('travel_mm')*1.3+10
        if r['screen']:
            same(rated,margins[run,'damper_force']['demand']);same(travel,margins[run,'damper_stroke']['demand'])
        assert not gate['device_qualification_verified']
        stats=dict(dash_kJ=dash.sum(),spring_kJ=spring.sum(),dash_per_input=dash.sum()/f['input_kJ'],work_per_input=f['device_kJ']/f['input_kJ'],peak_F_kN=hi('F_kN'),
            factored_F_kN=rated,travel_mm=hi('travel_mm'),factored_travel_mm=travel,peak_dash_mm=hi('dash_mm'),peak_v_m_s=hi('speed_m_s'),
            peak_dash_v_m_s=hi('dash_speed_m_s'),max_one_dash_kJ=hi('dash_kJ'),peak_one_dash_kW=hi('dash_power_kW'),peak_system_dash_kW=peak((F*vd).sum(axis=1)),
            input_outrigger_storeys=' '.join(map(str,inp['storeys'])),verified_storeys=' '.join(map(str,cond)),outrigger_list_covers_all_devices=int(inp['storeys']==cond))
        print(layout,k[1:3],round(dash.sum(),2),round(stats['dash_per_input'],4),flush=True)
    same(pier_ratio(d),common['pier_screen'])
    files+=['Wall_Pier_Checks.csv','Wall_Pier_Section_Forces.json']
    runs.append(dict(**common,**stats))
    traces.append(dict(**info,run=run,model_sha256=inp['model_sha256'],steps=r['steps'],archive=r['archive'],**{Path(name).stem+'_sha256':sha(d/name)for name in files}))

def metric(r):
    return dict(edge=max(r['drift_X_pct'],r['drift_Y_pct']),X=r['drift_X_pct'],Y=r['drift_Y_pct'],base=max(r['base_X_kN'],r['base_Y_kN']),pier=r['pier_screen'],
                relative_accel=max(r['relative_aX_m_s2'],r['relative_aY_m_s2']),rotation=abs(r['rotation_rad']))
for u in runs:
    parent={'M1':'M0','M2':'M1','M3':'M0','M4':'M3','M5':'M0','M6':'M5'}.get(u['layout'])
    if not parent:continue
    key=(u['motion'],u['direction'],u['part'])
    for ref in ([parent] if parent=='M0' else [parent,'M0']):
        if (ref,*key) not in keys:
            assert (ref,*key)==('M5','Chi-Chi','YX','1') and sys.argv[2]=='--add-m6'
            continue
        assert keys[u['layout'],*key]==keys[ref,*key]
        q=next(j for j in runs if j['layout']==ref and (j['motion'],j['direction'],j['part'])==key)
        m0,m1=metric(q),metric(u)
        pairs.append(dict(reference=ref,layout=u['layout'],motion=key[0],direction=key[1],part=key[2],
            **{k+'_change_pct':100*(m1[k]/m0[k]-1)for k in m0}))
def stats(rows):
    values={}
    for name in ('edge','base','pier','relative_accel','rotation'):
        arr=[a[name+'_change_pct'] for a in rows]
        values.update({name+'_lower':sum(v<0 for v in arr),name+'_median_pct':np.median(arr),name+'_worst_pct':max(arr)})
    return values
contrasts=[]
for ref,layout in sorted(set((a['reference'],a['layout'])for a in pairs)):
    arr=[r for r in pairs if (r['reference'],r['layout'])==(ref,layout)]
    contrasts.append(dict(reference=ref,layout=layout,windows=len(arr),**stats(arr)))
overview=[]
for layout in ('M2','M4','M6'):
    sub=[r for r in runs if r['layout']==layout]
    legs0=[r for r in forces if r['layout']==layout]
    sx=sum(r['dash_kJ'] for r in legs0 if r['axis']=='X')
    total=sum(r['dash_kJ']for r in sub)
    overview.append(dict(layout=layout,windows=len(sub),legs=len(legs0),accepted_samples=sum(r['devices']*int(t['steps'])+r['devices'] for r,t in zip(runs,traces)if r['layout']==layout),
        dash_per_input_sum=total/sum(r['input_kJ']for r in sub),min_share=min(r['dash_per_input']for r in sub),max_share=max(r['dash_per_input']for r in sub),
        X_dash_fraction=sx/total,level13_dash_fraction=sum(r['dash_kJ']for r in legs0 if r['storey']==13)/total,
        **{key:max(r[key]for r in sub) for key in ('peak_F_kN','factored_F_kN','travel_mm','factored_travel_mm','peak_dash_mm','peak_v_m_s','peak_dash_v_m_s','max_one_dash_kJ','peak_one_dash_kW','peak_system_dash_kW')}))
    for family in (['axis','floor']if layout=='M6'else ['axis']):
        selected=lambda a: a['axis']=='X' if family=='axis' else a['storey']==13
        ratio=sum(selected(a) for a in legs0)/sum(not selected(a) for a in legs0)
        for scale in (.90,.95,1.,1.05,1.10):
            second=1-(scale-1)*ratio
            gain=[];peak_force=0;peak_work=0
            for w in sub:
                cases=[a for a in legs0 if a['motion']==w['motion'] and a['direction']==w['direction']]
                weights=[scale if selected(a) else second for a in cases]
                same(sum(weights),w['devices'])
                gain.append(100*(sum(a['dash_kJ']*k for a,k in zip(cases,weights))/w['dash_kJ']-1))
                peak_force=max(peak_force,max(a['F_kN']*k for a,k in zip(cases,weights)))
                peak_work=max(peak_work,max(a['dash_kJ']*k for a,k in zip(cases,weights)))
            reweight.append(dict(layout=layout,family=family,first='X' if family=='axis' else '13',second='Y' if family=='axis' else '25',Cd_first=round(C*scale,6),Cd_second=round(C*second,6),
              min_delta_work_pct=min(gain),median_delta_work_pct=np.median(gain),max_delta_work_pct=max(gain),higher_windows=sum(v>1e-7 for v in gain),windows=len(gain),
              max_project_force_kN=peak_force*1.15*1.3**alpha,max_one_dash_kJ=peak_work,basis='Fixed dashpot velocity histories only',decision='HOLD'))
assert len(runs) in (40,41,42)and len(forces)==(440 if len(runs)==40 else 480)
for name,table in [('Summary',overview),('Pairs',pairs),('Contrasts',contrasts),('Budget',reweight),('Groups',groups),('Devices',forces),('Runs',runs),('Evidence',traces)]:
    fields=list(dict.fromkeys(k for entry in table for k in entry))
    save(name,[{k:t.get(k,'')for k in fields}for t in table])
print(len(runs),len(forces),len(pairs),len(groups))
