"""M6 flagged storey-4 coupling beams only. Read saved forces, no solver or section edits.
Check hypothetical steel area, projected outer cage cover and planar clearances.
Actual anchorage, plate & wall interface, cyclic qualification and cage detailing remain open.
"""
import math,json,gzip,psutil
from collections import defaultdict
from coupling_static import base,out,rows,sha,save
if not __debug__: raise ValueError('Enable assertions')
if psutil.virtual_memory().available < 1.55*2**30: raise MemoryError('Wait for RAM')
flags={x['member']:x for x in rows(base/'CouplingFlags.csv') if x['controls']=='bound_ratio'}
if not flags:
    assert len(list(rows(base/'CouplingStatic.csv')))==200
    (base/'CouplingFit.csv').write_text('layout,storey,member,design,model_sha256,section_sha256,fck_MPa,fy_model_MPa,original_per_diagonal,trial_per_diagonal,bars_total,columns,rows,pitch_mm,bar_clear_mm,area_each_mm2,outer_width_mm,outer_depth_mm,trial_hoop_mm,spacing_mm,overlapping_2x2_sets,project_whole_cage_hoop_ratio,alternative_square_subgroup_hoop_sensitivity,wall_cover_mm,nominal_projected_cover_mm,cover_plus_0p1_mm,adjacent_piers,thickest_plate_mm,wall_rebar_reach_mm,nominal_slot_mm,centred_clear_to_plate_and_bars_mm,spare_each_above_one_bar_mm,horizontal_seat_each_end_mm,geometry,ESM_ULS_original,ESM_ULS_trial_bound,ESM_cut,ESM_case,ESM_ULS_trial_bound_minus_0p1,ESM_ULS_trial_signed,ESM_signed_case,ESM_signed_cut,MRSM_ULS_original,MRSM_ULS_trial_bound,MRSM_cut,MRSM_case,MRSM_ULS_trial_bound_minus_0p1,pending,model_adoption\n',encoding='utf8')
    print('No M6 ESM coupling bounds above reference. No local coupling trial warranted.')
    raise SystemExit()
assert set(flags)<={f'X{i}_Z14.5_gap{j}-{j+2}' for i in (6,12) for j in (8,14)}
m=next(x for x in rows(base/'Models.csv') if x['layout']=='M6')
f=out/'Cage17/M6/CandidateSections.json.gz'
assert sha(f)==m['sections_sha256']
cfg=json.loads(gzip.decompress(f.read_bytes()))
fy,cover=cfg['steel_fy_MPa'],cfg['cover_mm']['WALL']
assert fy==550 and cover==40
raw=defaultdict(dict)
for x in rows(base/'Sources.csv'):
    if x['layout']!='M6' or not x['path'].endswith('/Native_Wall_Section_Actions.csv') or not x['action'].startswith(('ESM_ULS_','MRSM_ULS_')):continue
    f=out/'Taper17/Cases/M6'/x['path']
    assert sha(f)==x['sha256'] and x['model_sha256']==m['model_sha256'] and x['config_sha256']==m['config_sha256']
    sign='POS' if '_POS_' in x['action'] else 'NEG'
    assert '_'+sign+'_' in x['action']
    for a in rows(f):
        if a['member'] not in flags:continue
        assert a['kind']=='COUPLING_BEAM' and x['action']==a['combination'] and float(a['length_m'])==2
        key=(a['member'],a['cut'],x['grouped'])
        assert sign not in raw[key]
        raw[key][sign]=tuple(float(a[k]) for k in ('P_kN','V_in_kN','M_in_kNm'))
