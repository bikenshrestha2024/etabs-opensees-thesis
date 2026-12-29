"""Numbered Kocaeli study. Run from Study43/Office with the release tables as the first argument."""
import csv,sys,json
from pathlib import Path
from word_base import *
root=Path(sys.argv[1])
def rows(n):
    with (root/(n+'.csv')).open(encoding='utf-8-sig',newline='') as fp:
        return list(csv.DictReader(fp,strict=True))
def tab(n,title,note,headers,widths,values,fmt='',ht=26):
    heads=headers.split('|')
    assert len(heads)==len(widths) and values and all(len(v)==len(heads)for v in values)
    tabs[n]=dict(title=title,note=note,heads=heads,width=widths,rows=values,formats=fmt,ht=ht)
def f(x):
    return float(x) if x!='' else None
def a(r,k):
    return f(r[k])
def pair(k):
    return a(m4,k)/a(m2,k)-1
tabs={}
ready=rows('Prerequisites')
comp=rows('KocaeliComparison')
assert [r['layout'] for r in comp]==['M0','M1','M2','M3','M4']
m0,m1,m2,m3,m4=comp
r=rows('NewChecks')
forces=rows('Forces')
pairs=rows('DevicePairs')
cmd=rows('RecorderCoverage')
assert len(ready)==7 and len(pairs)==20 and len(forces)==10 and len(cmd)==2
screens=sum(int(j['screens']) for j in (m3,m4))
refs=sum(int(j['reviews']) for j in (m3,m4))
gaps=sum(int(j['missing']) for j in (m3,m4))
assert screens==sum(int(j['within'])for j in (m3,m4))
fraction=lambda j: next(float(s['fraction']) for s in forces if s['layout']==j['layout']and s['selection']=='Max pier ratio')
raw='All ratios are research screens or reference comparisons. An interval covers 2.125 to 9.625 s of Kocaeli XY at ULS.'
tab('Findings','Kocaeli XY and the L5 trial   /   Review 43',
    'The new M3 and M4 windows belong to the original P36 frame. The revised L5 models have separate input checks. No L5 dynamic interval is counted here.',
    'Scope|Measure|Finding|Interpretation',[20,30,26,70],[
    ['System','All members pass?','Open','Four M5 receiver beams exceed the elastic capacity-design shear and torsion envelope.'],
    ['P36 · M3, M4','Numerical screens',f'{screens} of {screens} within',f'{refs} reference exceedances and {gaps} missing checks remain separate.'],
    ['P36 · M4','Steel interaction',f"{a(m4,'plate_use'):.6f}",'Concurrent axial force, bending and shear reference at storey 1. Cyclic acceptance remains open.'],
    ['P36 · M4','Wall shear split',f"{fraction(m4):.2%} plate",'Fraction at the cut with maximum pier ratio. See the force envelope at a different cut.'],
    ['P36 · M4 vs M2','Peak force change',f"{pair('fvd_force_kN'):+.2%}",'Identical damper tags and inputs. The structural layouts differ.'],
    ['P36 · M4 vs M2','Peak travel change',f"{pair('terminal_travel_mm'):+.2%}",'Travel between terminals. Force and travel can peak on different devices.'],
    ['L5 · M0–M6','Layout prerequisites','7 of 7 checked','Each layout has its own gravity and coupling demand, a 96-mode solution and assigned reinforcement.'],
    ['L5 · M5','Receiver beams','1.017579 MRSM','The 1,225 × 1,168 mm sensitivity reaches 0.968164 at unchanged forces. It is excluded from the current trial.'],
    ['P36 · M5','Gorkha XY pier','1.051821','The old exceedance remains open. Its simultaneous plate and concrete forces were unavailable.']
    ],ht=38)
