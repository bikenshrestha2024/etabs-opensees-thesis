"""Recalculate Taper17 M2 elastic screens from the completed local archive.

Run from the solver checkout with python -B ../outputs/Study23/M2/audit.py.
Requires sibling outputs/Taper17, outputs/Cage17 and outputs/Depth650_4000/MemberChecks.
Reads the completed actions only. No solver, no queue access, no design acceptance.
"""
import os, sys, csv, hashlib, json, gzip, math, types, inspect
from pathlib import Path
from collections import Counter
import psutil

if not __debug__:
    raise RuntimeError('Run with assertions enabled')
sys.dont_write_bytecode = True
for var in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[var] = '1'
if os.name == 'nt':
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)
def guard():
    import time
    for _ in range(30):
        if psutil.virtual_memory().available > 1.55*2**30: return
        time.sleep(3)
    raise RuntimeError('Wait for RAM before retrying')
guard()
here = Path(__file__).resolve().parent
out = here.parents[1]
root = out / 'Taper17'
common = out / 'Depth650_4000' / 'MemberChecks'
sys.path[:0] = [str(Path.cwd()), str(common)]
import check as calc
import methods
import numpy as np
from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.nbc105 import linear_foundation_combinations as lf
from components.model.wall_effective_stiffness import wall_stiffness_factor

assert Path(calc.__file__).resolve() == common / 'check.py'
assert Path(methods.__file__).resolve() == common / 'methods.py'
rd = calc.rd
assert rd.FY == 550. and rd.BRACE_FY == 345.
sha = calc.sha
read = lambda p: json.loads(p.read_bytes())

def one(p,m):
    with p.open(encoding='utf-8-sig',newline='') as f:
        r, = [r for r in csv.DictReader(f) if r['layout'] == m]
    return r

