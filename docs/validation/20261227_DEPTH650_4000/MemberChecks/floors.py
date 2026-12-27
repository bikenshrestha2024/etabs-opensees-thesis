"""Panel support audit and local plate sensitivities, using only a released model.

The floor is independent of the wall design. The Ritz calculation is a local
one-panel engineering sensitivity. No building actions are recomputed.
See README.md for restraint assumptions and limitations.
"""
from __future__ import annotations
from collections import defaultdict,Counter
from functools import lru_cache
from math import sqrt,pi,isclose
import json
import numpy as np
from numpy.polynomial import Legendre,Polynomial
from components.nbc105 import slab_design as slabs

@lru_cache(None)
def plate(a,b,edges,n,rotation=0.):
    """Uniform unit pressure and D=1. Zero, one or two powers set a free, hinged or clamped edge.
    The four powers apply to the low and high x then low and high y edges.
    Coordinates in m, sag in q/D times m^4, moments in q times m^2.
    """
    nodes,weights=np.polynomial.legendre.leggauss(n+6)
    locations=np.linspace(-1.,1.,101)
    nu=slabs.POISSON
    def line(span,low,high):
        polys=[]
        bound=Polynomial([1.,1.])**low*Polynomial([1.,-1.])**high
        for j in range(n):
            polys.append(bound*Legendre.basis(j).convert(kind=Polynomial))
        def tables(t):
            return [np.column_stack([p.deriv(i)(t)*(2./span)**i for p in polys]) for i in range(3)]
        basis=tables(nodes)
        _,R=np.linalg.qr(np.sqrt(weights[:,None])*basis[0])
        transform=np.linalg.inv(R)
        val,d1,d2=[p@transform for p in basis]
        prod=lambda v,w:v.T@(weights[:,None]*w)
        assert np.max(abs(prod(val,val)-np.eye(n)))<1.e-9
        return prod(d2,d2),prod(d2,val),prod(d1,d1),weights@val,[p@transform for p in tables(locations)]
    xx,x0,xd,fx,X=line(a,*edges[:2])
    yy,y0,yd,fy,Y=line(b,*edges[2:])
    # Kirchhoff bending energy wxx² + wyy² + 2 ν wxx wyy + 2 (1 - ν) wxy².
    # Common Jacobian cancels from stiffness, mass and forcing.
    K=np.kron(xx,np.eye(n))+np.kron(np.eye(n),yy)
    mix=np.kron(x0,y0.T)
    K+=nu*(mix+mix.T)+2*(1-nu)*np.kron(xd,yd)
    if rotation:
        # At each y end, kθ·∫wy² dx in the bilinear form, kθ = rotation·D/b.
        # Factor 2/b accounts for the edge/area integration Jacobian.
        assert edges[2:]==(1,1) and rotation>0
        slope=Y[1][[0,-1],:]
        K+=2*rotation/b**2*np.kron(np.eye(n),slope.T@slope)
    shape=np.linalg.solve(K,np.kron(fx,fy)).reshape(n,n)
    curv=lambda i,j:X[i]@shape@Y[j].T
    sag=curv(0,0)
    mx=-curv(2,0)-nu*curv(0,2)
    my=-curv(0,2)-nu*curv(2,0)
    twist=-(1-nu)*curv(1,1)
    return dict(sag=float(sag.max()),mx=float(abs(mx).max()),my=float(abs(my).max()),
                steel_x=float((abs(mx)+abs(twist)).max()),steel_y=float((abs(my)+abs(twist)).max()),
                lambda1=float(np.linalg.eigvalsh(K)[0]))

