from pathlib import Path
import csv, json
from word_base import doc,pg,sub,para,table,cite
dest=Path('Release')
def rows(n):
 with (dest/(n+'.csv')).open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def by(name,trial):return sorted([r for r in rows(name)if r['trial']==trial],key=lambda z:z['layout'])
def num(x):return float(x) if x else None
layouts=[f'M{i}'for i in range(7)]
tabs={}
def sheet(n,title,note,heads,w,values,fmt='',ht=25):
 assert all(len(row)==len(heads.split('|'))==len(w) for row in values)
 tabs[n]=dict(title=title,note=note,heads=heads.split('|'),width=w,rows=values,formats=fmt,ht=ht)
b=rows('TrialBuilds');p=rows('Preview50');q=rows('MatchedJobs');h=rows('GorkhaSamples')
wall=json.loads(Path('../Wall/GorkhaCut.json').read_bytes());v=wall['peak_split_bounds']
j=rows('JointProjections')
assert len(q)==14 and len(b)==7 and len(h)==376 and all(i['status']=='HELD'for i in q)
assert p[2]['MRSM_ULS']=='DONE' and p[2]['stages']=='13'
assert round(wall['whole_screen'],6)==1.051821
sheet('Findings','Trial F    /    Seven models rebuilt, 14 tests held',
 '29 December 2026    •    Snapshot after M2 SLS MRSM. Keep each result with its own force model. Use the tabs for member locations and signed histories.',
 'Model|Finding|What was checked|What remains',[17,21,47,48],[
 ['Trial F','7 assembled','56 beams per layout enlarged to 1,250 mm square. All 248 changed segments agree with the schedule.','Recompute gravity reactions, P–Δ, ESM, MRSM and member forces.'],
 ['Preview50','M2 complete','96 modes. X and Y modal mass exceed 90%. Gravity balances on 32 supports.','M3 started after the snapshot. M4 follows M3. Keep these results with Preview50.'],
 ['P36 / M5','1.051821','Gorkha XY. Amplified whole-pier shear exceeds the plate reference at +4 m, storey 2.','The signed force set at the peak was not recorded. See the Cut and Trace tabs.'],
 ['P36 / M5','Review required','Six signed samples exceed the in-plane plate interaction reference at this section.','Verify steel, concrete, connectors, anchorage and stability together.'],
 ['Trial F','48 nodes','Straight bars project into each other at 48 of 54 reviewed nodes.','Verify real bar layers, bends, development, wall ends and joint shear.'],
 ['Matched tests','14 held','Each test has a new model and configuration. M5 Gorkha XY goes first.','The active queue stays unchanged. Complete independent checks and validate the recorder.'],
 ['Scope','Research only','Geometry, weight accounting and static comparisons cannot establish an all-member pass.','Full-duration paired analyses and deformation checks are still needed.']
 ],ht=53)
sheet('Builds','Gravity load and seismic weight    /    kN',
 'All layouts use M45 and Fe550. The model load includes 30% of occupied live load. The active seismic weight further excludes mass restrained at the base.',
 'Case|Preview D + L|Trial F D + L|Change kN|Change %|Trial F dead|D + 0.3L|Base removed|Active seismic|CHS|FVD|State',
 [10,16,16,14,14,15,15,14,16,8,8,18],
 [[r['layout'],float(r['parent_DL_LL_kN']),float(r['full_D_L_kN']),None,None,*[float(r[k])for k in ('dead_kN','model_D_03L_kN','removed_at_base_kN','active_Table5_kN')],int(r['CHS']),int(r['FVD']),'Assembled']for r in b],
 'C:m D:m E:d F:p G:m H:m I:m J:m')
