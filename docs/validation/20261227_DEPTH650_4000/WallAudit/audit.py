"""Read-only checks on the seven exports and two installed 0.12 s diagnostics.
Run from the repository root. No solver, runtime hooks or ground-motion files required.
"""
from pathlib import Path
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict

import numpy as np

if not __debug__:
    raise RuntimeError("Enable Python assertions")
D = Path(__file__).resolve().parent
ROOT = D.parent
SMOKE = ROOT / 'Smoke'
# Fixed accepted diagnostics, excluding earlier failed setup attempts.
RUNS = dict(M0='RCM0_1798373823215563800', M2='RCM2_1798373823207516200')
MODEL = 'OpenSees_Complete_Model_Data_V118.json'
CONFIG = 'OpenSees_Complete_Model_Config_V118.json'
Z = [round(4*i-.2*(i >= 13)-.2*(i >= 25), 1) for i in range(26)]
FILES = {}
read = lambda path: json.loads(path.read_bytes())
close = lambda x,y: math.isclose(x,y,abs_tol=1e-9,rel_tol=1e-9)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def retain(path):
    FILES[path.relative_to(ROOT).as_posix()] = digest(path)
    return read(path)


def write(name, rows):
    with (D / name).open('w', encoding='utf8', newline='') as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def geometry(data, common):
    """Recover zones directly from global coordinates, without importing the mapper."""
    piers = {v['pier']: v for v in common['walls']}
    assert len(piers) == len(common['walls']) == 225
    coverage = defaultdict(list)
    areas = defaultdict(float)
    headers, web, ends = {}, {}, set()
    nheader = Counter()
    for index, cell in enumerate(data['shells']):
        if cell['category'] != 'SHEAR WALL':
            continue
        props = cell['properties']
        assert props['material'] == 'M45' and props['thickness'] == .6
        # One micrometre resolution matches the exported pier identity convention.
        points = [tuple(round(v,6) for v in data['nodes'][str(t)]) for t in cell['nodes']]
        a,b,c,d = points
        axis = 0 if close(a[1], b[1]) else 1
        line = a[1-axis]
        assert all(close(v[1-axis],line) for v in points)
        assert close(a[2], b[2]) and close(c[2], d[2]) and d[2] > a[2]
        assert close(a[axis], d[axis]) and close(b[axis], c[axis])
        lo,hi = sorted([a[axis], b[axis]])
        center = (lo+hi)/2
        level = next(i for i in range(1,26) if Z[i-1] <= (a[2]+d[2])/2 < Z[i])
        bot,top = Z[level-1:level+1]
        assert a[2] >= bot-1.e-7 and d[2] <= top+1.e-7
        area = (hi-lo)*(d[2]-a[2])
        # Exported coordinates are rounded independently of shell weights.
        assert math.isclose(area,cell['area'],abs_tol=1e-8)
        if axis == 0:
            assert line in (6.,12.)
            u,v = next((k,j) for k,j in ((6,8),(8,10),(10,14),(14,16),(16,18)) if k<center<j)
            top -= 1.5
            if u in (8,14):
                assert close(a[2],top) and close(c[2],top+1.5) and not props.get('steel_plate_m')
                key = f'X{line:g}_Z{top:g}_gap{u}-{v}'
                assert headers.setdefault(key,str(cell['object'])) == str(cell['object'])
                nheader[key] += 1
                continue
        else:
            assert line in (6.,12.,18.)
            u,v = 6,12
        assert lo>=u-1e-7 and hi<=v+1e-7 and props['steel_plate_m']==.036
        key = f'{"XY"[axis]}{line:g}_Z{bot:g}-{top:g}_X{u}-{v}'
        row = piers[key]
        span = v-u
        assert (row['length_mm'],row['end_zone_mm'],row['thickness_mm'],row['net_mm'],row['plate_mm']) == (1000*span,200*span,600,564,36)
        # No shell straddles an end-zone boundary on this particular mesh.
        left,right = u+.2*span, v-.2*span
        inside = hi <= left+1e-7 or lo >= right-1e-7
        if inside:
            ends.add(index)
        else:
            assert lo>=left-1e-7 and hi<=right+1e-7
        web[index] = key
        coverage[key].append(index)
        areas[key,inside] += area
        areas[key,None] = (Z[level]-bot)*span
    assert len(headers)==len(set(headers.values()))==100 and set(nheader.values())=={2}
    assert set(headers)=={v['beam'] for v in common['coupling_beams']}
    assert len(web)==3200 and len(ends)==1150 and set(coverage)==set(piers)
    assert all(close(areas[k,flag],areas[k,None]*share) for k in coverage for flag,share in [(True,.4),(False,.6)])
    assert close(sum(areas[k,None] for k in coverage),3386.4)
    return piers,coverage,headers,web,ends


