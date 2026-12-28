"""One direct, independently verified analysis per new case. Run at repo root."""
import concurrent.futures as futures
from pathlib import Path
import time,sys,os,json,subprocess,hashlib
from gravity import inspect,load_case,save
m=Path(__file__).resolve().parents[1]
os.environ['OPENSEES_LINTEL_FY_MPA']='550'
(m/'Done').mkdir(exist_ok=True)
stages='GRAVITY IS_INITIAL COMBINATIONS RAYLEIGH MODAL DRIFT MRSM'.split()
def run(i):
 name=f'M{i}'
 root=m/'Cases'/name
 log=m/f'Build{name}.log'
 if i in (2,4,6):
    for _ in range(180):
        if (m/'Build/SourceWeights.csv').exists():break
        time.sleep(3)
    else:raise RuntimeError('Missing device and weight checks')
    from components.model.common_sections import require_current
    require_current(root)
 for _ in range(360):
    if log.exists() and ('VERIFIED '+name+' ') in log.read_text(encoding='utf8',errors='replace'):break
    time.sleep(3)
 else:raise ValueError('Not assembled '+name)
 case=load_case(root)
 r=inspect(case)
 cfg=json.loads((root/'OpenSees_Complete_Model_Config_V118.json').read_bytes())
 assert cfg['beam_widths_mm']==json.loads((m/'ScreenWidths.json').read_bytes())
 assert cfg['beam_depths_mm']==json.loads((m/'Depths.json').read_bytes())
 del case
 assert r['layout']==name and r['plated_piers']==225
 save(m/f'Build/Source{name}.csv',[r])
 dst=m/'Done'/name
 if dst.exists():
    assert dst.read_text()==r['model_sha256']
    return
 cmd=[sys.executable,'-B','-m','components.model.run_all_checks',str(root),'--stages',*stages,'--workers','3','--update-case-code']
 print(name,'solving',flush=True)
 with (m/f'Solve{name}.log').open('wb')as f:
    subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
 status=json.loads(sorted(root.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json'))[-1].read_bytes())
 assert status['model_sha256']==r['model_sha256'] and len(status['jobs'])==13
 assert all(j['status']=='DONE'for j in status['jobs'])
 dst.write_text(r['model_sha256'])
 print(name,'complete',flush=True)
if __name__=='__main__':
 assert __debug__
 with futures.ThreadPoolExecutor(int(sys.argv[1]))as e:
    d={e.submit(run,int(i)):i for i in sys.argv[2:]}
    failed=[]
    for f in futures.as_completed(d):
        try:f.result()
        except Exception as err:
            import traceback
            traceback.print_exception(err)
            failed.append(d[f])
 if failed:raise SystemExit('Failed '+str(failed))
