"""Read-only frame check. From the solver repository, run python -B <folder>/check.py <study> [M0 ...].
Requires install.py in this directory. Generate the 49 combinations and quarter files separately.
No analysis, no worker control and no modification of model files.
"""
from install import out,need,sha,read,rows,write,data,config,install,rd,rc,Path,sys,math,Counter,defaultdict
import itertools
from types import SimpleNamespace
import numpy as np
from components.model.damper_hosts import trial_hosts
from unittest.mock import patch

def load(study,m):
    case=study/'Cases'/m
    p=read(data(case))
    cfg=read(config(case))
    digest=sha(data(case))
    need(p['config_sha256']==sha(config(case)) and cfg['outrigger_layout']['variant']==m,'Configuration mismatch')
    folders=rd.design_folders(case,digest)
    need(len(folders)==49,'Missing combinations')
    a=rd.Actions(folders)
    loc=rd.member_places(p,a)
    hosts=set(trial_hosts(case,digest,p['config_sha256'],cfg))
    need(set(loc)=={i for i,f in enumerate(p['frames']) if str(f['object']) not in hosts},'Frame force order')
    need(len(a.names)==25 and len(hosts)==[0,0,20,0,20,0,40][int(m[1])],'Static sets and hosts')
    inp=study/'Frame/Common/Inputs'
    f=inp/(m+'_quarter.npz')
    receipt,=[r for r in rows(inp/'Sources.csv') if r['layout']==m]
    need(receipt['quarter_sha256']==sha(f) and receipt['model_sha256']==digest and receipt['config_sha256']==p['config_sha256'],'Quarter mismatch')
    with np.load(f,allow_pickle=False) as d:
        need(d['model_sha256'].item()==digest and len(d['case_names'])==16 and all(s.startswith('FRAME25_')for s in d['case_names']),'Quarter metadata')
        a.frame_g=np.concatenate((a.frame_g,d['frame_g']))
        a.frame_e=np.concatenate((a.frame_e,d['frame_e']))
        a.names+=d['case_names'].tolist()
        a.signed+=[True]*16
    need(len(set(a.names))==41 and np.isfinite(a.frame_g).all() and np.isfinite(a.frame_e).all(),'Actions')
    with patch.object(rd,'BUCKLED_SHARE',.30):
        a.pulls=rd.brace_pulls(p,loc)
    a.adjacent={} # The optional 2.75 comparison is outside this research check.
    return p,a,loc,receipt

def beam_limits(r,V,T):
    t,b=rc.Face(*r['top']),rc.Face(*r['bottom'])
    h=r['hoops']
    link=h['hoop_mm']
    n=h['legs']
    pitch=h['spacing_mm']
    rate=rc.bar_area(link)*n/pitch
    close=r['zone']!='MIDDLE' or 'apex_node' in r
    checks=[rc._beam_hoop_limits(V,T,width=r['width_mm'],depth=r['depth_mm'],edge=41+r['inward_mm'],tension=f,
            fck=45,fy=550,hinge=close,smallest_bar=min(t.diameter,b.diameter),tie_centre=31+max(0,r['inward_mm'])) for f in (t,b)]
    return dict(tau_MPa=max(x[0] for x in checks),links=max(x[2] for x in checks)/rate,
                outer=max(x[3] for x in checks)*n/(2*rate),pitch_use=pitch/min(x[4] for x in checks))
