"""Reread complete roof combinations and compare member and local demands. [REF Ends/README.md]"""
from capacity import *
import hashlib
sys.path.insert(0,str(Path.cwd()))
from components.nbc105 import reinforcement_design as rd
from components.nbc105 import linear_foundation_combinations as lin
from components.model.support_case_contract import PROJECT_PRIMARY_32

def pier(row):
    """Plated wall in line with the brace. [REF Ends/README.md]"""
    x,y,z=row['x_m'],row['y_m'],row['z_m']
    if row['dx']:
        x0=min(x,x-2*row['dx'])
        return f'X{y:g}_Z{z:g}-{z+2.3:g}_X{x0:g}-{x0+2:g}'
    return f'Y{x:g}_Z{z:g}-{z+3.8:g}_X6-12'

def load(identity,legs,locations):
    """Use current complete result folders and validate receipt, file, member and end. [REF Ends/README.md]"""
    m=identity['layout']
    digest=identity['trial_identity']
    root=ROOT/m
    src=root/'OpenSees_Complete_Model_Data_V118.json'
    assert trace(src)==digest
    d=json.loads(src.read_bytes())
    align={f['object']:(i+100001,f['basis'][0]) for i,f in enumerate(d['frames']) if f['category']=='BRACE'}
    active={t['brace'] for t in legs}
    attached={r['column'] for r in locations if r['column']}
    lookup={pier(r) for r in locations if r['role']=='Wall'}
    folders=rd.design_folders(root,digest)
    assert set(folders)==fresh.expected()
    made={}
    host={}
    wall={}
    evidence=[]
    for name,folder in sorted(folders.items()):
        audit=folder/'Linear_Combination_Source.json'
        meta=json.loads(audit.read_bytes())
        spectrum=name.startswith('MRSM')
        assert set(meta['physical_supports'])==set(PROJECT_PRIMARY_32)
        assert meta['wall_concrete']=='BESIDE_PLATE' and meta['coupling_beam_basis']=='TBI'
        assert meta['geometry']=='First-order elastic' and meta['equilibrium_scope']=='32 physical supports'
        assert meta['model_sha256']==digest and meta['config_sha256']==identity['config_sha256']
        assert meta['method']==('MRSM' if spectrum else 'ESM') and meta['limit_state']==('ULS' if 'ULS' in name else 'SLS')
        path=folder/(lin.MEMBER_ENVELOPES if spectrum else lin.MEMBER_ACTIONS)
        wallpath=folder/lin.WALL_ACTIONS
        msha,wsha=trace(path),trace(wallpath)
        force={}
        seen=set()
        cols=defaultdict(dict)
        piers=defaultdict(list)
        for line in path.read_bytes().splitlines():
            if b',BRACE,' not in line and b',COLUMN,' not in line:continue
            l=line.decode('utf8').split(',')
            obj=l[1]
            end=l[6]
            assert l[0]==name and len(l)==14 and end in ('I+','J-')
            assert l[7]==('CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT' if spectrum else 'CONCURRENT_SIGNED_STATIC_ACTIONS')
            if l[3]=='BRACE':
                assert int(l[2])==align[obj][0] and l[4]=='406.4*20 CHS' and obj in active
                assert (obj,end) not in seen and isclose(float(l[5]),0 if end=='I+' else trial.L/1000,abs_tol=1e-6)
                p=float(l[8])
                assert isclose(force.get(obj,p),p,abs_tol=1e-6) and max(abs(float(x)) for x in l[9:])<1e-6
                force[obj]=p
                seen.add((obj,end))
            elif obj in attached:
                assert l[4]=='Col 1300*1300' and end not in cols[obj]
                assert isclose(float(l[5]),0 if end=='I+' else 3.8,abs_tol=1e-6)
                cols[obj][end]=np.array(l[8:],float)
        for line in wallpath.read_bytes().splitlines():
            if b',PIER,' not in line:continue
            l=line.decode('utf8').split(',')
            if l[1] not in lookup:continue
            assert l[0]==name and len(l)==16 and float(l[6])==.6 and l[7]=='M45'
            piers[l[1]].append([float(l[5]),float(l[10]),float(l[11]),float(l[14])])
        assert lookup==set(piers) and set(cols)==attached and set(force)==active and len(seen)==2*len(active)
        assert all(len(v)==2 for v in cols.values()) and all(len(v)>=2 for v in piers.values())
        assert trace(path)==msha and trace(wallpath)==wsha
        made[name]=force
        host[name]=cols
        wall[name]=piers
        evidence.append(dict(layout=m,case=name,model_sha256=digest,source_sha256=trace(audit),
                actions_sha256=msha,wall_sha256=wsha,CHS=len(active),excluded=len(align)-len(active),
                columns=len(cols),piers=len(piers),basis=meta['stiffness_basis'],wall=meta['wall_concrete']))
    return made,host,wall,evidence,align

