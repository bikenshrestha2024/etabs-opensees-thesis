"""U750 geometry review exports. Run from repository root with the project Conda interpreter."""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import chain
import os,sys,csv,json,hashlib,re,math,argparse
for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS"):os.environ[k]="1"
sys.path.insert(0,str(Path.cwd()))
from components.ui import opensees_studio_project as studio, r90_revit as rev, common_revit as export,studio_member_groups as groups
from components.model import damper_hosts as hosts
from components.ui.opensees_studio_case import load_case
from components.model.elastic_wall_edges import plan_for_model
from components.model.lintel_beam_hinge import lintel_objects
from components.model.support_case_contract import PROJECT_PRIMARY_32

COUNTS={'M0':(0,0),'M1':(20,0),'M2':(0,20),'M3':(56,0),'M4':(36,20),'M5':(112,0),'M6':(72,40)}
LABELS={'BEAM':'01 Beams | 750 x 1000 mm','COLUMN':'02 Columns | 1300 x 1300 mm','BRACE':'03 CHS | 406.4 x 20 mm',
 'FVD':'04 FVD | Cd 5200, alpha 0.4','SHEAR WALL':'05 Walls | 564 mm concrete','WALL STEEL PLATE':'06 Centre plate | 36 mm',
 'COUPLING BEAM':'07 Coupling beams | 600 x 1500 mm','COUPLING BEAM LINK':'08 Coupling beam transfer links','FLOOR':'09 Floor slabs | 140 mm'}
