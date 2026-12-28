"""Offline Loma Prieta verification for completed windows, 25-storey Depth650.
Run with the Cases directory as first argument, output directory as second argument.
This script reads existing results only, never an OpenSees domain or queued request.
"""
from pathlib import Path
import csv,json,sys,hashlib,os
from collections import Counter,defaultdict
for v in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):
 os.environ[v]='1'
import numpy as np
cases=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
if not __debug__ or out.is_relative_to(cases):raise ValueError("Keep assertions on and use a separate destination.")
out.mkdir(exist_ok=True,parents=True)
queue=cases/'Nonlinear_Queue'
def readj(p):return json.loads(p.read_bytes())
def dest(j):
 with Path(j['log']).open('rb') as f:
  p,=[Path(x[9:].strip()) for x in f.read(50000).decode('utf-8',errors='replace').splitlines() if x.startswith('[OUTPUT] ')]
 return p
def allj():
 # Keep this audit separate from subsequent full histories and sizing candidates.
 for q in ('20261227_182601','20261227_215741'):
  yield from readj(queue/q/'Status.json')['jobs']
done=[r for r in allj() if r['status']=='DONE' and r['pair']=='Loma Prieta']

assert len(done)==14 and len({(r['direction'],r['layout'])for r in done})==14
def rows(p):
 with p.open(encoding='utf-8-sig') as inF:return list(csv.DictReader(inF))
def save(name,lines):
 with (out/(name+'.csv')).open('w',encoding='utf-8-sig',newline='')as sink:
  wr=csv.DictWriter(sink,fieldnames=list(lines[0]),lineterminator='\n')
  wr.writeheader();wr.writerows(lines)
def read(name,chosen=None,align=True):
 p=f/(name+'.csv')
 with p.open(encoding='utf-8-sig')as h:
  names=next(h).strip().split(',')
  keep=[i for i,n in enumerate(names) if not chosen or chosen(n)]
  ar=np.loadtxt(h,delimiter=',',usecols=keep,ndmin=2)
 assert np.isfinite(ar).all()
 if align:assert max(abs(ar[:,0]-t))<1e-7
 return {names[i]:v for i,v in zip(keep,ar.T)}
def peak(v):return np.max(abs(v))
def maxrow(v):return np.unravel_index(np.argmax(abs(v)),v.shape)
def at(i):return round(t[i]+t0,7)
def rec(name):return readj(f/(name+'.json'))
def sha(p):
 with p.open('rb')as h:return hashlib.file_digest(h,'sha256').hexdigest()
