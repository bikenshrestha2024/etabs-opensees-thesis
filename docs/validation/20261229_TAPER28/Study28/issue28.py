"""Make the workbook inputs from the verified P36 and trial extracts, keeping identities separate."""
import os
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root)
source=root.parent/'LP12_work'
template=(source/'tabs20.py').read_text(encoding='utf8')
exec(template[:template.index('checks=read(')])
base=json.loads((root.parent/'Study21/v20tabs.json').read_bytes())
checks=read('Progress/MethodChecks')
peaks=read('Progress/BeamWindows')
resp=read('Progress/Response')
n=len(resp)
assert n==len(peaks) and all(r['archive'] for r in resp)
frames=read('Progress/Frame')
layouts=', '.join(r['layout']for r in frames)
data=read('Progress/Methods')
nl=[r for r in checks if r['method']=='NLTHA']
cnt=Counter(r['status'] for r in nl)
within=sum(r['role']=='Screen' and r['ratio']<=1 for r in nl)
assert within==593 and cnt['OVER']==2 and len(nl)==1055 and n==31
assert all(r['status']!='Above reference' or r['layout'] in ('M0','M2','M4','M5','M6') for r in data)
add('Decision','Depth650  |  Which checks need review?',
'29 December 2026  •  P36 is running. Taper17 is a separate study. A screen above 1 exceeds its stated limit. A reference above 1 needs review. Sections remain provisional.',
'Design|Analysis|Finding|Controlling evidence and next check','18 24 26 69',[
['P36','ESM / MRSM','0.999757 / 0.960112','M2 beam 458 controls the ULS static comparison. M5 coupling diagonals control the ULS spectrum screens.'],
['P36',f'{n} NLTHA windows','2 flags at one pier',"M5 Gorkha XY, storey 2. Shear 1.051821. The associated bar fallback 2.691470 cannot size bars. See Gorkha pier."],
['Sizing','M0–M6 • candidate','22 beam zones, 170 cages','Open Size register and Next checks. The trial also changes 36 wall plate rows per layout. No revision is installed.'],
['Fixed P36 actions','Add P40 on floor 5','1.060 to 0.965','At the critical sample, changing assumed yield from 345 to 335 MPa raises use to 1.012. A 50 mm third storey gives 0.988 at 335 MPa. See Plate alternatives.'],
['P36','M6 Gorkha YX','1,462 kJ across 40 legs','Versus M5, Y shear fell 6.97% and X roof movement rose 10.07%. The target pier improved while a different pier governed.'],
['EA 1.0 trial','M6 Loma Prieta XY','Hold • 5 beam core flags','Beam 727 at storey 8 reached 4.2065 times its core strain limit. Base shear rose in both axes and device work fell 66%. See Axial pair and Axial flags.'],
['P36','M4 Gorkha YX','918 kJ across 20 legs','Compared with M3, pier shear fell 3.56%. X drift rose 3.48% and Y drift fell 5.19%. The comparison also changes brace layout.'],
['P36','M6 Gorkha XY','2,230 kJ across 40 legs','Versus M5, pier shear fell 11.21% and Y base shear fell 8.99%. Both peak roof movements rose. Terminal work is 8.77% of final input.'],
['Taper17','M0 to M6','91 stages complete','All seven MRSM ULS strength screens stay within limits. M4 and M6 each have four ESM service flags at storey 6. See Wall ends.'],
['Taper17','M0 and M2 ESM ULS','1.000354 / 1.000723','The 5% review allowance changes the result at 298 END and 306 START. See Wall ends for signed forces and the sensitivity to that allowance.'],
['Taper17','M5 coupling','1.002185 reference','The controlling envelope combines separate peaks. Signed ESM reaches 0.986192. Check four locations, confinement and plate anchorage.']
],ht=49)
exec(template[template.index('summary=[]'):template.index('chosen=')])
tabs['Recalculate']=base['Recalculate']
tabs['Recalculate']['note']='Blue cells are editable. Recheck beam yield, gross wall shear, prescribed damper work and M0 link use. See Beam 287, Wall M5, FVD split and Bar trials.'
exec(template[template.index('def verdict('):template.index("add('Beam 287'")].replace('17 completed',str(n)+' completed'))
for nm in ('Beam 287','Wall M5','Bar trials','FVD records','FVD split','Basis'):
 tabs[nm]=base[nm]