FAMILY={'SHEAR WALL':'WALL','WALL STEEL PLATE':'PLATE','COUPLING BEAM':'COUPLING','COUPLING BEAM LINK':'COUPLING','FLOOR':'SLAB'}
NOTE='Level750 geometry review only, with matching receiver mass ledger in Build. No analysis inputs or results. FVD locations are provisional and omitted from linear stiffness. Coupling midpoints are joined for display. Use the solver model for hinges, transfers and demands.'
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def write(path,rows):
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def dump(path,obj):
    path.write_text(json.dumps(obj,allow_nan=False,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    return json.loads(path.read_bytes())

def verify(case,record):
    root=case.root;name=root.name
    cfg=json.loads(case.config_path.read_bytes());p=case.payload
    assert case.model_sha256==record['model_sha256'] and case.config_sha256==sha(case.config_path)
    assert p['config_sha256']==case.config_sha256
    assert cfg['connection_weights']['side_elevation_m']==2.91 and cfg['connection_weights']['head_elevation_m']==2.455
    assert cfg['uniform_frame_trial']['use_column_faces'] is True and cfg['nonlinear_parameters_reviewed'] is False
    layout=cfg['outrigger_layout'];assert layout['variant']==name
    assert len(p['supports'])==76 and len(p['diaphragms'])==25
    active=set(hosts.trial_hosts(root,case.model_sha256,case.config_sha256,cfg))
    br,legs=COUNTS[name];assert len(active)==legs
    braces=set();rc=[]
    for f in p['frames']:
        k=f['category'];prop=f['properties'];key=str(f['object'])
        if k=='BRACE':
            if key not in active:
                assert tuple(prop['round_m'])==(.4064,.02) and not prop.get('ribs_m')
                assert math.isclose(prop['A'],math.pi*.02*(.4064-.02))
                braces.add(key)
        else:
            dims=(.75,1.) if k=='BEAM' else (1.3,1.3)
            assert k in ('BEAM','COLUMN') and (f['physical_width_m'],f['physical_depth_m'])==dims
            assert math.isclose(prop['A'],dims[0]*dims[1])
            rc.append(prop['E'])
    assert len(braces)==br and len(rc)==3750
    assert all(math.isclose(v,33541020.) for v in rc)
    headers={str(k)for k in cfg['core_trial']['beam_shell_objects']}
    assert headers==set(map(str,lintel_objects())) and len(headers)==100
    for x in p['shells']:
        prop=x['properties'];wall=x['category']=='SHEAR WALL'
        assert prop['material']=='M45' and math.isclose(prop['E'],rc[0])
        assert prop['thickness']==(.6 if wall else .14)
        assert prop.get('steel_plate_m',0.)==(.036 if wall and str(x['object']) not in headers else 0.)
    expected={}
    if legs:
        source=json.loads(hosts.review_path(root,case.model_sha256).read_bytes())
        assert source['layout']==name and source['active'] is False
        expected={str(r['source_frame']):r for r in source['proposed']}
        assert len(source['proposed'])==legs and set(expected)==active
        assert all(r['parameters']==source['selected'] and r['parameters']['Cd']==5200 and r['parameters']['alpha']==.4 for r in expected.values())
    plan=plan_for_model(cfg['elastic_wall_edge_plan'],p,layout)
    return layout,expected,braces,headers,plan

def review(case,expected,braces,headers,plan):
    # The generic size menu accepts only archived sections. Use native element
    # assembly and translators with a disjoint, explicitly checked U750 menu.
    peer=studio.peer_single_source();brb=studio.guerrero2025_brb_steel02()['steel02']
    t,e=studio._review_model(case,peer,brb,beams=True)
    lines=[]
    studio._apply_fvd_preview(t,lines,e,case)
    studio._apply_sized_dampers(t,lines,e,case)
    assert not e['fvd_override_problems'] and len(e['fvd_reference_materials'])==len(expected)
    for r in e['fvd_reference_materials']:
        src=expected[str(r['source_frame'])]
        assert r['nodes']==[src['node_i'],src['node_j']] and r['applied_to_studio_assembly']
        assert dict(Cd=r['Cd_kN_s_m_alpha'],K=r['K_kN_m'],alpha=r['alpha'])==src['parameters']
    assert set(e['physical_support_tags'])==set(PROJECT_PRIMARY_32)
    assert set(map(int,e['omitted_source_wall_mesh_restraint_tags']))==set(map(int,case.payload['supports']))-set(PROJECT_PRIMARY_32)
    groups.replay_wall_splits(t,e,plan)
    name=case.root.name
    title=f'U750_{name}_Geometry'
    t['title']=title
    t['settings'].update(thesis_beam_review=NOTE,thesis_load_inputs=False)
    # Keep geometry-bearing materials only. Gross E is the saved M45 model value.

    for mat in t['materials']:
        if mat['tag'] in (1,2):
            mat.update(E=case.payload['frames'][0]['properties']['E']/1e6,name='M45 | gross modulus | '+('frames' if mat['tag']==1 else 'shells'))
        if mat['tag']==3:mat['name']='CHS steel | geometry reference' if braces else 'Device host reference | inactive'
    sec={r['tag']:r for r in t['sections']}
    subs=defaultdict(list);idx=defaultdict(list);seen=set()
    kinds=Counter();walls=set();plates=set()
    for el,record in zip(t['elements'],e['element_assignments'],strict=True):
        k=el['group'];tag=el['tag'];oid=str(record['source_object']);s=sec[el['sec']]
        assert tag not in seen and tag==record['studio_element'] and record['source_role']==k
        assert k in LABELS
        if k in ('BEAM','COLUMN','COUPLING BEAM'):
            assert (s['b'],s['h'])=={'BEAM':(750,1000),'COLUMN':(1300,1300),'COUPLING BEAM':(600,1500)}[k] and el['kind']=='beam'
        elif k=='COUPLING BEAM LINK':assert el['kind']=='beam' and oid in headers
        elif k in ('SHEAR WALL','WALL STEEL PLATE','FLOOR'):
            assert el['kind']=='shell' and el['thickness']==s['t']=={'SHEAR WALL':564,'WALL STEEL PLATE':36,'FLOOR':140}[k]
            assert oid not in headers
            if k=='SHEAR WALL':walls.add(tuple(el['nodes']))
            elif k=='WALL STEEL PLATE':plates.add(tuple(el['nodes']))
            else:assert el['shell_type']=='ShellDKGQ'
        elif k=='BRACE':assert el['kind']=='truss' and oid in braces and s['name']=='406.4*20 CHS'
        elif k=='FVD':
            assert el['kind']=='damper' and oid in expected
            # Studio's generic section field must refer to a real card. The
            # damper response uses its device card, never the host section.
            s['name']='FVD placeholder | no active steel member'
        seen.add(tag);subs[k].append(tag);kinds[k]+=1
        idx[FAMILY.get(k,k),oid].append(tag)
    assert walls==plates and len(walls)==kinds['SHEAR WALL']==kinds['WALL STEEL PLATE']
    assert kinds==Counter({'COLUMN':450,'BEAM':3300,'COUPLING BEAM':200,'COUPLING BEAM LINK':600,'FLOOR':7000,
        'SHEAR WALL':3200+sum(len(y['children'])-1 for y in plan['splits']),'WALL STEEL PLATE':len(walls),'BRACE':len(braces),'FVD':len(expected)})
    assert {k for kind,k in idx if kind=='COUPLING'}==headers and all(len(idx['COUPLING',k])==8 for k in headers)
    assert set(k for kind,k in idx if kind=='BRACE')==braces and set(k for kind,k in idx if kind=='FVD')==set(expected)
    t['structure_groups']={v:subs[k] for k,v in LABELS.items() if subs[k]}
    e['member_group_counts']={k:len(v) for k,v in t['structure_groups'].items()}
    py=studio._portable_project(t,e,peer,brb)
    py['materials']=[m for m in py['materials'] if m['id'] not in (4,5,6)]
    py['meta']['description']=NOTE+' Model SHA256 '+case.model_sha256
    t['materials']=[v for v in t['materials'] if v['tag'] in (1,2,3,7)]
    return t,py,idx

def check_pair(t,py,expected):
    # Re-read both serializations and compare every node, member and device.
    assert t['units']=='kN-mm-t' and py['ndm']==3 and py['ndf']==6
    nodes={x['tag']:x for x in t['nodes']};portable={x['id']:x for x in py['nodes']}
    assert len(nodes)==len(t['nodes'])==len(py['nodes'])==len(portable) and nodes.keys()==portable.keys()
    for tag,n in nodes.items():
        assert n['support']==portable[tag]['restraint']
        assert all(math.isclose(n[k]/1000,y,abs_tol=1e-9) for k,y in zip('xyz',portable[tag]['coords'],strict=True))
    assert {i for i,n in nodes.items() if all(n['support'])}==set(PROJECT_PRIMARY_32)
    assert len(t['constraints'])==len(py['diaphragms'])==25
    assert all(x['master']==y['retained_node'] and x['slaves']==y['constrained_nodes'] for x,y in zip(t['constraints'],py['diaphragms'],strict=True))
    assert t['structure_groups']=={g['name']:g['element_ids'] for g in py['groups']}
    a={x['tag']:x for x in t['elements']};b={x['id']:x for x in py['elements']}
    assert len(a)==len(b)==len(t['elements'])==len(py['elements']) and a.keys()==b.keys()
    assert Counter(chain.from_iterable(t['structure_groups'].values()))==Counter(a.keys())
    tm={x['tag']for x in t['materials']};ts={x['tag']:x for x in t['sections']}
    pm={x['id']:x for x in py['materials']};ps={x['id']:x for x in py['sections']}
    devices=0
    for i,x in a.items():
        y=b[i];assert x['nodes']==y['nodes'] and set(x['nodes'])<=nodes.keys()
        assert len(set(x['nodes']))==len(x['nodes'])
        assert x['mat'] in tm and x['sec'] in ts
        if x['kind']=='damper':
            devices+=1
            assert y['type']=='TwoNodeLink' and len(y['material_ids'])==1
            m=pm[y['material_ids'][0]];d=x['device'];assert m['type']=='ViscousDamper'
            assert d['alpha']==m['alpha'] and math.isclose(m['Cd']/(1000**m['alpha']),d['cd']) and math.isclose(m['K_el']/1000,d['k_el'])
        elif x['kind']=='truss':
            assert y['type']=='Truss' and math.isclose(y['area'],ts[x['sec']]['A']/1e6) and y['material_id'] in pm
        elif x['kind']=='beam':
            assert y['type']=='ElasticBeamColumn' and math.isclose(ts[x['sec']]['A']/1e6,ps[y['section_id']]['A'])
        else:
            assert x['shell_type']==y['type'] and math.isclose(x['thickness']/1000,ps[y['section_id']]['h'])
    assert devices==len(expected)
    return set(a)

def check_ifc(path,parts):
    text=path.read_text(encoding='ascii')
    assert "FILE_SCHEMA(('IFC2X3'))" in text and text.endswith('END-ISO-10303-21;\n')
    assert 'R90' not in text[:1000] and '_P25.ifc' not in text and 'Steel 25 mm' not in text
    ids=re.findall(r'^#([0-9]+)=',text,flags=re.M)
    assert len(set(ids))==len(ids) and set(re.findall(r'#([0-9]+)',text))==set(ids)
    assert text.count('=IFCBUILDINGSTOREY(')==text.count('=IFCRELCONTAINEDINSPATIALSTRUCTURE(')==25
    assert text.count('=IFCCIRCLEHOLLOWPROFILEDEF(')==sum(r.kind=='BRACE'for r in parts)
    expected={rev.guid(path.stem+'/'+obj.key):(rev.TYPES[obj.kind],obj.key+' '+obj.section) for obj in parts}
    assert len(expected)==len(parts)
    products=re.findall(r"^#\d+=(IFC[A-Z]+)\('([\w$]{22})',#\d+,'([^']*)'",text,flags=re.M)
    actual={guid:(typ,title) for typ,guid,title in products if typ in rev.TYPES.values()}
    assert len(products)==len({g for t,g,k in products}) and actual==expected
    assert text.count('=IFCEXTRUDEDAREASOLID(')==sum(len(r.bodies)for r in parts)

def make(study,record,out):
    name=record['layout'];case=load_case(study/name);layout,expected,braces,headers,plan=verify(case,record)
    parts=list(rev.members(case,layout={'legs':len(expected)},plate=.036))
    count=Counter(r.kind for r in parts)
    assert count==Counter({**rev.FIXED_COUNTS,'BRACE':len(braces),'FVD':len(expected)})
    assert len(set(r.key for r in parts))==len(parts)
    assert all(r.level in range(1,26) and all(all(math.isfinite(v) and v>0 for v in solid.size) for solid in r.bodies) for r in parts)
    for r in parts:
        if r.kind=='BRACE':assert r.bodies[0].tube_wall==.02 and r.source in braces
        if r.kind=='FVD':assert r.source in expected
        if r.kind=='PLATE':assert min(r.bodies[0].size)==.036
        if r.kind=='WALL':assert len(r.bodies)==2 and all(math.isclose(min(s.size),.282)for s in r.bodies)
    t,py,idx=review(case,expected,braces,headers,plan)
    dest=out/name;dest.mkdir()
    stem='U750_'+name
    tl=dest/(stem+'.ospj');pl=dest/(stem+'.osmodel')
    tags=check_pair(dump(tl,t),dump(pl,py),expected)
    ifc=export.write_ifc(dest,stem,parts)
    check_ifc(ifc,parts)
    rows=[];assigned=[]
    for obj in sorted(parts,key=lambda r:(r.level,r.kind,r.key)):
        refs=sorted(chain.from_iterable(idx[obj.kind,o] for o in obj.source.split('/')))
        assert refs
        assigned.extend(refs)
        a,b=obj.bounds();dev=expected.get(obj.source,{}) if obj.kind=='FVD' else {}
        rows.append(dict(layout=name,storey=obj.level,member=obj.key,family=obj.kind,section=obj.section,
            ifc_guid=rev.guid(ifc.stem+'/'+obj.key),source_objects=obj.source,studio_elements=len(refs),studio_tags=' '.join(map(str,refs)),
            x_m=round((a[0]+b[0])/2,5),y_m=round((a[1]+b[1])/2,5),z_m=round((a[2]+b[2])/2,5),
            node_i=dev.get('node_i',''),node_j=dev.get('node_j',''),bay=dev.get('bay','')))
    assert Counter(assigned)==Counter(tags)
    write(dest/(stem+'_members.csv'),rows)
    support=[dict(support=i,x_m=case.payload['nodes'][str(i)][0],y_m=case.payload['nodes'][str(i)][1],z_m=case.payload['nodes'][str(i)][2]) for i in PROJECT_PRIMARY_32]
    write(dest/(stem+'_supports.csv'),support)
    issues=list(rev.conflicts(parts))
    if issues:write(dest/(stem+'_geometry_review.csv'),issues)
    row=dict(layout=name,model_sha256=case.model_sha256,config_sha256=case.config_sha256,ifc_objects=len(parts),studio_nodes=len(t['nodes']),
        studio_elements=len(tags),ordinary_beams=count['BEAM'],columns=count['COLUMN'],slabs=count['SLAB'],walls=count['WALL'],
        plates=count['PLATE'],coupling_beams=count['COUPLING'],CHS=count['BRACE'],FVD=count['FVD'],supports=len(support),
        plate_junctions=sum(r['scope']=='PLATE_JUNCTION' for r in issues),opening_envelopes=sum(r['scope']=='OPENING_ENVELOPE'for r in issues),
        ifc_sha256=sha(ifc),osmodel_sha256=sha(pl),ospj_sha256=sha(tl))
    print(name,row['ifc_objects'],len(tags),row['plate_junctions'],row['opening_envelopes'],flush=True)
    return row

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('study',type=Path)
    ap.add_argument('ledger',type=Path)
    ap.add_argument('destination',type=Path)
    opt=ap.parse_args()
    if not __debug__:raise RuntimeError('Assertions must be enabled')
    with opt.ledger.open(encoding='utf-8-sig') as fh:records=list(csv.DictReader(fh))
    assert [r['layout'] for r in records]==list(COUNTS)
    opt.destination.mkdir(parents=True,exist_ok=False)
    results=[make(opt.study,r,opt.destination) for r in records]
    write(opt.destination/'Manifest.csv',results)