def support_map(payload):
    """At each floor recover continuous top traces of beams and walls, including headers."""
    lines=defaultdict(list)
    extents=defaultdict(list)
    for part in payload['frames']+payload['shells']:
        cat=part['category']
        if cat not in ('BEAM','SHEAR WALL','FLOOR'):continue
        pts=[tuple(round(v,5)for v in payload['nodes'][str(k)])for k in part['nodes']]
        if cat=='FLOOR':
            extents[str(part['object'])].extend(pts)
            continue
        z=max(p[2] for p in pts)
        top=[p for p in pts if p[2]==z]
        assert len(top)==2
        across=0 if top[0][0]==top[1][0] else 1
        assert top[0][across]==top[1][across]
        lo,hi=sorted(p[1-across]for p in top)
        size=part['physical_width_m']if cat=='BEAM' else part['properties']['thickness']
        lines[z,across,top[0][across]].append((lo,hi,size))
    boxes={key:tuple((min(v),max(v))for v in zip(*pts))for key,pts in extents.items()}
    out={}
    for key,box in boxes.items():
        z=box[2][0]
        assert box[2][1]==z
        widths=[];neighbours=[]
        for k in [0,1]:
            start,end=box[1-k]
            for side,pos in enumerate(box[k]):
                spans=sorted((max(start,l),min(end,h),w)for l,h,w in lines[z,k,pos] if l<end and h>start)
                if spans:
                    assert spans[0][0]==start and spans[-1][1]==end
                    assert all(f[1]==g[0]for f,g in zip(spans,spans[1:]))
                # The narrowest strip conservatively sets the clear width on a mixed edge.
                widths.append(min((x[2]for x in spans),default=0.))
                joined=sum(max(0.,min(end,other[1-k][1])-max(start,other[1-k][0]))for other in boxes.values()
                           if other[2][0]==z and other[k][1-side]==pos)
                neighbours.append(joined>=(end-start)/2)
        out[key]=box,tuple(widths),tuple(neighbours)
    return out

def strip_check(mx,my,bar,pitch,load,clear,inner_pitch=None):
    """Two symmetric mats. Local X is placed inside local Y for the three-edge case."""
    areas=[pi/4*bar**2*1000/s for s in (pitch,inner_pitch or pitch)]
    ds=[140.-20.-bar/2,140.-20.-1.5*bar]
    assert 140.-2*(20.+2*bar)>=25 and max(pitch,inner_pitch or pitch)<=min(3*min(ds),300.)
    assert all(.87*550*area <= .36*45*1000*d*.0035/(.0055+.87*550/2e5)for d,area in zip(ds,areas))
    need=[max(slabs._needed(m,d,45,550),.0012*140000) for m,d in zip((mx,my),ds)]
    shear=max(load*clear*.5/(d*1.3*slabs.rc.table_19(100*area/(1000*d),45.))for d,area in zip(ds,areas))
    out=dict(bar_mm=bar,pitch_mm=pitch,area_per_face_per_axis_mm2_m=areas[0],outer_d_mm=ds[0],inner_d_mm=ds[1],
        outer_M_kNm_m=mx,inner_M_kNm_m=my,flexure_use=max(need[0]/areas[0],need[1]/areas[1]),shear_use=shear)
    if inner_pitch:out.update(inner_pitch_mm=inner_pitch,inner_area_mm2_m=areas[1])
    return out

