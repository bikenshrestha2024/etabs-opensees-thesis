from pathlib import Path
import csv,json
from collections import Counter
from word_base import doc,pg,sub,para,table,cite
dest=Path('Release')
def rows(n):
 with (dest/(n+'.csv')).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def num(x):return float(x) if x!='' else None
def vals(r,names):return [num(r[k]) for k in names.split()]
tabs={}
def sheet(n,title,note,heads,w,values,fmt='',ht=24):
 assert all(len(row)==len(heads.split('|'))==len(w) for row in values),n
 tabs[n]=dict(title=title,note=note,heads=heads.split('|'),width=w,rows=values,formats=fmt,ht=ht)
c,l,u=rows('M5')
findings=[
['First trial','Storeys 1–5','55 mm below, 36 mm above','Keep the gross wall at 600 mm. The thick plate is centred on floors 1–5 only. All 100 coupling beams remain unplated.'],
['Whole pier','Recheck','M5 Gorkha XY  •  Storey 2','Old screen 1.051821. A 55 mm web gives 0.688464 at the same demand. Both options change the building response.'],
['Plate alone','Shear','M5 Gorkha XY  •  Storey 2','The largest P36 plate shear ratio was 0.420799. The whole-pier check assigns the entire amplified shear to the web.'],
['Axial + bending + shear','Reference','M6 Loma Prieta XY  •  Storey 1','Worst sampled reference 1.902370. Both 55 mm options give 0.943629 at fixed forces. Only 36 windows contain all three actions.'],
['Concrete','Recheck','M5 panel 625  •  Storey 2','In nonlinear first loading the 55 mm plate carries 50.46–56.72% of shear. The concrete still exceeds its reference.'],
['Matched M5','Completed','Gravity and 96 modes','All three models balance six load patterns at 32 supports and exceed 90% mass participation on both axes.'],
['Dampers','Uniform','M6 floors 13 and 25','Use Cd 5,200 and α 0.4 per device at both levels. M5 has braces and no dampers.'],
['Next decision','Open','Gorkha XY  •  Matched NLTHA','Record simultaneous signed actions. Check the stiffness change at storeys 5 and 6. Keep the old P36 dispatcher paused.']]
sheet('Findings','Depth650   /   Where does the 55 mm plate help?','Review 40   •   Numerical thesis model. The selective option saves 51.42 m³ of steel against full height. The wall and frame still need their revised earthquake response.','Question|Result|Location|Interpretation',[25,19,32,65],findings,'',49)
data=[]
for r in rows('Storeys'):
 z=int(r['storey']);w,v,a,b=vals(r,'whole36 web36 ref36 ref55');t=55 if z<=5 else 36
 data.append([z,w,v,a,b,t,b if t==55 else a,w*36/t,int(r['ref36_over']),r['ref36_case']])
