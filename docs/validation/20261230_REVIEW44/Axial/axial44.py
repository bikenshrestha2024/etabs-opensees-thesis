"""Read completed P36 M6 YX records only. Run once in outputs/Study44/Axial."""
from pathlib import Path
from collections import defaultdict,Counter
import psutil,json,csv,os,math,hashlib,itertools,sys
if not __debug__:raise RuntimeError('Assertions required')
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
import numpy as np
root=Path(__file__).resolve().parent
out=root.parents[1]
axis='YX'
assert axis in ('XY','YX')
held=out/'Study21/Held'/axis
base=out/'Depth650_4000/Cases/M6'
def j(f):return json.loads(f.read_bytes())
def read(f):
    with f.open(encoding='utf-8-sig',newline='')as g:yield from csv.DictReader(g)
def sha(f):
    with f.open('rb')as g:return hashlib.file_digest(g,'sha256').hexdigest()
def same(a,b,rel=1.e-8):assert math.isclose(float(a),float(b),rel_tol=rel,abs_tol=1.e-9),(a,b)
def write(name,rows):
    p=root/('Axial'+name+('' if axis=='XY' else axis)+'.csv')
    with p.open('x',encoding='utf8',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
    print(p.name,len(rows))
identity=j(held/'Identity.json')
new,=held.glob('M6_Loma-Prieta_'+axis+'_ULS_*')
old=base/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/identity['source']
assert identity['orientation']==axis and not identity['preflight_only']
assert identity['changed_parameters']==['beam_axial_stiffness_ratio']
model=base/'OpenSees_Complete_Model_Data_V118.json'
assert sha(model)==identity['model_sha256']
nodes=j(model)['nodes']
A,B=(j(s/'Inputs.json') for s in (old,new))
assert B==dict(A,plan=dict(A['plan'],beam_axial=1.0))
assert A['plan']['beam_axial']==1e-5 and A['layout']=='M6' and len(A['devices'])==40
assert A['model_sha256']==identity['model_sha256'] and A['config_sha256']==identity['config_sha256']
assert A['plan']['orientation']=='YX' and [i['component'] for i in A['records']]==['B','A']
assert A['plan']['peak_window'] and A['plan']['peak_part']==1 and A['plan']['event']=='Loma Prieta'
t0=A['plan']['start_s']
L=A['plan']['duration_s']
cfg='Nonlinear_RC_Config.json'
C,D=(j(f/cfg)for f in (old,new))
assert sha(old/cfg)==identity['baseline'] and sha(new/cfg)==identity['trial']
paths={'output_dir','live_control_folder','reinforcement_design','wall_boundary_manifest'}
assert {k for k in set(C)|set(D)if C.get(k)!=D.get(k)}-paths=={'beam_axial_stiffness_ratio'}
for key in ['reinforcement_design','wall_boundary_manifest']:assert sha(Path(C[key]))==sha(Path(D[key]))
for key,record in zip(['x_path','y_path'],sorted(A['records'],key=lambda q:q['component']),strict=True):
    assert sha(Path(C[key]))==record['source_sha256']
def high(rows,key):return max(rows,key=lambda r:abs(float(r[key])))
def loc(m):return 'S'+m['storey']+' / '+m['member']+' / '+m['element']
meta=[];sources=[];apices=[];flags=[];plates=[];storeys=[];metrics=defaultdict(list)
for run,ea in [(old,1e-5),(new,1.0)]:
    d=run/'NONLINEAR_RC'/axis
    c=j(run/'Completed.json')
    assert c['status']=='NONLINEAR_RC_PROCESS_FINISHED' and c['orientation']==axis and c['model_sha256']==sha(model)
    assert c['beam_axial']==ea and j(run/cfg)['beam_axial_stiffness_ratio']==ea
    case,=c['summary']['cases']
    gate=j(d/'Accepted_History_Completion_Gate.json')
    diag=case['diagnostics']
    assert gate==case['completion_gate'] and gate['accepted_channels_finite'] and gate['time_monotonic']
    assert gate['status']=='TRUNCATED_DIAGNOSTIC' and not gate['full_record_completed']
    same(gate['achieved_time_s'],L)
    assert diag['accepted_test_tolerance']==1.e-7 and diag['final_relaxed_tolerance'] is None
    states=int(gate['accepted_states'])
    assert states==diag['accepted_steps']+1 and gate['max_accepted_step_s']<=0.0025000001
    reg=j(d/'Nonlinear_Member_Inventory.json')['beam_axial']
    assert reg['ratio']==ea and reg['beams']==3300 and reg['released_beams']==(3300 if ea<1 else 0)
    meta.append(dict(run=run.name,layout='M6',motion='Loma Prieta',direction=axis,beam_EA=ea,start_s=t0,length_s=L,
        accepted_steps=states-1,bisections=diag['bisections'],relaxed=diag['final_relaxed_tolerance'] is not None,
        tol=diag['accepted_test_tolerance'],dt_s=identity['dt_s'],released_segments=reg['released_beams'],
        model_sha256=sha(model),inputs_sha256=sha(run/'Inputs.json'),config_sha256=sha(run/cfg),design_sha256=sha(run/'Reinforcement_Design.json')))
    def add(name,unit,value,location='',basis='All accepted states'):
        assert math.isfinite(value),name
        metrics[name].append((unit,value,location,basis))
    add('First period','s',case['periods_inspected_s'][0],basis='Elastic modes of each configuration')
    add('Rayleigh mass','1/s',case['rayleigh_alphaM'],basis='Retuned for each model')
    add('Rayleigh stiffness','s',case['rayleigh_betaKcomm'],basis='Retuned for each model')
    motion='BaseShear_RoofDisplacement_'+axis+'.csv'
    edge='Floor_Edge_Drift_EXPLORATORY_'+axis+'_V132.csv'
    response=list(read(d/motion));drift=list(read(d/edge))
    assert len(response)==states
    clock=np.array([float(q['time_s'])for q in response])
    assert clock[0]==0 and np.all(np.diff(clock)>0)
    same(clock[-1],L)
    for k in ('X','Y'):
        story=high((r for r in drift if r['axis']==k),'design_drift_ratio')
        v=float(story['design_drift_ratio'])
        same(v,case['max_floor_edge_drift_'+k])
        add('Edge drift '+k,'%',100*v,'S'+story['story_number']+' / edge '+story['edge'])
        for f,metric,unit,scale in [('roof_U'+k+'_m','Roof '+k,'mm',1000),('base_shear_'+k+'_kN','Base shear '+k,'kN',1)]:
            top=high(response,f);v=abs(float(top[f]))
            same(v,case['peak_'+f])
            add(metric,unit,v*scale,'Record %.6f s'%(t0+float(top['time_s'])))
    states_by_tag={q['element']:q for q in read(d/'Member_States.csv')}
    mat={q['element']:q for q in read(d/'Material_States.csv')}
    sections=j(d/'Designed_Reinforcement_In_Model.json')
    limits={x['section_tag']:x['eps_cu'] for x in sections['layouts']if 'section_tag' in x}
    index=j(d/'Full_Recorder_Index.json')
    assert index['samples']==states
    native={i['file']:i for i in index['native']}
    extra=set()
    def peaks(name):
        extra.add(name)
        n=native[name]
        arr=np.loadtxt(d/name).reshape(3,len(n['tags']),len(n['channels']))
        assert np.isfinite(arr).all()
        assert np.allclose(arr[2],np.maximum(abs(arr[0]),abs(arr[1])))
        return n,arr
    for family in ('Beam','Column'):
        section=[q for q in states_by_tag.values() if q['category']==family.upper()]
        assert len(section)==(3300 if family=='Beam' else 450)
        n,arr=peaks(family+'_Peak_Local_Force.out')
        assert n['channels'][:3]==['N_I','Vy_I','Vz_I'] and len(n['tags'])==len(section)
        active={str(tag):i for i,tag in enumerate(n['tags'])}
        N=arr[2,:,0]
        peak=int(N.argmax())
        add(family+' axial |N|','kN',N[peak],loc(states_by_tag[str(n['tags'][peak])]),'Local I end envelope')
        shear=np.hypot(arr[2,:,1],arr[2,:,2])
        for q in section:
            ix=active[q['element']]
            same(q['shear_kN'],shear[ix],2.e-5)
            assert q['member']==n['source'][ix]
        core={}
        for f in native:
            if not f.startswith(family+'_Peak_Core_'):continue
            group,bound=peaks(f)
            assert group['channels'][1]=='core_strain'
            for tag,strain in zip(group['tags'],bound[0,:,1],strict=True):
                key=str(tag)
                if key not in core or strain<core[key][0]:core[key]=(strain,f)
        assert len(core)==len(section)
        for s in section:
            tag=s['element'];compression,source=core[tag]
            limit=limits[sections['frame_section'][str(int(tag)-index['frame_tag_base'])]]
            same(limit,s['core_strain_limit'],1.e-5)
            assert (compression<=-limit)==(mat[tag]['state']=='CORE_CRUSHED')
            s['actual_ratio']=max(0.,-compression)/limit
            if s['actual_ratio']>=1 or (family=='Column' and float(s['yield_ratio'])>=1) or mat[tag]['COVER_LOST_s']!='':
                flags.append(dict(EA=ea,**s,core_compression=compression,direct_core_limit=limit,
                  native_file=source,material_csv_compression=mat[tag]['core_compression_strain'],material_state=mat[tag]['state'],cover_strain=mat[tag]['cover_compression_strain'],cover_loss_s=mat[tag]['COVER_LOST_s'],first_core_before_s=mat[tag]['CORE_CRUSHED_s'],axial_kN=N[active[tag]]))
        for label,col,unit,basis in [('shear','shear_kN','kN','Bound from separate component envelopes'),
                ('plastic rotation','plastic_rotation_rad','rad','Beam local y or column biaxial bound'),
                ('tensile bar strain','tension_strain','strain','Native bar peak'),
                ('bar yield ratio','yield_ratio','ratio','First yield reference'),
                ('core proxy','core_ratio','ratio','Corner bar compression / core limit'),
                ('core fibre ratio','actual_ratio','ratio','Native core compression / section limit')]:
            q=high(section,col);add(family+' '+label,unit,float(q[col]),loc(q),basis)
        add(family+' reaching first yield','segments',sum(float(q['yield_ratio'])>=1 for q in section),'of '+str(len(section)),'Includes core flags')
        add(family+' at core limit','segments',sum(q['actual_ratio']>=1 for q in section),'of '+str(len(section)),'Native core compression')
    assert len(mat)==6950
    add('Elements reaching cover loss','segments',sum(q['COVER_LOST_s']!=''for q in mat.values()),basis='Sampled material state')
    coupling=list(read(d/'Coupling_Beam_Checks.csv'))
    for k,unit in [('shear_kN','kN'),('hinge_rotation_rad','rad')]:
        t=high(coupling,k)
        add('Coupling '+('shear' if unit=='kN' else 'hinge rotation'),unit,float(t[k]),t['storey']+' / '+t['beam'],'Coupling beam envelope')
    brace,force=peaks('Brace_Peak_Local_Force.out')
    m=force[2,:,0].argmax()
    add('Brace axial |N|','kN',force[2,m,0],brace['source'][m]+' / '+str(brace['tags'][m]),'Brace local I end envelope')
    pier='Y12_Z4-8_X6-12'
    cuts=j(d/'Wall_Pier_Section_Forces.json')
    assert cuts['samples']==states
    cut,=[a for a in cuts['cuts'] if a['pier']==pier and a['z_m']==4]
    wall=list(read(d/'Wall_Shear_ACI_Checks.csv'))
    assert len(wall)==275 and all(math.isfinite(float(q['use']))for q in wall)
    assert high((q for q in wall if q['scope']=='PIER'),'use')['member']==pier
    target,=[a for a in wall if a['member']==pier]
    demand=max(map(abs,cut['shear_kN']))
    same(1.3*demand/40240.8,target['use'])
    add('Pier shear','kN',demand,pier+'@4')
    add('Pier shear screen','ratio',float(target['use']),pier+'@4','1.3 times whole-pier shear / 40240.8 kN')
    add('Plate shear at pier','kN',max(map(abs,cut['plate_shear_kN'])),pier+'@4','Independent plate peak')
    idx=j(d/'Member_History_Index.json')
    group,=[g for g in idx['groups'] if g['category']=='PIER']
    hist=np.memmap(d/idx['data'],mode='r',dtype='<f4').reshape(-1,idx['columns'])
    assert np.all(np.diff(hist[:,0])>0) and len(hist)==376 and np.isfinite(hist).all()
    assert len(group['members'])==len(set(group['members']))==375
    same(hist[-1,0],L)
    walls={q['pier']:q for q in j(run/'Reinforcement_Design.json')['walls']}
    candidates=[]
    for i,name in enumerate(group['members']):
        channels=group['channels']
        start=1+group['first']+i*len(channels)
        N,M,V=[hist[:,start+channels.index(ch)].astype(float)for ch in ('N_PLATE_kN','M_PLATE_kNm','V_PLATE_kN')]
        w=walls[name.split('@')[0]]
        length=w['length_mm']
        assert w['plate_mm']==36
        area=36*length
        stress=.9*345*np.sqrt(np.maximum(1-3*(V*1000/area/(.9*345))**2,1.e-9))
        axial=(N*1000/(stress*area))**2
        bending=abs(M)*1.e6/(stress*36*length**2/4)
        use=np.maximum(axial+bending,abs(V)*1000/(.9*.6*345*area))
        k=int(use.argmax())
        candidates.append(dict(EA=ea,cut=name,record_s=t0+float(hist[k,0]),length_mm=length,plate_mm=36,ratio=use[k],
            axial_term=axial[k],bending_term=bending[k],N_kN=N[k],M_kNm=M[k],V_kN=V[k],samples=len(hist)))
    add('Plate references above one','cuts',sum(x['ratio']>1 for x in candidates),basis='Concurrent N-M-V at 0.02 s')
    target,=[i for i in candidates if i['cut']==pier+'@4']
    for label,p in [('local',target),('global',high(candidates,'ratio'))]:
        plates.append(dict(scope=label,**p))
        add('Plate '+label+' reference','ratio',p['ratio'],p['cut'],'Sampled concurrent N, M, V at 0.02 s')
    del hist
    dev={str(r['tag']):r for r in j(d/'Supplemental_FVD_Installation.json')['devices']}
    assert len(dev)==40 and len(coupling)==100 and len(brace['tags'])==72
    groups=defaultdict(list)
    for tag,f in dev.items():
        assert f['parameters']['Cd']==5200 and f['parameters']['alpha']==.4
        groups[f['node_j']].append(tag)
    assert len(groups)==20
    for node,legs in groups.items():
        i,k=[np.asarray(nodes[str(dev[t]['node_i'])]) for t in legs]
        tip=np.asarray(nodes[str(node)])
        assert np.allclose((i+k)[:2]/2,tip[:2])
        same(i[2],k[2]);same(tip[2]-i[2],3.8);same(np.linalg.norm(tip[:2]-i[:2]),3)
    last={};work=Counter();h=defaultdict(float);v=defaultdict(float);ht={};vt={};du=defaultdict(float);qmax=defaultdict(float)
    ticks=itertools.groupby(read(d/'Device_Accepted_Step_History.csv'),key=lambda q:float(q['time_s']))
    for t,(tick,group) in zip(clock,ticks,strict=True):
        same(t,tick)
        load={}
        for q in group:
            tag=q['element_tag']
            assert tag not in load and q['sign_convention']=='UNVERIFIED'
            load[tag]=force=float(q['signed_force_kN'])
            disp=float(q['relative_displacement_m'])
            if tag in last:
                p0,f0=last[tag]
                work[tag]+=.5*(force+f0)*(disp-p0)
            last[tag]=(disp,force)
            du[tag]=max(du[tag],abs(disp));qmax[tag]=max(qmax[tag],abs(force))
        assert load.keys()==dev.keys()
        for node,(i,k) in groups.items():
            horiz=abs(load[i]-load[k])*3/math.hypot(3,3.8)
            vert=abs(load[i]+load[k])*3.8/math.hypot(3,3.8)
            if horiz>h[node]:h[node]=horiz;ht[node]=tick
            if vert>v[node]:v[node]=vert;vt[node]=tick
    summary=list(read(d/'Device_Demand_Summary.csv'))
    for rec in summary:
        tag=rec['element_tag']
        same(work[tag],rec['signed_force_displacement_work_kNm'])
        same(qmax[tag],rec['peak_force_kN']);same(du[tag],rec['peak_displacement_m'])
    for node,(i,k) in groups.items():
        apices.append(dict(EA=ea,storey=dev[i]['storey'],node=node,leg1=i,leg2=k,axis=dev[i]['axis'],
            horizontal_kN=h[node],h_record_s=t0+ht[node],vertical_kN=v[node],v_record_s=t0+vt[node],sign='UNVERIFIED'))
    ledger=j(d/'Energy_Balance.json')
    assert ledger['status']=='PASS'
    same(sum(work.values()),ledger['final']['device_kJ'])
    input_kJ=ledger['final']['input_kJ']
    for storey in (13,25):
        tags=[k for k,f in dev.items()if f['storey']==storey]
        assert len(tags)==20
        u=sum(work[k]for k in tags)
        q=max(tags,key=qmax.get);p=max(tags,key=du.get)
        storeys.append(dict(EA=ea,storey=storey,devices=len(tags),terminal_kJ=u,input_pct=100*u/input_kJ,
            peak_kN=qmax[q],force_tag=q,travel_mm=1000*du[p],travel_tag=p))
    add('Input energy','kJ',input_kJ,'Final','Energy balance')
    add('FVD terminal work','kJ',sum(work.values()),'40 legs','Signed trapezoid F du, sign unverified')
    add('Terminal work / input','%',100*sum(work.values())/input_kJ,'40 legs','Final input energy')
    for label,values,unit,factor in [('FVD force',qmax,'kN',1),('FVD travel',du,'mm',1000)]:
        tag=max(values,key=values.get)
        add(label,unit,factor*values[tag],'S%d / %s'%(dev[tag]['storey'],tag),'Terminal demand')
    for label,values in [('Apex H',h),('Apex V',v)]:
        n=max(values,key=values.get)
        add(label,'kN',values[n],'S%d / node %d'%(dev[groups[n][0]]['storey'],n),'Simultaneous pair projection, signs unverified')
    files=[run/f for f in ('Inputs.json','Completed.json','Nonlinear_RC_Config.json','Reinforcement_Design.json','Wall_Boundary_Zones.json')]
    files+=[d/k for k in (motion,edge,'Full_Recorder_Index.json','Device_Accepted_Step_History.csv','Device_Demand_Summary.csv','Energy_Balance.json','Supplemental_FVD_Installation.json',
       'Member_History_Index.json',idx['data'],'Wall_Shear_ACI_Checks.csv','Wall_Pier_Section_Forces.json','Member_States.csv','Material_States.csv','Coupling_Beam_Checks.csv',
       'Designed_Reinforcement_In_Model.json','Nonlinear_Member_Inventory.json','Accepted_History_Completion_Gate.json')]
    files+=[d/k for k in sorted(extra)]
    for f in files:sources.append(dict(run=run.name,file=f.name,bytes=f.stat().st_size,sha256=sha(f)))
pair=[]
for metric,((unit,x,loc1,basis),(unit2,y,loc2,basis2))in metrics.items():
    assert (unit,basis)==(unit2,basis2)
    pair.append(dict(metric=metric,unit=unit,EA_0_00001=x,EA_1=y,change_pct=100*(y/x-1) if x else '',
                    base_location=loc1,trial_location=loc2,basis=basis))
for name,rows in [('Pair',pair),('Runs',meta),('Flags',flags),('Levels',storeys),('Apex',apices),('Plate',plates),('Sources',sources)]:
    if rows:write(name,rows)
print('Peak working set MiB',psutil.Process().memory_info().peak_wset/2**20 if os.name=='nt' else 'n/a')
