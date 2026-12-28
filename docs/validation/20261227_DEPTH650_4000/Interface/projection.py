"""In-memory split wall projection. Geometry and recorder check only. No ETABS or saved model writes.
[REF components/model/elastic_wall_edges.py, components/nonlinear_time_history/wall_boundary_mapping.py]
"""
from collections import defaultdict
import math
import json
import check as a
from components.nonlinear_time_history import wall_boundary_mapping as wb
from components.nonlinear_time_history.wall_coupling_checks import shell_tags
from components.nonlinear_time_history.wall_steel_plates import TAG_BASE, PART, PROPERTY
from components.model.input_identity import geometry_sha256
if not __debug__: raise RuntimeError('Assertions required.')

def _project(m,p,key):
    """Keep source index on the lower child. Append upper children. Preserve source ownership separately."""
    assert p['geometry_sha256']==geometry_sha256(m)
    first=a.FRAME_SOLVER_TAG_BASE+len(m['frames'])
    source=wb.node_derived_pier_layout(m,key)
    original=wb.nbc_boundary_manifest(m,key)
    for pier in source['piers']:
        length=math.dist(pier['start_xy_m'],pier['end_xy_m'])
        from components.nbc105.annex_a_rc_detailing import rc_wall_boundary_length_mm
        end=rc_wall_boundary_length_mm(length*1.e3)/1.e3
        pier.update(start_boundary_m=end,end_boundary_m=end,source='0.2 times each solid pier length, subject to schedule verification')
    assert not (m['nodes'].keys() & p['new_nodes'].keys())
    view=dict(m,nodes=m['nodes']|p['new_nodes'],shells=list(m['shells']))
    parent={i:i for i,s in enumerate(m['shells']) if s['properties'].get(PROPERTY)}
    tags={i:first+i for i in parent}
    children={}
    lower=set()
    transfer={}
    for row in p['splits']:
        i=row['parent']-first
        old=m['shells'][i]
        assert i in parent and i not in lower and old['nodes']==row['parent_nodes']
        lower.add(i)
        j=len(view['shells'])
        children[i]=j
        parent[j]=i
        (tag1,lo),(tag2,hi)=row['children']
        assert tag1==tags[i] and lo[:2]+hi[2:]==old['nodes'] and lo[2:]==hi[1::-1]
        tags[j]=tag2
        for k,nodes in ((i,lo),(j,hi)):
            points=[view['nodes'][str(n)] for n in nodes]
            area=math.dist(points[0],points[1])*math.dist(points[0],points[3])
            child=dict(old,nodes=nodes,area=area)
            if k==i: view['shells'][i]=child
            else: view['shells'].append(child)
            g=wb.wall_panel_geometry(view,k)
            height=m['nodes'][str(old['nodes'][2])][2]-m['nodes'][str(old['nodes'][0])][2]
            assert round(height,6) in (3.8,4.) and math.isclose(g['height_m'],height-1.5 if k==i else 1.5)
        assert math.isclose(sum(view['shells'][k]['area'] for k in (i,j)),old['area'],abs_tol=1.e-7)
    # The source association is explicit. Native tags follow reviewed plan tags, not
    # sequential new IDs that could overlap the reserved corner links.
    for pier in source['piers']:
        ids=list(pier['source_shell_indices'])
        pier['source_shell_indices']+= [children[i] for i in ids if i in children]
        transfer.update({i:pier['id'] for i in pier['source_shell_indices']})
    assert set(transfer)==set(tags) and len(tags)==3400
    assert sum(len(r['source_shell_indices']) for r in source['piers'])==3400
    view_key=a._hash(dict(model=key,plan=a._hash(p),geometry=geometry_sha256(view),parent_by_shell=parent))
    # This derived-view digest serves only the in-memory demonstration.
    source['model_sha256']=view_key
    remap=wb.derive_pier_manifest(view,view_key,source)
    orig={q['shell_index']:q['boundary_intervals_m'] for q in original['panels']}
    actual={q['shell_index']:q['boundary_intervals_m'] for q in remap['panels']}
    for i,j in parent.items():
        intervals=actual.get(i,[])
        seed=orig.get(j,[])
        assert len(seed)==len(intervals)
        for s,t in zip(seed,intervals):
            assert max(abs(x-y) for x,y in zip(s,t))<1.e-8
    original_coverage={q['id']:q['mapped_boundary_area_m2'] for q in original['pier_coverage']}
    for q in remap['pier_coverage']:
        assert math.isclose(q['mapped_boundary_area_m2'],original_coverage[q['id']],abs_tol=1.e-7)
        assert all(transfer[k]==q['id'] for k in q['source_shell_indices'])
    element_map=defaultdict(list)
    for i,t in sorted(tags.items()):
        element_map['AREA:'+str(view['shells'][i]['object'])].append(t)
    assert shell_tags(view,element_map)==tags
    # Recorders need the virtual index j on the plate too. TAG_BASE+PART+i belongs
    # to the old expanded elastic convention and would omit upper-child plate forces.
    plate_tags={i:TAG_BASE+i for i in tags}
    assert set(tags)=={t-TAG_BASE for t in plate_tags.values()}
    assert max(tags)<PART
    links={r['tag'] for r in p['connectors']}
    sets=[set(tags.values()),set(plate_tags.values()),links,set(range(a.FRAME_SOLVER_TAG_BASE,first))]
    assert len(set.union(*sets))==sum(map(len,sets))
    assert all(v is m[k] for k,v in view.items() if k not in ('nodes','shells'))
    assert not any(str(n) in p['new_nodes'] for n in m['nodal_mass'])
    assert len(links)==1200
    nominal_collisions=len(links & {first+j for j in children.values()})
    summary=dict(view_sha256=view_key,original_piers=len(source['piers']),projected_shells=len(tags),
                 projected_plates=len(plate_tags),projected_link_tags=len(links),
                 area_m2=round(sum(view['shells'][k]['area'] for k in tags),6),
                 parent_mapped=len(orig),projected_mapped=len(actual),
                 end_area_m2=round(sum(original_coverage.values()),6),
                 omitted_by_unmodified_shell_tags=len(tags)-len(shell_tags(m,element_map)),
                 extra_piers_if_redetected=len(wb.node_derived_pier_layout(view,view_key)['piers'])-len(source['piers']),
                 collisions_if_children_sequential=nominal_collisions)
    assert len(children)==200 and len(tags)==len(plate_tags)==3400
    assert summary['area_m2']==3386.4 and summary['end_area_m2']==1354.56
    return summary,children,tags,transfer

if __name__=='__main__':
    rows=[]
    for k in range(7):
        info,_,(m,c,p,case)=a._read(k)
        summary,children,tags,owner=_project(m,p,info['data_sha256'])
        rows.append(dict(case=info['case'],data_sha256=info['data_sha256'],plan_sha256=info['plan_sha256'],**summary))
        if k==0: print(summary,flush=True)
    a._write('Projection.csv',rows)
    print('Seven in-memory projections checked. The assembled domains and model files are unchanged.')