sheet('Plate floors','25 storeys   /   Original actions held constant','Bending, axial force and shear are sampled together. Cases over 1 count cut and window pairs. The whole-pier and steel-only shear columns use separate peak envelopes.','Storey|P36 whole pier|P36 web shear|P36 N-M-V|55 N-M-V|L5 mm|L5 N-M-V|L5 whole pier|P36 pairs over 1|P36 combined reference governs at',[10,13,13,13,13,10,13,13,12,38],data,'C:u D:u E:u F:u H:u I:u',32)
sheet('Matched building','M5   /   Three isolated full-building models','C36 has 36 mm throughout. L5 uses 55 mm through storey 5. U55 uses 55 mm throughout. Each includes identical frame and header geometry. T1 changes are relative to C36.','Model|Steel m³|Dead kN|Added dead kN|Seismic kN|T1 s|T1 change|T2 s|X mass %|Y mass %|X 90 mode|Y 90 mode',[15,13,16,15,16,12,13,12,12,12,10,10],[[r['study'],*vals(r,'volume_m3 dead_kN added_kN active_kN T1_s T1_change T2_s X_pct Y_pct X90 Y90')] for r in (c,l,u)],'C:z D:m E:m F:m G:u H:r I:u J:z K:z',28)
sheet('Nonlinear panel','M5 panel 625   /   Same imposed shear, different paths','Signed interpolated crossings of ±32,558.54 kN. The force split varies with vertical restraint and loading history. The RC reference uses the net concrete section and 0.8L.','mm|Top Z|Loading|Step mm|Move mm|Total kN|Steel kN|RC kN|Steel share|RC ref kN|RC ratio|Steel membrane kN',[9,16,13,10,11,15,14,14,13,14,12,17],[[int(r['plate_mm']),r['top_Z'],r['path'],*vals(r,'step_mm u_mm total_kN plate_nodal_kN RC_kN'),num(r['plate_nodal_pct'])/100,*vals(r,'RC_ref_kN RC_reference_ratio plate_membrane_kN')] for r in rows('Native')],'E:z F:z G:m H:m I:m J:p K:m L:u M:m',25)
sheet('Elastic panel','M5 panel 625   /   Elastic check','The modifier scales concrete stiffness. Only 0.50 is the project ULS assumption in this test. The other values illustrate the effect of the assumption.','Plate mm|Modifier|Steel share|RC kN|Steel kN|Drift mm|Steel MPa|RC mean MPa|RC on 0.8L MPa|RC reference ratio',[13,13,15,16,16,12,13,14,14,15],[vals(r,'plate_mm modifier steel_fraction RC_kN steel_kN top_mm steel_MPa RC_mean_MPa RC_08_MPa RC_reference_ratio')for r in rows('Panel')],'C:z D:p E:m F:m G:z H:z I:z J:z K:u')
sheet('Gravity','M5   /   Six load patterns per model','The loads and reactions below are rounded to whole kN by the solver summary. Gravity balance checks the supports. It does not check member strength.','Study|Load pattern|Applied kN|Reaction kN|Supports|Balance',[18,44,17,17,13,16],[[r['study'],r['pattern'],*vals(r,'rounded_load_kN rounded_reaction_kN supports'),r['status']]for r in rows('Gravity')],'D:i E:i')
sheet('Modes','M5   /   Complete modal series','ULS model with 32 physical supports. Participation values are percentage points. The independent sums use the individual modal masses.','Study|Mode|Period s|Hz|Mode X %|Mode Y %|Total X %|Total Y %',[18,12,16,16,16,16,16,16],[[r['study'],*vals(r,'mode T_s Hz X Y sumX sumY')]for r in rows('Modes')],'D:u E:z F:u G:u H:z I:z',20)
sheet('By earthquake','M0–M6   /   Window and storey peaks','Filter by record and orientation. Blank N-M-V fields indicate missing axial force and bending. All 55 mm values use old forces. Whole pier and web can govern at different locations.','Case|Motion|Axis|Floor|Whole 36|Web 36|N-M-V 36|N-M-V 55|Governing 36 cut|Governing 55 cut',[9,15,8,8,13,13,13,13,28,28],[[r['layout'],r['event'],r['axis'],*vals(r,'storey whole36 web36 ref36 ref55'),r['ref36_cut'],r['ref55_cut']]for r in rows('CaseStoreys')],'F:u G:u H:u I:u',22)
sheet('Reconciliation','Reproducing the original Studio results','Thirty-six windows have simultaneous in-plane plate actions. The six remaining windows carry shear alone. References are dimensionless.','Case|Motion|Axis|Studio|Recomputed|Cut|States|Steel channels',[10,18,12,16,18,32,12,13],[[r['layout'],r['event'],r['axis'],*vals(r,'native recovered'),r['cut'],*vals(r,'signed_states channels')]for r in rows('Crosscheck')],'E:u F:u',27)
for method in ['ESM','MRSM','NLTHA']:
 data=[[r['layout'],r['member'],num(r['ratio']),r['check'],r['location'],r['status']]for r in rows('Sizing') if r['method']==method and r['model']=='P36'and 'REVIEW_40/' not in r['source']]
 sheet(method,'P36   /   '+method+'   /   Prior member checks','Original 36 mm model only. Review flags include comparison limits. The revised frame and wall require separate actions. Blank entries carry no numeric verdict.','Case|Member|Ratio|Check|Location|Status',[11,21,14,38,39,15],data,'D:u',36)
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf8')
nbc='https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf'
note='https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180'
on='https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDShellQ4.html'
pg('Where should the plate be thicker?')
para('Test a 55 mm central plate in the first five storeys and 36 mm above. Retain a 600 mm gross wall, including the plate. This option covers all five storeys flagged by the archived combined-force comparison and uses 51.42 m³ less steel than the full-height alternative.','First choice for the next numerical trial.')
sub('What the building tests establish')
table('M5 model|Plate m³|Added dead load, kN|T₁, s|Mass X, %|Mass Y, %',[[name,*[f"{float(r[k]):,.{dp}f}" for k,dp in [('volume_m3',2),('added_kN',1),('T1_s',4),('X_pct',2),('Y_pct',2)]]]for r,name in [(c,'36 throughout'),(l,'55 on 1–5'),(u,'55 throughout')]],[1.35,.95,1.2,.95,1.0,1.05],(1,2,3,4,5))
para('All three models balanced the six gravity patterns at 32 supports. Each returned 96 modes and reached 90% cumulative mass in X by mode 8 and in Y by mode 9. Their 3,750 frame segments, 100 coupling beams and wall boundaries agree. The plate displaces equal concrete volume in each model.')
para('The lower five storeys account for 91% of the first-period reduction between 36 and 55 mm throughout. They require 20% of the extra steel volume. A shorter period alone does not predict the peak shear, drift or damper work.')
sub('What the next test must decide')
para('Check M5 under Gorkha XY, including the storey 2 pier and the transition at storeys 5 and 6. Compare the complete signed actions with the full-height alternative. Use the same record, direction, step, scale and starting state.')
para('The original P36 earthquake histories predate 264 beam and 170 column element changes. They provide a demand screen. A rerun of the revised frame is required to measure the effect of thickening.','Scope.',True)
cite([('NBC 105:2025 §7, modes and spectrum',nbc),('Model comparison and 96 modes','https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_40')])

