"""Uncapped 0.30 Fe550 column sensitivity with Fe500 beam face balancing, U800 only."""
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from collections import defaultdict
from math import ceil
from unittest.mock import patch
import numpy as np
import json
import frame as fr
from frame import rd,rc
import routing

@dataclass(frozen=True)
class Face(rc.Face):
    outer:int
    def positions(self,edge):
        y=edge+self.diameter/2
        a=rc.bar_area(self.diameter)
        rows=[(y,a*self.outer)]
        if self.count>self.outer:rows.append((y+self.diameter+max(self.diameter,25.),a*(self.count-self.outer)))
        return rows

@lru_cache(None)
def depth(D,face,edge):
    layers=face.positions(edge)
    return D-sum(y*a for y,a in layers)/sum(a for _,a in layers)

def menu():
    for d in (20.,25.,32.):
        fit=int((800-82+max(25,d))//(d+max(25,d)))
        for n in range(3,2*fit+1):
            for k in ({n} if n<=fit else {min(fit,n-2),ceil(n/2)}):
                f=Face(n,d,1 if k==n else 2,k)
                if f.area<=.025*800*depth(1000,f,41):yield f

@lru_cache(None)
def strength(h,s):
    return float(rc.moment_capacity(rc.beam_curve(800,1000,h,s,41,45,500),0.))

def generate(p,a,m,span,row,loc,edge=41):
    v,_=rd.zone_actions(p,a,m,span,row['zone'])
    assert np.abs(v[:,0]).max()<=1e-8,'Expected zero beam axial force in rigid-diaphragm model'
    twist=rc.torsion_moment(v[:,2],800,1000)
    A=max(1.05*v[:,1]+twist); B=max(-1.05*v[:,1]+twist)
    dmin=(1.05*max(row['V_analysis_kN'],row.get('V_brace_pull_kN',0))+2*row['T_kNm'])/3.2
    # Candidate band is a search heuristic only. Every adopted face is rechecked under the original actions.
    h=[f for f in menu() if depth(1000,f,edge)>=dmin and f.area>=max(2500,A*1.9)]
    s=[f for f in menu() if depth(1000,f,edge)>=dmin and f.area>=max(2500,B*1.9)]
    hits=[]
    for top,bottom in product(h,s):
        if bottom.area<top.area/2:continue
        mr1=strength(top,bottom)
        if mr1<A:continue
        mr2=strength(bottom,top)
        if mr2<B:continue
        dav=min(depth(1000,f,41)for f in (top,bottom))
        cap=(3.2*dav-2*row['T_kNm'])/1.05-loc
        hits.append((top,bottom,mr1,mr2,cap,max(A/mr1,B/mr2)))
    return hits

def resolve(p,a,m,span,rows):
    assert set(rows)=={'START','MIDDLE','END'}
    clear=span['end_m']-span['start_m']-sum(span['half_width_m'])
    length=span['end_m']-span['start_m']
    floors=[(g,(g[-1,1,4]-g[0,0,4])/length)for g in a.gravity_shear([m[i] for i in span['segments']])]
    simple={}
    for z in rows:
        ix=[i for i,s in enumerate(span['zones'])if s==z]
        simple[z]=max(float(np.abs(g[ix,:,2]-turn).max()) for g,turn in floors)
    left,right=[generate(p,a,m,span,rows[z],simple[z])for z in ('START','END')]
    mid=rows['MIDDLE']
    h,s=rc.Face(*mid['top']),rc.Face(*mid['bottom'])
    cap=(3.2*min(depth(1000,f,41) for f in (h,s))-2*mid['T_kNm'])/1.05-simple['MIDDLE']
    key=None;choice=None
    for x,y in product(left,right):
        sway=rc.OVERSTRENGTH*max(x[2]+y[3],x[3]+y[2])/clear
        available=min(cap,x[4],y[4])
        if sway>available:continue
        if min(h.area,s.area,x[1].area,y[1].area)<.25*max(x[0].area,y[0].area):continue
        if 'apex_m' in span:
            l=span['apex_m']-span['start_m']-span['half_width_m'][0]
            r=clear-l
            need=a.pulls[span['apex_node']]*l*r/clear+mid['brace_pull_gravity_kNm']
            if need>(x[2]*r+y[2]*l)/clear+strength(s,h):continue
        cost=(max(sway/available,x[5],y[5]),sum(f.outer for f in (*x[:2],*y[:2])))
        if key is None or cost<key:
            key=cost;choice={'START':x[:2],'END':y[:2],'MIDDLE':(h,s)}
    if choice is None:return None
    order=list(dict.fromkeys(span['zones']))
    step=0
    def prescribed(axial,hogging,torque,**kw):
        nonlocal step
        zone=order[step%len(order)]
        step+=1
        top,bottom=choice[zone]
        t=rc.torsion_moment(torque,800,1000)
        use=max(float(np.max((hogging+t)/strength(top,bottom))),float(np.max((-hogging+t)/strength(bottom,top))))
        assert use<=1+1e-8
        for f,least in zip((top,bottom),kw['minimum_areas']):
            d=depth(1000,f,41)
            assert max(kw['floor_area'],least,rc.beam_minimum_ratio(45,500)*800*d)<=f.area<=.025*800*d
        assert not kw['column_face']or bottom.area>=.5*top.area
        return top,bottom,use,''
    with patch.object(rd,'beam_zones',lambda *_:[span]),patch.object(rc,'effective_depth',depth),patch.object(rc,'select_beam_faces',prescribed),patch.object(rc,'beam_faces',lambda *_:(s,)):
        fresh=rd.design_beams(p,a,m)
    for r in fresh:
        if r['reason'] or r['use']>1:return None
        for k in ('T_kNm','V_brace_pull_kN','V_analysis_kN'):assert r.get(k)==rows[r['zone']].get(k)
        for face,f in zip(('top','bottom'),choice[r['zone']]):
            r[face+'_outer']=getattr(f,'outer',f.count//f.layers)
            r[face+'_effective_mm']=depth(1000,f,41)
    return fresh

def check(p,a,m,orig,out):
    assert rd.BUCKLED_SHARE==.30 and rd.MESH_SHEAR==rd.MESH_MOMENT==1.05
    raw=out/'Raw'
    raw.mkdir()
    # Recreate Bars300 independently before using its column and shear demands.
    b=fr.refine(p,a,m,rd.design_beams(p,a,m))
    original=json.loads((orig/'Raw/Bars300.json').read_bytes())[0]
    assert rd._clean(b)==original,'Fresh member screen mismatch'
    spans={s['beam']:s for s in rd.beam_zones(p,a.pulls)}
    groups=defaultdict(dict)
    for r in b:groups[r['beam']][r['zone']]=r
    opts=[];changed=[]
    for beam,rows in groups.items():
        if not any(r['reason']for r in rows.values()):
            opts.extend(rows.values());continue
        fresh=resolve(p,a,m,spans[beam],rows)
        if fresh is None:
            print('NO CHOICE',beam,flush=True)
            opts.extend(rows.values());continue
        for r in fresh:
            old=rows[r['zone']]
            changed.append(dict(beam=beam,zone=r['zone'],level=round(r['z_m']/3.8),top=r['top'][0],top_db=r['top'][1],top_outer=r['top_outer'],
                bottom=r['bottom'][0],bottom_db=r['bottom'][1],bottom_outer=r['bottom_outer'],old_tau=old['hoops']['stress_MPa'],new_tau=r['hoops']['stress_MPa'],
                old_Vcapacity=old['V_capacity_kN'],new_Vcapacity=r['V_capacity_kN'],Vanalysis=r['V_analysis_kN'],Vpull=r.get('V_brace_pull_kN',0),T=r['T_kNm'],
                d_top=r['top_effective_mm'],d_bottom=r['bottom_effective_mm'],use=r['use'],links=r['hoops']['legs'],dia=r['hoops']['hoop_mm'],pitch=r['hoops']['spacing_mm'],status='HOLD'))
        opts.extend(fresh)
    fr.save(out/'BalancedEnds.csv',changed)
    with patch.object(rc,'column_curve',routing.curve):
        c,j=rd.design_columns(p,a,m,opts,column_fy=550.)
    fr.store(raw,'Balanced',opts,c,j)
    summary=routing.audit(p,opts,c,'Balanced',out)
    crit=max(c,key=lambda r:r['use'])
    summary.update(changed=len(changed),Bflags=sum(bool(r['reason'])or r['use']>1 for r in opts),Cflags=sum(bool(r['reason'])or r['use']>1 for r in c),
        Jflags=sum(r['strong_column']=='FAIL'or r['joint_shear']=='FAIL' for r in j),maxC=crit['use'],critical_column=crit['column'],critical_case=crit['case'],
        peak_tau=max(r['hoops']['stress_MPa']for r in opts),maxB=max(r['use']for r in opts),min_ratio=min(r['ratio']for r in j if not r['roof']))
    summary['trial']='Balanced Fe500 beams and Fe550 columns'
    fr.save(out/'Result.csv',[summary])
    print(summary,flush=True)
