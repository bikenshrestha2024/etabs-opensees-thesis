"""Audit the 8- or 48-step RC test in place without rerunning the solver."""
from signed import check,load,records,digest,signed,extrema,save,D
from pathlib import Path
import csv,math,sys
from array import array

def check_recorders(p,base,idx):
    """Validate accepted-state histories and the sampled binary replay independently."""
    check(idx['status']=='COMPLETE' and idx['samples']==len(base) and not idx['unavailable_responses'],'Recorder closure')
    counts={k:len(v) for k,v in idx['shell_elements'].items()}
    check(counts==dict(slab=7000,steel_plate=3200,wall=3200),'Shell recorder groups')
    for name in ('Column_Axial_History','Storey_Forces_History','Coupling_Beam_History','Building_Nonlinear_history','Support_Reaction_History'):
        data=records(p/(name+'.csv'))
        check(len(data)==len(base) and all(math.isclose(float(r['time_s']),float(a['time_s']),abs_tol=1.e-9)
              for r,a in zip(data,base)),name+' clock')
        check(all(math.isfinite(float(v)) for r in data for v in r.values()),name+' data')
    replay=load(p/'Member_History_Index.json')
    vec=array('f')
    vec.frombytes((p/replay['data']).read_bytes())
    n=round(float(base[-1]['time_s'])/replay['step_s'])+1
    check(len(vec)==replay['columns']*n and all(math.isfinite(v)for v in vec),'Binary data')
    check(all(abs(vec[replay['columns']*i]-replay['step_s']*i)<1.e-7 for i in range(n)),'Binary clock')
    return dict(states=len(base),shells=counts,member_samples=n,member_channels=replay['columns']-1,
            member_interval_s=replay['step_s'],slab_force_note=idx['slab_force_note'])