tab('P36 response','What changed across the original layouts?',
    'P36 only. Edge drift is the largest signed-direction magnitude over floors. The pier and plate shear columns are numerical screens. Plate interaction and bar yield are reference ratios.',
    'Layout|States|Edge X|Edge Y|Base X kN|Base Y kN|Beam V + T|Column shear|Pier shear|Plate shear|Plate N M V|Bar yield|Hinge turn',
    [12,12,13,13,15,15,14,14,13,12,15,13,13],[[x['layout'],int(x['accepted'])]+[a(x,k)for k in ('max_floor_edge_drift_X','max_floor_edge_drift_Y','peak_base_shear_X_kN','peak_base_shear_Y_kN','beam_shear_torsion','column_shear','wall_shear_pier','plate_shear','plate_use','beam_yield','coupling_turn')]for x in comp],
    'C:i D:p E:p F:m G:m H:z I:z J:z K:z L:z M:z N:z')
tab('L5 inputs','Independent gravity and 96-mode checks   /   M0–M6',
    'Columns G and H give devices at levels 13 and 25. Cd 5,200 and α 0.4 apply to every installed device. The last column uses the unscaled coupling input at the governing opening.',
    'Layout|Period s|Mass X|Mass Y|CHS|FVD 13|FVD 25|Gravity kN|Reaction kN|Closure kN|Input kN|Strength kN|Input ratio',
    [12,13,13,13,10,10,10,17,17,15,15,15,13],[[j['layout'],a(j,'T1_s'),a(j,'mass_X'),a(j,'mass_Y'),int(j['CHS']),int(j['FVD_13']),int(j['FVD_25']),a(j,'gravity_kN'),a(j,'reaction_kN'),None,a(j,'critical_input_kN'),a(j,'critical_strength_kN'),None] for j in ready],
    'C:d D:p E:p I:m J:m K:u L:m M:m N:u')
tab('Signed shear','Simultaneous actions at two governing cuts',
    'These are signed P36 forces at the stated record time. The maximum pier ratio and maximum absolute force may occur at different locations. Plate fraction uses simultaneous signed shear.',
    'Layout|Selection|Cut|Total kN|Steel kN|RC kN|Link kN|Fraction|Residual kN|Record s',
    [12,23,31,16,15,15,13,14,17,14],[[x['layout'],x['selection'],x['cut'],a(x,'total_kN'),a(x,'plate_kN'),a(x,'rc_kN'),a(x,'link_kN'),None,None,a(x,'record_s')]for x in forces],
    'E:m F:m G:m H:m I:p J:u K:z')
tab('Device pairs','M4 compared with M2   /   Twenty matched dampers',
    'Storey 13. Each relative change is (M4 − M2) / M2 for the same device. Negative values indicate smaller peaks in M4. Force polarity remains open. Values are demand magnitudes.',
    'Tag|Host|Axis|M2 kN|M4 kN|Force change|M2 mm|M4 mm|Travel change',
    [16,15,11,17,17,19,15,15,19],[[x['tag'],x['member'],x['axis'],a(x,'M2_force_kN'),a(x,'M4_force_kN'),None,a(x,'M2_travel_mm'),a(x,'M4_travel_mm'),None] for x in pairs],
    'E:m F:m G:r H:d I:d J:r')
tab('Member checks','P36 member checks   /   Newly completed windows',
    'Read the role before interpreting a ratio. Comparison rows mark reference exceedances. The two missing checks have no ratio. FVD screens use adjusted demands and assumed ratings.',
    'Layout|Member|Check|Role|Status|Object or device|Ratio|Storey|Record s|Demand|Capacity|Units',
    [10,18,26,16,15,27,14,9,13,16,16,28],[[x['layout'],x['member'],x['check'],x['role'],x['status'],x['object'],a(x,'ratio'),x['storey'],a(x,'time_s'),a(x,'demand'),a(x,'capacity'),x['unit']] for x in r],
    'H:u J:z K:u L:u',36)
