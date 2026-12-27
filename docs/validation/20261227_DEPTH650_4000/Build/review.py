"""Cross-check the seven new direct analyses. A missing action or stale hash fails the report."""
import csv,sys,os,math,json,hashlib
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path.cwd()))
from components.model import outrigger_layout as L
from components.model import common_sections as sections
from components.model.lintel_beam_hinge import lintel_beam_hinge_plan
import ledger,factors,spectrum

b=Path(__file__).resolve().parent
m=b.parent
cases=m/'Cases'
def rows(key):
 with (b/(key+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(key,records):
 with (b/(key+'.csv')).open('w',encoding='utf8',newline='') as f:
    w=csv.DictWriter(f,records[0],lineterminator='\n');w.writeheader();w.writerows(records)
def main():
 assert __debug__
 assert all(x['status']==sections.SAME for x in sections.study(cases))
 ledger.checks(cases,b/'SourceWeights.csv',b)
 factors.audit(cases,b)
 spectrum.audit(b,cases)
 data={k:rows(k) for k in ['Paths','Assignments','Components','Weights','Jobs','Periods','AppliedFactors','Spectrum']}
 items=[];sizes=[];grades=[]
 assert len(data['Weights'])==7
 os.environ['OPENSEES_LINTEL_FY_MPA']='550'
 for i,w in enumerate(data['Weights']):
    name=f'M{i}'
    root=cases/name
    sha=w['model_sha256']
    assert w['layout']==name and (m/'Done'/name).read_text()==sha
    assert hashlib.sha256((root/L.MODEL).read_bytes()).hexdigest()==sha
    p=json.loads((root/L.MODEL).read_bytes());cfg=json.loads((root/L.CONFIG).read_bytes())
    assert p['config_sha256']==hashlib.sha256((root/L.CONFIG).read_bytes()).hexdigest()
    assert cfg['member_scope']['layout']==name and cfg['member_scope']['hardware_mass'] is False
    assert cfg['roof_trial']['reinforcement_trial_MPa']==550 and not cfg.get('connection_weights')
    subset={k:[x for x in r if x['layout']==name] for k,r in data.items()}
    for k,n in [('Paths',6),('Assignments',25),('Components',1),('Weights',1),('Jobs',13),('Periods',4),('AppliedFactors',49),('Spectrum',12)]:
        assert len(subset[k])==n,(name,k)
        assert all(x.get('model_sha256',sha)==sha for x in subset[k])
    assert all(x['status']=='PASS' and abs(float(x['residual_kN']))<1e-5 for x in subset['Paths'])
    c,=subset['Components']
    assert float(c['Studs_kN'])==float(c['Receiver_kN'])==0
    brace=[0,20,0,56,36,112,72][i];fvd=[0,0,20,0,20,0,40][i]
    assert math.isclose(float(c['CHS_kN']),brace*math.pi*.02*(.4064-.02)*math.hypot(3,3.8)*76.972865,abs_tol=1.e-5)
    assert math.isclose(float(c['Device_host_reserve_kN']),fvd*math.hypot(6,3.8)*(.4**2-.36**2)*76.972865,abs_tol=1.e-5)
    assert len(p['supports'])==76 and len(p['nodes'])==11072
    for state in ['ULS','SLS']:
        os.environ['OPENSEES_LINTEL_FY_MPA']='550'
        plan=lintel_beam_hinge_plan(p,'TBI',with_demand=False,model_dir=root,limit_state=state,support_case='PHYSICAL_32')
        assert len(plan)==100
        for entry in plan.values():
            assert entry['fy_mpa']==550 and entry['depth_m']==1.5 and not entry['vu_kN'] and entry['ln_m']==2.
        grades.append(dict(layout=name,state=state,elastic_beams=100,design_MPa=550,model_sha256=sha))
    sizes.append(dict(layout=name,beam_mm='650 x 1050 with 28 transfer spans at 1150 depth',widened_spans=sum(w>650 for w in cfg['beam_widths_mm'].values()),max_width_mm=max(cfg['beam_widths_mm'].values()),column_mm='1300 x 1300',wall_total_mm=600,concrete_mm=564,steel_mm=36,coupling_mm='600 x 1500',coupling_count=100,slab_mm=140,brace_mm='406.4 x 20' if brace else 'N/A',CHS=brace,FVD=fvd,nominal_Cd=5200 if fvd else None,alpha=.4 if fvd else None,K_kN_m=362478.46104403114 if fvd else None,device_reserve_kN=float(c['Device_host_reserve_kN']),model_sha256=sha))
    for row in subset['Periods']:
        rs=[x for x in subset['Spectrum'] if x['case'].startswith(row['axis']+'_')and row['state']==x['state']]
        assert len(rs)==3
        assert all(int(x['frames'])==3750+brace for x in rs)
        assert all(float(x['mass_pct'])>=90 for x in [row])
        items.append(dict(**row,full_gravity_kN=w['full_D_L_kN'],active_weight_kN=w['active_Table5_kN'],spectral_shear_kN=max(float(x['inertia_CQC_kN']) for x in rs),spectral_drift_pct=max(float(x['peak_drift_pct']) for x in rs),CQC_error_pct=max(float(x['corrected_CQC_pct']) for x in rs),spectral_cases=len(rs)))
 assert len(items)==28
 save('ElasticGrade',grades);save('Sizing',sizes);save('Comparison',items)
 print('Passed 91 stages, 343 combinations, 84 spectral cases and 42 load paths')
if __name__=='__main__':main()
