"""Export the initial inputs and converged M0 gravity snapshot. Read candidate cases only."""
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import gzip,json,hashlib,os,sys,psutil
if os.name=='nt':psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
t=Path(__file__).resolve().parents[1]
out=t/'Evidence';out.mkdir(exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
read=lambda path:json.loads(path.read_bytes())
def bundle(name,files):
 dest=out/(name+'.zip')
 if dest.exists():raise FileExistsError(dest)
 h={}
 with ZipFile(dest,'x')as z:
  for n,p in sorted(files.items()):
   raw=p.read_bytes()
   blob=raw.replace(str(t.parent).encode().replace(b'\\',b'\\\\'),b'$OUTPUTS').replace(t.parent.as_posix().encode(),b'$OUTPUTS_FWD')
   assert b'Users'not in blob and b'@gmail'not in blob and b'C:\\\\'not in blob,n
   h[n]=dict(original_sha256=sha(raw),included_sha256=sha(blob),local_path_replaced=blob!=raw)
   z.writestr(ZipInfo(n),blob,compress_type=ZIP_DEFLATED,compresslevel=3)
  z.writestr(ZipInfo('Files.json'),json.dumps(h,indent=2,sort_keys=True))
 with ZipFile(dest)as z:
  for n in h:assert sha(z.read(n))==h[n]['included_sha256']
 print(dest.name,len(h),dest.stat().st_size,sha(dest.read_bytes()),flush=True)
if __name__=='__main__':
 for i in range(7):
  n='M'+str(i);r=read(t/'Build'/('Built'+n+'.json'));case=t/'Cases'/n
  model=case/'OpenSees_Complete_Model_Data_V118.json';cfg=case/'OpenSees_Complete_Model_Config_V118.json'
  assert sha(model.read_bytes())==r['model_sha256'] and sha(cfg.read_bytes())==r['config']
  f=t.parent/'Cage17'/n/'CandidateSections.json.gz'
  assert json.loads(gzip.decompress(f.read_bytes()))['model_sha256']==r['model_sha256']
  files={p.name:p for p in (model,cfg,f)}
  for p in case.glob('09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio/*/Inverted_V_Review.json'):
   if 'Runtime' not in str(p) and r['model_sha256'].encode() in p.read_bytes():files[p.name]=p
  assert ('Inverted_V_Review.json'in files)==bool(r['FVD'])
  bundle(n,files)
 case=t/'Cases/M0'
 stat=max(case.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json'))
 a=read(stat);assert a['model_sha256']==read(t/'Build/BuiltM0.json')['model_sha256']
 assert [x['key']for x in a['jobs'] if x['status']=='DONE'][:2]==['GRAVITY','LOAD_PATH']
 b=(stat.parent/'GRAVITY.log').read_text(encoding='utf8')
 p=Path(json.loads(b)['case_folder'])
 assert case in p.parents and len(list(p.glob('*_Member_Actions.csv')))==1
 files={q.relative_to(p).as_posix():q for q in p.rglob('*')if q.suffix in ['.csv','.npz','.json']}
 bundle('M0_gravity',files)
