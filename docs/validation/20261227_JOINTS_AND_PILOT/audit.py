"""Rebuild pilot comparisons from accepted states on this computer. [REF docs/validation/20261227_JOINTS_AND_PILOT/README.md]"""
from pathlib import Path
import sys, csv, json, math, hashlib
import numpy as np
from components.nonlinear_time_history.energy_balance import base_motion_check
def data(f):
    return json.loads(f.read_bytes())
def dg(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
def read(f):
    with f.open(encoding="utf-8-sig") as s:return list(csv.DictReader(s))
def write(f,rows):
    with f.open("w",newline="") as s:
        w=csv.DictWriter(s,fieldnames=rows[0].keys())
        w.writeheader();w.writerows(rows)
def series(rows,key):
    z=np.array([float(r[key]) for r in rows])
    assert np.isfinite(z).all()
    return z
def audit(root,mode):
    dr=root/mode/'M6/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'
    f,=dr.glob('*/Completed.json')
    a=data(f)
    q=a['summary']['cases'][0]
    ori='YX' if mode=='YX' else 'XY'
    x=f.parent/'NONLINEAR_RC'/ori
    cfg=data(f.parent/'Nonlinear_RC_Config.json')
    assert cfg['orientations']==[ori] and cfg['scale']==1
    # Config retains the original A/B pair. The building runner assigns X/Y at excitation.
    axes=['x_path','y_path'] if ori=='XY' else ['y_path','x_path']
    assert a['devices']==40 and q['pair_id']=='Northridge' and a['orientation']==ori and a['model_sha256']=='212f1c121ab59c275439f43ca060057c4d904c0aee31c59ca0fcc8f458afbccf'
    bars=dg(f.parent/'Reinforcement_Design.json')
    assert bars=='f75bfe138cf29898a14dbc1fa8a683696b826d35be68fbb68c014e87d3a1ad07'
    g=q['completion_gate']
    assert g['accepted_channels_finite'] and g['time_monotonic'] and g['accepted_states']==49 and not g['full_record_completed']
    assert g['status']=='TRUNCATED_DIAGNOSTIC' and g['achieved_time_s']==.12 and cfg['dt_s']==.0025
    dev=data(x/'Supplemental_FVD_Installation.json')
    par={str(r['tag']):r for r in dev['devices']}
    assert len(par)==40 and dev['host_policy']=='REPLACE' and dev['installed_before_gravity']
    def tab(name):
        records=read(x/(name+'.csv'))
        assert np.allclose(series(records,'time_s'),np.arange(49)*.0025,atol=1e-10,rtol=0)
        return records
    hist=tab('Building_Nonlinear_history')
    braces=tab('Brace_History')
    cbs=tab('Coupling_Beam_History')
    assert len([c for c in braces[0] if c.endswith('_N_kN')])==72
    assert len([c for c in cbs[0] if c.endswith('_V_kN')])==100
    support=base_motion_check(x)
    assert len(support)==98
    out=root/'Pilot'
    out.mkdir(exist_ok=True)
    write(out/(mode+'_balance.csv'),support)
    e=tab('Energy_Balance')
    energy=100*max(abs(series(e,'error_kJ')))/max(abs(series(e,'input_kJ')))
    rec=read(x/'Device_Accepted_Step_History.csv')
    assert len(rec)==1960 and set(r['element_tag'] for r in rec)==set(par)
    values=[]
    traces=[]
    for tag,info in par.items():
        r=[line for line in rec if line['element_tag']==tag]
        t,u,v,F=[series(r,key) for key in ('time_s','relative_displacement_m','relative_velocity_m_s','signed_force_kN')]
        assert len(t)==49 and np.allclose(t,np.arange(49)*.0025,atol=1e-10,rtol=0)
        p=info['parameters']
        k=p['K']
        assert abs(k-362478.46104403114)<1e-6 and p['Cd']==5200 and p['alpha']==.4
        up=u-F/k
        vp=np.sign(F)*(abs(F)/p['Cd'])**(1/p['alpha'])
        spring=(F[-1]**2-F[0]**2)/(2*k)
        work=.5*(F[1:]+F[:-1])@np.diff(u)
        diss=.5*(F[1:]*vp[1:]+F[:-1]*vp[:-1])@np.diff(t)
        # Absolute error is preferable in the near-zero pre-yield regime.
        mismatch=max(abs(up-up[0]-np.r_[0,np.cumsum(.5*(vp[1:]+vp[:-1])*np.diff(t))]))
        values.append(dict(test=mode,element=tag,member=info['source_frame'],floor=info['storey'],force_kN=max(abs(F)),
            link_mm=1000*max(abs(u)),piston_mm=1000*max(abs(up)),link_speed_m_s=max(abs(v)),
            dashpot_speed_m_s=max(abs(vp)),link_work_kJ=work,stored_change_kJ=spring,dissipation_kJ=diss,
            work_gap_kJ=work-spring-diss,piston_gap_m=mismatch))
        for ts,dx,n,slip,vel in zip(t,u,F,up,v):
            traces.append(dict(tag=tag,time_s=ts,link_mm=dx*1000,force_kN=n,piston_mm=slip*1000,speed_m_s=vel))
    write(out/(mode+'_devices.csv'),values)
    write(out/(mode+'_traces.csv'),traces)
    diag=q['diagnostics']
    series_keys=['time_s','ground_AccelX_m_s2','ground_AccelY_m_s2','Storey_25_UX_m','Storey_25_UY_m','Storey_25_RZ_rad','base_shear_X_kN','base_shear_Y_kN']
    write(out/(mode+'_roof.csv'),[{key:r[key] for key in series_keys} for r in hist])
    outrow=dict(test=mode,orientation=ori,tolerance=q['convergence_tolerance'],states=len(hist),attempts=diag['attempts'],
        relaxed_steps=diag.get('relaxed_tolerance_steps',0),time_s=g['achieved_time_s'],energy_error_pct=energy,base_residual_kN=max(abs(s['residual_kN']) for s in support),
        **{key:q[key] for key in ['peak_base_shear_X_kN','peak_base_shear_Y_kN','max_story_drift_X','max_story_drift_Y','peak_roof_torsion_rad']},
        fvd_peak_kN=max(z['force_kN'] for z in values),link_mm=max(z['link_mm'] for z in values),piston_mm=max(z['piston_mm'] for z in values),
        speed_m_s=max(z['link_speed_m_s'] for z in values),spring_kJ=sum(z['stored_change_kJ'] for z in values),model_dissipation_kJ=sum(z['dissipation_kJ'] for z in values),
        max_piston_gap_m=max(z['piston_gap_m'] for z in values),x_sha=dg(Path(cfg[axes[0]])),y_sha=dg(Path(cfg[axes[1]])),
        design_sha=bars,model_sha=a['model_sha256'],completion=g['status'])
    print(mode,{key:outrow[key] for key in ('energy_error_pct','base_residual_kN','fvd_peak_kN','spring_kJ','model_dissipation_kJ','max_piston_gap_m')})
    return outrow
if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    records=[audit(root,mode) for mode in sys.argv[2:]]
    by={r['test']:r for r in records}
    if 'YX' in by:
        assert by['XY']['x_sha']==by['YX']['y_sha'] and by['XY']['y_sha']==by['YX']['x_sha'] and by['XY']['x_sha']!=by['XY']['y_sha']
        for axis,other in zip('XY','YX'):
            def ground(mode,key):return series(read(root/'Pilot'/(mode+'_roof.csv')),'ground_Accel'+key+'_m_s2')
            assert np.array_equal(ground('XY',axis),ground('YX',other))
    if 'Tight' in by:
        assert by['Tight']['tolerance']==1e-7 and by['Tight']['relaxed_steps']==0
        assert all(by['Tight'][axis+'_sha']==by['XY'][axis+'_sha'] for axis in 'xy')
        comp=[]
        for suffix,channels in [('roof',['base_shear_X_kN','base_shear_Y_kN','Storey_25_UX_m','Storey_25_UY_m','Storey_25_RZ_rad']),('traces',['force_kN','link_mm'])]:
            a,b=[read(root/'Pilot'/(mode+'_'+suffix+'.csv')) for mode in ['XY','Tight']]
            assert [(r.get('tag'),r['time_s']) for r in a]==[(r.get('tag'),r['time_s']) for r in b]
            for key in channels:
                y,z=series(a,key),series(b,key)
                comp.append(dict(signal=key,initial=max(abs(y)),strict=max(abs(z)),error_pct=100*max(abs(y-z))/max(abs(z))))
        write(root/'Pilot'/'Tolerance.csv',comp)
    write(root/'Pilot'/'Pilots.csv',records)
