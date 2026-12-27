"""Per-layout replay of the newly selected shared RC cages. Run in repository.

python -B ../outputs/WidthReview/RC_Families.py [800 | 750]
Reads the complete corrected analysis receipts from Level{width}, and only
the RC/U{width} bar schedule. Nothing is solved or sized. Capacity shear,
brace pull and link checks repeat as design overlays on each method's
independent V and T maxima. A GRAVITY row with an active brace mechanism
does not represent gravity physically causing the brace pair to buckle.
SLS grouped stress checks are comparisons, not a serviceability verdict.
"""
import csv
from collections import defaultdict
import json
import sys
from directions import (HERE, actions, close, column_directions, family, inputs,
                        need, np, rc, rd, schedules, table)
from direct_frame import links

def replay(w,study,source,columns,curves,register,clear,cuts):
    layout=source['layout']
    p,a,place,near=actions(study,w,source)
    a.signed.extend([True]*16)
    a.adjacent={}
    active=rd.brace_pulls(p,place)
    need(bool(active)==(layout not in ('M0','M2')), 'Unexpected apexes')
    groups=defaultdict(list)
    for i,n in enumerate(a.names):
        f,state,_=family(n)
        groups[f,'ALL'].append(i)
        groups[f,state].append(i)
    masks={k:np.isin(np.arange(len(a.names)),v) for k,v in groups.items()}
    cols=list(column_directions(w,layout,columns,curves,p,a,place,set()))
    shear,tor=[(np.abs(a.frame_g[...,k])+np.abs(a.frame_e[...,k])).max(axis=2)for k in (2,3)]
    spans=rd.beam_zones(p,{q['apex']for q in clear.values() if 'apex'in q})
    collected=defaultdict(list)
    apices=[]
    seen=set()
    envelope=[]
    for s in spans:
        b=s['beam']
        q=clear[b]
        close(q['clear'],6.-sum(s['half_width_m']),'Geometry')
        need(s.get('apex_node')==q.get('apex'),'Apex placement')
        idx=[place[i]for i in s['segments']]
        g=a.shear_gravity[idx]
        simple=np.abs(g[:,:,2]-(g[-1,1,4]-g[0,0,4])/6.)
        first,last=[register[b,k]for k in ['START','END']]
        h,r='hog_resistance_kNm','sag_resistance_kNm'
        sway=1.4*max(float(first[h])+float(last[r]),float(last[h])+float(first[r]))/q['L']
        force=active.get(q.get('apex'),0.)
        if force:
            node=q['apex']
            seen.add(node)
            close(force,q['force'],'Force')
            ll,rr=q['left'],q['right']
            close(ll+rr,q['clear'],'Apex clear span')
            mid=register[b,'MIDDLE']
            need_M=force*ll*rr/q['clear']+simple.max()*q['clear']**2/24.
            strength=(float(first[h])*rr+float(last[h])*ll)/q['clear']+float(mid[r])
            use=need_M/strength
            need(use<=float(mid['pull_use'])+1e-7,'Apex bending')
            apices.append(dict(width_mm=w,layout=layout,beam=b,storey=int(mid['storey']),node=node,
                force_kN=force,left_m=ll,right_m=rr,left_reaction=force*rr/q['clear'],
                right_reaction=force*ll/q['clear'],gravity_max_kN=simple.max(),apex_use=use))
        for k in dict.fromkeys(s['zones']):
            key=b,k
            row=register[key]
            close(sway,row['sway_kN'],'Sway')
            choose=[j for j,t in enumerate(s['zones'])if t==k]
            need([s['segments'][j]for j in choose]==cuts[key],'Segment mapping')
            t=[idx[j] for j in choose]
            cap=sway+simple[choose].max()
            pull=upper=0.
            if force:
                arm={'START':rr,'END':ll,'MIDDLE':max(ll,rr)}[k]
                pull=force*arm/q['clear']+simple.max()
                upper=force*max(ll,rr)/q['clear']+simple.max()
            d=min(float(row['top_d_mm']),float(row['bottom_d_mm']))
            v,tq=shear[:,t].max(axis=1),tor[:,t].max(axis=1)
            values,cases=rd.zone_actions(p,a,place,s,k)
            need(np.abs(values[:,0]).max()<1.e-9,'Beam axial demand')
            M=1.05*values[:,1]
            twist=rc.torsion_moment(values[:,2],w,1000)
            utilization=np.maximum((M+twist)/float(row[h]),(twist-M)/float(row[r]))
            envelope.append((key,v.max(),tq.max(),cap,utilization.max(),simple.max(),force))
            hinge=k!='MIDDLE' or 'apex'in q
            for code,mask in masks.items():
                x,y=v[mask].max(),tq[mask].max()
                def tau(V):return (1.05*V+1600*y/w)*1000/(w*d)
                base=max(x,cap)
                full=max(pull,base)
                conservative=max(upper,base)
                flex=utilization[mask[cases]].max()
                need(tau(full)<=float(row['tau_MPa'])+1e-7 and
                     tau(conservative)<=float(row['max_pull_tau_MPa'])+1e-7 and
                     flex<=float(row['flexure'])+1e-7,'Beyond RC envelope')
                local_links=links(row,1.05*full,y,hinge)
                collected[code].append(dict(beam=b,zone=k,storey=int(row['storey']),direct_flexure=flex,
                   direct_MPa=tau(x),direct_links=links(row,1.05*x,y,hinge),capacity105_MPa=tau(base),
                   pull105_MPa=tau(full),pull_links=local_links,max_pull105_MPa=tau(conservative),
                   max_pull_links=links(row,1.05*conservative,y,hinge) if conservative>full else local_links))
    need(len(seen)==len(active)==len(apices) and len(spans)==750,'Apex coverage')
    summaries=[]
    flags=[]
    for code,rs in collected.items():
        f,state=code
        need(len(rs)==1786,'Zone coverage')
        head=dict(width_mm=w,layout=layout,family=f,state=state)
        summ=dict(**head,groups=len(groups[code]),beam_zones=len(rs))
        for k in ('direct_flexure','direct_MPa','direct_links','capacity105_MPa','pull105_MPa',
                  'pull_links','max_pull105_MPa','max_pull_links'):
            summ[k]=max(x[k]for x in rs)
            summ[k+'_over']=sum(x[k]>(4 if k.endswith('_MPa')else 1) for x in rs)
        cc=[x for x in cols if x['family']==f and (state=='ALL'or x['state']==state)]
        need(len({x['column']for x in cc})==450, 'Column coverage')
        summ.update(columns=450,direct_column=max(x['bending_use']for x in cc),
                    direct_column_over=len({x['column']for x in cc if x['exceeds']}),
                    apexes=len(apices),apex_peak=max((x['apex_use']for x in apices),default=''),
                    apex_over=sum(x['apex_use']>1 for x in apices))
        summaries.append(summ)
        flags.extend(dict(**head,**x)for x in rs if max(x['direct_flexure'],x['max_pull105_MPa']/4,x['max_pull_links'])>1.)
    return summaries,flags,apices,envelope,cols