sheet('Cut','Gorkha XY    /    M5, P36, storey 2, lower section',
 'Y12_Z4-8_X6-12    •    47.4575 s in the record. Only total shear and its clock are known at the peak. Intervals bound possible values under the archived component envelopes.',
 'Measure|Low|High|Units|Interpretation',[33,15,15,12,56],[
 ['Whole-pier screen',wall['whole_screen'],wall['whole_screen'],'ratio','1.3 × 32,558.54 / 40,240.80. Exceeds the project screen.'],
 ['Plate shear at peak',*v['plate_kN'],'kN','No link shear in the recovered section.'],
 ['Net concrete shear at peak',*v['rc_kN'],'kN','Total less steel and link shear. Includes the RC contribution.'],
 ['Plate share at peak (%)',*[100*x for x in v['plate_fraction']],'%','Bounded share of the governing shear, with no interpolation.'],
 ['Net RC reference ratio',*v['rc_reference'],'ratio','Even the lower bound exceeds the diagnostic.'],
 ['In-plane plate interaction',*v['plate_interaction'],'ratio','This range crosses 1. The exact peak ratio is unresolved.'],
 ['55 mm at fixed total force',wall['whole_screen']*36/55,wall['whole_screen']*36/55,'ratio','Using the same 345 MPa assumption. Forces will change after rebuilding.']
 ],'C:u D:u',37)
sheet('Preview','Preview50    /    native elastic checks',
 'Snapshots include only completed results. Percentages are from the independent ULS modal files. Empty cells mean unavailable. These forces predate the Trial F geometry.',
 'Layout|Stages of 13|ULS MRSM|SLS MRSM|D + L kN|Reactions kN|Supports|Modes|X mass %|Y mass %',[11,12,14,14,17,17,12,11,14,14],
 [[r['layout'],int(r['stages']),r['MRSM_ULS'],r['MRSM_SLS'],*[num(r[k])for k in ('gravity_kN','rz_kN','supports','modes','modal_x_pct','modal_y_pct')]]for r in p],'F:d G:d J:u K:u')
import re
sls=next(r['summary']for r in rows('Stages') if r['layout']=='M2' and r['stage']=='MRSM_SLS')
vals=re.findall(r'MRSM SLS ([XY]): V ([0-9,]+) kN .*?drift ([.0-9]+)%.*?Storey (\d+) \(([^)]+)\)',sls)
assert len(vals)==2,repr(sls)
sheet('Directions','Preview50 M2    /    directional results',
 'Drift is in percent. Base shear is in kN. MRSM results are rounded to the precision in the solver log. Modal envelopes can peak in different cases.',
 'Method|Direction|Base shear|Drift %|Storey|P–Δ factor|Source',[14,16,17,14,13,15,42],
 [['ESM ULS','X',29941.8,.681,10,1.010,'DRIFT_ULS'],['ESM ULS','Y',28586.,1.141,15,1.013,'DRIFT_ULS'],['MRSM ULS','X',29942,.548,9,None,'MRSM_ULS / X_Eminus'],['MRSM ULS','Y',28586,.682,15,None,'MRSM_ULS / Y_Eplus'],['ESM SLS','X',28939.3,.131,10,1.006,'DRIFT_SLS'],['ESM SLS','Y',23362.7,.192,15,1.009,'DRIFT_SLS']]+[['MRSM SLS',a,int(f.replace(',','')),float(d),int(s),None,'MRSM_SLS / '+c] for a,f,d,s,c in vals],'D:m E:d G:d')
sheet('Frame checks','M2    /    Trial F with Preview50 forces',
 'All 49 saved combinations used. Ratios are fixed-force comparisons. The frame must be checked again with new demands. Links and flexure are close to one.',
 'Member|Check|Ratio|Controlling location|Over|Checked',[14,29,16,33,11,13],
 [[r['member'],r['check'],float(r['ratio']),r['location'],int(r['above']),int(r['count'])]for r in rows('M2_Checks')if r['trial']=='F'],'D:u',28)
