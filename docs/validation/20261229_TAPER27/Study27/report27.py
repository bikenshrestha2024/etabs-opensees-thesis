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
assert len(resp)==30 and len(frames)==7
src=(root.parent/'LP12_work/doc20.py').read_text(encoding='utf8').split("pg('Which checks exceed their limits?')")[0]
exec(src.replace('28 DEC 2026','29 DEC 2026').replace('17 P36 windows','30 P36 windows').replace('Which checks exceed their limits?','Which sizes should change?'))
doc.core_properties.title='Depth650 • M0–M6 section decisions and limits of the 30-window study'
refs=read('References')
def cites(*ids):cite([(refs[i]['source'] if i!=0 else 'NBC 105:2025',refs[i]['url'])for i in ids])
pg('Which sizes should change?')
para('Keep the P36 models as the baseline. The latest evidence supports separate trials at storeys 3 and 5. No section schedule is ready for adoption across the seven layouts.','Decision.')
para('The 30 short nonlinear windows cover Loma Prieta and Gorkha in both orientations for M0–M6, plus Chi-Chi XY for M0 and M1. Taper17 has 91 completed elastic stages. Its revised reinforcement and wall plates still need matched nonlinear analysis.')
table('Component|P36 as analyzed|Change under review, dimensions in mm',[
['Beam','650 × 1050 typical','Keep geometry. Cage17 changes 22 reinforcement zones across 16 spans at storeys 13 and 25. Additional local options appear on page 4.'],
['Column','1300 × 1300','Cage17 changes 170 of 450 column segments. Check simultaneous axial force and biaxial bending.'],
['Shear wall','600 gross','Retain for comparison. Resolve the M5 shear exceedance and check boundary confinement before revising the web steel.'],
['Steel plate','36 throughout','Taper17 uses 55/55/45/45 then 36. Test 55/55/50/45/40 then 36 against a 45 mm third storey.'],
['Coupling beam','600 × 1500','Hold the diagonal groups pending development, tolerance and cyclic checks.'],
['Fluid viscous damper','Cd 5200, α 0.4','Retain for controlled comparisons. Check support flexibility, piston data and device qualification.'],
['Brace','CHS 406.4 × 20','Retain for now. Reconcile the stiffness, end restraint and buckling references before selecting the tube.']
],[1.22,1.49,3.79],(),10.5,68)
sub('How to use the evidence')
para('In Excel, begin with Size register and Next checks. Section changes lists all 228 revised locations per layout. SectionDetail.csv includes the unchanged locations. The master dimensions, trial cages and later fixed-force options are separate records.',small=True)
para('The P36 checks have two linked screen flags in one M5 window. The 313 above-reference comparisons include first yield and RC-only diagnostics. Neither solver completion nor a low drift establishes member acceptance.',small=True)
cites(0,6)

pg('Which analyses govern?')
para('For the original P36 schedule, peak gravity, ESM ULS and MRSM ULS ratios are 0.465742, 0.999757 and 0.960112. The P36 nonlinear results are separate. The next table uses only the alternative Taper17 models with Cage17 reinforcement.')
sub('Taper17 • peak ratios by layout')
table('Case|Gravity|ESM ULS|ESM SLS|MRSM ULS|MRSM SLS|Frame 25%|ΣMc/ΣMb',[[r['layout']]+[format(float(r[k]),'.5f') for k in ('gravity','ESM_ULS_ref','ESM_SLS_ref','MRSM_ULS_screen','MRSM_SLS_ref','frame25','scwb')]for r in read('Progress/LayoutReview')],[.48,.77,.83,.83,.94,.94,.84,.87],range(1,8),9.5,54)
para('Gravity and ULS response spectrum strength screens stay below unity. ULS equivalent static forces are a benchmark for this building. SLS force ratios are sensitivities. M0, M2 and M5 exceed the ULS static reference. M4 and M6 exceed the SLS static reference. A larger joint strength ratio is favorable. The NBC target exceeds 1.2.',small=True)
sub('Loading, periods and stability')
para('Each model has 32 physical supports. Other wall-base mesh points do not add supports. The full dead plus live gravity check and the seismic weight under NBC §5.2 serve different purposes. P–Δ remains active. Source workbook and ETABS equivalence still require independent confirmation.')
para('The roof is at 99.6 m. Storeys 13 and 25 are 3.8 m tall and all others are 4 m. The wall-based empirical period stays at 1.648 s in X and 1.594 s in Y. ULS Rayleigh estimates range from 1.800 to 1.905 s in X and 2.200 to 2.343 s in Y. The 1.25 multiplier limits Y to 1.993 s. The X estimate controls directly.')
para('In the signed ULS static comparison, walls attract about 67% in X and 75% in Y. The separate frame check applies a 25% target independently. Verify its complete load path. The elastic split alone cannot establish dual-system capacity.',small=True)
cites(0,6)