def beams(p,a,loc,detail):
    rows=detail['beams']
    where={(r['beam'],r['zone']):i for i,r in enumerate(rows)}
    apex={r['apex_node']:1 for r in rows if 'apex_node' in r}
    need(set(a.pulls)<=set(apex),'Apex coverage')
    pos=[]; points=[]; zone=[]
    output=[None]*len(rows)
    for s in rd.beam_zones(p,apex):
        key=str(s['beam'])
        ids=s['segments']
        L=s['end_m']-s['start_m']
        g,=a.gravity_shear([loc[i] for i in ids])
        gravity=np.abs(g[:,:,2]-(g[-1,1,4]-g[0,0,4])/L)
        start,end=[rows[where[key,k]] for k in ('START','END')]
        sway=1.4*max(start['Mr_hogging_kNm']+end['Mr_sagging_kNm'],start['Mr_sagging_kNm']+end['Mr_hogging_kNm'])/start['sway_length_m']
        pull=a.pulls.get(s.get('apex_node'),0.)
        shear=mech=0.
        if pull:
            left=s['apex_m']-s['start_m']-s['half_width_m'][0]
            right=s['end_m']-s['apex_m']-s['half_width_m'][1]
            clear=left+right
            mid=rows[where[key,'MIDDLE']]
            need(mid['apex_node']==s['apex_node'] and min(left,right)>0,'Apex position')
            available=(start['Mr_hogging_kNm']*right+end['Mr_hogging_kNm']*left)/clear+mid['Mr_sagging_kNm']
            mech=(pull*left*right/clear+gravity.max()*clear**2/(4*L))/available
            shear=pull*max(left,right)/clear+gravity.max()
        for k in dict.fromkeys(s['zones']):
            idx=where[key,k]
            r=rows[idx]
            chosen=[j for j,b in enumerate(s['zones']) if k==b]
            need([ids[j] for j in chosen]==r['segments'],'Zone segments')
            output[idx]=dict(beam=key,zone=k,width_mm=r['width_mm'],depth_mm=r['depth_mm'],z_m=r['z_m'],
                          capacity_kN=sway+gravity[chosen].max(),unbalance_kN=pull,pull_shear_kN=shear,
                          mechanism=mech if k=='MIDDLE' else 0.)
            for j in chosen:
                i=ids[j]
                seg=p['frames'][i]
                size=seg['end']-seg['start']
                for t in (min(1,(s['half_width_m'][0]or 0)/size) if j==0 else 0,
                          max(0,1-(s['half_width_m'][1]or 0)/size) if j+1==len(ids) else 1):
                    pos.append(loc[i]);points.append(t);zone.append(idx)
    need(len(pos)==6600 and set(zone)==set(range(len(rows))),'Beam face samples')
    zone=np.array(zone)
    fraction=np.array(points)[:,None]
    hog,sag,w,H=[np.array([r[k] for r in rows])[zone] for k in ('Mr_hogging_kNm','Mr_sagging_kNm','width_mm','depth_mm')]
    ratio=np.zeros((len(a.names),len(rows)))
    shear=np.zeros_like(ratio)
    torque=np.zeros_like(ratio)
    for i,(g,e,signed) in enumerate(zip(a.frame_g,a.frame_e,a.signed,strict=True)):
        g,e=g[pos],e[pos]
        av,bv=[v[:,0,:]*(1-fraction)+v[:,1,:]*fraction for v in (g,e)]
        need(max(abs(av[:,0]).max(),abs(bv[:,0]).max())<1e-8,'Axial-free beam assumption invalid')
        for sign in (-1,1):
            moment=(av[:,4]+sign*bv[:,4])*1.05
            torsion=abs(av[:,3]+sign*bv[:,3]) if signed else abs(av[:,3])+abs(bv[:,3])
            twist=torsion*(1+H/w)/1.7
            np.maximum.at(ratio[i],zone,np.maximum((twist+moment)/hog,(twist-moment)/sag))
        env=abs(g)+abs(e)
        np.maximum.at(shear[i],zone,env[:,:,2].max(axis=1))
        np.maximum.at(torque[i],zone,env[:,:,3].max(axis=1))
    for i,(r,u) in enumerate(zip(rows,output,strict=True)):
        V=1.05*max(shear[:,i].max(),u['pull_shear_kN'],u['capacity_kN'])
        T=torque[:,i].max()
        u.update(moment_use=ratio[:,i].max(),critical_flex=a.names[ratio[:,i].argmax()],V_direct_kN=shear[:,i].max(),V_kN=V,T_kNm=T,**beam_limits(r,V,T))
        u['strength_use']=max(u['moment_use'],u['mechanism'],u['tau_MPa']/4,u['links'],u['outer'])
    return output,ratio

