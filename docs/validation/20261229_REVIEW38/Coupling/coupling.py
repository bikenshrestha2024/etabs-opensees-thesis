"""Existing action audit for archived coupling beams. No solver imports or dispatch."""
import csv,collections,gzip,hashlib,json,math,os,sys
from pathlib import Path
if not __debug__: raise RuntimeError("Enable assertions")
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else: os.nice(15)
out,dest=map(Path,sys.argv[1:3])
dest.mkdir(exist_ok=True,parents=True)
repo=Path.cwd()
review=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_37'
def read(p):return json.loads(p.read_bytes())
def rows(p):
    with p.open('r',newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(name,data,compress=False):
    if '--42'in sys.argv and name in ['Intervals','Hinges','HistorySources']:name+='42'
    if '--42'in sys.argv and name in ['ActionEnvelope','LinearSources','ByMethod']:
        if not (dest/(name+('.csv.gz'if compress else '.csv'))).is_file():raise FileNotFoundError('Run base first')
        return
    op,suffix=(gzip.open,'.csv.gz') if compress else (open,'.csv')
    with op(dest/(name+suffix),'xt',newline='',encoding='utf8')as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n');w.writeheader();w.writerows(data)
def near(a,b,eps=1e-7):assert math.isclose(float(a),float(b),abs_tol=eps,rel_tol=eps),(a,b)
def profile(data,windows):
    model=read(data)
    components=collections.defaultdict(list)
    for shell in model['shells']:
        prop=shell['properties']
        if shell['category']=='SHEAR WALL'and not prop.get('steel_plate_m'):
            assert prop['material']=='M45' and prop['thickness']==.6
            components[shell['object']].extend(model['nodes'][str(k)] for k in shell['nodes'])
    ids={}
    for key,xyz in components.items():
        x,y,z=zip(*xyz)
        near(max(x)-min(x),2);near(max(y)-min(y),0);near(max(z)-min(z),1.5)
        ids[key]=f'X{min(y):g}_Z{min(z):g}_gap{min(x):g}-{max(x):g}'
    assert len(ids)==len(set(ids.values()))==100
    return ids
def need(p,v,m,angle,fy=550):
    x=math.radians(angle)
    return (max(abs(v),2*abs(m)/2)/math.sin(x)+abs(p)/math.cos(x))*1000/(1.74*fy)
def peaks(f,n):
    lo,hi,absmax=[[float(x)for x in line.split()]for line in f.read_text().splitlines()]
    assert len(lo)==len(hi)==len(absmax)==100*n,(n,len(lo))
    for a,b,v in zip(lo,hi,absmax):
        near(max(-a,b),v,1e-5)
    return [absmax[j:j+n]for j in range(0,len(lo),n)]
def top(rows,k):return max(rows,key=lambda r:r[k])
settings=rows(review/'Inputs.csv')
windows=rows(review/'Windows.csv')
queue={r['layout']:r for r in rows(review/'Queue.csv')}
indices={r['run']:r for r in rows(review/'ReviewChecks.csv')if r['method']=='NLTHA'and r['key']=='coupling_turn'}
assert len(indices)==len(windows)==40
if '--42' in sys.argv:
    for key in ['M5_Chi-Chi_YX_ULS_1798545086156952400_28700','M6_Chi-Chi_YX_ULS_1798545638980872900_17552']:
        folder=out/'Depth650_4000/Cases'/key[:2]/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/key
        fin=read(folder/'Completed.json')
        assert fin['status']=='NONLINEAR_RC_PROCESS_FINISHED' and (fin['event'],fin['orientation'],fin['limit_state'])==('Chi-Chi','YX','ULS')
        gate=fin['summary']['cases'][0]['completion_gate']
        near(gate['requested_duration_s'],4);near(gate['achieved_time_s'],4)
        assert gate['accepted_channels_finite'] and gate['time_monotonic'] and gate['status']=='TRUNCATED_DIAGNOSTIC'
        windows.append(dict(layout=key[:2],run=key,model_sha256=fin['model_sha256'],inputs_sha256=sha(folder/'Inputs.json'),earthquake='Chi-Chi',direction='YX'))
assert len({(w['layout'],w['earthquake'],w['direction'])for w in windows})==len(windows)
groups={};hist=[];dyn=[];source=[];details=[];summary=[];el=[];files=[];controls=[];rec=[]
for layout in sorted(queue):
    print(layout,flush=True)
    a=out/'Study28/Preview50/Cases'/layout
    b=out/'Depth650_4000/Cases'/layout
    d=out/'Study33/TrialF/Cases'/layout
    ww=[w for w in windows if w['layout']==layout]
    ids=None
    for case,id_ in ((a,queue[layout]['model_sha256']),(b,ww[0]['model_sha256']),(d,queue[layout]['target_sha256'])):
        f=case/'OpenSees_Complete_Model_Data_V118.json'
        assert sha(f)==id_,(case,id_)
        p=profile(f,ww)
        if ids is not None:assert p==ids,case
        else:ids=p
    for w in ww:
        folder=b/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/w['run']
        h=folder/'NONLINEAR_RC'/w['direction']
        cfg=read(folder/'Nonlinear_RC_Config.json')
        design=folder/'Reinforcement_Design.json';strength=folder/'Coupling_Beam_Strength.json'
        assert sha(folder/'Inputs.json')==w['inputs_sha256']
        assert cfg['expected_reinforcement_sha256']==sha(design)==read(h/'Designed_Reinforcement_In_Model.json')['design_sha256']
        assert cfg['coupling_beam_demand_sha256']==sha(strength)
        assert read(strength)['model_data_sha256']==cfg['expected_model_sha256']==w['model_sha256']==ww[0]['model_sha256']
        assert cfg['coupling_beam_hinge_stiffness_factor']==20 and cfg['coupling_beam_hinge_pinching']=='TESTED'
        design_rows=read(design)
        assert design_rows['steel_fy_MPa']==550
        sections={s['beam']:s for s in design_rows['coupling_beams']}
        checks={r['beam']:r for r in rows(h/'Coupling_Beam_Checks.csv')}
        hinges=read(h/'Wall_Coupling_Targets.json')['hinges']
        assert set(sections)==set(ids.values()) and set(hinges)==set(checks)==set(ids)
        force=h/'Coupling_Beam_Peak_Force.out'; disp=h/'Coupling_Beam_Peak_Deformation.out'
        block=[]
        for obj,F,D in zip(hinges,peaks(force,12),peaks(disp,6),strict=True):
            s=sections[ids[obj]];k=checks[obj];n,db=s['diagonal_bars'];alpha=s['diagonal_angle_deg']
            assert s['floor']==int(k['storey'].replace('Story',''))
            assert (s['fck_MPa'],s['span_m'],s['depth_m'],s['thickness_m'])==(45,2,1.5,.6)
            area=n*math.pi*db**2/4;vn=2*.55*area*math.sin(math.radians(alpha))
            near(vn,k['capacity_kN']);near(.87*vn,s['design_strength_kN']);near(F[2],k['shear_kN']);near(D[0]/2,k['hinge_rotation_rad'])
            for i in range(6):near(F[i],F[i+6],1e-6)
            floor=s['floor']
            band=(n,db,alpha,*s['diagonal_cage_mm'],*s['diagonal_hoops_mm'])
            assert band==groups.setdefault(floor,band)
            plateau=float(k['plateau_rad'])
            block.append(dict(layout=layout,run=w['run'],motion=w['earthquake'],direction=w['direction'],object=obj,beam=s['beam'],storey=floor,
                V_kN=F[2],axial_kN=F[0],M_mid_kNm=F[4],T_kNm=F[3],OOP_V_kN=F[1],OOP_M_kNm=F[5],
                nominal_kN=vn,design_kN=.87*vn,ratio_nominal=F[2]/vn,ratio_design=F[2]/(.87*vn),rotation_rad=D[0]/2,plateau_rad=plateau,
                rotation_ratio=D[0]/(2*plateau),floor_N_V_nominal=max(F[2],F[0]*math.tan(math.radians(alpha)))/vn,
                bound_N_V_nominal=(F[2]+F[0]*math.tan(math.radians(alpha)))/vn,screen=k['screen']))
        hist.extend(block)
        rot=top(block,'rotation_ratio');peak=top(block,'V_kN');ax=top(block,'axial_kN');env=top(block,'bound_N_V_nominal')
        if w['run']in indices:near(rot['rotation_ratio'],indices[w['run']]['ratio'])
        dyn.append(dict(layout=layout,motion=w['earthquake'],direction=w['direction'],run=w['run'],yielded=sum(r['screen']=='YIELDED'for r in block),
            peak_rotation_id=rot['object'],rotation_rad=rot['rotation_rad'],rotation_ratio=rot['rotation_ratio'],peak_V_id=peak['object'],V_kN=peak['V_kN'],
            peak_P_id=ax['object'],P_kN=ax['axial_kN'],N_V_upper_id=env['object'],N_V_nominal_upper=env['bound_N_V_nominal'],missing='Signed concurrent end actions'))
        files.append(dict(run=w['run'],model=w['model_sha256'],inputs=w['inputs_sha256'],design=sha(design),strength=sha(strength),
            targets=sha(h/'Wall_Coupling_Targets.json'),force=sha(force),deformation=sha(disp),checks=sha(h/'Coupling_Beam_Checks.csv')))
    inputs={s['combination']:s for s in settings if s['layout']==layout}
    accepted={}
    for f in a.glob('0*/RUNS/LINEAR_FOUNDATION_*/*/*/02_RESULTS/Linear_Combination_Source.json'):
        case=f.parents[2].name
        if case not in inputs or inputs[case]['source_sha256']!=sha(f):continue
        meta=read(f)
        assert meta['model_sha256']==queue[layout]['model_sha256'] and meta['wall_concrete']=='BESIDE_PLATE' and meta['coupling_beam_basis']!='SHELL'
        assert case not in accepted
        csvf=f.with_name('Native_Wall_Section_Actions.csv')
        source.append(dict(layout=layout,case=case,source_sha256=sha(f),wall_sha256=sha(csvf),basis=meta['coupling_beam_basis'],file=csvf.relative_to(a).as_posix()))
        block={}
        for r in rows(csvf):
            if r['kind']!='COUPLING_BEAM':continue
            assert r['combination']==case and r['member']in sections
            assert r['scope']==('CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT' if case.startswith('MRSM') else 'CONCURRENT_SIGNED_STATIC_ACTIONS')
            near(r['length_m'],2);near(r['thickness_m'],.6);near(float(r['z_high_m'])-float(r['z_low_m']),1.5)
            key=(r['member'],r['cut']);assert key not in block
            block[key]=tuple(float(r[k])for k in ('P_kN','V_in_kN','M_in_kNm','T_kNm','V_out_kN','M_out_kNm'))
        assert len(block)==200
        accepted[case]=block
    assert len(accepted)==49,(layout,len(accepted))
    for case,A in accepted.items():
        if '_NEG_' in case:continue
        B=accepted[case.replace('_POS_','_NEG_')]
        method='Gravity' if case=='ULS_GRAVITY'else '_'.join(case.split('_')[:2])
        for (name,end),pos in A.items():
            neg=B[name,end]
            s=sections[name];angle=s['diagonal_angle_deg'];area=s['diagonal_provided_mm2']
            p,v,m,t,ov,om=(max(abs(i),abs(j))for i,j in zip(pos,neg))
            demand=need(p,v,m,angle)
            signed=max(need(*x[:3],angle)for x in (pos,neg)) if not case.startswith('MRSM') else None
            if signed is not None:assert signed<=demand+1e-8
            eq=abs(pos[1]-neg[1])/2
            el.append(dict(layout=layout,method=method,case=case.replace('_POS_','_PM_'),beam=name,storey=s['floor'],cut=end,P_kN=p,V_kN=v,M_kNm=m,T_kNm=t,V_out_kN=ov,M_out_kNm=om,eq_shear_kN=eq,
             trigger=eq/(900*.1*math.sqrt(45)*2/1.5),required_mm2=demand,provided_mm2=area,ratio=demand/area,signed_ratio=None if signed is None else signed/area))
    for method in ['Gravity','ESM_ULS','ESM_SLS','MRSM_ULS','MRSM_SLS']:
        sel=[i for i in el if i['layout']==layout and i['method']==method]
        g=top(sel,'ratio')
        signed=top(sel,'signed_ratio') if not method.startswith('MRSM')else None
        summary.append(dict(**g,peak_signed=None if signed is None else signed['signed_ratio'],signed_beam=signed['beam'] if signed else '',
                   signed_cut=signed['cut'] if signed else '',rows=len(sel),over=len({r['beam']for r in sel if r['ratio']>1}),triggered=len({r['beam']for r in sel if r['trigger']>1})))
print('counts',len(el),len(hist),len(groups),len(summary))
assert len(el)==35000 and len(hist)==100*len(windows) and len(groups)==25 and len(summary)==35
save('ActionEnvelope',el,True);save('Hinges',hist,True);save('ByMethod',summary);save('Intervals',dyn);save('LinearSources',source);save('HistorySources',files)
