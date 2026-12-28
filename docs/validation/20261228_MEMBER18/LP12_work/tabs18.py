from pathlib import Path
import math, json,shutil
from collections import Counter,defaultdict
out=Path('v18');out.mkdir(exist_ok=True)
import csv
def read(n):
 rows=list(csv.DictReader(Path(n+'.csv').open(encoding='utf-8-sig')))
 def cast(v):
  if v=='':return None
  try:return float(v)
  except:return v
 return [{k:cast(v) for k,v in r.items()}for r in rows]
def mx(q,n):return max(r[n] for r in q)
def sm(q,n):return int(sum(r[n]for r in q))
def select(q,keys):return [[r[k]for k in keys.split()]for r in q]
tabs={}
def add(name,title,note,heads,width,rows,formats='',ht=14):
 heads=heads.split('|');width=list(map(int,width.split()))
 assert len(heads)==len(width) and all(len(t)==len(width)for t in rows),name
 tabs[name]=dict(title=title,note=note,heads=heads,width=width,rows=rows,formats=formats,ht=ht)

def save(n,q):
 with (out/(n+'.csv')).open('w',newline='',encoding='utf8')as f:
  w=csv.DictWriter(f,fieldnames=list(q[0]),lineterminator='\n');w.writeheader();w.writerows(q)
load=lambda p:json.loads(p.read_bytes())
for folder in ['Study18','FVD18','Axial18']:
 for f in Path('../'+folder).glob('*.csv'):shutil.copyfile(f,out/f.name)
rows=read('v18/MemberChecks');win=read('v18/Windows')
assert len(rows)==542 and len(win)==16 and all(w['archive_sha256']for w in win)
assert all(len(set(i['run'] for i in rows if i['layout']==m))>=2 for m in {r['layout'] for r in rows})
rows.sort(key=lambda i:(['OVER','REVIEW','NO DATA','WITHIN','N/A'].index(i['status']),-(i['ratio']or 0),i['layout']))
ax=read('v18/M6_Loma_Prieta_Axial_summary');legs=read('v18/M6_Loma_Prieta_Axial_replay')
dv=read('v18/FVD_windows');lv=read('v18/FVD_levels')
ch=read('../LP17/Loma_FVD_changes')
ch=[i for i in ch if i['extent']=='as_saved' and i['reference']!='M0']
save('Loma_FVD_changes',ch)
b=Path('../Taper17')
old=b/'Cases/M0/09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/20261228_222242_771221'
ids=load(b/'Build/BuiltM0.json')
m0=[]; modes=[]
for state in ('ULS','SLS'):
 ray=load(old/('RAYLEIGH_'+state)/'Rayleigh_Check.json')
 d=load(old/('DRIFT_'+state)/'ESM_Drift_and_PDelta.json')
 for c in (ray,d):assert c['model_sha256']==ids['model_sha256']and c['config_sha256']==ids['config']
 for a in 'XY':
  e=d['esm_axes'][a];z=ray['axes'][a];t=d['summary'][a]
  assert abs(e['adopted_s']-min(1.25*z['empirical_s'],z['rayleigh_s']))<1e-6
  m0.append(dict(layout='M0',state=state,axis=a,empirical_s=z['empirical_s'],cap_s=1.25*z['empirical_s'],rayleigh_s=z['rayleigh_s'],adopted_s=e['adopted_s'],static_kN=e['base_shear_kN'],ESM_drift=t['design_drift'],drift_limit=t['limit'],storey=t['storey'],pdelta_at_drift=t['pdelta_ratio_at_worst_storey'],theta_max=t['theta_max'],purpose='Eligible' if e['eligible'] else 'Comparison only',model_sha256=ids['model_sha256']))
 for directory,n in [(b/f'M0_first{num}',num) for num in (40,48,96,160,240)]+[(b/'Cases/M0',None)]:
  paths=list((directory/'04_MODAL/RUNS'/state).rglob('NBC105_Modal_V111.json'))
  if not paths:continue
  path,=paths
  z=load(path)
  if n is None:n=z['returned_modes']
  assert z['returned_modes']==n and z['model_sha256']==ids['model_sha256']
  for a in 'XY':
   mass=z['cumulative_U'+a+'_percent']
   modes.append(dict(layout='M0',state=state,axis=a,modes=n,mass_pct=mass,threshold_pct=90,coverage='Within' if mass>=90 else 'Below',model_sha256=ids['model_sha256']))
