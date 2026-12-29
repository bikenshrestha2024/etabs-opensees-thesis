"""Single-threaded builder and analysis queue, confined to the study folder."""
import sys,os,csv,time,hashlib,subprocess,shutil,json
from pathlib import Path
import psutil
os.environ["MKL_THREADING_LAYER"]="SEQUENTIAL"
base=Path(__file__).resolve().parent
root=base.parent
assert __debug__ and (Path.cwd()/'components/model/run_all_checks.py').is_file()
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
for key in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[key]='1'
os.environ['OPENSEES_LINTEL_FY_MPA']='550'
def pause(ram):
 while psutil.virtual_memory().available<ram*2**30 or shutil.disk_usage(root).free<12*2**30:
  print('Waiting for memory or storage',round(psutil.virtual_memory().available/2**30,2),flush=True)
  time.sleep(30)
def call(cmd,log):
 print(time.ctime(),cmd,flush=True)
 with log.open('ab') as f:
  ok=subprocess.run([sys.executable,'-B',*map(str,cmd)],stdout=f,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"IDLE_PRIORITY_CLASS",0)).returncode==0
 print(time.ctime(),log,ok,flush=True)
 return ok
def run(phase,nums):
 errs=[]
 for i in nums:
  name='M'+i;d=root/'Cases'/name;built=base/('Built'+name+'.json');done=base/('Solved'+name+'.json')
  if phase=='build':
   if built.exists():continue
   pause(1.25)
   if d.exists() or not call([base/'generate.py',name],root/(name+'_build.log')):errs.append(name)
  else:
   if done.exists():continue
   assert root.name=='Preview50' and not list(d.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json'))
   assert d.resolve().is_relative_to(root.resolve())
   os.chdir(root/'Engine')
   assert (Path.cwd()/'components/model/run_all_checks.py').is_file()
   if not built.exists():errs.append(name);continue
   m=json.loads(built.read_bytes())
   for p,key in [('Model_Data','model_sha256'),('Model_Config','config')]:
    assert hashlib.sha256((d/f'OpenSees_Complete_{p}_V118.json').read_bytes()).hexdigest()==m[key]
   register=Path('engineering/model_candidates/lintel_wall_objects.json')
   local=d/'OpenSees_Runtime_V118'/register
   if not local.exists():
    local.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(register,local)
   assert local.read_bytes()==register.read_bytes()
   pause(2.6)
   cmd=['-m','components.model.run_all_checks',d,'--stages','GRAVITY','IS_INITIAL','COMBINATIONS','RAYLEIGH','MODAL','DRIFT','MRSM','--workers','1','--update-case-code']
   if not call(cmd,root/(name+'_solve.log')):raise RuntimeError(name+" failed, check the stage log before continuing")
   fn=max(d.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json'),key=lambda p:p.stat().st_mtime)
   state=json.loads(fn.read_bytes());assert state['model_sha256']==m['model_sha256']
   assert len(state['jobs'])==13 and all(t['status']=='DONE' for t in state['jobs'])
   done.write_bytes(fn.read_bytes())
 if errs:raise RuntimeError(str(errs))
if __name__=='__main__':
 assert sys.argv[1]in ['build','solve'] and set(sys.argv[2])<=set('0123456')
 lock=base/'Review.lock'
 with lock.open('x') as file:file.write(str(os.getpid()))
 try:run(sys.argv[1],sys.argv[2])
 finally:lock.unlink()
