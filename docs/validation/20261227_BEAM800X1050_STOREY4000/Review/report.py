"""Rebuild the Word report and Excel inputs from the adjacent study CSVs."""
from wordlib import d,para,title,h,link,table,nbc,root
import json,csv,re
def read(key):
    with (root.parent/(key+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def fmt(x,p=2):return f"{float(x):,.{p}f}"
def cite(text,url):
    link(para(''),text,url)
def source(md,match):
    return next(x for x in re.findall(r'\]\((https://[^)]+)\)',(root.parent/md).read_text(encoding='utf8'))if match in x)
refs='Review/ProductManuals.md'
receivers=read('Ends/WeightAudit')
ledger=read('Review/ReceiverLedger')
data=read('Build/Members')
sea=read('Build/Comparison')
parts=read('Plate/StudProductOptions')
assert len(read('Build/Jobs'))==52 and all(r['status']=='DONE' for r in read('Build/Jobs'))
assert [r['layout'] for r in receivers]==['M0','M1','M3','M5']
for r in receivers:
    assert abs(sum(float(x['total_kN'])for x in ledger if x['layout']==r['layout'])-float(r['gross_receiver_kN']))<1e-6
title('Beam 800 × 1,050 mm  |  4.00 m storeys',False)
para('Supplier evidence and whole-building checks for M0, M1, M3 and M5. These four layouts have no fluid dampers. M0 has no outrigger braces. The analysis keeps the receiver allowance unchanged pending a checked fabrication takeoff.')
h('Weight carried by the solved model')
table([['Layout','Legs','D + L (kN)','Seismic W (kN)','Receiver (kN)','Unallocated (kN)']]+[[x['layout'],r['CHS_legs'],fmt(x['gravity_kN']),fmt(x['W_kN']),fmt(r['gross_receiver_kN']),fmt(r['unmeasured_hardware_remaining_kN'])]for x,r in zip(data,receivers)],[.62,.5,1.26,1.44,1.3,1.38],(1,2,3,4,5))
para('Receiver weight is already included in each total. In M5 the receiver weight equals 7.36% of active seismic weight. The 7,370.72 kN fitting allowance without drawings is 2.05% of that seismic weight. Neither is an independently certified product weight.')
h('What changed with height')
para('Twenty-five 4 m storeys put the roof at 100 m. Clear height is 2.95 m under a regular beam and 2.50 m beneath a coupling beam. The proposed head would reduce clearance locally to 2.31 m. In an M0 check at constant 1,050 mm beam depth, raising the storeys from 3.80 to 4.00 m reduced calculated lateral stiffness by 11.05% in X and 11.81% in Y.')
h('Decision')
para('Hold the earthquake runs and final confined cages. The upper beam reaction, wall anchorage, connector and receiver checks depend on how steel and concrete share forces. The global brace still acts at the beam work point. The proposed steel assembly contributes weight but its load path has not been solved in that model.')
title('01   Receiver takeoff and load transfer')
para('M5 uses 112 legs, 56 heads, 36 shared sleeves and 20 wall posts. The keys are part of the heel budget. All weights remain preliminary.')
table([['M5 component','Count','Unit kN','Total kN']]+[[r['component'],r['count'],fmt(r['unit_kN'],3),fmt(r['total_kN'])]for r in ledger if r['layout']=='M5']+[['Total in model','','','26,418.80']],[3.1,.8,1.15,1.45],(1,2,3))
para('Verify box lengths, thicknesses, overlaps, cutouts and pin bores first. Only 445–479 mm of tube remains exposed in the proposed assembly. Its restraint and geometry must be resolved before changing the 5 m analytical member.')
h('No interchangeable assembly identified')
para('The listed CAST CONNEX high-strength connectors stop at 356 mm outside diameter. The project uses 406.4 × 20 mm. A custom 406 mm splice has a different function. An SKF GE 260 outer ring is 110 mm wide against the preliminary 84 mm eye. A jam sensitivity gives 1.749 at the column guide and 2.948 at the wall seam. Check travel, friction and jam separately.')
cite('ICC-ES ESR-3031, §3, p. 1  ·  brace sizes',source('Ends/ReceiverManuals.md','ESR-3031'))
cite('SKF catalogue 6116/1 EN, p. 110  ·  bearing dimensions',source('Ends/ReceiverManuals.md','page=110'))
title('02   P36 web and connector options')
para('The vertical web displaces 36 mm of the 600 mm wall. Concrete is 282 mm on each side. The 225 rectangular regions give 3,400 m², 9,425.84 kN of steel and a 6,366.74 kN net increment. Their boundaries and seams require separate design. There are 600 m² beside headers without dedicated stud rows.')
para('Of these regions, 125 require more than the published 3,350 mm mill width in either orientation. Confirm availability of 4 m finished width for the specified 36 mm grade or engineer the seams and boundary connections.')
cite('SSAB  ·  Grade 50 mill plate dimensions',source(refs,'ssab.com'))
h('Ø19 studs in both faces')
table([['Option','Installed mm','Shank mm','Net kN','Bearing index']]+[[r['option'].split('_')[0] if i else 'Model',r['installed_mm'],r['shank_below_head_mm'],fmt(r['net_kN_proxy']),fmt(r['peak_bearing_half_shank'],4)]for i,r in enumerate(parts)if i!=1],[1.65,1.3,1.1,1.05,1.4],(1,2,3,4))
para('At half the straight shank in contact, the 175 mm product reduces the calculated index. It does not resolve spacing. Some studs sit at 76 or 80 mm centres against a 100 mm minimum in ETA-03/0039 Table 4. There are also interruptions over 608 mm on 82 X panels. The ETA covers static and quasi-static loading.')
para('A separate full expected steel sensitivity gives 0.571 collective shear and 3.683 local concentration. AISC 341-22 §H6.6d uses the smaller expected shear strength of the plate or reinforced panel for collective transfer. The local tension, buckling restraint, cyclic slip and concrete failure checks remain open.')
cite('KÖCO SD1, p. 2  ·  length and unit mass',source(refs,'datasheet'))
cite('DIBt ETA-03/0039  ·  installation limits, p. 10',source(refs,'eta-03'))
cite('AISC 341-22  ·  §§H6.1–6, composite wall requirements',source(refs,'page=178'))
title('03   Structural checks and release conditions')
para('M45 concrete, Fe550 bars, 1,300 mm square columns, 600 × 1,500 mm coupling beams and a 140 mm ShellDKGQ slab are shared across the four layouts. The 52 completed stages include gravity, the load path, stability, modal and response spectrum checks. The static ULS results are comparisons at 100 m.')
table([['ULS','T used (s)','ESM (kN)','Scaled MRSM (kN)','Peak MRSM drift %']]+[[r['layout']+' '+r['axis'],fmt(r['used_s'],4),fmt(r['ESM_kN'],1),fmt(r['MRSM_peak_kN'],1),fmt(r['MRSM_peak_drift_pct'],4)]for r in sea if r['state']=='ULS'],[.78,1,1.27,1.7,1.75],(1,2,3,4))
para('Rayleigh controls the X period. The empirical cap controls Y. The scaled spectral base shear matches the static floor by construction. A separate modal equilibrium audit limits the peak combined support discrepancy to 0.000002%.')
h('Reinforcement and connection checks')
para('Reordering bars at floors 13 and 25 and upgrading links at 20 locations clears eight nominal upper-reaction flags. Peak shear stress drops to 3.983 MPa against 4.0 MPa. The separate uncapped Annex B sensitivity still flags 16 beam zones and 10 columns. The independent IS wall sensitivity flags 40 of 900 panels. The revised coupling-beam bars clear the nominal strength calculation, but a 0.1° reduction in slope puts four M5 members over capacity.')
para('Obtain the assembled end and web details, model their stiffness and slip, and repeat the load cases. The damped layouts need approved device geometry and cyclic force, stroke and velocity data before response histories can be interpreted.')
cite('NBC 105:2025  ·  Annex B §6.2, adjacency check',nbc+'117')
d.save(root/'ConnectionReview.docx')
def num(x):
    try:return int(x)
    except ValueError:
        try:return float(x)
        except ValueError:return x
tabs=[]
def add(name,note,header,rows,widths):
    assert len(header.split('|'))==len(widths) and all(len(r)==len(widths)for r in rows)
    tabs.append(dict(key=name,note=note,h=header.split('|'),data=rows,widths=widths))
def pick(items,cols):return [[num(r[c])for c in cols.split()]for r in items]
add('Overview','All four layouts are undamped. Receiver weight is included in W. No design release.','Layout|Legs|Active W kN|Receiver kN|Keys kN|Unallocated kN|Receiver / W|Unallocated / W',[[r['layout'],int(r['CHS_legs']),float(x['W_kN']),float(r['gross_receiver_kN']),float(r['keys_within_heel_allowance_kN']),float(r['unmeasured_hardware_remaining_kN']),None,None]for x,r in zip(data,receivers)],[85,70,128,130,116,146,125,150])
add('Takeoff','Keys are included once. Residual heel and apex fittings remain allowances. Check kN = count × unit weight.','Layout|Assembly|Count|Unit kN|Assigned kN|Check kN|Difference kN|Basis',[[r['layout'],r['component'],int(r['count']),float(r['unit_kN']),float(r['total_kN']),None,None,r['basis']]for r in ledger],[80,180,72,102,124,124,130,345])
add('P36','Counts represent full-storey regions. Confirm width, grade, welds and opening transitions.','Length mm|Height mm|Quantity|Area m²|Upper band m²|Unit kg|Gross kN|Displaced kN|Net kN',pick(read('Review/PlateCuts'),'length_mm height_mm count area_m2 upper_band_m2 unit_kg gross_kN displaced_kN increment_kN'),[108,110,88,86,130,100,112,124,112])
add('Studs','Bearing uses half the straight shank. The 100 mm ETA minimum pitch and cyclic qualification remain unresolved.','Option|Overall mm|Shank mm|Net kN|Change kN|Index|Status',pick(parts,'option installed_mm shank_below_head_mm net_kN_proxy delta_kN_proxy peak_bearing_half_shank status'),[260,107,99,104,115,105,100])
add('Devices','Future damped layouts only. Rev 2-2025 Taylor clevis data. Confirm the selected option and inconsistent ratings.','Model|Metric kN|US kip|US in kN|Gap kN|Length mm|± stroke mm|Mass kg|Bore mm',pick(read('Review/Taylor'),'model listed_kN listed_kip converted_kN metric_minus_US_kN standard_mm stroke_each_mm clevis_kg clevis_bore_mm'),[85,96,92,105,105,110,120,100,100])
add('Seismic','ESM is a ULS comparison. Both directions use the adopted period for static forces. Spectrum values are scaled.','Layout|State|Axis|Used s|ESM kN|MRSM kN|Drift %|Mass %|P-Delta',pick(sea,'layout state axis used_s ESM_kN MRSM_peak_kN MRSM_peak_drift_pct mass_pct Pdelta'),[86,79,71,97,125,124,97,106,105])
add('Members','No approval. IS sensitivity is separate. Blank CHS in M0 means no braces. R96 is the revised diagonal schedule.','Layout|Full CHS|Slab|Wall|IS flags|CB initial|CB R96|Angle flags|Stud index',pick(data,'layout CHS_full panel wall IS_flags CB_original CB_R96 angle_flags bearing75'),[89,113,97,98,98,95,104,109,118])
add('Frame','Separate common and reordered cages. Upper flags can overlap local flags. The uncapped case is a separate sensitivity.','Schedule|Branch|Zones|Beam flags|Column flags|Upper flags|Peak MPa|Upper MPa|Status',pick(read('Frame/Common/Audit')+read('Frame/Corner25/Audit'),'study branch beam_zones beam_flags column_flags upper_flags peak_MPa peak_upper_MPa status'),[109,113,82,105,124,115,110,108,88])
r=read('Review/SupplierReturn')
add('Supplier','M5 parts for vendor confirmation. Use installed mass and quantify overlap with existing components before revising model weights.','|'.join(r[0]),[list(x.values())for x in r],[188,179,238,450,146,217,175,186,178,190,100])
(root/'tables.json').write_text(json.dumps(tabs,ensure_ascii=False),encoding='utf8')