pg('Why the plate trial changes at storey 5')
para('At 47.4575 s in M5 Gorkha XY, pier Y12_Z4-8_X6-12 at storey 2 carried 32,558.54 kN. The project screen compares 1.3 times that shear with 40,240.8 kN of plate shear resistance. The ratio is 1.051821. The exact force split at that all-step peak is unavailable.','Whole pier.')
para('At unchanged actions, using 55 mm at this pier gives 0.6885. A second diagnostic uses simultaneous axial force, bending and shear from sampled plate records. The table gives its highest value over 9,000 cut and window combinations at assumed yield strength 345 MPa.','Plate only.')
table('Gauges by storey, then 36 mm|Peak|Above 1|Controlling window and location',[
['36 throughout','1.902370','327','M6 Loma Prieta XY • base, 8.435 s'],
['55 / 55 / 45 / 45','1.059985','6','M5 Gorkha XY • storey 5, 47.085 s'],
['55 / 55 / 45 / 45 / 40','0.965318','0','M5 Gorkha XY • storey 3, 47.125 s'],
['55 / 55 / 45 / 45 / 45','0.965318','0','Same storey 3 sample']
],[1.85,.84,.71,3.10],(1,2),10.5,65)
para('With P40 at storey 5, the controlling cut moves to the 45 mm plate at elevation 8 m. Its ratio reaches unity at 337.53 MPa. At a hypothetical uniform 335 MPa, three cuts exceed unity in M1, M3 and M5 Gorkha XY. Peak use reaches 1.012270.')
para('Raising storey 3 to 50 mm gives 0.987974 at 335 MPa and 0.943629 at 345 MPa. M6 Loma Prieta XY at the base now governs. Raising storey 4 as well gives no further reduction. Verify grade by thickness and rebuild to capture redistribution.','Grade sensitivity.')
sub('What the recorder can support')
para('Of 30 windows, 22 include all six plate resultants. Two contain the three in-plane channels used here. Six Loma Prieta XY cases have shear only, so they cannot support this interaction check. Repeat those six and the two partial cases with complete recording. The original M6 XY peak of 1.902370 is from a six-channel record.',small=True)
para('AISC 341-22 H6 provides a comparison for encased composite plate walls. Establish system eligibility, boundary framing, opening details, stability and shear transfer before relying on composite action.',small=True)
cites(0,5)

