"""Postprocess the signed member-only 4 m study. Run from repository root.
No recalculation of structural actions is done by this file. Raw force folders
are read only. Global member screening excludes local joint and connector design.
See README.md for scope, validation and reference paths.
"""
from __future__ import annotations
import csv, hashlib, json, math, sys, time
from pathlib import Path
from collections import Counter
import numpy as np
sys.path.insert(0,str(Path.cwd()))
from components.nbc105 import reinforcement_design as rd
from components.nbc105 import linear_foundation_combinations as lf
from components.nbc105.linear_combination_schedule import FOUNDATION_RECEIPT
from components.nonlinear_time_history import wall_steel_plates as plate
from components.model import outrigger_layout as layouts
from components.ui.opensees_studio_case import load_case
from methods import wall_cases,brace_cases
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
BATCH=('M0','M1','M2','M3','M4','M5','M6')
COUNTS=dict(zip(BATCH,(0,20,0,56,36,112,72)))
SUPPORTS={1,2,3,4,5,6,7,8,13,14,23,24,25,26,35,36,41,42,51,52,53,54,63,64,69,70,71,72,73,74,75,76}
rd.FY=550.0

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def save(p,data):
    tmp=p.with_suffix(p.suffix+'.part')
    tmp.write_text(json.dumps(rd._clean(data),ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n',encoding='utf8')
    tmp.replace(p)

def write(p,rows):
    if not rows:return
    tmp=p.with_suffix(p.suffix+'.part')
    with tmp.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n')
        w.writeheader()
        for row in rows:
            w.writerow({k:json.dumps(rd._clean(x),sort_keys=True,allow_nan=False) if isinstance(x,(tuple,list,dict))else x for k,x in row.items()})
    tmp.replace(p)

def cage(level,variant):
    # Equivalent bar data from the old common schedule, without any old demands.
    d,n,t,p,c,b,s=(36,5,math.degrees(math.atan(.5)),77,33,12,48.125)
    if 11<=level<=17:n=4
    if 18<=level<=24: d,n,t,p,c,b,s=36,3,29,72,32,10,32
    if level==25:d,n,t,p,c,b,s=32,5,9.5,70,32,10,36
    if variant in ('R96','Reserve'):
        if 3<=level<=5:d,n,t,p,c,b,s=36,5,27.1,72,30,10,32
        if level==25:t=9.6
    # Reserve is a geometric member sensitivity only. No development or local
    # reinforcement approval is implied. All layouts share the same levels.
    if variant=='Reserve':
        if 1<=level<=10:d,n,t,p,c,b,s=40,4,27.6,80,34,12,36
        if 11<=level<=17:d,n,t,p,c,b,s=36,5,26.56505117707799,77,33,12,48.125
        if 18<=level<=24:d,n,t,p,c,b,s=36,4,26.56505117707799,77,33,12,48.125
        if level==25:t=10.
    theta=math.radians(t)
    width,depth=p+2*c,(n-1)*p+2*c
    cover=750-1000*math.tan(theta)-depth/(2*math.cos(theta))
    rho=rd.rc.link_area(s,width,(width+80)*(depth+80),width*depth,45,550)/rd.rc.bar_area(b)
    assert min(cover-40,p-2*d,1-rho)>=-1e-8,(level,variant,cover,rho)
    return dict(diagonal_bars=[int(2*n),d],diagonal_provided_mm2=2*n*rd.rc.bar_area(d),
        diagonal_angle_deg=t,diagonal_columns=2,diagonal_cage_mm=[width,depth],
        diagonal_hoops_mm=[b,s,n-1],diagonal_bar_pitch_mm=p,nominal_face_cover_mm=cover,
        hoop_screen=rho,hoop_basis='overlapping 2x2 groups, screening only')

def check_case(name):
    folder=ROOT/'Cases'/name
    model=folder/layouts.MODEL
    if not (ROOT/'Done'/name).exists():raise ValueError(f'{name} not released by the batch')
    cfg=json.loads((folder/layouts.CONFIG).read_bytes())
    scope=cfg['member_scope']
    assert scope['layout']==name and scope['study']=='Member4000' and scope['hardware_mass'] is False
    assert 'connection_weights' not in cfg and cfg['core_trial']['storey_height_m']==4.
    assert cfg['core_trial']['resize']['beam_m']==[.8,1.05]
    assert cfg['roof_trial']['reinforcement_trial_MPa']==rd.FY==550 and rd.BRACE_FY==345
    assert cfg['outrigger_layout']['damped']==(name in ('M2','M4','M6'))
    case=load_case(folder);digest=sha(model)
    assert digest==case.model_sha256==(ROOT/'Done'/name).read_text().strip()
    payload=case.payload
    for f in payload['frames']:
        if f['category']=='BEAM':
            assert f['physical_depth_m']==1.05 and f['physical_width_m']==.8
        if f['category']=='COLUMN':
            assert math.isclose(f['length'],4.0) and f['physical_width_m']==f['physical_depth_m']==1.3
    assert math.isclose(max(x[2]for x in payload['nodes'].values()),100.)
    assert sum(s['properties'].get('steel_plate_m')==.036 for s in payload['shells'])==3200
    folders=rd.design_folders(case.root,digest)
    assert len(folders)==49 and 'ULS_GRAVITY' in folders
    evidence=[]
    for k,path in sorted(folders.items()):
        info=json.loads((path/FOUNDATION_RECEIPT).read_bytes())
        assert info['model_sha256']==digest and info['coupling_beam_basis']=='TBI'
        assert info['config_sha256']==case.config_sha256 and not info.get('plate')
        assert info['wall_concrete']=='BESIDE_PLATE'
        assert set(map(int,info['physical_supports']))==SUPPORTS
        evidence.append(dict(layout=name,model_sha256=digest,config_sha256=sha(folder/layouts.CONFIG),
               case=k,wall_sha256=sha(path/lf.WALL_ACTIONS),frame_sha256=sha(path/(lf.MEMBER_ENVELOPES if k.startswith('MRSM') else lf.MEMBER_ACTIONS))))
    a=rd.Actions(folders)
    a.plates=plate.of_piers(payload,digest)
    assert len(a.plates)==225 and {r[0]for r in a.plates.values()}=={36.}
    assert a.wall_g.shape==a.wall_e.shape==(25,475,2,6)
    assert np.isfinite(a.wall_g).all() and np.isfinite(a.wall_e).all()
    assert Counter(n.split('_')[0]for n in a.names)=={'ULS':1,'MRSM':12,'ESM':12}
    return case,a,evidence

def couplings(a):
    rows=[]
    demand=np.abs(a.wall_g)+np.abs(a.wall_e)
    for j,item in enumerate(a.walls):
        assert item['material']=='M45' and float(item['thickness_m'])==.6
        if item['kind']!='COUPLING_BEAM':continue
        name=item['member']
        hi,lo=float(item['z_high_m']),float(item['z_low_m'])
        k=round(hi/4)
        assert 1<=k<=25 and hi==4*k and hi-lo==1.5 and float(item['length_m'])==2.
        f=demand[:,j];V,N=rd.diagonal_forces(f,2.)
        for variant in ('Original','R96','Reserve'):
            detail=cage(k,variant)
            t,area=detail['diagonal_angle_deg'],detail['diagonal_provided_mm2']
            def req(angle):return rd.rc.diagonal_steel_mm2(V,N,fy=550,angle_deg=angle)
            need=req(t)
            i,b=np.unravel_index(need.argmax(),need.shape)
            row=dict(beam=name,variant=variant,floor=k,z_m=lo,span_m=2.,depth_m=1.5,thickness_m=.6,fck_MPa=45.,
                diagonal_case=a.names[i],face=('LEFT','RIGHT')[b],diagonal_V_kN=V[i,b],diagonal_N_kN=N[i,b],
                V_kN=f[...,1].max(),M_kNm=f[...,4].max(),N_kN=f[...,0].max(),design_shear_kN=V.max(),
                peak_V_out_kN=f[...,2].max(),peak_T_kNm=f[...,3].max(),peak_M_out_kNm=f[...,5].max(),
                earthquake_stress_MPa=np.abs(a.wall_e[:,j,:,1]).max()/900,diagonal_needed_mm2=need[i,b],
                design_strength_kN=1.74*area*.550*math.sin(math.radians(t)),
                use_minus_0p1_deg=req(t-.1).max()/area,use_plus_0p1_deg=req(t+.1).max()/area,
                use=need[i,b]/area,reason='DIAGONAL_STRENGTH' if need[i,b]>area else '',**detail)
            row['angle_bound']=max(row['use_minus_0p1_deg'],row['use_plus_0p1_deg'])
            rows.append(row)
    assert len(rows)==300 and len({x['beam']for x in rows})==100
    return rows

def braces(case,a):
    place=rd.member_places(case.payload,a)
    rows=rd.design_braces(case.payload,a,place)
    for x in rows:
        f=case.payload['frames'][x['segment']]
        assert f['properties'].get('round_m')==[.4064,.02] and math.isclose(x['length_m'],5.)
        A=math.pi*20*(406.4-20)
        radius=math.sqrt(406.4**2+366.4**2)/4
        assert math.isclose(A,f['properties']['A']*1e6,rel_tol=.001)
        _,P=rd.brace_strengths(A,5000/radius,345,x['buckling_alpha'])
        x['face_use']=x.pop('use')
        x['workpoint_buckling_kN']=P
        x['use']=max(x['tension_kN']/x['yield_kN'],x['compression_kN']/P)
        x['reason']='CHS_WORKPOINT' if x['use']>1 else ''
        g=a.frame_g[:,place[x['segment']],:,0]
        e=np.abs(a.frame_e[:,place[x['segment']],:,0])
        x['by_case']=np.maximum((g+e).max(1)/x['yield_kN'],(e-g).max(1)/P).tolist()
        assert math.isclose(max(x['by_case']),x['use'])
        for word,d in [('tension',g+e),('compression',e-g)]:
            i,b=np.unravel_index(d.argmax(),d.shape)
            x[word+'_case']=a.names[i];x[word+'_cut']=('I+','J-')[b]
            assert math.isclose(d[i,b],x[word+'_kN'])
        for k in ('connection_kN','floor_pull_kN','floor_steel_mm2'):x.pop(k)
    return rows

def panels(case):
    rows=rd.design_slabs(case)
    assert len({r['slab']for r in rows})==len(rows)==350
    for r in rows:
        assert r['thickness_mm']==140 and r['fck_MPa']==45
        assert math.isclose(r['load_kN_m2'],1.2*r['dead_kN_m2']+1.5*r['live_kN_m2'])
        assert math.isclose(r['live_kN_m2'],1.5 if r['z_m']==100 else 4.,rel_tol=0.,abs_tol=1.e-12)
    return rows


def select_cb(rows,variant):
    selected=[r for r in rows if r['variant']==variant]
    assert len({r['beam'] for r in selected})==len(selected)==100
    return selected

def worst(rows,key='use'):
    return max((float(r[key])for r in rows),default=None)

def project(walls,headers,hashes,variant):
    bars=select_cb(headers,variant)
    info=dict(steel_fy_MPa=550.,walls=walls,coupling_beams=bars,
        model_hashes=hashes,diagonals=variant,approved=False,
        scope='Global member envelopes only. Add compatible frame design before any numerical trial. No local qualification.')
    summary=rd.summarize(dict(beams=[],columns=[],braces=[],joints=[],**info))
    info['summary']={k:summary[k] for k in ('walls','coupling_beams')}
    if len(hashes)==1:info['model_sha256']=next(iter(hashes.values()))
    return info

def select_variant(rows):
    # Use the four-metre revision unless the selected steel or a +/-0.1 deg
    # variation exceeds its force screen. Check the reserve independently.
    for label in ('R96','Reserve'):
        if worst(select_cb(rows,label),'angle_bound')<=1:return label
    return min(('R96','Reserve'),key=lambda v:worst(select_cb(rows,v),'angle_bound'))

def stats(label,hashcode,piers,cb,steel,slabs):
    row=dict(layout=label,model_sha256=hashcode,wall_count=len(piers),
        wall_individual_use=worst(piers),wall_flags=sum(rd.nbc_failure(r)for r in piers),
        IS_side_flags=sum(r['is_shear_use']>1 for r in piers),IS_side_use=worst(piers,'is_shear_use'),
        local_2m=sum(r['length_mm']==2000 for r in piers),
        plate_use=worst(piers,'plate_use'),plate_shear_use=worst(piers,'plate_shear_use'),
        slab_count=len(slabs),slab_use=worst(slabs),slab_flags=sum(bool(r['reason'])for r in slabs),
        CHS=len(steel),CHS_workpoint=worst(steel),CHS_face=worst(steel,'face_use'),
        CHS_flags=sum(bool(r['reason'])for r in steel),approved=False)
    for v in ('Original','R96','Reserve'):
        selected=select_cb(cb,v)
        row.update({v+'_use':worst(selected),v+'_flags':sum(x['use']>1 for x in selected),
                    v+'_angle_bound':worst(selected,'angle_bound'),v+'_angle_flags':sum(x['angle_bound']>1 for x in selected)})
    return row

def wall_identity(a):
    ids={w['member']for w in a.walls if w['kind']=='PIER'}
    assert ids==set(a.plates) and len(ids)==225
    assert Counter(w['kind']for w in a.walls)=={'PIER':375,'COUPLING_BEAM':100}
    return dict(walls=a.walls,plates=a.plates,names=a.names,signed=a.signed)

def run(name):
    case,a,sources=check_case(name)
    where=HERE/name
    where.mkdir(exist_ok=True)
    key=case.model_sha256
    assert key==(ROOT/'Done'/name).read_text().strip()
    ident=wall_identity(a)
    steel=braces(case,a)
    assert len(steel)==COUNTS[name]
    if steel:
        write(where/'CHSMethods.csv',brace_cases(name,key,a,steel))
        for x in steel:x.pop('by_case')
    floors=panels(case)
    cb=couplings(a)
    walls=rd.design_walls(a,practical=True)
    assert len(walls)==225 and all(x['net_mm']==564 and x['plate_mm']==36 for x in walls)
    assert all(r['wall_length_mm']==(12000 if r['pier'][0]=='X' else 6000) for r in walls)
    meta=dict(layout=name,model_sha256=key)
    summary=stats(name,key,walls,cb,steel,floors)
    variant=select_variant(cb)
    summary['local_choice']=variant
    summary['stiffness_basis']=case.payload['wall_flexural_stiffness_basis']
    selected=project(walls,cb,{name:key},variant)
    write(where/'Sources.csv',sources)
    for group,items in [('Braces',steel),('Slabs',floors),('Piers',walls),('Coupling',cb)]:
        write(where/(group+'.csv'),[dict(**meta,**r)for r in items])
    # Reuse only wall cut actions, never the structural domain. Independent
    # rechecks on the same saved cut arrays avoid rereading full frame files.
    with (where/'Walls.npz').open('wb') as f:
        np.savez_compressed(f,gravity=a.wall_g,seismic=a.wall_e,identity=json.dumps(ident,sort_keys=True),source=key)
    summary['array_sha256']=sha(where/'Walls.npz')
    save(where/'Design.json',selected)
    summary['design_sha256']=sha(where/'Design.json')
    write(where/'Summary.csv',[summary])
    print('Computed',name,summary['wall_individual_use'],summary['CHS_workpoint'],variant,
          summary[variant+'_angle_bound'],summary['design_sha256'],flush=True)

def read(p):
    with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))

