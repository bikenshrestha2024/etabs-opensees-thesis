"""Assemble the Preview50 M0 and P36 wall review from the archived tables."""
from pathlib import Path
import json,csv,os
os.chdir(Path(__file__).parent)
def tbl(n):
    with open('Reports/'+n+'.csv',encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def read(n):return json.loads(Path('Evidence/'+n+'.json').read_bytes())
def num(x):
    if x=='': return None
    try:return float(x)
    except ValueError:return x
def pick(name,fields):return [[num(r[k])for k in fields.split()]for r in tbl(name)]
tabs={}
def tab(name,title,note,heads,width,rows,formats='',ht=27):
    assert all(len(row)==len(width)==len(heads.split('|'))for row in rows)
    tabs[name]=dict(title=title,note=note,heads=heads.split('|'),width=width,rows=rows,formats=formats,ht=ht)
peak=read('M5Peak')
tab('Decision','M0 spectrum results and M5 wall decision  /  29 December 2026',
    'Depth650   •   Independent Preview50 elastic study and P36 nonlinear windows. Use the results only within the identified model and check.',
    'Model|Check|Finding|Engineering interpretation',[18,25,25,70],[
    ['Preview50 M0','ULS combinations','96 modes verified','95.291% X and 93.130% Y. All 16 retried combinations have 32 support reactions and one global resultant each.'],
    ['Preview50 M0','SLS combinations','48 modes verified','The first serviceability combination calculation met the mass criterion. The separate SLS building response used 96 modes.'],
    ['Preview50 M0','Peak drift, X / Y','0.548% / 0.682%','ULS drift peaks at storeys 9 and 15. Force scaling leaves displacements unchanged. See Building response.'],
    ['P36 M5','Gorkha XY • storey 2','1.051821 • above','The whole-pier check amplifies total shear by 1.3 and compares it with plate resistance alone. Direct plate shear use was 0.421.'],
    ['P36 M5','Plate interaction','1.129374 • above','A simultaneous sample already exceeds the in-plane interaction reference. The total shear peak occurred 0.0125 s later.'],
    ['P36 M5','RC stress at peak','1.388–1.527 × RC limit','This range uses the two net faces. A separate RC comparison cannot establish composite capacity. Review force transfer before sizing bars.'],
    ['55 mm trial','Same pier, fixed forces','0.6885 whole pier','At 345 MPa, the interaction upper bound is 0.6886. New M5 demands and connections still need verification.'],
    ['Preview50 trial','Storey 1','51 unresolved cuts','Independent maxima bound the interaction. Exceeding one in this bound alone cannot establish failure. Check synchronized forces.'],
    ['P36 programme','31 complete windows','No layout promoted','Seven active runs remain under their original identities. See Layouts for the separate elastic sequence.']],ht=43)
tab('Building response','Preview50 M0  /  Building response in twelve spectrum cases',
    'Independent 96-mode response. The X and Y accidental eccentricities are zero, positive or negative. NBC §7.5 scales forces only. Drift use divides peak drift by the study limit.',
    'State|Case|Mass, %|Raw V, kN|Force factor|Scaled V, kN|Peak drift|Storey|Limit|Drift use|Roof, mm',[12,16,14,16,14,17,14,11,12,14,14],
    pick('M0Spectra','state case mass_percent raw_kN force_scale scaled_kN max_drift storey limit drift_ratio roof_design_mm'),'D:z E:m F:z G:m H:p I:i J:p K:z L:m')
tab('Recalculate','M5 Gorkha XY  /  Recalculate the wall comparisons',
    'Blue values are inputs. The trial changes resistance at fixed P36 forces. The calculation omits load redistribution. The 1.3 factor belongs to the project screen.',
    'Type|Quantity|Unit|Value|Basis',[15,31,14,19,64],[
    ['Input','Total shear at peak','kN',peak['cut']['shear_kN'][1],'Storey 2 at 47.4575 s, pier Y12_Z4-8_X6-12.'],
    ['Input','Plate length','mm',6000,'Width at this cut.'],
    ['Input','Original plate','mm',36,'P36 through the full height.'],
    ['Input','Plate yield stress','MPa',345,'Model value. Confirm against thickness and certification.'],
    ['Input','Action multiplier','factor',1.3,'Single-window project comparison.'],
    ['Input','Resistance factor','factor',.9,'Project resistance model.'],
    ['Input','Shear coefficient','factor',.6,'Applied to the nominal yield stress.'],
    ['Input','Maximum plate shear','kN',peak['steel_max_kN'],'Signed maximum across all accepted states.'],
    ['Result','Plate reference','kN','=E7*E8*E9*E11*E12/1000','Thickness × length × yield × factors.'],
    ['Result','Whole pier','ratio','=E6*E10/E14','Above one in P36.'],
    ['Result','Direct plate shear','ratio','=E13/E14','Uses the measured maximum plate shear.'],
    ['Input','Candidate thickness','mm',55,'Preview50 at storey 2.'],
    ['Result','Candidate whole pier','ratio','=E15*E8/E17','Fixed P36 action only.'],
    ['Input','Section thickness','mm',600,'Includes both RC faces and the plate.'],
    ['Input','Concrete strength','MPa',45,'M45 model input.'],
    ['Result','Minimum RC shear','kN','=E6-E13','No jamb-link shear at this cut.'],
    ['Result','Lower RC stress','MPa','=E21*1000/((E19-E8)*0.8*E7)','Unamplified lower bound on net concrete.'],
    ['Result','RC reference','MPa','=0.62*SQRT(E20)','NBC Annex A §5.2 RC comparison.'],
    ['Result','Lower RC ratio','ratio','=E22/E23','If the RC criterion governs, review the section before detailing.']],'E:u',30)
tab('Peak split','P36 M5  /  Bounded split at the total-shear peak',
    '47.4575 s in Gorkha XY. The first and second columns after quantity describe paired end states. Both satisfy force equilibrium. The actual split lies between them.',
    'Quantity|Upper steel|Lower steel|Unit|How to read the range',[26,18,18,12,58],[
    ['Total shear',peak['cut']['shear_kN'][1],peak['cut']['shear_kN'][1],'kN','Single peak, checked against the plane and pier.'],
    ['Steel shear',peak['steel_max_kN'],peak['steel_min_kN'],'kN','Direct steel maximum limits the first column.'],
    ['RC shear',peak['lower_RC_kN'],peak['upper_RC_kN'],'kN','Sum of 16 node-force maxima bounds the second column.'],
    ['Steel share',peak['steel_max_share'],peak['steel_min_share'],'fraction','The adjacent 47.465 s sample has a different share.'],
    ['RC stress',peak['stress_min_MPa'],peak['stress_max_MPa'],'MPa','Net area uses 564 mm × 4,800 mm.'],
    ['RC-only ratio',peak['min_ratio'],peak['max_ratio'],'ratio','This check uses the RC ceiling as a separate reference.']],'C:z D:z',40)
tab('Plate gauges','M5 Gorkha XY  /  Storey 2 plate sensitivity',
    'Y12_Z4-8_X6-12 at z = 4 m. Fixed P36 forces only. The sampled ratio uses simultaneous N, M and V. The upper bound uses their separate absolute maxima. 335 MPa tests sensitivity.',
    'Plate, mm|Yield, MPa|Reference, kN|Whole pier|Direct shear|N–M–V sample|N–M–V upper|Interaction evidence',[13,13,17,15,14,17,17,29],
    pick('M5GaugeChecks','t_mm plate_fy_MPa reference_kN whole plate_shear interaction_sample interaction_upper comparison'),'D:m E:u F:u G:u H:u',32)
tab('Combinations','Preview50 M0  /  Spectrum combination receipts',
    'Each row includes 32 supports, one global resultant and separate CQC envelopes. Signed component envelopes cannot be combined into a simultaneous force state.',
    'State|Combination|Modes|Mass X, %|Mass Y, %|Supports|Global|Frame ends|Wall cuts',[11,53,11,14,14,12,10,13,12],
    pick('M0Combinations','state combination modes UX_percent UY_percent supports global_rows frame_rows wall_rows'),'E:z F:z I:i J:i')
tab('Scale check','Preview50 M0  /  Combination force scaling',
    'The combination solver includes a residual term. Keep its mass and raw shear distinct from building response. Force factor is max(1, static shear / unscaled shear).',
    'State|Case|Modes|Mass, %|Raw, kN|ESM, kN|Scale|Scaled, kN|Residual, kN',[11,16,11,14,15,16,14,15,17],
    pick('M0Scale','state case modes mass_percent unscaled_base_shear_kN ESM_kN force_scale scaled_base_shear_kN residual_base_reaction_kN'),'E:z F:m G:m H:u I:m J:m')
tab('Storeys','Preview50 M0  /  Design drift and displacement by level',
    'All 300 results from six cases under each limit state. Compare response at the same location within one model and limit state.',
    'State|Case|Storey|Elevation, m|Elastic drift|Design drift|Design disp., m|Shear, kN',[14,18,13,18,18,18,20,18],
    pick('M0Stories','state case story_number height_m elastic_drift_ratio design_drift_ratio design_displacement_m scaled_story_shear_kN'),'E:m F:p G:p H:z I:m',21)
tab('Window bounds','31 P36 windows  /  Comparisons with Preview50 plate gauges',
    'Each window has 375 cuts. Blank interaction cells indicate missing axial and moment channels. Whole-pier and N–M–V maxima may occur at different locations.',
    'Layout|Record|Dir|N–M–V cuts|P36 whole|Trial whole|P36 sample|P36 upper|Trial 345 upper|Trial 335 upper|345 MPa location',[10,17,9,12,13,13,13,14,15,15,31],
    pick('WindowBounds','layout event direction with_NMV P36_whole trial_whole sample_P36 bound_P36 bound_345 bound_335 location_345'),'F:z G:z H:z I:z J:z K:z',33)
tab('Floor bounds','Preview50  /  In-plane bounds under fixed P36 forces',
    '25 windows with complete in-plane channels. Counts are cuts with conservative bounds above one. Trial dimensions in mm. Bounds do not establish simultaneous failure.',
    'Storey|Trial, mm|Cuts|345 upper|345 count|335 upper|335 count|345 MPa governing cut',[12,14,13,16,15,16,15,38],
    pick('FloorBounds','storey trial_mm cuts upper_345 over_345 upper_335 over_335 cut_345'),'D:i E:u G:u',26)
tab('Layouts','Independent elastic study  /  M0–M6 sequence',
    'M1 • ULS combinations and Rayleigh period complete. The study runs one layout at a time. The NLTHA queue stays on P36. A completed stage records solver progress only.',
    'Layout|Order|Status|Done|Total|Active stage|D + L, kN|Seismic, kN|Braces|FVDs',[11,10,17,11,10,24,18,18,11,11],
    pick('LayoutQueue','layout order status stages total current D_L_kN seismic_kN braces devices'),'H:m I:m',27)
tab('M1 combinations','Preview50 M1  /  ULS combination verification',
    'All 16 ULS combinations have 32 physical supports and a global resultant. Standalone M1 MRSM and serviceability checks remain separate stages.',
    'Layout|Combination|Modes|Mass X, %|Mass Y, %|Frame ends|Wall cuts',[11,55,12,15,15,15,13],
    pick('M1Combinations','layout combination modes UX UY frames walls'),'E:z F:z G:i H:i')
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False),encoding='utf8')
