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
assert len(resp)==26 and len(frames)==7
src=(root.parent/'LP12_work/doc20.py').read_text(encoding='utf8').split("pg('Which checks exceed their limits?')")[0]
exec(src.replace('28 DEC 2026','29 DEC 2026').replace('17 P36 windows','26 P36 windows').replace('Which checks exceed their limits?','Which results need review?'))
pg('Which results need review?')
para('Hold the full Northridge run. All seven Taper17 layouts completed 13 elastic stages each. The separate P36 nonlinear study has two linked screen flags at one M5 pier. The separate M6 axial trial crossed five beam core strain limits. See pages 10–11.','Decision.')
sub('P36 · Gorkha XY · M5 storey 2')
para('At 47.4575 s the whole pier reached 1.051821 against the plate-only project screen. The reported bar ratio of 2.691470 comes from a fallback formula beyond the RC stress ceiling. Do not size bars from that value. In M6 the same pier reaches 0.933878. Its sampled plate interaction remains above reference. See pages 2 and 8.')
para('The 26 windows have 498 checks within screens, two above, 278 above reference, 99 within reference, six missing and 23 inapplicable. A reference to first yield cannot establish ultimate capacity.',small=True)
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
para('The plate ratio assumes compatible deformation. It leaves wall transfer, connector demand and plate development unresolved. The M6 axial XY result is on page 10.',small=True)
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
assert len(g)==7
def two(r,x,y,fmt):return ' / '.join(format(float(r[k]),fmt)for k in (x,y))
table('Case|Edge drift %|Roof mm|Base shear kN|FVD kN / mm',[[r['layout'],two(r,'edge_X','edge_Y','.4f'),two(r,'roof_X','roof_Y','.1f'),two(r,'Vx','Vy',',.0f'),two(r,'force','stroke','.2f') if r['force']else 'No device'] for r in g],[.48,1.5,1.36,1.8,1.36],(1,2,3,4),10)
para('X / Y peaks can occur at different times. M6 peak force and terminal travel belong to different legs and different storeys. See page 9 for the device comparison.',small=True)
sub('Gorkha YX · 42.380–48.380 s')
yx=[r for r in resp if r['motion']=='Gorkha' and r['direction']=='YX']
assert len(yx)==5
table('Case|Edge drift %|Roof mm|Base shear kN|FVD kN / mm',[[r['layout'],two(r,'edge_X','edge_Y','.4f'),two(r,'roof_X','roof_Y','.1f'),two(r,'Vx','Vy',',.0f'),two(r,'force','stroke','.2f') if r['force']else 'No device']for r in yx],[.48,1.5,1.36,1.8,1.36],(1,2,3,4),10)
para('Compare layouts only within a shared direction and time interval. M0 YX saved three plate components. Repeat it, Loma Prieta YX M0 and Loma Prieta XY M0–M5, retaining the original records.',small=True)
pg('Does M6 resolve the M5 pier flag?')
para('M6 falls below unity for the same whole-pier shear screen. The concurrent plate interaction still exceeds its reference at this pier. The largest interaction occurs at a different base cut. The evidence leaves the wall design open.','Gorkha XY.')
sub('Storey 2 · Y12_Z4-8_X6-12 · elevation 4 m')
piers=read('Progress/PierComparison')
table('Case|Dir|Record s|Pier kN|Screen|Plate V|Local ref.|Max ref.',[[r['layout'],r['direction'],f"{float(r['record_s']):.5f}",f"{float(r['signed_kN']):,.0f}"]+[f"{float(r[k]):.5f}" for k in ('screen','plate_ratio','local_ref','peak_ref')] for r in piers],[.46,.38,.86,.9,.91,.9,1.03,1.06],(2,3,4,5,6,7),10)
para('Time and signed force describe the whole-pier peak. Screen compares 1.30 times its magnitude with the plate resistance. Plate V uses recovered plate shear alone at its own peak. The last two columns show interaction at this pier and across the building.',small=True)
sub('Which resultants drive the plate reference?')
ref=[r for r in read('Progress/PlateSamples')if r['scope']=='Window maximum' and (r['layout'],r['direction']) in [('M5','XY'),('M6','XY'),('M3','YX'),('M4','YX')]]
table('Case|Cut at base|Record s|Axial term|Bending|Total',[[r['layout']+' '+r['direction'],r['cut'].split('@')[0],f"{float(r['record_s']):.3f}"]+[f"{float(r[k]):.4f}"for k in ('axial_term','bending_term','ratio')]for r in ref],[.76,1.82,.94,1.08,.97,.93],(2,3,4,5),10)
para('The project reference uses in-plane bending and axial force at the same sampled time, with resistance reduced for concurrent shear. Out-of-plane forces and torsion are retained separately. The reference cannot verify plate restraint or boundary transfer.')
para('At the target pier all twelve RC-only records report stress above the concrete limit and leave required steel area blank. The M5 XY total peak and the M6 XY total peak fall between stored samples. Their exact plate shares are unresolved.',small=True)
pg('How much work did the dampers do?')
para('The 40 M6 legs recorded 2,230.25 kJ of terminal work, or 8.77% of final input work. Compared with M5, the whole-pier shear fell 11.21% and Y base shear fell 8.99%. Roof movement increased 7.15% in X and 3.42% in Y.','Gorkha XY.')
levels=read('Progress/DeviceLevels')
table('Case|Level|Work kJ|Share %|Force kN|Tag|Travel mm|Tag',[[r['layout']+' '+r['direction'],r['storey'],f"{float(r['terminal_kJ']):,.1f}",f"{float(r['input_pct']):.3f}",f"{float(r['peak_kN']):,.1f}",r['force_tag'],f"{float(r['travel_mm']):.3f}",r['travel_tag']]for r in levels],[.75,.55,.84,.76,.85,.82,1.08,.85],(1,2,3,4,5,6,7),10)
para('The M6 XY source summary lists travel at storey 25. Leg 710013 controls travel at storey 13. Leg 710034 controls force at 25. Studio identifies each leg separately. Terminal displacement includes support flexibility and does not establish rated piston travel.',small=True)
sub('Change from the corresponding layout without FVDs')
pairs=read('Progress/LayoutChanges')
table('Pair|Dir|Drift X|Drift Y|Roof X|Roof Y|Vx|Vy',[[r['control']+' to '+r['device'],r['direction']]+[f"{float(r[k]):+.2f}%" for k in ('edge_X','edge_Y','roof_X','roof_Y','Vx','Vy')]for r in pairs],[.95,.4,.86,.85,.87,.87,.85,.85],(2,3,4,5,6,7),9.5)
para('A positive change is an increase in the peak magnitude. Drift uses the floor edge. Brace replacement also changes the load path, so this comparison cannot isolate the damping coefficient. Keep Cd at 5,200 in the existing study.',small=True)
sub('Member checks that need a closer look')
para('First yield occurred in 961 beam segments for M6 XY, compared with 819 for M5. The M6 peak strain reached 11.916 times yield at beam 549. Columns 233 and 234 also crossed first yield. The M6 brace compression reference reached 1.067. Check cyclic interaction, rotation capacity and connection forces separately.')
para('Gorkha YX from M3 to M4 has 752 to 843 yielded beam segments and zero yielded columns. The coupling yield count fell from 70 to 66. Shear ratios just above 1 round to the queue plateau. The maximum rotation use rose from 0.381 to 0.387. See Coupling yield in Excel.',small=True)
para('The terminal work integral uses each accepted step. Apex forces use the sum and difference of paired leg forces projected along the 3.8 m rise and 3.0 m run. Their sign convention remains unverified.',small=True)
pg('M6 Loma Prieta XY under full axial restraint')
para('Keep the 1.0 trial separate. Peak drifts fell, but base shear increased by about 14% in each axis. Five beam segments crossed the modeled confined concrete strain limit. No baseline beam crossed it.','Decision.')
sub('Matched window · 4.355–9.855 s · P36')
para('The only analysis input change was the beam axial setting. The 0.00001 case adds axial flexibility to 3,300 RC beam segments. The 1.0 case omits that release. Both used the same cage, records, 40 devices, 0.0025 s nominal step and 10⁻⁷ tolerance. Both reached 5.50 s without relaxing tolerance.',small=True)
metrics={r['metric']:r for r in read('Axial/AxialPair')}
def contrast(labels):
    table('Peak or total|Unit|EA 0.00001|EA 1.0|Change',
        [[k.replace(' |N|',' force').replace('FVD terminal work','Device work'),metrics[k]['unit']]+
         [format(float(metrics[k][c]),fmt)for c in ('EA_0_00001','EA_1')]+
         [format(float(metrics[k]['change_pct']),'+.2f')+'%' if k!='Beam axial |N|' else 'See text']
         for k,fmt in labels],
         [2.1,.7,1.28,1.22,1.2],(2,3,4),10)