def frames(detail, assigned, data):
    rows = {v['section_tag']:v for v in assigned['layouts'] if 'section_tag' in v}
    assert assigned['frame_cores_confined']==dict(BEAM=True,COLUMN=True)
    assert assigned['steel_law'][:2]==['Steel02',550000.]
    seen=set()
    for q in detail['beams']+detail['columns']:
        beam='beam' in q
        if beam:
            diameters=[q[k][1] for k in ('top','bottom','side','side') for _ in range(q[k][0])]
        else:
            diameters=[v[2] for v in q['section_bar_centres_mm']]
        for i in q['segments'] if beam else [q['segment']]:
            assert i not in seen
            seen.add(i)
            obj=data['frames'][i]
            installed=rows[assigned['frame_section'][str(i)]]
            assert installed['kind']==obj['category']==('BEAM' if beam else 'COLUMN')
            assert str(q['beam' if beam else 'column'])==str(obj['object'])
            assert installed['fck_MPa']==45 and installed['core_confined']
            assert installed['core_law'][0]=='Concrete04' and installed['cover_law'][0]=='Concrete01'
            for k in ('width','depth'):
                assert close(installed[k+'_mm'],1000*obj['physical_'+k+'_m'])
            for k in ('hoop_mm','spacing_mm'):
                assert close(installed[k],q['hoops'][k])
            assert installed['bars']==len(diameters)
            assert close(installed['steel_ratio']*installed['width_mm']*installed['depth_mm'],
                         sum(math.pi*d*d/4 for d in diameters))
    assert seen=={i for i,f in enumerate(data['frames']) if f['category'] in ('BEAM','COLUMN')}
    assert len(seen)==len(assigned['frame_section'])==3750


def responses(xy,index):
    """Check raw native recorders, including the force/strain slope in elastic plate shear."""
    series={v['file']:v for v in index['native']}
    def peaks(stem,kind,nchannels,native_request):
        name=stem+'.out'
        row=series[name]
        assert row['tags']==index['shell_elements'][kind] and row['request']==native_request
        assert len(row['channels'])==nchannels
        path=xy/name
        FILES[path.relative_to(ROOT).as_posix()]=digest(path)
        x=np.loadtxt(path)
        assert x.shape==(3,3200*nchannels) and np.isfinite(x).all()
        assert np.all(x[0]<=x[1]) and np.allclose(x[2],np.max(np.abs(x[:2]),axis=0),rtol=1e-6,atol=1e-14)
        return x.reshape(3,3200,nchannels)
    n=peaks('Wall_Plate_Peak_Force_Per_Metre','steel_plate',32,['stresses'])[...,2::8]
    gamma=peaks('Wall_Plate_Peak_Strain','steel_plate',32,['strains'])[...,2::8]
    shear_modulus=200e6/(2*1.3)
    measured=1000*n[np.abs(gamma)>1e-8]/(shear_modulus*gamma[np.abs(gamma)>1e-8])
    assert np.allclose(measured,36.,rtol=1e-6,atol=1e-7)
    residual=np.max(np.abs(n-.036*shear_modulus*gamma))
    assert residual<1.e-4 and np.all(np.max(abs(gamma),axis=(0,2))>1e-8)
    err=stress=0.
    for channel,label in enumerate(('First','2','3','4','Last'),1):
        request=['RCPanel',channel]
        panel=lambda item,nc,code:peaks(f'Wall_Peak_{label}_Panel_{item}_5','wall',nc,request+[code])
        strain=panel('Strain',3,'panel_strain')
        for j,direction in enumerate(('X','Y')):
            steel=panel('Steel'+direction,2,'strain_stress_steel'+direction)
            err=max(err,np.max(abs(steel[...,0]-strain[...,j])))
            stress=max(stress,np.max(abs(steel[...,1]))/1e3)
    assert err<1e-10 and 0<stress<550
    return dict(shear_observations=n.size,nonzero_observations=measured.size,thickness_min_mm=measured.min(),
                thickness_max_mm=measured.max(),plate_error_kN_m=residual,max_panel_steel_strain_difference=err,
                max_abs_wall_bar_stress_MPa=stress)


