"""Separate baseline and supplementary frame checks in the corrected studies.

Reuse the common physical bars, signed actions and same frozen zoning as
frame_by_layout.py. No solver runs, no changes to the model or sizing.
V and T are independent maxima by family. M and T for flexure are paired
using the project's signs and face interpolation. MRSM is an envelope bound.
Both unadjusted and 1.05 mesh-adjusted results are retained. Capacity and
brace pull are design checks independent of these combinations.
"""
from collections import defaultdict
import csv
import json
from types import SimpleNamespace
from directions import (HERE, actions, close, column_directions, family, inputs,
                        need, np, rc, rd, schedules, table)
FAMILIES=('GRAVITY','ESM','MRSM','FRAME25')

def links(r,v,t,hinge):
    width=float(r['width_mm'])
    shift=float(r['inward_mm'])
    small=min(float(r[k+'_diameter_mm']) for k in ('top','bottom'))
    demand=[]
    for face in ('top','bottom'):
        # _beam_hoop_limits only needs centroid, area and diameter. Use the
        # actual section centroid even for unequal inner/outer layer counts.
        depth=float(r[face+'_d_mm'])
        a=float(r[face+'_area_mm2'])
        f=SimpleNamespace(positions=lambda edge:[(1000-depth,a)],layers=1,area=a,
                          diameter=float(r[face+'_diameter_mm']))
        demand.append(rc._beam_hoop_limits(v,t,width=width,depth=1000,edge=41+shift,tension=f,
                    fck=45,fy=550,hinge=hinge,smallest_bar=small,tie_centre=31+max(0,shift)))
    pitch=float(r['pitch_mm'])
    rate=rc.bar_area(float(r['tie_mm']))/pitch
    return max(max(d[2]/(rate*int(r['links'])),d[3]/(2*rate),pitch/d[4]) for d in demand)

def main():
    prior=table(HERE/'FrameByZone.csv')
    cases=table(HERE/'ColumnDirections.csv')
    totals=[]
    flags=[]
    for w in [750,800]:
        root=HERE.parent/f'Level{w}'
        frame=root/'Frame'
        src={r['layout']:r for r in inputs(root,w)}
        columns,curves,_=schedules(frame,w)
        bars={(r['beam'],r['zone']):r for r in table(frame/'Beams.csv')}
        apices={q['apex']for q in json.loads((frame/'Demand.json').read_bytes())if 'apex'in q}
        for l in ['M0','M1','M3','M5']:
            def select(seq):return [r for r in seq if int(r['width_mm'])==w and r['layout']==l]
            checked={(r['beam'],r['zone']):r for r in select(prior)}
            need(len(checked)==len(bars)==1786,'Coverage')
            p,a,place,near=actions(root,w,src[l])
            a.signed.extend([True]*16)
            a.adjacent={}
            ordinary=list(column_directions(w,l,columns,curves,p,a,place,set()))
            amplified=select(cases)
            methods=np.array([family(n)[0] for n in a.names])
            V,T=[(np.abs(a.frame_g[...,i])+np.abs(a.frame_e[...,i])).max(axis=2)for i in (2,3)]
            bucket=defaultdict(list)
            for s in rd.beam_zones(p,apices):
                for z in dict.fromkeys(s['zones']):
                    key=s['beam'],z
                    r=bars[key]
                    prev=checked[key]
                    idx=[place[i] for i,k in zip(s['segments'],s['zones']) if k==z]
                    v,t=V[:,idx].max(axis=1),T[:,idx].max(axis=1)
                    close(v.max(),prev['V_kN'],'Same V')
                    close(t.max(),prev['T_kNm'],'Same T')
                    demand,where=rd.zone_actions(p,a,place,s,z)
                    m=demand[:,1]
                    tw=rc.torsion_moment(demand[:,2],w,1000)
                    H,S=float(r['hog_resistance_kNm']),float(r['sag_resistance_kNm'])
                    base=np.maximum((m+tw)/H,(tw-m)/S)
                    adj=np.maximum((1.05*m+tw)/H,(tw-1.05*m)/S)
                    c=float(prev['capacity_kN'])
                    pull=float(prev['pull_kN'])
                    d=float(prev['d_mm'])
                    hinge=z!='MIDDLE' or 'apex_node'in s
                    for f in FAMILIES:
                        mask=methods==f
                        x,y=v[mask].max(),t[mask].max()
                        def tau(q):return (q+1600*y/w)*1e3/(w*d)
                        cap=max(x,c)
                        full=max(cap,pull)
                        plain=base[mask[where]].max()
                        flex=adj[mask[where]].max()
                        raised=float(prev[f+'_flexure'])
                        need(flex<=raised+1.e-8,'Flexure bound')
                        close(tau(full*1.05),prev[f+'_MPa'],'Same capacity')
                        row=dict(width_mm=w,layout=l,family=f,storey=int(r['storey']),beam=key[0],zone=z,
                                 v_kN=x,t_kNm=y,raw_flexure=plain,direct_flexure=flex,
                                 raw_MPa=tau(x),direct_MPa=tau(x*1.05),direct_links=links(r,x*1.05,y,hinge),
                                 capacity_MPa=tau(cap),capacity105_MPa=tau(cap*1.05),
                                 capacity_links=links(r,cap*1.05,y,hinge),pull105_MPa=tau(full*1.05),
                                 pull_links=links(r,full*1.05,y,hinge),annex_b_flexure=raised,
                                 driver='ANALYSIS' if x==full else 'CAPACITY' if c==full else 'PULL')
                        bucket[f].append(row)
                        if max(row['pull105_MPa']/4,row['pull_links'],raised)>1:flags.append(row)
            for f,rs in bucket.items():
                out=dict(width_mm=w,layout=l,family=f,groups=int((methods==f).sum()),beam_zones=len(rs))
                for k in ('raw_flexure','direct_flexure','raw_MPa','direct_MPa','direct_links',
                          'capacity_MPa','capacity105_MPa','capacity_links','pull105_MPa','pull_links','annex_b_flexure'):
                    out[k]=max(x[k] for x in rs)
                    out[k+'_over']=sum(x[k]>(4 if k.endswith('_MPa')else 1.) for x in rs)
                for label,seq in [('direct_column',ordinary),('annex_b_column',amplified)]:
                    check=[x for x in seq if x['family']==f]
                    need(len({x['column'] for x in check})==450,'Columns')
                    out[label]=max(float(x['bending_use']) for x in check)
                    out[label+'_over']=len({x['column'] for x in check if float(x['bending_use'])>1})
                totals.append(out)
                print(w,l,f,*(f'{out[k]:.5g}' for k in ['direct_MPa','capacity_MPa_over','capacity105_MPa_over',
                        'pull105_MPa_over','direct_flexure','direct_links_over','direct_column','annex_b_column_over']),
                        flush=True)
            del p,a
    for stem,rows in [('DirectFrame',totals),('DirectFrameFlags',flags)]:
        with (HERE/(stem+'.csv')).open('w',encoding='utf-8',newline='')as f:
            wr=csv.DictWriter(f,fieldnames=list(rows[0]))
            wr.writeheader()
            wr.writerows(rows)

