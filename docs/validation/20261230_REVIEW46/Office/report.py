"""Create the Review 46 document and workbook data from verified paired comparison files."""
import csv,sys,json
from pathlib import Path
from word_base import *
root=Path(sys.argv[1])
def rows(n):
    with (root/(n+'.csv')).open(encoding='utf-8-sig',newline='') as fp:
        return list(csv.DictReader(fp,strict=True))
tabs={}
def tab(n,title,note,headers,widths,values,fmt='',ht=26):
    heads=headers.split('|')
    assert len(heads)==len(widths) and values and all(len(v)==len(heads)for v in values),n
    tabs[n]=dict(title=title,note=note,heads=heads,width=widths,rows=values,formats=fmt,ht=ht)
def f(x):return float(x) if x else None
def vals(r,keys):return [f(r[k]) for k in keys.split()]
levels=rows('FrameLevels')
beams=rows('MemberPair')
legs=rows('LegPair')
built=rows('BuildPair')
h,=rows('HeaderSummary')
col=rows('ColumnSummary')
dev=rows('DeviceLevels')
m=rows('SizingTrials')
pub,=rows('L5Published')
w=rows('WallAlternatives')
assert len(levels)==8 and len(beams)==60 and len(legs)==112 and len(w)==7
assert [int(v['over_beams'])for v in levels]==[4,0,0,0,24,24,0,0]
by={(r['trial'],r['storey']):r for r in levels}
order=[by[z,n]for z in ['Base','A','B','C'] for n in ('13','25')]
def union(n):return sum(max(f(r[n+'_T']),f(r[n+'_C']))>1 for r in legs)
assert [union(k)for k in ['Base','A','B','C']]==[18,18,0,0]
def fmt(v):return f"{float(v):.5f}"
tab('Findings','M5   /   Enlarged beams at the outrigger and cap truss',
'Review 46   •   Kocaeli XY supplied the brace forces. Receiver checks also use saved gravity, ESM and MRSM forces. Each candidate needs its own response analysis.',
'Trial or member|Finding|Evidence|Interpretation',[23,24,45,62],[
['Assigned L5','Review','4 of 56 receivers and 18 of 112 braces over','All four beam flags occur at storey 13.'],
['A   •   406.4 × 20','Brace limit exceeded','0 receivers and 18 braces over','Widening alone leaves the saved brace demands unchanged.'],
['B   •   508 × 18','Candidate','0 receivers and 0 braces over','Peak receiver 0.98734 and brace 0.98686. Check redistribution before selection.'],
['C   •   406.4 × 25','Beam limit exceeded','48 receivers and 0 braces over','24 at each storey. The higher apex force governs.'],
['Columns','Sampled','7 columns exceed the biaxial envelope','376 of 3,161 clocks include simultaneous moments.'],
['Composite wall','Review','34 net RC and 11 plate interaction flags','The alternative wall is separate from trials A and B.'],
['Coupling beams','Review','83 simultaneous diagonal references over','Rotation remains below the plateau. Rebuild the hinge law if sizes change.'],
['Dampers','Historical only','520 device histories within demand limits','M5 has no dampers. Revised damped histories are pending.'],
['Study coverage','One published','M5 Kocaeli XY, 7.5 s, 3,161 states','The 133 scheduled windows are short diagnostics. No full-record conclusion.']],ht=34)
tab('Levels','Receiver beams and brace interaction by storey',
'28 receivers and 56 braces per level. Beam ratio includes spacing, links, mechanism, shear with torsion and flexure. Last column takes the maximum across the three reported ratios.',
'Trial|Storey|CHS mm|Receiver|Tension|Compression|Apex kN|Shear + T|Mechanism|Beams over|Peak',
[11,10,19,15,15,16,15,15,16,13,15],[[r['trial'],int(r['storey']),r['section'],*vals(r,'beam_peak tension compression apex_load_kN shear_torsion mechanism over_beams'),None]for r in order],'E:u F:u G:u H:m I:u J:u L:u')
tab('Receivers','All 60 beam spans on the two selected floors',
'Widths and depths in mm. The four beams without a brace retain their dimensions. The final two columns use the original Kocaeli XY history only. A yield ratio above one indicates yielding.',
'S|Beam|Old width|New width|Depth|Base|A|B|C|B less A|Old V + T|Old yield',
[8,10,11,11,10,14,14,14,14,14,14,14],[[int(r['storey']),r['beam'],*vals(r,'width_mm trial_mm depth_mm Base A B C'),None,*vals(r,'old_beam_shear_torsion old_beam_yield')]for r in beams],'G:u H:u I:u J:u K:u L:u M:u')
tab('Braces','112 CHS legs   /   Paired force checks',
'The saved extrema are magnitudes in kN. Each ratio divides a force by its corresponding project resistance. The maximum for each brace counts it once.',
'S|Brace|T kN|C kN|A tension|A comp.|B tension|B comp.|Peak A|Peak B|C tension|C comp.',
[9,10,13,13,14,14,14,14,14,14,14,14],[[int(r['storey']),r['brace'],*vals(r,'T_kN C_kN A_T A_C B_T B_C'),None,None,*vals(r,'C_T C_C')]for r in legs],'D:m E:m F:u G:u H:u I:u J:u K:u L:u M:u')
tab('Assembly','Independent assignments   /   M5',
'The 600 mm wall, 55 mm plate on floors 1–5, 36 mm above and all 1,300 mm columns are identical in A and B. The SHA-256 prefix identifies each model.',
'Trial|Beams|CHS|OD mm|Wall mm|Beam Δ kN|CHS Δ kN|Dead kN|Active kN|Model',
[10,11,10,12,12,16,15,17,17,25],[[r['variant'],*vals(r,'receivers CHS OD_mm t_mm beam_delta_kN CHS_delta_kN dead_kN active_Table5_kN'),r['model_sha256'][:16]] for r in built],'E:m F:m G:m H:m I:m J:m')
tab('Wall','Wall comparisons   /   Original simultaneous actions at 375 cuts',
'Flags count cuts. The mesh peak excludes unresolved cases. Wall46 changes both concrete and plate. The two higher-grade cases are exploratory. See Wall/README.md for assumptions.',
'Option|RC flags|Steel flags|RC stress|Steel NMV|Plate shear|Mesh open|Mesh ratio|RC m³|Plate m³',
[20,12,12,16,16,16,14,15,15,15],[[r['option'],*vals(r,'RC_flags NMV_flags RC_max NMV_max plate_V_ratio_max mesh_open mesh_ratio_max RC_m3 plate_m3')]for r in w],'E:u F:u G:u I:u J:m K:m')
tab('Columns','Axial and biaxial comparisons   /   450 columns',
'Only 376 clocks include simultaneous biaxial forces at both ends. The lower-storey option assumes revised cages in 154 columns. The peak of the alternative shifts to storey 14.',
'Case|Axial clocks|PMM clocks|Over PMM|Over axial|PMM ratio|Axial ratio|Column|Floor|Time s',
[27,14,14,13,13,16,16,10,10,13],[[r['variant'],*vals(r,'states sampled flagged_columns axial_ref_above peak_PMM axial_ref_max'),r['column'],int(r['storey']),f(r['record_s'])]for r in col],'G:u H:u K:z')
tab('Coupling','Coupling beams   /   100 openings',
'The upper bound uses separate peak magnitudes. It may exceed the largest simultaneous sample. Candidate dimensions in mm depend on the separate Wall46 option.',
'S|Object|Condition|Rotation|Sampled|Bound|Trial sample|Trial bound|Width|Depth|Clear ht.',
[9,11,16,15,15,15,15,15,11,11,12],[[int(r['storey']),r['object'],r['state'],*vals(r,'rotation_ratio sampled_design_ratio upper_design_ratio candidate_sampled_ratio candidate_upper_design_ratio candidate_width_mm candidate_depth_mm candidate_opening_mm')]for r in rows('Header')],'E:u F:u G:u H:u I:u')
tab('Devices','Dampers   /   Historical P36 demand with margins',
'20 earlier intervals. Use Cd 5,200 and exponent 0.4 at both M6 levels. The travel measurement is across the terminals. The piston stroke and L5 comparisons remain open.',
'Layout|S|Histories|Force ratio|Force kN|Travel ratio|Travel mm|Force tag|Travel tag',
[14,10,15,18,17,18,17,19,19],[[r['layout'],*vals(r,'storey device_windows force_ratio design_force_kN terminal_ratio design_terminal_mm'),r['force_tag'],r['terminal_tag']]for r in dev],'E:u F:m G:u H:m')
tab('Study','Studio   /   Member comparisons and open checks',
'Within applies to the stated comparison only. A reference ratio can exceed one during yielding. Blank ratios indicate an unavailable or inapplicable comparison.',
'Model|Case|Member|Check|Baseline|Trial|Status|Basis',
[16,10,18,34,15,15,16,66],[[r['model'],r['case'],r['member'],r['check'],f(r['baseline']),f(r['proposed']),r['status'],r['basis']] for r in m],'F:u G:u',ht=58)
modal=rows('Response46')
assert len(modal)==3 and all(r['baseline']=='VERIFIED' and r['modes']=='96' for r in modal)
tab('Modes','Verified gravity and modal results   /   32 physical supports',
'Each row comes from a separate solve. Mass values are cumulative percentages over 96 modes. Spectrum completion and nonlinear response require separate verification.',
'Assignment|Modes|T1 s|X mass %|Y mass %|X 90% mode|Y 90% mode|Applied kN|Reaction kN|Supports',
[17,11,15,17,17,14,14,18,18,12],[[r['variant'],*vals(r,'modes T1_s mass_X_pct mass_Y_pct mode90_X mode90_Y applied_kN reaction_kN supports')] for r in modal],'D:u E:z F:z I:d J:d')
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf8')
Path('Release').mkdir(exist_ok=True)
pg('Outrigger and cap-truss beams')
para('Trial B is the stronger candidate for a matched analysis. Both trials widen 28 receivers at storey 13 and 28 at storey 25. Trial A retains the original braces. Its beam checks improve, but 18 braces still exceed the project force limits.')
sub('Which combination clears the comparison?')
table('Option|CHS, mm|Beam peak|Brace peak|Beams over|Legs over',[
 [name,section,fmt(max(float(by[key,n]['beam_peak']) for n in ('13','25'))),fmt(max(float(by[key,n][k])for n in ('13','25') for k in ('tension','compression'))),sum(int(by[key,n]['over_beams'])for n in ('13','25')),union(key)]for key,name,section in [('Base','Original','406.4 × 20'),('A','A','406.4 × 20'),('B','B','508 × 18'),('C','C','406.4 × 25')]],
 [.88,1.21,1.07,1.07,1.15,1.12],(2,3,4,5))