def installation(name, model, cfg, data, common, geo):
    piers,coverage,headers,web,ends=geo
    run=SMOKE/RUNS[name]
    base=run/'NONLINEAR_RC'
    xy=base/'XY'
    info=retain(run/'Evidence.json')
    settings=retain(run/'Nonlinear_RC_Config.json')
    bars=retain(run/'Reinforcement_Design.json')
    zones=retain(run/'Wall_Boundary_Zones.json')
    assigned=retain(xy/'Designed_Reinforcement_In_Model.json')
    index=retain(xy/'Full_Recorder_Index.json')
    native=retain(xy/'Nonlinear_Member_Inventory.json')
    assigned_map=retain(xy/'Research_Material_Assignment_V161.json')['wall_boundary_mapping']
    gate=retain(xy/'Accepted_History_Completion_Gate.json')
    targets=retain(xy/'Wall_Coupling_Targets.json')
    geometry_report=retain(base/'NLTHA_Wall_Geometry_Preflight.json')
    assert len(geometry_report['panels'])==3400 and all(t['status']=='GEOMETRY_SCREEN_PASSED' and not t['errors'] for t in geometry_report['panels'])
    assert info['plan']['event']=='Northridge' and info['orientation']=='XY' and info['approved'] is False
    assert info['requested_s']==gate['achieved_time_s']==.12 and not gate['full_record_completed']
    assert gate['accepted_states']==index['samples']==49 and not index['unavailable_responses'] and not index['unread_elements']
    assert info['model_sha256']==bars['model_sha256']==zones['model_sha256']==digest(base/'isolated_model'/MODEL)==model
    assert info['config_sha256']==bars['config_sha256']==digest(base/'isolated_model'/CONFIG)==cfg
    assert digest(run/'Wall_Boundary_Zones.json')==assigned_map['manifest_sha256']==settings['expected_boundary_sha256']
    assert digest(run/'Reinforcement_Design.json')==info['bar_sha256']==assigned['design_sha256']==settings['expected_reinforcement_sha256']
    assert digest(xy/'Designed_Reinforcement_In_Model.json')==digest(base/'isolated_model/Designed_Reinforcement_In_Model.json')
    assert digest(run/'Coupling_Beam_Strength.json')==settings['coupling_beam_demand_sha256']
    for f,want in bars['mapped_from'].items():
        assert digest(ROOT/Path(f.replace(chr(92),'/')))==want
    assert bars['walls']==common['walls'] and bars['coupling_beams']==common['coupling_beams']
    assert assigned['steel_fy_MPa']==bars['steel_fy_MPa']==550
    frames(bars,assigned,data)
    members={v['category']:v for v in native['members']}
    assert members['WALL']['types']=={'E_SFI_MVLEM3d':3200} and native['other_elements']['ASDShellQ4']==3200
    assert members['COUPLING BEAM']['types']=={'ZeroLength':100}
    assert members['COLUMN']['types']=={'ForceBeamColumn3d':450} and members['BEAM']['types']=={'ForceBeamColumn3d':3300}
    assert not native['problems']
    assert set(headers.values())==set(targets['hinges'])
    hingemap={q['beam']:q for q in retain(xy/'Wall_Coupling_Checks.json')['coupling_beams']}
    assert len(hingemap)==100 and set(hingemap)==set(targets['hinges'])
    for r in bars['coupling_beams']:
        count,diam=r['diagonal_bars']
        strength=2*count*math.pi*diam**2/4*.550*math.sin(math.radians(r['diagonal_angle_deg']))
        assert close(strength,hingemap[headers[r['beam']]]['capacity_kN'])
    assert {v['id']:set(v['source_shell_indices']) for v in zones['pier_coverage']}=={k:set(v) for k,v in coverage.items()}
    assert len(zones['panels'])==len(ends) and {p['shell_index'] for p in zones['panels']}==ends
    assert set(map(int,assigned_map['mapped_panels']))==ends
    assert {int(t):v for t,v in assigned['wall_plate_m_by_shell'].items()}==dict.fromkeys(web,.036)
    tags={int(k):v for k,v in index['wall_shell_tags'].items()}
    assert set(tags)==set(web) and set(tags.values())==set(index['shell_elements']['wall'])
    assert sorted(index['shell_elements']['steel_plate'])==sorted(8000000+i for i in web)
    assert {i for i,t,ids in targets['walls']}==set(web)
    for i,t,ids in targets['walls']:
        points=data['shells'][i]['nodes']
        assert t==tags[i] and ids==[points[0],points[1],points[3],points[2]]
    props={q['panel_tag']:q for q in assigned['layouts'] if 'panel_tag' in q}
    steel_error=0.
    for i,key in web.items():
        r=piers[key]
        tag,end=assigned['wall_panels_by_shell'][str(i)]
        assert props[tag]['kind']=='WALL_WEB' and props[end]['kind']=='WALL_END_ZONE'
        assert 330000<=tag<331000 and 330000<=end<331000
        assert assigned['wall_edge_panels_by_shell'][str(i)]==[end if i in ends else tag]*2
        if i in ends:
            m=assigned_map['mapped_panels'][str(i)]
            assert m['regions']==['BOUNDARY']*5 and close(sum(m['widths_m']),m['width_m'])
            assert m['nodes']==data['shells'][i]['nodes']
        for t,rho in [(tag,r['web_ratio']),(end,r['end_ratio'] if r['end_bars'] else r['web_ratio'])]:
            steel_error=max(steel_error,abs(props[t]['vertical_ratio']-rho*600/564),
                            abs(props[t]['horizontal_ratio']-r['horizontal_ratio']*600/564))
    assert steel_error<1e-10
    assert assigned['pier_ends_confined_beyond_the_design']==sum(not q['end_bars'] for q in bars['walls'])
    cuts=retain(xy/'Wall_Pier_Section_Forces.json')['cuts']
    assert len(cuts)==375 and {q['pier'] for q in cuts}==set(piers)
    return dict(layout=name,run=run.name,accepted_s=gate['achieved_time_s'],states=index['samples'],
                RC_segments=assigned['frame_elements'],CB_hinges=len(hingemap),ESFI_walls=len(web),
                P36_shells=len(tags),FSAM_end_shells=len(ends),FSAM_web_shells=len(web)-len(ends),
                added_end_confinement=assigned['pier_ends_confined_beyond_the_design'],ratio_error=steel_error,
                peak_P36_cut_shear_kN=max(abs(q)for v in cuts for q in v['plate_shear_kN']),
                **responses(xy,index),runner_sha256=info['source_version'],adapter_sha256=info['section_adapter_sha256'],
                solver_sha256=info['solver_source_sha256'],boundary_sha256=assigned_map['manifest_sha256'],
                design_sha256=assigned['design_sha256'],model_sha256=model)