def joined(names):
    # Assemble the exact wall part of CommonActions with identical cuts and
    # plate ratios. Inactive CHS and FVD slots do not enter wall design.
    all_rows={};hashes={};aa=[]
    for name in names:
        where=HERE/name
        row,=read(where/'Summary.csv')
        key=row['model_sha256']
        assert name==row['layout'] and sha(where/'Walls.npz')==row['array_sha256']
        assert sha(where/'Design.json')==row['design_sha256']
        assert key==(ROOT/'Done'/name).read_text().strip()
        assert key==sha(ROOT/'Cases'/name/layouts.MODEL)
        all_rows[name]=row;hashes[name]=key
        x=rd.Actions.__new__(rd.Actions)
        with np.load(where/'Walls.npz',allow_pickle=False)as z:
            assert z['source'].item()==key
            x.__dict__.update(json.loads(z['identity'].item()))
            x.wall_g=z['gravity'];x.wall_e=z['seismic']
        if aa:assert wall_identity(x)==wall_identity(aa[0])
        aa.append(x)
    full=rd.Actions.__new__(rd.Actions)
    full.names=[name+' '+k for name,x in zip(names,aa,strict=True)for k in x.names]
    full.signed=[k for x in aa for k in x.signed]
    full.walls,full.plates=aa[0].walls,aa[0].plates
    full.wall_g,full.wall_e=(np.concatenate([getattr(x,k) for x in aa])for k in ('wall_g','wall_e'))
    return hashes,all_rows,full,aa

