"""Create the Review 47 document and workbook data from verified paired comparison files."""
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
s=rows('Matched')
assert [v['model'] for v in s]==['A','B']
r=rows('Response47')
l=rows('Levels')
beams=rows('Receivers')
cols=rows('ColumnSensitivity')
walls=rows('WallResponse')
coupling=rows('Coupling')
p=rows('PlateReference')
def pair(k):return [float(v[k])for v in s]
def numbers(k):return [f"{v:.5f}"for v in pair(k)]
tab('Findings','M5   /   Wider beams at the outrigger and cap truss',
    'The widened beams clear their elastic checks. Assigned wall bars have 46 flags in A and 47 in B. A separate common reinforcement schedule clears the fixed-force comparison. Neither model has completed NLTHA.',
    'Check|Basis|A  /  406.4 × 20|B  /  508 × 18|Interpretation',[23,22,17,17,51],
    [[name,basis,*pair(k),text]for name,basis,k,text in [
    ('Receiver peak','D/C','receiver','56 widened beams per model. No residual brace compression credit.'),
    ('Four original flags','D/C','four','Storey 13 beams 287, 295, 321 and 331. Parent results stay flagged.'),
    ('Brace force','D/C','brace','Elastic axial forces. Cyclic demand remains open.'),
    ('Brace D/t','Ratio to limit','DT_use','Conditional highly ductile round tube screen.'),
    ('Coupling beams','Combined D/C','coupling','Existing diagonals, checked at both faces.'),
    ('Columns','Ordinary D/C','column','450 fixed cages. See Columns for the separate 2.75 sensitivity.'),
    ('Wall, storey 13','Shear in kN','S13_kN','P2.1 upper face. Compare with 8,897.55 kN at L5R40.'),
    ('Plate reference','Whole V / plate','plate_reference','Screen only. Simultaneous plate and concrete forces remain open.'),
    ('Stiffness','Storeys 12 / 13','adjacent_ratio','Below 0.70 in both models. Retain spectrum analysis.')]],'D:u E:u',36)
tab('Levels','Receiver beams   /   matched loads on both levels','Each level contains 28 receivers and 56 braces. The apex load assumes zero residual compression. The mechanism check uses the actual beam reinforcement.',
    'Model|Storey|CHS mm|Apex kN|Beam D/C|Shear + torsion|Mechanism|Brace D/C|Beam ID',[13,11,19,15,15,16,16,14,12],
    [[a['model'],int(a['storey']),a['brace_mm'],*vals(a,'apex_kN receiver shear_torsion mechanism brace'),a['governing_beam']]for a in l],'E:m F:u G:u H:u I:u')
tab('Response','Gravity, 96 modes and MRSM   /   M5','All three models use 32 supports. Force scaling affects actions. Drift values below are ratios formatted as percentages. The ESM reference is retained separately in Response47.csv.',
    'Model|Load kN|T1 s|Mass X|Mass Y|Base X kN|Base Y kN|Drift X|Drift Y|Limit',[13,16,12,14,14,15,15,14,14,12],
    [[a['variant'],*vals(a,'applied_kN T1_s'),*[v/100 for v in vals(a,'mass_X_pct mass_Y_pct')],*vals(a,'MRSM_E0_V_kN_X MRSM_E0_V_kN_Y'),*[v/100 for v in vals(a,'MRSM_peak_drift_pct_X MRSM_peak_drift_pct_Y drift_limit_pct_Y')]] for a in r],
    'C:m D:u E:p F:p G:m H:m I:p J:p K:p')
tab('Receivers','All 56 widened receivers in each model','Parent uses the L5R40 frame. Saved uses earlier forces on the wider sections. Matched uses each revised model’s own forces. Change is matched minus saved. Original flags remain visible.',
    'Trial|Storey|Beam|Width mm|Depth mm|Parent|Saved|Matched|Change|Method|Zone|Old flag',[11,10,10,12,12,14,14,14,14,12,12,11],
    [[a['model'],int(a['storey']),a['beam'],*vals(a,'width_mm depth_mm parent saved matched'),0,a['method'],a['zone'],a['original_flag']]for a in beams],
    'E:i F:i G:u H:u I:u J:u',20)
