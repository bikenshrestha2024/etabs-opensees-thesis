"""Run one frozen P36 layout and limit state in a new output folder."""
import sys, json, time
from pathlib import Path
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT))
from components.model.common_sections import CURRENT_STUDY
from components.response_spectrum.model_analysis import run_model_spectrum
here,study=map(Path,sys.argv[1:3])
m,state=sys.argv[3:]
assert study.name==CURRENT_STUDY and m in [f"M{i}" for i in range(7)] and state in ("SLS","ULS")
case=study/m
cfgs=list((case/'05_MRSM/RUNS'/state).rglob('MRSM_Config_V132.json'))
assert len(cfgs)==1
config=json.loads(cfgs[0].read_text('utf-8-sig'))
out=here/'Checked'/m/state
out.mkdir(exist_ok=False,parents=True)
assert config['share_modal_basis'] and config['support_case']=='PHYSICAL_32'
start=time.time()
res=run_model_spectrum(case,config,out)
print('finished',m,state,round(time.time()-start,3),max(r['modal_force_equilibrium_max_relevant_percent'] for r in res.values()),flush=True)