spectrum=[]
for state in ('ULS','SLS'):
 files=list((b/'Cases/M0/05_MRSM/RUNS'/state).rglob('MRSM_Results_V132.json'))
 if not files:continue
 source,=files; data=load(source)
 assert set(data)=={a+'_E'+q for a in 'XY'for q in ('0','minus','plus')}
 for label,case in sorted(data.items()):
  assert case['model_sha256']==ids['model_sha256'] and case['limit_state']==state and case['mass_participation_percent']>=90
  assert len(case['stories'])==25 and case['modal_support_recovery']=='GRAVITY_TANGENT'
  peak=max(case['stories'],key=lambda f:f['design_drift_ratio'])
  col=case['scaled_modal_base_shear_kN']
  assert abs(case['reference_ESM_base_shear_kN']-next(j['static_kN']for j in m0 if j['state']==state and j['axis']==label[0]))<.01
  spectrum.append(dict(layout='M0',state=state,case=label,modes=len(case['modal_rows']),mass_pct=case['mass_participation_percent'],raw_kN=case['unscaled_modal_base_shear_kN'],force_factor=case['force_scale'],scaled_kN=col,peak_drift=peak['design_drift_ratio'],limit=float(read(str(source.parent/(state+'_'+label+'_Drift_V132')))[0]['limit_ratio']),floor=peak['story_number'],support_kN=case['scaled_support_base_shear_kN'],status=case['status'],model_sha256=case['model_sha256']))
save('Taper17_M0_MRSM',spectrum)
save('Taper17_M0_ESM',m0);save('Taper17_M0_modal',modes)
add('Decision','M0–M6    /    Where the member checks need review','Depth650 P36 • 16 completed ULS windows. The live model is unchanged. Taper17 results are reported separately.','Question|Evidence|Finding|Implication','25 34 30 48',[
 ['Can the sizes be finalized?','304 project screens from 16 completed windows','No screen above 1','132 comparisons exceed a reference. Six plate interactions have no concurrent forces.'],
 ['Where is the closest screen?','M5 • Loma Prieta XY • storey 2','Wall pier 0.91613','Y12_Z4-8_X6-12 at 7.6625 s. The concrete-only comparison uses a different basis.'],
 ['Does axial restraint matter?','M6 • 40 receiver segments in each orientation','Median shear ×1.855 XY and ×1.925 YX','Same end rotations. The whole-building response can redistribute forces. Keep the production setting.'],
 ['Are the dampers active?','160 device histories • Loma Prieta','M6 dashpot work 6.27% XY and 7.74% YX of input','Peak force on storey 25 and peak movement on storey 13. Responses vary by axis.'],
 ['Which plate needs attention?','M6 • Loma Prieta XY • floor 1','N–M–V reference 1.90237','Check concurrent recovery and composite force transfer at X6_Z0-2.5_X6-8.'],
 ['Change waiting jobs?','Taper17 • 55/55/45/45 then 36 mm','Hold for matched evidence','M0 ULS reached 95.30% X and 93.13% Y mass at 96 modes. The ULS spectrum and other layouts remain open.']],ht=53)
