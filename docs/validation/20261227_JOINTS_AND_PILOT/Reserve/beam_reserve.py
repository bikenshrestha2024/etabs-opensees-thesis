"""Research sensitivity. [REF NBC105-2025 Annex A §4 and Annex B §6, project interpretation at 2a6a36e2]."""
import sys, json, hashlib, csv, time
from pathlib import Path
repo=Path.cwd()
sys.path.insert(0,str(repo))
from components.nbc105 import common_design as cm, reinforcement_design as rd, rc_section_design as rc
out=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve()
screen=json.loads(Path(sys.argv[2]).read_bytes())
assert root.name=='Common550_CHS406x20_P36' and screen['source']=='20261226_235303'
parts={}
receipts=[]
def save(name, rows):
    with (out/name).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
start=time.monotonic()
assert rd.BUCKLED_SHARE==0.54 and rd.MESH_SHEAR==1.02 and rd.MESH_MOMENT==1.005
for i in range(7):
    name=f'M{i}'
    h=screen['layouts'][name]
    path=root/name/'09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_235303/Reinforcement_Design.json'
    assert hashlib.sha256(path.read_bytes()).hexdigest()==h['design_sha256']
    assert hashlib.sha256((root/name/'OpenSees_Complete_Model_Data_V118.json').read_bytes()).hexdigest()==h['model_sha256']
    one=json.loads(path.read_bytes())
    if i==0: baseline=one
    assert one['beams']==baseline['beams']
    part,folders,q=cm._gather(root/name)
    parts[name]=part
    receipts.append(dict(layout=name,sha_model=h['model_sha256'],sha_design=h['design_sha256'],folders=len(folders),cases=len(part.actions.names),frame25_error_kN=q['force_error_kN'],brace_pull_locations=len(part.actions.pulls),beside_count=len(part.actions.adjacent),factors=' / '.join(f'{v:.6f}' for v in sorted(set(part.actions.adjacent.values())))))
    print(name,len(folders),len(part.actions.names),round(time.monotonic()-start,2),flush=True)
save('Source.csv',receipts)
payload=parts['M0'].payload
series='Scenarios'
variants=[]
def evaluate(tag,scale,capped=True,residual=.54):
    rd.MESH_MOMENT=scale
    rd.BUCKLED_SHARE=residual
    for p in parts.values():
        p.actions.pulls=rd.brace_pulls(p.payload,p.place)
        raw=rd.brace_factors(p.payload,p.actions,p.place)
        p.actions.adjacent=raw if capped else {k:rd.BRACE_NEIGHBOUR for k in raw}
    a,m=cm.combine(parts)
    b=rd.design_beams(payload,a,m)
    c,j=rd.design_columns(payload,a,m,b)
    clean=json.loads(json.dumps(rd._clean(dict(beams=b,columns=c,joints=j))))
    changed=cm.different_bars(dict(saved={k:baseline[k] for k in clean},trial=clean))
    peaks=dict(scenario=tag,moment_factor=scale,shear_factor=rd.MESH_SHEAR,residual=residual,yield_cap=capped,changed_zones=changed.get('beams',0),changed_cols=changed.get('columns',0),M_max=max(r['bending_use'] for r in b),M_raw=max(max(r['use_hogging'],r['use_sagging']) for r in b),V_max=max(r['hoops']['use'] for r in b),scwb_min=min(r['ratio'] for r in j if not r['roof']),column_peak=max(r['use'] for r in c),M_fail=sum(r['bending_use']>1 for r in b),V_fail=sum(bool(r['hoops']['reason']) for r in b),pull_fail=sum(r.get('brace_pull_use',0)>1 for r in b),beam_fail=sum(bool(r['reason']) or r['use']>1 for r in b),column_fail=sum(bool(r['reason']) or r['use']>1 for r in c),scwb_fail=sum(r['strong_column']=='FAIL' for r in j),joint_fail=sum(r['joint_shear']=='FAIL' for r in j),unlimited_beams=sum((r['full_rule_use'] or 0)>1 for r in b),unlimited_cols=sum((r['full_rule_use'] or 0)>1 for r in c))
    variants.append(peaks)
    save(series+'.csv',variants)
    print(tag,round(time.monotonic()-start,2),peaks,flush=True)
    if tag=='saved':
        assert not changed
        assert all(abs(r['use']-t['use'])<1.e-8 for k in ('beams','columns') for r,t in zip(baseline[k],clean[k],strict=True))
    (out/('calc_'+tag+'.json')).write_text(json.dumps(clean),encoding='utf8')
evaluate('saved',1.005)
evaluate('five',1.05)
evaluate('two',1.02)
evaluate('full',1.05,False)
evaluate('low',1.05,True,.30)

series='Extended'
variants=[]
rd.MESH_SHEAR=1.05
evaluate('strict',1.05,False)
evaluate('reserve',1.05,True)
evaluate('apex',1.05,True,.517)

series='Bounds'
variants=[]
# Only hypothetical cross-section capacity checks. Original forces and geometry model stay unchanged.
import copy
payload=copy.deepcopy(payload)
near=set()
for part in parts.values():
    for i,k in part.place.items():
        frame=part.payload['frames'][i]
        if k in part.actions.adjacent and frame['category']=='BEAM':
            near.add(frame['object'])
thin=[f for f in payload['frames'] if f['category']=='COLUMN' and abs(f['physical_width_m']-1.10)<1.e-6]
thick=[f for f in payload['frames'] if f['category']=='COLUMN' and abs(f['physical_width_m']-1.25)<1.e-6]
assert thin and thick and near
print('near',len(near),'columns',len(thin),len(thick),flush=True)
rd.MESH_SHEAR=1.05
for beam,small,big in [(850,1450,1550),(800,1400,1500),(850,1500,1600)]:
    for f in thin:f['physical_width_m']=f['physical_depth_m']=small/1000
    for f in thick:f['physical_width_m']=f['physical_depth_m']=big/1000
    for f in payload['frames']:
        if f['category']=='BEAM' and f['object'] in near:
            f['physical_width_m']=beam/1000
    evaluate(f'B{beam}C{small}_{big}',1.05,False,.30)

series='Uniform'
variants=[]
for beam,small,big in [(800,1450,1550),(850,1450,1550),(750,1450,1550)]:
    for f in thin:f['physical_width_m']=f['physical_depth_m']=small/1000
    for f in thick:f['physical_width_m']=f['physical_depth_m']=big/1000
    for f in payload['frames']:
        if f['category']=='BEAM' :
            f['physical_width_m']=beam/1000
    evaluate(f'U{beam}C{small}_{big}',1.05,False,.30)
