"""U800 reinforcement reselect using pinned M0, M1, M3 and M5. Comparisons only."""
import json, sys
from types import ModuleType
from pathlib import Path
if not __debug__:raise RuntimeError('Enable assertions')
here=Path(__file__).resolve().parent
study=here.parents[1]/'Level800'/'U800'
frame=study.parent/'Frame'
sys.path.insert(0,str(here.parent))
import directions as src
labels=['M0','M1','M3','M5']
mesh,adjacency,route=sys.argv[1:]
assert mesh in ['105','100','native'] and adjacency in ['275','yield','plain'] and route in ['source','offset','compact']
moment,shear={'105':(1.05,1.05),'100':(1.,1.),'native':(1.005,1.02)}[mesh]
target=here/f'Mesh{mesh}_{adjacency}_{route}'
target.mkdir(parents=True,exist_ok=True)

def load(name):
    # Preserve source files. Vary explicit beam mesh multipliers in the selector and checker together.
    path=frame/(name+'.py')
    text=path.read_text(encoding='utf-8-sig')
    if name=='forces':
        assert text.count('1.05')==2
        text=text.replace('1.05',repr(moment))
    else:
        text=text.replace('1.05',repr(shear))
    text=text.replace('1786','zone_count')
    text=text.replace("len(sources)==7 and sum(int(r['folders'])for r in sources)==343",
        "[z['layout']for z in sources]==['M0','M1','M3','M5'] and sum(int(r['folders'])for r in sources)==196")
    text=text.replace("sha(root/(r['layout']+'_quarter.npz'))","sha(study.parent/'Frame'/(r['layout']+'_quarter.npz'))")
    mod=ModuleType(name)
    mod.__file__=str(path)
    sys.modules[name]=mod
    exec(compile(text,str(path),'exec'),mod.__dict__)
    mod.root=target
    return mod

f,design,direct,recheck,verify=map(load,['forces','design','direct','recheck','verify'])
from forces import rd,rc,cm,np
from components.nonlinear_time_history import wall_steel_plates
rd.FY=550.
rd.MESH_MOMENT=moment
rd.MESH_SHEAR=shear
rd.BUCKLED_SHARE=.30
assert rc.OVERSTRENGTH==1.4 and rc.STIRRUP_FY_LIMIT==415 and rc.table_20(45)==4
assert rd.BRACE_NEIGHBOUR==2.75 and rc.COLUMN_RATIOS[1]==.04 and rc.STEEL_FACTOR==.87
sources=[r for r in src.inputs(study.parent,800) if r['layout'] in labels]
assert [r['layout']for r in sources]==labels
parts={}
for source in sources:
    name=source['layout']
    assert float(source['error_kN'])<1.e-7
    p,a,place,adj=src.actions(study.parent,800,source)
    assert f.receipt(study,name,p,source['model_sha256'])==source['config_sha256']
    for cat,count,dims in [('BEAM',3300,(.8,1.)),('COLUMN',450,(1.3,1.3))]:
        rows=[r for r in p['frames'] if r['category']==cat]
        assert len(rows)==count and {(r['physical_width_m'],r['physical_depth_m'])for r in rows}=={dims}
    pairs=[j for j,n in enumerate(a.names)if n.startswith('ESM_ULS_')]*2
    assert len(pairs)==16 and len(a.signed)==25
    a.wall_g=np.concatenate((a.wall_g,a.wall_g[pairs]))
    a.wall_e=np.concatenate((a.wall_e,np.zeros_like(a.wall_e[pairs])))
    a.signed+=[True]*16
    a.plates=wall_steel_plates.of_piers(p,source['model_sha256'])
    a.pulls=rd.brace_pulls(p,place)
    parts[name]=cm.Part(p,a,place)
    print('Read',name,len(adj),'adjacent',len(a.pulls),'apexes',flush=True)

if adjacency=='plain':rd.brace_factors=lambda *args:{}
ac,m=f.classify(parts,adjacency=='yield')
f.share(ac,.30)
assert len(ac.names)==len(ac.signed)==41*len(labels)
p=parts['M0'].payload
f.save(target/'Sources.csv',sources)
spans=list(rd.beam_zones(p,ac.pulls))
f.zone_count=verify.zone_count=sum(len(set(s['zones']))for s in spans)
print('Zones, factors, mesh',f.zone_count,sorted(set(ac.adjacent.values())),moment,shear,flush=True)
data=f.demands(p,ac,m)
(target/'Demand.json').write_text(json.dumps(data,allow_nan=False),encoding='utf8')
if route!='source':direct.WALL_F12=(65,130)
if route=='compact':
    ref=direct.properties
    def alt(q,i):
        shift,tracks=ref(q,i)
        x,y=q['xy'][i]
        if round(q['z']/3.8) in (13,25) and x in (6.,18.) and y in (6.,12.):
            # 25 mm cover + 12 mm link to outer face, cross beam offset held at 65 mm.
            shift=65*(1-q['axis'])-4
        return shift,tracks
    direct.properties=alt
picks=direct.route(data)
assert len(picks)==750 and all(picks.values())
b=recheck.beams(p,ac,m,data,picks)
print('B',len(b),sum(bool(x['reason'])for x in b),flush=True)
c,j=recheck.columns(p,ac,m,b)
print('C',len(c),sum(bool(x['reason'])for x in c),flush=True)
(target/'Recheck.json').write_text(json.dumps(rd._clean([b,c,j]),allow_nan=False),encoding='utf8')
verify.verify(study,target)
