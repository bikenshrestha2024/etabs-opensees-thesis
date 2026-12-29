"""Create the Review 44 document and workbook data from verified paired comparison files."""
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
pair=rows('AxialPairYX')
ctrl,trial=rows('AxialRunsYX')
flags=rows('BeamFlagsYX')
checks=rows('MemberYX')
cuts=rows('CutsYX')
hosts=rows('Devices')
ea=['1e-05','1.0']
D={r['metric']:r for r in pair}
assert len(flags)==155 and len(cuts)==750 and len(hosts)==80 and len(checks)==64
assert len(set(r['beam'] for r in flags))==76
assert [r['accepted_steps'] for r in (ctrl,trial)]==['3230','3255']
tab('Findings','M6   /   What changes when beams carry full axial stiffness?',
    'Review 44  ·  P36 only  ·  Loma Prieta YX  ·  4.355–11.855 s. Reduced EA uses 0.00001 of the axial stiffness. Full EA uses 1.0. These trials have no L5 result.',
    'Question|Finding|Evidence|Interpretation',[28,30,38,52],[
    ['Use full EA for the study?','Keep as sensitivity','Two beam checks above one','Lower drift coincides with higher force demands. The original EA input also needs validation.'],
    ['Which beams exceed?','76 of 750 beams','155 of 3,300 segments','See Beam flags for the shear and torsion screen. The shear envelope flags overlap.'],
    ['Concrete cover','Two loss flags','S4 beam 784 and S5 beam 810','Native core strains stayed below their limits. Cover and core are distinct.'],
    ['Columns','Close to first yield','Bar strain ratio 0.99428','Axial reference reaches 1.69542. Concurrent axial force and moments need review.'],
    ['P36 wall and plate','Interaction above one','Peak sampled N–M–V 1.27427','Pier shear ratio 0.73750. Four cuts exceed the plate reference in the full EA run.'],
    ['Concrete shear','25 flags at 225 resolved cuts','150 variable link cuts open','Use the recorded same-time residual only where link shear is known.'],
    ['Device work','63.32% decrease','2,444.71 to 896.81 kJ','Terminal work uses accepted increments. The recorder sign convention remains unverified.'],
    ['Can this close L5?','No','Separate 36 mm baseline','L5 uses 55 mm on 1–5, then 36 mm. Four storey 13 receiver flags remain open.']
    ],ht=51)
tab('YX response','M6   /   Changes from reduced to full beam EA',
    'Change is relative to reduced EA. A zero baseline has no percentage change. Local forces and envelopes may govern at different locations. See Member checks for ratios.',
    'Measure|Unit|Reduced EA|Full EA|Change|Baseline location|Full EA location|Basis',[31,15,16,16,17,27,27,43],
    [[r['metric'],r['unit'],*vals(r,'EA_0_00001 EA_1'),None,r['base_location'],r['trial_location'],r['basis']]for r in pair],
    'D:u E:u F:r',33)
tab('Member checks','M6   /   Seven member groups and the governing criteria',
    'Screen ratios above one exceed the project limit. Comparison flags identify a reference to investigate. Coverage means a required value is missing. Core screen rows use a bar proxy. YX response also lists native core strains.',
    'EA factor|Member|Check|Role|Status|Ratio|Floor|Object|Record s|Basis',[12,19,31,17,16,15,10,29,14,64],
    [[f(r['EA']),r['member'],r['check'],r['role'],r['status'],f(r['ratio']),r['storey'],r['object'],f(r['time_s']),r['basis']]for r in sorted(checks,key=lambda r:(r['status']!='OVER',r['role']!='Coverage',r['member'],r['key']))],
    'B:u G:u J:d',51)
tab('Beam flags','Full EA   /   Beam segments above a shear screen',
    'Shear bound uses separate component envelopes. Combined demand uses a simultaneous 0.02 s sample with the project torque cap. The uncapped reference uses the maximum over its own sample sequence. Rows can flag both checks.',
    'Floor|Beam|Tag|Limit kN|Shear bound|Sample shear|Combined kN|Combined ratio|Uncapped ratio|Peak time s|Vy kN|Vz kN|Torque kN m|Cap kN m',
    [10,10,13,15,15,15,16,15,16,14,14,14,15,14],
    [vals(r,'storey beam tag limit_kN bound_ratio sampled_shear_ratio combined_kN')+[None]+vals(r,'uncapped_ratio record_s Vy_kN Vz_kN torque_kNm cap_kNm')for r in sorted(flags,key=lambda r:-float(r['combined_ratio']))],
    'E:d F:z G:z H:d I:u J:z K:d L:d M:d N:d O:d',18)