sheet('Methods','M2    /    controlling beam and column by analysis',
 'Frame section comparisons on Preview50 demands. These actions exclude nonlinear time histories. See the CSV for all seven trial schedules.',
 'Case|Member|Check|Ratio|Location|Combination',[14,13,23,13,23,41],
 [[r['method'],r['member'],r['check'],float(r['ratio']),r['location'],r['case']]for r in rows('M2_Peaks')if r['trial']=='F'],'E:u',32)
sheet('Trace','P36 M5    /    signed samples at the lower storey 2 cut',
 'Step zero is the initial state. Ratios over 1 are highlighted. The last column checks total less plate, link and RC. Signed residual equilibrium alone cannot establish force transfer.',
 'Step|Record s|Local s|Total kN|Steel kN|Link kN|RC kN|Whole ratio|RC ratio|Steel shear|Steel interaction|Balance kN',[9,13,11,14,14,11,14,13,12,13,14,13],
 [[int(r['step']),float(r['record_s']),float(r['record_s'])-wall['record_start_s'],*[float(r[k]) for k in ('total_kN','plate_kN','link_kN','rc_residual_kN','whole_screen','rc_reference','plate_shear','plate_interaction')],None]for r in h],
 'C:z D:z E:d F:d G:d H:d I:u J:u K:u L:u M:u',16)
sheet('M2 walls','Preview50 M2    /    900 independent spectrum cuts',
 'Each shear is the envelope of six cases. The axial and moment envelopes in the CSV are independent. Do not combine their absolute maxima into an interaction ratio.',
 'State|Storey|Line|End|Axis|Level m|Plate mm|RC m²|Steel m²|Shear kN|Governing case',[10,10,14,13,10,11,11,13,14,16,21],
 [[r['state'],int(r['storey']),r['line'],r['cut'],r['axis'],*[float(r[k])for k in ('z_m','plate_mm','net_RC_m2','steel_m2','V_in_kN')],r['V_in_kN_case']]for r in rows('M2_WallCuts')+rows('M2_SLS_WallCuts')],'G:m I:d J:d K:d',16)
sheet('Joints','Trial F    /    projected joint interference',
 'Common to all layouts. Negative gaps flag possible overlaps. Column and crossing counts can refer to the same node. Blank gaps require a separate end anchorage check.',
 'Node|Beam|End|Against|Object|Centre gap mm|Flush gap mm|Review',[10,11,13,22,13,15,15,35],
 [[int(r['node']),r['beam'],r['zone'],r['other'],r['object'],num(r['centre_gap_mm']),num(r['top_flush_gap_mm']),r['review']]for r in j],'G:m H:m',28)
