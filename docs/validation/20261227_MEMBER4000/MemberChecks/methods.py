"""Per-method strength checks for existing member actions, using common cages.

Wall shear and combined axial-flexure envelopes remain separate. P36 stress
is estimated by the compatible strain assumption, without adding it to the
concrete capacity. No component forces at different times are combined to form
a new time history. See ../Build/solve.py for the force archive provenance.
"""
from collections import defaultdict
import math
import numpy as np
from components.model.wall_effective_stiffness import wall_stiffness_factor
from components.nbc105 import reinforcement_design as rd
from components.nonlinear_time_history import wall_steel_plates as plate

def groups(names):
    categories=defaultdict(list)
    for i,n in enumerate(names):
        if n=='ULS_GRAVITY':categories['Gravity'].append(i)
        else:categories['_'.join(n.split('_')[:2])].append(i)
    assert set(categories)=={'Gravity','ESM_ULS','ESM_SLS','MRSM_ULS','MRSM_SLS'}
    return categories

def peak(keys,values,which,names):
    v=np.array(values)
    assert v.shape==(len(keys),len(names))
    by_case=v[:,which]
    i,j=np.unravel_index(np.argmax(by_case),by_case.shape)
    if not np.isfinite(by_case).all():raise ValueError('Member with no finite capacity.')
    return dict(peak_use=by_case[i,j],critical=keys[i],case=names[which[j]],
                n_members=len(keys),above_one=np.count_nonzero(by_case.max(1)>1.))

def grouped(name,digest,series,names):
    records=[]
    for (kind,keys,values) in series:
        if not keys:continue
        for key,idx in groups(names).items():
            records.append(dict(layout=name,model_sha256=digest,group=kind,method=key,
                         **peak(keys,values,idx,names)))
    return records

def brace_cases(name,digest,a,rows):
    return grouped(name,digest,[('CHS workpoint',[x['brace'] for x in rows],[
        x['by_case']for x in rows])],a.names)

def wall_cases(name,digest,a,walls,cb,basis):
    k=len(a.names)
    raw=np.abs(a.wall_g)+np.abs(a.wall_e)
    levels=np.array([wall_stiffness_factor(basis,'ULS')/wall_stiffness_factor(
         basis,'SLS' if '_SLS_' in n else 'ULS')for n in a.names])
    assert levels.max()<=1.
    by_id=defaultdict(list)
    for i,x in enumerate(a.walls):by_id[x['member']].append(i)
    start=[x['pier'] for x in walls]
    out=[]
    for r in walls:
        L,t,zone,fc=r['length_mm'],r['net_mm'],r['end_zone_mm'],r['fck_MPa']
        t1,web,end=plate.concrete_only(r['thickness_mm'],r['plate_mm'],r['web_ratio'],r['end_ratio'])
        assert t1==t
        strong=rd.rc.wall_curve(L,t,web,end,zone,fc,550.)
        weak=rd.rc.wall_weak_curve(L,t,r['vertical_steel_mm2'],fc,550.)
        v=np.zeros((6,k))
        for i in by_id[r['pier']]:
            paired,idx=a.sets('wall',i,[0,4])
            N,M=-paired[:,0],np.abs(paired[:,1])
            V=raw[:,i,:,1].max(axis=1)
            cross=raw[:,i,:,5].max(axis=1)
            np.maximum.at(v[0],idx,rd.rc.use(M,rd.rc.moment_capacity(strong,N)))
            np.maximum.at(v[1],idx,rd.rc.use(cross[idx],rd.rc.moment_capacity(weak,N)))
            if r['end_zone_required']:
                np.maximum.at(v[2],idx,(N*zone/L+M*1e3/(L-zone))/r['end_zone_strength_kN'])
            v[3]=np.maximum(v[3],V*1e3/(.8*t*L*r['shear_stress_limit_MPa']))
            s=r['plate_share']
            factors=levels[idx]*s['N']
            steel_v=levels*V*s['V']
            _,uses=plate.elastic_use(r,N*factors,M*factors,steel_v[idx])
            np.maximum.at(v[4],idx,uses)
            v[5]=np.maximum(v[5],steel_v/r['plate_shear_kN'])
        out.append(v)
    data=np.asarray(out)
    series=[(label,start,data[:,col,:])for col,label in enumerate((
        'RC wall axial and in-plane moment','RC wall transverse moment',
        'RC boundary compression','RC wall shear','P36 combined screen','P36 shear'))]
    series.append(('RC wall method envelope',start,data[:,:4,:].max(1)))
    beams=[];scores=[]
    for r in cb:
        i,=by_id[r['beam']]
        V,N=rd.diagonal_forces(raw[:,i],r['span_m'])
        score=rd.rc.diagonal_steel_mm2(V,N,fy=550.,angle_deg=r['diagonal_angle_deg'])
        beams.append(r['beam']);scores.append(score.max(1)/r['diagonal_provided_mm2'])
    series.append(('Coupling diagonal groups',beams,scores))
    return grouped(name,digest,series,a.names)
