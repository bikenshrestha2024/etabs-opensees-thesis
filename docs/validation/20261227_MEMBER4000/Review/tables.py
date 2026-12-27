"""Tabular report of the seven members-only cases. All ratios are demand / resistance."""
from pathlib import Path
import csv,json,math
here=Path(__file__).resolve().parent
def read(name):
    with (here.parent/(name+'.csv')).open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def table(name,note,titles,data,widths=None):
    h=titles.split('|')
    assert data and all(len(x)==len(h)for x in data),name
    tabs.append(dict(key=name,note=note,h=h,widths=widths or [max(82,len(x)*8+28)for x in h],data=data))
def val(x):
    if not x:return None
    try:return float(x)
    except ValueError:return x
def source(sheet,note,file,fields,titles,widths=None):
    table(sheet,note,titles,[[val(r[k])for k in fields.split()]for r in read(file)],widths)
tabs=[]
checks=[r for study in ('Base','Common','Corner25') for r in read('Frame/'+study+'/Audit')]
with (here.parent/'FrameResults.csv').open('w',encoding='utf8',newline='')as f:
    out=csv.DictWriter(f,checks[0],lineterminator='\n');out.writeheader();out.writerows(checks)
cases=read('Build/Comparison')
assert len(cases)==28
overview=[]
for w in read('Build/Weights'):
    x,y=sorted([p for p in cases if p['layout']==w['layout'] and p['state']=='ULS'],key=lambda p:p['axis'])
    overview.append([w['layout'],float(w['full_D_L_kN']),float(w['reactions_kN']),float(w['active_Table5_kN']),float(x['used_s']),float(y['used_s']),float(x['spectral_drift_pct']),float(y['spectral_drift_pct']),None,None])
table('Overview','25 storeys • M45 concrete • G + Q under gravity • adopted ULS periods and peak modal response spectrum drifts',
      'Layout|D + L kN|Rz kN|Active W kN|TX s|TY s|Drift X %|Drift Y %|ΔRz kN|Drift / limit', overview,[85,135,135,140,94,94,105,105,117,120])
source('Periods','The green cells recompute the smaller of 1.25 times the empirical period and the Rayleigh period in each direction.',
       'Build/Comparison','layout state axis empirical_s cap_s rayleigh_s used_s used_s T1_s mass_pct Aw_m2',
       'Layout|State|Axis|Empirical s|Limit s|Rayleigh s|Recheck s|Used s|First mode s|Mass %|Aw m²')
source('Forces','ESM at ULS is a comparison for the 100 m building. MRSM uses the maximum of the three eccentricity cases per axis. All drifts are percentages.',
       'Build/Comparison','layout state axis ESM_kN spectral_shear_kN drift_pct spectral_drift_pct limit_pct CQC_error_pct theta',
       'Layout|State|Axis|ESM kN|MRSM kN|ESM drift %|MRSM drift %|Drift limit %|CQC error %|Max theta',[85,85,68,120,120,120,138,100,126,96])
source('Sections','Clear distance to the beam soffit is 2.95 m. The 36 mm plate displaces concrete. CHS = round brace. FVD = fluid viscous damper.',
       'Build/Sizing','layout beam_mm column_mm wall_total_mm concrete_mm steel_mm coupling_mm slab_mm brace_mm CHS FVD nominal_Cd alpha K_kN_m device_reserve_kN',
       'Layout|Beam mm|Column mm|Wall mm|Net RC mm|Steel mm|Coupling mm|Slab mm|CHS mm|CHS|FVD|Cd|Alpha|K kN/m|Reserve kN',
       [82,135,146,95,100,98,135,95,135,72,72,85,80,136,120])
source('Members','Common wall and coupling reinforcement. Empty CHS values mean no physical tube. Separate IS sensitivity flags stay visible. Ratios above one exceed the screen.',
       'MemberChecks/Summary','layout common_wall_use plate_use common_choice common_CB_use common_CB_angle_bound CHS_workpoint slab_use IS_side_flags IS_side_use local_2m',
       'Layout|Wall|Plate|CB cage|CB|CB angle bound|CHS 5 m|Slab|IS flags|IS ratio|2 m piers')