def recheck(a,common):
    # Keep the identical cage map, then envelope actual paired cuts of this
    # layout. Reuse the same RC strength functions as design_walls().
    by_id={}
    for i,w in enumerate(a.walls):
        if w['kind']=='PIER':by_id.setdefault(w['member'],[]).append(i)
    out=[]
    for r in common:
        t,L,b,zone,fck=r['net_mm'],r['length_mm'],r['thickness_mm'],r['end_zone_mm'],r['fck_MPa']
        ids=by_id[r['pier']]
        planes=[a.sets('wall',i,[0,4])for i in ids]
        vals,where=(np.concatenate([x[k]for x in planes])for k in (0,1))
        n,m=-vals[:,0],np.abs(vals[:,1])
        g,e=np.abs(a.wall_g[:,ids]),np.abs(a.wall_e[:,ids])
        V=(g[...,1]+e[...,1]).max()
        side=(g[...,5]+e[...,5]).max()
        curve=rd.rc.wall_curve(L,t,r['web_ratio']*(b/t),r['end_ratio']*(b/t),zone,fck,550.)
        bend=rd.rc.use(m,rd.rc.moment_capacity(curve,n))
        weak=rd.rc.wall_weak_curve(L,t,r['vertical_steel_mm2'],fck,550.)
        weak_use=rd.rc.use(side,rd.rc.moment_capacity(weak,np.array([n.min(),n.max()]))).max()
        shear=rd.rc_wall_shear_design(thickness_mm=t,wall_length_mm=L,fck_mpa=fck,fy_mpa=550.,
                 vertical_ratio=r['vertical_steel_mm2']/(t*L),horizontal_spacing_mm=100.,
                 factored_shear_kn=V,rectangular=True)
        shear_use=shear['shear_stress_mpa']/shear['maximum_shear_strength_mpa']
        boundary=(n*zone/L+m*1e3/(L-zone)).max()/r['end_zone_strength_kN'] if r['end_zone_required'] else 0.
        idx=np.unravel_index((g[...,1]+e[...,1]).argmax(),g.shape[:-1])
        sh=r['plate_share']
        p=plate.elastic_use(r,sh['N']*n,sh['N']*m,sh['V']*V)[0]
        out.append(dict(pier=r['pier'],z_m=r['z_m'],N_bending_kN=n[bend.argmax()],M_bending_kNm=m[bend.argmax()],
             bending_case=a.names[where[bend.argmax()]],bending_use=bend.max(),side_use=weak_use,
             end_use=boundary,V_RC_kN=V,shear_case=a.names[idx[0]],shear_face=('BOTTOM','TOP')[idx[2]],
             shear_use=shear_use,use=max(bend.max(),weak_use,shear_use,boundary),**p))
    return out

