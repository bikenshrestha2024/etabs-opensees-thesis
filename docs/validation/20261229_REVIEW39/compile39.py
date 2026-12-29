"""Run from the repository root against the sibling Study39 working data."""
from review39_common import *

import re
def tab(s):return rows(study/(s+'.csv'))
u=study/'U55'
assembled=[];blocked=[];floor=[];screens=[];allplates=[]
primary=tab('Coupling/RevisedIntervals')
historical=[r for r in tab('Coupling/Intervals') if r['option']=='P36_archive']
assert {r['run']for r in primary}=={r['run']for r in rows(ref/'Windows.csv')}=={r['run']for r in historical}
method=rows(ref/'MethodStatus.csv')
for name in names:
    f=u/'Build'/('Built'+name+'.json')
    info=read(f)
    cfg,rc=config(name)
    path=u/'Cases'/name
    assert info['model_sha256']==sha(path/model) and sha(path/cfgfile)==info['config_sha256'] and read(path/cfgfile)==cfg
    assert info['parent']==rc['model_sha256']
    assert info['linked']==16 and info['plated_piers']==225
    assert math.isclose(info['delta_kN'],info['dead_kN']-rc['dead_kN']) and math.isclose(info['delta_kN'],info['active_Table5_kN']-rc['active_Table5_kN'])
    assembled.append(dict(**info,staged_sha256=sha(u/'Inputs'/name/cfgfile),old_dead_kN=rc['dead_kN'],seismic_change_pct=100*info['delta_kN']/rc['active_Table5_kN']))
    for pair in rows(rel/'Pairs.csv'):
        if pair['layout']!=name:continue
        assert pair['config_sha256']==sha(u/'Inputs'/name/cfgfile)
        link=read(path/'09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio'/info['model_sha256']/'Motions/Linked_Motions.json')
        assert [r['content_hash']for r in link['records']if r['event']==pair['event']]==[pair['A'],pair['B']]
        assert pair['cd']==('5200' if rc['FVD']else '')
        blocked.append(dict(layout=name,event=pair['event'],XY_start_s=pair['start_s'],duration_s=pair['duration_s'],body='55 mm verified',header='1500 mm only',fixed_cages='No revised joint model',interface='Restraint and slip unverified',motion='Samples match, scale open',readiness='HOLD',solver_started=False,model_sha256=info['model_sha256']))
    for lev in [13,25]:
        dev=[r for r in rows(rel/'Devices.csv') if r['layout']==name and int(r['storey'])==lev]
        if not dev:continue
        hist=[r for r in rows(h/'Devices/Pair/Devices.csv') if r['layout']==name and int(r['storey'])==lev]
        assert len(dev)==20 and len(hist)==120
        assert {r['frame'] for r in dev}=={r['frame'] for r in hist}
        assert all(r['Cd']=='5200' and r['alpha']=='0.4' for r in dev)
        def mx(k):return max(float(r[k]) for r in hist)
        floor.append(dict(layout=name,storey=lev,devices=len(dev),Cd=5200,alpha=.4,K_kN_m=design['K'],intervals=6,force_kN=mx('F_kN'),travel_mm=mx('travel_mm'),v_dash_m_s=mx('dash_speed_m_s'),peak_power_kW=mx('dash_power_kW'),energy_sum_kJ=sum(float(r['dash_kJ']) for r in hist),qualification='OPEN'))
    for r in primary:
        if r['layout']!=name:continue
        a=next(t for t in historical if t['run']==r['run'])
        screens.append(dict(layout=name,event=r['motion'],orientation=r['direction'],archived_nominal=a['sampled_NVM'],archived_id=a['object'],archived_time_s=a['event_s'],test_id=r['object'],test_time_s=r['event_s'],trial_nominal=r['sampled_NVM'],test_sample=float(r['sampled_NVM'])/.87,test_bound=float(r['max_bound'])/.87,upper_id=r['bound_beam'],run=r['run']))
assert len(assembled)==7 and len(blocked)==14 and len(floor)==4
save(rel/'Assembled.csv',assembled)
save(rel/'Readiness.csv',blocked)
save(rel/'UniformFVD.csv',floor)
save(rel/'HeaderComparison.csv',screens)
for srcname,tgt in [('Coupling/Revised','CouplingBands'),('Receivers/Tables/Summary','ReceiverStress'),('Receivers/Tables/Hooks','HookLength'),('Receivers/Tables/CHS','TubeSensitivity'),('Restraint/Revised/Options','ConnectorOptions'),('Spectrum/Motion','Spectra'),('Spectrum/Periods','Periods')]:
    save(rel/(tgt+'.csv'),tab(srcname))
save(rel/'Offset.csv',tab('Restraint/Offset/Options'))
m5=[r for r in tab('Restraint/Checks/Fallback') if r['cut']=='Y12_Z4-8_X6-12@4']
save(rel/'M5Plate.csv',m5)
for r in rows(ref/'Governing.csv'):
    for t in [36,55]:
        V=abs(float(r['total_kN']))
        L=float(r['width_m'])
        d=.9*.6*345*L*t
        allplates.append(dict(layout=r['layout'],event=r['earthquake'],axis=r['direction'],cut=r['cut'],time=r['peak_record_s'],L_m=L,t_mm=t,Fy_MPa=345,p36_kN=V,factored_kN=V*1.3,conditional_capacity_kN=d,screen=V*1.3/d,basis='P36 screen' if t==36 else 'Old action only'))
assert len(allplates)==84
save(rel/'PierScreens.csv',allplates)
disp=rows(ref/'Sizing.csv')
for r in disp:
    key=r['check']
    if key=='End force interaction':
        item=max([a for a in screens if a['layout']==r['layout']],key=lambda x:float(x['archived_nominal']))
        r.update(ratio=item['archived_nominal'],location=f"{item['event']} {item['orientation']} header {item['archived_id']}",source='REVIEW_39/HeaderComparison.csv',action='Sampled axial, shear and moment proxy at nominal strength. Review missed steps, torsion and anchorage.')
    if key=='Congested receiver sensitivity':
        r.update(source='REVIEW_39/ReceiverStress.csv',action='Fe500 alternative only. Inadequate hook depth in actual return. Verify seat, joint and load transfer.')
    if key=='Device qualification':
        r.update(source='REVIEW_39/UniformFVD.csv',action='Cd 5200, alpha 0.4 at every installed level. Verify force, travel, heat, hardware and support stiffness.')
    if key=='H6 applicability':
        r.update(source='REVIEW_39/ConnectorOptions.csv',action='P55 sensitivity. No demonstrated restraint, effective boundary geometry or edge load path.')
assert len(disp)==2786
save(rel/'Sizing.csv',disp)
shutil.copyfile(ref/'IFC.csv',rel/'IFC.csv')
print('Checks',len(blocked),len(allplates),len(disp),floor[-2:])
