"""Recheck the guard against the original P36 archive and isolated M5 dry metadata."""
from pathlib import Path
from unittest.mock import patch
import os, sys, copy, json
import header as guard

def reject(fun):
    try:fun()
    except (ValueError,FileNotFoundError) as e:return str(e)
    raise RuntimeError('Invalid receipt accepted')

def main():
    if os.name=='nt':
        import psutil
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    else:os.nice(15)
    for k in ('MKL_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
    os.environ.update(guard.SWITCHES)
    out=Path(sys.argv[1]).resolve()
    isolated=out/'Study39/U55'
    sys.path.insert(0,str(isolated/'Engine'))
    case=out/'Depth650_4000/Cases/M5'
    old=guard.model(case,archive=True)
    p=old[-1]
    raw=guard.verify_raw(old,p)
    record=next((case/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER').glob('M5_Gorkha_XY_ULS_*'))
    design,transformed=record/'Reinforcement_Design.json',record/'Coupling_Beam_Strength.json'
    check=guard.verify_scalar(old,raw,design,transformed)
    expected=guard.check_plan(guard.read(record/'Inputs.json')['plan'])
    cfg=guard.read(record/'Nonlinear_RC_Config.json')
    guard.check(cfg['coupling_beam_hinge_stiffness_factor']==20 and cfg['coupling_beam_hinge_pinching']=='TESTED'and cfg['coupling_beam_demand_sha256']==guard.digest(transformed),'Archived runtime inconsistency')
    del old
    current=guard.model(isolated/'Cases/M5')
    reasons={'P36_as_U55':reject(lambda:guard.verify_raw(current,p)),
             'strength_as_CQC':reject(lambda:guard.verify_raw(current,transformed))}
    cfile=current[-1]
    report=dict(staged_Gorkha_and_Loma_Prieta=expected,geometry=guard.GEOMETRY,identity=current[1],objects=len(current[3]),expected_cache=cfile.name,
                cache_at_check=cfile.exists(),isolated_status='MISSING' if not cfile.exists()else 'CHECK_SEPARATELY')
    del current
    old=guard.model(case,archive=True)
    original=guard.read
    for label,edit in [('stale_config',lambda t:t.update(model_config_sha256='stale')),
                       ('duplicate_member',lambda t:t['lintels'].__setitem__(3,t['lintels'][2])),
                       ('unmatched_peak',lambda t:t['lintels'][0].update(vu_kN=0.)),
                       ('mass_below_90',lambda t:t['effective_modal_mass_ratio'].update(X=.89)),
                       ('spectrum_mismatch',lambda t:t['spectrum_config'].update(Z=.4)),
                       ('gravity_present',lambda t:t.update(gravity_patterns_removed=False)),
                       ('unsealed_modal_set',lambda t:t.update(modal_static_solves=0))]:
        bad=copy.deepcopy(raw)
        edit(bad)
        with patch.object(guard,'read',side_effect=lambda path:bad if path==p else original(path)):
            reasons[label]=reject(lambda:guard.verify_raw(old,p))
    changed=original(design)
    changed['coupling_beams'][0]['design_strength_kN']+=1.
    with patch.object(guard,'read',side_effect=lambda path:changed if path==design else original(path)):
        reasons['modified_scalar']=reject(lambda:guard.verify_scalar(old,raw,design))
    guard.check('openseespy.opensees' not in sys.modules,'Unexpected solver import')
    print(json.dumps(dict(isolated=report,archive=check,archived_run=record.name,raw_sha256=guard.digest(p),
            archived_design_sha256=guard.digest(design),archived_strength_sha256=guard.digest(transformed),
            rejection_checks=reasons,status='THESIS_INPUT_CHECK_ONLY'),indent=2))

if __name__=='__main__':main()
