from pathlib import Path
import math, json,shutil
from collections import Counter,defaultdict
out=Path('v20');out.mkdir(exist_ok=True)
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
checks=read('../Study20/MethodChecks')
peaks=read('../Trace20/BeamWindows');w=read('../Trace20/WallM5')[0]; trials=read('../Study20/M0/Trial')
short=read('../FVD20/shortlist');fd=read('../FVD20/baseline');br=read('../Trace20/Beam287')
cl=read('../Elastic20/LinearChecks');base=read('../Elastic20/M0_spectrum_bases')
assert len(cl)==491 and len(peaks)==17 and len(checks)==1121 and len(trials)==7
for file in ('MethodChecks','Windows'):
 shutil.copyfile('../Study20/'+file+'.csv',out/(file+'.csv'))
for folder,files in [('Trace20','Beam287 BeamWindows WallM5 WallSamples'),('Elastic20','LinearChecks LinearSources M0_spectrum_bases M0_frame_envelopes'),('FVD20','baseline by_group shortlist splits'),('Study20/M0','Trial Local Groups')]:
 for f in files.split():
  shutil.copyfile('../'+folder+'/'+f+'.csv',out/(('FVD_' if folder=='FVD20' else 'Taper17_' if folder.startswith('Study')else '')+f+'.csv'))
add('Decision','P36 member checks and the Taper17 alternative','28 December 2026  •  The first five rows use P36. The last row is a separate design. Only a screen D/C above 1 fails that specific screen. A high reference ratio calls for review.',
'Scope|Governing value|Interpretation|What the evidence supports','19 27 25 65',[
['Gravity and frame','0.465742 / 0.993493','Within screens','Gravity controls at M2 column 20. Independent frame flexure controls at M6 beam 623, storey 8.'],
['ESM','0.999757 ULS','Within reference','M2 beam 458 at storey 22 has very little reserve. ULS static forces are a comparison for this tower.'],
['MRSM','0.960112 ULS','Within screen','M5 coupling beam X12_Z14.5_gap14-16 at storey 4 controls the direct screens. Elastic plate force sharing remains an estimate.'],
['NLTHA','323 within screens','Open','17 short windows. 195 reference exceedances, 6 missing checks. First yield requires review. Full deformation, force and composite checks remain open.'],
['FVD trial','Cd 5,700 / 4,700','Prescribed motion','M6 work rises about 1.6% but the peak vertical pair load rises too. Keep Cd 5,200 in the current run.'],
['Taper17 M0','1.000354 ESM','Two flags','Beam ends 298 and 306. See Bar trials for local corrections. No P36 window verifies these sections.']
],ht=47)
summary=[]
for method in ('Gravity','ESM','MRSM','Frame 25%','NLTHA'):
 for state in ('ULS','SLS'):
  for role in ('Screen','Comparison'):
   for fam in ('Beam','Column','Shear wall','Steel plate','Coupling beam','Brace','FVD'):
    sub=[x for x in checks if (x['method'],x['state'],x['role'],x['member'])==(method,state,role,fam)]
    if not sub:continue
    v=max(sub,key=lambda x:x['ratio'])
    summary.append(dict(method=method,state=state,member=fam,basis=role,rows=len(sub),over=sum(x['ratio']>1 for x in sub),peak=v['ratio'],layout=v['layout'],storey=v['storey'],location=v['object'],check=v['check'],source=v['run']))
save('Summary',summary)
add('Summary','P36  |  Governing locations by analysis method','Filter by method, limit state and member. Counts refer to checks. Repeated locations and different reference checks are included. No row means no independent verdict. FVD forces require motion.',
'Method|State|Member|Basis|Rows|Above 1|Peak ratio|Layout|Storey|Location|Check|Combination or window','13 8 18 15 9 10 14 9 10 32 31 45',select(summary,'method state member basis rows over peak layout storey location check source'),'H:u',34)
chosen=[x for x in short if x['layout']=='M6'];a=chosen[0];b=chosen[1];r=next(x for x in br if x['element']==100397 and x['end']=='J' and x['corner']=='Bottom')
calc=[
['Input','Peak strain','mm/mm',r['max_strain'] if abs(r['max_strain'])>abs(r['min_strain']) else -r['min_strain'],'M6 Loma Prieta XY, beam 287, 100397 J bottom'],
['Input','Yield strain','mm/mm',r['fy_over_E'],'550 MPa divided by the recorded steel modulus'],
['Result','First yield reference','times','=E6/E7','No ultimate strain or fracture capacity in this ratio'],
['Input','Peak shear','kN',abs(w['peak_total_kN']),'M5 Loma Prieta XY, wall Y12_Z4-8_X6-12'],
['Input','RC stress ceiling','MPa',w['tau_max_MPa'],'0.62 times the square root of 45 MPa'],
['Result','Gross RC comparison','times','=E9*1000/(600*4800*E10)','Total shear on 600 × 4,800 mm effective area'],
['Input','Recorded motion','kJ',a['XY_dashpot_kJ'],'Uniform Cd replay, M6 XY'],
['Input','Revised split','kJ',b['XY_dashpot_kJ'],'Floor 13 at 5,700 and floor 25 at 4,700'],
['Result','Work gain','percent','=(E13/E12-1)*100','Fixed motion. Does not predict building drift.'],
['Input','Middle link use','ratio',trials[3]['local_links'],'Taper17 M0, four Ø40 bars and 300 mm pitch'],
['Input','Middle pitch','mm',250,'Six legs of Ø12. End links remain unchanged.'],
['Result','Revised link use','ratio','=E15*E16/300','Fixed demand with the same link area per set']]
add('Recalculate','Reproduce four ratios','Blue values are editable. The reference strain, factored shear rule, work change and link utilization answer different questions. Inputs come from Beam287, WallM5, FVD_shortlist and Taper17_Trial.',
'Type|Quantity|Units|Value|Source and meaning','14 29 15 20 59',calc,'E:u',29)
def verdict(x):
 if x['status'] in ('N/A','NO DATA'):return x['status']
 if x['role']=='Comparison':return 'Review ref.' if x['ratio']>1 else 'Within ref.'
 return 'Fail screen' if x['ratio']>1 else 'Pass screen'
