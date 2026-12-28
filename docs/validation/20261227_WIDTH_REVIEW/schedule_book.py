"""Generate the M0-first review book with the same Node dependencies as Level800/Book."""
from system import local,read,root,base
import json,subprocess,sys,csv,zipfile,os,math
from pathlib import Path
from xml.etree import ElementTree as ET
sheets=[]
def val(v):
    try:
        x=float(v)
        if math.isfinite(x): return x
    except (ValueError,TypeError):pass
    return v
def emit(key,title,note,src,keys,labels):
    columns=keys.split()
    h=labels.split('|')
    assert len(h)==len(columns)
    data=[[val(r[k])for k in columns]for r in src]
    assert data
    sheets.append(dict(key=key,title=title,note=note,h=h,data=data))
rc='Offset/U800/'
emit('Overview','01    /    Frame and core   ·   first four layouts','No active FVD. Bottom four rows use narrower beams. Wall and slab values use local design screens. See Basis for exclusions.',
     local('System'),'layout width_mm CHS full_D_L_kN active_kN X_used_s Y_used_s X_ESM_kN Y_ESM_kN drift_MRSM_pct pier P36 slab brace_pin CB_static CB_spectrum contact_50pct',
     'Layout|Width mm|CHS|D + L kN|Active kN|Tx s|Ty s|Vx kN|Vy kN|MRSM drift %|Pier|Plate|Slab|Pin length|CB static|CB spectrum|50% contact')
emit('Actions','02    /    U800   ·   common RC schedule by analysis family','Local pull uses different lever arms. Upper uses the larger reaction at both ends. The latter two include the project brace mechanism, even on gravity rows.',
     local('Offset_FamiliesStates'),'layout family state groups direct_flexure direct_MPa direct_column capacity105_MPa pull105_MPa pull_links max_pull105_MPa max_pull_links max_pull_links_over',
     'Layout|Family|State|Groups|Flexure|Direct MPa|Column PMM|Capacity MPa|Local MPa|Local links|Upper MPa|Upper links|Link flags')
emit('Load path','03    /    Signed share of the centred ULS spectral response','Fractions in percent. An opposing contribution is negative. Each row sums to 100 through independent calculations in the last two columns.',
     local('Floors'),'width_mm layout storey X_shear_kN X_column_pct X_wall_path_pct X_brace_pct Y_shear_kN Y_column_pct Y_wall_path_pct Y_brace_pct',
     'Width mm|Layout|Floor|X shear kN|X column %|X core %|X CHS %|Y shear kN|Y column %|Y core %|Y CHS %')
emit('Beams','04    /    Ordinary beam reinforcement   ·   800 × 1,000 mm','Counts per layer. Fe550. Check both end anchorage, bends, lap zones and closed hoops before fibre assignment. Local arm only.',
     local(rc+'Beams'),'storey beam zone top_diameter_mm top_outer top_inner bottom_diameter_mm bottom_outer bottom_inner side_each side_mm links tie_mm pitch_mm inward_mm tau_MPa use',
     'Floor|Span|Zone|Top Ø|Outside|Inside|Bottom Ø|Outside|Inside|Side count|Side Ø|Legs|Tie Ø|Pitch mm|Shift mm|Stress MPa|Use')
emit('Columns','05    /    Column reinforcement   ·   1,300 mm square','Fe550 bars. Length and pitch in mm. Check the full biaxial envelope and shear. The separate Annex B schedule is in Level800/Frame.',
     local(rc+'Columns'),'storey column x_m y_m cage n36 n40 steel_ratio hoop_mm legs spacing_mm middle_spacing_mm confined_length_mm ash_needed_mm2 ash_provided_mm2 use',
     'Floor|Column|X m|Y m|Cage|Ø36|Ø40|As / Ag|Hoop Ø|Legs|End pitch|Mid pitch|Confined mm|Ash req. mm²|Ash prov. mm²|Use')
emit('Joints','06    /    Joint directions   ·   common RC schedule','Annex A joint shear and column to beam flexural strength. The roof exemption applies to the moment ratio only.',
     local(rc+'Joints'),'node x_m y_m z_m direction ratio needed strong_column joint_shear_kN joint_strength_kN joint_steel_needed_mm2 joint_steel_provided_mm2 joint_shear',
     'Node|X m|Y m|Z m|Axis|Ratio|Min.|Hierarchy|Shear kN|Strength kN|Steel req. mm²|Steel prov. mm²|Joint')