pg('Why the plate can pass one check and flag another')
para('The Studio steel-plate filter for Gorkha shows 14 shear screens within limit and 14 combined-force references above one. The two rows evaluate different quantities.')
table('P36 check|M5 Gorkha XY|Interpretation',[
 ['Plate shear alone','0.420799','Maximum direct plate shear divided by the web shear benchmark. Storey 2, Y12.'],
 ['Whole pier','1.051821','The entire pier shear times 1.3 is assigned to the plate benchmark. Storey 2, Y12.'],
 ['Plate interaction','1.800667','Axial force, bending and shear at a common saved time. Storey 1, X12. This is a reference.']],[1.5,1.45,3.55],(1,))
sub('Where the archived plate actions govern')
table('Storey|36 mm|55 mm|55 on 1–5|Pairs above 1 at 36 mm',[[r['storey'],f"{float(r['ref36']):.4f}",f"{float(r['ref55']):.4f}",f"{float(r['ref55' if i<5 else 'ref36']):.4f}",r['ref36_over']]for i,r in enumerate(rows('Storeys')[:6])],[.88,1.05,1.02,1.21,2.34],(0,1,2,3,4),10)
para('The worst combined value is 1.902370 for M6 Loma Prieta XY on storey 1. Both thicker alternatives give 0.943629 with those forces held fixed. Only thickening storeys 1 and 2 leaves 1.398602 on storey 3. The selective option moves the largest whole-pier screen to storey 13 at 0.772106. The full-height option gives 0.688464 on storey 2.')
para('The reference is |M|/Mp + (N/Np)² using 0.9 Fy reduced for concurrent shear. The whole-pier benchmark is 1.3 |V| / (0.9 × 0.6 Fy t L) in consistent units. The 1.3 factor and the combined comparison are project assumptions. The two expressions are separate.','Calculation basis.',True)
para('Shear covers 42 short windows. Concurrent plate N, M and V cover 36. Six early Loma Prieta XY windows retain only plate shear. Each count refers to a cut and window pair, including several cuts at some piers.','Coverage.',True)
cite([('AISC 341-22 §H6, conditional shear benchmark',note)])