def four_edges(row,box,widths,joined,self_weight):
    """Correct support widths on the 6 m panels. Preserve the panel procedure and nominal d=115 mm."""
    dx,dy=(b-a for a,b in box[:2])
    assert dx==dy==6.
    clear=[v-(widths[k]+widths[k+1])/2 for k,v in [(0,dx),(2,dy)]]
    ix=0 if clear[0]<=clear[1] else 1
    spans=[v+.115 for v in clear]
    count=[sum(joined[:2]),sum(joined[2:])]
    code=slabs.panel_case(short=count[1-ix],long=count[ix])
    span=min(spans);ratio=max(spans)/span
    coeff=slabs.coefficients(code,ratio)
    q=row['load_kN_m2']
    checks=strip_check(q*span**2*max(coeff[:2]),q*span**2*max(coeff[2:]),10.,150.,q,max(clear))
    bottom=dict(provided_mm2_m=checks['area_per_face_per_axis_mm2_m'],d_mm=checks['outer_d_mm'])
    final,later=slabs._deflection(span,code,ratio,row['dead_kN_m2'],row['live_kN_m2'],self_weight,
                                 {'short bottom':bottom},140.,45.)
    out=dict(n_supports=4,x_m=row['x_m'],y_m=row['y_m'],z_m=row['z_m'],edge_widths_m=widths,
             effective_x_m=spans[0],effective_y_m=spans[1],outer_direction='XY'[ix],table_case=code,
             final_mm=final,later_mm=later,deflection_use=max(final*250,later*350)/(span*1000),
             frequency_Hz=row['frequency_Hz'],frequency_use=row['frequency_use'],**checks)
    out['use']=max(v for k,v in out.items()if k.endswith('_use'))
    return out

@lru_cache(None)
def three_edges(dead,live,initial,alternate=False):
    """Evaluate one free x edge, a central wall and two parallel walls with headers.
    Spring levels are parametric sensitivities. No measured support stiffness is inferred.
    """
    a,b=4-.3+.115/2,6-.6+.115
    q=1.2*dead+1.5*live
    out=[]
    for label,bcs,k in [('HINGE',(0,1,1,1),0.),('MID_WALL_HELD',(0,2,1,1),0.),
            ('Y_SPRING_1',(0,1,1,1),1.),('Y_SPRING_5',(0,1,1,1),5.),
            ('Y_SPRING_10',(0,1,1,1),10.),('Y_SPRING_20',(0,1,1,1),20.),
            ('Y_HELD',(0,1,2,2),0.),('HELD',(0,2,2,2),0.)]:
        coarse,r=(plate(a,b,bcs,n,k)for n in (9,13))
        # Pair of bars in each orthogonal direction on each face. In the y direction
        # retain a simple one-way strength envelope even when the third support helps.
        y=max(q*b*b/8,q*r['steel_y'])
        checks=(strip_check(y,q*r['steel_x'],10.,50.,q,5.4,75.)if alternate else
                strip_check(y,q*r['steel_x'],12.,90.,q,5.4))
        E=5000*sqrt(45.)
        d=checks['outer_d_mm']
        bar_area=checks['area_per_face_per_axis_mm2_m']
        moment=(dead+live)*r['my']
        def sag(load,modulus):
            inertia=slabs._inertia(moment,bar_area,d,140.,45.,modulus)
            return r['sag']*(1-slabs.POISSON**2)*load*1e12/(inertia*modulus)
        sustained=dead+slabs.SUSTAINED_LIVE*live
        pt=100*bar_area/(1e3*d)
        k4=min((.72 if pt<1 else .65)*sqrt(pt),1.)
        # Retain the larger pinned shrinkage coefficient across all sensitivities.
        shrink=.125*k4*slabs.SHRINKAGE/140*(b*1e3)**2
        final=sag(dead+live,E)+sag(sustained,E/(1+slabs.CREEP))-sag(sustained,E)+shrink
        later=final-sag(initial,E)
        D=E*1e6*.14**3/(12*(1-slabs.POISSON**2))
        f=sqrt(D*r['lambda1']*slabs.GRAVITY_M_S2/(sustained*1e3))/(2*pi)
        out.append(dict(restraint=label,effective_projection_m=a,effective_span_m=b,outer_direction='Y',
            dead_kN_m2=dead,live_kN_m2=live,k_theta_times_L_over_D=k if 'SPRING' in label else None,
            sag_change_pct=100*abs(r['sag']/coarse['sag']-1),
            M_change_pct=100*max(abs(r[w]/coarse[w]-1)for w in ('steel_x','steel_y')),
            Mx_plus_twist_kNm_m=q*r['steel_x'],My_plus_twist_kNm_m=q*r['steel_y'],
            deflection_mm=final,limit_mm=b*1000/250,later_mm=later,later_limit_mm=b*1000/350,
            deflection_use=max(final*250,later*350)/(b*1000),frequency_Hz=f,frequency_use=3/f,
            frequency_035Ig_Hz=f*sqrt(.35),**checks))
    return out

