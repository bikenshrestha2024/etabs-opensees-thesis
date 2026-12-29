"""Offline review using the 40 frozen P36 windows and the seven archived Trial F models.
Run with the repository as cwd and the sibling outputs archive. No OpenSees import or dispatch.
"""
from pathlib import Path
import csv,json,os,sys,hashlib,collections
out=Path('../outputs')
import psutil,re
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
for key in ['MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[key]='1'
import shutil,subprocess,gzip,io,math
x=out/'Study36'; parent=out/'Study22/P36'; rev=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'); rep=rev/'REVIEW_36';dest=Path('docs/validation/20261229_REVIEW36')
def read(f):return json.loads(f.read_bytes())
def rows(f):
 with f.open(encoding='utf-8-sig',newline='') as z:return list(csv.DictReader(z))
def sha(f):
 with f.open('rb') as z:return hashlib.file_digest(z,'sha256').hexdigest()
def put(f,s):
 f.parent.mkdir(exist_ok=True,parents=True)
 b=s.encode('utf8')if isinstance(s,str) else s
 if not f.exists():
  with f.open('xb')as z:z.write(b)
 assert f.read_bytes()==b,f
def edit(f,a,b):
 t=f.read_text('utf8');assert a in t,a
 f.write_text(t.replace(a,b),encoding='utf8',newline='\n')
def save(f,a):
 g=io.StringIO();w=csv.DictWriter(g,fieldnames=list(a[0]),lineterminator='\n');w.writeheader();w.writerows(a);put(f,g.getvalue())

if not __debug__: raise RuntimeError('Assertions required')
st=out/'Study33'
u=out/'U55'
target=Path(sys.argv[1]) if len(sys.argv)>1 else u/'Members'
layouts=['M'+str(i) for i in range(7)]
def source(n):return rows(rep/(n+'.csv'))
def write(n,r):save(target/(n+'.csv'),r)
T=lambda v:round(v,6)
storeys=[T(i*4-0.2*(i>=13)-0.2*(i>=25))for i in range(1,26)]
plates=[];bms=[];cols=[];audit=[]
for row in source('AssignmentAudit'):
 L=row['layout']
 base=st/'TrialF/Cases'/L
 m=base/'OpenSees_Complete_Model_Data_V118.json'
 c=base/'OpenSees_Complete_Model_Config_V118.json'
 a=json.loads(gzip.decompress((st/'Cages'/L/'FrameSections.json.gz').read_bytes()))
 assert (sha(m),sha(c),a['schedule_sha256'])==(row['model_sha256'],row['config_sha256'],row['frame_schedule'])
 assert a['steel_fy_MPa']==550 and not a['approved']
 d=read(m); cfg=read(c)['core_trial']
 area=collections.defaultdict(float);levels={};thick={};non=set()
 for s in d['shells']:
  if s['category']!='SHEAR WALL':continue
  obj=s['object'];prop=s['properties']
  assert prop['thickness']==0.6
  if not prop.get('steel_plate_m'):
   non.add(obj);continue
  z=max(d['nodes'][str(k)][2] for k in s['nodes'])
  j=next(i for i,h in enumerate(storeys,1)if z<=h+1e-6)
  assert levels.setdefault(obj,j)==j
  t=round(1000*prop['steel_plate_m'],6)
  assert thick.setdefault(obj,t)==cfg['plate_by_object_mm'][obj]==t==([55,55,50,45,40][j-1] if j<=5 else 36)
  area[obj]+=s['area']
 assert len(non)==100 and len(area)==275 and set(area).isdisjoint(non)
 pset=[dict(object=o,storey=levels[o],top_m=storeys[levels[o]-1],area_m2=T(area[o]),gross_mm=600,taper_mm=thick[o],trial_mm=55,net_concrete_mm=545,steel_volume_m3=T(area[o]*.055),delta_vs_taper_m3=T(area[o]*(55-thick[o])*.001),delta_vs_P36_m3=T(area[o]*.019),status='UNSOLVED') for o in sorted(area,key=lambda o:(levels[o],int(o)))]
 bset=[dict(beam=b['beam'],zone=b['zone'],z_m=b['z_m'],width_mm=b['width_mm'],depth_mm=b['depth_mm'],top_n=b['top'][0],top_mm=b['top'][1],top_layers=b['top'][2],bottom_n=b['bottom'][0],bottom_mm=b['bottom'][1],bottom_layers=b['bottom'][2],side_n=b['side'][0],side_mm=b['side'][1],shift_mm=b['inward_mm'],**b['hoops'])for b in a['beams']]
 cset=[{k:b[k]for k in ('column','storey','x_m','y_m','size_mm','cage','bars','n36','n40','steel_ratio')}|b['hoops']for b in a['columns']]
 assert len(bset)==len(set((b['beam'],b['zone'])for b in bset))==1778 and len(cset)==len(set(b['column']for b in cset))==450
 if not plates:plates,bms,cols=pset,bset,cset
 assert plates==pset and bms==bset and cols==cset
 audit.append(dict(layout=L,original_model_sha256=sha(m),original_config_sha256=sha(c),frame_sha256=a['schedule_sha256'],beam_zones=len(bset),columns=len(cset),plated_objects=len(pset),excluded_couplings=len(non),changed=sum(b['taper_mm']!=55 for b in pset),release='HELD'))
assert len(audit)==7
for n,t in [('PlateObjects',plates),('BeamZones',bms),('ColumnCages',cols),('ModelIdentity',audit)]:write(n,t)
print('Volumes',*[T(sum(r[k]for r in plates)) for k in ('area_m2','steel_volume_m3','delta_vs_taper_m3','delta_vs_P36_m3')])
ends=[]
for r in source('WallEnds'):
 dia=int(r['dia_mm']);n=int(r['bars_per_face']);x=list(map(float,r['abs_offsets_mm'].split()))
 assert len(x)==n and float(r['width_mm'])==600 and int(r['template_cover_mm'])==40
 lo=27.5+dia/2;hi=260-dia/2
 nc=sum(v<lo for v in x);no=sum(v>hi for v in x)
 # One diameter of clear space is an optimistic geometry screen, excluding ties and aggregate requirements.
 fit=2*(1+math.floor((hi-lo)/(2*dia)))
 ends.append({k:r[k]for k in ('node','storey','beam','zone','receiver','pier_objects','bars_per_face','dia_mm','abs_offsets_mm')}|dict(plate_mm=55,clear_strip_mm=232.5,centre_min=lo,centre_max=hi,plate_clash=nc,cover_clash=no,within=n-nc-no,ideal_max=fit,excess_bars=max(0,n-fit),development='UNVERIFIED'))
write('WallEndFit',ends)
print('End fit',len(ends),sum(bool(r['plate_clash'])for r in ends),sum(bool(r['cover_clash'])for r in ends),sum(bool(r['excess_bars'])for r in ends))

def peak(rv,key):
 return max((r for r in rv if r[key]!=''),key=lambda r:float(r[key]),default={})
base=Path('docs/validation/20261227_DEPTH650_4000/QuickResults/Runs')
raw=[];members=['Beam','Column','Shear wall','Steel plate','Coupling beam','Brace','FVD']
prefix=dict(zip(('beam','column','wall','plate','coupling','brace','damper','drift'),members+['Storey']))
winds=rows(u/'Wall/Windows40.csv')
for w in winds:
 f,=base.glob('??_'+w['layout']+'_'+w['earthquake'].replace(' ','_')+'_'+w['direction']+'/Checks.csv')
 digest=sha(f)
 for r in rows(f):
  k=r['check']
  if not r['use']: continue
  assert math.isclose(float(r['use']),float(r['demand'])/float(r['limit']),rel_tol=.00001,abs_tol=.000001),r
  role='Screen' if r['counts']=='decides' else 'Comparison'
  if k=='wall_bars' and float(r['use'])>1:
   assert w['layout']=='M5' and w['earthquake']=='Gorkha'
   role='Duplicate RC fallback'
  raw.append({k:w[k] for k in ('layout','earthquake','direction','part','run')}|dict(family=prefix[k.split('_')[0]],role=role,source=f.as_posix(),digest=digest)|r)
assert len(set(r['run']for r in raw))==40
write('ArchivedChecks',raw)
dupl,=[r for r in raw if r['role']=='Duplicate RC fallback']
assert any(r['run']==dupl['run']and r['check']=='wall_bars_concrete'and r['use']==dupl['use'] for r in raw)
for key in ['beam_shear_torsion','column_shear','brace_shortening','coupling_turn','damper_force','damper_stroke','plate_shear','drift']:
 top=peak([r for r in raw if r['check']==key],'use');print(key,*[top[k] for k in ['use','layout','earthquake','direction','demand','limit','unit']])
actions=[r for r in source('MethodPeaks') if r['trial']=='F']
write('FMethods',actions)
fc=[r for r in source('FrameChecks') if r['trial']=='F']
write('FEnvelope',fc)
write('FLayouts',[r for r in source('FrameSummary') if r['trial']=='F'])
methods=['Gravity','ESM SLS','ESM ULS','MRSM SLS','MRSM ULS']
beams=[]
for w in winds:
 f=out/'Depth650_4000/Cases'/w['layout']/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/w['run']/'NONLINEAR_RC'/w['direction']/'Member_States.csv'
 obj=[r for r in rows(f)if r['category']=='BEAM']
 k=peak(obj,'yield_ratio')
 beams.append({i:w[i]for i in ('layout','earthquake','direction','run')}|dict(source_sha256=sha(f),segments=len(obj),at_yield=sum(float(r['yield_ratio'])>=1 for r in obj))|k)
expected={r['run']:float(r['yield_ratio'])for r in rows(out/'Study36/P36/BeamWindows.csv')}
assert len(expected)==39
assert all(math.isclose(float(r['yield_ratio']),expected[r['run']],rel_tol=.00001) for r in beams if r['run'] in expected)
write('BeamYield',beams)
print('Beam yield',min(float(r['yield_ratio'])for r in beams),max(float(r['yield_ratio'])for r in beams))
matrix=[];by_method=[]
for L in layouts:
 trial,=[r for r in source('TrialBuilds') if r['layout']==L]
 w,=[r for r in rows(u/'Wall/Layouts40.csv') if r['layout']==L]
 for member,why in zip(members,('Joint congestion and wall development','Demand redistribution and joint checks','Net concrete reference exceeded','Incomplete concurrent recovery and restraint','Shear, anchorage, hinge and rotation','Buckling, gussets and beam imbalance','Device ratings, stroke, force and energy')):
  na=(member=='Brace' and trial['CHS']=='0') or (member=='FVD' and trial['FVD']=='0')
  records=[r for r in raw if r['layout']==L and r['family']==member]
  sc=peak([r for r in records if r['role']=='Screen'],'use')
  co=peak([r for r in records if r['role']=='Comparison'],'use')
  if member=='Beam':
   co=dict(use=peak([r for r in beams if r['layout']==L],'yield_ratio')['yield_ratio'],check='strain / first yield')
  assert bool(sc)!=na
  z=peak([r for r in fc if r['layout']==L and r['member']==member],'ratio')
  res=dict(layout=L,member=member,P36_windows=len(set(r['run']for r in records)),P36_screen=sc.get('use',''),P36_key=sc.get('check',''),P36_location=' '.join(sc[k] for k in ('earthquake','direction','storey','member'))if sc else '',P36_reference=co.get('use',''),reference_key=co.get('check',''),Trial_F_fixed=z.get('ratio',''),F_key=z.get('check',''),U55_fixed=w['whole_345'] if member=='Shear wall'else w['sample_345']if member=='Steel plate'else '',U55_status='ABSENT' if na else 'HELD',reason='Not installed'if na else why)
  matrix.append(res)
  for method in methods+['NLTHA']:
   j=peak([r for r in actions if r['layout']==L and r['member']==member and r['method']==method],'ratio')
   v=sc.get('use','') if method=='NLTHA' else j.get('ratio','')
   by_method.append(dict(layout=L,member=member,method=method,source_model='P36' if method=='NLTHA'else 'Trial F on frozen Preview50 forces',source_ratio=v,source_check=sc.get('check','') if method=='NLTHA'else j.get('check',''),source_location=res['P36_location'] if method=='NLTHA' else j.get('location',''),source_status='ABSENT' if na else 'NO SPLIT'if not v else 'OVER' if float(v)>1 else 'WITHIN SCREEN',uniform55='ABSENT'if na else 'UNSOLVED'))
assert len(matrix)==49 and len(by_method)==294
write('Members',matrix);write('MethodStatus',by_method)
print('Archive rows',len(raw),'P36 screen maximums',[(m,peak([r for r in matrix if r['member']==m],'P36_screen')['P36_screen'])for m in members])
ds=[]
for row in rows(u/'Elastic/Tables/Settings.csv'):
 if row['state']=='ULS':
  v=max(float(row['MRSM_scaled_kN']),float(row['ESM_kN']))
  ds.append(dict(layout=row['layout'],axis=row['axis'],model='Preview50',reference_base_kN=v,frame_25pct_kN=.25*v,capacity='UNVERIFIED',U55='RECOMPUTE'))
assert len(ds)==14
write('DualFrame',ds)
