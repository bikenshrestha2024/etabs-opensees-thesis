import json, os, sys, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
folder,case=sys.argv[1:3]; LINE=case=='LINE'; case='PHYSICAL_32' if LINE else case; AXES=tuple(int(a) for a in sys.argv[3]) if len(sys.argv)>3 else (1,2)
os.environ.update(OPENSEES_GRAVITY_PROFILE='SEISMIC_SOURCE',OPENSEES_SUPPORT_CASE=case)
import numpy as np, openseespy.opensees as ops
from components.model.assembly import build_complete_model
from components.shared import component_transfer as ct
t=time.time(); build_complete_model(folder,mode='elastic',preload=False,limit_state='ULS')
data=json.load(open(folder+'/OpenSees_Complete_Model_Data_V118.json',encoding='utf-8-sig')); cfg=json.load(open(folder+'/OpenSees_Complete_Model_Config_V118.json',encoding='utf-8-sig'))
added=0
if LINE:   # scratch diagnostic only: hold every wall node on the base line
    base=float(data['base_z_m']); fixed=set(ops.getFixedNodes())
    for n in sorted({int(n) for c in data['shells'] if c['category']=='SHEAR WALL' for n in c['nodes'] if abs(data['nodes'][str(n)][2]-base)<1e-6}-fixed):
        ops.fix(n,1,1,1,1,1,1); added+=1
out=dict(folder=os.path.basename(folder),supports=case+(' + line' if LINE else ''),added=added)
for axis in AXES:
    ops.wipeAnalysis(); ops.setTime(0.0)
    # lateral probe: 0.1 g x seismic mass at every node with mass
    ops.timeSeries('Constant',880+axis); ops.pattern('Plain',880+axis,880+axis)
    for n in ops.getNodeTags():
        m=ops.nodeMass(n,1)
        if m>0:
            f=[0.]*6; f[axis-1]=.981*m*(1.0); ops.load(n,*f)
    ops.constraints('Transformation'); ops.numberer('RCM'); ops.system('SparseGeneral','-piv'); ops.integrator('LoadControl',0.0); ops.algorithm('Linear'); ops.analysis('Static')
    assert ops.analyze(1)==0
    s=ct.capture_state(ops); plan=ct.build_plan(data,s,roles=cfg.get('display_member_roles')); v=ct.evaluate(plan,s['element_force'],s['displacement'],s['applied'])
    rows={(k['storey'],k['cut'],k['family']):r for k,r in zip(plan.tables['storey_family']['keys'],ct.table_values(plan,'storey_family',v))}
    c='XY'[axis-1]
    out['wall_share_'+c]=[round(float(rows[(st,'BOTTOM','SHEAR WALL')][axis-1]/rows[(st,'BOTTOM','TOTAL')][axis-1]),4) for st in (1,2,3,12)]
    top=max(d['master_xyz'][2] for d in data['diaphragms']); m=next(d['master_tag'] for d in data['diaphragms'] if d['master_xyz'][2]==top); out['roof_mm_'+c]=round(1e3*ops.nodeDisp(m,axis),3)
    cb=ct.table_values(plan,'coupling_beam',v); out['peak_lintel_V_'+c]=round(float(np.abs(cb[:,1]).max()),1)
    ops.remove('loadPattern',880+axis)
out['s']=round(time.time()-t,1); print(json.dumps(out),flush=True)