sheet('Queue','Trial F    /    14 isolated matched XY windows',
 'The first test is M5 Gorkha XY. A complete rerun needs new motion scaling, independent checks, validated boundary and coupling details and synchronized cut histories.',
 'Order|Job|State|Old plate channels|Target hash prefix|Baseline run',[9,33,12,14,22,43],
 [[int(r['priority']),r['job'],r['status'],int(r['recorders']),r['target_sha256'][:16],r['baseline']] for r in q],ht=36)
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False),encoding='utf8')
pg('Trial F across seven layouts')
para('Seven isolated models are assembled. The 14 matched XY tests remain on hold. The first is M5 Gorkha. The revised weight and stiffness require new analyses. Comparisons using Preview50 forces cannot establish a Trial F pass.')
sub('What changed in the model')
para('Each layout has 56 receiver beams enlarged to 1,250 mm square, covering 248 segments. The 600 mm wall contains a single embedded steel plate. Its thickness is 55, 55, 50, 45 and 40 mm on storeys 1 to 5 and 36 mm above. The roof is at 99.6 m. Storeys 13 and 25 are 3.8 m high. Other storeys are 4 m.')
table('Layout|CHS legs|FVDs|D + L, kN|Seismic, kN|Analysis',[[r['layout'],r['CHS'],r['FVD'],format(float(r['full_D_L_kN']),',.1f'),format(float(r['active_Table5_kN']),',.1f'),'Held']for r in b],[.8,.92,.68,1.35,1.45,1.3],(1,2,3,4))
para('Full gravity includes all assigned live load. Seismic weight uses category participation and excludes restrained base mass. The gross load increase is 4,902.38 kN in every layout. Joint volume overlaps remain an audit item. All wall cells connect through the mesh to the reference support set. New reactions remain to be solved.',small=True)
sub('Detailing review')
para('The common frame schedule covers 1,778 beam zones and 450 columns. Straight bars project into one another at 48 of 54 reviewed nodes. The 92 beam-to-column and 84 crossing-beam projections overlap in location. Another 26 end checks lack a column below. Review bends, layering, anchorage, wall boundaries and coupling bars before relying on these cages.')
sub('Preview50 M2 results')
para('M2 balanced six gravity terms at 32 supports. Its 96 modes capture 95.2991% in X and 93.1323% in Y. Peak ULS ESM drifts are 0.681% and 1.141%. MRSM drifts are 0.548% and 0.682%, with base shears of 29,942 and 28,586 kN. SLS spectrum drifts are 0.108% and 0.135%. All 13 M2 stages finished. The controller advanced to M3, with M4 next.')
sub('M2 frame checks with Preview50 forces')
para('The 49 saved load combinations give no exceedance in the selected Trial F checks. Beam 310 at 55.8 m reaches 0.999856 for flexure and torsion under ESM ULS. Beam 546 at 71.8 m reaches 0.999285 for links. Verify both after reanalysis.')
pg('M5 Gorkha XY wall check')
para('The P36 history confirms a whole-pier screening exceedance. At 47.4575 s, step 2,282, the lower cut of storey 2 at +4 m carried 32,558.54 kN. Multiplying this by 1.3 and dividing by the 40,240.80 kN steel reference gives 1.051821. The plate alone reached 0.420799 of that shear reference over the interval.')
sub('What was recorded at Y12_Z4-8_X6-12')
para('The 376 saved force samples omit the signed force set at the exact peak. The two surrounding samples each exceed the whole-pier, net RC and in-plane plate interaction references.')
table('Record s|Total kN|Steel kN|RC kN|RC ratio|Plate interaction',[[format(r[k],'.4f' if k in ('record_s','rc_reference','plate_interaction')else ',.1f')for k in ('record_s','total_kN','plate_kN','rc_residual_kN','rc_reference','plate_interaction')] for r in wall['bracketing_samples']],[.92,1.08,1.07,1.08,.83,1.52],tuple(range(6)))
para('The shear split uses signed equilibrium with zero link shear. The net RC reference uses 564 mm of concrete and an effective length of 4.8 m. The interaction includes concurrent axial force, in-plane moment and shear. It excludes out-of-plane action, torsion and local transfer.',small=True)
sub('What the envelopes establish')
para('Steel can account for 47.20% to 52.01% of the peak within the saved envelopes. Even the lowest compatible RC shear exceeds its diagnostic by 4,365.79 kN. The possible in-plane plate interaction spans 0.382 to 1.133. Its value at the peak remains unresolved.')
para('At unchanged whole-pier demand and assumed yield strength of 345 MPa, 55 mm would give a screen of 0.6885. Thickening also displaces concrete. The new force split must be measured. Check shear transfer, anchorage, plate stability and wall boundaries on the revised model.')
sub('Conditions for a matched test')
para('First solve Trial F gravity, P–Δ, ESM and MRSM. Verify the frame independently, bind the motions and validate the nonlinear cages, couplings and 12 signed channels at all 375 cuts. The XY windows only diagnose behavior. NBC 105:2025 §§9.3.2–9.3.3 require broader motion and response checks, including interchanged directions and deformation limits.')
cite([('NBC 105:2025','https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf'),('Signed cut method','https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/main/tools/preview50_wall/gorkha.py')])
doc.save(dest/'Depth650_Review_33.docx')