def delta(x):return x-x[0]
def integral(y,x):return np.sum((y[1:]+y[:-1])*.5*np.diff(x,axis=0),axis=0)
def pct(v,b):return 100*(v/b-1)
resp=[];profiles=[];devices=[];access=[];comparisons=[];parts=[];energy=[];paired=[];loads=[];devfloors=[]
for j in sorted(done,key=lambda r:(r['direction'],r['layout'])):
 layout=j['layout'];di=j['direction'];run=dest(j);f=run/'NONLINEAR_RC'/di;sc=readj(run/'Completed.json')['summary']['cases'][0]
 assert sc['status']=='COMPLETED_TRUNCATED_TRIAL' and sc['orientation']==di and sc['pair_id']==j['pair']
 model=cases/layout/'OpenSees_Complete_Model_Data_V118.json'
 assert sha(model)==sc['model_sha256']
 data=readj(model)
 ds=sorted(data['diaphragms'],key=lambda d:d['storey_number'])
 cm=np.array([d['master_xyz']for d in ds])
 h=np.diff(np.r_[data['base_z_m'],cm[:,2]])
 assert len(h)==25 and np.allclose(h,[3.8 if k in (13,25) else 4 for k in range(1,26)])
 offsets=[]
 for k,d in enumerate(ds):
  loc=np.array([data['nodes'][str(n)]for n in d['slave_node_tags']])
  offsets.append(np.stack((loc.min(0),loc.max(0)))-cm[k])
 offsets=np.array(offsets)
 assert np.allclose(offsets[:,:,:2],[[[-18.,-9.],[18.,9.]]])
 names=dict(earthquake=j['pair'],direction=di,layout=layout)
 t0=sc['record_start_s']
 histories=read('Building_Nonlinear_history',lambda n: n=='time_s' or n.startswith(('ground','base_shear')) or n.endswith(('_UX_m','_UY_m','_RZ_rad','_drift_X','_drift_Y')),False)
 t=histories['time_s'];ns=len(t)
 assert t[0]==0 and np.all(np.diff(t)>0) and abs(t[-1]-sc['physical_time_s'])<1.e-8
 assert abs(t0-4.355)<1.e-7
 ff=rec('Full_Recorder_Index')
 assert ff['samples']==ns
 curve=read('BaseShear_RoofDisplacement_'+di)
 support=read('Support_Reaction_History',lambda n:n=='time_s' or n.endswith(('_FX_kN','_FY_kN')))
 supportids=rec('NLTHA_Active_Foundation_Supports')['active_tags']
 assert len(supportids)==32
 cut=read('Storey_Forces_History',lambda n:n=='time_s' or n.startswith(('S1_','S13_','S25_')) and n.endswith(('_VX_kN','_VY_kN')))
 bm=read('Base_Motion_Audit',lambda n:n=='time_s' or n.endswith(('_ordinary_kN','_mass_t')))
 E=read('Energy_Balance')
 eb=rec('Energy_Balance')
 src=rec('OpenSees_Bidirectional_Input_Commands')
 controls=rows(next(f.glob('Floor_Edge_Drift_*.csv')))
 pga_src=[]
 floor=lambda field:np.stack([histories[f'Storey_{k}_'+field] for k in range(1,26)],axis=1)
 rot=floor('RZ_rad')
 ddevices=rec('Supplemental_FVD_Installation')['devices'] if (f/'Supplemental_FVD_Installation.json').exists() else []
 assert len(ddevices)=={'M2':20,'M4':20,'M6':40}.get(layout,0)
 legs=rec('Buckling_Braces')['braces'] if (f/'Buckling_Braces.json').is_file() else []
 current={tuple(x['ends']) for x in legs}
 chs=Counter(r[1]for r in current)
 assert all(v==2 for v in chs.values()) and all(x['round']and abs(x['width_m']-.4064)<1e-8 and abs(x['wall_m']-.020)<1e-8 for x in legs)
 if ddevices:
  host=rec('Supplemental_FVD_Installation')
  assert host['host_policy']=='REPLACE' and len(host['removed_host_element_tags'])==len(ddevices)
  replaced={(d['node_i'],d['node_j'])for d in ddevices}
  assert not (current & replaced)and current|replaced==control and len(replaced)==len(ddevices)
 else:control=current
 assert abs(peak(E['error_kJ'])/peak(E['input_kJ'])-eb['max_relative_error'])<1e-7
 print(layout,di,ns,flush=True)
 for ii,axis in enumerate('XY'):
  a=histories[f'ground_Accel{axis}_m_s2']
  cmd=src['commands'][ii];source=Path(cmd['source_path'])
  if len(sys.argv)>3:source=Path(sys.argv[3])/source.name
  assert cmd['global_axis']==axis
  sg=np.loadtxt(source,skiprows=5,encoding='utf-8-sig')
  ag=sg[:,1]*cmd['path_factor_m_s2']
  pga_src.append(sha(source))
  match=peak(a-np.interp(t+t0,sg[:,0],ag))
  u=floor('U'+axis+'_m')
  # Linearized rigid diaphragm. Use coincident edge displacements at consecutive levels.
  edge=u[:,:,None]+rot[:,:,None]*(-1 if axis=='X' else 1)*offsets[None,:,:,1-ii]
  drift=np.diff(u,axis=1,prepend=0)/h
  dr=np.diff(edge,axis=1,prepend=0)/h[None,:,None]
  dierr=peak(drift-floor('drift_'+axis))
  err=max(abs(peak(dr[:,int(r['story_number'])-1,int(r['edge'])-1])-float(r['design_drift_ratio']))for r in controls if r['axis']==axis)
  assert max(dierr,err,abs(peak(dr)-sc['max_floor_edge_drift_'+axis]),abs(peak(drift)-sc['max_story_drift_'+axis]))<1e-8
  top=u[:,-1]
  assert peak(top-curve['roof_U'+axis+'_m'])<1e-7
  assert abs(peak(top)-sc['peak_roof_U'+axis+'_m'])<1e-7
  v=histories['base_shear_'+axis+'_kN']
  assert peak(v-curve['base_shear_'+axis+'_kN'])<1e-6 and abs(peak(v)-sc['peak_base_shear_'+axis+'_kN'])<1e-6
  ve=delta(sum(support[f'N{n}_F{axis}_kN']for n in supportids))
  def total(kind,field):
   return sum(r for n,r in bm.items() if n.startswith(kind) and n.endswith('_'+axis+'_'+field))
  A=delta(total('Support','ordinary_kN'));B=delta(total('Mesh','ordinary_kN'))
  imposed=delta(a)*(total('Support','mass_t')+total('Mesh','mass_t'))
  C=cut[f'S1_total_V{axis}_kN']
  it=np.argmax(abs(C))
  wall=cut[f'S1_walls_V{axis}_kN'];frame=cut[f'S1_columns_V{axis}_kN']
  # GUI uses -A. Cut additionally sees mesh forces and the base mass increment.
  gap=A+B-imposed-C
  k0,i0,l0=maxrow(dr);k2=abs(top).argmax();k3=abs(v).argmax()
  loads.append(names|dict(axis=axis,record_time_s=at(it),signed_cut_kN=C[it],wall_kN=wall[it],column_kN=frame[it],wall_pct=100*wall[it]/C[it],column_pct=100*frame[it]/C[it],cut_minus_groups_abs_max_kN=peak(C-wall-frame),support_vs_history_kN=peak(ve+v),motion_vs_history_kN=peak(A+v),mesh_abs_max_kN=peak(B),mass_ground_abs_max_kN=peak(imposed),raw_difference_kN=peak(A-C),adjusted_difference_kN=peak(gap),adjusted_pct=100*peak(gap)/peak(C),drift_check_abs=err,master_drift_abs=dierr,input_error_m_s2=match,ground_file=source.name,ground_sha256=pga_src[-1]))
  for extent,limit in [('as_saved',t[-1]),('common_5.5s',5.5)]:
   idx=t<=limit+1.e-8
   assert abs(t[idx][-1]-limit)<1e-8
   kr,ir,lr=maxrow(dr[idx]);kt=abs(top[idx]).argmax();kv=abs(v[idx]).argmax()
   resp.append(names|dict(axis=axis,extent=extent,start_s=t0,end_s=at(np.where(idx)[0][-1]),edge_drift_pct=100*peak(dr[idx]),edge_level=ir+1,edge=lr+1,drift_s=at(kr),master_drift_pct=100*peak(drift[idx]),top_mm=peak(top[idx])*1000,top_s=at(kt),top_at_drift_mm=top[kr]*1000,drift_at_top_pct=peak(dr[kt])*100,edge_top_mm=peak(edge[idx,-1])*1000,base_kN=peak(v[idx]),base_s=at(kv),cut_abs_kN=peak(C[idx]),ground_peak_m_s2=peak(a[idx])))
  for i in range(25):
   kd,ld=maxrow(dr[:,i,:]);ku=abs(u[:,i]).argmax()
   profiles.append(names|dict(axis=axis,storey=i+1,z_m=cm[i,2],height_m=h[i],peak_U_mm=1000*peak(u[:,i]),peak_U_s=at(ku),master_drift_pct=100*peak(drift[:,i]),edge_drift_pct=100*peak(dr[:,i,:]),edge_time_s=at(kd),U_at_top_peak_mm=1000*u[k2,i],master_drift_at_top_pct=100*drift[k2,i],U_at_drift_peak_mm=1000*u[k0,i],signed_drift_at_peak_edge_pct=dr[k0,i,l0]*100,U_at_base_peak_mm=1000*u[k3,i]))
  for level in (13,25):
   pref=f'S{level}_';tot=cut[pref+'total_V'+axis+'_kN'];kt=abs(tot).argmax();flr_idx=level-1
   groups={name:cut[pref+name+'_V'+axis+'_kN']for name in ('walls','columns','braces','dampers','links')}
   assert peak(tot-sum(groups.values()))<.001
   parts.append(names|dict(axis=axis,level=level,U_axis_peak_mm=peak(u[:,flr_idx])*1000,translation_gap_mm=peak(drift[:,flr_idx])*h[flr_idx]*1000,drift_pct=100*peak(dr[:,flr_idx]),peak_story_kN=peak(tot),record_time_s=at(kt),**{k+'_at_peak_kN':v1[kt]for k,v1 in groups.items()},max_device_kN=peak(groups['dampers']),max_device_to_peak_pct=100*peak(groups['dampers'])/peak(tot)))

 assert max(loads[-2]['input_error_m_s2'],loads[-1]['input_error_m_s2'])<1.e-6
 assert max(loads[-2]['support_vs_history_kN'],loads[-1]['support_vs_history_kN'])<1.e-4
 w=0.;pw=0.;dash=0.;spr=0.;fpeak=0.;upe=0.;vpe=0.;ne=0
 if ddevices:
  traces=read('Device_Accepted_Step_History',lambda n:n in ('time_s','element_tag','relative_displacement_m','relative_velocity_m_s','signed_force_kN'),False)
  result={r['element_tag']:r for r in rec('Device_Demand_Summary')}
  grouped=defaultdict(list)
  for dev in ddevices:
   tag=dev['tag'];sel=traces['element_tag']==tag
   ts=traces['time_s'][sel]
   assert len(ts)==ns and peak(ts-t)<1.e-7
   disp=traces['relative_displacement_m'][sel];vel=traces['relative_velocity_m_s'][sel];force=traces['signed_force_kN'][sel]
   cfg=dev['parameters'];ck=cfg['K'];cd=cfg['Cd'];alpha=cfg['alpha'];assert alpha==.4 and cd==5200
   F=peak(force);stroke=peak(disp);Vmax=peak(vel)
   xi,xj=[np.array(data['nodes'][str(dev['node_'+k])])for k in ('i','j')]
   axis=dev['axis'];kk='XY'.index(axis);level=dev['storey'];i=level-1
   chord=xj-xi;L=np.linalg.norm(chord);sin=chord[2]/L;cos=chord[kk]/L
   assert abs(abs(chord[kk])-3)<1.e-9 and abs(chord[2]-3.8)<1.e-8 and abs(chord[1-kk])<1.e-9
   assert dev['node_i']in ds[i-1]['slave_node_tags']and dev['node_j']in ds[i]['slave_node_tags']
   def proj(n,p):
    return histories[f'Storey_{n+1}_U{axis}_m']+(1 if kk==1 else -1)*(p[1-kk]-cm[n,1-kk])*rot[:,n]
   horiz=(proj(i,xj)-proj(i-1,xi))*cos
   term=(disp-horiz)/sin
   work=integral(force,disp);power=integral(force*vel,t)
   # Inverse material law is a diagnostic. A Maxwell link can also store elastic work.
   vd=np.sign(force)*(abs(force)/cd)**(1/alpha)
   diss=integral(force*vd,t);elastic=(force[-1]**2-force[0]**2)/(2*ck)
   imp=disp-force/ck;devpeak=peak(imp);cause=work-diss-elastic
   rs=result[tag]
   assert abs(F-rs['peak_force_kN'])<1.e-6 and abs(stroke-rs['peak_displacement_m'])<1.e-7 and abs(Vmax-rs['peak_velocity_m_s'])<1.e-7
   assert abs(work-rs['signed_force_displacement_work_kNm'])<1e-6
   w+=work;pw+=power;dash+=diss;spr+=elastic;fpeak=max(fpeak,F);upe=max(upe,stroke);vpe=max(vpe,Vmax);ne+=int(work>0)
   devices.append(names|dict(tag=tag,axis=axis,level=level,apex=dev['node_j'],foot=dev['node_i'],frame=dev['source_frame'],length_m=L,sign_cos=cos,K_kN_m=ck,Cd=cd,alpha=alpha,peak_force_kN=F,time_force_s=at(abs(force).argmax()),terminal_mm=stroke*1000,terminal_velocity_m_s=Vmax,implied_internal_travel_mm=devpeak*1000,implied_dashpot_peak_m_s=peak(vd),horizontal_projected_mm=peak(horiz)*1000,inferred_vertical_gap_mm=peak(term)*1000,work_kJ=work,power_integral_kJ=power,implied_dashpot_kJ=diss,spring_change_kJ=elastic,residual_kJ=cause,projection_work_kJ=integral(force,horiz)))
   grouped[(level,axis)].append((dev,force,cos,work,disp,term,diss))
  for (level,ax),q in sorted(grouped.items()):
   vf=sum(z[1]*z[2] for z in q)
   registered=cut[f'S{level}_dampers_V{ax}_kN']
   check=peak(delta(vf)+registered)
   assert check<.001
   it=abs(vf).argmax()
   total_at_force=cut[f'S{level}_total_V{ax}_kN'][it]
   for node in sorted(set(z[0]['node_j']for z in q)):
    pair=[z for z in q if z[0]['node_j']==node]
    assert len(pair)==2 and abs(pair[0][2]+pair[1][2])<1.e-10
    Fh=sum(z[1]*z[2]for z in pair)
    Fv=sum(z[1]*3.8/L for z in pair)
    paired.append(names|dict(level=level,axis=ax,node=node,tag1=pair[0][0]['tag'],tag2=pair[1][0]['tag'],horizontal_kN=peak(Fh),vertical_kN=peak(Fv),combined_work_kJ=sum(z[3]for z in pair),common_terminal_peak_mm=500*peak(pair[0][4]+pair[1][4]),opposing_terminal_peak_mm=500*peak(pair[0][4]-pair[1][4])))
   devfloors.append(names|dict(level=level,axis=ax,devices=len(q),force_sum_projected_peak_kN=peak(vf),recorded_kN=peak(registered),error_kN=check,record_time_s=at(it),signed_device_kN=registered[it],total_at_device_peak_kN=total_at_force,other_components_kN=total_at_force-registered[it],work_kJ=sum(z[3]for z in q),implied_dashpot_kJ=sum(z[6]for z in q),share_of_fvd_pct=100*sum(z[3]for z in q)/w))
  assert abs(w-E['device_kJ'][-1])<1.e-2
 energy.append(names|dict(start_s=t0,end_s=at(-1),states=ns,FVD_count=len(ddevices),positive_work=ne,force_kN=fpeak,terminal_mm=1000*upe,speed_m_s=vpe,force_stroke_work_kJ=w,power_work_kJ=pw,dashpot_kJ=dash,spring_kJ=spr,FVD_gap_kJ=w-dash-spr,registered_device_kJ=E['device_kJ'][-1],device_pct_input=100*w/E['input_kJ'][-1],dashpot_pct_input=100*dash/E['input_kJ'][-1],input_kJ=E['input_kJ'][-1],gravity_kJ=E['gravity_work_kJ'][-1],rayleigh_kJ=E['rayleigh_kJ'][-1],kinetic_kJ=E['kinetic_kJ'][-1],strain_hysteretic_kJ=E['strain_hysteretic_kJ'][-1],energy_error_pct=100*peak(E['error_kJ'])/peak(E['input_kJ']),first_mode_s=sc["periods_inspected_s"][0],brace_count=len(legs),rayleigh_a_per_s=sc["rayleigh_alphaM"],rayleigh_b_s=sc["rayleigh_betaKcomm"]))
 access.append(names|dict(record_sha256=sc['record_sha256'],model_sha256=sc['model_sha256'],states=ns,source_step_s=cmd['path_dt_s'],original_duration_s=sc['full_record_duration_s'],start_s=t0,end_s=at(-1),history_sha256=sha(f/'Building_Nonlinear_history.csv'),base_sha256=sha(f/'Support_Reaction_History.csv'),device_sha256=sha(f/'Device_Accepted_Step_History.csv')if ddevices else None))