def main(w=800):
    rd.BUCKLED_SHARE=.30
    need(rd.BRACE_FY==345 and rc.OVERSTRENGTH==1.4 and rc.table_20(45)==4,'Material basis')
    root=HERE if (HERE/'Level800').is_dir() else HERE.parent
    study=root/f'Level{w}'
    frame=HERE/f'RC/U{w}'
    sources=inputs(study,w)
    need(sources==table(frame/'Sources.csv'),'RC receipt mismatch')
    columns,curves,_=schedules(frame,w)
    register={(x['beam'],x['zone']):x for x in table(frame/'Beams.csv')}
    need(all(float(x['factor'])==1 for x in register.values()) and
         all(float(x['brace_factor'])==1 for x in columns),'Wrong design variant')
    clear={x['beam']:x for x in json.loads((frame/'Demand.json').read_bytes())}
    cuts={(x['beam'],x['zone']):x['segments'] for x in json.loads((frame/'Recheck.json').read_bytes())[0]}
    data=defaultdict(list)
    combined=defaultdict(list)
    col_peak=defaultdict(float)
    for source in sources:
        rows,flags,apices,envelope,cols=replay(w,study,source,columns,curves,register,clear,cuts)
        data[''].extend(x for x in rows if x['state']=='ALL')
        data['States'].extend(x for x in rows if x['state']!='ALL')
        data['Flags'].extend(flags)
        data['Apexes'].extend(apices)
        for key,*v in envelope:combined[key].append(v)
        for row in cols:col_peak[row['column']]=max(col_peak[row['column']],row['bending_use'])
        print(w,source['layout'],[(r['family'],r['direct_flexure_over'],r['pull105_MPa_over'],
              r['max_pull105_MPa_over'],r['direct_column_over'])for r in rows if r['state']=='ALL'],flush=True)
    for row in columns:close(col_peak[row['column']],row['bending_use'],'Column envelope')
    for key,values in combined.items():
        need(len(values)==7,'All layouts')
        v,t,c,flex,g,force=np.max(values,axis=0)
        row=register[key]
        q=clear[key[0]]
        pull=upper=0.
        if force:
            ll,rr=q['left'],q['right']
            arm={'START':rr,'END':ll,'MIDDLE':max(ll,rr)}[key[1]]
            pull=force*arm/q['clear']+g
            upper=force*max(ll,rr)/q['clear']+g
        for k,x in [('analysis_kN',v),('T_kNm',t),('capacity_kN',c),('flexure',flex),
                     ('pull_kN',pull),('max_pull_kN',upper)]:close(row[k],x,k)
    for suffix,rows in data.items():
        if not rows:continue
        stem='RC_Families'+('' if w==800 else str(w))+suffix+'.csv'
        with (HERE/stem).open('w',encoding='utf8',newline='')as f:
            wr=csv.DictWriter(f,fieldnames=list(rows[0]))
            wr.writeheader()
            wr.writerows(rows)
    print('Verified all common envelope components',w)

if __name__=='__main__':main(int(sys.argv[1]) if len(sys.argv)>1 else 800)
