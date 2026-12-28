"""Evaluate the common cages against actions, simple-span shear and apex loads in each actual model."""
import math
import numpy as np
from forces import rd
from audit import close,write

def per_layout(book,name,p,a,m,folder,results):
    rows=book['beam']
    cols=book['column']
    index={(r['beam'],r['zone']):i for i,r in enumerate(rows)}
    pull_map=rd.brace_pulls(p,m) if folder.name!='Direct' else {}
    apexes={r['apex_node'] for r in rows if 'apex_node'in r}
    assert set(pull_map)<=apexes
    V=results['beam_V_kN'].max(axis=0)
    T=results['beam_T_kNm'].max(axis=0)
    local=np.zeros(len(rows)); both=np.zeros_like(local); cap=np.zeros_like(local)
    floor=np.zeros_like(local); residual=np.zeros_like(local); residual_both=np.zeros_like(local)
    count=0
    for span in rd.beam_zones(p,apexes):
        keys=span['zones']
        s=span['beam']
        length=span['end_m']-span['start_m']
        g,=a.gravity_shear([m[k]for k in span['segments']])
        simple=np.abs(g[:,:,2]-(g[-1,1,4]-g[0,0,4])/length).max(axis=1)
        start,end=(rows[index[s,k]]for k in ('START','END'))
        sway=1.4*max(float(start[k+'_resistance_kNm'])+float(end[z+'_resistance_kNm'])
                     for k,z in [('hog','sag'),('sag','hog')])/float(start['sway_m'])
        expected=pull_map.get(span.get('apex_node'))
        if expected is not None:
            count+=1
            left=span['apex_m']-span['start_m']-span['half_width_m'][0]
            right=length-sum(span['half_width_m'])-left
        for k in set(keys):
            i=index[s,k]
            r=rows[i]
            close(sway,r['sway_kN'])
            cap[i]=sway+simple[np.array(keys)==k].max()
            if span.get('apex_node')in apexes:floor[i]=simple.max()
            if expected is not None:
                both[i]=simple.max()+expected*max(left,right)/(left+right)
                arm=right if k=='START' else left if k=='END' else max(left,right)
                local[i]=simple.max()+expected*arm/(left+right)
                residual[i]=local[i]-floor[i]
                residual_both[i]=both[i]-floor[i]
    assert count==len(pull_map)
    for label,values in [('capacity_kN',cap),('pull_kN',local),('max_pull_kN',both),('floor',floor),('residual',residual),('residual_both',residual_both)]:
        entry=book.setdefault('recompute',{})
        entry[label]=np.maximum(entry.get(label,0.),values)
    width=np.array([float(r['width_mm'])for r in rows])
    depth=np.array([min(float(r['top_d_mm']),float(r['bottom_d_mm']))for r in rows])
    def stress(imbalance):
        return (1.05*np.maximum(np.maximum(V,cap),imbalance)+1600*T/width)*1000./(width*depth)
    shear=stress(local)
    upper=stress(both)
    assert (shear<=np.array([float(r['tau_MPa']) for r in rows])+1e-7).all()
    assert (upper<=np.array([float(r['max_pull_tau_MPa']) for r in rows])+1e-7).all()
    ratios=results['column_PM'].max(axis=0)
    flex=results['beam_flexure'].max(axis=0)
    peak=int(np.argmax(shear))
    side=int(np.argmax(ratios))
    row=rows[peak]
    col=cols[side]
    book.setdefault('individual',[]).append(dict(layout=name,branch=folder.name,apexes=count,
        zones=len(rows),columns=len(cols),flexure_max=float(flex.max()),
        flexure_over=int((flex>1).sum()),shear_MPa=float(shear.max()),
        shear_over=int((shear>4.).sum()),spans_over=len({r['beam'] for r,u in zip(rows,shear) if u>4.}),
        upper_MPa=float(upper.max()),upper_over=int((upper>4.).sum()),
        critical_beam=row['beam'],storey=row['storey'],zone=row['zone'],width_mm=row['width_mm'],depth_mm=row['depth_mm'],
        controlling_V=max({'analysis':V[peak],'capacity':cap[peak],'imbalance':local[peak]}.items(),key=lambda x:x[1])[0],
        analysis_kN=V[peak],capacity_kN=cap[peak],imbalance_kN=local[peak],T_kNm=T[peak],
        column_PM=float(ratios.max()),columns_over=int((ratios>1.).sum()),critical_column=col['column'],
        column_storey=col['storey'],status='LAYOUT_SCREEN_ONLY'))
    for k,field,live,ids,key,limit in [
        ('beam','equivalent_shear_MPa',shear,rows,'beam',4.),
        ('beam','beam_flexure',flex,rows,'beam',1.),
        ('column','column_PM',ratios,cols,'column',1.)]:
        for i in np.flatnonzero(live>limit):
            r=ids[i]
            book.setdefault('failures',[]).append(dict(layout=name,member=k,object_id=r[key],storey=r['storey'],
                zone=r.get('zone',''),quantity=field,value=float(live[i]),limit=limit,ratio=float(live[i])/limit))

def finish(book,folder):
    env=book['recompute']
    # A common cage is sized for maxima from separate layouts. Its imbalance
    # combines max gravity over all models with max CHS action over braced
    # models. Reproduce that envelope and separately report concurrent loads.
    checks=[]
    for tag,res in [('capacity_kN',None),('pull_kN','residual'),('max_pull_kN','residual_both')]:
        values=env[tag] if res is None else env['floor']+env[res]
        np.testing.assert_allclose(values,[float(r[tag]) for r in book['beam']],rtol=1e-8,atol=1e-7)
        assert (values>=env[tag]-1e-7).all()
        if res is None:continue
        for i in np.flatnonzero(values>0):
            row=book['beam'][i]
            checks.append(dict(beam=row['beam'],zone=row['zone'],storey=row['storey'],type=tag,
                maximum_floor_kN=env['floor'][i],maximum_CHS_reaction_kN=env[res][i],
                combined_envelope_kN=values[i],max_same_layout_kN=env[tag][i],
                extra_from_independent_maxima_kN=values[i]-env[tag][i]))
    if checks:write(folder/'ImbalanceEnvelope.csv',checks)
    write(folder/'ByLayout.csv',book['individual'])
    if book.get('failures'):write(folder/'LayoutFlags.csv',book['failures'])
