"""Trace only completed Gorkha records from verified design IDs. All quantities are research screens."""
from pathlib import Path
import csv,hashlib,json,itertools,math,os,psutil
from collections import defaultdict,Counter
if not __debug__:raise RuntimeError('Enable assertions')
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
import numpy as np
z=Path(__file__).resolve().parent
save=z/'Progress'
live=z.parent/'Depth650_4000/Cases'
def rows(p):
    with p.open(encoding='utf-8-sig',newline='')as f:yield from csv.DictReader(f)
def write(n,data):
    with (save/(n+'.csv')).open('w',encoding='utf8',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
def sha(f):
    with f.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def same(a,b,rel=1.e-6):
    assert math.isclose(float(a),float(b),rel_tol=rel,abs_tol=1.e-7),(a,b)
def peak(a):return max(map(abs,a))
checks=list(rows(save/'MethodChecks.csv'))
windows={w['run']:w for w in rows(save/'Windows.csv')}
results=[r for r in rows(save/'Response.csv') if r['motion']=='Gorkha']
pier='Y12_Z4-8_X6-12'
target=pier+'@4'
couples=[];trace=[];members=[];columns=[];plates=[];legs=[];pairs=[];levels=[];sources=[];changes=[]
def verify_plate(group,name,area_len):
    channels=group['channels']
    i=1+group['first']+group['members'].index(name)*len(channels)
    sig={k:hist[:,i+channels.index(k)].astype('float64') for k in channels}
    L=area_len
    t=walls[name.split('@')[0]]['plate_mm']
    assert t==36
    area=L*t
    N,M,V=[sig[ch]for ch in ('N_PLATE_kN','M_PLATE_kNm','V_PLATE_kN')]
    stress=.9*345*np.maximum(1-3*(V*1000/area/(.9*345))**2,1.e-9)**.5
    axial=(N*1000/(stress*area))**2
    bending=abs(M)*1.e6/(stress*t*L**2/4)
    use=np.maximum(axial+bending,abs(V)*1000/(.9*.6*345*area))
    k=int(np.argmax(use))
    plates.append(dict(**meta,scope='Storey 2 target' if name==target else 'Window maximum',cut=name,record_s=zero+times[k],
        ratio=use[k],axial_term=axial[k],bending_term=bending[k],V_kN=V[k],N_kN=N[k],M_kNm=M[k],
        out_V_kN=sig['V_OUT_PLATE_kN'][k] if 'V_OUT_PLATE_kN'in sig else '',
        out_M_kNm=sig['M_OUT_PLATE_kNm'][k] if 'M_OUT_PLATE_kNm'in sig else '',
        T_kNm=sig['T_PLATE_kNm'][k] if 'T_PLATE_kNm'in sig else '',width_mm=L,plate_mm=t,
        fields=sum('PLATE' in ch for ch in channels)))
    return use[k],sig
def read_devices():
    device_path=d/'Device_Accepted_Step_History.csv'
    dev={str(r['tag']):r for r in read(d/'Supplemental_FVD_Installation.json')['devices']}
    assert len(dev)==int(row['devices'])
    model=live/layout/'OpenSees_Complete_Model_Data_V118.json'
    assert sha(model)==w['model_sha256']
    nodes=read(model)['nodes']
    # Freshly published rows can still name the original run directory.
    # Use the exact archive ID and verify the model, motion and accepted steps.
    ref=windows[row['run']]
    slug=Path(ref['archive_url']).stem.removeprefix('window_')+'_Gorkha_'+row['direction']
    key=Path.cwd()/'docs/validation/20261227_DEPTH650_4000/QuickResults/Runs'/slug/'Checks.csv'
    published=read(key.with_name('Values.json'))
    assert published['model_sha256']==ref['model_sha256']
    assert (published['layout'],published['event'],published['direction'])==(row['layout'],'Gorkha',row['direction'])
    assert int(published['accepted_steps'])==int(row['steps'])
    assert ref['archive_sha256'] in str(published['archive'])
    rec={r['tag']:r for r in rows(key.with_name('Dampers.csv'))}
    assert dev.keys()==rec.keys()
    apex=defaultdict(list)
    for tag,f in dev.items():
        assert f['parameters']['Cd']==5200 and f['parameters']['alpha']==.4
        apex[f['node_j']].append(tag)
    geometry={}
    for node,tags in apex.items():
        assert len(tags)==2
        i,j=[np.asarray(nodes[str(dev[k]['node_i'])]) for k in tags]
        tip=np.asarray(nodes[str(node)])
        assert np.allclose((i+j)[:2]/2,tip[:2])
        same(i[2],j[2]);same(tip[2]-i[2],3.8);same(np.linalg.norm(tip[:2]-i[:2]),3)
        geometry[node]=[0.,0.,0.,0.]
    last={};energy=Counter()
    count=0
    for tick,group in itertools.groupby(rows(device_path),key=lambda a:float(a['time_s'])):
        assert not count or tick>previous
        previous=tick
        count+=1
        forces={}
        for r in group:
            tag=r['element_tag']
            assert tag not in forces and r['sign_convention']=='UNVERIFIED' and r['device_kind']=='FVD'
            forces[tag]=f=float(r['signed_force_kN'])
            u=float(r['relative_displacement_m'])
            if tag in last:
                p0,f0=last[tag]
                energy[tag]+=.5*(f+f0)*(u-p0)
            last[tag]=(u,f)
        assert forces.keys()==dev.keys()
        for node,(i,j) in apex.items():
            a=geometry[node]
            h=abs(forces[i]-forces[j])*3/math.hypot(3,3.8)
            vert=abs(forces[i]+forces[j])*3.8/math.hypot(3,3.8)
            if h>a[0]:a[:2]=[h,tick]
            if vert>a[2]:a[2:]=[vert,tick]
    assert count==int(row['steps'])+1
    same(previous,row['length_s'])
    for node,(i,j) in apex.items():
        h,ht,vert,vt=geometry[node]
        pairs.append(dict(**meta,storey=dev[i]['storey'],node=node,leg1=i,leg2=j,axis=dev[i]['axis'],
            horizontal_kN=h,h_record_s=zero+ht,vertical_kN=vert,v_record_s=zero+vt,sign='UNVERIFIED'))
    ledger=read(d/'Energy_Balance.json')
    assert ledger['status']=='PASS'
    same(sum(energy.values()),ledger['final']['device_kJ'],1.e-5)
    for tag,item in rec.items():
        same(energy[tag],item['energy_kJ'],1.e-5)
        assert energy[tag]>0
        legs.append(dict(**meta,**item,integrated_kJ=energy[tag]))
    for storey in sorted({a['storey'] for a in rec.values()}):
        selected=[a for a in rec.values() if a['storey']==storey]
        force=max(selected,key=lambda a:float(a['force_kN']))
        travel=max(selected,key=lambda a:float(a['stroke_mm']))
        work=sum(energy[a['tag']] for a in selected)
        casepairs=[r for r in pairs if r['run']==run and r['storey']==int(storey)]
        levels.append(dict(**meta,storey=storey,devices=len(selected),terminal_kJ=work,final_input_kJ=ledger['final']['input_kJ'],
                 input_pct=100*work/ledger['final']['input_kJ'],peak_kN=force['force_kN'],force_tag=force['tag'],
                 travel_mm=travel['stroke_mm'],travel_tag=travel['tag'],H_kN=max(a['horizontal_kN'] for a in casepairs),
                 V_kN=max(a['vertical_kN'] for a in casepairs),states=count,sign='UNVERIFIED'))
    for key,field in [('damper_force','force_kN'),('damper_stroke','stroke_mm')]:
        high=max(rec.values(),key=lambda x:float(x[field]))
        assert mc[key]['storey']==high['storey'] and mc[key]['object'].split()[0]==high['tag']
    files.extend([device_path,d/'Energy_Balance.json',d/'Supplemental_FVD_Installation.json'])
for row in results:
    layout,axis,run=row['layout'],row['direction'],row['run']
    w=windows[run]
    meta=dict(layout=layout,direction=axis,run=run)
    zero=float(row['start_s'])
    d=live/layout/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/run/'NONLINEAR_RC'/axis
    design=d.parent.parent/'Reinforcement_Design.json'
    assert sha(d.parent.parent/'Inputs.json')==w['inputs_sha256']
    model=read(design)
    assert model['model_sha256']==w['model_sha256']
    walls={q['pier']:q for q in model['walls']}
    mc={r['key']:r for r in checks if r['method']=='NLTHA' and r['run']==run}
    files=[design]+[d/k for k in ['Wall_Pier_Section_Forces.json','Wall_Shear_ACI_Checks.csv','Wall_Pier_Checks.csv','Member_States.csv','Member_History_Index.json']]
    cuts=read(files[1]);assert cuts['samples']==int(row['steps'])+1
    cut,=[q for q in cuts['cuts'] if q['pier']==pier and q['z_m']==4]
    v=max(cut['shear_kN'],key=abs)
    vp=peak(cut['plate_shear_kN'])
    rc=list(rows(files[3]));aci=list(rows(files[2]))
    q,=[a for a in aci if a['member']==pier]
    n,=[a for a in rc if a['pier']==pier]
    assert q['decides']=='plate' and n['screen']=='STRESS_ABOVE_LIMIT' and not n['steel_needed_mm2']
    assert len(rc)==225 and len(aci)==275
    limit=345*.9*.6*36*6000/1000
    same(q['use'],abs(v)*1.3/limit)
    h=read(files[5]);group,=[g for g in h['groups'] if g['category']=='PIER']
    hist=np.memmap(d/h['data'],mode='r',dtype='<f4').reshape(-1,h['columns'])
    times=hist[:,0].astype(float)
    assert np.all(np.diff(times)>0)
    value,sig=verify_plate(group,target,6000)
    worst=mc['plate_use']['object']
    global_use,_=verify_plate(group,worst,walls[worst.split('@')[0]]['length_mm'])
    same(global_use,mc['plate_use']['ratio'])
    t=cut['peak_shear_time_s']
    assert abs(sig['V_kN']).max()<=abs(v)*1.00001
    same_time=np.flatnonzero(abs(times-t)<1e-6)
    near=int(np.argmin(abs(times-t)))
    trace.append(dict(**meta,pier=pier,storey=2,record_s=zero+t,signed_kN=v,screen=q['use'],plate_peak_kN=vp,plate_ratio=vp/limit,
         local_ref=value,peak_ref=global_use,peak_cut=worst,RC_MPa=n['stress_MPa'],RC_status=n['screen'],required_mm2=n['steel_needed_mm2'],
         rc_over=sum(r['screen']=='STRESS_ABOVE_LIMIT' for r in rc),all_over=sum(float(r['use'])>1 for r in aci),
         nearest_record_s=zero+times[near],nearest_total_kN=sig['V_kN'][near],nearest_plate_kN=sig['V_PLATE_kN'][near],
         at_peak_kN=sig['V_PLATE_kN'][near] if len(same_time) else '',states=cuts['samples'],samples=len(times)))
    data=list(rows(files[4]))
    cols=[r for r in data if r['category']=='COLUMN']
    beams=[r for r in data if r['category']=='BEAM']
    assert (len(cols),len(beams))==(450,3300)
    high=max(cols,key=lambda x:float(x['yield_ratio']))
    cy=[r for r in cols if r['state']=='YIELDED']
    for c in cy:columns.append(dict(**meta,**c))
    def val(k):return mc[k]['ratio'] if k in mc else ''
    members.append(dict(**meta,beam_yielded=sum(r['state']=='YIELDED' for r in beams),beam_ref=val('beam_yield'),beam_location=mc['beam_yield']['object'],
       col_yielded=len(cy),col_ref=high['yield_ratio'],column=high['member'],storey=high['storey'],col_axial_ref=val('column_axial'),
       col_shear=val('column_shear'),beam_VT=val('beam_shear_torsion'),coupling_turn=val('coupling_turn'),
       brace_tension_ref=val('brace_tension'),brace_comp_ref=val('brace_compression'),brace_ext=val('brace_extension'),brace_short=val('brace_shortening'),
       screen_max=row['screen'],above_ref=row['above_ref']))
    path=d/'Coupling_Beam_Checks.csv'
    data=list(rows(path))
    assert len(data)==100
    files.append(path)
    shear=max(data,key=lambda r:float(r['shear_ratio']))
    rotate=max(data,key=lambda r:float(r['hinge_rotation_rad'])/float(r['plateau_rad']))
    sy=float(shear['shear_ratio'])
    turn=float(rotate['hinge_rotation_rad'])/float(rotate['plateau_rad'])
    same(mc['coupling_shear']['ratio'],sy)
    same(mc['coupling_turn']['ratio'],turn)
    same(sy,float(shear['shear_kN'])/float(shear['capacity_kN']))
    couples.append(dict(**meta,yielded=sum(q['screen']=='YIELDED'for q in data),count=len(data),
        shear_beam=shear['beam'],shear_level=shear['storey'],shear_kN=shear['shear_kN'],yield_kN=shear['capacity_kN'],
        yield_ref=sy,plateau_screen=1 if 1<sy<=1.001 else sy,turn_beam=rotate['beam'],turn_level=rotate['storey'],
        rotation_rad=rotate['hinge_rotation_rad'],plateau_rad=rotate['plateau_rad'],turn_ratio=turn))
    if int(row['devices']):read_devices()
    files.append(d/h['data'])
    for f in files:sources.append(dict(**meta,file=f.name,bytes=f.stat().st_size,sha256=sha(f)))
    print(layout,axis,q['use'],value,len(cy),flush=True)
for a,b in [('M1','M2'),('M3','M4'),('M5','M6')]:
    for axis in ['XY','YX']:
        sub={r['layout']:r for r in results if r['direction']==axis}
        if b not in sub or a not in sub:continue
        u,v=sub[a],sub[b]
        assert (u['start_s'],u['length_s'])==(v['start_s'],v['length_s'])
        use={r['layout']:r['screen']for r in trace if r['direction']==axis}
        changes.append(dict(control=a,device=b,direction=axis,start_s=u['start_s'],length_s=u['length_s'],
            **{k:100*(float(v[k])/float(u[k])-1)for k in ('edge_X','edge_Y','roof_X','roof_Y','Vx','Vy')},
            pier_change=100*(float(use[b])/float(use[a])-1),input_pct=sum(r['input_pct'] for r in levels if r['run']==v['run']),
            control_run=u['run'],device_run=v['run']))
for name,data in [('CouplingYield',couples),('PierComparison',trace),('MemberComparison',members),('ColumnYield',columns),('PlateSamples',plates),('DeviceLegs',legs),('DeviceLevels',levels),('ApexPeaks',pairs),('Sources',sources),('LayoutChanges',changes)]:
    write(name,data)