tab('Coverage','P36 recorder coverage   /   Kocaeli XY',
    'Signed peak tuples cover 375 cuts. Member histories sample more sparsely than the accepted integration steps. The FVD force convention is under review.',
    'Layout|Accepted|Snapshots|Beams|Columns|Headers|Braces|FVD|Shells|Pier cuts|Plate channels|Shear residual kN|Status',
    [10,13,14,12,12,12,12,11,12,11,14,18,24],[[j['layout']]+[int(j[k]) for k in ('accepted_states','member_snapshots','beam','column','coupling_beam','brace','fvd','wall','pier_cuts','sampled_plate_channels')]+[a(j,'max_shear_residual_kN'),j['status']]for j in cmd],
    'C:i D:i E:i F:i J:i M:u')
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf8')
pg('Kocaeli XY response across five layouts')
para(f'M3 and M4 completed the same 7.5 seconds of Kocaeli XY. All {screens} applicable numerical screens were within their limits. A separate set of {refs} reference comparisons exceeded 1.0, and {gaps} concrete-area checks lacked data.', 'The system decision remains open.')
para('The five P36 models below use 36 mm plates at all levels. Both ground-motion components ran from 2.125 to 9.625 seconds. Each ratio is the largest for its own check. Separate peaks may occur at different times.')
table('Case|Drift X|Drift Y|Beam V + T|Column V|Pier V|Plate V|Hinge',
    [[j['layout'],f"{a(j,'max_floor_edge_drift_X'):.3%}",f"{a(j,'max_floor_edge_drift_Y'):.3%}"]+[f"{a(j,k):.4f}"for k in ('beam_shear_torsion','column_shear','wall_shear_pier','plate_shear','coupling_turn')]for j in comp],
    [.53,.76,.76,1.05,1.0,.77,.86,.77],range(1,8),10)
para('Drifts are floor-edge maxima. V denotes shear, T denotes torsion and hinge denotes coupling-beam rotation demand divided by its screening limit.',small=True)
sub('Damper response at storey 13')
para(f"M4 used the same 20 damper assignments and inputs as M2. All 20 recorded lower peak force and lower terminal travel in M4. The largest force fell from {a(m2,'fvd_force_kN'):,.1f} to {a(m4,'fvd_force_kN'):,.1f} kN ({pair('fvd_force_kN'):.2%}). Maximum travel fell from {a(m2,'terminal_travel_mm'):.2f} to {a(m4,'terminal_travel_mm'):.2f} mm ({pair('terminal_travel_mm'):.2%}).")
para('Force and travel peaked on different devices. The adjusted M4 screens reached 0.825 of the assumed force limit and 0.300 of the travel limit. The recorded force polarity requires independent verification. No signed energy conclusion follows from this comparison.')
para(f"Compared with M2, M4 reduced peak Y drift by {-pair('max_floor_edge_drift_Y'):.2%} and increased peak X drift by {pair('max_floor_edge_drift_X'):.2%}. Both layouts used the same damper coefficients. These differences describe the complete layouts.")
sub('Accepted integration steps')
para('M3 recorded 3,156 accepted states and M4 recorded 3,118. Both retained the 1e−7 tolerance and passed their energy balance checks. The member files contain 376 samples each. The shorter sample series can miss peaks between saved instants.',small=True)
pg('Wall forces and reference exceedances')
para('In each model, the highest pier ratio occurred on the 4 m wide X12 pier at storey 2. The largest absolute shear occurred on a wider Y12 pier. Using the force from one cut with the capacity of the other would change the conclusion.')
qs=[q for q in forces if q['layout'] in ('M3','M4')]
table('Case|Selection|Time (s)|Total kN|Plate kN|RC kN|Plate share',
    [[j['layout'],'Pier ratio' if j['selection']=='Max pier ratio' else 'Absolute V',f"{a(j,'record_s'):.4f}",*[f"{a(j,k):,.1f}"for k in ('total_kN','plate_kN','rc_kN')],f"{a(j,'fraction'):.2%}"]for j in qs],
    [.52,1.05,.79,1.12,1,1.02,1],range(2,7),10)
