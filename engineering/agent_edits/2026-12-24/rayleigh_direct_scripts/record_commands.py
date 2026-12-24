"""Save the OpenSeesPy commands of one layout, 32 supports.

    python record_commands.py <layout folder> <ULS|SLS> <record.json>

The record holds private model data. Keep it out of Git.
"""
import json,os,sys,time
from pathlib import Path
from tempfile import TemporaryDirectory
import openseespy.opensees as ops
from components.model.assembly import build_complete_model
from components.model.damper_hosts import hosts_for_case
from components.model.support_case_contract import solver_reaction_support_tags
from components.nonlinear_time_history.source_model_handoff import source_file_fingerprints, stage_existing_model_sources
from components.ui.opensees_studio_case import load_case
from components.nbc105.linear_foundation_combinations import _site_inputs
from components.model.run_all_checks import study_site_values
root,state,out=sys.argv[1:4]; t=time.time(); case=load_case(root); calls=[]
names=('model','node','fix','mass','element','section','nDMaterial','uniaxialMaterial','geomTransf','rigidDiaphragm','equalDOF','rigidLink','remove','beamIntegration')
plain=lambda v: v.item() if hasattr(v,'item') else v
def wrap(name,f):
    def g(*a):
        calls.append([name,*map(plain,a)]); return f(*a)
    return g
keep={n:getattr(ops,n) for n in names}
os.environ.update(OPENSEES_GRAVITY_PROFILE='SEISMIC_SOURCE',OPENSEES_SUPPORT_CASE='PHYSICAL_32',OPENSEES_SEISMIC_MASS_POLICY='SOURCE_DISTRIBUTED',OPENSEES_GRAVITY_GUI_MODE='')
with TemporaryDirectory(prefix='rec-') as tmp:
    local=Path(tmp)/'model'; stage_existing_model_sources(case.root,local,expected_fingerprints=source_file_fingerprints(case.root))
    for n in names: setattr(ops,n,wrap(n,keep[n]))
    sys.stdout.flush(); save=os.dup(1); null=os.open(os.devnull,os.O_WRONLY); os.dup2(null,1)
    built=build_complete_model(local,mode='elastic',preload=False,limit_state=state,first_order=True,damper_hosts=hosts_for_case(case))
    sys.stdout.flush(); os.dup2(save,1)
    for n in names: setattr(ops,n,keep[n])
live=dict(nodes=len(ops.getNodeTags()),elements=len(ops.getEleTags()),fixed=len(ops.getFixedNodes()),
          mass={n:ops.nodeMass(n) for n in ops.getNodeTags() if any(ops.nodeMass(n))})
site,wall=_site_inputs(case,state,study_site_values(case.root) or None)
masters=[int(g['master_tag']) for g in case.payload['diaphragms']]
json.dump(dict(calls=calls,live=live,site=site,aw=wall['aw_candidate_m2'],height=wall['seismic_height_m'],masters=masters,supports=sorted(map(int,solver_reaction_support_tags(built,'PHYSICAL_32')))),open(out,'w'),default=str)
from collections import Counter
print(root[-2:],state,'seconds',round(time.time()-t,1),Counter(c[0] for c in calls)); print({k:v for k,v in live.items() if k!='mass'},'supports',len(solver_reaction_support_tags(built,'PHYSICAL_32')),'aw',wall['aw_candidate_m2'],site)
