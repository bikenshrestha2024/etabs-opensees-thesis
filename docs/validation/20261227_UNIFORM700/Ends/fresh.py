"""Check one complete U700 action batch. All output forces applied by active CHS to joints, kN."""
from pathlib import Path
from itertools import product
from collections import defaultdict
from math import hypot, isclose
import json, hashlib, sys
from trial import OUT, T, C, G, S, L, check, read, write, trace

def expected():
    regular={f'{m}_{s}_{t}_{a}_{d}_PARALLEL_{a}E{e}'
        for m,s,t,a,d,e in product(('ESM','MRSM'),('SLS','ULS'),('E','STABILITY'),
                    ('X','Y'),('POS','NEG'),('minus','plus')) if s=='ULS' or t=='E'}
    return regular | {'ULS_GRAVITY'}

def parse(root,identity,legs,required):
    m=root.name
    model=root/'OpenSees_Complete_Model_Data_V118.json'
    cfg=root/'OpenSees_Complete_Model_Config_V118.json'
    digest=trace(model)
    d=json.loads(model.read_bytes())
    check(digest==identity['trial_identity'] and trace(cfg)==d['config_sha256'],m+' model/config')
    align={f['object']:(i+100001,f['basis'][0]) for i,f in enumerate(d['frames']) if f['category']=='BRACE'}
    bars={t['brace']:align[t['brace']][0] for t in legs}
    receipts=[]
    actions={}
    for stage,filename,scope in [('03_ESM','Native_Member_Actions.csv','CONCURRENT_SIGNED_STATIC_ACTIONS'),
            ('05_MRSM','Native_Member_Component_Envelopes.csv','CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT')]:
        for f in sorted((root/stage/'RUNS').glob('LINEAR_FOUNDATION_*/*/*/02_RESULTS/Linear_Combination_Source.json')):
            name=f.parents[2].name
            check(name in required and name not in actions,m+' duplicate/unknown case '+name)
            meta=json.loads(f.read_bytes())
            check(meta['wall_concrete']=='BESIDE_PLATE' and meta['coupling_beam_basis']=='TBI'
                and meta['geometry']=='First-order elastic' and meta['equilibrium_scope']=='32 physical supports'
                and meta['model_sha256']==digest and meta['config_sha256']==d['config_sha256']
                and meta['method']==stage[3:] and meta['limit_state']==('ULS' if 'ULS' in name else 'SLS')
                and (name.startswith(stage[3:]) or (stage=='03_ESM' and name=='ULS_GRAVITY')),m+' metadata '+name)
            data=(f.parent/filename).read_bytes()
            forces={}
            seen=set()
            for line in data.splitlines():
                if b',BRACE,' not in line: continue
                row=line.decode('utf8').split(',')
                obj=row[1]
                check(len(row)==14 and row[0]==name and int(row[2])==bars[obj]
                      and row[4]=='406.4*20 CHS' and row[7]==scope,m+' action provenance '+obj)
                end=row[6]
                p=float(row[8])
                check(end in ('I+','J-') and (obj,end) not in seen
                       and isclose(float(row[5]),0 if end=='I+' else L/1000,abs_tol=1e-6)
                       and isclose(forces.get(obj,p),p,abs_tol=1e-6)
                       and max(abs(float(i)) for i in row[9:])<1e-6,m+' brace end mismatch '+obj)
                forces[obj]=p
                seen.add((obj,end))
            check(set(forces)==set(bars) and len(seen)==2*len(bars),m+' incomplete bars '+name)
            actions[name]=forces
            receipts.append(dict(layout=m,case=name,model_sha256=digest,source_sha256=trace(f),
                actions_sha256=hashlib.sha256(data).hexdigest(),CHS=len(bars),
                excluded=len(align)-len(bars),basis=meta['stiffness_basis'],wall=meta['wall_concrete']))
    return actions,receipts,align

def series(actions,objs):
    for name in sorted(actions):
        if name.startswith('MRSM'):
            if '_NEG_' in name: continue
            other=name.replace('_POS_','_NEG_')
            for signs in product('PN',repeat=len(objs)):
                yield name,''.join(signs),[actions[name if s=='P' else other][o] for o,s in zip(objs,signs)]
        else:
            yield name,'static',[actions[name][o] for o in objs]

def group(n):
    return 'Gravity_ULS' if n=='ULS_GRAVITY' else '_'.join(n.split('_')[:2])

def envelope(m,legs,actions,align):
    ends=defaultdict(list)
    result=[]
    for leg in legs:
        obj=leg['brace']
        tag,axis=align[obj]
        check(isclose(axis[2],S) and isclose(hypot(*axis[:2]),G),'unexpected orientation')
        for side in ('apex','foot'):ends[side,leg[side]].append(obj)
        for basis in sorted({group(name) for name in actions}):
            pairs=[(a[obj],k) for k,a in actions.items() if group(k)==basis]
            hi=max(pairs)
            lo=min(pairs)
            result.append(dict(layout=m,brace=obj,tag=tag,foot=leg['foot'],apex=leg['apex'],
                upper=leg['upper'],basis=basis,max_kN=hi[0],max_case=hi[1],min_kN=lo[0],min_case=lo[1],
                T_fraction=max(0,hi[0])/T,C_fraction=max(0,-lo[0])/C))
    records=[]
    for (side,node),members in sorted(ends.items()):
        objs=sorted(members)
        check(side!='apex' or len(objs)==2,'missing apex leg')
        best={}
        for name,corner,forces in series(actions,objs):
            v=[sum(align[obj][1][i]*p for obj,p in zip(objs,forces))*(1 if side=='foot' else -1)
                 for i in range(3)]
            h=hypot(*v[:2])
            arm=.89*h/4.5
            # Concentrated apex at the beam work point, side girder axis 890 mm below it.
            metrics=dict(resultant=hypot(*v),horizontal=h,vertical=abs(v[2]))
            if side=='apex':metrics['reaction']=abs(v[2])/2+arm
            for key,z in metrics.items():
                index=(group(name),key)
                if index in best and best[index]['bound_kN']>=z:continue
                best[index]=dict(layout=m,side=side,node=node,basis=group(name),metric=key,
                      bound_kN=z,source=name,members='|'.join(objs),corner=corner,
                      Fx_kN=v[0],Fy_kN=v[1],Fz_kN=v[2])
        records.extend(best.values())
    return result,records

