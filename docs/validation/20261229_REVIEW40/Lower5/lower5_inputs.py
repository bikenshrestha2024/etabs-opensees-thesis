"""Study 40 M5 lower-five-storey input adapter. Caller supplies Study40/Frames and the engine on sys.path."""
from pathlib import Path
from collections import Counter
def arm_inputs(folder,model_file,model_digest):
    from components.nonlinear_time_history import wall_boundary_mapping as wm,wall_steel_plates as wp
    import frame40 as f
    folder=Path(folder);model_file=Path(model_file)
    assert f.sha(model_file)==model_digest
    g=f.geom(model_file)
    frame=f.read_sections(folder,g)
    check=f.read(folder/'Digest.json')
    assert f.sha(folder/'WallAndHeader.json')==check['WallAndHeader.json']
    rc=f.read(folder/'WallAndHeader.json')
    by_pier={k:v[0] for k,v in wp.of_piers(g,model_digest).items()}
    assert Counter(by_pier.values())=={55.:45,36.:180}
    assert set(by_pier)=={w['pier']for w in rc['walls']} and len(rc['walls'])==225
    for w in rc['walls']:
        t=by_pier[w['pier']]
        assert t==(55 if w['z_m']<20 else 36)
        w.update(plate_mm=t,net_mm=600.-t)
    src=wm.node_derived_pier_layout(g,model_digest)
    ids={i for r in src['piers']for i in r['source_shell_indices']}
    assert ids=={i for i,s in enumerate(g['shells'])if s['properties'].get('steel_plate_m')} and len(ids)==3200
    for i in ids:
        s=g['shells'][i]
        z=[g['nodes'][str(n)][2]for n in s['nodes']]
        assert max(z)<=20.000001 or min(z)>=19.999999
        assert s['properties']['thickness']==.6 and s['properties']['steel_plate_m']==(.055 if max(z)<=20.000001 else .036)
    assert {r['id']for r in src['openings']}=={r['beam']for r in rc['coupling_beams']}
    rc['boundaries']=wm.designed_boundary_manifest(g,model_digest,rc['walls'])
    assert f.sha(model_file)==model_digest
    return frame,rc