tab('Columns','Fixed bars   /   conditional column amplification','Factor 2.75 acts only on seismic axial force and moments beside braces. An empty ratio marks an axial force outside the calculated curve. N is positive in compression. No extrapolation.',
    'Trial|Storey|Column|Base P–M–M|At 2.75|Status|N kN|Min kN|Max kN|My kNm|Mz kNm',[10,10,10,15,14,21,15,14,14,14,14],
    [[a['model'],int(a['storey']),a['column'],*vals(a,'ordinary_PM conditional_PM'),a['status'],*vals(a,'N_kN curve_min_kN curve_max_kN My_kNm Mz_kNm')] for a in cols],
    'E:u F:u H:m I:m J:m K:m L:m',20)
tab('Wall','Wall actions   /   independent response envelopes','The baseline is the L5R40 peak for each group and action. Each maximum can occur at a different location. Use the original signed modal sums before CQC. Never combine independent peaks.',
    'Model|Group|Action|Floor|Cut|Pier|Case|Peak|Baseline|Change',[12,21,16,10,12,10,16,15,15,12],
    [[a['variant'],a['group'],a['action'],int(a['storey']),a['cut'],a['line'],a['case'],*vals(a,'magnitude L5R40_group_peak'),0]for a in walls],'I:m J:m K:r',22)
tab('Plate','Plate reference   /   450 cuts per model','Full wall-line shear divided by 0.9 × 0.6 × 345 MPa × steel area. These ratios are references. Actual component shear requires simultaneous signed results from each nonlinear model.',
    'Model|Floor|Pier|Cut|Plate mm|Steel m²|Net RC m²|Whole kN|Plate ref. kN|Ratio|Case',[10,10,10,12,12,13,13,15,16,14,16],
    [[a['model'],int(a['storey']),a['line'],a['cut'],*vals(a,'plate_mm steel_m2 net_RC_m2 whole_line_kN plate_reference_kN'),0,a['case']]for a in p],'G:z H:z I:m J:m K:u',18)
tab('Coupling','Coupling beams   /   separate MRSM shear check','Six 96-mode cases for 100 openings per model. The pure shear comparison and the combined diagonal action check on Findings use different demands.',
    'Model|Object|Floor|Case|End|V kN|Capacity kN|Shear D/C|Peak rotation rad',[14,12,10,19,13,16,17,15,23],
    [[a['variant'],a['object'],int(a['storey']),a['case'],a['station'],*vals(a,'demand_kN design_kN'),0,f(a['peak_rotation_rad'])]for a in coupling],'G:m H:m I:u J:u')
tab('Criteria','Tube comparison and stiffness ratios','D/t limit uses E = 200,000 MPa, Ry = 1.25 and Fy = 345 MPa. Stiffness ratios below 0.70 or 0.80 flag irregularity for analysis. The tube comparison is conditional.',
    'Model|CHS mm|D/t|Reference|D/t use|S12 / S13|Target|Three above|Target 3|SCWB min|Required',[10,18,12,13,14,12,11,14,11,13,12],
    [[a['model'],a['brace_mm'],*vals(a,'DT DT_limit'),0,f(a['adjacent_ratio']),.7,f(a['three_ratio']),.8,f(a['scwb_min']),1.2]for a in s],'D:z E:z F:u G:u I:u K:u')
