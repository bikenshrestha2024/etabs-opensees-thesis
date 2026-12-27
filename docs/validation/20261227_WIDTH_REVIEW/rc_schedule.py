"""Reselect shared RC schedules for unamplified analysis actions. Keep
1.4 sway, 1.05 numerics, isolated frame and full asymmetric brace mechanism.
The conditional steel-system comparison stays in Level{width}/Frame.
Usage from project root: python -B .../rc_schedule.py 800
"""
import sys, json, shutil, csv
from pathlib import Path
from collections import Counter
here=Path(__file__).resolve().parent
w=int(sys.argv[1])
assert w in (800,750) and __debug__
base=(here if (here/'Level800').is_dir() else here.parent)/f'Level{w}'
study=base/f'U{w}'
frame=base/'Frame'
option=sys.argv[2] if len(sys.argv)>2 else 'RC'
assert option in ('RC','Offset','YieldOffset')
target=here/option/study.name
target.mkdir(parents=True,exist_ok=True)
import directions as src
sys.path.insert(0,str(frame))
import forces as f, design, direct, recheck, verify
from forces import rd,rc,cm,np
from components.nonlinear_time_history import wall_steel_plates
for mod in (f,design,direct,recheck,verify):
    assert Path(mod.__file__).resolve().parent==frame
    mod.root=target
rd.FY=550.
rd.MESH_MOMENT=rd.MESH_SHEAR=1.05
assert rc.OVERSTRENGTH==1.4 and rc.STIRRUP_FY_LIMIT==415 and rc.table_20(45)==4
sources=src.inputs(base,w)
assert len(sources)==7 and rd.BRACE_NEIGHBOUR==2.75
parts={}
for source in sources:
    key=source['layout']
    p,a,place,adj=src.actions(base,w,source)
    assert f.receipt(study,key,p,source['model_sha256'])==source['config_sha256']
    shutil.copyfile(frame/(key+'_quarter.npz'),target/(key+'_quarter.npz'))
    pairs=[j for j,name in enumerate(a.names) if name.startswith('ESM_ULS_')]*2
    assert len(pairs)==16 and len(a.signed)==25
    a.wall_g=np.concatenate((a.wall_g,a.wall_g[pairs]))
    a.wall_e=np.concatenate((a.wall_e,np.zeros_like(a.wall_e[pairs])))
    a.signed+=[True]*16
    a.plates=wall_steel_plates.of_piers(p,source['model_sha256'])
    a.pulls=rd.brace_pulls(p,place)
    a.adjacent=rd.brace_factors(p,a,place) if option=='YieldOffset' else {k:1.0 for k in adj}
    parts[key]=cm.Part(p,a,place)
    print(key,len(adj),len(a.pulls),flush=True)
p=parts['M0'].payload
ac,m=cm.combine(parts)
if option!='YieldOffset':assert all(factor==1.0 for factor in ac.adjacent.values())
if option!='RC':direct.WALL_F12=(65,130)
f.share(ac,.30)
assert len(ac.names)==287
f.save(target/'Sources.csv',sources)
data=f.demands(p,ac,m)
(target/'Demand.json').write_text(json.dumps(data,allow_nan=False),encoding='utf8')
print('Rerouting',len(data),flush=True)
picks=direct.route(data)
assert len(picks)==750 and all(picks.values())
b=recheck.beams(p,ac,m,data,picks)
if option!='YieldOffset':assert all(row['brace_factor']==1 for row in b)
print('Beam checks',len(b),Counter(x['reason']for x in b),flush=True)
c,j=recheck.columns(p,ac,m,b)
print('Column checks',len(c),Counter(x['reason']for x in c),Counter(x['cage']for x in c),flush=True)
print('Joints',len(j),Counter((x['strong_column'],x['joint_shear'])for x in j),flush=True)
(target/'Recheck.json').write_text(json.dumps(rd._clean([b,c,j]),allow_nan=False),encoding='utf8')
verify.verify(study,target)