def main(source,preview=False):
    layouts=read(OUT/'Layouts.csv')
    legs=read(OUT/'Legs.csv')
    required=expected()
    check(len(required)==49 and len(legs)==296 and len(layouts)==7,'geometry or case manifest')
    status=[]; receipts=[]; envelopes=[]; records=[]
    for layout in layouts:
        m=layout['layout']
        active=[l for l in legs if l['layout']==m]
        actions,proof,align=parse(source/m,layout,active,required)
        complete=set(actions)==required
        status.append(dict(layout=m,CHS=len(active),cases=len(actions),missing=len(required-set(actions)),
            state='COMPLETE ACTION FILES' if complete else 'HOLD',model=layout['trial_identity']))
        print(m,len(actions),'cases',len(active),'active CHS',flush=True)
        if complete:
            receipts.extend(proof)
            e,r=envelope(m,active,actions,align)
            envelopes.extend(e);records.extend(r)
    if preview:
        print('Preview only, no exports')
        for row in status:
            m=row['layout']
            e=[i for i in envelopes if i['layout']==m]
            if e:print(m,max(i['max_kN'] for i in e),min(i['min_kN'] for i in e))
        return
    check(len(receipts)==343 and len(envelopes)==1480,'HOLD incomplete U700 batch, no fresh exports')
    differences=[]
    for leg in legs:
        m=leg['layout']
        subset=[r for r in envelopes if (r['layout'],r['brace'])==(m,leg['brace'])]
        check(len(subset)==5,'missing leg state')
        diff=dict(layout=m,brace=leg['brace'],role=leg['role'],foot=leg['foot'],apex=leg['apex'])
        for key,archive,choose,field,case in [('T','tension_550_kN',max,'max_kN','max_case'),
                ('C','compression_550_kN',min,'min_kN','min_case')]:
            controlling=choose(subset,key=lambda r:r[field])
            past=float(leg[archive])
            present=abs(controlling[field])
            check(past>0 and (1 if key=='T' else -1)*controlling[field]>0,'brace never reverses')
            diff[key+'_550_kN']=past
            diff[key+'_700_kN']=present
            diff[key+'_change_pct']=100*(present/past-1)
            diff[key+'_700_case']=controlling[case]
        differences.append(diff)
    for row in status:
        m=row['layout']
        e=[d for d in envelopes if d['layout']==m]
        for label,field,func in [('T_kN','max_kN',max),('minimum_axial_kN','min_kN',min)]:
            winner=func(e,key=lambda i:i[field]) if e else None
            row[label]=winner[field] if winner else None
            row[label+'_brace']=winner['brace'] if winner else None
            row[label+'_case']=winner['max_case' if func==max else 'min_case'] if winner else None
        for side,metric in [('apex','resultant'),('apex','reaction'),('foot','resultant')]:
            group_rows=[r for r in records if r['layout']==m and r['side']==side and r['metric']==metric]
            runner=max(group_rows,key=lambda i:i['bound_kN']) if group_rows else None
            row[side+'_'+metric+'_kN']=runner['bound_kN'] if runner else None
            row[side+'_'+metric+'_basis']=runner['basis'] if runner else None
            row[side+'_'+metric+'_node']=runner['node'] if runner else None
            row[side+'_'+metric+'_case']=runner['source'] if runner else None
            row[side+'_'+metric+'_corner']=runner['corner'] if runner else None
        href=next(r for r in layouts if r['layout']==m)
        rows=[d for d in differences if d['layout']==m]
        for key in ('T','C'):
            row[key+'_550_peak_kN']=max((i[key+'_550_kN'] for i in rows),default=None)
            row[key+'_peak_change_pct']=100*(max(i[key+'_700_kN'] for i in rows)/row[key+'_550_peak_kN']-1) if rows else None
            row[key+'_higher_legs']=sum(i[key+'_change_pct']>1e-6 for i in rows)
        row['apex_550_ULS_peak_kN']=href['source_550_apex_peak_kN']
        row['apex_700_ULS_peak_kN']=max((r['bound_kN'] for r in records if
            r['layout']==m and r['basis'] in ('ESM_ULS','MRSM_ULS') and r['side']=='apex'
            and r['metric']=='resultant'),default=None)
        row['apex_change_pct']=100*(row['apex_700_ULS_peak_kN']/float(row['apex_550_ULS_peak_kN'])-1) if rows else None
        row['decision']='HOLD' if e else 'No CHS'
    write('Changes',differences)
    write('FreshSources',receipts)
    write('FreshLegs',envelopes)
    write('FreshJoints',records)
    write('FreshStatus',status)
    print('U700 actions',len(receipts),'leg envelopes',len(envelopes),'joint checks',len(records))
if __name__=='__main__':main(Path(sys.argv[1]),'--preview' in sys.argv[2:])