add('P36 response','P36  |  Paired motion windows',
'Drifts are percentages. Edge and storey peaks can differ. Roof movement, shear, device force and travel are independent maxima. A blank device response means no FVD.',
'Layout|Motion|Dir|Part|Start s|Length s|Edge X %|Edge Y %|Storey X %|Storey Y %|Roof X mm|Roof Y mm|Vx kN|Vy kN|Devices|Peak kN|Travel mm|Max screen|Over ref.|Steps|Recorder note|Run',
'11 16 8 7 9 9 12 12 12 12 12 12 13 13 9 12 12 13 10 10 37 49',
select(resp,'layout motion direction part start_s length_s edge_X edge_Y story_X story_Y roof_X roof_Y Vx Vy devices force stroke screen above_ref steps note run'),
'H:z I:z J:z K:z L:m M:m N:i O:i Q:m R:d S:u',38)
periods=read('Progress/Periods')
links=read('Progress/Links')
take=select
data=read('Progress/Methods')
old=(root.parent/'Study21/issue21.py').read_text(encoding='utf8')
exec(old[old.index("add('Taper methods'"):old.index("add('M1 bars'")])
tabs['Taper links']=base['Taper links']
tabs['Taper links']['rows']=select(links,'layout beam installed z_m legs diameter_mm pitch_mm V_kN T_kNm links outer flexure mechanism')
tabs['Taper links']['note']='Middle zones near unity. Each pair compares existing spacing with a tighter pitch at fixed forces. No detailing change has been installed.'
add('Taper frame','Taper17  |  Independent frame and local checks',
'P–Δ values are amplification factors. Strong column / weak beam is a strength ratio with a lower target of 1.2. A zero mechanism use means no active chevron at that location.',
'Layout|Gravity kN|P–Δ X|P–Δ Y|Link use|Beam and zone|Height m|Frame 25%|Min SCWB|Mechanism|Apex beam|Imbalance kN|Column use|Joint flags|Column flags|Beam flags',
'11 15 12 12 13 19 10 14 15 13 11 14 14 10 10 10',select(frames,'layout gravity_kN PdeltaX PdeltaY links link_zone height_m frame25 scwb mechanism apex imbalance_kN column SCWB_flags col_flags beam_flags'),
'C:m D:u E:u F:u I:u J:u K:u M:m N:u',27)
add('Taper bars','Taper17  |  Beam 298 END and 306 START',
'Fixed-force changes to each face at floor 20. Pitch in mm applies to middle links. No joint result verifies these wall anchorages. All trials remain provisional.',
'Layout|Trial|Pitch mm|Area mm²|Effective mm|Clear mm|Mr kNm|Local flexure|Local links|All flexure|All links|Flags|Column use|Min SCWB',
'12 19 10 12 13 11 14 15 14 15 15 10 14 14',select(read('Progress/Bars'),'layout trial middle_mm area_mm2 effective_mm clear_mm Mr_kNm local_flex local_links all_flex beam_links beam_over column_peak min_SCWB'),
'E:m F:m G:m H:m I:u J:u K:u L:u N:u O:u',25)
q=read('Progress/Coupling')
roll=[]
for layout in sorted(set(r['layout'] for r in q)):
 for mode in ('signed_ratio','bound_ratio'):
  vals=[r for r in q if r['layout']==layout and r['controls']==mode]
  if not vals:continue
  v=max(vals,key=lambda r:r[mode])
  roll.append([layout,mode,v[mode],v['member'],v['cut'],v['actual_case'] if mode=='signed_ratio' else v['group'],len({r['member'] for r in vals if r[mode]>1})])
