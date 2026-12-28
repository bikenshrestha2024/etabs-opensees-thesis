from pathlib import Path
import os,csv
root=Path(__file__).resolve().parent
os.chdir(root)
def read(f):
    with Path(f+'.csv').open(encoding='utf-8-sig',newline='') as file:return list(csv.DictReader(file))
resp=read('Progress/Response')
frames=read('Progress/Frame')
periods=read('Progress/Periods')
methods=read('Progress/Methods')
checks=read('Progress/MethodChecks')
assert len(resp)==21 and len(frames)==7
src=(root.parent/'LP12_work/doc20.py').read_text(encoding='utf8').split("pg('Which checks exceed their limits?')")[0]
exec(src.replace('28 DEC 2026','29 DEC 2026').replace('17 P36 windows','21 P36 windows').replace('Which checks exceed their limits?','Which results need review?'))
pg('Which results need review?')
para('Hold the full Northridge run. All seven Taper17 layouts completed the 13 elastic stages. The separate P36 nonlinear study has two linked screen flags at one M5 pier. No trial has matched nonlinear verification.','Decision.')
sub('P36 · Gorkha XY · M5 storey 2')
para('At 47.4575 s the whole pier reached 1.051821 against the plate-only project screen. The reported bar ratio of 2.691470 comes from a fallback formula beyond the RC stress ceiling. Do not size bars from that value. See page 2 for the recorded force split.')
para('The 21 short windows have 399 checks within screens, two above, 233 above reference, 92 within reference, six missing and 20 inapplicable. A reference to first yield cannot establish ultimate capacity.',small=True)
sub('Taper17 by method')
table('Case and method|Peak ratio|Location and interpretation',[
['M0 · ESM ULS','1.000354','Storey 20, beam 298 END and 306 START. Both ends meet wall nodes.'],
['M2 · ESM ULS','1.000723','Same ends at storey 20. The 5% bending allowance controls. See page 4.'],
['M4 · ESM SLS','1.002576','Four wall ends at storey 6. Signed actions give 0.954866 before the allowance.'],
['M5 · ESM ULS','1.002185','Storey 4 coupling beams. The signed value is 0.986192. The bound combines independent peaks.'],
['M6 · ESM SLS','1.002544','The same four storey 6 ends as M4. The steel and links remain provisional.'],
['M5 · MRSM ULS','0.980393','Coupling diagonals govern the strength screens across all layouts.'],
['M6 · links','0.999947','Beam 536 at 67.8 m. At fixed force, four Ø16 legs at 200 mm give 0.799957.']
],[1.55,.88,4.07],(1,))
para('Across the seven layouts, 150 strength checks are within screen. Of 253 comparisons, five exceed their reference. Each row may cover several locations. Check anchorage, wall transfer and cyclic performance separately.',small=True)
cite([('NBC 105:2025',nbc),('PEER tall building guidelines',peer),('ASCE 7-22',asce),('AISC 341-22',aisc)])
pg('Why the M5 wall has two flags')
para('Gorkha XY, storey 2, Y12_Z4-8_X6-12 at elevation 4 m. The P36 model includes a 36 mm plate in a 600 mm wall. All six plate resultants were recorded at 376 sampled times. The total shear envelope covers 3,129 states.','P36.')
table('Check|Demand|Basis|Ratio|Interpretation',[
['Whole pier','9.044 MPa','8.598 MPa','1.051821','Over the project screen.'],
['Plate shear','16,933 kN','40,241 kN','0.420799','Recovered plate force only.'],
['RC stress','11.305 MPa','4.159 MPa','2.718157','Gross RC check on 0.8L.'],
['Bar fallback','1,691 mm²','628 mm²','2.691470','Required area is blank.']
],[1.1,1.04,1.0,.88,2.48],(1,2,3),10)
para('The bar screen switches from minimum reinforcement to a full-shear calculation when the plate screen is exceeded. The native pier record says STRESS_ABOVE_LIMIT. Adding steel to reach 1,691 mm² would leave the concrete stress issue unresolved.')
sub('Recorded forces around the peak')
table('Record s|Total shear kN|Plate shear kN|Source',[
['47.4450','32,271.77','16,818.48','Sample before peak'],
['47.4575','32,558.54','Unknown','All-step total peak'],
['47.4650','32,361.96','16,843.99','Sample after peak']
],[1,1.37,1.42,2.71],(0,1,2))
para('Do not subtract independently timed peaks. The separate sampled plate interaction reference reaches 1.800667 at the base of X12_Z0-2.5_X16-18. Its concurrent section forces need their own check.',small=True)
sub('Plate thickness at unchanged total shear')
plate=read('Progress/PlateTrial')
table('Thickness mm|Resistance kN|Ratio|Basis',[[r['plate_mm'],f"{float(r['phiV_kN']):,.1f}",f"{float(r['use']):.6f}",r['basis']] for r in plate],[1.38,1.46,1.1,2.56],(0,1,2),10)
para('The project compares 1.3 times whole-pier shear with 0.90 × 0.60 × Fy × plate area. The 1.3 multiplier is separate from AISC 341-22 H6-1. These figures assume 345 MPa steel. Verify H6 applicability, buckling restraint, connectors and boundary forces before taking credit. A thicker plate changes stiffness and requires reanalysis.',small=True)
cite([('AISC 341-22, H6.1 and H6.5',aisc),('NBC 105:2025',nbc)])
pg('Taper17 across seven layouts')
para('Each layout has 13 completed stages. Gravity reactions balance the applied loads. The static check uses the model’s own Rayleigh period and cap. The empirical period is common for the same wall geometry and direction. The 99.6 m tower uses ULS ESM here for comparison.')
def pval(k,s,a):
 return next(r for r in periods if (r['layout'],r['state'],r['axis'])==(k,s,a))