def compare(m,legs,env,old):
    """Get each new maximum and its signed change from the parent model. [REF Ends/README.md]"""
    out=[]
    for r in legs:
        s=old[m,r['brace']]
        q=[v for v in env if v['brace']==r['brace']]
        assert len(q)==5 and r['foot']==int(s['foot']) and r['apex']==int(s['apex'])
        row=dict(layout=m,brace=r['brace'],foot=r['foot'],apex=r['apex'],role=r['role'])
        for name,sign in [('T',1),('C',-1)]:
            key='max' if sign==1 else 'min'
            prior=float(s[name+'_800_kN'])
            winner=max(q,key=lambda v:sign*v[key+'_kN'])
            new=sign*winner[key+'_kN']
            assert prior>0 and new>0
            row[name+'_parent_kN']=prior
            row[name+'_roof_kN']=new
            row[name+'_change_pct']=100*(new/prior-1)
            row[name+'_roof_case']=winner[key+'_case']
        out.append(row)
    return out
def status(identity,env,nodes,prior):
    """Summarize leg and resultant changes from the archived U800. [REF Ends/README.md]"""
    m=identity['layout']
    row=dict(layout=m,CHS=len(env)//5,cases=49,state='COMPLETE ACTION FILES',model=identity['trial_identity'])
    for label,key,sgn in [('T_kN','max',1),('minimum_axial_kN','min',-1)]:
        winner=max(env,key=lambda i:sgn*i[key+'_kN'],default=None)
        row[label]=winner[key+'_kN'] if winner else None
        row[label+'_brace']=winner['brace'] if winner else None
        row[label+'_case']=winner[key+'_case'] if winner else None
    for side,metric in [('apex','resultant'),('apex','reaction'),('foot','resultant')]:
        q=[n for n in nodes if n['side']==side and n['metric']==metric]
        winner=max(q,key=lambda n:n['bound_kN'],default=None)
        for k,field in [('kN','bound_kN'),('basis','basis'),('node','node'),('case','source'),('corner','corner')]:
            row[side+'_'+metric+'_'+k]=winner[field] if winner else None
    for k,s in [('T','T_kN'),('C','minimum_axial_kN'),('apex','apex_resultant_kN'),('foot','foot_resultant_kN')]:
        row[k+'_parent_kN']=abs(float(prior[s])) if env else None
        row[k+'_change_pct']=100*(abs(row[s])/row[k+'_parent_kN']-1) if env else None
    row['decision']='HOLD' if env else 'No CHS'
    return row
def pressure(source,column,name):
    """Host-only compression edge stress at both diaphragm faces. [REF Ends/README.md]"""
    # Reserve all holes at the extreme fibre for a conservative section modulus.
    Z=(1300**4/12-PUMP**4/12-HOLES*pi*BORE**2/4*650**2)/650
    spectrum=name.startswith('MRSM')
    h=source[name][column]
    q=source[name.replace('_POS_','_NEG_')][column] if spectrum else h
    vals=[]
    for z in (1.2,1.6):
        # Supremum of the absolute linear interpolation of marginal envelope limits.
        if spectrum:
            comp=[max(0,-h[end][0],-q[end][0]) for end in ('I+','J-')]
            m=[np.maximum(abs(h[end][4:]),abs(q[end][4:])) for end in ('I+','J-')]
            p=comp[0]*(1-z/3.8)+comp[1]*z/3.8
            moment=m[0]*(1-z/3.8)+m[1]*z/3.8
        else:
            v=h['I+']*(1-z/3.8)+h['J-']*z/3.8
            p=max(0,-v[0])
            moment=abs(v[4:])
        vals.append(p*1.e3/AREA+sum(moment)*1.e6/Z)
    return max(vals)
def wallstress(source,key,name):
    """Absolute adverse full-wall axial plus bending and in-plane shear. [REF Ends/README.md]"""
    s=np.array(source[name][key])
    if name.startswith('MRSM'):
        alt=np.array(source[name.replace('_POS_','_NEG_')][key])
        s=np.maximum(abs(s),abs(alt))
    b,p,v,m=np.abs(s.T)
    return max((p/b+6*m/b**2)/36),max(v/b/36)
def walluse(x,u,share):
    """Adverse plane-stress superposition with existing wall action. [REF Ends/README.md]"""
    H,V,M=u[0],u[2],u[4]
    sn=(abs(H)/2.75+6*max(abs(M-H*1.4),abs(M+.3*V-H*1.4))/2.75**2)/36
    sz=share*x[0]
    tau=abs(V)/2.75/36+share*x[1]
    return sqrt(sn**2+sz**2+sn*sz+3*tau*tau)/WEBFS
def interaction(m,locations,forces,host,wall):
    """Use the same signed static case or bounded spectrum family per real station. [REF Ends/README.md]"""
    _,faces=pad(THICK)
    out=[]
    for (_,node),allports in group(locations).items():
        selected=[r for r in allports if r['mode']=='CHS']
        if not selected:continue
        col=selected[0]['column']
        prescribed=[q for r in selected for q in (r['brace'],r['opposite'])]
        assert len(prescribed)==len(set(prescribed))
        values={}
        for name,corner,p in fresh.series(forces,prescribed):
            wrenches=[port(a,b,r['fixed']) for a,b,r in zip(p[::2],p[1::2],selected)]
            u=sum(rotate(u,(r['dx'],r['dy'])) for u,r in zip(wrenches,selected))
            if col:
                hostp=pressure(host,col,name)
                local=(abs(u[2])+1.5*(weight()+extras(len(selected))))*1000/AREA
                metrics=dict(pad=max(faces@u)/REF,local=local/REF,host=hostp/REF,superposed=(local+hostp)/REF)
                owner=col
            else:
                ratio=36*200/(36*200+564*33.54102)
                metrics={}
                for r,w in zip(selected,wrenches):
                    x=wallstress(wall,pier(r),name)
                    for k,s in [('seam',0),('elastic',ratio),('full',1.)]:
                        y=walluse(x,w,s)
                        if k not in metrics or y>metrics[k][0]:metrics[k]=(y,pier(r))
            for metric,raw in metrics.items():
                if col:use=raw
                else:use,owner=raw
                key=(fresh.group(name),metric)
                if key not in values or values[key]['index']<use:
                    values[key]=dict(layout=m,node=node,role='Column' if col else 'Wall',host=owner,
                           group=key[0],metric=metric,index=use,case=name,corner=corner,
                           members='|'.join(prescribed),omitted_FVD=len(allports)-len(selected),status='HOLD')
        out.extend(values.values())
    return out
def main():
    """Gate all exports on a complete seven-layout replay. [REF Ends/README.md]"""
    layouts,ports=stations()
    previous={(r['layout'],r['brace']):r for r in read(PRIOR/'Changes.csv')}
    old={r['layout']:r for r in read(PRIOR/'FreshStatus.csv')}
    changes=[]
    states=[]
    src=[]
    leg_env=[]
    joint_env=[]
    actual=[]
    for layout in layouts:
        m=layout['layout']
        locations=[r for r in ports if r['layout']==m]
        legs=[r for r in locations if r['mode']=='CHS']
        forces,host,wall,sources,align=load(layout,legs,locations)
        src.extend(sources)
        e,n=fresh.envelope(m,legs,forces,align)
        leg_env.extend(e)
        joint_env.extend(n)
        states.append(status(layout,e,n,old[m]))
        changes.extend(compare(m,legs,e,previous))
        actual.extend(interaction(m,locations,forces,host,wall))
        print(m,len(forces),len(e),len(n),states[-1]['T_kN'],states[-1]['minimum_axial_kN'],flush=True)
    assert len(changes)==296 and len(leg_env)==1480 and len(src)==343 and len(joint_env)==5090
    save('FreshStatus',states)
    save('Changes',changes)
    save('FreshSources',src)
    save('FreshLegs',leg_env)
    save('FreshJoints',joint_env)
    save('Interaction',actual)
    print('ALL',len(src),len(actual))
    for k in {r['metric'] for r in actual}:
        q=[r for r in actual if r['metric']==k]
        print(k,max(r['index'] for r in q),len({(r['layout'],r['node']) for r in q if r['index']>1}))
if __name__=='__main__':main()