add('Coupling ESM','Taper17  |  Coupling beam forces at the same cut',
'The signed ratio uses one gravity and earthquake combination. The bound permits incompatible force peaks. Each row identifies its own controlling location. Check MRSM separately.',
'Layout|ESM ULS basis|Peak ratio|Beam|Cut|Case or envelope|Above 1','13 21 16 27 10 48 13',roll,'D:u',34)
fit=read('../Study22/Taper/CouplingFit')
add('M5 trial','Taper17 M5  |  Four coupling beams at storey 4',
'Trial only. Each diagonal changes from 10Ø36 at 27.1° to 14Ø32 at 24.5°. The nominal spare placement margin is 0.75 mm per side. Confinement, tolerances and transfer remain open.',
'Location|ESM bound|Trial bound|Trial signed|MRSM bound|MRSM trial|Trial cover mm|Spare mm|Hoop use|Subgroup use|Open items',
'27 13 13 13 14 14 13 11 11 13 55',select(fit,'member ESM_ULS_original ESM_ULS_trial_bound ESM_ULS_trial_signed MRSM_ULS_original MRSM_ULS_trial_bound nominal_projected_cover_mm spare_each_above_one_bar_mm project_whole_cage_hoop_ratio alternative_square_subgroup_hoop_sensitivity pending'),'C:u D:u E:u F:u G:u H:d I:d J:u K:u',58)
add('M6 wall ends','Taper17 M6  |  Why the four ratios exceed unity',
'Signed ESM SLS combinations at 24 m. The selector adds 0.5% to the moment. The study adds 5%. Both retain the measured torsion. The review factor is a project assumption.',
'Beam|End|Node|My kNm|T kNm|Mr kNm|Raw use|Use at 1.005|Use at 1.05|Combination|Walls',
'10 12 11 13 12 14 14 16 15 42 27',select(read('../Study22/M6/Ends/Governing'),'beam zone node My_kNm T_kNm Mr_kNm raw selector_1p005 review_1p05 action wall_shells'),
'E:d F:d G:d H:u I:u J:u',32)
add('M6 bars','Taper17 M6  |  Floor 6 wall ends at fixed force',
'Four Ø10 legs at each end and six Ø12 legs in the middle. Each row rechecks 41 actions. Column joint checks do not cover anchorage at these walls. No change adopted.',
'Trial|End mm|Middle mm|Area mm²|Clear mm|Mr kNm|In selector|Local flexure|Local links|All links|Beam flags|Min SCWB',
'29 11 12 14 12 14 12 15 14 14 12 14',select(read('../Study22/M6/Ends/Trial'),'trial end_mm middle_mm area_mm2 clear_mm Mr_kNm catalogue local_flex local_links beam_links beam_over min_SCWB'),
'E:m F:m G:m I:u J:u K:u M:u',27)
add('M4 wall ends','Taper17 M4  |  Why the four ratios exceed unity',
'Signed ESM SLS combinations at 24 m. The selector adds 0.5% to the moment. The study adds 5%. Both retain the measured torsion. The review factor is a project assumption.',
'Beam|End|Node|My kNm|T kNm|Mr kNm|Raw use|Use at 1.005|Use at 1.05|Combination|Walls',
'10 12 11 13 12 14 14 16 15 42 27',select(read('../Study23/M4/Ends/Governing'),'beam zone node My_kNm T_kNm Mr_kNm raw selector_1p005 review_1p05 action wall_shells'),
'E:d F:d G:d H:u I:u J:u',32)
add('M4 bars','Taper17 M4  |  Floor 6 wall ends at fixed force',
'Four Ø10 legs at each end and six Ø12 legs in the middle. Each row rechecks 41 actions. Column joint checks do not cover anchorage at these walls. No change adopted.',
'Trial|End mm|Middle mm|Area mm²|Clear mm|Mr kNm|In selector|Local flexure|Local links|All links|Beam flags|Min SCWB',
'29 11 12 14 12 14 12 15 14 14 12 14',select(read('../Study23/M4/Ends/Trial'),'trial end_mm middle_mm area_mm2 clear_mm Mr_kNm catalogue local_flex local_links beam_links beam_over min_SCWB'),
'E:m F:m G:m I:u J:u K:u M:u',27)
exec(Path('add_tabs.py').read_text(encoding='utf8'))
Path('v20tabs.json').write_text(json.dumps(tabs,allow_nan=False),encoding='utf8')
js=(source/'ver20.mjs').read_text(encoding='utf8').replace("if(n==='Ratios')","if(n==='Taper methods')tint('E6:F'+end);if(n==='Taper bars')tint('I6:L'+end);if(n==='Coupling ESM')tint('D6:D'+end);if(n==='M5 trial'){tint('C6:G'+end);tint('J6:K'+end);}if(n==='Ratios')").replace("['Bar trials','A1:N12']","['Axial pair','A1:I18'],['Axial flags','A1:O12'],['Coupling yield','A1:P17'],['Layout changes','A1:L10'],['Pier comparison','A1:L15'],['Device levels','A1:L10'],['Gorkha pier','A1:F12'],['Plate trial','A1:I9'],['M5 trial','A1:L9'],['Wall ends','A1:L13'],['Taper methods','A1:L12'],['Layout review','A1:L12'],['Bar trials','A1:N12']")
js=js.replace("['Decision','A1:E11']","['Decision','A1:E18'],['Shear split','A1:M12'],['CHS basis','A1:L12'],['Floor plates','A1:M11'],['Size register','A1:H11'],['Next checks','A1:F12'],['Plate windows','A1:M10']").replace("if(n==='Ratios')","if(n==='Plate alternatives')tint('G6:G'+end);if(n==='Plate windows')tint('F6:I'+end);if(n==='Grade sensitivity'){tint('J6:J'+end);tint('L6:L'+end);}if(n==='Axial flags')tint('H6:H'+end);if(n==='Ratios')")
Path('ver21.mjs').write_text(js.replace("if(n==='Ratios')","if(n==='M4 wall ends'||n==='M6 wall ends')tint('H6:J'+end);if(n==='Wall ends')tint('J6:L'+end);if(n==='Pier comparison'){tint('F6:F'+end);tint('H6:I'+end);}if(n==='Plate trial')tint('G6:G'+end);if(n==='Layout review')tint('C6:I'+end);if(n==='M4 bars'||n==='M6 bars')tint('I6:K'+end);if(n==='Ratios')"),encoding='utf8')
Path('pkg21.py').write_text((source/'pkg20.py').read_text(encoding='utf8').replace('Taper17_M0_ULS_MRSM_M6_FVD_2026-12-28','Depth650_Review_28'),encoding='utf8')
print(n,len(tabs),list(tabs))
