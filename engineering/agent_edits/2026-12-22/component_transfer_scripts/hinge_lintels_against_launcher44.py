import json, os, sys, tempfile, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
folder=sys.argv[1]
os.environ.update(OPENSEES_LINTEL_BEAM_HINGE='TBI',OPENSEES_GRAVITY_PROFILE='SEISMIC_SOURCE',OPENSEES_SUPPORT_CASE='PHYSICAL_32')
import numpy as np, openseespy.opensees as ops
from components.model.assembly import build_complete_model
from components.shared import component_transfer as ct
from components.validation import coupled_wall as cw
from components.gravity.solver_stack import ELASTIC_SOLVER, ELASTIC_STEPS, run_static_analysis
em=os.path.join(tempfile.mkdtemp(),'element_map.json')
t=time.time(); built=build_complete_model(folder,mode='elastic',preload=True,limit_state='ULS',element_map_output=em); print('build+gravity',round(time.time()-t,1))
data=json.load(open(folder+'/OpenSees_Complete_Model_Data_V118.json',encoding='utf-8-sig')); cfg=json.load(open(folder+'/OpenSees_Complete_Model_Config_V118.json',encoding='utf-8-sig'))
g=ct.capture_state(ops); plan=ct.build_plan(data,g,roles=cfg.get('display_member_roles')); print(plan.model['hinge_lintels'],plan.notes,{k:len(v['keys']) for k,v in plan.tables.items()})
val=lambda s: ct.evaluate(plan,s['element_force'],s['displacement'],s['applied'])
print('gravity',ct.balance_checks(plan,g,val(g)))
ops.timeSeries('Linear',77); ops.pattern('Plain',77,77)
for n in ops.getNodeTags():
    m=ops.nodeMass(n,1)
    if m>0: ops.load(n,.981*m,0,0,0,0,0)
run_static_analysis(ops,2,**ELASTIC_SOLVER)
inc=ct.subtract_state(ct.capture_state(ops),g); v=val(inc); print('lateral',ct.balance_checks(plan,inc,v))
class Ops:
    def __init__(s,st):
        s.f={int(t):st['element_force'][6*a:6*b].tolist() for t,a,b in zip(st['element_tags'],st['element_pointer'][:-1],st['element_pointer'][1:])}
        s.n={int(t):st['element_nodes'][a:b].tolist() for t,a,b in zip(st['element_tags'],st['element_pointer'][:-1],st['element_pointer'][1:])}
        s.u={int(n):u for n,u in zip(st['node_tags'],st['displacement'])}
    def eleForce(s,t): return s.f[t]
    def eleNodes(s,t): return s.n[t]
    def nodeDisp(s,n,d): return s.u[n][d-1]
o=Ops(inc); emap=json.load(open(em)); geo=cw.geometry(data); cp=cw.cut_plan(geo,emap,o.n,shell_lintels=False); ref=cw.measure(o,geo,cp,built['lintel_hinge_tags'])
cb=ct.table_values(plan,'coupling_beam',v); w=[0,0,0]
for k,row in zip(plan.tables['coupling_beam']['keys'],cb):
    r=ref['lintels'][k['object']]; w=[max(w[0],abs(row[1]-r['shear_kN'])),max(w[1],abs(row[10]-r['chord_rad'])),max(w[2],abs(row[11]-r['rotation_rad']))]
print('lintels vs launcher 44',w,'peak V',np.abs(cb[:,1]).max(),'rot',np.abs(cb[:,11]).max(),{k['representation'] for k in plan.tables['coupling_beam']['keys']})
