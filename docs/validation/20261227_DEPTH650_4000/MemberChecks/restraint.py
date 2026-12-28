"""Check full D+L chord response against local plates with the actual centreline dimensions.
Also report an unadopted three-edge reinforcement sensitivity. The stiffness cases are never fitted.
"""
import json, math
import check as c
from floors import plate,three_edges

def compare(name):
    d=c.HERE/name;root=c.ROOT/'Cases'/name
    r,=c.read(d/'Summary.csv')
    digest=r['model_sha256']
    assert digest==c.sha(root/c.layouts.MODEL)==(c.ROOT/'Done'/name).read_text().strip()
    assert c.sha(d/'Sources.csv')==r['sources_sha256']
    assert {x['config_sha256'] for x in c.read(d/'Sources.csv')}=={c.sha(root/c.layouts.CONFIG)}
    cfg=json.loads((root/c.layouts.CONFIG).read_bytes())
    assert cfg['slab_bending_factor']==.25 and cfg['slab_bending_factor_sls']==.35
    assert c.sha(d/'Supports.csv')==r['Supports_sha256']and c.sha(d/'Slabs.csv')==r['Slabs_sha256']
    panels=[v for v in c.read(d/'Supports.csv') if v['n_supports']=='3']
    loads={v['slab']:v for v in c.read(d/'Slabs.csv')}
    assert len(panels)==50 and len(loads)==350
    out=[];trials=[]
    for group in ['OCCUPIED','ROOF']:
        subset=[v for v in panels if v['support_review']==group]
        assert len(subset)==(48 if group=='OCCUPIED' else 2)
        (D,L),={(round(float(loads[v['slab']]['dead_kN_m2']),7),round(float(loads[v['slab']]['live_kN_m2']),7))for v in subset}
        assert math.isclose(D-3.,.14*24.992618,abs_tol=1e-6)
        EI=5000*math.sqrt(45.)*1000*140**3/12*.25/(1-.2**2)
        limits={}
        for label,edges in [('hinged',(0,1,1,1)),('y_held',(0,1,2,2)),('held',(0,2,2,2))]:
            limits[label+'_DL_mm']=plate(4.,6.,edges,13)['sag']*(D+L)*1e12/EI
        vals=[float(v['gravity_edge_sag_mm'])for v in subset]
        out.append(dict(layout=name,group=group,panels=len(subset),load_DL_kPa=D+L,
            sampled_min_DL_mm=min(vals),sampled_max_DL_mm=max(vals),
            max_relative_end_rotation_rad=max(abs(float(v[k]))for v in subset for k in ('rx_low_minus_chord_rad','rx_high_minus_chord_rad')),
            **limits,model_sha256=digest))
        for item in three_edges(D,L,D-3.,alternate=True):
            info=item.copy()
            info['outer_area_mm2_m']=info.pop('area_per_face_per_axis_mm2_m')
            info['outer_pitch_mm']=info.pop('pitch_mm')
            trials.append(dict(layout=name,group=group,model_sha256=digest,**info))
    return out,trials

def compile_screens():
    out=[];options=[]
    for name in c.BATCH:
        rows,trials=compare(name)
        out+=rows;options+=trials
    assert len(out)==14 and len(options)==112
    c.write(c.HERE/'Restraint.csv',out)
    c.write(c.HERE/'EdgeAlternative.csv',options)
    return out,options

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    compile_screens()
