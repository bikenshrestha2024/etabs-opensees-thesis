"""Resume only the isolated Taper17 analysis after the 40-mode M0 run.
Run from project root. Never writes to the production queue or engine.
"""
from pathlib import Path
import sys, json, hashlib
root=Path(__file__).resolve().parents[1]/'Taper17'
sys.path.insert(0,str(root/'Build'))
import study as s
assert root==s.root and __debug__
def replace(file,before,after):
    original=file.read_text(encoding='utf8')
    if after not in original:
        assert original.count(before)==1
        file.write_text(original.replace(before,after),encoding='utf8')
replace(root/'Engine/components/model/headless_stage_runs.py','"--modes", type=int, default=40','"--modes", type=int, default=48')
dual=root.parent/'Dual17/dual17.py'
replace(dual,'len(omega)==len(info)==40',"len(omega)==len(info)==(48 if 'Taper17' in root.parts else 40)")
replace(dual,"modal['returned_modes']==40","modal['returned_modes']==(48 if 'Taper17' in root.parts else 40)")
s.os.chdir(root/'Engine')
case=root/'Cases/M0'
done=s.base/'SolvedM0.json'
prior=case/'09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/20261228_222242_771221/Status.json'
def read(p):return json.loads(p.read_bytes())
if not done.exists():
    initial=read(prior)
    m=read(s.base/'BuiltM0.json')
    for p,key in [('Model_Data','model_sha256'),('Model_Config','config')]:
        assert hashlib.sha256((case/f'OpenSees_Complete_{p}_V118.json').read_bytes()).hexdigest()==m[key]
    assert initial['model_sha256']==m['model_sha256'] and initial['config_sha256']==m['config']
    assert [j['key'] for j in initial['jobs'] if j['status']!='DONE']==['MRSM_ULS']
    for kind in ['04_MODAL','05_MRSM']:
        for state in ['ULS','SLS']:
            src=case/kind/'RUNS'/state
            dst=root/'M0_first40'/kind/'RUNS'/state
            assert src.resolve().is_relative_to(root) and dst.resolve().is_relative_to(root) and not dst.exists()
            dst.parent.mkdir(parents=True,exist_ok=True)
            src.rename(dst)
    s.pause(1.9)
    assert s.call(['-m','components.model.run_all_checks',case,'--stages','MODAL','DRIFT','MRSM','--workers','1','--update-case-code'],root/'M0_retry48.log')
    fn=max(case.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json'),key=lambda p:p.stat().st_mtime)
    new=read(fn)
    assert new['model_sha256']==m['model_sha256'] and new['config_sha256']==m['config']
    merged={j['key']:j for st in [initial,new] for j in st['jobs']}
    assert len(merged)==13 and all(t['status']=='DONE'for t in merged.values())
    done.write_text(json.dumps(dict(new,jobs=list(merged.values()),combined_attempts=[prior.parent.name,fn.parent.name]),indent=2),encoding='utf8')
    for check in [[root.parent/'Dual17'/'quarter17.py',root,'M0'],[root.parent/'Cage17'/'check.py',root,'M0'],[dual,root]]:
        s.pause(1.9)
        if not s.call(check,root/'M0_review.log'):print('Check failed',check,flush=True)
s.run('solve','135624')
