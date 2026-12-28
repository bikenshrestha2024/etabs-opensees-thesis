"""Check the two end-zone maps. --schedule adds isolated static wall probes for verified common bars only."""
import argparse
import csv
import math
import json
import runpy
import check as audit
from components.nonlinear_time_history import wall_boundary_mapping as wb
from components.nonlinear_time_history.designed_reinforcement import DesignedModel
from components.nbc105 import reinforcement_design as design
from components.nonlinear_time_history import wall_steel_plates as steel

D,BASE,op=audit.D,audit.BASE,audit.op
if not __debug__: raise RuntimeError("Assertions required.")
def _geometry():
    runpy.run_path(str(D/'verify.py'))
    record,_,inp=audit._read(0)
    m,c,plan,case=inp
    key=record['data_sha256']
    ctx=audit._first_storey(inp)
    assert c.get('wall_macro_fibers',5)==5
    derived=wb.node_derived_manifest(m,key)
    aligned=wb.nbc_boundary_manifest(m,key)
    layout=wb.node_derived_pier_layout(m,key)
    maps={}
    for label,manifest in [('OnePanel',derived),('DesignLength',aligned)]:
        by_id={}
        for s in manifest['panels']:
            i=s['shell_index']
            assert m['shells'][i]['nodes']==s['nodes'] and m['shells'][i]['properties'][steel.PROPERTY]==.036
            strip=wb.partition_panel(s['width_m'],5,s['boundary_intervals_m'])
            assert i not in by_id
            by_id[i]=strip
        maps[label]=by_id
    assert len(layout['piers'])==225 and len(layout['openings'])==100
    rows=[]
    for pier in layout['piers']:
        name=pier['id']
        length=round(1000.*math.dist(pier['start_xy_m'],pier['end_xy_m']))
        z=[m['nodes'][str(i)][2] for j in pier['source_shell_indices'] for i in m['shells'][j]['nodes']]
        height=round(max(z)-min(z),6)
        assert height in (3.8,4.)
        row=dict(pier=name,height_m=height,length_mm=length,each_end_mm=design.rc_wall_boundary_length_mm(length))
        for label,manifest in [('OnePanel',derived),('DesignLength',aligned)]:
            coverage=next(p for p in manifest['pier_coverage'] if p['id']==name)
            assert set(coverage['source_shell_indices'])==set(pier['source_shell_indices'])
            row[label+'_each_end_mm']=round(1000*coverage['mapped_boundary_area_m2']/(2*height),6)
            row[label+'_panels']=coverage['boundary_panel_count']
        assert math.isclose(row['DesignLength_each_end_mm'],row['each_end_mm'])
        row['shortfall_each_end_mm']=row['each_end_mm']-row['OnePanel_each_end_mm']
        rows.append(row)
    assert sum(r['shortfall_each_end_mm']>0 for r in rows)==50
    assert all(r['shortfall_each_end_mm']==(400 if r['length_mm']==4000 else 0) for r in rows)
    for label,manifest in [('OnePanel',derived),('DesignLength',aligned)]:
        total=sum(p['mapped_boundary_area_m2'] for p in manifest['pier_coverage'])
        print(label,len(maps[label]),'mapped panels',round(total,6),'m² equivalent end area')
    audit._write('EndZones.csv',rows)
    sources={k:audit._sha(audit.Path('components') / k) for k in
             ('nonlinear_time_history/wall_boundary_mapping.py','nonlinear_time_history/designed_reinforcement.py',
              'nbc105/annex_a_rc_detailing.py','nonlinear_time_history/damped_outrigger.py','model/assembly.py')}
    evidence=dict(study=BASE.name,model_sha256=key,maps={k:len(v) for k,v in maps.items()},
                  sources=sources,script=audit._sha(D/'mapping.py'),projection_script=audit._sha(D/'projection.py'),end_zones=audit._sha(D/'EndZones.csv'),
                  inventory=audit._sha(D/'Inventory.csv'),history_gate='HOLD')
    (D/'Mapping.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
    return ctx,key,maps,rows

def _require_bars(rows):
    path=BASE/'MemberChecks'/'Common.json'
    common=json.loads(path.read_bytes())
    with (D/'Inventory.csv').open() as f:
        assert {r['case']:r['data_sha256'] for r in csv.DictReader(f)}==common['model_hashes']
    assert len(common['model_hashes'])==7
    assert all((BASE/'Done'/i).read_text().strip()==h for i,h in common['model_hashes'].items())
    assert common['steel_fy_MPa']==550.
    walls={p['pier']:p for p in common['walls']}
    assert len(walls)==len(common['walls'])==len(rows)==225
    for row in rows:
        r=walls[row['pier']]
        assert r['end_zone_mm']==row['each_end_mm'] and r['length_mm']==row['length_mm']
        assert r['fck_MPa']==45 and r['net_mm']==564 and r['plate_mm']==36 and r['thickness_mm']==600
        assert all(0<r[t]<.1 for t in ('web_ratio','horizontal_ratio'))
    return common,path

def _install(ctx,walls,common,key,mapping,children):
    m=ctx[0]
    selected=DesignedModel(op,common,confine_all_ends=True)
    materials=selected.walls(m,key)
    assert set(walls)<=set(selected.plates)
    thick,options=steel.nonlinear_concrete(.6,.036)
    assert math.isclose(thick,.564)
    placement={}
    grouped={}
    for k in sorted(walls):
        assert selected.plates[k]==.036
        grouped[k]=[]
        for idx,t in enumerate(walls[k]):
            ids=list(op.eleNodes(t))
            virtual=k if idx==0 else children[k]
            grouped[k].append(virtual)
            op.remove('element',t)
            width=math.dist(op.nodeCoord(ids[0]),op.nodeCoord(ids[1]))
            web,end=materials[k]
            if k in mapping:
                widths=mapping[k]['widths_m']
                mats=[end if r=='BOUNDARY' else web for r in mapping[k]['regions']]
            else:
                widths,mats=[width/5]*5,[web]*5
            assert math.isclose(sum(widths),width,abs_tol=1.e-8)
            op.element('E_SFI_MVLEM_3D',t,*ids,len(widths),'-thick',*[thick]*len(widths),
                       '-width',*widths,'-mat',*mats,'-Density',0.,*options)
            # E_SFI presents the upper pair in the reverse order to the shell command.
            assert op.eleNodes(t)==ids[:2]+ids[3:1:-1]
            placement[virtual]=ids
    # Install P36 once, retaining the project nonlinear material and element law.
    installed=steel.place(op,placement,dict.fromkeys(placement,.036))
    assert all(list(op.eleNodes(t))==placement[i] for i,t in installed.items())
    assert len(installed)==sum(map(len,walls.values()))
    return {k:[installed[v] for v in ids] for k,ids in grouped.items()}

def _equilibrium(r):
    assert max(r[k] for k in ('force_error_kN','cut_error_force_kN','worst_base_dof_kN_or_kNm','free_node_error_kN'))<1.e-5
    assert max(r[k] for k in ('moment_error_kNm','cut_error_moment_kNm'))<1.e-4
    assert max(r['support_vs_load_rel'],r['cut_vs_support_rel'])<1.e-6
    assert abs(r['wall_cut']+r['column_cut']+r['link_cut']-10.)<1.e-5

def _schedule(ctx,key,maps,rows):
    common,path=_require_bars(rows)
    digest=audit._sha(path)
    import projection
    _,_,(m,c,p,case)=audit._read(0)
    _,children,_,_=projection._project(m,p,key)
    design.FY=550.
    probes=[]
    for d in 'XY':
        for mesh in ('Parent','Edges'):
            for name,parts in maps.items():
                def _material(ctx,walls):
                    return _install(ctx,walls,common,key,parts,children)
                result,pier,support,beam=audit._solve(ctx,mesh,d,wall_law=_material,force=10.)
                result.pop('delta_K_pct')
                for k in list(result):
                    if k.startswith('max_change_'): result.pop(k)
                result.update(boundary=name,applied_kN=10.,pier626_kN=pier['626'])
                assert all(math.isfinite(float(v)) for k,v in result.items() if k not in
                           ('load','boundary','variant','response_unit','cut_units'))
                assert result['K']>0. and len(support)==32 and len(beam)==4
                _equilibrium(result)
                probes.append(result)
                print(name,mesh,d,result['K'],result['support_vs_load_rel'],flush=True)
    op.wipe()
    assert audit._sha(path)==digest
    # Same matched law and geometric cuts as the elastic tests, now with the
    # final wall schedule at that upper level and corrected design end widths.
    from upper import cut_input
    local=[]
    for level in (13,25):
        input_cut,cut=cut_input((m,c,p,case),level)
        for d in 'XY':
            for mesh in ('Parent','Edges'):
                def _mapped(ctx,walls):
                    return _install(ctx,walls,common,key,maps['DesignLength'],children)
                r,pier,support,beam=audit._solve(input_cut,mesh,d,wall_law=_mapped,force=10.,cut=cut)
                assert r['K']>0. and len(support)==32 and len(beam)==4
                _equilibrium(r)
                obj='614' if level==13 else '379'
                local.append(dict(level=level,load=d,mesh=mesh,applied_kN=10.,K_kN_m=r['K'],
                    wall_kN=r['wall_cut'],plate_kN=r['plate_cut'],pier=obj,pier_kN=pier[obj],
                    column_kN=r['column_cut'],link_kN=r['link_cut'],peak_cb_kN=r['peak_cb_kN'],
                    support_error=r['support_vs_load_rel'],cut_error=r['cut_vs_support_rel'],
                    force_error_kN=r['force_error_kN'],cut_error_force_kN=r['cut_error_force_kN'],
                    moment_error_kNm=r['moment_error_kNm'],cut_error_moment_kNm=r['cut_error_moment_kNm'],
                    worst_base_dof_kN_or_kNm=r['worst_base_dof_kN_or_kNm'],free_node_error_kN=r['free_node_error_kN']))
                print(level,mesh,d,r['K'],r['support_vs_load_rel'],flush=True)
    op.wipe()
    assert audit._sha(path)==digest
    audit._write('FSAM.csv',probes)
    audit._write('ShortFSAM.csv',local)
    ledger=dict(common_sha256=digest,study=BASE.name,history_gate='HOLD',
                short_fsam_sha256=audit._sha(D/'ShortFSAM.csv'),cuts_sha256=audit._sha(D/'ShortStoreys.json'),
                mapping_sha256=audit._sha(D/'Mapping.json'),fsam_sha256=audit._sha(D/'FSAM.csv'))
    (D/'Schedule.json').write_text(json.dumps(ledger,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--schedule',action='store_true')
    args=parser.parse_args()
    values=_geometry()
    if args.schedule: _schedule(*values)