tab('Wall cuts','M6   /   Matched forces at 375 wall cuts per run',
    'All-step pier and plate maxima can differ in time. The sampled columns use the same instant within a row. Blank RC values denote variable link shear. Stress and interaction are references. All walls have two 282 mm concrete skins.',
    'EA factor|Floor|Cut|Pier ratio|Plate shear ratio|Plate N–M–V|Sample s|Total kN|Plate kN|Link kN|RC kN|RC peak MPa|RC reference MPa|RC status',
    [12,9,28,12,14,15,12,14,14,13,14,14,14,34],
    [[f(r['beam_EA']),int(r['storey']),r['cut'],*vals(r,'pier_screen all_step_plate_shear_ratio sampled_NMV_reference sample_record_s sampled_total_kN plate_at_total_sample_kN link_kN RC_at_total_sample_kN RC_peak_stress_MPa RC_reference_MPa'),r['RC_sample_status'].replace('_',' ').title()] for r in cuts],
    'B:u E:z F:z G:z H:d I:m J:m K:m L:m M:z N:z',25)
tab('Damper pairs','M6   /   Work by device on storeys 13 and 25',
    'Same Cd 5,200 and exponent 0.4 on both levels. Signed work integrates force over terminal displacement. Peak forces and travel use absolute values and can occur at different times. Device sign is unverified.',
    'Tag|Floor|Axis|Host|Reduced kJ|Full kJ|Change|Reduced kN|Full kN|Reduced mm|Full mm',
    [13,11,9,12,16,16,15,16,16,16,16],[
    [int(a['tag']),int(a['storey']),a['axis'],a['host'],f(a['Fdu_kJ']),f(b['Fdu_kJ']),None,*[abs(f(x[key]))for key in ('signed_at_peak_force_kN','signed_at_peak_terminal_mm')for x in (a,b)]]
    for a,b in zip(*[sorted((r for r in hosts if float(r['beam_EA_factor'])==float(e)),key=lambda r:r['tag'])for e in ea],strict=True)
    if all(a[k]==b[k] for k in ('tag','host','axis','storey'))],
    'F:d G:d H:r I:m J:m K:d L:d',19)
assert len(tabs['Damper pairs']['rows'])==40
tab('Coverage','M6   /   Solver and recorder evidence',
    'Every step passed the 1e-7 convergence test after any necessary bisections. Time histories are 7.5 s diagnostics. A model-specific completion gate does not establish member acceptance.',
    'EA factor|Accepted steps|Bisections|Tolerance|Relaxed|Samples|Beam segments|Columns|Wall shells|Cuts|Braces|FVD|Coupling beams|First period s',[13,15,14,13,11,12,14,13,13,10,11,9,13,14],
    [[f(r['beam_EA']),int(r['steps']),int(r['bisections']),r['tolerance'],r['relaxed'],*vals(r,'history_rows beam_segments column_segments wall_shells cuts brace_segments FVD_legs coupling_beams period_1_s')] for r in rows('CoverageYX')],
    'B:u O:z',27)
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf8')

pg('M6 beam axial stiffness and seismic demand')
para('Keep full beam axial stiffness as a sensitivity case.')
para('The full EA model drifted less, yet its shear and torsion screen exceeded one in 155 segments across 76 beams. It also reached the cover-loss threshold at two segments. These findings apply to the 36 mm plate model only.')
sub('What changed in the YX trial')
def series(items):
    for label,key in items:
        v=D[key]
        yield [label,format(float(v['EA_0_00001']),',.4f'),format(float(v['EA_1']),',.4f'),format(float(v['change_pct']),'+.2f')+'%']
table('Response|Reduced EA|Full EA|Change',list(series([
    ('First period, s','First period'),('X edge drift, %','Edge drift X'),('Y edge drift, %','Edge drift Y'),
    ('X roof displacement, mm','Roof X'),('Y roof displacement, mm','Roof Y'),('X base shear, kN','Base shear X'),('Y base shear, kN','Base shear Y'),('Peak column axial force, kN','Column axial |N|'),('Device terminal work, kJ','FVD terminal work')])),[2.54,1.4,1.36,1.2],(1,2,3),10.5,48)
