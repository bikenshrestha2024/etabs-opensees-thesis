"""Two local 3.8 m truss-level geometry comparisons using the actual M0 sections.
The translated cut restraints are artificial. Do not use these as tower demands.
"""
import csv, json, math
import check as a

def cut_input(inp,level):
    assert level in (13,25)
    m,c,p,case=inp
    assert case.name=='M0'
    z0,z1=a.LEVELS[level-2:level]
    x=a._nodes(m)
    assert math.isclose(z1-z0,3.8)
    def members(key):
        return {i:q for i,q in enumerate(m[key]) if z0<max(x[t][2] for t in q['nodes'])<=z1}
    f,s=members('frames'),members('shells')
    nodes=sorted({i for q in (*f.values(),*s.values()) for i in q['nodes']})
    assert len(f)==150 and len(s)==416 and min(x[i][2] for i in nodes)==z0
    assert a.Counter(q['category'] for q in f.values())=={'COLUMN':18,'BEAM':132}
    deep={q['object'] for q in f.values() if q['category']=='BEAM' and q['physical_depth_m']==1.15}
    assert len(deep)==(10 if level==13 else 0)
    # Artificial restraints at the section cut, matching only the plan coordinates
    # and six DOF flags of the project supports. No support tags are added to m.
    bottom={i for i in nodes if x[i][2]==z0}
    lookup={tuple(x[i][:2]):i for i in bottom}
    assert len(lookup)==len(bottom)==97
    supports={lookup[tuple(x[i][:2])]:v for i,v in a._base(m).items()}
    assert len(supports)==32 and not supports.keys() & a._base(m).keys()
    patch=dict(p,new_nodes={k:v for k,v in p['new_nodes'].items() if z0<v[2]<z1},
               splits=[r for r in p['splits'] if x[r['parent_nodes'][2]][2]==z1],
               connectors=[r for r in p['connectors'] if z0<x[r['nodes'][0]][2]<=z1])
    assert len(patch['splits'])==8 and len(patch['connectors'])==48 and len(patch['new_nodes'])==7
    assert set(t for q in patch['connectors'] for t in q['nodes'])<=set(nodes)
    assert set(m['diaphragms'][level-1]['slave_node_tags'])<=set(nodes)
    headers=a.cb.lintel_beam_hinge_plan(m,'TBI',with_demand=False,model_dir=case,limit_state='ULS',support_case='PHYSICAL_32')
    h={k:v for k,v in headers.items() if v['z_top']==z1}
    assert len(h)==4 and all(v['depth_m']==1.5 and v['fy_mpa']==550 for v in h.values())
    return (m,c,x,nodes,f,s,patch,h,a.torsion_trial(c,m)),dict(level=level,z=z0,restraints=supports)

