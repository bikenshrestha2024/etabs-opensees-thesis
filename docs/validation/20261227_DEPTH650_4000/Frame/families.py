"""Audit direct and amplified member action envelopes on the actual stored cases and current common bars.

Signed ESM pairs keep their signs together. MRSM signs are independently bounded for
different force components. Values are per family, floor and taper zone of the selected
common schedule. Shear stresses here use frame actions only, excluding capacity shear
and brace force redistribution, which are checked in the schedule itself.
"""
import argparse
from itertools import product
from pathlib import Path
import json
import numpy as np
import forces as f
from forces import rd,rc
from design import CAGES,curve
from audit import read,write,HERE
from run import STUDY,configure
FAMILIES=('ULS_GRAVITY','ESM_ULS','MRSM_ULS','ESM_SLS','MRSM_SLS','FRAME25_ULS','FRAME25_PD_ULS')

def replay(layout,entry,folder):
    data=STUDY/layout/'OpenSees_Complete_Model_Data_V118.json'
    p=json.loads(data.read_bytes())
    digest=f.sha(data)
    assert digest==entry['model_sha256']==f.register(STUDY,layout)['model_sha256']
    assert f.receipt(STUDY,layout,p,digest)==entry['config_sha256']
    folders=rd.design_folders(STUDY/layout,digest)
    assert len(folders)==49
    actions=rd.Actions(folders)
    path=(folder.parent.parent/'Common' if folder.parent.name in ('Corner25','Detail') else folder.parent)/'Inputs'/(layout+'_quarter.npz')
    assert entry['quarter_sha256']==f.sha(path)
    place=rd.member_places(p,actions)
    omitted={str(x['object']) for x in p['frames']if x['category']=='BRACE'and 'round_m'not in x['properties']}
    f.checked_places(p,place,omitted)
    with np.load(path,allow_pickle=False)as ar:
        assert ar['model_sha256'].item()==digest and len(ar['case_names'])==16
        actions.frame_g=np.concatenate((actions.frame_g,ar['frame_g']))
        actions.frame_e=np.concatenate((actions.frame_e,ar['frame_e']))
        actions.names+=ar['case_names'].tolist()
        actions.signed+=[True]*16
    assert len(actions.names)==41 and len(actions.signed)==41
    assert [x['action'] for x in read(folder,'Actions')if x['action'].startswith(layout+' ')]==[layout+' '+k for k in actions.names]
    actions.adjacent={}
    if folder.name in ('AnnexB','YieldCap'):
        raw=rd.brace_factors(p,actions,place)
        actions.adjacent={i:2.75 for i in raw} if folder.name=='AnnexB' else raw
    return p,actions,place


def audit_beams(p,actions,place,rows):
    """Independent vectorized reproduction of project axial-free beam envelope. kN, kNm, MPa."""
    keys={(str(r['beam']),r['zone']):i for i,r in enumerate(rows)}
    assert len(keys)==len(rows)
    pos=[];step=[];zone=[];ends=[]
    for q in rd.beam_zones(p,{x['apex_node']:1 for x in rows if 'apex_node'in x}):
        for i,k in zip(q['segments'],q['zones'],strict=True):
            frame=p['frames'][i];length=frame['end']-frame['start']
            at0=q['half_width_m'][0] if i==q['segments'][0]else 0.
            at1=q['half_width_m'][1] if i==q['segments'][-1]else 0.
            key=keys[str(q['beam']),k]
            for t in (min(1.,(at0 or 0.)/length),max(0.,1-(at1 or 0.)/length)):
                pos.append(place[i]);step.append(t);zone.append(key)
    pos=np.asarray(pos);step=np.asarray(step);zone=np.asarray(zone)
    assert len(pos)==6600 and set(zone)==set(range(len(rows)))
    hog=np.array([float(r['hog_resistance_kNm'])for r in rows])[zone]
    sag=np.array([float(r['sag_resistance_kNm'])for r in rows])[zone]
    depth=np.array([min(float(r['top_d_mm']),float(r['bottom_d_mm']))for r in rows])
    width=np.array([float(r['width_mm']) for r in rows])
    full=np.array([float(r['depth_mm']) for r in rows])
    ratio=np.zeros((41,len(rows)))
    shear=np.zeros_like(ratio);torque=np.zeros_like(ratio)
    raised=np.array([actions.adjacent.get(i,1.) for i in pos])
    for ik,(g,e,signed)in enumerate(zip(actions.frame_g,actions.frame_e,actions.signed,strict=True)):
        g=g[pos];e=e[pos]
        def at(v):return v[:,0,:]*(1-step[:,None])+v[:,1,:]*step[:,None]
        assert max(np.abs(at(g)[:,0]).max(),np.abs(at(e)[:,0]).max())<1.e-8
        expected=at(g);earthquake=at(e)
        # §6.2 amplifies earthquake axial and flexural contributions separately.
        # Keep the base case as well because torsion can oppose bending.
        gain=(1.,raised) if actions.adjacent and actions.names[ik].startswith(('ESM_ULS_', 'MRSM_ULS_')) else (1.,)
        for direction,k in product((-1.,1.),gain):
            moment=(expected[:,4]+direction*k*earthquake[:,4])*1.05
            torque_abs=np.abs(expected[:,3]+direction*earthquake[:,3]) if signed else abs(expected[:,3])+abs(earthquake[:,3])
            dn=torque_abs*(1+full[zone]/width[zone])/1.7
            result=np.maximum((dn+moment)/hog,(dn-moment)/sag)
            np.maximum.at(ratio[ik],zone,result)
        envelope=np.abs(g)+np.abs(e)
        np.maximum.at(shear[ik],zone,envelope[:,:,2].max(axis=1))
        np.maximum.at(torque[ik],zone,envelope[:,:,3].max(axis=1))
    return dict(beam_flexure=ratio,beam_V_kN=shear,beam_T_kNm=torque,beam_direct_MPa=(1.05*shear+1600.*torque/width)/(width/1000.*depth))