pg('Beam and column detailing')
sub('Beams at wall nodes')
para('Of 750 beam spans, 672 use 650 × 1050 mm. The other 78 have widths up to 1100 mm at storeys 12, 13 and 25. In the checked models every width is smaller than its depth. These dimensions do not establish compliance with clear-span or anchorage requirements.')
table('Case and location|Separate trial at unchanged forces|Flexure|Links',[
['M0 • storey 20','5Ø32 per face, 300 middle spacing','0.9436','0.9952'],
['M0 • same ends','5Ø32 per face, 250 middle spacing','0.9436','0.8294'],
['M0 • same ends','4Ø40 per face, 300 middle spacing','0.7892','1.1269'],
['M4 • storey 6','7Ø32, end 75 and middle 175','0.8997','0.9089'],
['M6 • storey 6','7Ø32, end 75 and middle 175','0.8997','0.9091']
],[1.62,3.21,.84,.83],(2,3),10.5,65)
para('M0 and M2 need attention at 298 END and 306 START. The project review adds 5% to moment while the original selector adds 0.5%. The choice affects these flags. Bar diameter alone cannot resolve the coupled shear and torsion check. Verify the receiving wall at each end. Local changes leave some other link ratios near 1.',small=True)
sub('Columns and connections')
para('The original 420 type A and 30 type B cages use 20Ø36 and 28Ø36. Cage17 has 276 A, 112 B, 48 C with 48Ø36 and 14 D with 44Ø40 plus 12Ø36. The D cage has about 3.99% gross longitudinal reinforcement. Verify actual cover, tie access, splices, clear spacing and confinement at joints.')
para('For NBC Annex A §§4.1–4.4, check clear span, signed factored compression, column reinforcement, joint hierarchy and anchorage. Record the development basis for Fe550 because the tabulated grades in Table 4.3 end at Fe500. A column joint check cannot verify anchorage at a wall.')
para('M1 Loma Prieta XY beam 403 at storey 13 reaches 4.7623% bar strain. The first-yield ratio of 17.31 identifies inelastic action. It cannot substitute for cyclic deformation, buckling, fracture or residual gravity capacity checks.',small=True)
cites(0,6)

pg('Shear wall and coupling beam details')
sub('What can the horizontal bars resolve?')
para('At the flagged M5 pier, the RC stress comparison is 11.305 MPa against 0.62√45 = 4.159 MPa. The native calculation leaves required area blank. The reported 2.691470 extrapolates beyond that limit and repeats the same event. Keep it as a warning. It cannot determine bar quantity or constitute a second independent failure.')
para('Of 6,750 solid-wall comparisons, 3,922 lie within the specified screen, 2,824 exceed the stress ceiling and only four have a calculable steel deficit. The table tests those four cases using two curtains and unchanged shear on a solid 600 mm section.')
table('Window|Storey and pier|Bars and pitch, mm|Original|Trial',[[r['layout']+' '+r['motion']+' '+r['direction'],r['storey']+' · '+r['pier'],'Ø'+str(int(float(r['diameter_mm'])))+' @ '+str(int(float(r['spacing_mm'])))+' to '+r['trial_spacing_mm'],format(float(r['ratio']),'.4f'),format(float(r['trial_ratio']),'.4f')] for r in read('WallStudy/WallBars')],[1.55,1.82,1.53,.82,.78],(3,4),10,55)
para('Assigning the same shear entirely to the 564 mm net concrete would raise the four stresses to 4.366–4.415 MPa. This deliberately ignores the plate contribution. The difference shows why simultaneous concrete and steel forces, connector capacity and boundary restraint matter. Other motions put these piers beyond the stress limit as well.')
para('For the RC-only check, NBC Annex A §5.2.4 calls for redesign above the ceiling. Establish an applicable composite design basis. Verify the added end hoop assumptions on 132 of 225 piers against actual details.',small=True)
sub('Coupling beams across 2 m openings')
para('For each diagonal group the current schedule has 10Ø36 at storeys 1–10, 8Ø36 at 11–17, 6Ø36 at 18–24 and 10Ø32 at 25. At four M5 storey 4 beams the independent-peak ESM bound is 1.002185 and the signed combination reaches 0.986192.')
para('The 14Ø32 alternative leaves only 0.75 mm spare per side under the trial assumptions. Keep it separate. Check the diagonal angle, confinement, projected cover, development into the pier, cyclic rotation and interference with the embedded plate under Annex A §5.5.',small=True)
cites(0,5)