add('Checks','Member checks    /    Governing locations and receiver segments','Filter by layout, earthquake, orientation and member. OVER means a project screen exceeds its limit. REVIEW is an above-reference comparison. Blank values are unavailable. Record s is the original earthquake time.','Case|Earthquake|Dir|Member|Result|D/C|Basis|Storey|Object or pier|Check|Record s|Demand|Limit or ref.|Unit|Part|Remark|Interpretation|Run','9 16 7 18 15 12 17 9 35 31 12 15 15 24 8 55 55 47',select(rows,'layout earthquake direction member status ratio role storey object check time_s demand capacity unit part remark basis run'),'G:u L:u M:u N:u',59)
calc=[]
for a in ['XY','YX']:
 z=next(i for i in dv if i['layout']=='M6' and i['direction']==a)
 n=6+len(calc)
 calc.extend([['Input',a+' implied viscous work','kJ',z['dashpot_implied_kJ'],'M6 • FVD work'],['Input',a+' signed input','kJ',z['signed_input_kJ'],'Loma Prieta truncated window'],['Result',a+' share of input','%',f'=100*E{n}/E{n+1}','Input energy differs by configuration.']])
for a in ['XY','YX']:
 a=a[0];z=next(i for i in modes if i['state']=='ULS' and i['axis']==a and i['modes']==40)
 n=6+len(calc)
 calc.extend([['Input','Effective mass '+a+' • first 40 modes','%',z['mass_pct'],'Taper17 M0 ULS'],['Input','Mass target','%',90,'NBC 105:2025 §7.3'],['Result',a+' margin','pp',f'=E{n}-E{n+1}','A negative margin requires more modes.']])