source('Frame','Direct = trial cage. YieldCap = conditional alternative. AnnexB = uncapped steel adjacency sensitivity. Detailed beam and column schedules are in the companion CSV files.',
       'FrameResults','study branch peak_beam_use peak_column_use peak_upper_MPa beam_flags column_flags joint_flags upper_flags max_column_steel_ratio',
       'Schedule|Branch|Beam ratio|Column ratio|Shear MPa|Beam flags|Column flags|Joint flags|Upper flags|Max steel fraction',[110,140,106,116,115,115,124,116,116,152])
source('Weights','Full D + L and active seismic weight use different live-load factors and support exclusions. The roof has 720 kN of live load in gravity only.',
       'Build/Weights','layout dead_kN live_kN full_D_L_kN model_D_03L_kN removed_at_base_kN active_Table5_kN level25_roof_kN',
       'Layout|D kN|L kN|D + L kN|D + 0.3 Locc kN|Base removal kN|Active W kN|Roof live kN',[85,139,125,138,158,159,140,123])
source('Components','Self-weight breakdown. Receiver and stud allowances are omitted. The device reserve is an estimate from the source host, pending unit weight.',
       'Build/Components','layout Beams_kN Columns_kN Slabs_kN Coupling_beams_kN Wall_concrete_kN P36_kN CHS_kN Device_host_reserve_kN total_self_kN',
       'Layout|Beam kN|Column kN|Floor kN|Coupling kN|Wall RC kN|P36 kN|Tube kN|Device reserve kN|Total kN')
source('Floors','Each row represents one level. Wall line loads remain 7 and 4 kN/m. Occupied live load 4 kPa and accessible roof 1.5 kPa.',
       'Build/Assignments','layout level area_m2 line_wall_kN finish_kN partition_kN occupied_kN roof_kN factored_live_for_mass_kN superimposed_D_L_kN',
       'Layout|Level|m²|Wall kN|Finish kN|Partition kN|Occupied kN|Roof kN|Seismic live kN|Added D + L kN')
source('Factors','Actual applied factors from 49 combinations for each of seven models. Roof live load and occupied live load are separate.',
       'Build/AppliedFactors','layout state action case dead_factor ordinary_factor roof_factor vertical_kN roof_contribution_kN',
       'Layout|State|Action|Combination|D factor|L factor|Roof factor|Vertical kN|Roof kN',[82,75,128,440,94,94,110,138,110])
source('Storeys','Nominal capped sensitivity with brace imbalance. Beam bar labels are the controlling zone at each floor. See the separate CSV schedules for every member.',
       'Frame/Corner25/YieldCap/Storeys','storey floor_z_m beam_id zone outer_inner_top outer_inner_bottom support_use upper_stress_MPa column_id column_cage column_use joint_shear_over_concrete joints_requiring_steel joint_max_extra_over_provided min_SCWB',
       'Floor|z m|Beam|Zone|Top bars|Bottom bars|Beam use|Shear MPa|Column|Cage|Column use|Joint / RC|Ties needed|Tie ratio|Min SCWB',
       [76,76,80,102,130,130,105,104,92,80,116,110,110,110,104])
source('FVD locations','5 m damper axes. FVD locations replace the original host line. Cd in kN (s/m)^0.4. Static load cases receive no velocity force credit.',
       'Build/LegsM2M4M6','layout source storey bay i j length_m Cd K alpha',
       'Layout|Host|Level|Bay|Node i|Node j|Length m|Cd|K kN/m|Alpha',[95,110,87,116,110,110,113,105,137,98])
source('Startup','Bidirectional Northridge XY, first 0.12 s only. Elastic frame and P-delta. M2 uses nonlinear dampers. Peak signs are retained.',
       'Smoke/Summary','layout steps time_s device_count iterations subdivisions X_base_shear_kN_signed_peak Y_base_shear_kN_signed_peak work_kJ force_kN_signed_peak',
       'Layout|Steps|Time s|Devices|Iterations|Subdivisions|X shear kN|Y shear kN|Piston kJ|FVD kN',[85,78,85,85,100,117,125,128,127,105])