def corrected(case,raw):
    """One row per panel with its actual supports, with three-edge sensitivities referenced by floor type."""
    supports=support_map(case.payload)
    f={};part={}
    for s in case.payload['shells']:
        if s['category']=='FLOOR':
            p=s['properties']
            f[str(s['object'])]=round(p['thickness']*p['weight'],9)
    assert len(supports)==len(f)==350
    assessed=[]
    for row in raw:
        key=row['slab']
        box,widths,joined=supports[key]
        sw=f[key]
        assert isclose(row['dead_kN_m2'],sw+3.,abs_tol=1.e-6)
        if 0 in widths:
            assert widths in ((0.,.6,.6,.6),(.6,0.,.6,.6))
            assert box[0] in ((8.,12.),(12.,16.)) and box[1]==(6.,12.)
            group='ROOF' if isclose(row['z_m'],99.6) else 'OCCUPIED'
            part[group]=three_edges(round(row['dead_kN_m2'],8),round(row['live_kN_m2'],8),sw)
            item=dict(n_supports=3,x_m=row['x_m'],y_m=row['y_m'],z_m=row['z_m'],edge_widths_m=widths,
                      free_edge_x_m=box[0][widths.index(0.)],support_review=group)
        else:
            item=four_edges(row,box,widths,joined,sw)
        assessed.append(dict(slab=key,**item))
    assert Counter(r['n_supports']for r in assessed)=={4:300,3:50}
    return assessed,[dict(group=g,**r) for g,seq in part.items() for r in seq]

def edge_sag(case,assessed,sha):
    """D+L, downward relative to the line between the two wall/header supports at the unframed edge."""
    path,=(case.root/'02_GRAVITY').rglob('Gravity_Result_V110.json')
    gravity=json.loads(path.read_bytes())
    assert gravity['ok'] and gravity['gravity_profile']=='GRAVITY_1.0D_1.0L'
    assert gravity['model_input_sha256']['OpenSees_Complete_Model_Data_V118.json']==case.model_sha256
    assert gravity['model_input_sha256']['OpenSees_Complete_Model_Config_V118.json']==case.config_sha256
    state=gravity['report'].get('stiffness_basis','UNKNOWN')
    nodes={int(n['tag']):n for n in gravity['nodes']}
    selected={r['slab']:r for r in assessed if r['n_supports']==3}
    tags=defaultdict(set)
    for s in case.payload['shells']:
        obj=str(s['object'])
        if s['category']=='FLOOR' and obj in selected:tags[obj].update(int(n)for n in s['nodes'])
    for key,r in selected.items():
        x=r['free_edge_x_m']
        edge=sorted((nodes[n]for n in tags[key] if abs(nodes[n]['x_m']-x)<1.e-6),key=lambda n:n['y_m'])
        low,high=edge[0],edge[-1]
        assert len(edge)>=3 and isclose(low['y_m'],6.) and isclose(high['y_m'],12.)
        assert all(isclose(v['z_m'],r['z_m'])for v in edge)
        slope=(high['uz_m']-low['uz_m'])/6.
        sag=[1e3*(low['uz_m']+slope*(v['y_m']-6.)-v['uz_m']) for v in edge]
        r.update(gravity_edge_sag_mm=max(sag),edge_tag=edge[sag.index(max(sag))]['tag'],
            gravity_edge_samples=len(sag),rx_low_minus_chord_rad=low['rx_rad']-slope,
            rx_high_minus_chord_rad=high['rx_rad']-slope)
    return sha(path),state