def verify(d):
    d=d.resolve()
    check(d.parent==D and d.name.startswith('RCM'),'Unexpected run')
    info=load(d/'Evidence.json')
    pair=info['pair']
    out=d/'NONLINEAR_RC'
    p=out/'XY'
    model=out/'isolated_model'
    summary,=load(out/'Exploratory_Summary.json')['cases']
    check(summary['model_sha256']==info['model_sha256']==digest(model/'OpenSees_Complete_Model_Data_V118.json'),'Changed model')
    check(summary['status']=='COMPLETED_TRUNCATED_TRIAL' and summary['orientation']=='XY' and summary['pair_id']=='Northridge','Completion')
    check(summary['wall_model']=='E_SFI_MVLEM_3D','Wall model')
    gate=summary['completion_gate']
    check(gate['status']=='TRUNCATED_DIAGNOSTIC' and gate['accepted_channels_finite'] and gate['time_monotonic'],'Numerical completion')
    check((info['requested_s'],summary['convergence_tolerance'])in ((.020,1.e-5),(.12,1.e-7)), 'Requested diagnostic')
    check(gate['full_record_duration_s']==pair['runtime_duration_s']==39.96 and math.isclose(gate['achieved_time_s'],info['requested_s']),'Solver clock')
    diag=summary['diagnostics']
    check(diag['convergence_test']=='NormDispIncr' and diag['final_relaxed_tolerance']is None and
          diag['accepted_test_tolerance']==info['plan']['tolerance']==summary['convergence_tolerance'],'Tolerance')
    if info['requested_s']==.12:check(not diag.get('relaxed_tolerance_steps'),'Unexpected relaxation')
    mode=load(p/'Nonlinear_Initial_Modal_Audit.json')
    check(mode['model_sha256']==info['model_sha256'] and mode['ninety_percent_both_axes'],'Modal screen')
    steel=load(model/'Designed_Reinforcement_In_Model.json')
    check(steel['design_sha256']==info['bar_sha256']==digest(d/'Reinforcement_Design.json'),'Changed reinforcement')
    check(steel['steel_fy_MPa']==550 and steel['frame_cores_confined']==dict(BEAM=True,COLUMN=True),'Steel and confined cores')
    check((steel['frame_elements'],steel['wall_shells'],steel['wall_shells_with_steel_plate'])==(3750,3200,3200),'Member inventory')
    check(set(steel['wall_plate_m_by_shell'].values())=={.036},'Plate thickness')
    check(all(r['core_law'][0]=='Concrete04' and r['cover_law'][0]=='Concrete01' and r['fck_MPa']==45 for r in steel['layouts']if 'section_tag' in r),'Frame concrete')
    check(steel['steel_law'][:2]==['Steel02',550000.],'Reinforcement')
    mapped=load(d/'Reinforcement_Design.json')
    installed={r['section_tag']:r for r in steel['layouts'] if 'section_tag' in r}
    seen=set()
    for member in mapped['beams']+mapped['columns']:
        for idx in member.get('segments',[member.get('segment')]):
            check(idx not in seen,'Repeated section assignment')
            seen.add(idx)
            a=installed[steel['frame_section'][str(idx)]]
            if 'beam' in member:
                count=sum(member[k][0]for k in ('top','bottom'))+2*member['side'][0]
                area=(sum(member[k][0]*member[k][1]**2 for k in ('top','bottom'))+2*member['side'][0]*member['side'][1]**2)*math.pi/4
            else:
                count=member['bars']
                area=member['steel_mm2']
            check(count==a['bars'] and math.isclose(a['steel_ratio'],area/a['width_mm']/a['depth_mm']),'Installed bars')
            check((a['hoop_mm'],a['spacing_mm'])==(member['hoops']['hoop_mm'],member['hoops']['spacing_mm']),'Installed hoops')
    check(len(seen)==3750,'RC segment count')
    locked=load(model/'OpenSees_Complete_Gravity_Check_V118.json')
    check(locked['gravity_frozen'] and abs(locked['applied_vertical_load_kN']-info['preload_kN'])<1.e-5,'Gravity')
    idx=load(p/'Full_Recorder_Index.json')
    check(len(idx['coupling_hinges'])==100 and not idx['unread_elements'],'Coupling beam and structural cuts')
    base=records(p/'BaseShear_RoofDisplacement_XY.csv')
    streams=check_recorders(p,base,idx)
    supports=records(p/'Support_Reaction_History.csv')
    check(len(base)==len(supports)==gate['accepted_states'],'Reaction clock')
    check(all(math.isclose(float(a['time_s']),float(b['time_s']),abs_tol=1.e-9)for a,b in zip(base,supports)),'Reaction synchronization')
    directions={}
    for x in 'XY':
        field='base_shear_'+x+'_kN'
        keys=[k for k in supports[0] if k.endswith('_F'+x+'_kN')]
        check(len(keys)==32,'Physical supports')
        err=max(abs(sum(float(q[k])-float(supports[0][k])for k in keys)+float(a[field]))for a,q in zip(base,supports))
        check(err<.001,'Reaction readback')
        shear=signed(base,[field])
        check(math.isclose(abs(shear['peak']['value']),summary['peak_base_shear_'+x+'_kN']),'Signed shear')
        directions[x]=dict(base_shear_kN=shear,readback_error_kN=err,roof_disp_m=signed(base,['roof_U'+x+'_m']),
             max_drift=summary['max_story_drift_'+x],max_edge_drift=summary['max_floor_edge_drift_'+x])
    sys.path.insert(0,str(Path.cwd()))
    from components.nonlinear_time_history.energy_balance import base_motion_check
    balance=base_motion_check(p)
    check(len(balance)==2*len(base),'Off-clock base audit')
    for axis,values in directions.items():
        q=[row for row in balance if row['axis']==axis]
        values['base_audit']={k:max(map(lambda row:abs(row[k]),q))for k in ['unadjusted_gap_kN','mesh_increment_kN','mass_ground_kN','residual_kN']}
    with (d/'BaseCheck.csv').open('w',newline='',encoding='utf8')as fp:
        w=csv.DictWriter(fp,fieldnames=list(balance[0]))
        w.writeheader()
        w.writerows(balance)
    device={}
    if info['devices']:
        install=load(p/'Supplemental_FVD_Installation.json')
        check(len(install['removed_host_element_tags'])==len(install['devices'])==len(idx['devices'])==20,'Device count')
        check(install['host_policy']=='REPLACE' and install['installed_before_gravity'],'Device replacement')
        actions=summary['final_frame_actions']
        check(actions['recorded_frame_count']==3750 and
              set(actions['unavailable_frame_tags'])==set(install['removed_host_element_tags']),'Unexpected missing frame')
        requested={dv['tag']:dv['parameters']for dv in info['devices']}
        check(requested=={dv['tag']:dv['parameters']for dv in install['devices']},'Device constants')
        data=records(p/'Device_Accepted_Step_History.csv')
        derived=[]
        piston_work=spring_work=link_work=0.
        for tag,props in requested.items():
            own=[r for r in data if int(r['element_tag'])==tag]
            check(len(own)==len(base) and all(math.isclose(float(r['time_s']),float(a['time_s']),abs_tol=1.e-9)for r,a in zip(own,base)),'Device synchronization')
            f0=float(own[0]['signed_force_kN'])
            last_f,last_u,last_link=f0,0.,0.
            for row in own:
                t,f,u,v=map(float,(row['time_s'],row['signed_force_kN'],row['relative_displacement_m'],row['relative_velocity_m_s']))
                check(all(math.isfinite(x)for x in (t,f,u,v)) and row['device_kind']=='FVD','Device history')
                piston=u-(f-f0)/props['K']
                piston_work+=.5*(f+last_f)*(piston-last_u)
                derived.append((tag,t,f,u,v,piston))
                link_work+=.5*(f+last_f)*(u-last_link)
                last_f,last_u,last_link=f,piston,u
            spring_work+=(last_f**2-f0**2)/(2*props['K'])
        def stat(i):
            return extrema((r[i],r[1],str(r[0]))for r in derived)
        device=dict(count=len(requested),force_kN=stat(2),link_disp_m=stat(3),link_speed_m_s=stat(4),piston_stroke_m=stat(5),
             piston_signed_work_kJ=piston_work,stored_spring_kJ=spring_work,link_work_kJ=link_work,
             sign='Recorded local basicForce and gravity-relative node projections. Connection sign unqualified. Tiny startup strokes may be dominated by subtraction error.')
        with (d/'FVD.csv').open('w',newline='',encoding='utf8')as fp:
            w=csv.writer(fp)
            w.writerow(['tag','time_s','force_kN','link_disp_m','link_speed_m_s','piston_stroke_m'])
            w.writerows(derived)
    energy=load(p/'Energy_Balance.json')
    if device:
        check(abs(link_work-spring_work-piston_work)<1.e-10,'Link energy partition')
        device['work_error_kJ']=link_work-energy['final']['device_kJ']
        check(abs(device['work_error_kJ'])<1.e-10,'Device work cross-check')
    result=dict(layout=info['layout'],model_sha256=info['model_sha256'],approval=False,scope=info['scope'],limitation=info['limitation'],
        event=summary['pair_id'],orientation=summary['orientation'],full_s=39.96,accepted_s=gate['achieved_time_s'],increments=len(base)-1,clock=gate,
        elapsed_s=summary['elapsed_s'],total_wall_s=load(d/'Elapsed.json')['elapsed_s'],tolerance=summary['convergence_tolerance'],recovery=summary['recovery_strategy'],
        convergence={k:diag.get(k,0)for k in ('accepted_steps','attempts','relaxed_tolerance_steps','max_convergence_iterations','minimum_accepted_dt_s')},
        recorders=streams,modal={k:v for k,v in mode.items() if k.startswith(('mode_count','model_period','Tn90_','ninety_percent'))},
        frame_model=summary['frame_model'],wall_model=summary['wall_model'],plate_shells=steel['wall_shells_with_steel_plate'],
        frame_section_count=steel['frame_sections'],confined_extra_wall_ends=steel['pier_ends_confined_beyond_the_design'],RC_segments=steel['frame_elements'],coupling_hinges=len(idx['coupling_hinges']),devices=device,
        support_gravity_kN=locked['support_vertical_reaction_kN'],gravity_error_percent=locked['equilibrium_error_percent'],
        directions=directions,base_history_sha256=digest(p/'BaseShear_RoofDisplacement_XY.csv'),
        energy={k:energy.get(k)for k in ['status','max_relative_error','tolerance','time_of_max_error_s','final']},
        bar_sha256=info['bar_sha256'],unsupported_count=len(idx['unavailable_responses']))
    save(d/'Signed.json',result)
    print('READBACK',result['increments'],result['accepted_s'],result['energy'],flush=True)
    return result
if __name__=='__main__':verify(Path(sys.argv[1]))
