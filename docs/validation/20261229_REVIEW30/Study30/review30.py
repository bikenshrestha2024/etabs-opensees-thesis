from pathlib import Path
import os,sys,shutil,hashlib,json,csv,math
from collections import Counter
import psutil
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
repo=Path.cwd();out=repo.parent/'outputs';h=out/'Study30';x=out/'Study22';live=out/'Depth650_4000/Cases'
review28=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_28'
rows=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
readj=lambda p:json.loads(p.read_bytes())
ha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
if not __debug__:raise RuntimeError('Assertions required')
import io,gzip,struct
from components.ui.member_checks import _wall_display,_cut_note
def save(f,data):
 assert data
 buf=io.StringIO()
 wr=csv.DictWriter(buf,fieldnames=list(data[0]),lineterminator='\n')
 wr.writeheader();wr.writerows(data)
 f.write_bytes(buf.getvalue().encode())
report30=h/'Reports';proof=h/'Evidence'
for d in [report30,proof,proof/'Study30',proof/'Readback',proof/'Published']: d.mkdir(exist_ok=True)
for file in ['PlateCoincidence','WindowBounds','WallSensitivity','WallTrial','FloorBounds','WallSources','CutSources']:
 shutil.copy2(h/'WallStudy'/(file+'.csv'),report30/(file+'.csv'))
for file in ['AllStepBounds.json.gz','PlateSamples.json.gz']:shutil.copy2(h/'WallStudy'/file,proof/file)
for file in ['Windows','Cuts']:shutil.copy2(h/'Composite'/(file+'.csv'),report30/('Composite'+file+'.csv'))
for file in ['Decisions','Methods','Frame','SizeRegister','IFC','StudioViews','References','BraceSummary']:shutil.copy2(review28/(file+'.csv'),report30/(file+'.csv'))
for file in ['BeamWindows','Windows']:shutil.copy2(x/'P36'/(file+'.csv'),report30/(file+'.csv'))
cur=rows(x/'P36/MethodChecks.csv');prev=rows(review28/'MethodChecks.csv');wins=rows(report30/'Windows.csv')
assert len(wins)==33 and len(cur)==1609
old={w['run']for w in rows(review28/'Windows.csv')}
prior=[r for r in cur if r['run'] in old or r['method']!='NLTHA']
assert len(prior)==len(prev)
for i,j in zip(prior,prev):
 if i!=j:
  if i['source']!=j['source']:
   assert j['source']==i['run'] and i['source'].endswith('/Checks.csv') and (repo/i['source']).is_file()
   i['source']=j['source']
   assert i==j
   continue
  assert i['run'].startswith('M5_Gorkha_XY_')and {k for k in i if i[k]!=j[k]}<={'check','remark'}
  i.update(j)
cuts={r['run']:r for r in rows(report30/'CompositeWindows.csv')}
for r in cur:
 if r['key']=='wall_shear_pier' and r['run']not in old and r['method']=='NLTHA':
  note=_cut_note(r,cuts[r['run']]);assert note and 'does not match' not in note
  r['remark']=note+' '+r['remark']
save(report30/'MethodChecks.csv',cur)
shown=[_wall_display(r,cuts.get(r['run'])) for r in cur]
save(report30/'ReviewChecks.csv',shown)
print('tab',Counter((r['status'],r['role'])for r in shown if r['method']=='NLTHA'))
bad=[r for r in shown if r['status']=='OVER']
assert len(bad)==1 and math.isclose(float(bad[0]['ratio']),1.0518206367956968)
assert all('2.69147' not in r['ratio'] for r in shown)
devices=[];chi=[];hashes=[]
for w in wins:
 if w['earthquake']!='Chi-Chi':continue
 layout=w['layout']
 path=live/layout/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/w['run']/'NONLINEAR_RC/XY'
 s=readj(path/'Case_Summary.json')
 assert s['model_sha256']==w['model_sha256']and s['completion_gate']['accepted_channels_finite']
 steps=s['completion_gate']['accepted_states']
 sub=[a for a in shown if a['run']==w['run']]
 assert len({a['member'] for a in sub})==7
 r=dict(layout=layout,motion='Chi-Chi',direction='XY',start_s=s['record_start_s'],length_s=s['completion_gate']['achieved_time_s'],states=steps,drift_X=s['max_floor_edge_drift_X'],drift_Y=s['max_floor_edge_drift_Y'],roof_X=1000*s['peak_roof_UX_m'],roof_Y=1000*s['peak_roof_UY_m'],Vx=s['peak_base_shear_X_kN'],Vy=s['peak_base_shear_Y_kN'],screen=max(float(a['ratio'])for a in sub if a['role']=='Screen'),pier=cuts[w['run']]['screen_ratio'],devices=0,force_kN='',travel_mm='',work_kJ='',dashpot_kJ='',run=w['run'])
 if layout in ['M2','M4']:
  dd=rows(path/'Device_Demand_Summary.csv')
  assert len(dd)==len(set(p['element_tag']for p in dd))==20 and all(int(q['samples'])==steps for q in dd)
  for q in dd:
   devices.append(dict(layout=layout,**q,run=w['run']))
  r.update(devices=len(dd),force_kN=max(float(p['peak_force_kN'])for p in dd),travel_mm=max(float(p['peak_displacement_m'])for p in dd)*1000,work_kJ=sum(float(p['signed_force_displacement_work_kNm'])for p in dd),dashpot_kJ=sum(float(p['maxwell_dashpot_energy_estimate_kNm'])for p in dd))
  for k,v in [('damper_force','force_kN'),('damper_stroke','travel_mm')]:
   a,=[i for i in sub if i['key']==k];assert math.isclose(float(a['demand']),r[v]*1.15*1.3**0.4 if k=='damper_force'else r[v]*1.3+10,rel_tol=1e-6)
 chi.append(r)
 for key in ['Case_Summary.json','Device_Demand_Summary.csv','Wall_Pier_Section_Forces.json']:
  if (path/key).is_file():hashes.append(dict(run=w['run'],filename=key,sha256=ha(path/key)))
save(report30/'ChiChi.csv',chi);save(report30/'DeviceWork.csv',devices);save(proof/'InputHashes.csv',hashes)
print('M4',chi[-1])
print('relative M4 vs M3',[(k,round(100*(chi[-1][k]/chi[-2][k]-1),3)) for k in ['drift_X','drift_Y','roof_X','roof_Y','Vx','Vy']])
print('counts',Counter(r['status']for r in rows(report30/'CompositeCuts.csv')))
print([(r['layout'],r['method'],r['key'],r['status'])for r in shown if r['status']=='OVER'])
summary=rows(h/'Progress/Response.csv')
d=rows(report30/'ReviewChecks.csv')
for w in summary:
 g=[r for r in d if r['run']==w['run']]
 w['above_ref']=sum(r['status']=='REVIEW'for r in g)
 w['screen']=max(float(r['ratio'])for r in g if r['role']=='Screen')
 w['missing']=sum(r['status']=='NO DATA'for r in g)
assert sum(r['above_ref'] for r in summary)==306
with (report30/'Response.csv').open('w',encoding='utf8',newline='')as f:
 fcsv=csv.DictWriter(f,fieldnames=list(summary[0]),lineterminator='\n');fcsv.writeheader();fcsv.writerows(summary)
print([(r['layout'],r['screen'],r['above_ref'])for r in summary if r['motion']=='Chi-Chi'])