pg('How the steel and concrete share shear')
para('The model ties the plate and wall at shared nodes. Their calculated stresses and force histories determine the split. The 55 mm plate leaves two concrete skins of 272.5 mm. The 36 mm plate leaves 282 mm per side.')
sub('Nonlinear check of storey 2, wall 625')
para('Eight reinforced concrete elements and eight steel shells represent the 6 m × 4 m segment. We applied shear through the top nodes and interpolated the response at ±32,558.54 kN. This is the old M5 Gorkha XY peak magnitude at 47.4575 s. The saved building history lacks the component split at that exact instant.')
table('Plate|Top motion|Path|Steel share|RC, kN|RC ref.',[[r['plate_mm']+' mm',r['top_Z'].capitalize(),r['path'].capitalize(),f"{float(r['plate_nodal_pct']):.2f}%",f"{abs(float(r['RC_kN'])):,.0f}",f"{float(r['RC_reference_ratio']):.3f}"] for r in rows('Native') if r['step_mm']=='0.02'and (r['plate_mm']=='55'or r['path']=='positive')],[.88,1.27,1,1.15,1.14,1.06],(3,4,5),10)
para('The 55 mm plate carried 50.46% to 56.72% of nodal shear on first loading. The RC force still exceeded the project comparison based on 4.15909 MPa over 0.8L and the net concrete thickness. This flags the wall for a matched response check. It does not establish failure of the composite pier.')
para('The elastic panel at the project stiffness modifier of 0.50 gave 52.63%. The nonlinear calculation allows cracking, loading history and restraint to influence the split. No fixed percentage was assigned.','Cross-check.')
para('Halving the increment from 0.04 to 0.02 mm changed the nodal share by at most 0.011 percentage points. Free-vertical reversals were excluded after a vertical residual. The first free-vertical excursion has a small residual away from the crossing. Steel shell membrane shear is reported separately from nodal shear.','Limits.',True)
cite([('E-SFI-MVLEM-3D wall model','https://kkolozvari.github.io/E-SFI-MVLEM-3D/'),('OpenSees ASDShellQ4',on)])

pg('Numerical model and next comparison')
table('Component|Input used in the comparison',[
 ['Frame','Typical 650 × 1,050 mm beams, 1,300 mm square columns. Fe550 reinforcement and M45 concrete.'],
 ['Receivers','Four 1,168 mm square receivers, 36 at 1,175 mm and 16 retained at 1,250 mm.'],
 ['Walls','225 plated piers. The 55 mm thickness covers 45 piers in the selective case and 225 in the full-height case. Steel Fy = 345 MPa is an analytical assumption.'],
 ['Coupling beams','100 unplated 600 × 1,500 mm headers, 2 m clear. Use the matched modal demand for the hinge input.'],
 ['Braces','M5 has 112 CHS 406.4 × 20 mm braces and no dampers. E = 200 GPa. Check buckling in the dynamic comparison.'],
 ['FVD','Keep Cd = 5,200 kN/(m/s)⁰·⁴ with α = 0.4 per unit, 20 at each M6 level, 13 and 25. M2 and M4 have 20 at level 13.']],[1.42,5.08],(),10)
sub('Tests and interpretation')
para('The three matched models use 32 physical supports and distributed seismic mass. Their gravity and mode checks establish a common starting point. The ESM, MRSM and NLTHA member tables in the workbook refer to the old P36 analyses.')
para('For isolated validation, establish the 96-mode ULS spectrum and record scale for each revised model. Use gravity first, P–Δ, 2.5% damping, the same 0.00001 beam axial multiplier, 0.0025 s nominal step and 10⁻⁷ displacement tolerance for direct comparison. Keep the full records separate from the short intervals.')
para('Save concurrent signed total, plate, reinforced concrete and jamb link actions at all 375 cuts on every accepted step. Check wall response, header rotation, beam and column response, brace buckling, drift and later M6 device work. The numerical comparison assumes perfect bond and ideal force transfer. It cannot establish construction readiness.','Acceptance evidence.',True)
cite([('NBC 105:2025 §9, time histories',nbc+'#page=68')])
doc.save(dest/'Depth650_Review_40.docx')
