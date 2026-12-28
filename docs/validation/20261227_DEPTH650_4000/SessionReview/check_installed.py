"""Compare each active or completed installation to the bar schedule and independent wall geometry.
Run beside review_session.py after it has produced the review directory.
"""
import argparse
from pathlib import Path
import sys
from review_session import load, rows, digest, write, check

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'WallAudit'))
from audit import geometry, frames, close


def inspect(job, study, common):
    with Path(job['log']).open('rb') as f:
        root, = [Path(s[9:].strip()) for s in f.read(50000).decode('utf8','replace').splitlines()
                 if s.startswith('[OUTPUT] ')]
    name=job['layout']
    check(root.resolve().is_relative_to((study/'Cases'/name).resolve()), 'wrong directory')
    xy=root/'NONLINEAR_RC'/job['direction']
    modelpath=study/'Cases'/name/'OpenSees_Complete_Model_Data_V118.json'
    assert digest(modelpath)==job['model_sha256']==common['model_hashes'][name]
    data=load(modelpath)
    piers,coverage,headers,web,ends=geometry(data,common)
    bars=load(root/'Reinforcement_Design.json')
    zones=load(root/'Wall_Boundary_Zones.json')
    assigned=load(xy/'Designed_Reinforcement_In_Model.json')
    index=load(xy/'Full_Recorder_Index.json')
    native=load(xy/'Nonlinear_Member_Inventory.json')
    targets=load(xy/'Wall_Coupling_Targets.json')
    assigned_map=load(xy/'Research_Material_Assignment_V161.json')['wall_boundary_mapping']
    assert digest(root/'Reinforcement_Design.json')==assigned['design_sha256']
    assert bars['walls']==common['walls'] and bars['coupling_beams']==common['coupling_beams']
    frames(bars,assigned,data)
    members={v['category']:v for v in native['members']}
    assert members['WALL']['types']=={'E_SFI_MVLEM3d':3200} and native['other_elements']['ASDShellQ4']==3200
    assert members['COUPLING BEAM']['types']=={'ZeroLength':100} and set(headers.values())==set(targets['hinges'])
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
        assert assigned['wall_edge_panels_by_shell'][str(i)]==[end if i in ends else tag]*2
        if i in ends:
            m=assigned_map['mapped_panels'][str(i)]
            assert m['regions']==['BOUNDARY']*5 and close(sum(m['widths_m']),m['width_m'])
            assert m['nodes']==data['shells'][i]['nodes']
        for t,rho in [(tag,r['web_ratio']),(end,r['end_ratio'] if r['end_bars'] else r['web_ratio'])]:
            steel_error=max(steel_error,abs(props[t]['vertical_ratio']-rho*600/564),
                            abs(props[t]['horizontal_ratio']-r['horizontal_ratio']*600/564))
    assert steel_error<1e-10
    extra=sum(not q['end_bars'] for q in bars['walls'])
    assert assigned['pier_ends_confined_beyond_the_design']==extra
    return dict(layout=name,event=job['pair'],axis=job['direction'],part=job['part'],frame_sections_verified=len(assigned['frame_section']),
                plate_shells=len(tags),end_panels=len(ends),hinges=len(targets['hinges']),
                max_steel_ratio_error=steel_error,piers_confined_beyond_design=extra,project_verified=zones['project_verified'])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    cli=argparse.ArgumentParser()
    cli.add_argument('--study',type=Path,required=True)
    cli.add_argument('--review',type=Path,required=True)
    args=cli.parse_args()
    study=args.study.resolve()
    sys.path.insert(0,str(study/'Build'))
    import queue_pace
    common=load(study/'MemberChecks/Common.json')
    _,_,jobs=queue_pace.merged(study/'Cases/Nonlinear_Queue',{queue_pace.key(r):r for r in rows(study/'Build/QuickChecks.csv')})
    selected={(r['layout'],r['event'],r['axis'],int(r['part'])) for r in rows(args.review/'RecorderAudit.csv')}
    results=[inspect(j,study,common) for j in jobs if queue_pace.key(j) in selected]
    assert len(results)==len(selected)
    write(args.review/'Installed.csv',results)
    print('Verified',len(results),'installations')