def main():
    common=retain(ROOT/'MemberChecks/Common.json')
    inputs,diagnostics=[],[]
    for name in [f'M{i}'for i in range(7)]:
        case=ROOT/'Cases'/name
        cfg,model=digest(case/CONFIG),digest(case/MODEL)
        data=read(case/MODEL)
        assert (ROOT/'Done'/name).read_text().strip()==model==common['model_hashes'][name]
        assert data['config_sha256']==cfg and read(case/CONFIG)['member_scope']['study']==ROOT.name
        geo=geometry(data,common)
        piers,coverage,headers,web,ends=geo
        area=lambda keys:math.fsum(data['shells'][i]['area']for i in keys)
        inputs.append(dict(layout=name,piers=len(piers),openings=len(headers),parent_shells=len(web),
            end_shells=len(ends),total_area_m2=round(area(web),6),end_area_m2=round(area(ends),6),
            installed_verification=name in RUNS,model_sha256=model,config_sha256=cfg))
        if name in RUNS:
            diagnostics.append(installation(name,model,cfg,data,common,geo))
        del data
        print(name,'input and installed evidence' if name in RUNS else 'input geometry',flush=True)
    write('InputMaps.csv',inputs)
    write('Installed.csv',diagnostics)
    write('Artifacts.csv',[dict(file=k,sha256=v)for k,v in sorted(FILES.items())])
    sources=['model/assembly.py']+['nonlinear_time_history/'+name+'.py' for name in
            ('wall_boundary_mapping','designed_reinforcement','damped_outrigger','member_states',
             'wall_steel_plates','full_recorders','building_exploratory')]
    write('ReviewSources.csv',[dict(component=name,review_sha256=digest(Path('components')/name))
                               for name in sources])
    write('SHA256.csv',[dict(file=f,sha256=digest(D/f)) for f in
          ('audit.py','README.md','Artifacts.csv','InputMaps.csv','Installed.csv','ReviewSources.csv')])


if __name__=='__main__':
    main()