def pair(k,s,v):return ' / '.join(f"{float(pval(k,s,a)[v]):.4f}" for a in 'XY')
table('Case|Gravity kN|ULS Rayleigh s|ULS drift %|SLS drift %|Min mass %',
[[k,f"{float(r['gravity_kN']):,.0f}",pair(k,'ULS','rayleigh_s'),pair(k,'ULS','peak_MRSM_drift_pct'),pair(k,'SLS','peak_MRSM_drift_pct'),f"{min(float(u['mass_pct'])for u in periods if u['layout']==k):.3f}"]for r in frames for k in [r['layout']]],[.47,.86,1.39,1.42,1.42,.94],(1,2,3,4,5),10)
para('Drift values are MRSM peaks in X / Y. Minimum modal mass includes both directions and limit states. The minimum is checked before rounding.',small=True)
sub('Where reserve is smallest')
table('Case|Frame 25%|Min SCWB|Link use|Beam zone|Initial P–Δ X / Y',[[r['layout'],f"{float(r['frame25']):.6f}",f"{float(r['scwb']):.4f}",f"{float(r['links']):.6f}",r['link_zone'].lower(),f"{float(r['PdeltaX']):.4f} / {float(r['PdeltaY']):.4f}"]for r in frames],[.5,1,.93,.88,1.39,1.8],(1,2,3,5))
para('The strong column / weak beam strength ratio has a lower target of 1.2. Beam link utilization is close to 1 in every layout. At M6’s floor 20 ends, four Ø40 bars per face with 300 mm middle links increase link use to 1.1261. Reducing pitch to 250 mm gives 0.9384. These options do not address floor 6.')
sub('Wall and outrigger force path')
para('M6 includes 36 inverted V brace pairs and 20 damper pairs. Each leg spans 3.0 m horizontally and rises 3.8 m. The ULS spectrum screens reach 0.5667 for CHS and 0.8656 for the RC wall. Plate compatibility reaches 0.4054. Connection transfer and anchorage remain open. No static damper force is credited.')
pg('What changes at the M2 wall ends?')
para('M0 and M2 use three Ø40 bars per face at beam 298 END and 306 START. The study increases bending moment by 5%. The reinforcement selector increases it by 0.5%. Applying either factor to the same signed forces leaves the torsion term unchanged.')
ends20=read('Progress/WallEnds')
table('Case|Beam end|Moment kNm|Raw use|At 1.005|At 1.05|Unity factor',
[[r['layout'],r['beam']+' '+r['zone'],f"{float(r['moment_kNm']):,.2f}"]+[f"{float(r[k]):.6f}"for k in ('raw','selector','review','factor_at_unity')]for r in ends20 if r['layout'] in ('M0','M2')],[.47,.95,1.13,.96,.98,1.0,1.01],(2,3,4,5,6),10)
para('Each end has 32 signed cuts. The unity factor solves for the multiplier that makes the adjusted moment plus equivalent torsional moment equal the section resistance. The wall nodes are 2020 and 2021 at elevation 79.8 m.',small=True)
sub('Seven M2 trials at unchanged forces')
bars=[r for r in read('Progress/Bars') if r['layout']=='M2']
table('Per face|Pitch mm|Flexure|Local links|Peak flexure|Peak links|Flags',
[[r['trial'].split('-')[0].replace('D','Ø'),r['middle_mm']]+[f"{float(r[k]):.6f}"for k in ('local_flex','local_links','all_flex','beam_links')]+[r['beam_over']]for r in bars],[.77,.81,1,1,1.15,1.07,.7],(1,2,3,4,5,6),10)
para('Pitch is for six-leg Ø12 middle links. Four-leg Ø10 end links remain at 100 mm. Peak values cover all beam zones, so the controlling location can move.',small=True)
para('Five Ø32 bars per face with 250 mm middle spacing warrant a detailing review. Four Ø40 bars give lower local flexural demand relative to capacity but drive link use above 1 at 300 mm spacing. The 250 mm options still leave very little reserve at other beams.')
para('These trials cannot verify development and confinement at wall nodes. Beam 547 END controls link use elsewhere. Recheck the plate, anchorage, shear transfer, wall cage and cyclic strain before selecting bars.',small=True)
pg('Load sharing and spectrum checks')
para('The M2 model has 10 inverted V damper pairs. All 20 replaced brace locations are omitted from the elastic brace check. There is no CHS result for this layout. The support split measures where the elastic load goes. It does not measure the energy dissipated by a damper.')
layout=read('Progress/LayoutReview')
table('Case|Walls X %|Frame X %|Walls Y %|Frame Y %|25% check',
[[r['layout']]+[f"{float(r[k]):.4f}" for k in ('wall_X','frame_X','wall_Y','frame_Y')]+[f"{float(r['frame25']):.6f}"] for r in layout],[.6,1.12,1.12,1.16,1.2,1.3],(1,2,3,4,5))
para('Each share is the minimum of both signed ESM ULS eccentricities after cancelling gravity. The last column is member utilization in the independent frame model with a quarter of the lateral action. A share above 25% cannot establish frame capacity.',small=True)
sub('M4 spectrum results')
m2=[r for r in methods if r['layout']=='M4' and r['method']=='MRSM_ULS' and r['group'] in ('RC wall method envelope','Taper17 combined screen','Coupling diagonal groups','Column P-M-M','Beam flexure and torsion','CHS workpoint')]
assert len(m2)==6
table('Governing check|Storey|Location|Ratio|Basis',[[r['group'].replace('Taper17 combined screen','Plate interaction'),r['storey'],r['critical'],f"{float(r['peak_use']):.6f}",'Compatibility' if r['basis']=='Elastic compatibility' else 'Strength screen'] for r in m2],[1.88,.57,1.74,.95,1.36],(1,3),10)
para('M4 ULS modal mass reaches 93.914622% in X and 90.102044% in Y. SLS peak drifts reach 0.108052% and 0.132896%. The M4 geometry includes 18 inverted V brace pairs and 10 damper pairs.')
para('The plate ratio assumes compatible deformation. It leaves wall transfer, connector demand and plate development unresolved. The isolated M6 axial sensitivity remains in progress.',small=True)
pg('Storey 6 wall ends in M4 and M6')
para('The signed service actions cover 16 cuts per end. The same bending allowance explains all eight flags. Each end meets a wall. The column joint check cannot establish bar development there.')
ends=[r for r in read('Progress/WallEnds') if r['layout'] in ('M4','M6')]
table('Case|Beam end|Node|Raw ratio|At 1.005|At 1.05|Unity factor',[[r['layout'],r['beam']+' '+r['zone'],r['node']]+[f"{float(r[k]):.6f}" for k in ('raw','selector','review','factor_at_unity')]for r in ends],[.5,1.06,.6,1.05,1.04,1.04,1.21],(2,3,4,5,6),10)
para('The 1.05 review factor is an analytical assumption. It changes bending only. Both the raw and the 1.005 selector ratios are below unity. SLS drift and ULS strength are separate checks.',small=True)
sub('M4 bar and link trials at fixed force')
trials=read('../Study23/M4/Ends/Trial')
table('Bars per face|Pitch mm|Clear mm|Flexure|Local links|Beam flags',[[r['trial'].split('-')[0].replace('D','Ø'),r['end_mm']+' / '+r['middle_mm'],f"{float(r['clear_mm']):.1f}",f"{float(r['local_flex']):.6f}",f"{float(r['local_links']):.6f}",r['beam_over']]for r in trials],[1.15,1.04,.88,1.12,1.2,1.11],(1,2,3,4,5),10)
para('Pitch gives end / middle spacing for four Ø10 and six Ø12 legs. Seven Ø32 bars per face with 75 / 175 mm spacing reduce local use in the trial. The original spacing with seven bars gives eight link flags. No detailing change has been installed.')
para('Check development length, bend geometry, confinement, congestion and the plate interface at each wall. Elsewhere M4 beam 536 reaches 0.999429 on links. M6 reaches 0.999947. See the separate M4 and M6 trials in Excel.',small=True)
pg('Coupling beams and Gorkha records')
sub('Why the M5 bound crosses 1')
para('At floor 4 the X6 and X12 wall lines have two openings each, at 8–10 m and 14–16 m. The 10Ø36 diagonal groups require review. A signed combination keeps the axial force, shear and moment together at the same cut. The independent envelope can pair peaks from different load cases.')
table('M5 floor 4|ESM bound|ESM signed|MRSM bound|What changes',[
['10Ø36','1.002185','0.986192','0.980393','27.1° original detail'],
['14Ø32','0.981448','0.965568','0.960250','24.5° fixed-force trial']
],[1.05,1.02,1.05,1.15,2.23],(1,2,3))
para('The trial leaves 0.75 mm of nominal spare clearance per side beyond a 32 mm gap. Hoop utilization changes from 0.698 for the whole cage to 1.280 for a square subgroup assumption. The trial needs a three-dimensional detailing and confinement review. No reinforcement change was applied.')
sub('P36 · Gorkha XY · 41.785–49.285 s')
g=[r for r in resp if r['motion']=='Gorkha' and r['direction']=='XY']
assert len(g)==6
def two(r,x,y,fmt):return ' / '.join(format(float(r[k]),fmt)for k in (x,y))
table('Case|Edge drift %|Roof mm|Base shear kN|FVD kN / mm',[[r['layout'],two(r,'edge_X','edge_Y','.4f'),two(r,'roof_X','roof_Y','.1f'),two(r,'Vx','Vy',',.0f'),two(r,'force','stroke','.2f') if r['force']else 'No device'] for r in g],[.48,1.5,1.36,1.8,1.36],(1,2,3,4),10)
para('X / Y peaks need not coincide. M4 has 20 devices with positive terminal work totaling 1,264.25 kJ, or 5.01% of final input work. Compared with M3, M4 has slightly higher Y drift and roof displacement and lower Y shear. The layout changes too. The recorded work does not establish an optimum Cd or rated piston travel.')
para('Peak strain / first yield reaches 13.638 on M4 beam 458 and 11.535 on M5 beam 287. Check cyclic strain and deformation limits. The isolated M6 axial comparison is incomplete.',small=True)
para('Repeat Loma Prieta XY M0–M5 for shear-only plate data. Loma Prieta YX M0 and Gorkha YX M0 have three components. Keep the original records alongside all repeats.',small=True)
doc.save('v20/Depth650_Review_24.docx')