def joint_audit():
    """Review the seven-layout fixed joint and column schedules separately.
    Retain gravity-plus-ULS combinations for the primary checks in main().
    """
    from directions import sha
    result=[]
    for w in (750,800):
        study=HERE.parent/f'Level{w}'
        source=inputs(study,w)[0]
        model=study/f'U{w}/M0/OpenSees_Complete_Model_Data_V118.json'
        need(sha(model)==source['model_sha256'],'Model identity')
        p=json.loads(model.read_bytes())
        b,c,j=json.loads((study/'Frame/Recheck.json').read_bytes())
        nodes=rd._joints(p,b)
        col_stress=[]
        for col in c:
            f=p['frames'][col['segment']]
            cap=1.4*max(rd._beam_sum(v) for n in f['nodes'] for v in nodes[n].values())/f['length']
            close(cap,col['V_capacity_kN'],'Column shear arithmetic')
            old=col['hoops']['stress_MPa']
            d=1300-56-col['largest_bar_mm']/2
            close(old,max(cap,col['V_analysis_kN'])*1000/1300/d,'Column shear')
            col_stress.append(old+1.6*col['T_kNm']*1e6/1300**2/d)
        delta=[]
        raised=[]
        no_credit=[]
        for row in j:
            sides=nodes[row['node']]['XY'.index(row['direction'])]
            demand=[]
            for sign,s in sides.items():
                other=sides.get(-sign)
                area=s['top'][0]*rc.bar_area(s['top'][1])
                M=s['Mr_hogging_kNm']
                if other:
                    area+=other['bottom'][0]*rc.bar_area(other['bottom'][1])
                    M+=other['Mr_sagging_kNm']
                tension=1.25*550*area/1000
                demand.append((tension,tension-1.4*M/3.8))
            V=max(x[1]for x in demand)
            T=max(x[0]for x in demand)
            close(row['joint_shear_kN'],T-1.4*rd._beam_sum(sides)/3.8,'Joint arithmetic')
            delta.append(V-row['joint_shear_kN'])
            capacity=row['joint_strength_kN']+row['joint_steel_provided_mm2']*550/1e3
            raised.append(V/capacity)
            no_credit.append(T/capacity)
        result.append(dict(width_mm=w,columns=len(c),column_tau=max(col['hoops']['stress_MPa']for col in c),
                    column_tau_VT_screen=max(col_stress),joint_axes=len(j),joint_DCR_paired=max(raised),
                    paired_over=sum(x>1 for x in raised),understated=sum(x>1e-7 for x in delta),
                    largest_difference_kN=max(delta),joint_DCR_no_Vcol=max(no_credit),
                    no_Vcol_over=sum(x>1 for x in no_credit)))
    with (HERE/'DirectFrameJointAudit.csv').open('w',newline='',encoding='utf-8')as f:
        writer=csv.DictWriter(f,fieldnames=list(result[0]))
        writer.writeheader()
        writer.writerows(result)

if __name__=='__main__':
    main()
    joint_audit()
