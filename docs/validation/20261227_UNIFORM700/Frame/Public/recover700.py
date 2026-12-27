"""Uniform section search using arrays already built by frame.py. No solver calls."""
from pathlib import Path
from collections import defaultdict
import gc, json, math
import frame
import numpy as np
from frame import rd,rc
from report import rho

def failed(row):
    return bool(row['reason']) or row['use'] is None or row['use']>1 or (row['full_rule_use'] or 0)>1

def adjusted(payload,w,d,s):
    p=dict(payload,frames=[dict(r) for r in payload['frames']])
    for r in p['frames']:
        if r['category']=='BEAM':r.update(physical_width_m=w/1000,physical_depth_m=d/1000)
        if r['category']=='COLUMN':r.update(physical_width_m=s/1000,physical_depth_m=s/1000)
    return p

def check_columns(payload,actions,place,columns,folder):
    # A symmetric steel cage at full tension has zero moment. The resultant
    # decrement acts within ±D/2. Ignore biaxial interaction in this bound only.
    distributions={};rows=[]
    edge=rd.COVER['COLUMN']+rd.HOOP_ALLOWANCE
    for r in columns:
        idx=r['segment']
        y,cases=actions.bending_sets(place[idx],[0,4,5])
        assert np.isfinite(y).all()
        nt=y[:,0].clip(min=0)
        m=np.abs(y[:,1:]).max(axis=1)
        bound=np.where(y[:,0]>0,nt+2000*m/1200.,0)
        k=int(np.argmax(bound))
        if failed(r) or bound[k]>.04*1200**2*.87*500/1000:
            distributions[idx]=(r,y,cases)
            rows.append(dict(column=r['column'],level=r['storey'],case=actions.names[cases[k]],tension_kN=nt[k],My_kNm=y[k,1],Mz_kNm=y[k,2],
                 lower_kN=bound[k],max_500_kN=25056.,max_550_kN=27561.6,min_pct_500=4*bound[k]/25056.,min_pct_550=4*bound[k]/27561.6))
    frame.save(folder/'Tension.csv',rows)
    grid=[];first={}
    for fy in [500,550]:
        for size in range(1200,1501,25):
            crit=0.;bad=0;require=0.;governing='';bars=''
            for idx,(r,y,cases) in distributions.items():
                N=-y[:,0]
                demand=np.where(N<0,-N+2000*np.abs(y[:,1:]).max(axis=1)/size,0)
                require=max(require,float(demand.max()))
                height=payload['frames'][idx]['length']*1.e3
                def check(c):
                    return float(rc.column_use(c,N,y[:,1],y[:,2],size=size,edge=edge,fck=r['fck_MPa'],fy=fy,height_mm=height).max())
                use,cage=min(((check(c),c) for c in rc.column_cages(size,edge)),key=lambda pair:pair[0])
                bad+=int(use>1)
                if use>crit:
                    crit=use;governing=r['column'];bars=f'{cage.count}T{cage.diameter:g}'
            gross=.04*size**2*.87*fy/1000
            grid.append(dict(fy_MPa=fy,side_mm=size,rechecked=len(distributions),failed=bad,min_tension_bound_kN=require,
                 cap_4pct_kN=gross,max_of_best_uses=crit,critical_column=governing,cage=bars))
            if bad==0 and gross>=require:
                first[fy]=size
                break
    frame.save(folder/'ColumnSearch.csv',grid)
    return first

def depth_limits(b,side):
    # Pull shear including gravity is uniform across a span in this check.
    # Ignore analysis and capacity V in the optimistic bound, retain torque.
    candidates=[r for r in b if r.get('V_brace_pull_kN',0)>0]
    edge=rd.COVER['BEAM']+rd.HOOP_ALLOWANCE+min(f.diameter for f in rc.beam_faces(700,rd.COVER['BEAM']+rd.HOOP_ALLOWANCE))/2
    def coefficients(r):
        return 1.e3*rd.MESH_SHEAR*r['V_brace_pull_kN'],1.6e6*r['T_kNm']
    def minimum_width(r):
        V,T=coefficients(r)
        x=4*(1000-edge)
        return (V+math.sqrt(V**2+4*x*T))/(2*x)
    def minimum_depth(r):
        V,T=coefficients(r)
        return edge+(V+T/700)/(4*700)
    if not candidates:return dict(side_mm=side,min_width_mm=700,min_depth_mm=1000,beam_W='',beam_D='',optimistic_bar_axis_mm=edge)
    W=max(candidates,key=minimum_width);D=max(candidates,key=minimum_depth)
    return dict(side_mm=side,min_width_mm=minimum_width(W),min_depth_mm=minimum_depth(D),beam_W=W['beam'],beam_D=D['beam'],optimistic_bar_axis_mm=edge)

