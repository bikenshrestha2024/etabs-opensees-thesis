"""Preview50 M5 ULS at the earlier P36 review cut. Keep signed and spectral cases separate."""
from pathlib import Path
import csv,json,hashlib,math,os,psutil
if not __debug__:raise RuntimeError("Assertions required")
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
h=Path(__file__).resolve().parent
fut=h.parent/'Study28/Preview50'
root=fut/'Cases/M5'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((fut/'Build/BuiltM5.json').read_bytes())
cases=[]
for method,folder,count in [('ESM','03_ESM',17),('MRSM','05_MRSM',16)]:
 paths=sorted((root/folder/'RUNS/LINEAR_FOUNDATION_ULS').rglob('Linear_Combination_Source.json'))
 assert len(paths)==count and len(set(map(sha,paths)))==1
 meta=json.loads(paths[0].read_bytes())
 assert meta['model_sha256']==m['model_sha256'] and meta['config_sha256']==m['config']
 assert meta['method']==method and meta['limit_state']=='ULS' and meta['wall_concrete']=='BESIDE_PLATE' and len(set(meta['physical_supports']))==32
 if method=='MRSM':
  mod=meta['modal']
  assert mod['modes']==mod['modes_recovered']==96 and min(mod['mass_percent'].values())>=90 and mod['highest_frequency_hz']<33
 print(method,len(paths))
 for p in paths:
  f=p.parent/'Native_Wall_Section_Actions.csv'
  with f.open(encoding='utf-8-sig')as stream:rows=list(csv.DictReader(stream))
  assert len(rows)==950 and len(set((r['member'],r['z_low_m'],r['z_high_m'],r['cut'])for r in rows))==950
  r,=[r for r in rows if r['member']=='Y12_Z4-8_X6-12'and r['cut']=='BOTTOM']
  assert float(r['z_low_m'])==4 and float(r['length_m'])==6 and float(r['thickness_m'])==.6
  check='CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT' if method=='MRSM'else 'CONCURRENT_SIGNED_STATIC_ACTIONS'
  assert r['scope']==check
  cases.append(dict(method=method if r['combination']!='ULS_GRAVITY' else 'Gravity',**r,model=m['model_sha256'],config=m['config'],source_sha256=sha(p),wall_sha256=sha(f),modes=96 if method=='MRSM'else '',UX=mod['mass_percent']['X']if method=='MRSM'else '',UY=mod['mass_percent']['Y']if method=='MRSM'else ''))
assert len(set(r['combination']for r in cases))==33
with (h/'Reports/M5PierActions.csv').open('w',encoding='utf8',newline='')as stream:
 w=csv.DictWriter(stream,fieldnames=cases[0],lineterminator='\n');w.writeheader();w.writerows(cases)
for k in ['Gravity','ESM','MRSM']:
 r=max((r for r in cases if r['method']==k),key=lambda r:abs(float(r['V_in_kN'])))
 print(k,r['combination'],r['V_in_kN'])