para('Peak magnitudes may occur at different times. The lower X drift coincided with a 30.09% rise in peak X base shear. The largest column axial force rose by 34.93%.',small=True)
sub('Controlled comparison')
para('M6 used the same Loma Prieta YX interval from 4.355 to 11.855 s. The matched accelerations, frame geometry, devices and reinforcement were unchanged. The beam axial stiffness factor rose from 0.00001 to 1.0 across 3,300 segments. Both models used 2.5% damping, with Rayleigh coefficients recalculated for their periods.')
para('The two runs completed 3,230 and 3,255 steps with 230 and 255 bisections respectively. Both retained the 1e-7 tolerance. These short windows do not establish full-record performance.',small=True)
pg('Where the higher demand appeared')
sub('Beams and columns')
table('Full EA check|Location|Demand, kN|Limit, kN|Ratio',[
    ['Shear bound','S5 · 810','1,716.69','1,480.89','1.15923'],
    ['Shear with torsion','S4 · 784','1,787.39','1,480.89','1.20697']],[1.8,1.15,1.28,1.18,1.09],(2,3,4))
para('Shear alone exceeded the envelope limit at 117 segments of 64 beams. All were within the group flagged by the combined check. The combined peak on beam 784 occurred at 6.075 s. This check uses simultaneous shear and capped torsion at 0.02 s intervals.')
para('The same two beams also reached cover loss at different segments. Their first flagged samples were at 6.055 s. The peak native beam core strain ratio reached 0.67847. No beam or column reached its confined core limit.')
para('The column bar yield ratio reached 0.99428. The 1.69542 axial reference requires review with concurrent moments. The column shear ratio was 0.67933.')
sub('Other member groups')
table('Governing measure|Reduced EA|Full EA|Interpretation',[
    ['Brace compression','1.05106','0.95126','Reference'],
    ['Coupling rotation','0.21443','0.19891','Screen'],
    ['Whole pier shear','0.74819','0.73750','Screen'],
    ['Plate shear','0.29371','0.28683','Screen'],
    ['Sampled plate N–M–V','1.66724','1.27427','Above reference'],
    ['Device force','0.74115','0.57790','Assumed rating']],[2.3,1.21,1.14,1.85],(1,2))
para('The project screens cover 72 retained braces and 100 coupling beams per model. In the full EA trial, 65 coupling beams exceeded the first-yield shear reference. The rotation screen stayed below one.',small=True)
pg('Composite wall and damper response')
sub('A shear screen cannot resolve the force split')
para('The central 36 mm plate leaves 564 mm of concrete in the 600 mm wall. For each saved sample the concrete residual equals the total shear less the plate and link shears at that instant. A variable link with no simultaneous record leaves this residual unknown.')
table('Evidence per run|Reduced EA|Full EA',[
    ['Cuts with a resolved sampled residual','225','225'],
    ['Of those, at or above RC stress reference','19','25'],
    ['Cuts with unresolved link contribution','150','150'],
    ['Cuts above the plate interaction reference','13','4']],[3.7,1.4,1.4],(1,2))
para('On the storey 2 Y12 pier at elevation 4 m, the maximum sampled concrete stress rose from 4.844 to 5.272 MPa. Both exceed the study reference of 4.159 MPa. Neither sample gives the concrete share at the exact all-step pier peak. The revised trials record signed actions at every accepted step.')
sub('Forty devices at two levels')
para('Each floor has 20 devices at Cd 5,200 kN/(m/s)⁰·⁴ and α 0.4. Terminal work fell from 1,377.37 to 631.26 kJ on level 13 and from 1,067.34 to 265.55 kJ on level 25. Peak force fell from 1,740.81 to 1,357.37 kN and terminal travel from 18.30 to 11.30 mm.')
para('The independent work integral agrees with the energy ledger. Device sign remains unverified. The 40 omitted frame tags correspond exactly to replaced hosts. The retained frames have 7,644 terminal end records.',small=True)
sub('Implication for L5')
para('The earlier XY sensitivity reached five beam core limits and reduced terminal work by 66.01%. Neither direction justifies changing L5. Its four storey 13 elastic receiver flags remain open. No production or final section approval follows from this review.')
cite([('OpenSeesPy element recorder','https://openseespydoc.readthedocs.io/en/latest/src/elementRecorder.html'),('Rayleigh damping','https://openseespydoc.readthedocs.io/en/latest/src/rayleigh.html'),('M6 paired evidence','https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261230_REVIEW44')])
Path('Release').mkdir(exist_ok=True)
doc.save('Release/Depth650_Review_44.docx')