para('Beam peaks cover 56 receivers under the saved gravity, equivalent static and response spectrum actions. Brace ratios use M5 Kocaeli XY force envelopes. Each brace counts once. The limits come from the project model.',small=True)
sub('Same beam widths in A and B')
table('Storey|Original, mm|Trial, mm|Count',[[13,'1,168 × 1,168','1,375 × 1,168',4],['13 and 25','1,175 × 1,175','1,375 × 1,175',36],['13 and 25','1,250 × 1,250','1,400 × 1,250',16]],[1.45,1.95,1.95,1.15],(3,))
para('The four original flags occur at beams 287, 295, 321 and 331 on storey 13. Beams 269, 341, 516 and 524 receive no brace force. They keep their sizes and reach the spacing limit of 1.000.')
para('The 406.4 × 25 mm option C raises the peak unbalanced load at an inverted V to 10,139 kN. Even with all 56 receivers widened, 24 on each floor exceed a limit. With only four beams widened, all 56 exceed it.')
para('A and B retain M45 concrete, Fe550 reinforcement, 1,300 mm square columns, 600 mm walls, 55 mm central plates through storey 5 and 36 mm above. M5 has no dampers. C is a sensitivity calculation only.',small=True)
pg('What the larger braces change')
para('In B the larger outside diameter improves the compression comparison, while the thinner tube wall limits the extra steel area. The expected tensile force still rises. This raises the vertical demand at the brace apex and reduces the margin available in the beam.')
table('Case|Storey|Receiver|Tension|Compression|Apex, kN',[[u['trial'],u['storey'],fmt(u['beam_peak']),fmt(u['tension']),fmt(u['compression']),f"{f(u['apex_load_kN']):,.0f}"]for u in order],[.7,.8,1.2,1.07,1.47,1.26],(1,2,3,4,5))
para('The four checks in each row are independent peaks. The highest receiver ratio in B comes from the mechanism check at storey 13. The peak compression ratio is at brace 1367. Neither peak has much margin for changes in demand.',small=True)
sub('Effect on the model')
para('Both assemblies change 248 beam segments across 168 reinforcement zones. With the original clear-length weight rules, A adds 1,524.2 kN. B adds 1,667.4 kN including 143.2 kN of additional brace steel. No other sections change between A and B.')
sub('Verified gravity and 96-mode solves')
table('Model|T1, s|Mass X, %|Mass Y, %|Gravity, kN',[[r['variant'],fmt(r['T1_s']),f"{f(r['mass_X_pct']):.3f}",f"{f(r['mass_Y_pct']):.3f}",f"{f(r['applied_kN']):,.2f}"] for r in modal],[1.05,1.1,1.37,1.37,1.61],(1,2,3,4))
para('Applied load and reaction balance at 32 physical supports for each model. These are matched gravity and modal results. The force comparisons above still use the original actions.',small=True)
para('The beam calculation retains bar coordinates and changes concrete width. Each receiver is now 75 or 100 mm wider than the original column. The original end moments, bar strain histories and joint forces cannot establish the response of the widened beams.')
para('The completed L5 M5 Kocaeli XY interval covers 2.125 to 9.625 seconds. Its maximum beam shear with simultaneous torsion is 0.85804. The largest bar strain is 11.26 times yield at beam 798 on storey 6. Yielding needs a separate cyclic deformation check.',small=True)
pg('Other member limits')
para('The following sizing comparisons change separate parts of the original M5 model. Neither A nor B includes these changes. Adding the alternatives together would change the response again.')
table('Comparison|Original|Alternative|Evidence',[
 ['Net concrete stress','1.30179','0.97053','375 signed cuts'],
 ['Plate interaction','1.64333','0.92009','Same cuts'],
 ['Biaxial column action','1.28143','0.94067','376 sampled times'],
 ['Column axial stress','1.60608','0.93920','3,161 states'],
 ['Diagonal demand','1.42092','0.87008','376 sampled times'],
 ['Diagonal upper bound','1.42346','0.91839','Separate extrema']],[2.18,1.04,1.13,2.15],(1,2))
