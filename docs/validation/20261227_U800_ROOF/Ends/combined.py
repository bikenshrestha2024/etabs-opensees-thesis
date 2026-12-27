"""Receiver pressure and edge reserves under independent strength probes. [REF Ends/README.md]"""
from actions import *
def column(m,rows,host,fit):
    """Worst axial load plus both end moments, including the adjacent-column factor. [REF Ends/README.md]"""
    r=rows[0]
    key=r['column']
    factored={}
    for n in host:
        if n.startswith(('ESM_ULS','MRSM_ULS')) and any(r['mode']=='CHS' for r in rows):
            alt=n.replace('_POS_','_NEG_') if '_POS_' in n else n.replace('_NEG_','_POS_')
            factored[n]={key:{k:(a+host[alt][key][k])/2+2.75*(a-host[alt][key][k])/2 for k,a in host[n][key].items()}}
        else:factored[n]=host[n]
    h0=pressure(host,key,'ULS_GRAVITY')
    h1,n1=max((pressure(host,key,n),n) for n in host if not (n.startswith('MRSM') and '_NEG_' in n))
    h2,n2=max((pressure(factored,key,n),n) for n in factored if not (n.startswith('MRSM') and '_NEG_' in n))
    node=r['foot']
    control=fit[m,str(node)]
    p=float(control['diaphragm_MPa'])
    return dict(layout=m,column=key,node=node,CHS=control['CHS'],FVD=control['FVD'],local_MPa=p,
        gravity_MPa=h0,plain_MPa=h1,case=n1,adjacent_MPa=h2,adjacent_case=n2,
        transfer_gravity_30=(h0+p)/REF,transfer_plain_30=(h1+p)/REF,transfer_adjacent_30=(h2+p)/REF,
        transfer_gravity_35=(h0+p)/(.65*.85*35),transfer_plain_35=(h1+p)/(.65*.85*35),
        transfer_adjacent_35=(h2+p)/(.65*.85*35),adjacent_only_30=h2/REF,
        transferred_share_limit_30=(REF-h2)/p,decision='HOLD')
def plate(m,r,wall):
    """Capacity edge plus an independent adverse pier envelope, with two load shares. [REF Ends/README.md]"""
    key=pier(r)
    rows=component(r['mode'],False,1.,.05,(.25,.5,1,2,4),50)
    H,V,M=rows[:,0],rows[:,2],rows[:,4]
    sn=(abs(H)/2.75+6*np.maximum(abs(M-H*1.4),abs(M+.3*V-H*1.4))/2.75**2)/36
    shear=abs(V)/2.75/36
    # No claim of synchronism between the capacity probe and building result.
    def worst(share):
        vals=[]
        for n in wall:
            if n.startswith('MRSM') and '_NEG_' in n:continue
            z,t=wallstress(wall,key,n)
            uz=z*share
            tau=shear+t*share
            vm=np.sqrt(sn*sn+uz*uz+sn*uz+3*tau*tau)/WEBFS
            vals.append((max(vm),n,z,t))
        return max(vals)
    a=36*200/(36*200+564*33.54102)
    w=worst(a)
    q=worst(1.)
    return dict(layout=m,node=r['foot'],pier=key,mode=r['mode'],arm=r['brace'],
        isolated=max(np.hypot(sn,np.sqrt(3)*shear))/WEBFS,elastic_share=a,elastic_cap=w[0],elastic_case=w[1],
        full_cap=q[0],full_case=q[1],vertical_MPa=q[2],shear_MPa=q[3],decision='HOLD')
def run():
    """Repeat source authentication before combining actions, writing only local reports. [REF Ends/README.md]"""
    layouts,ports=stations()
    src=read(OUT/'FreshSources.csv')
    fit={(r['layout'],r['foot']):r for r in read(OUT/'Fit.csv') if r['assumption']=='guided' and r['speed_m_s'] in ('','1.0')}
    assert len(fit)==176
    cr=[]
    pr=[]
    for layout in layouts:
        m=layout['layout']
        locations=[r for r in ports if r['layout']==m]
        if not locations:continue
        legs=[r for r in locations if r['mode']=='CHS']
        forces,host,wall,sources,align=load(layout,legs,locations)
        assert [(s['case'],s['actions_sha256'],s['wall_sha256']) for s in sources]==[(s['case'],s['actions_sha256'],s['wall_sha256']) for s in src if s['layout']==m]
        for _,rows in group(locations).items():
            if rows[0]['role']=='Column':
                cr.append(column(m,rows,host,fit))
            else:
                pr.extend(plate(m,r,wall) for r in rows)
    assert len(cr)==128 and len(pr)==80
    save('ColumnReserve',cr)
    save('WallReserve',pr)
    for data,keys in [(cr,[k for k in cr[0] if k.endswith(('_30','_35'))]),(pr,['isolated','elastic_cap','full_cap'])]:
        for k in keys:
            q=max(data,key=lambda r:r[k])
            print(k,'peak',q[k],q['layout'],q['node'],'over',sum(r[k]>1 for r in data))
if __name__=='__main__':run()