from levels import H
def audit_columns(p,actions,place,cols):
    at=[place[int(r['segment'])]for r in cols]
    assert len(at)==len(set(at))==450
    for r,i in zip(cols,at,strict=True):
        assert str(actions.frames[i]['object'])==str(r['column'])
    g,e=actions.frame_g[:,at],actions.frame_e[:,at]
    ratio=np.zeros((41,len(cols)))
    gains=np.ones(ratio.shape)
    if actions.adjacent:
        gains[[case.startswith(('ESM_ULS_', 'MRSM_ULS_'))for case in actions.names]]=[actions.adjacent.get(i,1.) for i in at]
    for cage,height in product(CAGES,(3800,4000)):
        subset=np.array([i for i,r in enumerate(cols)if r['cage']==cage.name and H(r['storey'])==height])
        if not subset.size:continue
        c=curve(1300,cage,56,45,550)
        for signs,gain in product(product((-1.,1.),repeat=3),(None,gains) if actions.adjacent else (None,)):
            ii=np.arange(41)if len(set(signs))==1 else np.where(~np.asarray(actions.signed))[0]
            selection=np.ix_(ii,subset,[0,1],[0,4,5])
            scale=1. if gain is None else gain[np.ix_(ii,subset)][:,:,None,None]
            q=g[selection]+e[selection]*np.array(signs)*scale
            u=rc.column_use(cage,-q[...,0],q[...,1],q[...,2],size=1300,edge=56,fck=45,fy=550,height_mm=height,curve=c)
            where=np.ix_(ii,subset)
            ratio[where]=np.maximum(ratio[where],u.max(axis=2))
    envelope=abs(g)+abs(e)
    return dict(column_PM=ratio,column_V_kN=envelope[:,:,:,1:3].max(axis=(2,3)),column_T_kNm=envelope[:,:,:,3].max(axis=2))

def torsion(r):
    """Equivalent-shear sensitivity for square columns, using the rectangular-beam analogy.

    IS 456 §41.3 and §41.4.3 are applied by analogy only. T and V maxima need
    not be simultaneous. This supplementary bound does not design a P-M-M-T
    interaction surface, validate link anchorage, or change the direct ratios.
    """
    V=max(float(r[k]) for k in ('V_analysis_kN','V_capacity_kN'))
    T=float(r['T_kNm'])
    d=1300.-56.-float(r['largest_bar_mm'])/2.
    assert abs(V*1000./(1300*d)-float(r['stress_MPa']))<1.e-7
    assert float(r['stress_limit_MPa'])==4.
    equivalent=V+1.6*T/1.3
    tau=equivalent*1000./(1300*d)
    tc=float(r['concrete_MPa'])
    b1=2*d-1300.
    # conservatively check torsion on the two outer legs, serviceable only as a screen
    one_leg=rc.bar_area(float(r['hoop_mm']))/float(r['spacing_mm'])
    steel=float(r['legs'])*one_leg
    combined=T*1e6/(b1*b1*.87*415)+V*1000/(2.5*b1*.87*415)
    outer=T*1e6/(b1*b1*.87*415)
    required=max(.40*1300/(.87*415),(tau-tc)*1300/(.87*415),combined)
    return dict(column=r['column'],storey=r['storey'],screen='SUPPLEMENTARY_ONLY',
                V_max_kN=V,T_max_kNm=T,V_equiv_kN=equivalent,depth_mm=d,
                stress_MPa=r['stress_MPa'],stress_equiv_MPa=tau,stress_use=tau/4.,
                links_ratio=max(required/steel,outer/(2.*one_leg)),
                total_steel_ratio=required/steel,outer_legs_ratio=outer/(2.*one_leg))

