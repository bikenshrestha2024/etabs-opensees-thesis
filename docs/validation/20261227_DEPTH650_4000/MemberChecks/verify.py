"""Verify per-layout and common design evidence. Optional --source checks the retained action files."""
import json,math,sys
from collections import Counter
import check as c

def verify(bind):
    def check_equal(a,b):
        assert math.isclose(float(a),float(b),abs_tol=1e-9),(a,b)
    d=c.HERE
    data=json.loads((d/'Common.json').read_bytes())
    assert data['approved'] is False
    summary=c.read(d/'Summary.csv')
    assert tuple(r['layout'] for r in summary)==c.BATCH
    assert {r['layout']:r['model_sha256']for r in summary}==data['model_hashes']
    assert len(set(data['model_hashes'].values()))==7
    assert len({r['beam_map_sha256']for r in summary})==1
    levels=c.read(d/'Levels.csv')
    assert len(levels)==25 and sum(int(x['count_1150'])for x in levels)==28
    assert sum(int(x['beams'])for x in levels)==750
    assert {int(x['floor'])for x in levels if int(x['count_1150'])}=={12,13}
    for k,x in enumerate(levels,1):
        check_equal(x['floor_z_m'],c.ELEVATIONS[k])
        check_equal(x['opening_clear_m'],c.HEIGHTS_MM[k-1]/1000-1.5)
        assert float(x['max_width_to_depth'])<=1.
    common=c.read(d/'CommonUse.csv')
    geometry=c.read(d/'ShortPiers.csv')
    side=c.read(d/'SideChecks.csv')
    above=c.read(d/'SideOver.csv')
    assert len(data['walls'])==225 and len(data['coupling_beams'])==100
    assert all(r['net_mm']==564 and r['thickness_mm']==600 and r['plate_mm']==36 for r in data['walls'])
    assert {r['variant'] for r in data['coupling_beams']}=={data['diagonals']}
    assert len({(r['layout'],r['pier'])for r in common})==len(common)==1575
    assert len({(r['layout'],r['pier'])for r in geometry})==len(geometry)==700
    assert all(float(r['length_deficit_mm'])==400 and float(r['max_thickness_at_fixed_length_mm'])==500 for r in geometry)
    assert len(side)==24 and sum(int(r['over_one']) for r in side if r['group']=='All')==len(above)
    assert all(float(r['is_shear_use'])>1 for r in above)
    for row in summary:
        name=row['layout'];p=d/name;model=row['model_sha256']
        assert sum(int(x[name+'_active_CHS'])for x in levels)==c.COUNTS[name]
        assert c.sha(p/'Design.json')==row['design_sha256']
        assert c.sha(p/'Sources.csv')==row['sources_sha256']
        assert c.sha(p/'CalculationSources.csv')==row['calculation_sha256']
        assert c.sha(p/'Walls.npz')==row['array_sha256']
        sources=c.read(p/'Sources.csv')
        assert len({r['case']for r in sources})==len(sources)==49
        assert all(r['model_sha256']==model and r['layout']==name for r in sources)
        assert c.sha(p/'FreeEdge.csv')==row['FreeEdge_sha256']
        assert c.sha(p/'Supports.csv')==row['Supports_sha256']
        panels=c.read(p/'Supports.csv')
        assert Counter(r['n_supports'] for r in panels)=={'3':50,'4':300}
        assert all(r['gravity_edge_sag_mm'] and int(r['gravity_edge_samples'])>=3 for r in panels if r['n_supports']=='3')
        check_equal(max(float(r['use'])for r in panels if r['n_supports']=='4'),row['four_edge_use'])
        assert len(c.read(p/'FreeEdge.csv'))==16
        check_equal(max(float(r['use'])for r in common if r['layout']==name),row['common_wall_use'])
        assert len([r for r in geometry if r['layout']==name])==100
        if c.COUNTS[name]:
            braces=c.read(p/'Braces.csv')
            assert len(braces)==c.COUNTS[name]
            check_equal(max(float(r['use']) for r in braces),row['CHS_workpoint'])
            for r in braces:
                check_equal(float(r['length_m']),math.hypot(3.,c.HEIGHTS_MM[int(r['floor'])-1]/1000))
                check_equal(float(r['workpoint_KL_r']),1000*float(r['length_m'])/float(r['r_mm']))
                check_equal(r['use'],max(float(r['compression_kN'])/float(r['workpoint_buckling_kN']),
                                         float(r['tension_kN'])/float(r['yield_kN'])))
        selected=[r for r in c.read(p/'Coupling.csv')if r['variant']==data['diagonals']]
        check_equal(max(float(r['angle_bound']) for r in selected),row['common_CB_angle_bound'])
        for r in selected:
            v,N=map(float,(r['diagonal_V_kN'],r['diagonal_N_kN']))
            angle=math.radians(float(r['diagonal_angle_deg']))
            demand=1000*(v/math.sin(angle)+abs(N)/math.cos(angle))/(550*1.74)
            check_equal(r['use'],demand/float(r['diagonal_provided_mm2']))
        if bind:
            assert c.sha(c.ROOT/'Depths.json')==row['depth_sha256']
            assert c.sha(c.ROOT/'ScreenWidths.json')==row['width_sha256']
            root=c.ROOT/'Cases'/name
            assert c.sha(root/c.layouts.MODEL)==model==(c.ROOT/'Done'/name).read_text().strip()
            path,=(root/'02_GRAVITY').rglob('Gravity_Result_V110.json')
            assert c.sha(path)==row['gravity_result_sha256']
            folders=c.rd.design_folders(root,model)
            for r in sources:
                source=folders[r['case']]
                assert c.sha(source/c.FOUNDATION_RECEIPT)==r['receipt_sha256']
                assert c.sha(source/c.lf.WALL_ACTIONS)==r['wall_sha256']
                assert c.sha(source/(c.lf.MEMBER_ENVELOPES if r['case'].startswith('MRSM')else c.lf.MEMBER_ACTIONS))==r['frame_sha256']
            assert {r['config_sha256'] for r in sources}=={c.sha(root/c.layouts.CONFIG)}
            assert {r['loads_sha256'] for r in sources}=={c.sha(root/c.rd.LOADS)}
    print(c.STUDY,'verified',len(summary),'layouts',len(geometry),'short-pier records',
          len(common),'common pier records, retained sources checked =',bind,flush=True)

def manifest():
    d=c.HERE
    records=[]
    for p in sorted(d.rglob('*')):
        if p.is_file() and p.suffix in ('.json','.csv','.npz','.py','.md')and p.name!='SHA256.csv':
            records.append(dict(path=p.relative_to(d).as_posix(),bytes=p.stat().st_size,sha256=c.sha(p)))
    c.write(d/'SHA256.csv',records)
    assert len(records)==len(c.read(d/'SHA256.csv'))
    print('MemberChecks manifest',len(records),'files',c.sha(d/'SHA256.csv'),flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    verify('--source'in sys.argv)
    if '--write'in sys.argv:manifest()
    elif (c.HERE/'SHA256.csv').exists():
        for r in c.read(c.HERE/'SHA256.csv'):
            assert c.sha(c.HERE/r['path'])==r['sha256'],r['path']
        print('File digests verified.')