walls=read(800,'Build/PierSizing')
for r in walls:
    ho=json.loads(r['end_hoops'] or '{}')
    r.update(ho or {})
    for k in ('hoop_mm','spacing_mm'):r.setdefault(k,'')
emit('Piers','07    /    P36 wall piers   ·   layout selections only','Local screens by layout. End bars are count and diameter. Web and horizontal steel are diameter and pitch. No composite or confinement release.',
     walls,'layout pier end_zone_mm end_bars hoop_mm spacing_mm web_bars horizontal_bars use shear_use plate_use is_shear_use length_over_thickness',
     'Layout|Pier|End mm|End bars|Hoop Ø|Pitch mm|Web|Horizontal|Use|Shear|Plate|IS separate|L / t')
emit('Coupling','08    /    600 × 1,500 mm coupling beams   ·   hold','Area check only. Recheck details, 1.5 Ld, jamb hooks and stud clearances. Candidate changes only floors 3 to 5.',
     [r for r in local('CBCuts') if r['width_mm']=='800'],'layout floor beam original_angle_deg As_mm2 original_use 271_use 271_N_kN 271_V_kN 271_M_kNm 271_case',
     'Layout|Floor|Opening|Angle deg|As mm²|Original|27.1° trial|N kN|V kN|M kNm|Case')
emit('Exceptions','09    /    Larger brace reaction   ·   repeated cases','Use span plus zone to deduplicate across cases. This table includes a repeated ALL row. It is not a count of distinct locations.',
     local('Offset_FamiliesFlags'),'layout family state storey beam zone direct_flexure direct_MPa pull105_MPa pull_links max_pull105_MPa max_pull_links',
     'Layout|Family|State|Floor|Span|Zone|Flexure|Direct MPa|Local MPa|Local links|Upper MPa|Upper links')
emit('Basis','10    /    What still needs review','No history runs. All schedules are research results. Use the report and System.md alongside this workbook.',
    [dict(k=k,v=v)for k,v in [('Scope','Fixed linear actions. Rebar choices do not change the elastic stiffness in this study.'),('Gravity','Level 25 live load 1.5 kPa. Levels 1 to 24 use 4 kPa. All levels carry 1.5 kPa each for finish and partitions.'),('NBC 105:2025 §3.2','Use MRSM for ULS. ESM at ULS is a separate sensitivity for this building.'),('Annex A §4','Beam capacity shear retained. 1.05 is a project allowance. 4% maximum column longitudinal steel.'),('Annex B §6.2','See Options and Level800/Frame for 2.75 on adjacent earthquake axial and bending terms.'),('AISC 341 §H6','Open plate interface, stability and boundary transfer. No credit for verified cyclic composite action.'),('Model identity','See Offset/U800/Sources.csv for model, configuration, quarter-frame and signed-action hashes.'),('No NLTHA','No calibrated hinge lengths, confined materials or qualified device connections are issued by this workbook.')]],'k v','Item|Interpretation')
emit('Pitch option','11    /    Tighter spacing at 20 beam ends   ·   upper reaction only','Proposed pitch in mm. A section hold still exceeds 4 MPa. These changes are not applied to the Beams tab or solver.',
     local('Spacing'),'storey beam zone legs tie_mm current_pitch_mm proposed_pitch_mm current_link_use proposed_link_use effective_mm required_d_mm upper_MPa status',
     'Floor|Span|Zone|Legs|Tie Ø|Original mm|Proposed mm|Old links|New links|d mm|d req. mm|Upper MPa|Result')
runtime=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies'
js=(root/'schedule_book.mjs').read_text('utf8')
(root/'schedule_input.json').write_text(json.dumps(sheets,allow_nan=False),encoding='utf8')
subprocess.run([runtime/'node/bin/node.exe','--input-type=module','-'],input=js.encode(),cwd=base/'Level800'/'Book',env=dict(os.environ,BOOK=str(root)),check=True)
with zipfile.ZipFile(root/'System.xlsx')as f:
    assert f.testzip()is None
    for i,s in enumerate(sheets,1):
        rows=ET.fromstring(f.read(f'xl/worksheets/sheet{i}.xml')).findall('.//{*}row')
        assert not [x for row in rows for x in row if x.get('t')=='e']
        if i==3:
            forms=[float(cell.find('{*}v').text)for row in rows for cell in row if cell.find('{*}f')is not None]
            assert len(forms)==400 and max(abs(x-100)for x in forms)<1e-6
        assert max(int(row.get('r'))for row in rows)>=len(s['data'])+5
        print(s['key'],len(s['data']))
