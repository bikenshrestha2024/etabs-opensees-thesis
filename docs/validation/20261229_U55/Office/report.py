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
findings=[
['Wall','Held','600 mm gross, 545 mm concrete with a centred plate','M5 Gorkha XY at 47.4575 s gives a concrete reference of at least 1.436 on P36 actions. Recover RC, plate and link forces together.'],
['Plate','Held','55 mm at all 275 wall objects. Assumed fy 345 MPa.','Sampled interaction 0.943629. Separate peak bound 1.386139. Confirm grade, plate restraint, transfer, edge connections and boundaries.'],
['Beams','Held','Trial F, 650 × 1,050 to 1,250 × 1,250 mm','M2 beam 310 start reaches 0.999856 at frozen actions. Four wall ends cannot fit nine Ø40 bars in one straight layer.'],
['Columns','Held','1,300 mm square, four Fe550 cages','Frozen column strength 0.937567. Recover simultaneous biaxial actions, verify joints, confinement and anchorage.'],
['Coupling','Held','600 × 1,500 mm, 2 m clear. Plate excluded.','P36 rotation screen 0.421. Verify shear transfer, diagonals, hinge calibration and wall anchorage.'],
['Braces','Held','CHS 406.4 × 20 mm, inverted V, no ribs','Frozen axial 0.773655. Reconcile cyclic compression, effective length, buckling and unbalanced beam loading.'],
['Dampers','Held','Cd 5,200 kN(s/m)^0.4, α 0.4','P36 factored demand 2,423 kN and 48.89 mm in separate windows. Capacity and qualification remain open.']]
sheet('Findings','Uniform 55 mm plate   /   No layout is approved','M0–M6  •  40 P36 intervals and 343 tapered-model combinations. No solver was started. Changing the wall changes the response. All uniform 55 mm results here use old forces.','Member|Release|Candidate or assumption|Controlling evidence and next check',[17,13,41,70],findings,ht=54)
wall=rows('Layouts40')
sheet('Walls','Wall and plate ratios by layout','Whole pier uses 1.3 × total shear. Sampled interaction uses concurrent in-plane forces. Bounds combine separate maxima. Concrete columns are stress comparisons for cuts without link shear.','Layout|P36 pier|55 pier 345|55 pier 335|Sample 345|Sample 335|Bound 345|Bound 335|RC sample|RC lower bound|Missing N/M|RC + link',[12,12,12,12,12,12,12,12,12,13,12,12],[[r['layout']]+vals(r,'P36_screen whole_345 whole_335 sample_345 sample_335 upper_345 upper_335 rc_sample rc_peak_lower missing_NMV unresolved_RC') for r in wall],'C:u D:u E:u F:u G:u H:u I:u J:u K:u L:i M:i')
sheet('M5 pier','Gorkha XY   /   M5 at storey 2, 47.4575 s','Y12_Z4-8_X6-12 at elevation 4 m. Total and plate maxima can occur at different times. Plate subtraction gives a lower bound on RC demand here because link shear is zero.','Case|Plate mm|fy MPa|Length mm|Total peak kN|Plate peak kN|Screen capacity kN|Whole D/C|RC lower bound',[19,12,12,14,18,18,19,16,18],[[name,t,fy,6000,32558.54144705252,16933.270788830847,None,None,None]for name,t,fy in [('P36',36,345),('U55',55,345),('Sensitivity',55,335)]],'F:d G:d H:m I:u J:u')
sheet('Members','Seven member families by layout','The P36 screen and reference columns use different criteria. Each peak may occur at a different location. Frozen F includes all methods. U55 has no computed member response.','Layout|Family|Windows|P36 screen|Screen key|Peak location|P36 ref.|Reference key|F fixed|F check|U55',[10,16,10,13,25,31,13,24,13,20,12],[[r['layout'],r['member']]+vals(r,'P36_windows P36_screen')+[r['P36_key'],r['P36_location'],num(r['P36_reference']),r['reference_key'],num(r['Trial_F_fixed']),r['F_key'],r['U55_status']]for r in rows('Members')],'E:u H:u J:u',44)
sheet('By method','Method and member status   /   Filter by layout or family','P36 histories supply NLTHA only. Static rows use F with old actions. NO SPLIT means no method-specific check. F links, joint checks and mechanisms appear in FEnvelope.csv.','Layout|Family|Method|Source ratio|Check|Location|Source only|U55',[10,16,15,15,26,32,21,15],[[r['layout'],r['member'],r['method'],num(r['source_ratio']),r['source_check'],r['source_location'],r['source_status'],r['uniform55']]for r in rows('MethodStatus')],'E:u',32)
sheet('Frame','Trial F   /   343 frozen action combinations','All values use Preview50 actions. SCWB is the available column to beam strength ratio. Higher is better. The separate link spacing ratio reaches exactly 1.000 for every layout.','Case|Flexure + torsion|Apex|Links|Column|P–M–M|Min SCWB|CHS|Release',[12,20,15,15,15,15,15,15,13],[[r['layout']]+vals(r,'flexure mechanism links column pm SCWB brace')+[r['release']]for r in rows('FLayouts')],'C:u D:u E:u F:u G:u H:u I:u')
sheet('Fit','Wall ends   /   Straight one-layer geometry','Assume 40 mm cover, no tie allowance and clear gap equal to one bar diameter. Each strip has 232.5 mm before ties. Rerouting, bend radius, development and connector clearance remain open.','Storey|Beam|End|Node|Bars / face|Ø mm|Ideal max|Excess|In plate|Cover clash|Pier objects',[12,10,12,12,13,12,14,12,12,14,18],[[int(r['storey']),r['beam'],r['zone'],r['node']]+vals(r,'bars_per_face dia_mm ideal_max excess_bars plate_clash cover_clash')+[r['pier_objects']] for r in rows('WallEndFit')])
s=rows('Settings')
sheet('Periods','Preview50   /   Directional period selection','Seconds. Empirical periods are common by axis. Rayleigh estimates depend on stiffness and layout. Rebuild modal properties and mass before using the uniform plate.','Case|State|Axis|Empirical|Cap|Rayleigh|Adopted|T1 modal|T90|Mass %|Modes|Combo modes',[10,10,10,14,14,14,14,14,13,12,11,12],[[r['layout'],r['state'],r['axis']]+vals(r,'empirical_s cap_s rayleigh_s adopted_s eigen_T1_s T90_s mass_pct modes combo_modes')for r in s],'E:u F:u G:u H:u I:u J:u K:z')
sheet('ESM','Equivalent static method   /   Tapered baseline','ULS serves as a reference. Compare SLS separately. Directional drifts include the saved amplification. Verify gravity, support mapping and the response combination basis in the rebuilt model.','Case|State|Axis|Weight kN|Cd|Shear kN|Drift|Limit|Storey|P–Δ ratio|θ max|Eligible',[10,10,9,17,14,17,14,13,11,14,13,13],[[r['layout'],r['state'],r['axis']]+vals(r,'seismic_kN cd ESM_kN ESM_drift drift_limit ESM_floor ESM_pdelta_ratio theta_max')+[r['eligible_ESM']]for r in s],'E:m F:u G:m H:p I:p K:z L:z')
sheet('MRSM','Modal response spectrum   /   84 independent cases','Preview50 CQC at 5% damping. V scales forces only. Roof and drift use the saved ETABS comparison convention. CombinationSpectra.csv records the separate force recovery basis.','Layout|State|Case|Raw kN|V factor|Scaled kN|Disp. factor|Drift|Limit|Storey|Roof mm|Mass %',[10,10,15,15,13,15,12,13,13,11,13,14],[[r['layout'],r['state'],r['case']]+vals(r,'raw_kN force_scale scaled_kN displacement_scale drift limit peak_floor roof_design_mm mass_pct') for r in rows('Spectra')],'E:m F:z G:m I:p J:p L:m M:z')
sheet('NLTHA','Nonlinear histories   /   Model and solver inputs','The first group reproduces P36. Trial F lists planned inputs only. A U55 rebuild requires new periods, spectra, weights, assignments and recorder verification.','Model|Parameter|Value|Units|Qualification',[17,27,33,18,56],[[r[k]for k in ('model','setting','value','units','qualification')]for r in rows('Setup')],ht=53)
sheet('Intervals','P36   /   Completed nonlinear windows','Each row describes a short interval. Damping terms use the mass and committed stiffness matrices. Recompute for each model. The energy column is numerical relative error.','Layout|Record|Dir.|Start s|End s|T1 s|T20 s|αM /s|βK s|Steps|Splits|Min Δt s|Error',[10,16,8,11,11,12,12,12,13,10,10,13,15],[[r['layout'],r['earthquake'],r['direction']]+vals(r,'start_s end_s T1_s T20_s alphaM_per_s betaKcomm_s accepted_steps bisections minimum_accepted_dt_s energy_max_relative_error')for r in rows('RunSettings')],'E:d F:d G:z H:z I:u J:u M:u N:u')
sheet('Coverage','Fixed actions   /   Wall comparison by interval','Blank interaction fields indicate missing channels. The RC lower bound uses zero-link cuts only. The number of exact times does not establish six-component recovery.','Case|Record|Dir.|Pier 345|Sample 345|Bound 345|RC sample|RC lower|Cuts|Missing N/M|Time matches|RC + link',[10,16,8,13,14,14,14,14,10,12,12,12],[[r['layout'],r['earthquake'],r['direction']]+vals(r,'whole_345 sample_345 upper_345 rc_sample rc_peak_lower cuts missing_NMV signed_peak_count unresolved_RC') for r in rows('Windows40')],'E:u F:u G:u H:u I:u')
sheet('Dual frame','Moment frame   /   Independent 25% resistance requirement','Directional reference from the saved Preview50 ULS base shears. The frame capacity needs a separate check. A force share in the combined model cannot demonstrate independent resistance.','Case|Axis|Source|Base shear kN|25% required kN|Frame capacity|U55 action',[14,12,19,21,21,21,20],[[r['layout'],r['axis'],r['model']]+vals(r,'reference_base_kN frame_25pct_kN')+[r['capacity'],r['U55']]for r in rows('DualFrame')],'E:m F:m')
sheet('Beam strain','All beam segments   /   P36 first-yield comparisons','The largest bar strain divided by first-yield strain measures inelastic demand. It cannot certify hinge rotation, fracture, cyclic capacity or the new cage. The reported time is a first-yield bound.','Layout|Earthquake|Dir.|Storey|Member|Element|Yield ratio|Tension|Comp.|At yield|Segments|First by s',[11,16,10,11,11,13,14,14,14,12,12,14],[[r['layout'],r['earthquake'],r['direction'],int(r['storey']),r['member'],r['element']]+vals(r,'yield_ratio tension_strain compression_strain at_yield segments first_yield_before_s') for r in rows('BeamYield')],'H:z I:p J:p M:z')
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf8')

