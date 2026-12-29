from pathlib import Path
import json,csv,hashlib,os,sys,datetime as dt,collections
out=Path('../outputs')
import psutil,re
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
for key in ['MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[key]='1'
import shutil,subprocess,gzip,io,math
x=out/'Study34'; parent=out/'Study22/P36'; rev=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'); rep=rev/'REVIEW_34';dest=Path('docs/validation/20261229_REVIEW34')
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

z=out/'Study37'; st=out/'Study33'; pub=rev/'U55_AUDIT'; rep=rev/'REVIEW_36'
r37=rev/'REVIEW_37'; d37=Path('docs/validation/20261229_REVIEW37')
if not __debug__:raise RuntimeError("Enable assertions")

# Write to an isolated study folder. No solver imports or launch paths.
result=z/'Derived'
scope=[]; changes=[]; controls=[]
robust=rows(z/'Beam/RobustChecks.csv')
shift=rows(z/'Shifted/Zones.csv')
sides=rows(z/'RobustFit/Tables/Dimensions.csv')
target={r['beam']:r for r in sides}
assert set(target)=={'287','295','321','331'}
revmap={(r['layout'],r['beam']):r for r in rows(z/'Index/RevitMapping.csv')}
for layout in ['M'+str(i)for i in range(7)]:
    cage=st/'Cages'/layout/'FrameSections.json.gz'
    a=json.loads(gzip.decompress(cage.read_bytes()))
    assert a['layout']==layout and not a['approved'] and a['trial']=='F'
    beams=a['beams']
    assert len(beams)==1778
    keep={b['beam']:b for b in beams if b['zone']=='START'}
    flagged={b['beam']for b in beams if 4*b['depth_mm']>1000*min(b['clear_m'],b['sway_length_m'])+1e-5}
    assert len(flagged)==36 and not flagged&set(target)
    assert flagged=={r['beam']for r in shift if r['layout']==layout}
    assert len({r['beam']for r in robust if r['layout']==layout})==4
    scope.append(dict(layout=layout,zones=len(beams),span_over_beams=len(flagged),span_over_zones=sum(b['beam']in flagged for b in beams),wall_ends=len(target),source=sha(cage),scope='Trial F frame zones only'))
    for key in sorted(flagged|set(target),key=int):
        b=keep[key]; detail=key in target
        size,clear=(1168,4675) if detail else (1175,4700)
        assert b['depth_mm']==b['width_mm']==1250 and 4*size<=clear
        sub=[r for r in (robust if detail else shift) if r['beam']==key and r['layout']==layout]
        assert len(sub)==3
        ratio='maximum_no_side' if detail else 'max_use'
        g=max(sub,key=lambda r:float(r[ratio]))
        changes.append(dict(layout=layout,beam=key,level_m=b['z_m'],original_mm=1250,original_face_span_mm=round(1000*b['sway_length_m']),
            trial='R1168' if detail else 'Shift55',width_mm=size,depth_mm=size,assumed_clear_mm=clear,
            clear_less_4D_mm=clear-4*size,peak_section=g[ratio],zone=g['zone'],IFC_reference=revmap[layout,key]['global_id'],
            decision='HOLD',reason='Collector, anchorage and cyclic transfer' if detail else 'Joint routing, confinement and anchorage'))
    for method in ('Gravity','ESM SLS','ESM ULS','MRSM SLS','MRSM ULS'):
        for name,values,col in [('R1168',[r for r in rows(z/'Beam/ShortMethods.csv') if r['trial']=='R1168' and r['method']==method and r['layout']==layout],'flexure_no_side'),
                                ('Shift55',[r for r in shift if r['layout']==layout],'flex_'+method)]:
            g=max(values,key=lambda r:float(r[col]))
            controls.append(dict(layout=layout,trial=name,method=method,zone_count=len(values),beam=g['beam'],zone=g['zone'],peak_flexure=g[col],basis='Frozen forces. SLS uses strength denominator.',release='HELD'))
save(result/'SpanScope.csv',scope);save(result/'ReceiverOptions.csv',changes);save(result/'ReceiverMethods.csv',controls)
# M5 signed records around the missing peak. Preserve the original interaction formula.
adj=[]
for v in rows(z/'Sharing/M5Signed.csv'):
    if v['case']!='u55':continue
    n,m,V=map(float,[v['N_kN'],v['M_kNm'],v['plate_kN']])
    b=4000*abs(m)/6000
    for t,fy in [(36,345),(55,335),(55,345)]:
        s=.9*6*t*fy
        def score(vv):
            r=math.sqrt(s*s-3*vv*vv)
            return max(abs(vv)/(.6*s),(n/r)**2+b/r)
        adj.append(dict(record_s=v['record_s'],plate_mm=t,fy_MPa=fy,N_kN=n,M_kNm=m,V_kN=V,
            minimum_score_at_zero_shear=score(0),score_at_sample=score(V),
            minimum_fy_zero_shear=(b+math.hypot(b,2*n))/(2*.9*t*6),
            basis='P36 signed actions. Interaction comparison only.'))
save(result/'Adjacent.csv',adj)
el=rows(z/'Elastic/ElasticRatio.csv')
w=rows(z/'Sharing/M5.csv')[0]
total=float(w['total_kN']);reference=float(w['RC_limit_kN'])
parts=[]
for state in ('ULS','SLS'):
    s=[r for r in el if r['group']=='P2.1 S2 subset'and r['layout']=='M5'and r['state']==state]
    assert len(s)==6 and len({r['elastic_fraction']for r in s})==1
    f=float(s[0]['elastic_fraction'])
    parts.append(dict(state=state,RC_factor=s[0]['RC_factor'],pairs=sum(int(r['pairs'])for r in s),
        elastic_fraction=f,required_fraction=1-reference/total,RC_ratio_if_imposed=total*(1-f)/reference,
        total_limit_if_imposed_kN=reference/(1-f),required_ratio=(total-reference)/reference,
        elastic_ratio=s[0]['elastic_ratio'],basis='Illustrative stiffness comparison only. No dynamic inference.'))
save(result/'M5Compatibility.csv',parts)
print(len(changes),len(controls),len(adj),len(parts))
