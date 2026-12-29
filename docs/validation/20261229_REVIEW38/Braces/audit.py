"""Read archived R37 P36 histories without importing a model builder or solver.
Usage from the repository: python audit.py <unused-destination> [--extend]
Requires numpy. Uses psutil on Windows. Input hierarchy as listed in README.
"""
from pathlib import Path
import csv,json,math,collections,gzip,psutil,os,hashlib
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else: os.nice(15)
repo=Path.cwd()
out=repo.parent/'outputs'
pub=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'
p=pub/'REVIEW_37';u=pub/'U55_AUDIT'
def read(a):return json.loads(a.read_bytes())
def rows(f):
 with f.open(encoding='utf-8-sig',newline='')as h:return list(csv.DictReader(h))


import sys,io
if not __debug__:raise RuntimeError('Enable assertions')
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
import numpy as np
work=Path(sys.argv[1]); work.mkdir(parents=True,exist_ok=True)
def save(name,data):
 with (work/(name+'.csv')).open('x',encoding='utf8',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
  w.writeheader();w.writerows(data)
def sha(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def near(a,b,tol=1e-5):
 assert math.isclose(float(a),float(b),rel_tol=1e-6,abs_tol=tol),(a,b)
def matrix(path):
 with path.open('rb')as f:
  names=f.readline().decode('utf-8-sig').strip().split(',')
  arr=np.loadtxt(f,delimiter=',')
 assert arr.shape[1]==len(set(names))==len(names) and np.isfinite(arr).all()
 return names,arr
def take(path,keys):
 with path.open('rb')as f:
  names=f.readline().decode('utf-8-sig').strip().split(',')
  idx=[names.index(k) for k in keys]
  arr=np.loadtxt(f,delimiter=',',usecols=idx)
 assert names[0]=='time_s' and np.isfinite(arr).all()
 return arr
basis=rows(u/'P36Brace.csv')
responses={r['run']:r for r in rows(p/'Response.csv')}
checks=rows(p/'ReviewChecks.csv')
clocks={r['run']:r for r in rows(u/'Sources40.csv')}
assert len(clocks)==len(responses)==40
legs=collections.defaultdict(dict)
for row in basis:
 if row['object']:legs[row['layout']][row['object']]=row
a=math.hypot(3,3.8)
vz=3.8/a; hx=3/a
receivers=[];traces=[];inputs=[];layout=[];members=[]
L=1000*a
A=math.pi*20*(406.4-20)
fy=345
yn=A*fy/1000
ref=1.25*yn*vz
def replay(k,x,row):
 length=1000*float(row['P36_face_length_m'])
 slender=length/float(row['radius_mm'])
 expected=1.1*fy
 fe=math.pi**2*200000/slender**2
 assert expected<=2.25*fe
 buck=length*expected*.658**(expected/fe)/200000
 y=length*expected/200000
 width=20.32/(.053*200000/expected)
 factor=.7*width**-1.7*(slender*math.sqrt(fy/200000))**.45
 return (max(0,-min(x)-buck)/(4.7*factor*buck),max(0,max(x)-y)/(2.8*factor*y),
          (max(0,max(x))+max(0,-min(x)))/(length*.0871*math.exp(-.05*20.32)))
entries=rows(p/'Windows.csv')
extra_tags=['M5_Chi-Chi_YX_ULS_1798545086156952400_28700','M6_Chi-Chi_YX_ULS_1798545638980872900_17552'] if '--extend'in sys.argv else []
for tag in extra_tags:
 key=tag[:2]; cf=out/'Depth650_4000/Cases'/key/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/tag
 cv=read(cf/'Completed.json')
 assert cv['status']=='NONLINEAR_RC_PROCESS_FINISHED' and cv['model_sha256']==next(iter(legs[key].values()))['P36_model_sha256']
 assert cv['event']=='Chi-Chi' and cv['orientation']=='YX' and cv['braces']=='BUCKLING' and cv['limit_state']=='ULS'
 sub=cf/'NONLINEAR_RC/YX'
 gate=read(sub/'Accepted_History_Completion_Gate.json')
 assert gate['status']=='TRUNCATED_DIAGNOSTIC' and gate['time_monotonic'] and gate['accepted_channels_finite']
 near(gate['achieved_time_s'],4)
 summary=read(sub/'Case_Summary.json')
 assert summary['model_sha256']==cv['model_sha256']
 clocks[tag]=dict(start_s=summary['record_start_s'],accepted_states=gate['accepted_states'])
 entries.append(dict(layout=key,earthquake='Chi-Chi',direction='YX',run=tag,archive_sha256=''))
for name in sorted(legs):
 objects=legs[name]; first=next(iter(objects.values()))
 fl=out/'Depth650_4000/Cases'/name
 filenames=[folder/name/'OpenSees_Complete_Model_Data_V118.json' for folder in (out/'Depth650_4000/Cases',out/'Study28/Preview50/Cases',out/'Study33/TrialF/Cases')]
 hashes=list(map(sha,filenames))
 assert hashes[0]==first['P36_model_sha256'] and hashes[-1]==first['F_model_sha256']
 assert hashes[1] in {r['model_sha256']for r in rows(p/'ElasticInputs.csv')if r['layout']==name}
 for idx,path in enumerate(filenames):
  doc=read(path);xyz=doc['nodes'];frames=doc['frames']
  steel={str(r['object']):r for r in frames if r['category']=='BRACE'}
  assert set(steel)>=set(objects)
  specs={}
  for k in objects:
   b=steel[k];prop=b['properties']
   assert b['hinged_brace'] and b['release_i']and b['release_j'] and b['brace_layout']=='Inverted V'
   assert prop['round_m']==[.4064,.02] and not prop.get('ribs_m')
   if idx:assert prop['chs_basis']=='CHS_IS800_PIN_V1'
   near(prop['A']*1e6,A);near(prop['E']/1e6,200 if idx else 210);near(prop['G'],prop['E']/2.6)
   lower,upper=sorted(b['nodes'],key=lambda n:xyz[str(n)][2])
   end1,end2=[xyz[str(n)]for n in (lower,upper)]
   ax=0 if end1[0]!=end2[0] else 1
   near(abs(end2[ax]-end1[ax]),3);near(end2[2]-end1[2],3.8);near(math.dist(end1,end2),a)
   specs[k]=(lower,upper,ax,1 if end2[ax]>end1[ax]else -1)
  if idx==0:refspec=specs
  else:assert specs==refspec
  if idx==2:
   beams=collections.defaultdict(set);cols={}
   for r in frames:
    if r['category']=='BEAM':
     for n in r['nodes']:beams[n].add(str(r['object']))
    if r['category']=='COLUMN':cols[min(r['nodes'],key=lambda n:xyz[str(n)][2])]=str(r['object'])
  del doc,frames
 groups=collections.defaultdict(list)
 for k,(lower,upper,ax,sign)in specs.items():groups[upper].append(k)
 assert len(groups)*2==len(specs)
 for n in groups:
  assert len(groups[n])==2 and len(beams[n])==1,(n,groups[n],beams[n])
  groups[n].sort(key=lambda k:-specs[k][-1])
  assert [specs[k][-1] for k in groups[n]]==[1,-1]
  assert len(set(specs[k][2] for k in groups[n]))==1
 layout.append(dict(layout=name,active=len(objects),replaced=len(steel)-len(objects),pairs=len(groups),
   P36_E_GPa=210,Preview50_E_GPa=200,F_E_GPa=200,P36=hashes[0],Preview50=hashes[1],TrialF=hashes[2]))
 for w in entries:
  if w['layout']!=name:continue
  tag=w['run'];d=fl/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/tag/'NONLINEAR_RC'/w['direction']
  assert sha(d/'Buckling_Braces.json')==first['P36_buckling_sha256']
  active=read(d/'Buckling_Braces.json')['braces']
  assert {r['source'] for r in active}==set(specs)
  for r in active:assert tuple(r['ends'])==specs[r['source']][:2]
  env={r['member']:r for r in rows(d/'Brace_Envelopes.csv')}
  assert set(env)==set(objects)
  peak={r['check']:r for r in checks if r['run']==tag and r['member']=='Brace'}
  names,b=matrix(d/'Brace_History.csv');time=b[:,0]
  steps=np.array([0.]+[float(j['time_s'])for j in rows(d/'Step_Performance.csv')])
  assert np.allclose(time,steps,atol=5.001e-6,rtol=0) and np.diff(time).min()>0 and len(time)==int(clocks[tag]['accepted_states'])
  start=float(clocks[tag]['start_s'])
  meta=dict(layout=name,motion=w['earthquake'],direction=w['direction'],run=tag)
  klist=sorted(objects,key=int)
  forces=b[:,[names.index(f'B{k}_N_kN')for k in klist]]; extension=b[:,[names.index(f'B{k}_extension_m')for k in klist]]*1000
  refs=np.max([replay(k,extension[:,j],objects[k]) for j,k in enumerate(klist)],axis=0)
  labels=('Post-buckling shortening','Post-yield extension','Deformation range')
  if tag in extra_tags:
   peak={label:{'ratio':val} for label,val in zip(labels,refs)}
  else:
   near(forces.max(),peak['Tension']['demand'],.1);near(-forces.min(),peak['Compression']['demand'],.1)
   for label,val in zip(labels,refs): near(peak[label]['ratio'],val,1e-4)
  for j,k in enumerate(klist):
   e=env[k];v=forces[:,j];x=extension[:,j]
   near(v.max(),e['N_max_kN'],.02);near(v.min(),e['N_min_kN'],.02)
   near(x.max(),1000*float(e['extension_max_m']),.0002);near(x.min(),1000*float(e['extension_min_m']),.0002)
   members.append(dict(**meta,storey=objects[k]['storey'],leg=k,max_N_kN=v.max(),min_N_kN=v.min(),max_ext_mm=x.max(),min_ext_mm=x.min(),
                 tension_over_yield=int(v.max()>yn),compression_over_ref=int(-v.min()>float(first['P36_model_buckling_reference_kN']))))
  ckeys=['time_s']+sorted({f"C{cols[specs[k][0]]}_S{objects[k]['storey']}_N_kN" for k in objects if specs[k][0]in cols})
  c=take(d/'Column_Axial_History.csv',ckeys)
  assert np.allclose(time,c[:,0],atol=1e-8,rtol=0)
  apex=[]
  for n,(ka,kb) in groups.items():
   va,vb=forces[:,klist.index(ka)],forces[:,klist.index(kb)]
   down=(va+vb)*vz
   side=(vb-va)*hx
   iv=int(np.argmax(np.abs(down)));ih=int(np.argmax(np.abs(side)))
   beam=next(iter(beams[n]));storey=objects[ka]['storey']
   row=dict(**meta,storey=storey,apex=n,beam=beam,axis='XY'[specs[ka][2]],left=ka,right=kb,
     max_down_kN=down.max(),min_down_kN=down.min(),Vabs_kN=abs(down[iv]),V_over_expected=abs(down[iv])/ref,V_record_s=time[iv]+start,
     Nleft_at_V=va[iv],Nright_at_V=vb[iv],H_at_V=side[iv],Habs_kN=abs(side[ih]),H_record_s=time[ih]+start,
     Nleft_at_H=va[ih],Nright_at_H=vb[ih],V_at_H=down[ih])
   for k,label in [(ka,'left'),(kb,'right')]:
    lower=specs[k][0];col=cols.get(lower)
    cor=c[:,ckeys.index(f"C{col}_S{storey}_N_kN")] if col else None
    row.update({label+'_base_node':lower,label+'_column':col,label+'_col_at_V_kN':cor[iv] if col else None,
                label+'_col_at_H_kN':cor[ih]if col else None,label+'_col_max_kN':cor.max()if col else None})
   apex.append(row)
  receivers.extend(apex)
  g=max(apex,key=lambda r:r['Vabs_kN']);h=max(apex,key=lambda r:r['Habs_kN'])
  traces.append(dict(**meta,states=len(time),legs=len(objects),N_max_kN=forces.max(),N_min_kN=forces.min(),shortening_ratio=peak['Post-buckling shortening']['ratio'],extension_ratio=peak['Post-yield extension']['ratio'],range_ref=peak['Deformation range']['ratio'],
        V_beam=g['beam'],Vabs_kN=g['Vabs_kN'],V_over_expected=g['V_over_expected'],H_beam=h['beam'],Habs_kN=h['Habs_kN']))
  inputs.append(dict(**meta,**({'completed':sha(d.parent.parent/'Completed.json')if tag in extra_tags else ''} if extra_tags else {}),archive=w['archive_sha256'],**{key.split('.')[0]:sha(d/key)for key in ['Step_Performance.csv','Brace_History.csv','Brace_Envelopes.csv','Column_Axial_History.csv','Buckling_Braces.json']}))
 print(name,len(receivers),flush=True)
assert len(traces)==28+len(extra_tags)
for name,data in [('Assignments',layout),('Windows',traces),('Pairs',receivers),('Legs',members),('Inputs',inputs)]:save(name,data)
print('max V',max(receivers,key=lambda r:r['Vabs_kN']))
print('max H',max(receivers,key=lambda r:r['Habs_kN']))