sub('Composite wall and plate')
para('At 5.5675 s, Y12 at storey 13 carried 20,938.23 kN in shear magnitude. Concrete carried 14,657.49 kN and the plate carried 6,280.74 kN. The link contribution was zero at that instant. The model assumes full bond. The shares vary with time and location.')
para('Increasing plate thickness alone to 80 mm on storeys 1–3 removes the steel interaction flags but raises net concrete flags from 34 to 35. Wall46 also increases gross width through storey 13 to 800 mm at Y12 and 700 mm elsewhere, then uses 650 mm above. Its web reinforcement changes too.')
sub('Columns and coupling beams')
para('Seven columns exceed the sampled biaxial comparison. The separate 1,700 mm lower-column option through storey 12 increases steel in 154 cages. Moments are missing at 2,785 clocks. Independent moment peaks cannot replace simultaneous measurements.')
para('The coupling hinge rotation ratio peaks at 0.25218. Yet 83 of 100 diagonal comparisons exceed one under simultaneous actions. The sensitivity uses 700 × 1,900 mm through storey 12, 700 × 1,600 mm at 13 and 650 × 1,600 mm above. Recheck openings and hinge properties before using it.',small=True)
pg('Evidence and remaining work')
sub('Recorded device response')
para('The earlier P36 records cover 520 device histories in 20 intervals. The table applies the project margins to force and terminal motion. The revised damped layouts still need their own trials.')
table('Case|Floor|Histories|Force, kN|Ratio|Travel, mm|Ratio',[[r['layout'],r['storey'],r['device_windows'],f"{f(r['design_force_kN']):,.1f}",fmt(r['force_ratio']),f"{f(r['design_terminal_mm']):.2f}",fmt(r['terminal_ratio'])]for r in dev],[.62,.62,.92,1.05,.98,1.29,1.02],(1,2,3,4,5,6))
para('Keep Cd at 5,200 kN/(m/s)⁰·⁴ and α at 0.4 on both M6 levels. Kocaeli XY governs device force and Gorkha XY governs terminal travel. A Maxwell model includes a spring in series with the dashpot. Device terminal motion alone cannot establish piston stroke.',small=True)
sub('Sequence for the matched comparison')
para('1. Gravity and 96 modes are verified. Complete the elastic combinations, receiver loads, coupling strengths and member checks for each assignment.')
para('2. Compare the two isolated models on identical Kocaeli XY and YX intervals and Gorkha XY. Keep the damping, clock, tolerance and input components matched. Review force redistribution at the receivers, walls, columns and coupling beams.')
para('3. Retain signed wall actions and capture simultaneous local N, My and Mz at both ends of every column on each accepted step. Verify the time series against the solver clock and original member IDs.')
para('The original L5 matrix spans eight earthquakes, 19 intervals and seven layouts. One revised interval had a verified publication at this review. No A or B earthquake response enters these comparisons. The earlier P36 and Trial F dispatchers remain paused.',small=True)
cite([('Kocaeli XY data',pub['archive_url']),('Review 46 evidence','https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261230_REVIEW46')])
cite([(k,'https://openseespydoc.readthedocs.io/en/latest/src/'+v+'.html')for k,v in [('Element recorder','elementRecorder'),('Element response','eleResponse'),('Viscous damper','ViscousDamper')]])
doc.save('Release/Depth650_Review_46.docx')