source('Side checks','Overlapping pier alternatives and the 2 MPa project coupling comparison. These are distinct from the NBC diagonal reinforcement check.',
    'MemberChecks/SideChecks','group basis checked over_one governing_layout member case use','Layout|Basis|Rows|Above one|Critical|Pier or beam|Case|Peak use',[85,216,85,105,95,216,360,100])
source('Width check','Fixed M45 actions only. Width changes require a fresh model including mass, stiffness, bar choice and links.',
    'Frame/Common/AnnexB/BeamSensitivity','width_mm depth_mm grade_MPa add_minimum_bars zones local_MPa local_flags upper_flags flexure_peak bar_limit_flags','Width mm|Depth mm|MPa grade|Revise bars|Zones|Shear MPa|Local flags|Both ends|Flexure use|Bar flags')
source('Beam floors','Direct cage used for the RC diagnostic. Critical zones only. See the per-member schedule in Frame/Common/Direct.',
    'Frame/Common/Direct/Storeys','storey beam_id zone outer_inner_top outer_inner_bottom support_use column_id column_cage column_use joint_shear_over_concrete min_SCWB',
    'Level|Beam|Zone|Top bars|Bottom bars|Beam use|Column|Cage|Column use|Joint / RC|Min SCWB',[75,75,106,135,135,106,90,85,120,106,102])
source('Wall cage','Common schedule. Bar data follow the project format in millimetres. Pier lengths reflect fixed openings. Plate and concrete ratios are separate.',
    'MemberChecks/CommonWalls','pier z_m length_mm net_mm plate_mm web_bars end_bars horizontal_bars bending_use shear_use plate_use use',
    'Pier|z m|Length mm|RC mm|P36 mm|Web bars|End bars|Horizontal|Bending|Shear|Plate|Overall',[230,88,110,90,96,155,155,155,100,98,98,105])
choice=read('MemberChecks/Summary')[0]['common_choice']
cb=[r for r in read('MemberChecks/CommonCB')if r['variant']==choice]
assert len(cb)==100
table('Coupling','One explicit beam per opening. R96 uses a diagonal cage on each side. Diagonal group notation is count and diameter in mm.',
      'Beam|Floor|Span m|Group|Angle °|Cage mm|Hoops|V kN|Use|±0.1° bound',
      [[val(r[k])for k in 'beam floor span_m diagonal_bars diagonal_angle_deg diagonal_cage_mm diagonal_hoops_mm design_shear_kN use angle_bound'.split()]for r in cb],
      [215,82,85,114,98,141,204,124,95,122])
probes=sorted([json.loads(p.read_text('utf8')) for p in (here.parent/'Smoke').glob('RCM2_*/Signed.json')],key=lambda r:r['accepted_s'])
table('RC trials','M2 only. Direct cage and additional confinement at 120 wall ends. Startup data cannot size dampers. Relative energy error is shown in percent.',
      'Model|Record|Axes|Steps|Time s|Tolerance|Devices|RC segments|Hinges|Energy error %',
      [[p['layout'],p['event'],p['orientation'],p['increments'],p['accepted_s'],format(p['tolerance'],'.0e'),p['devices']['count'],p['RC_segments'],p['coupling_hinges'],p['energy']['max_relative_error']*100]for p in probes],
      [82,135,78,80,86,106,82,120,82,138])
source('Sensitivity','Peak signed values and maximum time-aligned differences. The elastic and RC models also differ in wall mesh and damping.',
    'Smoke/M2_Comparison','comparison through_s group samples comparison_signed_peak strict_signed_peak time_at_max_difference_s absolute_difference percent_of_strict_peak',
    'Comparison|End s|Signal|Samples|Other peak|Strict peak|Time s|Max difference|% strict peak',[255,82,168,92,135,135,90,155,139])
(here/'tables.json').write_text(json.dumps(tabs,allow_nan=False),encoding='utf8')