nbc="https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page="
aisc="https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178"
pg('Can a 55 mm plate clear the wall?')
para('The whole-pier shear check falls below 1.0 with the thicker plate. The concrete still exceeds the project stress reference under the saved forces, and four beam ends lack room for their proposed bars. Keep the seven layouts on hold.','No all-member pass.')
sub('What changed in the calculation')
para('A centred 55 mm plate leaves 545 mm of concrete in a 600 mm wall. Preview50 used 55, 55, 50, 45 and 40 mm on storeys 1–5, then 36 mm. Making all storeys 55 mm changes 253 of 275 wall objects per layout. The 100 coupling beams remain separate.',small=True)
para('Across 3,386.4 m² of wall panels, the uniform plate occupies 186.252 m³. It replaces 55.5016 m³ of concrete relative to the taper and 64.3416 m³ relative to P36. New mass, stiffness, periods and force distribution remain unknown.',small=True)
sub('What the saved forces show')
table('Layout|P36 pier|55 pier|Plate sample|Plate bound|RC sample|RC floor',[[r['layout']]+[f"{float(r[k]):.3f}"for k in ('P36_screen','whole_345','sample_345','upper_345','rc_sample','rc_peak_lower')]for r in wall[:-1]],[.79,.83,.77,1.09,1.05,1.04,.93],(1,2,3,4,5,6),10)
para('Each column shows its own maximum. Steel uses assumed fy 345 MPa. The plate sample combines forces recorded together. The upper bound combines separate peaks. RC floor means a lower bound on the concrete comparison at peak total shear where link shear is zero.',small=True)
para('The audit covers 40 short P36 windows, 15,000 wall cuts and 343 combinations from the tapered baseline. Trial F changes the frame schedule at those saved actions. None of these cases solved an all-storey 55 mm structure.',small=True)
sub('How to use the package')
para('Filter By method in Excel to compare a layout and member. Use Walls and M5 pier for the thickness sensitivity, Fit for conflicts, and Dual frame for the independent resistance target. Blank results indicate missing or inapplicable checks.',small=True)
pg('Where the M5 wall remains unresolved')
para('Gorkha XY, storey 2, pier Y12_Z4-8_X6-12 at elevation 4 m. The archived P36 model reached 32,558.54 kN at 47.4575 s. The signed plate and concrete channels are missing at that instant.')
table('Thickness|Steel fy|Screen capacity|Pier ratio|RC lower bound',[['36 mm','345 MPa','40,240.8 kN','1.051821','1.388'],['55 mm','345 MPa','61,479.0 kN','0.688464','1.436'],['55 mm','335 MPa','59,697.0 kN','0.709016','1.436']],[1.1,1,1.65,1.15,1.6],(1,2,3,4))
para('The whole-pier screen divides 1.3 times the total shear by 0.9 × 0.6 × fy × t × L, using a 6,000 mm length and converting N to kN. The 1.3 factor belongs to the project screen. The 335 MPa row tests a lower yield stress for the plate. Require a thickness-specific steel certificate.',small=True)
sub('Concrete and plate share')
para('With zero link shear and a plate envelope of 16,933.27 kN, the saved concrete force at the peak must have been at least 15,625.27 kN in magnitude. The reference uses 0.8L × 545 mm × 0.62√45 MPa. The ratio is a fixed-force comparison. A change in plate thickness can change both forces.',small=True)
para('Of 9,000 zero-link cuts, 1,461 exceed the reference at sampled times and 378 exceed it even on the lower bound. The largest sample is 2.024 at M4 Loma Prieta XY, 8.375 s. For 6,000 other cuts, subtraction leaves concrete plus link. Direct.csv supplies separate checks on 750 cuts.',small=True)
para('The horizontal-bar ratio of 2.691 repeats an RC fallback at M5. Counting both archived rows as independent failures would duplicate the same calculation.',small=True)
sub('Plate interaction and restraint')
para('At 345 MPa, signed samples reach 0.943629 in M6 Loma Prieta XY. The separate-peak bound reaches 1.386139 in M3 Chi-Chi YX. At 335 MPa these become 0.987974 and 1.451548. Six windows lack plate N and M. A bound above unity cannot establish simultaneity.',small=True)
para('Confirm H6 applicability, steel or composite boundaries, edge connections, anchors, interface transfer and elastic plate buckling restraint. Check boundary forces from steel yielding and active concrete. A thicker plate can increase those forces.',small=True)
cite([('AISC 341-22 • H6',aisc),('NBC 105:2025 • wall detailing',nbc+'97')])
pg('Candidate sections and reinforcement')
para('The same Trial F section schedule appears in all seven saved assemblies. Use BeamZones.csv and ColumnCages.csv to inspect the actual assignments. The nonlinear cage mapping remains unverified.',small=True)
table('Member|Candidate dimensions and details|Evidence to resolve',[
 ['Beams','650 × 1,050 typical. Also 800 × 1,050, 900 or 1,100 × 1,150 and 1,250 square.','M2 beam 310 start, 55.8 m, ESM ULS at 0.999856. M1 beam 402 middle links at 0.999804.'],
 ['Columns','1,300 square. A, B, C have 20, 28, 48 Ø36. D has 12 Ø36 and 44 Ø40.','Frozen strength 0.938 and P–M–M 0.629. Check concurrent actions and joint shear.'],
 ['Wall','M45, 600 gross and one 55 plate. P36 M5 critical pier had horizontal Ø20 at 125.','Recheck web and end reinforcement, confinement, connectors and anchorage.'],
 ['Coupling','600 × 1,500, clear 2,000. P36 diagonal groups by storey below.','P36 hinge demand 14.73 of 35 mrad. Verify shear and diagonal development.'],
 ['Brace','CHS 406.4 × 20. Inverted V, full leg 4.841 m with 3 m run and 3.8 m rise.','Trial F uses E 200 GPa and K = 1. Check gussets, beam imbalance and cyclic buckling.'],
 ['FVD','Cd 5,200 kN(s/m)⁰·⁴, α 0.4. Model spring 362,478 kN/m.','P36 demands with margins reach 2,423 kN and 48.89 mm separately. Ratings assumed.']
],[1.05,2.63,2.82],(),10)
para('Dimensions in mm. P36 coupling groups by floor are 10Ø36 at 1–10, 8Ø36 at 11–17, 6Ø36 at 18–24 and 10Ø32 at 25. These are archived design entries. The analysis models a midspan hinge.',small=True)
sub('Detailing governs before another long run')
para('Trial F has 54 joints under review. At storey 13, 287 END, 295 START, 321 END and 331 START each need nine Ø40 bars per face. With 40 mm cover and one diameter clear, the two 232.5 mm strips can fit at most six in one row before ties. Re-detail and recheck effective depth, anchorage, transverse plates and capacity shear.',small=True)
para('Confirm Fe550 TMT elongation above 14.5% and calculate development. Table 4.3 stops at Fe500. The minimum saved column-to-beam strength ratio is 1.21149. This omits verification of wall terminations.',small=True)
cite([('NBC • material grades',nbc+'80'),('Joint and anchorage rules',nbc+'94')])
pg('Gravity, ESM and MRSM setup')
para('Use 25 storeys, 4.0 m typical, 3.8 m at 13 and 25, 99.6 m total. Retain 140 mm slabs, 32 physical supports and the wall-base mesh. Use separate models for each layout. Recalculate replacement weight and check equilibrium, joint mapping and support reactions.',small=True)
sub('Loads and system assumptions')
para('The study uses floor live load 4 kPa, roof 1.5 kPa, finishes and partitions 1.5 kPa each. Keep full D + L for gravity reconciliation. The saved seismic basis is D + 0.3L with roof live excluded. Check occupancy and any storage separately. Factored gravity is 1.2D + 1.5L.',small=True)
para('Preview50 uses soil C, Z 0.35, I 1.0, Rμ 3.5 and overstrength 1.4 ULS / 1.2 SLS. At 99.6 m the code requires Vs30. Its evidence is missing from the reviewed setup. Verify the site and dual-system classification. The moment frame must independently resist at least 25% of design base shear. The baseline targets span 7,139–7,928 kN. Recalculate them for the changed model.',small=True)
table('Setting|Equivalent static|Response spectrum',[
 ['Scope','SLS check. ULS comparator and base-shear reference at this height and period.','Independent 96-mode analyses at both states. Use CQC, 5% and ≥90% directional mass.'],
 ['Inputs','Empirical X/Y 1.64775 / 1.59450 s. Caps 2.05968 / 1.99312 s. Recompute Rayleigh by layout.','Use the gravity tangent. Saved wall/slab modifiers are 0.50/0.25 ULS and 0.70/0.35 SLS.'],
 ['Actions','Both axes and signs. Include torsion. Check P–Δ and overturning separately.','0 and ±5% eccentricity. Scale forces by max(1, VESM / Vmodal). Leave displacements unscaled by that factor.'],
 ['Peak drift','ULS 1.14059%, SLS 0.19228%. M2 Y, storey 15.','ULS 0.68231%, SLS 0.13460%. Same layout, axis and storey.']
],[1.03,2.64,2.83],(),10)
para('All 336 horizontal definitions still require a response basis. ULS uses D + 0.3L or 0.9D with earthquake actions. SLS uses D + 0.3L with its actions. Resolve the saved drift factors of 2.975/0.85 for ESM versus 3.5/1.0 for MRSM. Verify the legacy gross-shell label against the net concrete assignment.',small=True)
para('The separate combination recovery used 96 modes for the M0 ULS retry and 48 for M0 SLS. Retained directional mass exceeds 90%. The first-order combination forces require a separate stability review.',small=True)
cite([('NBC • dual system',nbc+'23'),('Soil',nbc+'44'),('ESM scope',nbc+'37'),('System factors',nbc+'54'),('MRSM',nbc+'63')])
pg('Nonlinear histories and release checks')
para('The archive contains 40 short P36 windows from three earthquakes. Across these windows 98,084 steps were accepted with 4,684 bisections. Numerical convergence does not establish member safety.',small=True)
table('Record|XY interval, s|YX interval, s|Coverage',[
 ['Loma Prieta','4.355–9.855','4.355–11.855','M0–M6 both'],
 ['Gorkha','41.785–49.285','42.380–48.380','M0–M6 both'],
 ['Chi-Chi','34.875–38.875','34.875–38.875','XY all, YX M0–M4']
],[1.35,1.57,1.6,1.98],(),10)
sub('Reproduce the P36 controls')
para('Use 3D gravity preload, P–Δ, inherent torsion, confined Concrete04 frame cores, Fe550, E_SFI_MVLEM_3D walls, a separate plate, and the pinched coupling hinge. The beam axial multiplier was 0.00001. Compare with 1.0 under matching constraints before accepting the load path.',small=True)
para('P36 brace design used E 200 GPa and lengths of 3.376–3.504 m while the nonlinear steel used 210 GPa. Trace the full work-point length and actual end restraint before transferring Trial F assumptions. Installed CHS counts from M0 to M6 are 0, 20, 0, 56, 36, 112 and 72. FVDs replace host legs in inverted V pairs, with 20 at level 13 in M2 and M4 and 40 over 13 and 25 in M6.',small=True)
para('The baseline used 2.5% Rayleigh damping at modes 1 and 20 with mass and committed stiffness. Gravity used UmfPack and transient response used Pardiso. Use Newmark γ 0.5, β 0.25, Krylov recovery, NormDispIncr 10⁻⁷ and bisection. The matched input step was 0.005 s, integration 0.0025 s, with 9.81 m/s² per g and an additional factor of 1.0. Verify upstream scale factors.',small=True)
sub('Before release')
para('Rebuild all seven layouts with verified cages and plate masses. Validate settings, independent frame strength and response combinations first. Review beam strain, brace compression, column axial demand and all 54 joint locations with the structural engineer.',small=True)
para('For complete motions, screen the hazard and scale each pair to C(T)/Ωu over Tn to RμT1. Use the lower component factor on both within 0.33–3. Swap XY and YX. Limit Δt to the minimum of record spacing, T1/100, Tn and 0.01 s. Verify drift, residuals, component limits, device work, energy and signed RC, plate and link balance at each accepted step.',small=True)
para('All 40 windows have a beam bar above first yield. The maximum strain ratio of 17.313 at M1 Loma Prieta XY is a warning for beam 403. Review hinge deformation, strain capacity and cyclic damage. The axial reference reaches 1.607 in columns and compression reaches 1.073 in braces. These need separate force and deformation checks.',small=True)
para('All 14 matched tests stay held. New starts remain paused. No section release or ETABS equivalence is claimed.',small=True)
cite([('NBC 105:2025 • nonlinear analysis and motions',nbc+'67')])
doc.save(dest/'Depth650_U55_Audit.docx')