def schedule(folder):
    refs=read(folder,'Sources')
    beam=read(folder,'Beams')
    column=read(folder,'Columns')
    keys=(('beam_flexure',beam,'flexure'),('beam_V_kN',beam,'analysis_kN'),('beam_T_kNm',beam,'T_kNm'),
          ('column_T_kNm',column,'T_kNm'),('column_PM',column,'bending_use'),('column_V_kN',column,'V_analysis_kN'))
    raw=json.loads((folder/'Recheck.json').read_bytes())[0]
    assert len(beam)==len(raw)
    for r,w in zip(beam,raw,strict=True):
        assert (r['beam'],r['zone'])==(w['beam'],w['zone'])
        if 'apex_node'in w:r['apex_node']=w['apex_node']
    return dict(refs={s['layout']:s for s in refs},beam=beam,column=column,checks=keys,
                names=[x['action']for x in read(folder,'Actions')],summary=[],maxima={})

def append_layout(book,name,p,a,m,folder):
    beam=book['beam']
    column=book['column']
    summary=book['summary']
    maxima=book['maxima']
    assert [v for v in book['names'] if v.startswith(name+' ')]==[name+' '+v for v in a.names]
    a.adjacent={}
    if folder.name in ('AnnexB','YieldCap'):
        raw=rd.brace_factors(p,a,m)
        a.adjacent={i:2.75 for i in raw} if folder.name=='AnnexB' else raw
    results=audit_beams(p,a,m,beam)|audit_columns(p,a,m,column)
    import by_layout
    by_layout.per_layout(book,name,p,a,m,folder,results)
    if folder.name=='AnnexB':
        import options
        options.observe(book.setdefault('options',{}),name,p,a,m,column)
    for k,x in results.items():
        assert np.isfinite(x).all()
        maxima[k]=np.maximum(maxima.get(k,0.),x.max(axis=0))
    famsizes=[]
    for fam in FAMILIES:
        rows=[k for k,v in enumerate(a.names) if v.startswith(fam)]
        famsizes.append(len(rows))
        rec=dict(layout=name,family=fam,action_sets=len(rows))
        for key,arr in results.items():
            i,j=np.unravel_index(arr[rows].argmax(),arr[rows].shape)
            member=column[j]if key.startswith('column')else beam[j]
            rec[key]=float(arr[rows[i],j])
            rec[key+'_id']=member.get('column',member.get('beam'))
            rec[key+'_storey']=member['storey']
            rec[key+'_zone']=member.get('zone','')
            rec[key+'_action']=a.names[rows[i]]
        summary.append(rec)
    assert famsizes==[1,8,8,4,4,8,8]
    print('Read',name,'41 action sets',flush=True)

def finalize(folder,book):
    keys=book['checks']
    maxima=book['maxima']
    summary=book['summary']
    column=book['column']
    beam=book['beam']
    for field,design,subkey in keys:
        target=np.array([float(v[subkey])for v in design])
        np.testing.assert_allclose(maxima[field],target,rtol=1.e-8,atol=1.e-7)
    import by_layout
    by_layout.finish(book,folder)
    if 'options'in book:
        import options
        options.report(folder,book['options'])
    write(folder/'LoadFamilies.csv',summary)
    write(folder/'ColumnTorsion.csv',[torsion(r) for r in column])
    print('Independent signed and spectral envelope match',len(beam),'zones, 450 columns',folder)


def analyze_many(folders):
    # Read each signed result just once. Match raw model, action and quarter-frame
    # hashes across reports before sharing in memory. Recompute the adjacency
    # map separately for each schedule, including the direct no-factor case.
    books={folder:schedule(folder)for folder in folders}
    for name in f.LAYOUTS:
        chosen=[folder for folder,v in books.items()if name in v['refs']]
        if not chosen:continue
        source=books[chosen[0]]['refs'][name]
        assert all(books[q]['refs'][name]==source for q in chosen)
        for folder in chosen:
            ref=HERE/'Common/Inputs' if folder.parent.name in ('Corner25','Detail') else folder.parent/'Inputs'
            assert f.sha(ref/(name+'_quarter.npz'))==source['quarter_sha256']
        p,a,m=replay(name,source,chosen[0])
        for folder in chosen:
            append_layout(books[folder],name,p,a,m,folder)
        del a,p,m
    for folder,book in books.items():
        finalize(folder,book)

def analyze(folder):
    analyze_many([folder])

if __name__=='__main__':
    configure()
    parser=argparse.ArgumentParser()
    parser.add_argument('branch',nargs='+',choices=['Base/Direct','Common/Direct','Corner25/DirectPull','Corner25/YieldCap','Common/AnnexB','Detail/AnnexB'])
    args=parser.parse_args()
    analyze_many([HERE/q for q in args.branch])