for method in ('Gravity','ESM','MRSM','Frame 25%','NLTHA'):
 data=sorted([x for x in checks if x['method']==method],key=lambda x:(x['state']!='ULS',x['earthquake']or'',x['direction']or'',x['layout'],x['member'],x['check']))
 note={'Gravity':'Factored gravity. Project checks on original P36 members. Plate ratios rely on assumed composite action.',
 'ESM':'The ULS static method is a comparison for this tower. SLS ratios here are member force sensitivities. Service drift is a separate check.',
 'MRSM':'ULS screens and SLS force sensitivities. Modal envelopes are not simultaneous time histories. Plate force sharing is conditional.',
 'Frame 25%':'Independent frame with 25% lateral force and retained gravity. First order and P–Δ are distinguished. Joint and mechanism checks are separate.',
 'NLTHA':'17 completed P36 windows. Screen and reference ratios have separate columns. Yield, capacity comparisons and missing forces require review. Location is per check.'}[method]
 add(method,'P36  |  '+method+' results',note,'Case|State|Motion|Dir|Member|Result|Screen D/C|Ref. ratio|Floor|Object or segment|Check|Demand|Limit or ref.|Units|Record s|Combination or run|Basis|Remark',
 '8 8 15 7 17 15 14 14 9 31 32 16 15 18 12 49 59 57',
 [[x['layout'],x['state'],x['earthquake'],x['direction'],x['member'],verdict(x),x['ratio']if x['role']=='Screen'else None,x['ratio']if x['role']=='Comparison'else None,*select([x],'storey object check demand capacity unit time_s run basis remark')[0]]for x in data],
 'H:u I:u M:u N:u P:z',51)
