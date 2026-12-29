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
resp=rows("Response")
n=len(resp)
new=next(r for r in resp if r["motion"]=="Chi-Chi" and r["layout"]=="M3" and r["direction"]=="YX")
s=rows("FrameSummary"); pairs=rows("Pairs"); strip=rows("WallEnds"); entries=rows("SecondaryEnds")
nodes={r["node"]:r for r in rows("Nodes")}
m=rows("MotionAudit")
profiles=["F","G36","H36"]
def mx(k,g):return max(float(r[k])for r in entries if r["trial"]==g)
def rr(r,keys):return [r[k] for k in keys.split()]
def g(v):return f"{float(v):.6f}"
assert len(s)==21 and len(entries)==84 and len(pairs)==428 and n==39
sheet('Findings','Depth650   /   Review 36     •     M0–M6 sizing and test readiness','29 December 2026   •   P36 records, Preview50 actions and Trial F assemblies have separate model identities. No design release.',
'Study|Result|Evidence|Consequence',[22,23,49,52],[
['Preview50','91 stages','All seven layouts completed 13 stages each.','Use the elastic results as the source for fixed-force comparisons.'],
['P36 histories',f'{n} / 133 reviewed','Added M3 Chi-Chi YX to the frozen results. See Windows.','Eight earlier histories have limited plate channels. No missing values were set to zero.'],
['M5 Gorkha XY','1.051821 over','Storey 2, Y12_Z4-8_X6-12 at elevation 4 m.','The peak total is known. The concrete and plate forces are missing at that instant.'],
['Frame checks','Within screen','F, G36 and H36 use the same 343 combinations.','H36 lowered local link use. It has no independent building analysis.'],
['Joint paths','54 nodes open','The revised paths leave as little as 7 mm to column steel.','Wall ends 287, 295, 321 and 331 need another anchorage detail.'],
['Matched tests','Starts paused','P36 acceleration records agree at all 37,828 states checked.','Trial F still needs its own scaling, receipts, cages and recorder validation.'],
['Study limits','Research only','The plate schedule for Trial F is 55, 55, 50, 45, 40 mm and then 36 mm.','New starts paused. Existing runs may finish. Do not release the old P36 jobs under a new section label.']
],ht=46)
sheet('M5 peak','Gorkha XY   /   M5 • Storey 2, Y12_Z4-8_X6-12 at 4 m','The screen uses the 1.3 factor on the total. The residual column subtracts the plate at the same time. The link bound here is zero. Blank cells lack simultaneous measurements.',
'Step|Record s|Total kN|Plate kN|Residual kN|Whole D/C|RC ref. use|Plate interaction|Evidence|Factor|Ref. kN',[10,13,15,15,15,15,14,15,25,10,14],
[vals(r,'step record_s total_kN plate_kN rc_residual_kN whole_screen rc_reference plate_interaction')+[r['basis'],1.3,40240.8] for r in rows('M5Peak')],'C:z D:d E:d F:d G:u H:u I:u K:m L:m',35)
sheet('Frames','Trial F and two alternatives   /   Governing frame checks','Identical Preview50 actions, 49 combinations per layout. Ratio ≤ 1 for strength. SCWB is available column moment divided by beam moment and must exceed 1.2 at applicable joints. A blank denotes no active CHS.',
'Layout|Trial|Flexure + torsion|Apex|Links|Column strength|Column P–M–M|Min SCWB|CHS axial|Over|Release',[11,11,15,12,14,15,15,15,13,10,14],
[rr(r,'layout trial')+vals(r,'flexure mechanism links column pm SCWB brace over')+[r['release']] for r in s],'D:u E:u F:u G:u H:u I:u J:u')
sheet('Beam ends','Beams 269 and 341   /   Four end zones at elevation 51.8 m','Local peak ratios use unchanged Preview50 forces. V includes the mechanism check. F uses 900 × 1150 mm. G36 and H36 use 900 × 1250 mm. All bottom faces use four Ø40 bars.',
'Layout|Trial|Beam|End|Top Ø40|Depth mm|V kN|Flexure|Links|Stress|Outer legs|Pitch use|Critical flexure case',[10,9,9,10,9,11,13,13,13,13,12,11,36],
[rr(r,'layout trial beam zone')+vals(r,'top_n depth_mm V_kN flexure links stress outer spacing')+[r['critical']] for r in entries],'H:d I:u J:u K:u L:u M:u',28)
sheet('By method','Gravity, ESM and MRSM   /   Fixed-force actions','Read the case and check together. These are governing locations within each method and limit state. NLTHA observations are on Windows and M5 peak.',
'Layout|Trial|Method|Member|Check|D/C|Location|Case|Over|Checked',[10,10,15,12,24,13,27,36,9,11],
[rr(r,'layout trial method member check')+vals(r,'ratio')+rr(r,'location case')+vals(r,'above count')for r in rows('MethodPeaks')],'G:u',31)
sheet('Joints','Support inventory   /   54 distinct nodes','Each row represents one physical joint. The same 54 nodes were found in all seven layouts. Where a beam terminates at a wall, the wall geometry and the joint steel still require development checks.',
'Node|Storey|X m|Y m|Z m|Support|Column below|Column above|Beams|Walls below|Walls above|Plate mm below|Status',[11,10,8,8,9,15,13,13,25,16,16,12,12],
[vals(r,'node storey x_m y_m z_m')+rr(r,'receiver column_below column_above beams wall_below wall_above')+vals(r,'plate_below_mm')+[r['status']]for r in nodes.values()],ht=26)
sheet('Wall ends','Wall anchorage   /   Straight projections of 154 bars per face','Assume a centred 36 mm plate in a 600 mm wall, 40 mm cover and clear gap ≥ max(25 mm, diameter). The maximum ignores ties and the transverse plate. The 12db hook tail is only part of development.',
'Storey|Node|Beam|End|Run m|Ø mm|Bars per face|In plate|Outside cover|In strip|Max one layer|12db mm|Assessment',[10,10,10,10,9,9,11,10,12,10,12,11,27],
[vals(r,'storey node beam')+[r['zone']]+vals(r,'pier_run_m dia_mm bars_per_face in_plate outside_cover in_strip max_one_layer tail_12db_mm')+['Cannot fit one layer' if int(r['max_one_layer'])<int(r['bars_per_face'])else 'Routing unresolved']for r in strip],ht=27)
sheet('Clearances','Trial routing   /   Minimum surface gaps in mm','G36 and H36 are separate trials. Negative values mean projected overlap. Positive values do not establish development or construction tolerances. Wall projections with no column are blank. Each trial covers 130 beam ends and 84 crossing pairs.',
'Trial|Storey|Node|Beam|End|Against|ID and end|F centred|F flush|Trial centred|Trial flush|Release',[10,10,10,10,11,21,16,12,12,13,13,13],
[[r['profile'],int(nodes[r['node']]['storey'])]+vals(r,'node beam')+rr(r,'zone other object')+vals(r,'F_centre_mm F_flush_mm trial_centre_mm trial_flush_mm')+[r['release']]for r in pairs],'I:m J:m K:m L:m')
sheet('Motions','P36 source check   /   Matched-test order','Time in original record seconds. States include initialization and accepted cutbacks. Replay checks both acceleration components. Additional P36 factor 1.0 applies to the matched files only.',
'Layout|Event|Axes|Start s|End s|States|Extra steps|P36 replay|Trial F link|F scale|Job status',[12,17,10,12,12,11,12,18,14,17,14],
[rr(r,'layout event order')+vals(r,'start_s end_s accepted_states extra_steps')+rr(r,'p36_replay trial_f_link trial_f_scale job_state')for r in m],'E:d F:d')
sheet('Windows','P36 NLTHA   /   Reviewed short windows','Peak edge drifts are in percent, roof displacements in mm and forces in kN. Peaks can occur at different times. Screen is the largest value against a stated screen. Comparisons and missing checks are separate counts.',
'Layout|Event|Axes|Drift X %|Drift Y %|Roof X|Roof Y|Screen|Vx|Vy|FVD kN|Stroke mm|Above ref.|Missing|Steps',[10,16,9,11,11,11,11,13,12,12,12,12,11,11,11],
[rr(r,'layout motion direction')+vals(r,'edge_X edge_Y roof_X roof_Y screen Vx Vy force stroke above_ref missing steps')for r in sorted(resp,key=lambda r:(r['motion'],r['direction'],r['layout']))],'E:z F:z G:m H:m I:u J:i K:i L:i M:m')
latest=rows('Latest')
sheet('Latest YX','Chi-Chi YX   /   Local checks at 34.875–38.875 s','M3 is indexed in Windows. M4 is a separate local result at the review cutoff. Signed peaks were balanced at all 375 cuts in each model. The whole-pier screen and the RC stress comparison have different denominators.',
'Layout|Steps|X drift %|Y drift %|X roof mm|Y roof mm|Pier D/C|RC reference|FVD count|Peak kN|Stroke mm|Work kJ',[10,11,12,12,12,12,13,14,11,12,12,14],
[[r['layout']]+vals(r,'steps edge_X edge_Y roof_X roof_Y screen RC_stress_reference devices force stroke work_kJ')for r in latest],'D:z E:z F:m G:m H:u I:u K:m L:m M:m',29)
sheet('Assignments','Direct assignment audit   /   Trial F, 7 separate models','Geometry was read directly from the models and matched to the schedules. Cages are external data. No solver receipt establishes the use of those cages. New starts are paused, including the 86 waiting P36 jobs.',
'Layout|Beam segments|Beam zones|Columns|Plated objects|Coupling objects|Geometry|Runtime cages|Release',[13,15,15,15,15,15,16,20,15],
[[r['layout']]+vals(r,'beam_segments beam_zones columns plated_wall_objects coupling_objects')+rr(r,'geometry nonlinear_cages release')for r in rows('AssignmentAudit')],ht=28)
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf8')