add('Recalculate','Calculation checks    /    M6 damper work and M0 modal mass','Blue numbers are source inputs. Shaded results are Excel formulas. These examples are independent of the live model.','Type|Quantity|Unit|Value|Evidence','16 38 10 19 49',calc,'E:u',23)
add('Axial','M6    /    Receiving beams at the inverted-V apexes','One replay per segment with the same rotations. Median ratios are taken over individual segments. Maxima may occur on different segments. Native bar yield is a reference, not a collapse limit.','Dir|Floor|Segments|At yield|Max strain / yield|Median V factor|Median M factor|0.00001 N kN|1.0 N kN|0.00001 V kN|1.0 V kN|0.00001 M kNm|1.0 M kNm|Peak V error %|Peak M error %','8 10 11 11 14 13 13 15 15 15 15 15 15 13 13',select(ax,'direction storey segments native_segments_at_yield native_worst_bar_ratio median_held_over_soft_Vz_kN median_held_over_soft_My_kNm soft_Ncomp_kN held_Ncomp_kN soft_Vz_kN held_Vz_kN soft_My_kNm held_My_kNm max_peak_error_pct_vs_native_peak_shear_kN max_peak_error_pct_vs_native_peak_moment_kNm'),'F:d G:d H:d I:d J:m K:m L:m M:m N:m O:d P:d',21)
add('Receivers','M6    /    All 80 beam segment replays','Loma Prieta. N is peak compression. V and M are absolute peak shear and end moment. Native bar strain is from the original all-step solver output. Replays prescribe the recorded rotations at 0.02 s spacing.','Dir|Floor|Axis|Apex|Beam|Element|Width mm|Depth mm|Native strain / yield|0.00001 N kN|1.0 N kN|0.00001 V kN|1.0 V kN|0.00001 M kNm|1.0 M kNm|V factor|M factor','8 8 8 10 10 11 11 10 14 15 15 15 15 15 15 11 11',select(legs,'direction level axis apex beam element width_mm depth_mm native_bar_strain_to_yield soft_Ncomp_kN held_Ncomp_kN soft_Vz_kN held_Vz_kN soft_My_kNm held_My_kNm held_over_soft_Vz_kN held_over_soft_My_kNm'),'J:d K:d L:m M:m N:m O:m P:m Q:d R:d',19)
add('FVD work','Loma Prieta    /    Work by layout','A zero device count means a conventional layout. Dashpot work is inferred from the model. The first-mode frequency index also depends on modal mass and shape.','Case|Dir|From s|To s|Legs|Reference|T1 s|Δ ω1² %|Input kJ|Terminal kJ|Viscous kJ|Viscous / input %|Floor 13 %|Floor 25 %|Common motion %','8 8 10 10 8 12 10 12 15 15 15 14 10 10 12',select(dv,'layout direction start_s end_s devices reference first_mode_s relative_omega1_sq_change_pct signed_input_kJ terminal_kJ dashpot_implied_kJ dashpot_pct_input level13_pct level25_pct common_pct'),'H:d I:d J:m K:m L:m M:d N:d O:d P:d',20)
add('Device peaks','Loma Prieta    /    Separate force and movement locations','Peak force and travel can occur on different dampers and at different times. Vertical work is inferred from the axial and horizontal motions. Negative contributions counteract horizontal work.','Case|Dir|Floor|Axis|Legs|Work kJ|Share %|Horizontal kJ|Rotation kJ|Vertical kJ|Force kN|Device|At s|Travel mm|Device|At s','9 8 8 8 9 13 11 14 13 12 12 11 11 13 11 11',select(lv,'layout direction level axis devices terminal_kJ share_of_terminal_pct translation_kJ rotation_kJ z_inferred_kJ force_peak_kN force_tag force_record_s travel_peak_mm travel_tag travel_record_s'),'G:m H:d I:m J:d K:m L:m N:u O:d Q:u',21)
add('Response','Loma Prieta    /    Changes from matched braced layouts','Negative values indicate a smaller absolute peak. Within each record orientation compare the same time interval. CHS legs are replaced, so the changes include both damping and stiffness effects.','Dir|Axis|Reference|Damped|Edge drift Δ %|Master drift Δ %|Roof Δ %|Edge roof Δ %|Base shear Δ %|Cut Δ %','10 10 13 13 15 15 15 15 15 15',select(ch,'direction axis reference with_FVD edge_drift_pct_change_pct master_drift_pct_change_pct top_mm_change_pct edge_top_mm_change_pct base_kN_change_pct cut_abs_kN_change_pct'),'F:d G:d H:d I:d J:d K:d',20)
add('Taper17','Separate candidate    /    M0 equivalent static results','Taper17 gravity load 353,915.87 kN. Storeys 13 and 25 are 3.8 m, the rest 4.0 m. ULS static results are comparisons for this 99.6 m building. Check response spectra and independent frame strength before sizing.','Case|State|Axis|Empirical s|Cap s|Rayleigh s|Adopted s|Shear kN|Drift|Limit|Floor|P–Δ factor|Max θ|Use','9 9 8 13 12 12 12 14 13 13 9 13 12 24',select(m0,'layout state axis empirical_s cap_s rayleigh_s adopted_s static_kN ESM_drift drift_limit storey pdelta_at_drift theta_max purpose'),'E:z F:z G:z H:z I:m J:p K:p M:z N:z',21)
add('Modal mass','Separate candidate    /    Taper17 M0 mass participation','Use the unrounded value. This page covers the modal mass test only. Increasing the mode count retains the same geometry, materials and loads.','Case|State|Axis|Modes|Mass %|Minimum %|Mass check','13 14 13 16 22 20 25',select(modes,'layout state axis modes mass_pct threshold_pct coverage'),'F:u',22)
add('Trace','Completed P36 windows    /    Evidence and identity','Run names match the exact Studio result folders. Windows.csv contains SHA-256 values for inputs and archives. Data are quick checks, not full records.','Case|Earthquake|Dir|Part|Run name|Archive SHA-256','8 16 8 8 56 77',select(win,'layout earthquake direction part run archive_sha256'),ht=25)
add('Spectra','Separate candidate    /    M0 gravity-loaded response spectra','Six signed and centred cases per complete state. The design drift is the largest across 25 floors for that case. A missing state is pending. Force scaling and results apply to Taper17 M0 alone.','Case|State|Motion|Modes|Mass %|Raw kN|Force scale|Scaled kN|Max drift|Limit|Floor|Support kN|Use','10 10 14 10 14 14 13 14 13 12 9 15 48',select(spectrum,'layout state case modes mass_pct raw_kN force_factor scaled_kN peak_drift limit floor support_kN status'),'F:u G:m H:z I:m J:p K:p M:m',34)
Path('v18tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf8')
print(len(tabs),len(rows),len(ch),[(i['state'],i['axis'],i['modes'],round(i['mass_pct'],4)) for i in modes])