add('Beam yield','P36  |  Peak bar strain in each short window','Each row searches 3,300 segments in 750 beams. First yield indicates inelastic demand. Separate peaks may occur at different times. A segment adjacent to a damper can peak at its other end.',
'Case|Motion|Dir|Floor|Beam|Tag|End|Bar|Strain|Yield strain|Ratio|Segments at yield|Beams at yield|Run',
'9 16 8 8 10 12 7 11 15 15 14 15 14 49',select(peaks,'layout earthquake direction storey member element end bar signed_peak_strain yield_strain yield_ratio segments_at_yield_or_above beams_at_yield_or_above run'),'J:u K:u L:u',30)
add('Beam 287','P36 M6  |  Loma Prieta XY, storey 13','Absolute stress and strain peaks are independent. Node 3938 receives both FVD legs. The largest strain occurs at the support. Segment 100397 reaches its maximum away from that apex.',
'Tag|End|Bar|Node|Apex|Y (m)|Min strain|Max strain|Yield strain|Strain / yield|Stress MPa|Stress / fy',
'13 8 11 11 10 11 15 15 15 16 14 14',select(br,'element end corner node device_apex Y_m min_strain max_strain fy_over_E absolute_strain_over_yield absolute_peak_stress_MPa absolute_peak_stress_over_fy'),'G:m H:u I:u J:u K:u L:d M:u',17)
add('Wall M5','P36 M5  |  Loma Prieta XY, storey 2, Y12_Z4-8_X6-12','Sampled total and plate shear at the same time. The difference is a diagnostic. The exact total peak at 7.6625 s lies between samples. Missing axial force and moments prevent reconstructing composite interaction.',
'Record s|Window s|Total kN|Plate kN|Difference kN|Difference / gross RC','15 15 21 21 22 26',select(read('../Trace20/WallSamples'),'record_s window_s total_kN plate_kN remainder_kN remainder_RC_ratio'),'B:z C:z D:m E:m F:m G:u',15)
shutil.copyfile('../Study20/ULS.csv',out/'Taper17_ULS.csv')
add('ULS spectra','Taper17  |  M0 and M1 loaded spectrum results','Use unrounded mass for the 90% check. The force scale applies to actions. Drift uses the original displacement scale. The final column compares support shear and inertia.',
'Layout|Case|Modes|Mass %|Raw kN|Force scale|Scaled kN|Drift %|Floor|Error %','10 16 10 16 16 14 17 15 10 15',select(read('../Study20/ULS'),'layout case modes mass_pct raw_kN scale scaled_kN drift_pct floor support_error_pct'),'E:u F:m G:u H:m I:u K:u',18)
add('Taper17','Taper17 M0  |  Spectrum results by eccentricity','The loaded model gives drift and support forces. The separate first-order solution gives member combinations. Both bases must be retained. Signed force allocations include shell and constraint terms.',
'State|Case|Modes|Mass %|To 90%|Raw kN|Scale|Scaled kN|Drift %|Floor|Column %|Wall family %|First order modes|First order mass %',
'10 14 10 14 10 15 11 15 13 10 13 14 14 15',select(base,'state case gravity_tangent_modes gravity_tangent_mass_pct first_mode_to_90_pct gravity_tangent_raw_kN gravity_tangent_force_scale gravity_tangent_scaled_kN drift_pct storey column_CQC_contribution_pct wall_family_pct first_order_member_modes first_order_member_mass_pct'),'E:u G:m H:z I:m J:u L:z M:z O:u',19)
add('Bar trials','Taper17 M0  |  Beam 298 END and 306 START','Alternatives change both faces at two wall nodes. The suffix gives middle-zone spacing for six-leg Ø12 links. End links remain four-leg Ø10 at 100 mm. Fixed-force checks only. SCWB is a strength ratio with a minimum of 1.2.',
'Bars and pitch|mm² / face|d mm|Clear mm|Mr kNm|End flexure|Local links|All beams|Flags|Column PM|Column peak|Min SCWB|Joint flags',
'18 14 11 12 14 15 15 15 10 14 14 14 11',select(trials,'trial area_mm2 effective_mm clear_mm Mr_kNm local_flex local_links beam_peak beam_over column_PM column_peak min_SCWB joint_flags'),'C:m D:i E:m F:m G:u H:u I:u K:u L:u M:u',19)
add('Actions','Taper17 M0  |  Fixed-force trial by load group','Each trial has 25 building action sets and 16 independent frame sets. Flexure includes the project 1.05 allowance and torsion. The first-order MRSM combinations are separate from the 96-mode global response.',
'Case|Trial|Action group|Beam flexure|Column P–M–M','10 19 56 18 22',select(read('../Study20/M0/Groups'),'layout trial action beam_flex column_PM'),'E:u F:u',17)
add('FVD records','P36  |  Loma Prieta device participation','The work share uses net input within each saved interval. It is not an equivalent damping ratio. The unchanged dashpots have Cd 5,200 and exponent 0.4.',
'Case|Dir|From s|To s|Legs|States|Peak kN|Travel mm|Input kJ|Work kJ|Share %|Max error kN','10 9 10 11 10 11 14 14 16 15 13 17',select(fd,'layout direction start_s end_s devices states recorded_peak_kN recorded_travel_mm signed_input_kJ recorded_dashpot_kJ recorded_dashpot_pct max_force_error_kN'),'D:d E:d H:m I:d J:m K:m L:z M:u',20)
add('FVD split','P36  |  M6 redistribution at constant total Cd','From 4,091 alternatives across M2, M4 and M6. The ranking uses the smaller XY or YX work gain. The motion is prescribed. The building has not been re-solved for a new split.',
'Trial|13 X|13 Y|25 X|25 Y|XY kJ|YX kJ|XY gain %|YX gain %|XY leg kN|YX leg kN|XY pair V kN|YX pair V kN|Max use',
'28 10 10 10 10 13 13 13 13 14 14 14 14 13',select(chosen,'option Cd_13X Cd_13Y Cd_25X Cd_25Y XY_dashpot_kJ YX_dashpot_kJ XY_gain_pct YX_gain_pct XY_force_kN YX_force_kN XY_apex_V_kN YX_apex_V_kN max_use'),'G:m H:m I:z J:z K:m L:m M:m N:m O:z',31)
refs=[['Premier Steel Nepal','TMT brochure','Diameter range only. Confirm Fe550 grade and ductility for each order.','https://premiersteel.com.np/images/setting/file/67a1093bc61d221f2a17dd0aa5999c63.pdf#page=3'],['NBC 105:2025','§§3.2, 7.3–7.5, 9.3.3 and Annex A §5.2','Analysis method, mass, response criteria and wall design','https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf'],
['PEER TBI 2017','§6.8 and Table E-1','Force and deformation checks for tall buildings','https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf'],
['AISC 341-22','H6','Conditional encased-plate provisions','https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180'],
['OpenSeesPy','ViscousDamper','Spring and dashpot in series','https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html'],
['Study data','P36 and Taper17','Separate design identities, scripts and original checks','https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261228_TAPER20']]
add('Basis','Sources and scope','Use the report for interpretation and the source tables for unrounded values. Trial steel sizes up to 40 mm follow the requested study range. Supply and ductility certificates remain to be verified.',
'Source|Location|Use|Link','21 30 36 61',refs,ht=58)
Path('v20tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf8')
print(len(tabs),calc[0],len(summary))