def columns(p,a,loc,detail):
    cols=detail['columns']
    at=[loc[r['segment']] for r in cols]
    g,e=a.frame_g[:,at],a.frame_e[:,at]
    cage={}
    groups=defaultdict(list)
    for i,r in enumerate(cols):
        k=r['cage']
        height=round(1000*p['frames'][r['segment']]['length'])
        need(height==(3800 if r['storey'] in (13,25) else 4000),'Height')
        groups[k,height].append(i)
        if k not in cage:
            pts=r['section_bar_centres_mm']
            layers=[(650+y,rc.bar_area(d)) for x,y,d in pts]
            cage[k]=SimpleNamespace(area=r['steel_mm2'],curve=rc.interaction(1300,1300,layers,45.,550.))
    pm=np.zeros((len(a.names),len(cols)))
    Mr=np.full(len(cols),np.inf)
    low=np.full(len(cols),np.inf)
    high=np.full(len(cols),-np.inf)
    for signed in [True,False]:
        sets=[i for i,b in enumerate(a.signed) if b==signed]
        signs=np.array([(-1,)*3,(1,)*3] if signed else list(itertools.product((-1,1),repeat=3)))
        actions=g[sets][...,None,[0,4,5]]+e[sets][...,None,[0,4,5]]*signs
        actions[...,0]*=-1
        shaken=[i for i,j in enumerate(sets) if a.names[j]!='ULS_GRAVITY']
        low=np.minimum(low,actions[...,0].min(axis=(0,2,3)))
        high=np.maximum(high,actions[...,0].max(axis=(0,2,3)))
        for (k,h),indices in groups.items():
            c=cage[k]
            q=actions[:,indices]
            u=rc.column_use(c,q[...,0],q[...,1],q[...,2],size=1300,edge=56,fck=45,fy=550,height_mm=h,curve=c.curve)
            pm[np.ix_(sets,indices)]=u.max(axis=(2,3))
            Mr[indices]=np.minimum(Mr[indices],rc.moment_capacity(c.curve,q[shaken,...,0]).min(axis=(0,2,3)))
    need(np.isfinite(pm).all() and np.isfinite(Mr).all(),'Column capacity out of domain')
    net=rd._joints(p,detail['beams'])
    env=abs(g)+abs(e)
    direct=env[...,1:3].max(axis=(0,2,3))
    torque=env[...,3].max(axis=(0,2))
    result=[];joints=[]
    upper={p['frames'][r['segment']]['nodes'][0]:i for i,r in enumerate(cols)}
    for i,r in enumerate(cols):
        f=p['frames'][r['segment']]
        h=r['hoops']
        height=f['length']
        capacity=1.4*max((rd._beam_sum(s) for node in f['nodes'] for s in net.get(node,{}).values()),default=0.)/height
        V=max(capacity,direct[i]);T=torque[i]
        link=h['hoop_mm'];legs=h['legs'];pitch=h['spacing_mm']
        rate=rc.bar_area(link)*legs/pitch
        d=1300-56-r['largest_bar_mm']/2
        b1=2*d-1300
        tau=V*1000/(1300*d)
        tc=rc.table_19(50*r['steel_mm2']/(1300*d),45)*min(1.5,1+3*max(0,low[i])*1000/(1300**2*45))
        req=max(.4,tau-tc)*1300/(.87*415)
        tq=(V+1.6*T/1.3)*1000/(1300*d)
        outer=T*1e6/(b1*b1*.87*415)
        alt=max(max(max(.40,tq-tc)*1300/(.87*415),outer+V*1000/(2.5*b1*.87*415))/rate,outer/(2.*rate/legs))
        ash=max(.18*((1300/1220)**2-1),.05)*pitch*h['link_mm']*45/550/rc.bar_area(link)
        result.append(dict(column=r['column'],storey=r['storey'],x=r['x_m'],y=r['y_m'],cage=r['cage'],N_min=low[i],N_max=high[i],
                        PM=pm[:,i].max(),critical_pm=a.names[pm[:,i].argmax()],Mr_kNm=Mr[i],V_kN=V,T_kNm=T,V_direct_kN=direct[i],
                        V_capacity_kN=capacity,tau_MPa=tau,links=req/rate,Ash=ash,equiv_links=alt,equiv_tau_MPa=tq,
                        strength_use=max(pm[:,i].max(),tau/4,req/rate,ash),supplemental=max(tq/4,alt)))
        n=f['nodes'][-1]
        j=upper.get(n)
        need((j is None)==(r['storey']==25),'Column continuity')
        for axis,s in net[n].items():
            need(j is None or r['cage']>=cols[j]['cage'],'Cage continuity')
            demand=rd._beam_sum(s)
            faces=sum(len(u) for u in net[n].values())
            bj=min(max(t['width_mm'] for t in s.values()),1300)
            concrete={4:1.5,3:1.2}.get(faces,1.)*bj*1300*math.sqrt(45)/1e3
            area=lambda bars:bars[0]*rc.bar_area(bars[1])
            steel=max(area(s[b]['top'])+(area(s[-b]['bottom']) if -b in s else 0) for b in s)
            force=1.25*.55*steel-1.4*demand/height
            layers=int(min(t['depth_mm'] for t in s.values())//pitch)
            supplied=layers*legs*rc.bar_area(link)
            total=Mr[i]+(Mr[j] if j is not None else 0)
            joints.append(dict(node=n,axis='XY'[axis],storey=r['storey'],column=r['column'],roof=j is None,column_Mr=total,beam_Mr=demand,
                          ratio=total/demand,required=1.2,SCWB='roof waiver' if j is None else 'pass' if total>1.2*demand else 'review',
                          force=force,concrete=concrete,provided_mm2=supplied,link_use=max(force-concrete,0)/(.55*supplied)))
    need(len(joints)==900 and sum(x['roof'] for x in joints)==36,'Joint coverage')
    return result,joints,pm

def check(study,m):
    sec=install(study,m)
    case=out/m
    import gzip,json
    d=json.loads(gzip.decompress((case/'CandidateSections.json.gz').read_bytes()))
    p,a,loc,receipt=load(study,m)
    b,f=beams(p,a,loc,d)
    c,j,pm=columns(p,a,loc,d)
    sets=[dict(case=k,signed=a.signed[i],max_beam_moment=f[i].max(),max_column_PM=pm[i].max()) for i,k in enumerate(a.names)]
    for k,v in [('Beams',b),('Columns',c),('Joints',j),('Combinations',sets)]:
        write(case/(k+'.csv'),v)
    summary=dict(layout=m,sets=len(a.names),apex_count=len(a.pulls),max_beam=max(r['strength_use'] for r in b),
                 beam_count_over=sum(r['strength_use']>1 for r in b),beam_spacing_flags=sum(r['pitch_use']>1 for r in b),
                 beam_flex=f.max(),beam_MPa=max(r['tau_MPa'] for r in b),beam_links=max(max(r['links'],r['outer']) for r in b),
                 mechanism=max(r['mechanism'] for r in b),column_PM=pm.max(),max_column=max(r['strength_use'] for r in c),
                 column_count_over=sum(r['strength_use']>1 for r in c),supplemental=max(r['supplemental'] for r in c),
                 min_SCWB=min(r['ratio'] for r in j if not r['roof']),SCWB_flags=sum(r['SCWB']=='review' for r in j),
                 max_joint_link=max(r['link_use'] for r in j),model_sha256=sec['model_sha256'],section_sha256=sec['section_sha256'],
                 quarter_sha256=receipt['quarter_sha256'],approved=False)
    write(case/'FrameChecks.csv',[summary])
    return summary
if __name__=='__main__':
    study=Path(sys.argv[1]).resolve()
    wanted=sys.argv[2:] or [f'M{i}' for i in range(7)]
    allrows=[]
    for m in wanted:
        summary=check(study,m)
        allrows.append(summary)
        print(summary,flush=True)
    if set(wanted)=={f'M{i}' for i in range(7)}:
        write(out/'FrameChecks.csv',allrows)