pg('Trial F and the two deeper beam options')
para('New starts are paused. Seven current workers can finish. All seven Trial F assemblies exist, but none has an independent elastic result. The 91 completed stages belong to Preview50. All 14 matched tests remain on hold.','Decision.')
sub('What changed at beams 269 and 341')
para('At 51.8 m, both alternatives deepen two 900 mm wide beams from 1,150 to 1,250 mm. G36 keeps the existing longitudinal steel. H36 removes one top Ø40 bar at each END. All three use four Ø40 bottom bars.')
table('Profile|Top bars, start / end|Flexure D/C|Links D/C|Peak V, kN',[[k,'4 / 4' if k=='H36' else '4 / 5',g(mx('flexure',k)),g(mx('links',k)),f"{mx('V_kN',k):,.1f}"]for k in profiles],[.79,1.86,1.24,1.25,1.36],(2,3,4))
para('H36 has the lowest peak link use of the three at these four ends. H36 remains a candidate only. Its larger depth changes mass, stiffness and joint forces. Link spacing already reaches the screening limit. The changes in bar position below have no independent strength check.',small=True)
sub('Where the frame still has little reserve')
table('Layout|Beam D/C|Links D/C|Column D/C|CHS D/C|Min. SCWB',[[r['layout']]+[g(r[k]) if r[k] else '—' for k in ['flexure','links','column','brace','SCWB']]for r in s if r['trial']=='F'],[.74,1.12,1.12,1.24,1.12,1.16],(1,2,3,4,5))
para('F, G36 and H36 give the same governing ratios above. M2 beam 310 START governs flexure and torsion. M1 beam 402 MIDDLE governs links. The minimum column-to-beam moment ratio is 1.211494 at M2 node 1322 in X, above the applicable 1.2 threshold. Dashes mean no active CHS.',small=True)
para('Each layout uses 49 frozen Preview50 combinations, including gravity, ESM and MRSM. The 343 combinations use the axial-free beam assumption. No damper, coupling, wall or connection acceptance follows from this frame comparison.',small=True)
pg('Where the bars conflict')
para('The seven assemblies agree on 36 column joints, 12 L-shaped wall intersections and six T-shaped wall intersections. The 26 revised ends without a column below terminate at wall intersections. Their development remains unresolved.')
sub('Four storey 13 wall ends need a new detail')
bad=[r for r in strip if int(r['bars_per_face'])>int(r['max_one_layer'])]
table('Beam|End|Node|Bars per face|In strip|Layer bound',[[r['beam'],r['zone'],r['node'],'9 × Ø40',r['in_strip'],r['max_one_layer']]for r in bad],[.76,1,.78,1.6,.9,1.46],(2,4,5))
para('With a 600 mm wall, a centred 36 mm plate and 40 mm assumed cover, each side has 242 mm before ties. Three Ø40 bars with two 40 mm clear gaps take 200 mm. Four need 280 mm. A single layer can therefore hold at most six under these assumptions. The perpendicular plate and wall steel can reduce that limit.')
para('Across the 26 revised ends, 26 of 154 projected bars per face intersect the plate, 100 extend outside the cover strip and only 28 lie inside it. Check a confined boundary detail or staggered layers with recalculated effective depth. Do not cut the plate to clear the bars.',small=True)
sub('A clear projection can still be too tight')
para('Including 12 adjacent ends gives 130 ends. For F, 96 of 100 column projections and all 84 perpendicular pairs overlap. A second geometry study shifted transverse offsets and side-bar elevations. G36 and H36 each removed the overlaps for both centre and top alignment, but 24 column projections leave only 7 mm. Four beam crossings leave only 10 mm.')
para('Straight lines stop at the node. Bends, confinement, tolerances, actual anchorage and continuity above and through the joint remain open. Both trials stay outside all active models.',small=True)
para('NBC 105:2025 Annex A §4.4.2 requires horizontal development and a hook within a confined core at exterior joints. The 12db tails are 384 and 480 mm for Ø32 and Ø40 respectively. Table 4.3 stops at Fe500. Confirm a separate Fe550 development basis before detailing.',small=True)
cite([('NBC 105:2025 • Annex A §§4.4.2–4.4.4','https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=94')])
pg('M5 Gorkha XY still exceeds the screen')
para('At storey 2, the Y12_Z4-8_X6-12 pier at 4 m reached 32,558.541 kN at 47.4575 s. The project screen divides 1.3 times the entire peak shear by 40,240.8 kN. Its ratio is 1.051821. This is a whole-pier comparison against a plate reference.','P36 • ULS window.')
table('Record s|Total kN|Plate kN|RC residual kN|Screen|Plate use',[[f"{float(r['record_s']):.4f}"]+[f"{float(r[k]):,.2f}"if r[k]else '—' for k in ('total_kN','plate_kN','rc_residual_kN')]+[g(r['whole_screen']),g(r['plate_interaction']) if r['plate_interaction']else '—'] for r in rows('M5Peak')],[.9,1.08,1.07,1.38,1,1.07],(0,1,2,3,4,5))
para('Dashes indicate an unsampled instant. Plate use is the in-plane interaction comparison. The link contribution is bounded at zero at this cut. The adjacent observations both exceed the interaction reference. Neither gives the peak-time split.',small=True)
sub('How much can be recovered')
para('The accepted clock includes 3,129 states. Only 376 include all 12 signed channels. At 375 cuts, 46 peak shear times coincide with a sample and none has a separate native peak split. Step 2,282 is between samples. No interpolation was used.')
para('The existing bounds put the plate at 47.20–52.01% of the total. Satisfying the separate RC reference would require at least 65.42%. Even the lower residual bound of 15,625.27 kN exceeds 11,259.48 kN by 4,365.79 kN. This rules out clearing that comparison by choosing a different split inside the bounds.')
sub('Why a thicker plate needs a new analysis')
para(f"Holding the force and assumed 345 MPa steel grade constant gives {1.051820636795697*36/55:.6f} for a 55 mm plate. That arithmetic cannot predict redistribution, buckling, or connector demand. Check the certified strength by thickness. The earlier 335 MPa value was a sensitivity assumption for the plate.",small=True)
para('AISC 341-22 §H6 applies to a specific encased steel plate system. Confirm the boundary members qualify and check restraint by elastic plate buckling analysis, transfer into concrete and the expected-strength boundary demands. The measured shear split and the design resistance are different checks.',small=True)
cite([('AISC 341-22 • §H6','https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178'),('Cut record and bounds','https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/main/docs/validation/20261229_REVIEW36/GorkhaCut.json')])
pg('What must be ready before matched tests')
para(f"Of 40 completed windows, {n} have a full indexed review. M4 is an additional local check. The Chi-Chi YX windows below each have 1,666 accepted steps. M4 recorded 1,742 kN and 22.45 mm peak stroke across 20 dampers.")
table('Chi-Chi YX|Drift X / Y, %|Roof X / Y, mm|Pier D/C|RC ref.',[[r['layout'],f"{float(r['edge_X']):.4f} / {float(r['edge_Y']):.4f}",f"{float(r['roof_X']):.1f} / {float(r['roof_Y']):.1f}",g(r['screen']),g(r['RC_stress_reference'])]for r in latest],[1,1.68,1.54,1.14,1.14],(1,2,3,4))
para('At 750 cuts, signed plate, concrete and link shear balance the total at each peak. Both RC stress comparisons exceed one. The short windows and the change in layout prevent attribution to the dampers alone.',small=True)
sub('Motion and recorder checks')
para('The two horizontal components matched the P36 support records at 37,828 states, including 1,414 extra steps. The maximum numerical difference was 8.89 × 10⁻¹⁶ m/s² or less. Gorkha XY spans 41.785–49.285 s and Loma Prieta XY spans 4.355–9.855 s. The P36 factor 1.0 acts on already matched inputs. Original matching factors and the revised Trial F scale remain unverified.')
para('The isolated recorder prototype writes six signed actions for each of the total, plate, RC and link contributions at 375 cuts per accepted state. It has synthetic tests only. Confirm native closure, peak agreement, run identity, accepted clock and zero relaxed steps on an isolated model before relying on it.',small=True)
sub('Order of work')
table('Stage|Release condition',[
['1   Elastic M5 first','Only after explicit release, verify gravity, P–Δ, spectra and independent frame resistance with the actual assignments.'],
['2   Detailing','Resolve the 54 joints, wall boundaries, coupling forces, CHS connections and FVD qualification. Recheck the chosen cage geometry.'],
['3   Matched NLTHA','Bind the revised scales and accepted recorder to a distinct run identity. Start M5 Gorkha XY before the other 13 windows.']
],[1.75,4.75])
para('Each model matches 3,300 beam segments, 450 columns and 275 plated objects. Runtime cage use is unverified. The 32 supports exclude wall mesh points. DL + LL and seismic weight remain separate. No final sections were issued.',small=True)
doc.save(dest/'Depth650_Review_36.docx')