def status(trial,w,d,s,b,c,j,fy,clear):
    assert len(c)==450 and len(j)==900 and len({r['beam'] for r in b})==750
    assert len({i for r in b for i in r['segments']})==sum(len(r['segments']) for r in b)==3300
    assert all(r['width_mm']==w and abs(r['depth_mm']-d)<1e-6 for r in b) and all(abs(r['size_mm']-s)<1e-6 for r in c)
    edge=rd.COVER['BEAM']+rd.HOOP_ALLOWANCE
    def pct(r,key):
        face=rc.Face(*r[key]);return face.area*100/(w*rc.effective_depth(d,face,edge))
    worst=max(b,key=lambda r:r['hoops']['stress_MPa'])
    peak=max(c,key=lambda r:r['use'] if r['use'] is not None else math.inf)
    gross=max(map(rho,b))
    face=max(pct(r,k)for r in b for k in ('top','bottom'))
    cf=sum(failed(r) or not .01<=r['steel_ratio']<=.04 for r in c)
    bf=sum(failed(r) or rho(r)>4 or max(pct(r,k)for k in ('top','bottom'))>2.5 for r in b)
    jf=sum(r['strong_column']=='FAIL' or r['joint_shear']=='FAIL' for r in j)
    return dict(trial=trial,beam_width_mm=w,beam_depth_mm=d,column_mm=s,column_fy_MPa=fy,clear_mm=clear,zones=len(b),
       B_fail=bf,C_fail=cf,J_fail=jf,frame_only_clear=(not(bf or cf or jf) and d*4<=clear+1.e-6),
       stress_MPa=worst['hoops']['stress_MPa'],beam=worst['beam'],zone=worst['zone'],beam_gross_pct=gross,beam_face_pct=face,
       max_B=max((r['use'] if r['use'] is not None else math.inf)for r in b),max_pull=max(r.get('brace_pull_use',0)for r in b),
       column=peak['column'],column_case=peak['case'],max_C=peak['use'],max_C_pct=100*max(r['steel_ratio'] for r in c),
       min_nonroof_SCWB=min(r['ratio']for r in j if not r['roof']),extra_b_mm=w-700,extra_d_mm=d-1000,extra_c_mm=s-1200,
       gross_beam_I_ratio=w/700*(d/1000)**3,gross_column_I_ratio=(s/1200)**4)

def solve(parts,dest):
    assert list(parts)==[f'M{i}'for i in range(7)]
    assert rd.MESH_MOMENT==rd.MESH_SHEAR==1.05 and rd.BRACE_NEIGHBOUR==2.75 and rd.FY==500
    folder=dest/'Uniform';folder.mkdir()
    raw=folder/'Raw';raw.mkdir()
    gc.collect()
    a,m=frame.classify(parts,False)
    frame.share(a,.30)
    assert len(a.names)==287 and {v for part in a.parts for v in part.actions.adjacent.values()}=={2.75}
    p=parts['M0'].payload
    b0,c0,j0=json.loads((dest/'Raw/Bars300.json').read_bytes())
    first=check_columns(p,a,m,c0,folder)
    trials=[];bounds=[];selected=[]
    def trial(w,d,s,fy=500):
        key=f'W{w}_D{d}_C{s}_F{fy}'
        q=adjusted(p,w,d,s)
        clear=1000*min(z['end_m']-z['start_m']-sum(h or 0 for h in z['half_width_m']) for z in rd.beam_zones(q))
        assert d*4<=clear+1.e-6
        if (w,d,s)==(700,1000,1200):b=b0
        else:
            b=rd.design_beams(q,a,m)
            b=frame.refine(q,a,m,b)
        if (w,d,s,fy)==(700,1000,1200,500):c,j=c0,j0
        else:c,j=rd.design_columns(q,a,m,b,column_fy=float(fy))
        result=status(key,w,d,s,b,c,j,fy,clear)
        trials.append(result)
        frame.save(folder/'Uniform.csv',trials)
        if w==700 and d==1000 and fy==500:
            bounds.append(depth_limits(b,s))
            frame.save(folder/'BeamBounds.csv',bounds)
        if result['frame_only_clear']:
            frame.store(raw,key,b,c,j)
        print('UNIFORM',key,result['B_fail'],result['C_fail'],result['J_fail'],result['stress_MPa'],flush=True)
        return result
    base=trial(700,1000,1200)
    if base['C_fail']:trial(700,1000,1200,550)
    if base['frame_only_clear'] or 500 not in first:return
    # Search in 25 mm steps, without assuming that bar availability is monotone.
    for s in range(first[500],1501,25):
        test=base if s==1200 else trial(700,1000,s)
        if test['frame_only_clear']:break
        if test['C_fail']:continue
        if not test['B_fail'] and test['J_fail']:continue
        limits=bounds[-1]
        for axis,upper in [('width',1000),('depth',int(math.floor((test['clear_mm']+1e-6)/100)) *25)]:
            lower=max(725 if axis=='width' else 1025,25*math.ceil(limits['min_'+axis+'_mm']/25))
            for v in range(lower,upper+1,25):
                w,d=(v,1000) if axis=='width' else (700,v)
                outcome=trial(w,d,s)
                if outcome['frame_only_clear']:
                    selected.append(outcome)
                    frame.save(folder/'FirstClear.csv',selected)
                    break
        if selected:break
