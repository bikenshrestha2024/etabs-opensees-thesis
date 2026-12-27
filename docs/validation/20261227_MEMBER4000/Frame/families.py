"""Audit direct member action envelopes on the actual stored cases and current common bars.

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
    path=(folder.parent.parent/'Common' if folder.parent.name=='Corner25' else folder.parent)/'Inputs'/(layout+'_quarter.npz')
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
    ratio=np.zeros((41,len(rows)))
    shear=np.zeros_like(ratio);torque=np.zeros_like(ratio)
    for ik,(g,e,signed)in enumerate(zip(actions.frame_g,actions.frame_e,actions.signed,strict=True)):
        g=g[pos];e=e[pos]
        def at(v):return v[:,0,:]*(1-step[:,None])+v[:,1,:]*step[:,None]
        assert max(np.abs(at(g)[:,0]).max(),np.abs(at(e)[:,0]).max())<1.e-8
        expected=at(g);earthquake=at(e)
        for direction in (-1.,1.):
            moment=(expected[:,4]+direction*earthquake[:,4])*1.05
            torque_abs=np.abs(expected[:,3]+direction*earthquake[:,3]) if signed else abs(expected[:,3])+abs(earthquake[:,3])
            dn=torque_abs*(1+1050/800)/1.7
            result=np.maximum((dn+moment)/hog,(dn-moment)/sag)
            np.maximum.at(ratio[ik],zone,result)
        envelope=np.abs(g)+np.abs(e)
        np.maximum.at(shear[ik],zone,envelope[:,:,2].max(axis=1))
        np.maximum.at(torque[ik],zone,envelope[:,:,3].max(axis=1))
    return dict(beam_flexure=ratio,beam_V_kN=shear,beam_T_kNm=torque,beam_direct_MPa=(1.05*shear+2.*torque)/(.8*depth))

def audit_columns(p,actions,place,cols):
    at=[place[int(r['segment'])]for r in cols]
    assert len(at)==len(set(at))==450
    for r,i in zip(cols,at,strict=True):
        assert str(actions.frames[i]['object'])==str(r['column'])
    g,e=actions.frame_g[:,at],actions.frame_e[:,at]
    ratio=np.zeros((41,len(cols)))
    for cage in CAGES:
        subset=np.array([i for i,r in enumerate(cols)if r['cage']==cage.name])
        if not subset.size:continue
        c=curve(1300,cage,56,45,550)
        for signs in product((-1.,1.),repeat=3):
            ii=np.arange(41)if len(set(signs))==1 else np.where(~np.asarray(actions.signed))[0]
            selection=np.ix_(ii,subset,[0,1],[0,4,5])
            q=g[selection]+e[selection]*np.array(signs)
            u=rc.column_use(cage,-q[...,0],q[...,1],q[...,2],size=1300,edge=56,fck=45,fy=550,height_mm=4000,curve=c)
            where=np.ix_(ii,subset)
            ratio[where]=np.maximum(ratio[where],u.max(axis=2))
    envelope=abs(g)+abs(e)
    return dict(column_PM=ratio,column_V_kN=envelope[:,:,:,1:3].max(axis=(2,3)),column_T_kNm=envelope[:,:,:,3].max(axis=2))

def analyze(folder):
    refs=read(folder,'Sources')
    beam=read(folder,'Beams')
    column=read(folder,'Columns')
    keys=(('beam_flexure',beam,'flexure'),('beam_V_kN',beam,'analysis_kN'),('beam_T_kNm',beam,'T_kNm'),
          ('column_PM',column,'bending_use'),('column_V_kN',column,'V_analysis_kN'))
    raw=json.loads((folder/'Recheck.json').read_bytes())[0]
    assert len(beam)==len(raw)
    for r,w in zip(beam,raw,strict=True):
        assert (r['beam'],r['zone'])==(w['beam'],w['zone'])
        if 'apex_node'in w:r['apex_node']=w['apex_node']
    summary=[];maxima={}
    for source in refs:
        name=source['layout']
        p,a,m=replay(name,source,folder)
        results=audit_beams(p,a,m,beam)|audit_columns(p,a,m,column)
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
    for field,design,subkey in keys:
        target=np.array([float(v[subkey])for v in design])
        np.testing.assert_allclose(maxima[field],target,rtol=1.e-8,atol=1.e-7)
    write(folder/'LoadFamilies.csv',summary)
    print('Independent signed and spectral envelope match',len(beam),'zones, 450 columns',folder)

if __name__=='__main__':
    configure()
    parser=argparse.ArgumentParser()
    parser.add_argument('branch',choices=['Base/Direct','Common/Direct','Corner25/DirectPull'])
    args=parser.parse_args()
    analyze(HERE/args.branch)
