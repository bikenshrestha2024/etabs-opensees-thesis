"""Join the verified member index with the local run identities and M6 receiver bar states.
Run from the parent of Depth650_4000, Member18 and Axial18 output folders.
"""
import csv,json
from pathlib import Path
from collections import Counter
import hashlib,sys
here=Path.cwd()
base=here/'Depth650_4000'
def load(p):return json.loads(p.read_bytes())
def read(p):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(name,rows):
 with (here/'Study18'/name).open('w',encoding='utf8',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
  w.writeheader();w.writerows(rows)
def key(v):return (v['layout'],v['earthquake'],v['direction'],int(v['part']),v['model_sha256'])
pub={}
for p in (base/'Build/Published').glob('window_*.json'):
 z=load(p);a=z['archive']
 k=z['layout'],a['event'],a['axis'],z['plan']['peak_part'],a['model']
 assert k not in pub
 pub[k]=z
raw=read(here/'Member18/MemberChecks.csv')
keys=set(map(key,raw))
runs={}
for p in (base/'Cases/Nonlinear_Queue').glob('*/Status.json'):
 for j in load(p)['jobs']:
  if j['status']!='DONE':continue
  with Path(j['log']).open('rb') as f:
   d,=[Path(x[9:].strip()) for x in f.read(50000).decode('utf-8',errors='replace').splitlines() if x.startswith('[OUTPUT] ')]
  card=load(d/'Inputs.json');plan=card['plan'];fin=load(d/'Completed.json')
  k=card['layout'],plan['event'],plan['orientation'],plan['peak_part'],card['model_sha256']
  if k not in keys:continue
  assert fin['status']=='NONLINEAR_RC_PROCESS_FINISHED' and fin['summary']['cases'][0]['status']=='COMPLETED_TRUNCATED_TRIAL'and card['model_sha256']==fin['model_sha256']
  assert plan['beam_axial']==.00001 and plan['limit_state']=='ULS'and plan['peak_window']
  if k in pub:assert pub[k]['plan']==plan
  assert k not in runs
  runs[k]=dict(layout=k[0],earthquake=k[1],direction=k[2],part=k[3],model_sha256=k[4],run=d.name,
   inputs_sha256=hashlib.sha256((d/'Inputs.json').read_bytes()).hexdigest(),
   archive_sha256=pub[k]['archive']['sha256']if k in pub else '',archive_url=pub[k]['archive']['url']if k in pub else '')
assert set(runs)==keys
for r in raw:
 k=key(r)
 if '/' not in r['source']:assert r['source']==runs[k]['run']
 r['run']=runs[k]['run']
for a in read(here/'Axial18/M6_Loma_Prieta_Axial_replay.csv'):
 (k,)= [k for k in runs if k[:4]==('M6','Loma Prieta',a['direction'],1)]
 ratio=float(a['native_bar_strain_to_yield'])
 assert ratio>=0
 r=dict(layout=k[0],earthquake=k[1],direction=k[2],part=k[3],member='Beam',check='Receiver bar yield',status='REVIEW' if ratio>1 else 'WITHIN',
    ratio=ratio,demand=ratio,capacity=1,unit='strain / yield',storey=a['level'],object=a['beam']+' / segment '+a['element'],time_s='',
    time_source='',remark='First yield is a reference. Check hinge rotation and strain capacity separately.',source='M6_Loma_Prieta_Axial_replay.csv',model_sha256=k[4],
    key='receiver_yield',role='Comparison',basis='Native all-step bar strain at the receiving beam. M6 Loma Prieta only.',run=runs[k]['run'])
 assert set(r)==set(raw[0]);raw.append(r)
for r in raw:
 if r['status']not in ['N/A','NO DATA']: assert (float(r['ratio'])>1)==(r['status']in('OVER','REVIEW')),r
for k in keys:assert len(set(r['member']for r in raw if key(r)==k))==7
save('MemberChecks.csv',raw)
save('Windows.csv',[runs[k]for k in sorted(keys)])
print(len(keys),len(raw),Counter((r['role'],r['status'])for r in raw))
