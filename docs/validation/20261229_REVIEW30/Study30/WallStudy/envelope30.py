"""Recheck every recorded in-plane sample at two hypothetical steel strengths.
Uses the same signed P36 actions, so this cannot validate an altered structure.
"""
from pathlib import Path
import os,psutil
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
import csv,json,hashlib,math
import numpy as np
here=Path(__file__).resolve().parent
def read(f):
    with (here/(f+'.csv')).open(encoding='utf-8-sig')as file:return list(csv.DictReader(file))
root=here.parents[1]/'Depth650_4000/Cases'
archive=here.parents[1].parent/'kobe-y-drift-nltha-speed/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_28'
with (archive/'WallSensitivity.csv').open(encoding='utf-8-sig') as f:
    data=list(csv.DictReader(f))
base={r['run'] for r in data}
assert len(base)==25
rank={w['run']:i for i,w in enumerate(read('WallTrial')) if int(w['channels'])>=3}
assert base<rank.keys()
src=read('WallSources')
sections={(r['run'],r['pier']):r for r in read('WallRC')}
profiles={'fifth40':[55,55,45,45,40],'third50':[55,55,50,45,40],'thirdFourth50':[55,55,50,50,40]}
for w in read('WallTrial'):
    if int(w['channels'])<3:continue
    run=w['run']
    if run in base:continue
    folder=root/w['layout']/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/run/'NONLINEAR_RC'/w['direction']
    idx=json.loads((folder/'Member_History_Index.json').read_bytes())
    group,=[q for q in idx['groups'] if q['category']=='PIER']
    names=group['members']
    assert group['channels'][6:9]==['V_PLATE_kN','N_PLATE_kN','M_PLATE_kNm'] and len(names)==375
    path=folder/idx['data']
    rec,=[p for p in src if p['run']==run and Path(p['file']).name==path.name]
    assert path.stat().st_size==int(rec['bytes'])
    with path.open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==rec['sha256']
    matrix=np.memmap(path,mode='r',dtype='<f4').reshape(-1,idx['columns'])
    offsets=np.arange(len(names))*len(group['channels'])+group['first']+7
    V,N,M=[matrix[:,offsets+k].astype('d') for k in range(3)]
    assert np.all(np.diff(matrix[:,0])>0)
    rc=[sections[run,n.split('@')[0]]for n in names]
    L=np.array([float(r['width_mm'])for r in rc])
    levels=np.array([int(r['storey']) for r in rc])
    for profile,values in profiles.items():
        t=np.array(values+[36]*20)[levels-1]
        normal=N*1e3/(L*t)
        bending=abs(M)*4e6/(L**2*t)
        tau=abs(V)*1e3/(L*t)
        req=(bending+np.sqrt(bending**2+4*normal**2))/2
        minimum=np.maximum(np.hypot(req,math.sqrt(3)*tau),tau/.6)/.9
        for y in (345,335):
            reduced=np.sqrt(np.maximum((.9*y)**2-3*tau**2,1.e-9*(.9*y)**2))
            value=np.maximum((normal/reduced)**2+bending/reduced,tau/(.54*y))
            assert np.isfinite(value).all()
            assert np.all((value>1)==(minimum>y))
            i,j=np.unravel_index(value.argmax(),value.shape)
            if profile=='fifth40' and y==345:assert math.isclose(float(w['fifth40']),value[i,j],rel_tol=1e-9)
            data.append(dict(layout=w['layout'],motion=w['motion'],direction=w['direction'],
                profile=profile,mm=' / '.join(map(str,values)),assumed_MPa=y,peak=value[i,j],
                over_count=int((value.max(axis=0)>1).sum()),min_uniform_MPa=minimum.max(),storey=levels[j],
                cut=names[j],record_s=float(rec['start_s'])+float(matrix[i,0]),thickness_mm=t[j],width_mm=L[j],
                N_kN=N[i,j],M_kNm=M[i,j],V_kN=V[i,j],sample_rows=len(matrix),run=run))
    del matrix
assert len(data)==len({(r['run'],r['profile'],int(r['assumed_MPa'])) for r in data})==6*len(rank)
data.sort(key=lambda r:rank[r['run']])
with (here/'WallSensitivity.csv').open('w',encoding='utf8',newline='')as f:
    wr=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n');wr.writeheader();wr.writerows(data)
for profile in profiles:
    for y in (345,335):
        part=[r for r in data if r['profile']==profile and int(r['assumed_MPa'])==y]
        worst=max(part,key=lambda r:float(r['peak']))
        print(profile,y,worst['peak'],sum(int(r['over_count']) for r in part),worst['cut'],max(float(r['min_uniform_MPa'])for r in part))