wallrows=rows('WallBars')
tab('Wall bars','Wall bars   /   installed schedules and a common alternative','Bar sizes and pitch are in mm. Ratios include horizontal capacity, bending, shear and steel across the floor joint. The common schedule changes 195 piers and uses the original elastic forces. Geometry and active inputs are unchanged.',
    'Pier|Base m|Web|Trial web|Horizontal|Trial horiz.|A now|A trial|B now|B trial|A flag|B flag',[25,10,16,16,16,16,13,13,13,13,26,26],
    [[a['pier'],f(a['base_m']),a['web'],a['trial_web'],a['horizontal'],a['trial_horizontal'],*vals(a,'A_assigned_governing A_common_governing B_assigned_governing B_common_governing'),a['A_assigned_reason'].replace('_',' '),a['B_assigned_reason'].replace('_',' ')]for a in wallrows],
    'C:m H:u I:u J:u K:u',30)
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf8')
Path('Release').mkdir(exist_ok=True)
pg('Wider beams at both truss levels')
para('A is the better candidate for the next isolated nonlinear comparison. Its receivers have more margin and the storey 13 wall shear rises less. Neither trial establishes a whole-building pass.','M5 elastic results.')
para('Both trials widen 28 receivers at storey 13 and 28 at storey 25. Widths increase to 1,375 or 1,400 mm. Depths stay at 1,168, 1,175 or 1,250 mm. Bar positions and wall assignments stay fixed. A retains the 406.4 × 20 mm braces. B uses 508 × 18 mm braces.')
table('Matched result|Trial A|Trial B',[[name,*numbers(k)]for name,k in [
 ('Worst receiver D/C','receiver'),('Four flagged beams, maximum D/C','four'),('Brace force D/C','brace'),('Coupling beam, combined D/C','coupling'),('Column, ordinary checks','column'),('Tube D/t divided by reference','DT_use')]], [3.8,1.35,1.35],(1,2))
sub('Where the extra force goes')
para('Increasing the brace section raises the calculated vertical imbalance from 8,218 to 9,379 kN per apex with zero residual compression credit. The governing receiver moves closer to its limit. The storey 13 wall shear increases from 8,898 kN in L5R40 to 9,068 kN in A and 9,747 kN in B.')
table('Trial|Level|Peak beam|Beam D/C|Shear + torsion|Brace D/C',
 [[a['model'],a['storey'],a['governing_beam'],*[f"{v:.5f}"for v in vals(a,'receiver shear_torsion brace')]] for a in l],[.6,.62,1.17,1.23,1.62,1.26],(1,2,3,4,5))
para('Beams 287, 295, 321 and 331 remain flagged in the original model at up to 1.02548. Each falls below unity in these two revised elastic models. The maximum among all 750 beams is 1.00000 with the spacing check included.',small=True)
pg('Building response and member checks')
para('Each trial closed three baseline stages and five ULS stages. The vertical reaction agrees with applied load at 32 supports. Both axes exceed 90% effective mass in 96 modes. Base shears below use the scaled, zero-eccentricity MRSM results. Drifts are independent envelopes.')
table('Model|T₁ (s)|Vx (kN)|Vy (kN)|Drift X|Drift Y',
 [[a['variant'],f"{f(a['T1_s']):.4f}",*[f"{v:,.0f}"for v in vals(a,'MRSM_E0_V_kN_X MRSM_E0_V_kN_Y')],*[f"{v:.4f}%" for v in vals(a,'MRSM_peak_drift_pct_X MRSM_peak_drift_pct_Y')]]for a in r],
 [1.1,.88,1.16,1.16,1.1,1.1],(1,2,3,4,5))