def save(name, rows):
    assert rows or name=="Braces"
    with (here / (name + '.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]) if rows else ['layout', 'brace', 'segment', 'z_m', 'section', 'brace_layout', 'length_m', 'effective_length_m', 'tension_kN', 'compression_kN', 'yield_kN', 'buckling_kN', 'slenderness', 'buckling_alpha', 'reason', 'gross_area_mm2', 'r_mm', 'D_t', 'workpoint_KL_r', 'KL_r_limit', 'workpoint_slenderness_use', 'floor', 'height_m', 'model_E_MPa', 'design_E_MPa', 'model_E_KL_r_limit', 'face_use', 'workpoint_buckling_kN', 'compression_use', 'tension_use', 'use', 'tension_case', 'tension_cut', 'compression_case', 'compression_cut'])
        w.writeheader()
        w.writerows(rows)

def source_rows(case,p,folders,layout,H,C):
    digest = hashlib.sha256()
    for key,folder in sorted(folders.items()):
        frames = folder / (lf.MEMBER_ENVELOPES if key.startswith('MRSM') else lf.MEMBER_ACTIONS)
        wall = folder / lf.WALL_ACTIONS
        receipt = next(z / lf.FOUNDATION_RECEIPT for z in (folder,folder.parent) if (z / lf.FOUNDATION_RECEIPT).is_file())
        card = read(receipt)
        assert card['model_sha256'] == H and card['config_sha256'] == C
        assert card['coupling_beam_basis'] == 'TBI' and card['wall_concrete'] == 'BESIDE_PLATE'
        assert set(card['physical_supports']) == set(PROJECT_PRIMARY_32)
        assert set(card['wall_mesh_points']) == set(map(int,p['supports']))-set(PROJECT_PRIMARY_32)
        files = [frames,wall] + ([folder / lf.CAPACITY_GRAVITY] if key == 'ULS_GRAVITY' else []) + [receipt]
        for path in files:
            h = sha(path)
            digest.update(f'{key} {path.name} {h}\n'.encode())
            sources.append(dict(layout=layout,action=key,grouped=key.replace('_POS_','_PM_').replace('_NEG_','_PM_'),
                path=path.relative_to(case).as_posix(),sha256=h,model_sha256=H,config_sha256=C))
    return digest.hexdigest()

def audit(m):
    case = root / 'Cases' / m
    built = read(root / 'Build' / ('Built'+m+'.json'))
    solved = read(root / 'Build' / ('Solved'+m+'.json'))
    assert all(x['status']=='DONE' for x in solved['jobs']) and len(solved['jobs']) == 13
    model = case / 'OpenSees_Complete_Model_Data_V118.json'
    sec = out / 'Cage17' / m / 'CandidateSections.json.gz'
    d = json.loads(gzip.decompress(sec.read_bytes()))
    p = read(model)
    H,C = sha(model),sha(case/'OpenSees_Complete_Model_Config_V118.json')
    ref = one(root/'Frame/Common/Inputs/Sources.csv',m)
    frame = one(sec.parent/'FrameChecks.csv',m)
    assert H == built['model_sha256'] == d['model_sha256'] == solved['model_sha256'] == ref['model_sha256'] == frame['model_sha256']
    assert C == p['config_sha256'] == built['config'] == d['config_sha256'] == solved['config_sha256'] == ref['config_sha256']
    assert sha(sec) == frame['section_sha256'] and d['layout']==m and d['steel_fy_MPa']==550.
    from components.model.damper_hosts import trial_hosts
    assert m==built['layout']=='M2' and built['FVD']==20 and built['CHS']==0 and built['pairs']==10
    assert int(ref['omitted_damper_hosts'])==20 and int(ref['chs_count'])==0
    settings=read(case/'OpenSees_Complete_Model_Config_V118.json')
    assert settings['outrigger_layout']['variant']==m
    hosts=set(trial_hosts(case,H,C,settings))
    tube_ids={str(f['object']) for f in p['frames'] if f['category']=='BRACE'}
    assert len(tube_ids)==20 and len(hosts)==20 and hosts == tube_ids
    # Source diagonal placeholders survive the export. The replacement legs use their own apex nodes.
    from components.model.damper_hosts import review_path
    plan=read(review_path(case,H))
    assert plan['identity']['model_sha256']==H and plan['identity']['config_sha256']==C
    devices=plan['proposed']
    assert len(devices)==20 and {str(z['source_frame']) for z in devices}==hosts
    assert all(z['parameters']['Cd']==5200 and z['parameters']['alpha']==.4 for z in devices)
    legs=Counter(('FVD',int(z['node_i']),int(z['node_j'])) for z in devices)
    for f in p['frames']:
        if f['category']!='BRACE' or str(f['object']) in hosts:continue
        assert f['brace_layout']=='Inverted V' and f['properties']['round_m']==[.4064,.02]
        lo,hi=sorted(f['nodes'],key=lambda n:p['nodes'][str(n)][2])
        legs['CHS',lo,hi]+=1
    with (root/'Build'/'PairsM2.csv').open(encoding='utf-8-sig',newline='') as fh:
        pairs=list(csv.DictReader(fh))
    assert Counter(z['kind'] for z in pairs)=={'FVD':10}
    assert len({z['apex'] for z in pairs})==10
    for z in pairs:
        assert z['layout']=='M2' and math.isclose(float(z['top_z']),51.8)
        i,j,node=map(int,(z['lower_i'],z['lower_j'],z['apex']))
        left,right,tip=[p['nodes'][str(v)] for v in (i,j,node)]
        assert math.isclose(math.dist(left,right),6.) and math.isclose(left[2],right[2])
        assert math.isclose(tip[2]-left[2],3.8) and all(math.isclose(tip[k],.5*(left[k]+right[k]),abs_tol=1.e-6) for k in (0,1))
        assert math.isclose(math.dist(left,tip),float(z['leg_m']))
        assert sum(f['category']=='BEAM' and node in f['nodes'] for f in p['frames'])==2
        for v in (i,j):legs[z['kind'],v,node]-=1
    assert all(n==0 for n in legs.values())
    folders = rd.design_folders(case,H)
    assert len(folders)==49
    digest = source_rows(case,p,folders,m,H,C)
    assert digest==ref['files_sha256']
    a = rd.Actions(folders)
    a.plates = calc.plate.of_piers(p,H)
    assert len(a.plates)==len(d['walls'])==225 and len(d['coupling_beams'])==100
    assert len(a.names)==25 and len(set(a.names))==25
    assert a.wall_g.shape==a.wall_e.shape==(25,475,2,6)
    assert all(np.isfinite(x).all() for x in (a.wall_g,a.wall_e,a.frame_g,a.frame_e))
    assert {w['pier'] for w in d['walls']} == set(a.plates) == {x['member'] for x in a.walls if x['kind']=='PIER'}
    assert {w['beam'] for w in d['coupling_beams']} == {x['member'] for x in a.walls if x['kind']=='COUPLING_BEAM'}
    assert Counter(w['plate_mm'] for w in d['walls'])=={55.:18,45.:18,36.:189}
    basis=p['wall_flexural_stiffness_basis']
    models.append(dict(layout=m,model_sha256=H,config_sha256=C,sections_sha256=sha(sec),actions_sha256=digest,
        signed_or_bounded_folders=len(folders),action_groups=len(a.names),wall_piers=225,coupling_beams=100,
        braces=built['CHS'],dampers=built['FVD'],beam_cover_mm=d['cover_mm']['BEAM'],column_cover_mm=d['cover_mm']['COLUMN'],
        wall_cover_mm=d['cover_mm']['WALL'],wall_basis=basis,uls_factor=wall_stiffness_factor(basis,'ULS'),
        sls_factor=wall_stiffness_factor(basis,'SLS'),rebar_MPa=rd.FY,plate_brace_MPa=rd.BRACE_FY,approved=False))
    walls={w['pier']:w for w in d['walls']}
    for w in d['walls']:
        L,z,b,t,fc = [w[k] for k in ('length_mm','end_zone_mm','thickness_mm','net_mm','fck_MPa')]
        assert a.plates[w['pier']] == (w['plate_mm'],w['plate_share'])
        assert b==600 and t==b-w['plate_mm'] and fc==45
        floor = calc.level(w['z_m'])+1
        assert w['plate_mm']==(55 if floor<=2 else 45 if floor<=4 else 36)
        rho=w['end_ratio']*b/t
        As=b*(w['web_ratio']*(L-2*z)+2*z*w['end_ratio'])
        # The 1 kN input reads only the material stress limit, independent of demand.
        Vs=rd.rc_wall_shear_design(thickness_mm=t,wall_length_mm=L,fck_mpa=fc,fy_mpa=550.,vertical_ratio=As/(t*L),
            horizontal_spacing_mm=100.,rectangular=True,factored_shear_kn=1.)
        w.update(end_zone_required=True,end_zone_strength_kN=(.4*fc*(1-rho)+.67*550.*rho)*t*z/1e3,
                 vertical_steel_mm2=As,shear_stress_limit_MPa=Vs['maximum_shear_strength_mpa'],
                 plate_shear_kN=calc.plate.elastic_use(w,0.,0.,1.)[0]['plate_shear_kN'])
        piers.append(dict(layout=m,pier=w['pier'],storey=floor,wall_length_mm=L,thickness_mm=b,net_mm=t,
            plate_mm=w['plate_mm'],concrete_MPa=fc,end_zone_mm=z,end_ratio_net=rho,vertical_steel_mm2=As,
            end_zone_strength_kN=w['end_zone_strength_kN'],shear_stress_limit_MPa=w['shear_stress_limit_MPa'],
            plate_shear_kN=w['plate_shear_kN'],ULS_plate_over_RC_N=w['plate_share']['N'],ULS_plate_over_RC_V=w['plate_share']['V'],
            local_L_over_b=L/b,local_geometry='Review coupled line' if L/b<4 else 'Within local 4:1 screen'))
    headers = {x['beam']:x for x in d['coupling_beams']}
    for x in d['coupling_beams']:
        n,db=x['diagonal_bars']
        h=x['diagonal_cage_mm'][1]
        def clear(angle):
            t=math.radians(angle)
            return 500*x['depth_m']-500*x['span_m']*math.tan(t)-h/(2*math.cos(t))
        ang=x['diagonal_angle_deg']
        assert math.isclose(x['diagonal_provided_mm2'],n*rd.rc.bar_area(db))
        coupling.append(dict(layout=m,beam=x['beam'],storey=x['floor'],span_m=x['span_m'],depth_m=x['depth_m'],
            count=n,diameter_mm=db,steel_mm2=x['diagonal_provided_mm2'],angle_deg=ang,projected_cover_mm=clear(ang),
            cover_plus_0p1_deg_mm=clear(ang+.1),anchorage_verified=False))
    cs=calc.wall_cases(m,H,a,d['walls'],d['coupling_beams'],basis)
    br=calc.braces(types.SimpleNamespace(payload=p),a) if built['CHS'] else []
    assert len(br)==built['CHS'] and {x['brace'] for x in br}==tube_ids-hosts
    assert set(rd.member_places(p,a))=={i for i,f in enumerate(p['frames']) if str(f['object']) not in hosts}
    brace_map={x['brace']:x for x in br}
    if br:
        cs+=calc.brace_cases(m,H,a,br)
        for x in br:
            braces.append(dict(layout=m,**{k:v for k,v in x.items() if k!='by_case'}))
    for x in cs:
        g=x['group'].replace('P36','Taper17')
        obj=x['critical']
        plate=g.startswith('Taper17')
        if obj in walls:
            w=walls[obj]
            floor=calc.level(w['z_m'])+1
            size=w['plate_mm']
        elif obj in headers:
            floor,size=headers[obj]['floor'],''
        else:
            floor,size=brace_map[obj]['floor'],''
        score=float(x['peak_use'])
        assert math.isfinite(score) and score>=0 and (score>1)==bool(x['above_one'])
        comparison=plate or x['method']=='ESM_ULS' or x['method'].endswith('_SLS')
        verdict=('Above reference' if score>1 else 'Within reference') if comparison else ('Over screen' if score>1 else 'Within screen')
        rows.append(dict(layout=m,method=x['method'],group=g,peak_use=score,critical=obj,storey=floor,case=x['case'],
            n_members=x['n_members'],above_one=x['above_one'],plate_mm=size,
            basis='Elastic compatibility' if plate else 'ULS ESM comparison' if x['method']=='ESM_ULS' else 'SLS force sensitivity' if comparison else 'Strength screen',
            status=verdict,model_sha256=H))
    assert len(cs)==40+5*bool(br)

if __name__=='__main__':
    rows,models,piers,coupling,braces,sources=[],[],[],[],[],[]
    for name in ('M2',):
        audit(name)
        print(name,'verified',flush=True)
    provenance=[]
    for obj in (calc,methods,rd,rd.rc,calc.plate,lf,rd.rc_wall_shear_design,wall_stiffness_factor,calc.concentric_brace_slenderness):
        file=Path(inspect.getfile(obj)).resolve()
        relative=file.relative_to(out if out in file.parents else Path.cwd())
        provenance.append(dict(module=obj.__name__,path=relative.as_posix(),sha256=sha(file)))
    assumptions=[
        ('Scope','Read-only postprocessing of 49 saved folders per layout, 25 grouped actions. Independent frame forces and NLTHA are separate. No design acceptance.'),
        ('Methods','ESM ULS comparison only. Both SLS groups are member force sensitivities. MRSM earthquake components are bounded independently. Different action peaks need not coincide.'),
        ('RC','Net concrete thickness beside the plate. Original bar areas retained. Use net RC stress limit on 0.8 times net wall area. All end zones checked conservatively for compression.'),
        ('Plate','Elastic compatibility with concrete actions. N and V are plate-to-concrete ratios. Each may exceed unity. Apply ULS/SLS stiffness adjustment per state. No addition of nominal RC and plate strengths.'),
        ('Plate interaction','Plate shear per AISC 341-22 H6-1 project screen. Interaction is an estimate with shear-reduced plastic resistance. Connectors, bracing, cyclic buckling and transfer remain unresolved.'),
        ('Geometry','Check short pier length to thickness separately from the overall coupled wall line. A strength screen cannot clear the geometry review.'),
        ('Coupling','Required diagonal area over supplied per group at Fe550. Cover is a geometric projection only. Check anchorage and congestion separately.'),
        ('Braces','All 20 diagonal placeholders are replaced by FVD legs. Verify the apex and device connections independently. The brace table is intentionally empty.'),
        ('Counts','RC wall method envelope repeats individual RC checks. Never sum these rows to count distinct failures. M2 has no active CHS braces. Its 20 replacement FVD hosts are absent from elastic action sets. This analysis cannot establish device participation or capacity.')]
    for file,data in [('ByMethod',rows),('Models',models),('Piers',piers),('Coupling',coupling),('Braces',braces),
                      ('Sources',sources),('Code',provenance),('Assumptions',[dict(topic=k,description=v) for k,v in assumptions])]:
        save(file,data)
        print(file,len(data))
