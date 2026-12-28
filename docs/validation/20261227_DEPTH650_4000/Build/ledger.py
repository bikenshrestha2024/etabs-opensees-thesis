"""Reconcile the uniform selective-width builds with native-load, drift and modal results."""
import csv, json, sys, math, hashlib
from pathlib import Path

def load(path):
    return json.loads(path.read_bytes())

def write(path,rows):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def checks(study, source, target, preview=False):
    gravity, periods, jobs = [],[],[]
    with source.open(encoding='utf-8-sig') as f:
        saved=list(csv.DictReader(f))
    assert [row['layout'] for row in saved]==['M'+str(i) for i in range(7)]
    for row in saved:
        name=row['layout']
        root=study/name
        chosen={}
        folders={}
        for path in sorted((root/'09_SOFTWARE_DIAGNOSTICS').glob('Run_All_Checks/*/Status.json')):
            run=load(path)
            assert run['model_sha256']==row['model_sha256'] and sha(root/'OpenSees_Complete_Model_Config_V118.json')==run['config_sha256']
            for step in run['jobs']:
                chosen[step['key']]=step
                folders[step['key']]=path.parent
        run['jobs']=list(chosen.values())
        logs=folders['GRAVITY']
        assert sha(root/'OpenSees_Complete_Model_Data_V118.json')==run['model_sha256']==row['model_sha256']
        assert sha(root/'OpenSees_Complete_Model_Config_V118.json')==run['config_sha256']
        ok={j['key'] for j in run['jobs'] if j['status']=='DONE'}
        for j in run['jobs']:
            jobs.append(dict(layout=name,stage=j['key'],attempt=folders[j['key']].name,status=j['status'],model_sha256=run['model_sha256']))
        if not preview:
            assert len(ok)==len(run['jobs'])==13, (name,ok)
        g=load(logs/'GRAVITY.log')
        assert g['ok'] and abs(g['global_vertical_residual_kN']) < 1.e-4
        assert abs(g['applied_downward_load_kN']-float(row['full_D_L_kN']))<1.e-4
        paths=next(j['results'] for j in run['jobs'] if j['key']=='LOAD_PATH')
        assert sum('PASS' in line and '32 supports' in line for line in paths)==6
        initial=load(logs/'IS_INITIAL/Initial.json')
        assert initial['model_sha256']==row['model_sha256']
        gravity.append(dict(**row,reactions_kN=g['total_vertical_reaction_kN'],residual_kN=g['global_vertical_residual_kN'],
            initial_X=initial['summary']['X']['pdelta_ratio'],initial_Y=initial['summary']['Y']['pdelta_ratio']))
        for state in ('ULS','SLS'):
            if not all(k+'_'+state in ok for k in ['DRIFT','MODAL','RAYLEIGH']):
                assert preview
                continue
            ray=load(folders['RAYLEIGH_'+state]/f'RAYLEIGH_{state}/Rayleigh_Check.json')
            drift=load(folders['DRIFT_'+state]/f'DRIFT_{state}/ESM_Drift_and_PDelta.json')
            mp,=(root/'04_MODAL/RUNS'/state).rglob('NBC105_Modal_V111.json')
            modal=load(mp)
            assert ray['agrees'] and modal['returned_modes']==40
            assert all(q['model_sha256']==row['model_sha256'] for q in (modal,ray,drift))
            for axis in 'XY':
                r=ray['axes'][axis]
                a=drift['esm_axes'][axis]
                d=drift['summary'][axis]
                assert len(r['floors'])==25 and math.isclose(a['seismic_weight_kN'],float(row['active_Table5_kN']))
                assert math.isclose(r['limit_s'],1.25*r['empirical_s'])
                assert math.isclose(a['adopted_s'],min(r['limit_s'],r['rayleigh_s']),abs_tol=1.e-6)
                periods.append(dict(layout=name,model_sha256=row["model_sha256"],state=state,axis=axis,Aw_m2=r['aw_m2'],empirical_s=r['empirical_s'],
                    cap_s=r['limit_s'],rayleigh_s=r['rayleigh_s'],used_s=a['adopted_s'],method=r['governs'],
                    ESM_kN=a['base_shear_kN'],ESM_eligible=a['eligible'],drift_pct=100*d['design_drift'],
                    limit_pct=100*d['limit'],floor=d['storey'],pdelta=d['pdelta_ratio_at_worst_storey'],theta=d['theta_max'],
                    T1_s=modal['rows'][0]['period_s'],mass_pct=modal['cumulative_U'+axis+'_percent'],case=d['case']))
    if not preview:
        assert len(periods)==28 and len(jobs)==91
    for key,rows in [('Weights',gravity),('Periods',periods),('Jobs',jobs)]:
        if rows:
            print(key,len(rows),flush=True)
            write(target/(key+'.csv'),rows)

if __name__=='__main__':
    assert __debug__
    checks(*map(Path,sys.argv[1:4]),preview='--preview' in sys.argv[4:])
