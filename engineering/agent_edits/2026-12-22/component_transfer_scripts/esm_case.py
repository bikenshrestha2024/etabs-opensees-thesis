import json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
from components.equivalent_static.calculation_and_gui import write_outputs
from components.equivalent_static.code_basis import calculate_esm
from OpenSees_Earthquake_Analysis_NBC105_V111 import read_story_csv
F,OUT=Path(sys.argv[1]).resolve(),str(Path(sys.argv[2]).resolve())
m=json.loads((F/'OpenSees_Export_Manifest_V118.json').read_text(encoding='utf-8-sig'))
csvp=F/m['esm_story_weight_csv']; rows=read_story_csv(csvp)
res=calculate_esm(rows,period_s=2.0386,soil_type='C',zoning_factor_z=0.35,importance_factor_i=1.0,limit_state='ULS',r_mu=3.5,omega_u=1.4,omega_s=1.2,irregular=True,diagnostic_reference=True)
out=write_outputs(str(csvp),rows,res,'X',1,False,(0.,0),OUT,str(F/'OpenSees_Complete_Linear_Model.py'))
print([str(p) for p in out]); print('V',res['base_shear_kN'])
refs={}
for axis,T in (('X',2.0386),('Y',1.9219797767063125)):
    r=calculate_esm(rows,period_s=T,soil_type='C',zoning_factor_z=0.35,importance_factor_i=1.0,limit_state='ULS',r_mu=3.5,omega_u=1.4,omega_s=1.2,diagnostic_reference=True)
    refs[axis]=dict(period_s=T,stories=r['stories'],basis='diagnostic EL reference (verification run)',code_eligible=r['code_eligible'],site_subsoil_status=r['site_subsoil_status'],structural_system_basis=dict(Rmu=3.5,Omega_u=1.4,Omega_s=1.2))
(F/'OpenSees_Initial_PDelta_Input_V124.json').write_text(json.dumps(refs,indent=2),encoding='utf-8')