def combine(names):
    hashes,status,a,parts=joined(names)
    walls=rd.design_walls(a,practical=True)
    cb=couplings(a);variant=select_variant(cb)
    dest=HERE if set(names)==set(BATCH) else HERE/('Subset_'+'_'.join(names))
    dest.mkdir(exist_ok=True)
    design=project(walls,cb,hashes,variant)
    combined=[];methods=[]
    for name,x in zip(names,parts,strict=True):
        rows=recheck(x,walls)
        methods.extend(wall_cases(name,hashes[name],x,walls,design['coupling_beams'],status[name]['stiffness_basis']))
        if COUNTS[name]:
            more=read(HERE/name/'CHSMethods.csv')
            assert len(more)==5 and all(v['model_sha256']==hashes[name]for v in more)
            methods.extend(more)
        for group,field in [('Coupling diagonal groups',variant+'_use'),('CHS workpoint','CHS_workpoint')]:
            if not status[name][field]:continue
            peak=max(float(v['peak_use'])for v in methods if v['layout']==name and v['group']==group)
            assert math.isclose(peak,float(status[name][field]))

        for r,w in zip(rows,walls,strict=True):
            assert r['pier']==w['pier'] and r['bending_use']<=w['bending_use']+1.e-8
            assert r['shear_use']<=w['shear_use']+1.e-8 and r['end_use']<=w['use']+1.e-8
        status[name].update(common_wall_use=worst(rows),common_wall_above=sum(r['use']>1 for r in rows),
                common_choice=variant,common_CB_use=status[name][variant+'_use'],
                common_CB_angle_bound=status[name][variant+'_angle_bound'])
        combined.extend(dict(layout=name,model_sha256=hashes[name],**r) for r in rows)
    assert len(combined)==len(names)*225
    assert len({(x['layout'],x['pier'])for x in combined})==len(combined)
    for p in ('bending_use','shear_use'):
        assert math.isclose(worst(combined,p),worst(walls,p),abs_tol=1.e-8)
    save(dest/'Common.json',design)
    write(dest/'CommonWalls.csv',walls)
    write(dest/'CommonCB.csv',cb)
    write(dest/'CommonUse.csv',combined)
    write(dest/'Summary.csv',list(status.values()))
    write(dest/'ByMethod.csv',methods)
    print('Common',names,'walls',worst(walls),'flags',sum(rd.nbc_failure(x)for x in walls),
      'CB',variant,worst(select_cb(cb,variant)),worst(select_cb(cb,variant),'angle_bound'),'P36',worst(walls,'plate_use'),sha(dest/'Common.json'),flush=True)

if __name__=='__main__':
    if not __debug__:raise ValueError('Enable assertions')
    if sys.argv[1]=='common':combine(sys.argv[2:] or BATCH)
    else:
        for m in sys.argv[1:]:
            if m not in BATCH:raise ValueError(m)
            run(m)
