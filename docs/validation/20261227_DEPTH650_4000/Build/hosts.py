"""Map existing device assignments onto verified 3.8 m truss storeys, without archiving old force results as new."""
from pathlib import Path
import json,math,sys,csv
sys.path.insert(0,str(Path.cwd()))
from components.model import outrigger_layout as L,damper_hosts as dh,common_sections as CS
from components.inputs.output_contract import atomic_json
from components.shared.file_hashing import sha256_file as sha
m=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_bytes())
def prepare(name):
 p=m/'Cases'/name
 cfg=read(p/L.CONFIG)
 model=read(p/L.MODEL)
 mi,ci=sha(p/L.MODEL),sha(p/L.CONFIG)
 assert cfg['member_scope']['study']=='Depth650_4000' and 'connection_weights' not in cfg and model['config_sha256']==ci
 old=m.parent/'Level800/U800'/name
 parent=cfg['height_study']['parent']
 assert parent==sha(old/L.MODEL)
 ref=read(dh.review_path(old,parent))
 assert ref['identity']['model_sha256']==parent and ref['identity']['config_sha256']==sha(old/L.CONFIG)
 assert ref['layout']==name and ref['selected']==CS.DAMPER
 proposed=ref['proposed']
 steel={r['object'] for r in model['frames'] if r['category']=='BRACE' and r['properties'].get('round_m')!=[.4064,.02]}
 assert {x['source_frame'] for x in proposed}==steel and len(steel)==len(proposed)
 rows=[]
 for leg in proposed:
    a,b=[model['nodes'][str(leg[key])] for key in ('node_i','node_j')]
    assert leg['parameters']==CS.DAMPER and math.isclose(math.dist(a,b),math.hypot(3,3.8)) and math.isclose(abs(b[2]-a[2]),3.8) and max(a[2],b[2])==sum(cfg['storey_heights_mm'][:int(leg['storey'])])/1000,(leg,a,b)
    rows.append(dict(layout=name,model_sha256=mi,source=leg['source_frame'],storey=leg['storey'],bay=leg['bay'],i=leg['node_i'],j=leg['node_j'],length_m=math.dist(a,b),**leg['parameters']))
 review=dict(active=False,identity=dict(model_sha256=mi,config_sha256=ci,source_edb_sha256=None),layout=name,proposed=proposed,selected=CS.DAMPER,grid=[],sources={},archive='',scope='Verified truss axes on current model. Nominal device properties, no force qualification. Host mass reserve only. No parallel elastic brace.')
 path=dh.review_path(p,mi)
 path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists():assert read(path)==review
 else:atomic_json(path,review)
 assert set(dh.trial_hosts(p,mi,ci,cfg))==steel
 print(name,len(rows),'current damper leg assignments')
 return rows
if __name__=='__main__':
 rows=[]
 for name in sys.argv[1:]:rows+=prepare(name)
 with (m/'Build'/('Legs'+''.join(sys.argv[1:])+'.csv')).open('w',encoding='utf8',newline='')as f:
    w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
