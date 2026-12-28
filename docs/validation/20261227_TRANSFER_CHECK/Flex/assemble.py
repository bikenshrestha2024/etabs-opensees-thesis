"""Aggregate OpenSees diaphragm pairs and retain signed nodal evidence locally. [REF README.md]"""
from pathlib import Path
import csv, gzip, sys, hashlib
import numpy as np
root=Path(sys.argv[1])
out=Path(sys.argv[2])
out.mkdir(parents=True,exist_ok=True)
def _read(p):
    with p.open(encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def _save(name,rows):
    with (out/name).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def _review(name):
    loads=[];audit=[];checks=[];floors=[];files={}
    for i in range(7):
        layout=f'M{i}'
        folder=root/name/layout
        if name=='centre' and not folder.exists():folder=root/layout
        if name!='centre' and not folder.exists():folder=root/'ecc'/name/layout
        a=np.load(folder/'node_response.npz')
        tags,levels,xyz=a['tags'],a['levels'],a['xyz']
        assert len(tags)==len(set(tags))==9425 and len(np.unique(levels))==25
        fields=_read(folder/'forces.csv');steps=_read(folder/'steps.csv')
        assert len(fields)==50 and len(steps)==4
        for r in steps:
            audit.append(dict(layout=layout,position=name,**{k:v for k,v in r.items() if k not in ('layout','ecc')}))
        for r in fields:
            loads.append(dict(layout=layout,position=name,**{k:v for k,v in r.items() if k not in ('layout','ecc','width_m')}))
        for k,axis in enumerate('XY'):
            rigid=a['rigid'+axis];flex=a['flex'+axis]
            ur,uf=rigid[:,k],flex[:,k]
            assert (abs(ur)>1e-8).all() and np.all(ur*uf>0)
            ratio=abs(uf)/abs(ur)
            h=np.linalg.norm(flex,axis=1)/np.linalg.norm(rigid,axis=1)
            def _line(ids):
                idx=ids[ratio[ids].argmax()]
                low=ids[np.argmin(abs(ur[ids]))]
                return dict(layout=layout,axis=axis,position=name,nodes=len(ids),above_1p10=int(sum(ratio[ids]>1.1)),
                    peak_ratio=ratio[idx],node=tags[idx],level=levels[idx],x_m=xyz[idx,0],y_m=xyz[idx,1],
                    rigid_mm=ur[idx]*1000,flex_mm=uf[idx]*1000,min_abs_rigid_mm=abs(ur[low])*1000,min_node=tags[low],
                    min_level=levels[low],peak_norm_ratio=max(h[ids]),norm_above_1p10=int(sum(h[ids]>1.1)),
                    min_ratio=ratio[ids].min(),min_ratio_node=tags[ids[ratio[ids].argmin()]],
                    below_0p90=int(sum(ratio[ids]<.9)),absolute_change=max(abs(ratio[ids]-1)))
            checks.append(_line(np.arange(len(tags))))
            for level in range(1,26):
                floors.append(_line(np.where(levels==level)[0]))
            files[(layout,axis)]=(tags,levels,xyz,rigid,flex,ratio,h)
    return checks,floors,loads,audit,files

inputs=['components/model/assembly.py','components/nbc105/linear_foundation_combinations.py','components/model/story_mass_operator.py',
        'components/shared/shell_actions.py','components/nbc105/clause_06_equivalent_static.py','components/equivalent_static/code_basis.py',
        'components/modal/storey_mass_convention.py','components/model/support_case_contract.py',
        'components/nonlinear_time_history/wall_steel_plates.py','docs/validation/20261227_JOINTS_AND_PILOT/source.json']
_save('Inputs.csv',[dict(path=p,sha256_LF=hashlib.sha256(Path(p).read_bytes().replace(b'\\r\\n',b'\\n')).hexdigest()) for p in inputs])
names=sys.argv[3:] or ['centre','plus','minus']
sets=[_review(name) for name in names]
for n,p in enumerate(['Checks.csv','Floors.csv','Loads.csv','Equilibrium.csv']):
    rows=[r for group in sets for r in group[n]]
    _save(p,rows)
    if n==0:
        print(max(rows,key=lambda i:i['peak_ratio']),sum(r['above_1p10'] for r in rows),min(rows,key=lambda i:i['min_abs_rigid_mm']))
    if n==3:
        print('equilibrium',max(float(r['max_force_error_kN']) for r in rows),max(float(r['max_moment_error_kNm']) for r in rows))
if names==['centre','plus','minus']:
    consistency=[]
    for key in sets[0][4]:
        u,v,w=[case[4][key] for case in sets]
        assert all(np.array_equal(u[i],v[i]) and np.array_equal(u[i],w[i]) for i in range(3))
        checks=[np.max(abs(u[k]-(v[k]+w[k])/2)) for k in [3,4]]
        assert max(checks)<1e-7
        consistency.append(dict(layout=key[0],axis=key[1],mean_ecc_minus_centre_max_abs_rigid_m=checks[0],mean_ecc_minus_centre_max_abs_flexible_m=checks[1]))
    _save('Linearity.csv',consistency)
with gzip.open(out/'Nodes.csv.gz','wt',encoding='utf8',compresslevel=2,newline='') as f:
    w=csv.writer(f)
    w.writerow('layout axis position node level x_m y_m z_m rigid_x_m rigid_y_m flex_x_m flex_y_m ratio norm_ratio'.split())
    for name,s in zip(names,sets):
        for (layout,axis),(tags,levels,xyz,r,fl,q,h) in s[4].items():
            w.writerows((layout,axis,name,n,l,*x,*v,*a,b,c) for n,l,x,v,a,b,c in zip(tags,levels,xyz,r,fl,q,h))
