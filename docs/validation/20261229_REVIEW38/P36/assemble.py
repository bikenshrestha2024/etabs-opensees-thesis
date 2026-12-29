"""Join the verified member index with the local run identities and M6 receiver bar states.
Run from the Study22/P36 staging folder after refresh.py.
"""
import csv,json
from pathlib import Path
from collections import Counter
import hashlib,sys
here=Path(__file__).resolve().parent
base=here.parents[1]/'Depth650_4000'
def load(p):return json.loads(p.read_bytes())
def read(p):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(name,rows):
 with (here/name).open('w',encoding='utf8',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
  w.writeheader();w.writerows(rows)
def key(v):return (v['layout'],v['earthquake'],v['direction'],int(v['part']),v['model_sha256'])
pub={}
for p in (base/'Build/Published').glob('window_*.json'):
 z=load(p);a=z['archive']
 k=z['layout'],a['event'],a['axis'],z['plan']['peak_part'],a['model']
 assert k not in pub
 pub[k]=z
raw=read(here/'Raw.csv')
keys=set(map(key,raw))
runs={}
for p in (base/'Cases/Nonlinear_Queue').glob('*/Status.json'):
 for j in load(p)['jobs']:
  if j['status']!='DONE' and (j.get("layout") not in ("M5","M6") or j.get("direction")!="YX" or j.get("pair")!="Chi-Chi" or j.get("status")!="RUNNING"):continue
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
for a in read(here/'M6_Loma_Prieta_Axial_replay.csv'):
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
save('Windows.csv',[runs[k]for k in sorted(keys)])
import math, gzip
sources={r['run']:r for r in read(here/'BeamSources.csv')}
allruns={v['run'] for v in runs.values()}
assert allruns<=sources.keys()
live={s['layout']:s['model_sha256'] for s in sources.values()}
assert len(live)==7 and all(live[r['layout']]==r['model_sha256'] for r in raw)
peaks={}; beams={}
with gzip.open(here/'BeamStrains.csv.gz','rt',encoding='utf-8-sig') as f:
 for v in csv.DictReader(f):
  if v['run'] not in allruns:continue
  assert math.isclose(float(v['yield_ratio']),abs(float(v['signed_peak_strain']))/float(v['yield_strain']),rel_tol=2e-6)
  k=v['run'],v['member']
  if k not in beams or float(v['yield_ratio'])>float(beams[k]['yield_ratio']):beams[k]=v
  if v['layout']=='M6' and v['earthquake']=='Loma Prieta':peaks[v['run'],v['element']]=v
save('BeamPeaks.csv',list(beams.values()))
def measured(row,v):
 row.update(ratio=v['yield_ratio'],demand=abs(float(v['signed_peak_strain'])),capacity=v['yield_strain'],unit='strain',time_s='',
  storey=v['storey'],object=f"{v['member']} / {v['element']} {v['end']}-{v['bar']}",
  basis='Absolute peak strain divided by Fy/E. Yield is a reference. Cyclic capacity and rotation need separate checks.',
  remark='Envelope only. Peak time unavailable.',status='REVIEW' if float(v['yield_ratio'])>1 else 'WITHIN',
  source='BeamStrains.csv.gz',role='Comparison')
for r in raw:
 r.update(method='NLTHA',state='ULS')
 if r['key']=='receiver_yield':
  v=peaks[r['run'],r['object'].split()[-1]]
  assert math.isclose(float(r['ratio']),float(v['yield_ratio']),rel_tol=1e-5),(r['ratio'],v['yield_ratio'])
  measured(r,v);r['check']='Receiver segment yield'
 if r['key']=='wall_bars_concrete':
  r.update(check='RC bars, extrapolation',remark='Above the RC stress ceiling the formula cannot size the wall. See the factored RC stress check.')
 if r['key']=='wall_shear':
  r.update(check='Total shear vs RC limit',remark='Composite demand divided by gross RC effective area. Check the load split and transfer.')
 if r['key']=='column_axial':r['basis']='Axial reference 0.40 fck Ag. Check concurrent axial load and both moments.'
for p in read(here/'BeamWindows.csv'):
 if p['run'] not in allruns:continue
 z=next(x.copy()for x in raw if x['run']==p['run'])
 z.update(member='Beam',key='beam_yield',check='All beams, first yield',time_source='')
 measured(z,p)
 raw.append(z)
for k in sorted({(r['run'],r['object'].split(' /')[0]) for r in raw if r['key']=='receiver_yield'}):
 run,beam=k
 z=next(x.copy()for x in raw if x['run']==run)
 z.update(member='Beam',key='receiver_span',check='Whole receiver beam yield',time_source='')
 measured(z,beams[k])
 raw.append(z)
for w in read(here/'WallM5.csv'):
 z=next(x.copy()for x in raw if x['run']==w['run'] and x['key']=='wall_shear')
 assert z['model_sha256']==w['model_sha256'] and math.isclose(float(z['ratio']),float(w['tau_ratio']))
 q=float(w['nearest_difference_RC_ratio'])
 z.update(key='shear_difference',check='Sample less plate vs RC',demand=abs(float(w['nearest_difference_kN'])),capacity=w['RC_screen_kN'],
  unit='kN',time_s=float(w['start_s'])+float(w['nearest_window_s']),time_source='WallSamples.csv',ratio=q,status='REVIEW' if q>1 else 'WITHIN',
  source='WallSamples.csv',basis='Gross RC comparison at the nearest saved sample to peak total shear.',remark='Simultaneous total minus plate. Force partition needs validation.')
 raw.append(z)
native=[]
for r in raw:
 if r['ratio']:
  assert math.isfinite(float(r['ratio'])) and float(r['ratio'])>=0
  if r['demand'] and r['capacity']:
   d=float(r['demand']); c=float(r['capacity'])
   if not math.isclose(abs(d)/c,float(r['ratio']),rel_tol=2e-5,abs_tol=1e-7):native.append((r['key'],d,c,r['ratio']))
assert not native,native[:4]
lin=read(here/'LinearChecks.csv')
assert len(set(x['layout'] for x in lin))==7
for x in lin:
 assert x['model_sha256']==live[x['layout']]
 name=x['method']; method='Frame 25%' if name.startswith('FRAME25') else name.split('_')[0]
 status={'PASS':'WITHIN','OVER':'OVER','REVIEW':'REVIEW','COMPARISON':'WITHIN'}[x['status']]
 role='Comparison' if x['status']in ('COMPARISON','REVIEW') else 'Screen'
 if method in ('ESM','MRSM') and name.endswith('_SLS'):
  role='Comparison'
  if status=='OVER':status='REVIEW'
 z=dict.fromkeys(raw[0],'')
 z.update({k:x[k]for k in ('layout','member','check','storey','object','ratio','source','model_sha256','remark')})
 z.update(status=status,method=method,state='SLS' if name.endswith('_SLS')else 'ULS',role=role,
          run=x['case'],key=name,basis=f"{x['n_members']} locations, {x['above_one']} above 1. {x['source']}.")
 if name.startswith('FRAME25'):z['check']+=(' P-Delta' if '_PD_' in name else ' first order')
 raw.append(z)
assert len({(r['layout'],r['run'],r['key'],r['member'],r['check'],r['object'])for r in raw})==len(raw)
save('MethodChecks.csv',raw)
print(len(keys),len(raw),Counter((r['method'],r['role'],r['status'])for r in raw))
