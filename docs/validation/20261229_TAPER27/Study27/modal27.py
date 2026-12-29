"""Read completed P36 data only. Verify modal and input provenance by window."""
from pathlib import Path
import csv,json,hashlib
here=Path(__file__).resolve().parent
live=here.parent/'Depth650_4000/Cases'
p36=here.parent/'Study22/P36'
def rows(p):
    with p.open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def readj(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
ws=rows(p36/'Windows.csv')
def loc(w):return live/w['layout']/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/w['run']/'NONLINEAR_RC'/w['direction']

audit=[]
for w in ws:
    d=loc(w)
    inp=d/'OpenSees_Bidirectional_Input_Commands.json'
    arg=readj(inp)
    mod=d/'Nonlinear_Initial_Modal_Audit.json'
    a=readj(mod)
    damp=d/'Soil_C_Selected_Modal_Damping_and_Time_Step.json'
    s=readj(d/'Case_Summary.json')
    assert w['model_sha256']==s['model_sha256']==a['model_sha256']
    diag=s['diagnostics']
    assert a['ninety_percent_both_axes']
    audit.append(dict(layout=w['layout'],motion=w['earthquake'],direction=w['direction'],part=w['part'],
        T1_s=a['model_period_T1_s'],mode_X=a['Tn90_X_mode'],mass_X_pct=a['Tn90_X_mass_percent'],
        mode_Y=a['Tn90_Y_mode'],mass_Y_pct=a['Tn90_Y_mass_percent'],damping_pct=100*s['inherent_damping_ratio'],
        pair_scale=arg['common_pair_scale_dimensionless'],matched=arg['input_is_preprocessed_matched_record'],
        scale_review=arg['seismomatch_original_factor_validation'],damping_review=readj(damp)['status'],
        start_s=s['record_start_s'],window_s=s['physical_time_s'],full_s=s['full_record_duration_s'],
        steps=diag['accepted_steps'],bisections=diag.get('bisections',0),tolerance=diag['convergence_tolerance'],
        accepted=diag['accepted_test_tolerance'],solver=s['transient_system'],run=w['run'],motion_sha256=sha(inp),modal_sha256=sha(mod),damping_sha256=sha(damp)))
assert len(audit)==30
with (here/'ModalAudit.csv').open('w',encoding='utf8',newline='')as f:
    writer=csv.DictWriter(f,fieldnames=list(audit[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(audit)
for k in list(audit[0])[4:14]+['accepted','solver']:print(k,{v[k] for v in audit})