contrast([('Edge drift X','.4f'),('Edge drift Y','.4f'),('Roof X',',.2f'),('Roof Y',',.2f'),('Base shear X',',.0f'),('Base shear Y',',.0f'),('Beam axial |N|',',.3f'),('Beam shear',',.1f'),('Column axial |N|',',.0f'),('Column shear',',.0f'),('FVD terminal work',',.2f'),('FVD force',',.1f'),('FVD travel','.2f')])
sub('Why check axial restraint first?')
para('Beam 287, segment 100395 on storey 13, governs axial force in both runs. Its peak magnitude rose from 1.218 to 15,150.520 kN. The OpenSees example below shows how restraining length change in RC fibre beams can induce substantial axial forces. Neither setting establishes the actual floor restraint.')
para('Verify diaphragm compatibility, collector forces, local beam growth and connections before changing the queue. Keep the pending YX comparison separate from this XY result. Only the original 0.00001 baselines count toward the 26 completed P36 windows.',small=True)
cite([('OpenSees · Rigid diaphragm consequences','https://opensees.berkeley.edu/wiki/index.php/Rigid_Diaphragm_Consequences'),('Project beam release','https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/f177edb7/components/model/beam_axial_release.py')])
pg('Where did the axial trial exceed its limits?')
para('At storey 8, beam 727 reached 0.03727346 in absolute core compression against the section limit 0.00886097. The native ratio is 4.206477. The corner-bar estimate is 4.11433 and uses a different strain. Both flag the same location.','M6 · Loma Prieta XY.')
flags=[r for r in read('Axial/AxialFlags') if r['category']=='BEAM']
assert len(flags)==5
table('Storey|Beam|Segment|Core strain|Limit|Core use|Bar proxy',[[r['storey'],r['member'],r['element'],f"{abs(float(r['core_compression'])):.7f}",f"{float(r['direct_core_limit']):.7f}",f"{float(r['actual_ratio']):.4f}",f"{float(r['core_ratio']):.4f}"]for r in flags],[.63,.64,.87,1.19,1.11,1.02,1.04],(0,1,2,3,4,5,6),10)
para('The native concrete envelopes and sampled material states both flagged these five locations. These are limits within a numerical model. A recorded limit crossing alone cannot establish physical crushing or predict response beyond the model’s calibration.',small=True)
sub('Yielding and transfer')
para('Beam segments reaching first yield fell from 1,322 to 228, including all five core flags. Columns reaching first yield rose from zero to 21. Column 234 at storey 7 reached 1.304 times first yield. Check simultaneous axial and biaxial bending demands. The coupling hinge peak rose from 0.00607 to 0.00666 rad.')
para('At the storey 2 Y12 pier the shear screen rose from 0.7893 to 0.8136. The highest sampled plate interaction moved to a different cut and fell from 1.9024 to 1.6209. Both remain above the comparison reference.',small=True)
sub('Device participation')
table('EA|Storey|Work kJ|Share %|Force kN|Force tag|Travel mm|Travel tag',[[r['EA'],r['storey'],f"{float(r['terminal_kJ']):,.1f}",f"{float(r['input_pct']):.3f}",f"{float(r['peak_kN']):,.1f}",r['force_tag'],f"{float(r['travel_mm']):.3f}",r['travel_tag']] for r in read('Axial/AxialLevels')],[.65,.6,.84,.76,.85,.92,.96,.92],(1,2,3,4,5,6,7),10)
para('Terminal work fell from 6.31% to 2.18% of final input work. The projected peak apex force decreased 17.20% horizontally and increased 7.98% vertically. Confirm force signs and support flexibility before sizing connections or adjusting Cd. See Axial apex and Axial flags in Excel.',small=True)
doc.save('v20/Depth650_Review_26.docx')
