"""M0-only design comparison, no change to the domain, saved actions or shared bar schedule.
Use 750 or 800 as argument, from repository. Requires Level{width} and WidthReview.
"""
import inspect, sys, json
from collections import Counter
from pathlib import Path
if not __debug__:raise RuntimeError('Enable assertions')
w=int(sys.argv[1])
assert w in [750,800]
here=Path(__file__).resolve().parent
study=here.parents[1]/f'Level{w}'/f'U{w}'
frame=study.parent/'Frame'
assert sys.argv[2:] in ([],['standard'],['reserve'])
reserve_mode=sys.argv[2:]==['reserve']
standard=reserve_mode or sys.argv[2:]==['standard']
target=(here/'Reserve95' if reserve_mode else here/'Standard' if standard else here)/study.name
target.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(here.parent))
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
source=src.inputs(study.parent,w)[0]
assert source['layout']=='M0' and float(source['error_kN'])<1.e-7
p,a,place,adj=src.actions(study.parent,w,source)
assert not adj and len(p['diaphragms'])==25
assert f.receipt(study,'M0',p,source['model_sha256'])==source['config_sha256']
assert float(src.table(study.parent/'Build/Weights.csv')[0]['live_kN'])==46800
for cat,count,dims in [('BEAM',3300,(w/1000.,1.)),('COLUMN',450,(1.3,1.3))]:
    rows=[r for r in p['frames'] if r['category']==cat]
    assert len(rows)==count and {(r['physical_width_m'],r['physical_depth_m'])for r in rows}=={dims}
# Restore signed and wall channels for both FRAME25 cases as in frame_quarter._add.
pairs=[j for j,name in enumerate(a.names)if name.startswith('ESM_ULS_')]*2
assert len(pairs)==16 and len(a.signed)==25
a.wall_g=np.concatenate((a.wall_g,a.wall_g[pairs]))
a.wall_e=np.concatenate((a.wall_e,np.zeros_like(a.wall_e[pairs])))
a.signed+=[True]*16
a.plates=wall_steel_plates.of_piers(p,source['model_sha256'])
a.pulls=rd.brace_pulls(p,place)
ac,m=f.classify({'M0':cm.Part(p,a,place)},False)
f.share(ac,.30)
assert not ac.pulls and not ac.adjacent and len(ac.names)==len(ac.signed)==41
assert all(k.startswith('M0 ') for k in ac.names)
f.save(target/'Sources.csv',[source])
f.save(target/'Groups.csv',[dict(name=n,signed=s) for n,s in zip(ac.names,ac.signed)])
spans=list(rd.beam_zones(p,ac.pulls))
zones=sum(len(set(s['zones']))for s in spans)
assert len(spans)==750 and len({i for s in spans for i in s['segments']})==3300 and all('apex_m' not in s for s in spans)
print('Dimension, zones, action groups',w,zones,len(ac.names),flush=True)
# Adapt only the expected schedule size and the read-only quarter file location.
def specialize(func):
    body=inspect.getsource(func)
    assert body.count('1786')==1
    body=body.replace('1786',str(zones))
    if func is verify.verify:
        body=body.replace("len(sources)==7 and sum(int(r['folders'])for r in sources)==343","len(sources)==1 and sources[0]['layout']=='M0' and int(sources[0]['folders'])==49")
        body=body.replace("sha(root/(r['layout']+'_quarter.npz'))","sha(study.parent/'Frame'/(r['layout']+'_quarter.npz'))")
    ns=func.__globals__.copy()
    exec(compile(body,'M0/'+func.__name__+'.py','exec'),ns)
    return ns[func.__name__]
data=specialize(f.demands)(p,ac,m)
assert not any('apex' in t for t in data)
(target/'Demand.json').write_text(json.dumps(data,allow_nan=False),encoding='utf8')
if standard:
    # M0 has no outrigger. Retain the per-width track caps but use the
    # ordinary crossed beam arrangement, also at floors 12, 13 and 25.
    ref=direct.properties
    direct.properties=lambda q,i:(65*q['axis'],ref(q,i)[1])
    direct.WALL_F12=(65,130)
if reserve_mode:
    import reserve
    reserve.install(direct,rd,rc)
picks=direct.route(data,allow_exceedance=False)
assert len(picks)==750 and all(picks.values())
b=recheck.beams(p,ac,m,data,picks)
print('Beam checks',len(b),Counter(x['reason']for x in b),flush=True)
c,j=recheck.columns(p,ac,m,b)
print('Column checks',len(c),Counter(x['reason']for x in c),Counter(x['cage']for x in c),flush=True)
print('Joints',len(j),Counter((x['strong_column'],x['joint_shear'])for x in j),flush=True)
(target/'Recheck.json').write_text(json.dumps(rd._clean([b,c,j]),allow_nan=False),encoding='utf8')
assert all(r['brace_factor']==1 and not r.get('V_brace_pull_kN') for r in b)
assert all(r['case'].startswith('M0 ') for r in c)
specialize(verify.verify)(study,target)
