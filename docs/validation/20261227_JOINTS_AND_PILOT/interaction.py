"""Cross-check frame options against tube clearance and weight. No edits to models.
[REF docs/validation/20261227_JOINTS_AND_PILOT/README.md]
From repository root run python .../interaction.py path/to/Common550_CHS406x20_P36
"""
from pathlib import Path
import hashlib,math,csv,sys,json
here=Path(__file__).resolve().parent
study=Path(sys.argv[1])
def read(f):
    with f.open(encoding="utf-8-sig") as s:return list(csv.DictReader(s))
def save(f,items):
    with f.open('w',newline='') as s:
        w=csv.DictWriter(s,fieldnames=items[0].keys())
        w.writeheader();w.writerows(items)
def check(ok):
    if not ok:raise ValueError('Inconsistent prototype inputs')
slope=3000/math.hypot(3000,3800)
columns={1.1:1.45,1.25:1.55}
offset={0:0,.55:.725,.625:.775}
candidate='B850C1450_1550'
width={r['beam']:float(r['width_mm'])/1000 for r in read(here/'Reserve'/('Beams_'+candidate+'.csv'))}
check(len(width)==750 and sum(w>.55 for w in width.values())==116)
lengths=read(here/'Steel'/'Lengths.csv')
cases=[]
tubes=[]
for r in read(here/'Reserve'/'Source.csv'):
    layout=r['layout']
    root=study/layout
    raw=(root/'OpenSees_Complete_Model_Data_V118.json').read_bytes()
    check(hashlib.sha256(raw).hexdigest()==r['sha_model'])
    model=json.loads(raw)
    audit=model['etabs_beam_weight_audit']
    check(audit['policy']=='ETABS_BEAM_CLEAR_LENGTH' and audit['unresolved_offset_count']==0)
    cols=[i for i in model['frames'] if i['category']=='COLUMN']
    beams=[i for i in model['frames'] if i['category']=='BEAM']
    check(len(cols)==450 and {i['object'] for i in beams}==set(width))
    gamma,={i['properties']['weight'] for i in cols+beams}
    col_increase=sum((columns[i['physical_width_m']]**2-i['properties']['A'])*i['length']*gamma for i in cols)
    items=[i for i in read(root/'ETABS_Frame_End_Offset_Weight_Audit.csv') if i['category']=='BEAM']
    check(len(items)==750)
    old=sum(float(i['reported_clear_length_m'])*.55*gamma for i in items)
    check(math.isclose(old,audit['selected_beam_weight_kN'],abs_tol=1e-6))
    for i in lengths:
        if i['layout']!=layout:continue
        old_half=float(i['half_mm'])
        new_half=1000*offset[old_half/1000] if i['role']=='Column' else old_half
        gross=float(i['trial_clear_tube_mm'])-(new_half-old_half)/slope
        min_seam=1.10*1.25*.345*math.pi*386.4*20/(4*20*.2025)
        tubes.append(dict(layout=layout,brace=i['brace'],role=i['role'],foot=i['foot'],half_mm=new_half,
                          clear_mm=gross,gap_two_920_mm=gross-1840,max_symmetric_end_mm=.375*gross,
                          quarter_margin_mm=.75*gross-1840,min_seam_mm=min_seam,seam_only_margin_mm=.375*gross-min_seam,compact_600mm_margin_mm=.375*gross-600,release='HOLD'))
    selected=[i for i in tubes if i['layout']==layout]
    for name in (candidate,'U850C1450_1550'):
        new=sum((float(i['full_length_m'])-offset[float(i['reported_end_i_m'])]-offset[float(i['reported_end_j_m'])])*
                (width[i['etabs_object']] if name==candidate else .85)*gamma for i in items)
        cases.append(dict(layout=layout,option=name,existing_beam_kN=old,new_beam_kN=new,
             column_increase_kN=col_increase,change_kN=new-old+col_increase,
             overlap_legs=sum(i['gap_two_920_mm']<0 for i in selected),legs=len(selected),
             centre_exclusion_flags=sum(i['quarter_margin_mm']<0 for i in selected),
             release='HOLD before reconciling slab, steel, joints and eccentricities'))
check(len(cases)==14 and len(tubes)==296)
save(here/'Fit.csv',tubes)
save(here/'Interaction.csv',cases)
print(len(tubes),sum(i['gap_two_920_mm']<0 for i in tubes),min(i['gap_two_920_mm'] for i in tubes),min(i['max_symmetric_end_mm'] for i in tubes))
print(cases[0],cases[1])
