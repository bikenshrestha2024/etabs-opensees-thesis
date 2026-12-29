"""Read-only regression tests. All analysis dispatch functions are mocked."""
import json
from unittest.mock import patch
from pathlib import Path
import proxy96 as p

def run():
    p.setup()
    from components.model import run_all_checks as rc, headless_stage_runs as stage
    site = rc.study_site_values(p.CASE)
    jobs = {}
    for stages in (('GRAVITY','MODAL'),('IS_INITIAL','COMBINATIONS','RAYLEIGH','DRIFT','MRSM')):
        for j in rc.make_jobs(p.CASE, Path('mock'), stages=stages, states=('ULS',),site=site):
            jobs[j['key']] = j['command'][4:]
    # Stub static periods for the routing test only. No demand is computed.
    mock = dict(model_sha256=p.MODEL, limit_state='ULS', site=site,
                esm_axes={k:{'adopted_s':1} for k in 'XY'})
    modes = {}
    with patch.object(stage,'run_modal') as modal, patch.object(stage,'run_mrsm') as mrsm:
        with patch.object(Path, 'read_text', return_value=json.dumps(mock)):
            for job,fun in [('MODAL_ULS',modal), ('MRSM_ULS',mrsm)]:
                p.check(stage.main(jobs[job])==0 and fun.call_count==1, 'Dispatch failed')
                modes[job] = fun.call_args.kwargs['nmodes']
    args = jobs['COMBINATIONS_ULS']
    modes['COMBINATIONS_ULS'] = int(args[args.index('--modes')+1])
    p.check(set(modes.values())=={96}, 'Wrong mode count')
    base = p.modal_gate()
    job = next(x for x in p.read(p.BASE)['jobs'] if x['key']=='MODAL_ULS')
    path = p.CASE/'04_MODAL/RUNS/ULS'/Path(job['output']).name/'02_RESULTS/NBC105_Modal_V111.json'
    d = p.read(path)
    for i, r in enumerate(d['rows'],1):
        p.check(i==r['mode'] and 0 < r['frequency_Hz'] < 33 and p.guard.close(r['frequency_Hz']*r['period_s'],1),
                'Modal row or frequency mismatch')
    for a in 'XY':
        total=sum(r['U'+a+'_participation_percent'] for r in d['rows'])
        p.check(p.guard.close(total,base['modal_mass_pct'][a]),'Modal mass sum mismatch')
        first=next(r['mode'] for r in d['rows'] if r['U'+a+'_cumulative_percent']>=90)
        p.check(first==d['first_mode_reaching_target'][a], 'First 90% crossing mismatch')
    rejected=[]
    for k, v in [('returned_modes',95),('model_sha256','other'),('model_config_sha256','other'),
                 ('cumulative_UX_percent',89),('cumulative_UY_percent',89),('limit_state','SLS'),
                 ('seismic_mass_policy','other'),('modes_at_or_above_33_Hz',[96])]:
        try:
            p.validate_modal({**d, k:v})
        except ValueError:
            rejected.append(k)
        else:
            raise ValueError('Accepted invalid '+k)
    print(json.dumps(dict(scope='Mocked CLI arguments and existing modal result only',
                          mocked_modes=modes, **base, rejected=rejected,
                          first_90=d['first_mode_reaching_target'],
                          max_hz=max(r['frequency_Hz'] for r in d['rows']),
                          periods_s=[d['rows'][k]['period_s'] for k in (0,1,-1)]),indent=2))

if __name__=='__main__':
    run()