for extent in ('as_saved','common_5.5s'):
 for di in ('XY','YX'):
  for axis in ('X','Y'):
   mapped={r['layout']:r for r in resp if r['extent']==extent and r['direction']==di and r['axis']==axis}
   for odd,even in [('M1','M2'),('M3','M4'),('M5','M6'),('M0','M2'),('M0','M4'),('M0','M6')]:
    y=mapped[even];x=mapped[odd]
    comparisons.append(dict(earthquake='Loma Prieta',direction=di,axis=axis,extent=extent,reference=odd,with_FVD=even,**{k+'_change_pct':pct(y[k],x[k])for k in ('edge_drift_pct','master_drift_pct','top_mm','edge_top_mm','base_kN','cut_abs_kN')}))
assert len(resp)==56 and len(devices)==160 and len(paired)==80 and len(profiles)==700
assert len({r['record_sha256']for r in access})==1
assert all(len({r['ground_sha256']for r in loads if (r['axis']=='X')==(r['direction']==d)})==1 for d in ['XY','YX'])
for name,table in [('Loma_response',resp),('Loma_FVD_changes',comparisons),('Loma_energy',energy),('Loma_load_path',loads),('Loma_floor_profiles',profiles),('Loma_outrigger_shear',parts),('Loma_devices',devices),('Loma_FVD_by_axis',devfloors),('Loma_FVD_pairs',paired),('Loma_manifest',access)]:
 save(name,table)