def run():
    rec,_,inp=a._read(0)
    rows=[]
    for level in (13,25):
        ctx,cut=cut_input(inp,level)
        for d in 'XY':
            comparison=[]
            for variant in ('Edges','Parent'):
                r,pier,sup,beam=a._solve(ctx,variant,d,cut=cut)
                assert len(sup)==32 and len(beam)==4
                assert r['K']>0. and max(r['support_vs_load_rel'],r['cut_vs_support_rel'])<1.e-8
                assert max(r[k] for k in ('force_error_kN','cut_error_force_kN','worst_base_dof_kN_or_kNm','free_node_error_kN'))<1.e-5
                assert max(r[k] for k in ('moment_error_kNm','cut_error_moment_kNm'))<1.e-4
                assert abs(r['wall_cut']+r['column_cut']+r['link_cut']-1000.)<1.e-5
                comparison.append((r,pier))
            (e,u),(p,v)=comparison
            assert set(u)==set(v) and e['slab_gap_mm']<p['slab_gap_mm']
            peak=max(u,key=lambda i:abs(v[i]-u[i]))
            row=dict(level=level,base_m=cut['z'],top_m=a.LEVELS[level-1],load=d,force_kN=1000.,
                     K_edges_kN_m=e['K'],K_parent_kN_m=p['K'],change_pct=100.*(p['K']/e['K']-1.),
                     peak_object=peak,edges_kN=u[peak],parent_kN=v[peak],difference_kN=v[peak]-u[peak],
                     wall_edges_kN=e['wall_cut'],wall_parent_kN=p['wall_cut'],
                     P36_edges_kN=e['plate_cut'],P36_parent_kN=p['plate_cut'],
                     peak_coupling_edges_kN=e['peak_cb_kN'],peak_coupling_parent_kN=p['peak_cb_kN'],
                     corner_edges_mm=e['corner_gap_mm'],corner_parent_mm=p['corner_gap_mm'],
                     central_edges_mm=e['central_gap_mm'],central_parent_mm=p['central_gap_mm'],
                     slab_edges_mm=e['slab_gap_mm'],slab_parent_mm=p['slab_gap_mm'],
                     support_error=max(r['support_vs_load_rel'] for r in (e,p)),
                     cut_error=max(r['cut_vs_support_rel'] for r in (e,p)),
                     model_sha256=rec['data_sha256'],plan_sha256=rec['plan_sha256'])
            rows.append(row)
            print(level,d,row['change_pct'],peak,row['difference_kN'],flush=True)
    a.op.wipe()
    a._write('ShortStoreys.csv',rows)
    data=dict(name='M0',test='Isolated segments with artificial cut restraints',model_sha256=rec['data_sha256'],
        history_gate='HOLD',files={file:a._sha(a.D/file) for file in ('upper.py','check.py','ShortStoreys.csv')})
    (a.D/'ShortStoreys.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
    table='\n'.join(f"| {r['level']} | {r['load']} | {r['K_edges_kN_m']/1.e6:.4f} | {r['K_parent_kN_m']/1.e6:.4f} | "
          f"{r['change_pct']:+.3f}% | {r['peak_object']} | {r['edges_kN']:.2f} | {r['parent_kN']:.2f} |" for r in rows)
    worst=max(max(r['support_error'],r['cut_error']) for r in rows)
    note=f"""# Shortened storeys at the outrigger and cap

**The two 3.80 m storeys remain sensitive to wall connectivity.** Eight isolated elastic solves use the brace-free M0 model. They test the local geometry and preserve the differences in beam sections between levels 13 and 25. They cannot establish truss reactions, member capacity or building drift.

| Upper level | Load | Edges GN/m | Parent GN/m | Change | Wall object with largest absolute shift | Edges kN | Parent kN |
|---|---|---:|---:|---:|---|---:|---:|
{table}

Each specimen retains the actual 18 columns, 132 beam segments, 280 floor panels, four coupling beams and upper diaphragm. Level 13 has ten 1,150 mm deep frame beams. Level 25 has none. Both use a 1,500 mm coupling beam depth. The Edges mesh applies 48 translation links and eight splits at 2.30 m above the cut. Parent keeps the unsplit panels and omits these links. Both use the same elastic laws as the [first-storey comparison](README.md). All eight cases start from zero load.

The base of each specimen is a section cut at level 12 (48.0 m) or 24 (95.8 m). The diagnostic fixes only the 32 unique nodes matching the plan positions and restraint flags of the physical foundation supports. These are artificial cut restraints. The tower still has its original foundations. Each top diaphragm receives a separate 1,000 kN force in X or Y. The largest relative support-to-load or cut-to-support residual was {worst:.3g}. The signed object forces include the P36 web.

[Forces, gaps and checks](ShortStoreys.csv) and [source identity](ShortStoreys.json). Reproduce with the project Python environment and `python -B ../outputs/Depth650_4000/Interface/upper.py` from the repository root.
"""
    (a.D/'ShortStoreys.md').write_text(note,encoding='utf8')
if __name__=='__main__':
    run()
