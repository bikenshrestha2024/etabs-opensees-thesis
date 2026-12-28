"""Freeze global actions and re-evaluate the uncapped reinforcement. No load redistribution.

Compute flexural resistance and the resulting capacity shear every time. Keep the saved
torsional moment allowance for flexure, conservative for any increase in width at fixed
depth. Compute shear stress with the candidate width. This does not assess a revised
column, joint, serviceability response or mass. No candidate is passed to the solver.
"""
import json
import math
from collections import defaultdict
from functools import lru_cache
from audit import HERE,read,write,close
from design import Face,rc,depth

def face(r,key):
    n=int(r[key+'_outer'])
    return Face(n+int(r[key+'_inner']),int(r[key+'_diameter_mm']),n,int(r['inward_mm']),float(r[key+'_extra_gap_mm']))

@lru_cache(None)
def capacity(t,c,b,grade):
    return float(rc.moment_capacity(rc.beam_curve(b,1050,t,c,41,grade,550),0))

@lru_cache(None)
def links(width,grade,t,c,upper,torque,hinge):
    # The project helper uses an unweighted two-layer centroid. Use the independently
    # checked area-weighted centroid for each layer pair, including staggered bars.
    from unittest.mock import patch
    assert t.shift==c.shift
    edge=41+t.shift
    with patch.object(rc,'effective_depth',lambda D,f,e: depth(f)):
        results=[rc._beam_hoop_limits(1.05*upper,torque,width=width,depth=1050,
            edge=edge,tension=f,fck=grade,fy=550,hinge=hinge,
            smallest_bar=min(t.diameter,c.diameter),tie_centre=31+max(t.shift,0)) for f in (t,c)]
    tau=max(x[0]for x in results)
    need=max(x[2]for x in results)
    outer=max(x[3]for x in results)
    limit=min(x[4]for x in results)
    candidates=[]
    for db in (10.,12.,16.):
        if min(41,edge)-db<25:continue
        for pitch in (75.,100.,125.,150.,200.,250.,300.):
            if pitch>limit:continue
            for legs in (4,6,8):
                if (width-62)/(legs-1)>300:continue
                a=rc.bar_area(db)/pitch
                ratio=max(need/(a*legs),outer/(2*a))
                if ratio<=1:candidates.append((legs*a,db,legs,pitch,ratio))
    if candidates:
        rate,db,legs,pitch,use=min(candidates,key=lambda x:(x[0],x[2],-x[3]))
    else:
        db=legs=pitch='';use=math.inf
    return tau,dict(trial_tie_mm=db,trial_legs=legs,trial_pitch_mm=pitch,link_steel_use=use)