assert len(raw)==len(flags)*2*(8+8),len(raw)
def trial(member):
    s,=[x for x in cfg['coupling_beams'] if x['beam']==member]
    assert (s['floor'],s['depth_m'],s['span_m'],s['thickness_m'],s['fck_MPa'])==(4,1.5,2,.6,45)
    assert s['diagonal_bars']==[10,36] and s['diagonal_angle_deg']==27.1 and s['diagonal_cage_mm']==[132,348]
    line,_,gap=member.split('_')
    low,high=map(float,gap[3:].split('-'))
    near=[]
    seats=[set(),set()]
    for w in cfg['walls']:
        prefix,levels,extent=w['pier'].split('_')
        a,b=map(float,extent[1:].split('-'))
        z0,z1=map(float,levels[1:].split('-'))
        if prefix!=line or z0>=s['z_m']+s['depth_m']+1 or z1<=s['z_m']-1:continue
        if b==low or a==high:
            near.append(w)
            assert w['thickness_mm']==600 and (a,b) in ((6,8),(10,14),(16,18))
            seats[int(a==high)].add((b-a)*1000/(2 if a==10 and b==14 else 1))
    assert seats==[{2000},{2000}]
    barface=max(cover+x['horizontal_bars'][0]+max(x['web_bars'][0],x['end_bars'][-1]) for x in near)
    plate=max(x['plate_mm'] for x in near)
    slot=(s['thickness_m']*1000-plate)/2-barface
    nrow=7
    across=2
    db=32
    pitch=64
    hoop,sp=10,32
    sets=nrow-1
    ang=24.5
    edge=db/2+hoop+2
    width,depth=pitch+2*edge,(nrow-1)*pitch+2*edge
    nominal_clear=(slot-width)/2
    steel=math.pi*db**2/4*nrow*across
    def face(a):
        a=math.radians(a)
        return s['depth_m']*500-s['span_m']*500*math.tan(a)-depth/2/math.cos(a)
    def hoop_check(w,d):
        return max(.18*((w+2*cover)*(d+2*cover)/w/d-1),.05)*sp*w*s['fck_MPa']/fy/(math.pi*hoop**2/4)
    assert min(face(ang+.1)-cover,nominal_clear-db,pitch-2*db,1-hoop_check(width,depth))>=0
    def ratio(t,a=ang,provided=steel):
        P,V,M=map(abs,t)
        a=math.radians(a)
        return (max(V,2*M/s['span_m'])/math.sin(a)+P/math.cos(a))*1000/(1.74*fy*provided)
    results=defaultdict(list)
    for (name,cut,case),pair in raw.items():
        if name!=member:continue
        bound=tuple(max(abs(a),abs(b)) for a,b in zip(pair['POS'],pair['NEG']))
        method=case.split('_')[0]
        for selected,deg,provided in [('original',27.1,s['diagonal_provided_mm2']),('trial',ang,steel),('minus',ang-.1,steel)]:
            results[method+'_'+selected].append((ratio(bound,deg,provided),case,cut))
        if method=='ESM':
            for sign,t in pair.items():
                results['signed'].append((ratio(t),case.replace('_PM_',f'_{sign}_'),cut))
    top={k:max(v) for k,v in results.items()}
    assert math.isclose(top['ESM_original'][0],float(flags[member]['bound_ratio']),rel_tol=1e-10)
    return dict(layout='M6',storey=4,member=member,design='FIXED FORCE TRIAL ONLY',model_sha256=m['model_sha256'],section_sha256=m['sections_sha256'],
        fck_MPa=s['fck_MPa'],fy_model_MPa=fy,original_per_diagonal='10 x 36 mm at 27.1 deg',trial_per_diagonal='14 x 32 mm at 24.5 deg',
        bars_total=2*across*nrow,columns=across,rows=nrow,pitch_mm=pitch,bar_clear_mm=pitch-db,area_each_mm2=steel,
        outer_width_mm=width,outer_depth_mm=depth,trial_hoop_mm=hoop,spacing_mm=sp,overlapping_2x2_sets=sets,
        project_whole_cage_hoop_ratio=hoop_check(width,depth),alternative_square_subgroup_hoop_sensitivity=hoop_check(width,width),
        wall_cover_mm=cover,nominal_projected_cover_mm=face(ang),cover_plus_0p1_mm=face(ang+.1),
        adjacent_piers=' | '.join(x['pier'] for x in near),thickest_plate_mm=plate,wall_rebar_reach_mm=barface,
        nominal_slot_mm=slot,centred_clear_to_plate_and_bars_mm=nominal_clear,spare_each_above_one_bar_mm=nominal_clear-db,
        horizontal_seat_each_end_mm=2000,geometry='2D nominal only. One diagonal per face of centred plate',
        ESM_ULS_original=top['ESM_original'][0],ESM_ULS_trial_bound=top['ESM_trial'][0],ESM_cut=top['ESM_trial'][2],ESM_case=top['ESM_trial'][1],
        ESM_ULS_trial_bound_minus_0p1=top['ESM_minus'][0],ESM_ULS_trial_signed=top['signed'][0],ESM_signed_case=top['signed'][1],ESM_signed_cut=top['signed'][2],
        MRSM_ULS_original=top['MRSM_original'][0],MRSM_ULS_trial_bound=top['MRSM_trial'][0],MRSM_cut=top['MRSM_trial'][2],MRSM_case=top['MRSM_trial'][1],
        MRSM_ULS_trial_bound_minus_0p1=top['MRSM_minus'][0],
        pending='Fe550 stock and anchorage, transverse steel grade and confinement, placement tolerance, 3D interference, plate transfer, cyclic and rerun evidence',
        model_adoption=False)
data=[trial(member) for member in sorted(flags)]
control,=[x for x in rows(base/'ByMethod.csv') if x['layout']=='M6' and x['group']=='Coupling diagonal groups' and x['method']=='MRSM_ULS']
assert max(x['MRSM_ULS_original'] for x in data) <= float(control['peak_use']) + 1.e-10
save('CouplingFit.csv',data)
print('Fixed-force M6 coupling trials',len(data))