pg('How much do the dampers contribute?')
para('The inverted V legs run 3 m horizontally and 3.8 m vertically to the beam midpoint. Each workpoint length is 4.8415 m. M2 and M4 use 20 dampers each. M6 uses 40. Each proposed device has Cd = 5200 kN/(m/s)^0.4 and exponent 0.4.')
sub('Gorkha • change from braced to damped layout')
table('Pair|Dir|Drift X|Drift Y|Roof X|Roof Y|Vx|Vy|Work',[[r['control']+'–'+r['device'],r['direction']]+[format(float(r[k]),'+.2f')for k in ('edge_X','edge_Y','roof_X','roof_Y','Vx','Vy')]+[format(float(r['input_pct']),'.2f')]for r in read('Progress/LayoutChanges')],[.80,.39,.76,.76,.74,.74,.76,.76,.79],range(2,9),10,55)
para('All entries after direction are percentages. Negative changes mean lower peak magnitude. Work gives total terminal work divided by final input energy in the damped case. Each direction uses the same record interval within the pair. Replacing braces also changes stiffness, so the results combine both effects.',small=True)
para('In YX the M6 legs dissipate about 1,462 kJ. Relative to M5, Y base shear falls 6.97% and X roof displacement rises 10.07%. The same storey 2 pier falls from 0.656 to 0.598. A different pier governs the M6 window at 0.676. Damper action is measurable, but the response is mixed.')
sub('Brace and support checks')
para('For M1 Chi-Chi XY, braces 931 and 929 reach 8,560 kN tension and 8,180 kN compression. The model references give ratios of 1.022 and 1.066. Of 21 braced windows, 14 exceed the tension reference and 19 exceed the compression reference. No extension or shortening screen exceeds its limit.')
para('Retain CHS 406.4 × 20 for comparison. Reconcile 200 and 210 GPa, the two buckling formulations and 3.376–3.504 m face lengths versus the 4.8415 m workpoint check. Verify the gussets, collector forces, vertical imbalance and beam continuity. For FVDs, confirm retained host mass, terminal versus piston movement, connection stiffness, temperature and qualification.',small=True)
cites(0,8)

pg('What evidence would support final sizes?')
sub('Check the nonlinear model before optimizing')
para('The M6 Loma Prieta XY sensitivity changed only the beam axial stiffness factor from 0.00001 to 1.0. Both base shears rose by about 14%. Five beam segments crossed modeled core strain limits. Beam 727 at storey 8 reached 4.206477 times the limit. The two schedules retain its existing end bars.')
para('Device work fell about 66% with full axial restraint. The work share fell from 6.31% to 2.18%. Review physical slab restraint, cracking, axial growth and collector transfer. Neither extreme is established by this test. Keep the independent YX trial outside the 133 production windows.')
sub('Checks required for the thesis')
table('Step|Evidence to retain',[
['1   Verify inputs','Confirm 32 support identities, source ETABS and workbook revisions, site characterization, member grades, loads, floor masses and diaphragm constraints.'],
['2   Rebuild separately','Track a distinct model and cage identity for M0–M6. Recompute gravity, mass, P–Δ, periods, ESM, MRSM, frame-only resistance and signed local actions.'],
['3   Compare events','Use paired motions with matched orientation and scaling. Review whole records, residual drifts, local strains, equipment work and force transfer. Complete the eight incomplete recorder cases.'],
['4   Resolve detailing','Check force-controlled actions and deformation limits separately. Verify anchorage, plate connections, corner-column interaction, coupling diagonals, braces and devices. Obtain structural engineering review.']
],[1.65,4.85],(),10.5,64)
para('The 30 initial modal audits reach 90% mass in X by mode 8. Y reaches the threshold by mode 9 or 65 depending on layout. Initial T1 ranges from 2.147 to 2.361 s. Every run retains the 10⁻⁷ convergence tolerance. Mode coverage and convergence do not resolve damping or record selection.',small=True)
para('The records are marked preprocessed with pair factor 1.0. Original matching factors remain unverified. The 2.5% damping calibration awaits review. Hold full Northridge and final section selection. See Excel Input audit, Literature and the linked source tables.',small=True)
cites(0,6,7)
doc.save('v20/Depth650_Review_27.docx')