def calculate(rows,demands,width,grade,adjust=False):
    assert rc.table_20(grade)==4. and width>=800
    by_span=defaultdict(dict)
    for r in rows:
        by_span[r['beam']][r['zone']]=r
    assert len(by_span)==750 and len(rows)==1786
    for beam,pieces in by_span.items():
        dem=demands[beam]
        sides={}
        for k,r in pieces.items():
            h,s=face(r,'top'),face(r,'bottom')
            n=0
            if adjust:
                def improve(f):
                    minimum=rc.beam_minimum_ratio(grade,550)*width*depth(f)
                    add=max(0,math.ceil(minimum/rc.bar_area(f.diameter))-f.count)
                    assert not add or f.layers==1
                    return Face(f.count+add,f.diameter,f.outer+add,f.shift,f.extra)
                h1,s1=improve(h),improve(s)
                n=h1.count+s1.count-h.count-s.count
                h,s=h1,s1
            sides[k]=(h,s,capacity(h,s,width,grade),capacity(s,h,width,grade),n)
        a,e=sides['START'],sides['END']
        sway=1.4*max(a[2]+e[3],a[3]+e[2])/dem['L']
        quarter=.25*max(a[0].area,e[0].area)
        mechanism=0
        if 'apex' in dem:
            resistance=sides['MIDDLE'][3]+(a[2]*dem['right']+e[2]*dem['left'])/dem['clear']
            mechanism=dem['need']/resistance
        for k,r in pieces.items():
            t,c,mh,ms,n=sides[k]
            d=min(depth(t),depth(c))
            v=sway+float(r['gravity_kN'])
            local=max(v,float(r['analysis_kN']),float(r['pull_kN']))
            upper=max(local,float(r['max_pull_kN']))
            torsion=1600*float(r['T_kNm'])/width
            tau=(1.05*local+torsion)*1000/(width*d)
            both=(1.05*upper+torsion)*1000/(width*d)
            bending=max(float(r['hog_demand_kNm'])/mh,float(r['sag_demand_kNm'])/ms)
            limits=any(max(quarter,rc.beam_minimum_ratio(grade,550)*width*depth(f))>f.area
                       or .025*width*depth(f)<f.area for f in (t,c))
            if k!='MIDDLE' and c.area<t.area*.5:limits=True
            if (width,grade,adjust)==(800,45,False):
                for value,name in [(v,'capacity_kN'),(tau,'tau_MPa'),(both,'max_pull_tau_MPa'),
                                   (mh,'hog_resistance_kNm'),(ms,'sag_resistance_kNm'),(bending,'flexure')]:
                    close(value,float(r[name]))
            control,detail=links(width,grade,t,c,upper,float(r['T_kNm']),k!='MIDDLE' or float(r['max_pull_kN'])>0)
            close(control,both)
            yield dict(beam=beam,zone=k,floor=r['storey'],width_mm=width,depth_mm=1050,grade=grade,
                       d_mm=d,minimum_bars_added=n,capacity_shear_kN=v,sway_kN=sway,
                       stress_MPa=tau,upper_stress_MPa=both,flexure=bending,
                       cage_ratio_flag=limits,mechanism=mechanism,
                       top_outer=t.outer,top_inner=t.count-t.outer,top_dia_mm=t.diameter,bottom_outer=c.outer,
                       bottom_inner=c.count-c.outer,bottom_dia_mm=c.diameter,**detail)

def main():
    folder=HERE/'Common/AnnexB'
    rows=read(folder,'Beams')
    demands={r['beam']:r for r in json.loads((folder/'Demand.json').read_bytes())}
    summary=[];key=[]
    for width,grade,adjust in [(800,45,False),(800,50,False),(900,45,False)]+[(w,45,True) for w in (850,875,900,925,950)]:
        actions=list(calculate(rows,demands,width,grade,adjust))
        support=max(actions,key=lambda x:x['stress_MPa'])
        upper=max(actions,key=lambda x:x['upper_stress_MPa'])
        high=max(actions,key=lambda x:x['mechanism'])
        summary.append(dict(width_mm=width,depth_mm=1050,grade_MPa=grade,add_minimum_bars=adjust,
            bars_added_per_zone_sum=sum(u['minimum_bars_added'] for u in actions),zones=len(actions),
            local_MPa=support['stress_MPa'],local_flags=sum(u['stress_MPa']>4 for u in actions),
            critical_beam=support['beam'],critical_zone=support['zone'],critical_floor=support['floor'],
            upper_MPa=upper['upper_stress_MPa'],upper_flags=sum(u['upper_stress_MPa']>4 for u in actions),
            flexure_peak=max(u['flexure']for u in actions),flexure_flags=sum(u['flexure']>1 for u in actions),
            bar_limit_flags=sum(u['cage_ratio_flag']for u in actions),
            peak_mechanism=high['mechanism'],mechanisms_over=len({u['beam']for u in actions if u['mechanism']>1}),
            link_steel_flags=sum(u['link_steel_use']>1 for u in actions),
            basis='FIXED_ACTIONS_ONLY'))
        if width==900 and adjust:write(folder/'Fixed900.csv',actions)
        key.extend(dict(**u,add_minimum_bars=adjust) for u in actions if u['upper_stress_MPa']>4 or u is support or u is upper)
    write(folder/'BeamSensitivity.csv',summary)
    write(folder/'BeamSensitivityCritical.csv',key)
    for row in summary:
        print(*(row[k]for k in ('width_mm','grade_MPa','add_minimum_bars','local_MPa','local_flags','upper_flags','flexure_flags','bar_limit_flags','mechanisms_over')))

if __name__=='__main__':main()
