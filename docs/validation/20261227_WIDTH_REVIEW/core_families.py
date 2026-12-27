"""Trace each configuration without active FVDs to the two piers bounding each opening.
Run in the project root. Read-only on all solver files. See System.md.
"""
from pathlib import Path
from collections import defaultdict,Counter
import csv,json,math,sys
import numpy as np
from verify import root,base,read,near,sha
sys.path.insert(0,str(Path.cwd()))
from components.nbc105 import reinforcement_design as rd
from components.nbc105.linear_foundation_combinations import WALL_ACTIONS
from components.nbc105.linear_combination_schedule import FOUNDATION_RECEIPT

def write(key,rows):
    with (root/(key+'.csv')).open('w',encoding='utf8',newline='')as f:
        c=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        c.writeheader()
        c.writerows(rows)

def check(w,name,targets):
    t=base/f'Level{w}'/f'U{w}'/name
    def data(key):return [r for r in read(w,key) if r['layout']==name]
    h=data('Build/Weights')[0]['model_sha256']
    assert sha(t/'OpenSees_Complete_Model_Data_V118.json')==h
    folders=rd.design_folders(t,h)
    reg={r['case']:r for r in data('Plate/Sources')}
    assert len(folders)==len(reg)==49
    for case,path in folders.items():
        assert reg[case]['wall_sha256']==sha(path/WALL_ACTIONS)
        j=json.loads((path/FOUNDATION_RECEIPT).read_bytes())
        assert j['coupling_beam_basis']=='TBI' and j['wall_concrete']=='BESIDE_PLATE'
        assert j['model_sha256']==h and len(j['physical_supports'])==32
    A=rd.Actions(folders)
    assert len(A.names)==25 and A.wall_g.shape==(25,475,2,6)
    header={r['beam']:r for r in data('Plate/Headers')}
    stud={r['pier']:r for r in data('Plate/Exchange')}
    contact={r['pier']:r for r in data('Plate/Contact')}
    keys={}
    cuts=defaultdict(list)
    for i,item in enumerate(A.walls):
        k=item['member']
        if item['kind']=='PIER':
            axis,band,x=k.split('_')
            floor=1+round(float(band[1:].split('-')[0])/3.8)
            keys[axis,x,floor]=k
            cuts[k].append(i)
    assert len(keys)==225 and len(header)==100 and len(stud)==len(contact)==225
    ident=dict(width_mm=w,layout=name,model_sha256=h)
    # Keep signs for static actions. Spectrum component maxima have no common time.
    def families():
        for method in ('ULS_GRAVITY','ESM_ULS','MRSM_ULS','ESM_SLS','MRSM_SLS'):
            ix=[i for i,case in enumerate(A.names) if case.startswith(method)]
            if method.startswith('ESM'):
                total=np.concatenate([A.wall_g[ix]+sign*A.wall_e[ix] for sign in (1,-1)])
                cases=[A.names[i].replace('_PM_',sign) for sign in ('_POS_','_NEG_') for i in ix]
            else:
                total=abs(A.wall_g[ix])+abs(A.wall_e[ix])
                cases=[A.names[i]for i in ix]
            yield method,cases,total
        yield 'RETAINED',A.names,abs(A.wall_g)+abs(A.wall_e)
    for family,cases,F in families():
        scope='SIGNED_STATIC' if family.startswith('ESM') else ('GRAVITY_MAGNITUDES' if family=='ULS_GRAVITY' else 'COMPONENT_BOUNDS')
        mags=abs(F)
        pd={}
        for k,index in cuts.items():
            vk=mags[:,index,:,1].max()
            r=stud[k]
            ratio=vk/float(r['V_kN'])
            if family=='RETAINED':near(ratio,1)
            pd[k]=(vk,ratio*float(r['shear_use']),ratio*float(contact[k]['effective_50pct_use']))
        hd={}
        for i,item in enumerate(A.walls):
            if item['kind']!='COUPLING_BEAM':continue
            beam=item['member']
            r=header[beam]
            floor=int(r['floor'])
            axis,band,gap=beam.split('_')
            adj=[keys[axis,x,floor]for x in {'gap8-10':('X6-8','X10-14'),'gap14-16':('X10-14','X16-18')}[gap]]
            assert all(len(cuts[k])==2 for k in adj)
            eq,n=rd.diagonal_forces(mags[:,i],float(item['length_m']))
            use=rd.rc.diagonal_steel_mm2(eq,n,fy=550,angle_deg=float(r['angle_deg']))/float(r['As_mm2'])
            ic,face=np.unravel_index(use.argmax(),use.shape)
            hd[beam]=use[ic,face]
            if family=='RETAINED':near(hd[beam],r['use'])
            q=F[ic,i,face]
            k=adj[face]
            # cut across the adjacent pier at the lower and upper bounds of the header band
            row=next(j for j in cuts[k] if abs(float(A.walls[j]['z_high_m'])-floor*3.8)<1.e-5)
            v=F[ic,row]
            contact_factor=float(contact[k]['effective_50pct_use'])/float(contact[k]['V_kN'])
            targets['Junctions'].append(dict(**ident,family=family,scope=scope,storey=floor,beam=beam,case=cases[ic],
                end=('LEFT','RIGHT')[face],adjacent_pier=k,beam_N_kN=q[0],beam_V_kN=q[1],beam_M_kNm=q[4],
                diagonal_use=hd[beam],pier_bottom_N_kN=v[0,0],pier_top_N_kN=v[1,0],pier_bottom_V_kN=v[0,1],
                pier_top_V_kN=v[1,1],pier_bottom_M_kNm=v[0,4],pier_top_M_kNm=v[1,4],
                contact_50pct_band=max(abs(v[:,1]))*contact_factor))
        assert len(hd)==100
        k=max(hd,key=hd.get)
        cp=max(pd,key=lambda x:pd[x][2])
        targets['CoreFamilies'].append(dict(**ident,family=family,scope=scope,beam=k,diagonal_use=hd[k],
            diagonal_over=sum(v>1 for v in hd.values()),peak_V_kN=max(v[0] for v in pd.values()),
            shank_use=max(v[1]for v in pd.values()),contact_pier=cp,contact_50pct=pd[cp][2],
            contact_over=sum(v[2]>1 for v in pd.values())))
    print(w,name,[(r['family'],r['diagonal_over'],round(r['diagonal_use'],4),round(r['contact_50pct'],4)) for r in targets['CoreFamilies'][-6:]],flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    initial=defaultdict(list)
    for layout in ['M0','M1','M3','M5']:
        for width in [750,800]:
            check(width,layout,initial)
            for k,rows in initial.items():write(k,rows)
    assert len(initial['Junctions'])==4800 and len(initial['CoreFamilies'])==48
