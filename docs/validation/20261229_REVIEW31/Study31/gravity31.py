"""Audit completed gravity stages and preserve the response at all 32 supports."""
import csv,json,hashlib,math,os,psutil
from pathlib import Path
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
here=Path(__file__).resolve().parent
trial=here.parent/'Study28/Preview50'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,rs):
 with (here/'Reports'/(name+'.csv')).open('w',newline='',encoding='utf8')as f:
  w=csv.DictWriter(f,fieldnames=list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs)
summary=[];reactions=[];paths=[];support_terms=[]
for name in ['M6']:
 root=trial/'Cases'/name
 g=root/'02_GRAVITY'
 m=read(trial/'Build'/('Built'+name+'.json'))
 st=read(next(root.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json')))
 assert all(next(j for j in st['jobs']if j['key']==key)['status']=='DONE'for key in ('GRAVITY','LOAD_PATH'))
 p,=g.rglob('Gravity_Result_V110.json');q,=g.rglob('Direct_OpenSees_Gravity_Summary.json')
 r,s=read(p),read(q)
 assert s['ok'] and s['support_case']=='PHYSICAL_32'and s['profile']=='GRAVITY_1.0D_1.0L'
 assert r['ok']and not r['added_wall_support_tags']and len(set(r['support_node_tags']))==len(r['reactions'])==32
 assert set(r['support_node_tags'])=={i['node_tag']for i in r['reactions']}
 assert m['model_sha256']==st['model_sha256']==r['model_input_sha256']['OpenSees_Complete_Model_Data_V118.json']
 assert m['config']==st['config_sha256']==r['model_input_sha256']['OpenSees_Complete_Model_Config_V118.json']
 for f,digest in r['model_input_sha256'].items():assert sha(root/f)==digest,f
 reactions.extend(dict(layout=name,**i)for i in r['reactions'])
 f,=root.rglob('Gravity_Load_Path.csv')
 def rows(p):
  with p.open(encoding='utf-8-sig')as stream:return list(csv.DictReader(stream))
 a=rows(f)
 assert len(a)==6 and all(i['status']=='PASS' and abs(float(i['applied_kN'])-float(i['supports_kN']))<1e-5 for i in a)
 assert abs(sum(float(i['applied_kN'])for i in a)-m['full_D_L_kN'])<1e-5
 transfer,=g.rglob('*_Floor_Load_Path.csv')
 by_source,=g.rglob('*_Load_Path_By_Source.csv')
 bucket=[r for r in rows(transfer)if r['joint']=='SUPPORT']
 assert len(bucket)==6 and abs(sum(float(i['Fz_kN'])for i in bucket))<.02
 assert abs(float(next(i for i in bucket if i['source']=='SUPPORT')['Fz_kN'])-m['full_D_L_kN'])<.01
 led=rows(by_source)
 for load in sorted({r['load_source']for r in led}):
  u=[r for r in led if r['load_source']==load and r['joint']=='SUPPORT']
  assert len(u)>1 and abs(sum(float(i['Fz_kN'])for i in u))<.02,(load,u)
 support_terms.extend(dict(layout=name,**i) for i in bucket)
 paths.extend(dict(layout=name,**i)for i in a)
 tot=math.fsum(i['rz_kN']for i in r['reactions'])
 assert abs(tot-m['full_D_L_kN'])<1e-5 and abs(tot-s['applied_downward_load_kN'])<1e-5
 summary.append(dict(layout=name,gravity_kN=m['full_D_L_kN'],vertical_kN=tot,residual_kN=tot-m['full_D_L_kN'],supports=32,table5_kN=m['active_Table5_kN'],design=s['engineering_acceptance'],model_sha256=m['model_sha256'],config_sha256=m['config'],native_sha256=sha(p),summary_sha256=sha(q),path_sha256=sha(f)))
 summary[-1].update(transfer_sha256=sha(transfer),by_source_sha256=sha(by_source))
 print(name,tot,tot-m['full_D_L_kN'],len(a))
save('M6SupportTerms',support_terms)
save('M6Gravity',summary);save('M6Supports',reactions);save('M6LoadPath',paths)