para('Local signs and original record times are retained. Each row uses one section and one instant. Link shear is zero in these four rows. All 750 cut balances closed within 0.000001 kN.',small=True)
sub('Why a plate shear pass is insufficient')
para('At 4.425 s, the sampled axial force, bending and shear interaction reference reached 1.9334 in M3 and 1.9379 in M4 at X6_Z0-2.5_X6-8@0 on storey 1. Pure plate shear stayed below 0.36 in both cases. Interaction uses a different limit and must be reviewed separately.')
table('Reference|M3|M4|Meaning',
    [[label,*[f"{float(next(j['ratio']for j in r if j['key']==key and j['layout']==name)):.5f}" for name in ('M3','M4')],reason] for label,key,reason in [
    ('Beam yield','beam_yield','Strain divided by yield strain'),
    ('Column axial','column_axial','Compression reference'),
    ('Brace compression','brace_compression','Nominal buckling comparison'),
    ('Brace tension','brace_tension','Nominal tension comparison'),
    ('Coupling shear','coupling_shear','Yield reference, separate from rotation')]],
    [1.6,.86,.86,3.18],(1,2),10)
para('The workbook also lists three solid-concrete comparisons per case. The embedded plate displaces concrete. Assigning the entire shear to solid concrete cannot establish force sharing. Each case lacks the concrete area for one reinforcement calculation.')
para('The earlier P36 M5 Gorkha XY pier screen remains at 1.051821. Neither Kocaeli nor a fixed-force thickness adjustment can recover the missing Gorkha components.',small=True)
pg('Revised L5 models and trial limits')
para('The gross wall remains 600 mm. A central 55 mm plate leaves two 272.5 mm concrete layers on storeys 1–5. On storeys 6–25 the 36 mm plate leaves 282 mm per face. The model assumes full bond and compatible in-plane deformation.')
table('Case|T1 (s)|Mass X|Mass Y|CHS|FVD|CQC kN|Ratio',
    [[j['layout'],f"{a(j,'T1_s'):.4f}",f"{a(j,'mass_X'):.2%}",f"{a(j,'mass_Y'):.2%}",j['CHS'],j['FVD'],f"{a(j,'peak_input_kN'):,.1f}",f"{a(j,'max_CQC_strength'):.5f}"]for j in ready],
    [.55,.8,.9,.9,.65,.65,1.15,.9],range(1,8),10)
para('Period and mass participation come from each layout’s 96-mode baseline. CQC is the separate unscaled coupling-beam input. Its ratio uses assigned strength. Storey 4, object 844, governs that input in all seven layouts. The later scaled envelope and nonlinear histories have different purposes.',small=True)
sub('Checks before interpreting a trial')
para('Each layout has its own gravity balance, modal results, 100 coupling-beam assignments and reinforcement model. M2 and M4 carry 20 dampers at level 13. M6 carries another 20 at level 25. All devices use Cd 5,200 kN/(m/s)⁰·⁴ and α 0.4.')
para('The L5 M5 receiver envelope for beams 287, 295, 321 and 331 at storey 13 reaches 1.017579 in MRSM and 1.025477 in ESM. A wider 1,225 × 1,168 mm section gives 0.968164 and 0.975344 under unchanged forces. Its altered stiffness and weight still require new analysis.')
para('The 133 L5 trial windows remain separate from these P36 results. The first M5 Kocaeli XY trial is in progress. Check the clock, force balance and signed actions at all 375 cuts, then review every member group before interpreting a completed window. Full records remain on hold.')
cite([('Review 42 evidence','https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/762ed45a9b8277a7f38ec71eaaf2a58dbe223a16/docs/validation/20261229_REVIEW42'),('OpenSeesPy element recorder','https://openseespydoc.readthedocs.io/en/latest/src/elementRecorder.html')])
Path('Release').mkdir(exist_ok=True)
doc.save('Release/Depth650_Review_43.docx')