sub('Wall, plate and coupling beams')
para('The gross wall is 600 mm. The 55 mm central plate on storeys 1–5 leaves 545 mm of net concrete. The 36 mm plate above leaves 564 mm. Ideal full bond and shared in-plane motion are modelling assumptions.')
para('Across 450 face cuts per model, P2.1 at the top of storey 2 governs at 9,761 kN for A and 9,770 kN for B. Dividing whole-line shear by a plate-only reference gives maxima of 0.22533 and 0.24222. The nonlinear histories must resolve simultaneous plate, concrete and coupling forces.')
para('The separate MRSM shear screen for 100 coupling beams peaks at object 719, storey 4. The ratios are 0.86571 and 0.86991. The combined-action check reaches 0.99489 and 0.99889 using the retained diagonals. The separate automatic sizing routine lacks a diagonal choice at four locations per model.')
sub('Braces, joints and devices')
para('The 112 pinned braces per trial clear the elastic force screen. In the earlier fixed-force comparison, 18 braces in A exceeded a tension or compression reference. The revised elastic run cannot settle cyclic buckling. No FVD is installed in M5.')
para('The minimum column-to-beam strength ratios are 1.4271 and 1.4092 against 1.20. Both models have 864 nonroof joint directions and 36 roof waivers. The joint link calculation credits concrete before steel. Zero extra link demand does not imply zero joint force.',small=True)
pg('The assigned wall bars need revision')
para('Both models clear the receiver check. The wall reinforcement actually assigned to the 225 piers gives 46 flags in A and 47 in B. Selecting fresh bars during a capacity calculation would hide these flags. Retain the original results and identify any new schedule separately.')
table('Assigned bar screen|Trial A|Trial B',[
 ['Horizontal capacity','32','32'],['Out-of-plane bending','8','8'],['Steel across the floor joint','6','7'],['Total flagged piers','46','47'],['Governing ratio','1.13790','1.28600']], [3.6,1.45,1.45],(1,2))
para('The governing location in A is Y18 at the base of storey 14. In B it is X6 at the base of storey 24, from 6 to 8 m. The shear under the applied loads alone needs up to 49.0% and 53.4% of the assigned horizontal steel. The capacity-based check requires more steel.')
sub('A common bar schedule for comparison')
para('The separate alternative raises web reinforcement on 167 piers and horizontal reinforcement on 32. Four piers need both changes. The search keeps the end bars and carries increased vertical steel down the wall stack. Plate thickness and gross wall size remain unchanged.')
table('Fixed elastic actions|Trial A|Trial B',[
 ['Peak ratio after revising bars','0.95776','0.98133'],['Piers above the limit','0 / 225','0 / 225']], [3.6,1.45,1.45],(1,2))
para('This sensitivity uses the same actions as the two completed elastic models. Changing reinforcement affects nonlinear stiffness and redistribution. The schedule has not been installed in either model. The separate T1 study has its own reinforcement and Gorkha run.')
para('The Wall bars workbook tab lists all pier assignments. The evidence folder includes the capacity components and the alternative schedule. Connection detailing is outside this numerical study.',small=True)
pg('What remains open')
sub('Column sensitivity at the brace levels')
para('The ordinary checks retain all 450 column cages. A separate sensitivity amplifies seismic axial force and bending by 2.75 for the 72 columns adjacent to braces. The factor’s applicability to this mixed system is conditional. Gravity is unchanged.')
table('Per model|Within|Over 1|Outside curve',[[str(level),*[str(sum(a['model']=='A' and a['storey']==str(level) and a['status']==status for a in cols)) for status in ['WITHIN','OVER','OUTSIDE_CURVE']]]for level in [12,13,24,25]],[1.7,1.4,1.4,2.0],(1,2,3))
para('Both trials give the same counts. Twelve ratios exceed unity. A further 20 axial forces lie beyond the calculated interaction curve. Those cells stay blank. The separate automatic redesign with ten flags uses different bars and a different calculation.')
sub('Why the smaller alternatives differ')
para('The separate T1 and T2 studies use narrower beams and a redesign routine. Their headline case credits 30% residual brace compression and removes adjacent-member amplification. With both settings reversed, beam ratios reach 1.226 and 1.322. The difference cannot be assigned to either assumption alone.')
para('The project’s highly ductile round-tube comparison gives D/t ≤ 24.58 for the stated steel assumptions. A gives 20.32 and B gives 28.22. Storey 12 to 13 stiffness ratios of 0.685 and 0.667 fall below the 0.70 reference. The three-storey ratios are also below 0.80. Keep the modal analysis.')
sub('Scope for the time histories')
para('The 38 paired windows have no completed A/B histories. Keep the original L5R40 queue separate. Check all accepted states, including column end actions, buckling, shear, rotation and signed wall cuts. This review makes no construction approval.',small=True)
cite([('Review 47 evidence','https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261230_REVIEW47'),('AISC 341-22, Table D1.1a','https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=71')])
doc.save('Release/Depth650_Review_47.docx')
