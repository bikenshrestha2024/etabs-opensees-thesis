"""Wall interfaces at 23 ordinary and two shortened storeys. Run from the repository root with python -B.
No global assembly or history. kN, m, rad. All probes start in fresh domains.
[REF components/model/assembly.py, components/nonlinear_time_history/wall_steel_plates.py]
"""
import csv
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import dist, isclose, sqrt
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
os.environ.update(MKL_THREADING_LAYER='SEQUENTIAL',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
os.environ['OPENSEES_LINTEL_FY_MPA']='550'
import numpy as np
import openseespy.opensees as op
from components.model import lintel_beam_hinge as cb, elastic_wall_edges as edges
from components.model.input_identity import geometry_sha256
from components.model.support_case_contract import select_support_case
from components.model.wall_effective_stiffness import wall_stiffness_factor,torsion_trial
from components.nonlinear_time_history import wall_steel_plates as web
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
from components.shared.shell_actions import FLOOR_SHELL

if not __debug__:
    raise RuntimeError("Enable assertions.")
D = Path(__file__).resolve().parent
BASE = D.parent
assert BASE.name=='Depth650_4000' and FLOOR_SHELL=='ShellDKGQ' and web.FY==345
HEIGHTS=[3800 if level in (13,25) else 4000 for level in range(1,26)]
LEVELS=[sum(HEIGHTS[:level])/1000 for level in range(1,26)]
def _write(name,rows):
    with (D/name).open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
def _sha(path):
    return sha256(path.read_bytes()).hexdigest()
def _hash(value):
    return sha256(json.dumps(value,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()
def _dofs(tags):
    return np.array([op.nodeDisp(i)[:3] for i in tags])
def _base(m):
    return {int(k):v for k,v in select_support_case(m,None,'PHYSICAL_32')['supports'].items()}
def _nodes(m):
    return {int(k):v for k,v in m['nodes'].items()}
def _panel(x,ids):
    a,b,c,d=(tuple(round(t,8) for t in x[i]) for i in ids)
    assert d[2]==c[2]>a[2]==b[2] and a[:2]==d[:2] and b[:2]==c[:2]
    assert (a[0]==b[0]) ^ (a[1]==b[1])
    return 'Y' if a[0]==b[0] else 'X',round(dist(a,b),8),round(dist(a,d),8)
def _weights(row,x):
    node,a,b,*rest=row['nodes']
    t=dist(x[node],x[a])/dist(x[b],x[a])
    assert 0<t<1 and np.max(abs((1-t)*np.array(x[a])+t*np.array(x[b])-x[node]))<1.e-9
    if row['kind']=='wall-corner':
        h=abs(x[b][2]-x[a][2])
        assert len(rest)==2 and round(h,6) in (3.8,4.) and isclose(t,(h-1.5)/h)
    else:
        assert len(rest)==1 and round(x[node][2],6) in LEVELS
    return t
def _read(i):
    name=f'M{i}'
    case=BASE/'Cases'/name
    files=[case/f'OpenSees_Complete_Model_{k}_V118.json' for k in ('Data','Config')]
    m,c=[json.loads(f.read_bytes()) for f in files]
    assert m['config_sha256']==_sha(files[1])
    scope=c['member_scope']
    assert scope['study']==BASE.name and scope['layout']==name and scope['hardware_mass'] is False
    assert c['storey_heights_mm']==HEIGHTS and [s['master_xyz'][2] for s in m['diaphragms']]==LEVELS
    p=edges.plan_for_model(c['elastic_wall_edge_plan'],m,c['outrigger_layout'])
    assert p['geometry_sha256']==geometry_sha256(m)
    base=_base(m)
    x=_nodes(m)
    extra={int(k):v for k,v in p['new_nodes'].items()}
    assert not extra.keys() & x.keys()
    xyz=x | extra
    first=FRAME_SOLVER_TAG_BASE+len(m['frames'])
    split={s['parent']-first:s for s in p['splits']}
    plated={i:q['nodes'] for i,q in enumerate(m['shells']) if q['properties'].get(web.PROPERTY)}
    headers={str(q['object']) for q in m['shells'] if q['category']=='SHEAR WALL' and not q['properties'].get(web.PROPERTY)}
    assert set(c['core_trial']['beam_shell_objects'])==headers and len(headers)==100
    assert len(split)==len(p['splits']) and split.keys()<=plated.keys()
    shared=set()
    patch_nodes=set()
    shapes=Counter()
    area=0.
    at_base=set()
    adjacency=defaultdict(set)
    for j,ids in plated.items():
        q=m['shells'][j]
        v=q['properties']
        assert q['category']=='SHEAR WALL' and v['material']=='M45' and v['thickness']==.6 and v[web.PROPERTY]==.036
        shape=_panel(x,ids)
        shapes[('parent',*shape)]+=1
        assert isclose(shape[1]*shape[2],q['area'])
        area+=q['area']
        for tag in ids:
            adjacency[tag].update(ids)
            if x[tag][2]==0: at_base.add(tag)
        parts=[ids]
        if j in split:
            r=split[j]
            assert r['parent_nodes']==ids and r['children'][0][0]==r['parent']
            lo,hi=parts=[nodes for _,nodes in r['children']]
            assert lo[:2]+hi[2:]==ids and lo[2:]==hi[1::-1]
            assert all(isclose(xyz[k][0],12.) and isclose(xyz[k][2],xyz[ids[2]][2]-1.5) for k in lo[2:])
            shared.update(set(lo[2:]) & x.keys())
            patch_nodes.update(lo[2:])
        sum_area=0.
        for child in parts:
            shape=_panel(xyz,child)
            shapes[('edges',*shape)]+=1
            sum_area+=shape[1]*shape[2]
        assert isclose(sum_area,q['area'])
    # Every wall node must have a path through plated wall panels to a real foundation.
    seen=at_base & base.keys()
    todo=list(seen)
    while todo:
        new=adjacency[todo.pop()]-seen
        seen.update(new)
        todo.extend(new)
    assert seen==adjacency.keys() and patch_nodes-shared==extra.keys() and shared<=seen
    diaphragm=set(t for g in m['diaphragms'] for t in g['slave_node_tags'])
    connectors=[]
    for link in p['connectors']:
        _weights(link,x)
        assert link['nodes'][0] in seen and link['penalty_kPa']>0.
        if link['kind']=='wall-slab': assert set(link['nodes'])<=diaphragm
        connectors.append((link['kind'],link['nodes'],link['penalty_kPa']))
    assert len(set(v[1][0] for v in connectors))==len(connectors)
    links=Counter(v[0] for v in connectors)
    assert isclose(area,3386.4) and len(at_base&base.keys())==14
    subframes=[r for r in m['frames'] if max(x[q][2] for q in r['nodes'])<=4.]
    beams=[r for r in m['frames'] if r['category']=='BEAM']
    ids={str(r['object']) for r in beams}
    widths,depths=c['beam_widths_mm'],c['beam_depths_mm']
    assert widths==json.loads((BASE/'ScreenWidths.json').read_bytes())
    assert depths==json.loads((BASE/'Depths.json').read_bytes())
    assert set(widths)==ids==set(depths) and c['core_trial']['resize']['beam_m']==[.65,1.05]
    assert all(type(v)==int and v in range(650,1101,50) and v<=depths[k] for k,v in widths.items())
    assert Counter(depths.values())=={1050:722,1150:28}
    assert set(c.get('frame_property_overrides',{}))=={k for k,v in widths.items() if (v,depths[k])!=(650,1050)}
    assert len(ids)==750
    for r in beams:
        b=widths[str(r['object'])]/1.e3
        h=depths[str(r['object'])]/1.e3
        assert h==1.05 or all(x[n][2] in (48.,51.8) for n in r['nodes'])
        prop=r['properties']
        assert isclose(r['physical_width_m'],b) and isclose(r['physical_depth_m'],h)
        assert isclose(prop['A'],b*h) and isclose(prop['Iy'],b*h**3/12) and isclose(prop['Iz'],h*b**3/12)
    assert all(r['properties']['section']=='Col 1300*1300' for r in subframes if r['category']=='COLUMN')
    factors=torsion_trial(c,m)
    assert len(factors)==42 and set(factors)<=ids and set(factors.values())=={.1}
    common=_hash([m['shells'],sorted(x.items()),base,subframes,m['diaphragms'][0],extra,
                  [[s['parent_nodes'],[ns for t,ns in s['children']]] for s in p['splits']],connectors,
                  widths,depths,HEIGHTS,factors,c['slab_bending_factor'],c['wall_flexural_stiffness_basis']])
    record=dict(case=name,parent=len(plated),elastic=len(plated)+len(split),splits=len(split),new_nodes=len(extra),
                shared_intermediate=len(shared),slab_ties=links['wall-slab'],corner_ties=links['wall-corner'],
                physical=len(base),wall_supports=len(at_base&base.keys()),wall_base_nodes=len(at_base),wall_area_m2=area,beam_widths_sha256=_hash(widths),compatibility_J_count=len(factors),
                beam_depths_sha256=_hash(depths),storey_heights_sha256=_hash(HEIGHTS),
                data_sha256=_sha(files[0]),config_sha256=_sha(files[1]),plan_sha256=_hash(p),shared_patch_sha256=common)
    return record,shapes,(m,c,p,case)

def _first_storey(inp):
    m,c,p,case=inp
    roles=cb.coupling_beam_basis(c,'elastic',m)
    assert roles=='TBI'
    headers=cb.lintel_beam_hinge_plan(m,roles,with_demand=False,model_dir=case,limit_state='ULS',support_case='PHYSICAL_32')
    h={key:v for key,v in headers.items() if v['z_top']==4.}
    assert len(h)==4 and all(v['fy_mpa']==550 and v['ln_m']==2 and v['depth_m']==1.5 and v['tw_m']==.6 for v in h.values())
    x=_nodes(m)
    def _first(k):
        return {j:q for j,q in enumerate(m[k]) if max(x[t][2] for t in q['nodes'])<=4.}
    f,s=_first('frames'),_first('shells')
    nodes=sorted({t for q in (*f.values(),*s.values()) for t in q['nodes']})
    patch=dict(p,new_nodes={k:v for k,v in p['new_nodes'].items() if v[2]<=4.},
               splits=[r for r in p['splits'] if x[r['parent_nodes'][2]][2]==4.],
               connectors=[r for r in p['connectors'] if x[r['nodes'][0]][2]<=4.])
    assert len(s)==416 and len(f)==150 and len(patch['splits'])==8 and len(patch['connectors'])==48
    assert set(n for l in patch['connectors'] for n in l['nodes'])<=set(nodes)
    return m,c,x,nodes,f,s,patch,h,torsion_trial(c,m)

def _build(ctx,variant,wall_law=None,cut=None):
    m,c,x,nodes,f,s,patch,h,j=ctx
    master=m['diaphragms'][0 if cut is None else cut['level']-1]
    tag=master['master_tag']
    base=_base(m) if cut is None else cut['restraints']
    if cut is not None:
        assert variant in ('Parent','Edges') and cut['level'] in (13,25)
        assert len(base)==32 and all(x[i][2]==cut['z'] for i in base)
        assert isclose(master['master_xyz'][2]-cut['z'],3.8)
    op.wipe()
    op.model('basic','-ndm',3,'-ndf',6)
    for i in nodes: op.node(i,*x[i])
    for i,flags in base.items(): op.fix(i,*flags)
    op.node(tag,*master['master_xyz'])
    op.fix(tag,0,0,1,1,1,0)
    op.rigidDiaphragm(3,tag,*master['slave_node_tags'])
    for idx,q in f.items():
        t=FRAME_SOLVER_TAG_BASE+idx
        prop=q['properties']
        assert not q.get('release_i') and not q.get('release_j')
        op.geomTransf('Linear',t,*q['basis'][2])
        a=.7 if q['category']=='COLUMN' else .35
        op.element('elasticBeamColumn',t,*q['nodes'],prop['A'],prop['E'],prop['G'],prop['J']*j.get(str(q['object']),1.),
                   prop['Iy']*a,prop['Iz']*a,t,'-releasey',0,'-releasez',0)
    factor=wall_stiffness_factor(c['wall_flexural_stiffness_basis'],'ULS')
    scale=sqrt(c['slab_bending_factor'])
    assert factor==.5 and scale==.5
    first=FRAME_SOLVER_TAG_BASE+len(m['frames'])
    sections,owners={},defaultdict(list)
    for k,q in s.items():
        if q['category']=='SHEAR WALL' and str(q['object']) in h: continue
        v=q['properties']
        t=first+k
        sec=500000+k
        if q['category']=='FLOOR':
            op.section('ElasticMembranePlateSection',sec,v['E']/scale,v['nu'],v['thickness']*scale,0.)
            op.element(FLOOR_SHELL,t,*q['nodes'],sec)
        else:
            E,eq_t=web.net_concrete(v['E'],v['thickness'],v[web.PROPERTY])
            op.section('ElasticMembranePlateSection',sec,E*factor,v['nu'],eq_t,0.)
            op.element('ShellMITC4',t,*q['nodes'],sec)
            sections[t]=sec
            owners['AREA:'+str(q['object'])].append(t)
    assert len(sections)==128
    _,labels=cb.build_lintel_beam_hinges(op,m,h,reserved_nodes=patch['new_nodes'])
    hinges={r['source_object']:i for i,r in labels.items() if r['category']=='LINTEL_SHEAR_HINGE'}
    assert len(hinges)==4 and sum(r['category']=='LINTEL_JAMB_SHEAR_TIE' for r in labels.values())==8
    split=variant not in ('Unsplit','Parent','Tied')
    kinds={'NoSlabTies':{'wall-corner'},'NoCornerTies':{'wall-slab'},'Parent':set()}.get(variant,{'wall-slab','wall-corner'})
    subset=dict(patch,connectors=[r for r in patch['connectors'] if r['kind'] in kinds],
                splits=patch['splits'] if split else [],new_nodes=patch['new_nodes'] if split else {})
    if variant=='Tied':
        # Two trial intermediate links at the central Y-wall ends. Use surrounding
        # actual nodes for a positively oriented tetrahedron. Only the vertical
        # edge carries nonzero interpolation weights. No artificial ground nodes.
        extra=[]
        for plan in patch['splits']:
            bottom,top=plan['children'][0][1],plan['children'][1][1]
            for a,b,d in ((bottom[0],top[3],bottom[3]),(bottom[1],top[2],bottom[2])):
                if d not in x: continue
                side1=next(i for i in nodes if x[i][2]==0 and isclose(abs(x[i][0]-x[a][0]),.4) and x[i][1]==x[a][1])
                side2=next(i for i in bottom[:2] if i!=a)
                tetra=np.array([x[i] for i in (b,side1,side2)])-x[a]
                if np.linalg.det(tetra)<0: side1,side2=side2,side1
                link=dict(kind='wall-corner',nodes=[d,a,b,side1,side2],
                          penalty_kPa=patch['connectors'][0]['penalty_kPa'],tag=max(op.getEleTags())+1+len(extra))
                _weights(link,x)
                extra.append(link)
        assert len(extra)==2
        subset['connectors'].extend(extra)
    edges.apply_elastic_wall_edges(op,m,subset,sections,owners)
    walls={k:tags for k,tags in web.wall_parts(m,subset).items() if k in s}
    if wall_law:
        plates=wall_law(ctx,walls)
    else:
        plates=web.place_elastic(op,m['shells'],walls) if variant!='NoWeb' else {}
    for k,plate_ids in plates.items():
        for pt,wt in zip(plate_ids,walls[k],strict=True):
            i,j,c,d=op.eleNodes(pt)
            assert op.eleNodes(wt)==([i,j,d,c] if wall_law else [i,j,c,d])
    assert sum(map(len,walls.values()))==(136 if split else 128)
    return tag,base,walls,plates,hinges,subset

def _solve(ctx,variant,load,wall_law=None,force=1000.,cut=None):
    m,c,x,nodes,f,s,patch,h,j=ctx
    tag,base,walls,plates,hinges,subset=_build(ctx,variant,wall_law,cut)
    z0=0. if cut is None else cut['z']
    op.timeSeries('Linear',1)
    op.pattern('Plain',1,1)
    # Work-conjugate displacement for a 1,000 kN horizontal/vertical force or kN m twist.
    actions=defaultdict(lambda:np.zeros(6))
    if load=='Z':
        floor=[q for q in s.values() if q['category']=='FLOOR']
        area=sum(q['area'] for q in floor)
        for q in floor:
            for i in q['nodes']:
                actions[i][2]-=force*q['area']/(4*area)
    else:
        actions[tag][dict(X=0,Y=1,T=5)[load]]=force
    for i,v in actions.items(): op.load(i,*v)
    op.constraints('Transformation')
    op.numberer('RCM')
    op.system('UmfPack')
    if wall_law:
        op.test('NormDispIncr',1.e-11,30)
        op.algorithm('Newton')
    else:
        op.algorithm('Linear')
    op.integrator('LoadControl',1.)
    op.analysis('Static','-noWarnings')
    if op.analyze(1)!=0: raise RuntimeError((load,variant))
    op.reactions()
    response=sum(v@op.nodeDisp(i) for i,v in actions.items())/force
    def _wrench(i,v):
        return np.r_[v[:3],np.cross(op.nodeCoord(i),v[:3])+v[3:]]
    reactions={i:np.array(op.nodeReaction(i)) for i in base}
    residual=sum(_wrench(i,v) for values in (reactions,actions) for i,v in values.items())
    free=max(abs(r) for i in nodes if i not in base for r in [op.nodeReaction(i,3)])
    gap,link_force=defaultdict(list),defaultdict(list)
    enabled={k['tag'] for k in subset['connectors']}
    for link in patch['connectors']:
        t=_weights(link,x)
        q,a,b=_dofs(link['nodes'][:3])
        kind=link['kind']
        gap[kind].append(np.linalg.norm(q-(1-t)*a-t*b)*1000.)
        if link['tag'] in enabled:
            link_force[kind].append(np.linalg.norm(op.eleForce(link['tag'])[:3]))
    def _cut(parts):
        cut=[]
        for k,tags in parts.items():
            for t in tags:
                ids=op.eleNodes(t)
                if op.nodeCoord(ids[0],3)!=z0: continue
                forces=np.array(op.eleForce(t)).reshape(4,6)
                cut.append((s[k]['object'],_wrench(ids[0],forces[0])+_wrench(ids[1],forces[1])))
        return cut
    rc,p36=_cut(walls),_cut(plates)
    assert len(rc)==76 and (len(p36)==76 or variant=='NoWeb')
    # Negative base reactions give positive resisting shear and torque, about plan centre.
    def _component(v):
        return -dict(X=v[0],Y=v[1],Z=-v[2],T=v[5]-12*v[1]+9*v[0])[load]
    contributions=defaultdict(float)
    for obj,v in rc+p36: contributions[obj]+=_component(v)
    # Independent lower cut from every element touching the selected bottom level.
    # Keep the small base terms at retained nodes of ASDEmbeddedNodeElement.
    group={}
    for key,members in [('concrete',walls),('web',plates)]:
        for ids in members.values():
            for t in ids: group[t]=key
    for k,r in f.items():
        if r['category']=='COLUMN': group[FRAME_SOLVER_TAG_BASE+k]='column'
    assembled=defaultdict(lambda:np.zeros(6))
    at_node=defaultdict(lambda:np.zeros(6))
    for t in op.getEleTags():
        ids=op.eleNodes(t)
        if not any(i in x and x[i][2]==z0 for i in ids): continue
        values=np.reshape(op.eleForce(t),(len(ids),6))
        for i,v in zip(ids,values):
            if i in x and x[i][2]==z0:
                assembled[group.get(t,'other')]+=_wrench(i,v)
                at_node[i]+=v
    zero=np.zeros(6)
    support=sum(_wrench(i,r) for i,r in reactions.items())
    discrepancy=sum(assembled.values())-support
    worst=max(np.max(np.abs(v-reactions.get(i,zero))) for i,v in at_node.items())
    assert set(base)<=at_node.keys()
    wall=sum(contributions.values())
    steel=sum(_component(v) for _,v in p36)
    assert abs(wall-_component(assembled['concrete']+assembled['web']))<1.e-6
    assert abs(steel-_component(assembled['web']))<1.e-6
    beam={i:float(op.eleForce(t)[2]) for i,t in hinges.items()}
    nodal=defaultdict(lambda:np.zeros(3))
    for tags in plates.values():
        for t in tags:
            for i,v in zip(op.eleNodes(t),np.reshape(op.eleForce(t),(4,6))):
                nodal[i]+=v[:3]
    exchange={i:float(np.linalg.norm(v)) for i,v in nodal.items() if i not in base}
    peak=max(exchange,key=exchange.get,default=0)
    # For split central panels this gap is identically 0 (one shared junction).
    # For unsplit panels compare the existing X wall station with the straight Y edge.
    central=[]
    for plan in patch['splits']:
        lo,hi=[r[1] for r in plan['children']]
        for a,b,d in ((lo[0],hi[3],lo[3]),(lo[1],hi[2],lo[2])):
            if d in x:
                q,aa,bb=_dofs((d,a,b))
                t=(x[d][2]-x[a][2])/(x[b][2]-x[a][2])
                assert isclose(t, .625 if cut is None else 2.3/3.8)
                central.append(0. if subset['splits'] else 1000*np.linalg.norm(q-(1-t)*aa-t*bb))
    assert len(central)==2
    summary=dict(load=load,variant=variant,response_unit='rad' if load=='T' else 'm',response=response,K=force/response,
                 delta_K_pct=0.,cut_units='kNm' if load=='T' else 'kN',wall_cut=wall,plate_cut=steel,column_cut=_component(assembled['column']),
                 link_cut=_component(assembled['other']),support_cut=_component(support),
                 support_vs_load_rel=abs(1.-_component(support)/force),cut_error_force_kN=max(abs(discrepancy[:3])),
                 cut_error_moment_kNm=max(abs(discrepancy[3:])),cut_vs_support_rel=abs(_component(discrepancy))/force,
                 worst_base_dof_kN_or_kNm=worst,peak_cb_kN=max(map(abs,beam.values())),
                 max_change_cb_kN=0.,max_change_pier=0.,max_change_Fz_kN=0.,max_change_support_force_kN=0.,
                 peak_plate_node=peak,peak_plate_node_kN=exchange.get(peak,0.),central_gap_mm=max(central),
                 slab_gap_mm=max(gap['wall-slab']),corner_gap_mm=max(gap['wall-corner']),
                 max_slab_tie_kN=max(link_force['wall-slab'],default=0.),max_corner_tie_kN=max(link_force['wall-corner'],default=0.),
                 force_error_kN=max(abs(residual[:3])),moment_error_kNm=max(abs(residual[3:])),free_node_error_kN=free)
    return summary,contributions,reactions,beam

def _coupon(shape,shapes):
    # Reversed shear under displacement control. Hold the rotations as in the project test.
    # The plate is tested separately. The response contains no bond or interface spring.
    axis,width,height=shape
    dof=1 if axis=='X' else 2
    op.wipe()
    op.model('basic','-ndm',3,'-ndf',6)
    for i,(s,z) in enumerate(((0.,0.),(width,0.),(width,height),(0.,height)),1):
        op.node(i,*((s,0.,z) if dof==1 else (0.,s,z)))
        fixed=[1]*6
        if i>2: fixed[dof-1]=0
        op.fix(i,*fixed)
    web.place(op,{0:[1,2,3,4]},{0:.036})
    op.timeSeries('Linear',1)
    op.pattern('Plain',1,1)
    for i in (3,4):
        force=[0.]*6
        force[dof-1]=.5
        op.load(i,*force)
    op.constraints('Transformation')
    op.numberer('RCM')
    op.system('UmfPack')
    op.test('NormDispIncr',1.e-10,30)
    op.algorithm('Newton')
    step=.008/200*height
    op.integrator('DisplacementControl',3,dof,step)
    op.analysis('Static','-noWarnings')
    elastic=web.E/2/(1+web.POISSON)*width*.036/height
    strength=web.FY*1.e3/sqrt(3)*width*.036
    def _advance(num):
        if op.analyze(num)!=0: raise RuntimeError((shape,num))
        assert abs(op.nodeDisp(3,dof)-op.nodeDisp(4,dof))<1.e-8
        return op.getTime()
    k=_advance(1)/step
    peak=_advance(199)
    drift=op.nodeDisp(3,dof)/height
    op.integrator('DisplacementControl',3,dof,-step)
    rev=_advance(400)
    op.integrator('DisplacementControl',3,dof,step)
    back=_advance(400)
    return dict(axis=axis,width_m=width,height_m=height,parent_count=shapes['parent',*shape],edges_count=shapes['edges',*shape],
                GtL_H_kN_m=elastic,K_kN_m=k,initial_ratio=k/elastic,peak_drift=drift,
                von_Mises_kN=strength,first_kN=peak,yield_ratio=peak/strength,
                reverse_kN=rev,reverse_ratio=rev/strength,return_kN=back,recovered_ratio=back/strength)

def _study(ctx):
    probes=[]
    detail=[]
    for load in ('X','Y','T','Z'):
        for variant in ('Edges','NoSlabTies','NoCornerTies','Unsplit','Tied','Parent','NoWeb'):
            result,parts,supports,beam=_solve(ctx,variant,load)
            if variant=='Edges':
                ref,rc,rs,rb=result,parts,supports,beam
            result['delta_K_pct']=100*(result['K']/ref['K']-1.)
            result['max_change_pier']=max(abs(parts[k]-rc[k]) for k in rc)
            result['max_change_cb_kN']=max(abs(beam[k]-rb[k]) for k in rb)
            result['max_change_Fz_kN']=max(abs(supports[k][2]-rs[k][2]) for k in rs)
            result['max_change_support_force_kN']=max(np.linalg.norm(supports[k][:3]-rs[k][:3]) for k in rs)
            probes.append(result)
            for kind,source,original,unit in [('pier',parts,rc,result['cut_units']),('coupling',beam,rb,'kN')]:
                for k in sorted(source):
                    detail.append(dict(load=load,variant=variant,source=kind,object=k,unit=unit,
                                       signed=source[k],edges=original[k],delta=source[k]-original[k]))
            # Identify the largest change in the Euclidean norm of the support force difference.
            key=max(rs,key=lambda k:np.linalg.norm(supports[k][:3]-rs[k][:3]))
            for d,axis in enumerate(('Fx','Fy','Fz','Mx','My','Mz')):
                detail.append(dict(load=load,variant=variant,source='max_change_support_'+axis,object=key,
                                   unit='kN' if d<3 else 'kNm',signed=supports[key][d],edges=rs[key][d],
                                   delta=supports[key][d]-rs[key][d]))
            print(load,variant,round(result['delta_K_pct'],5),flush=True)
    return probes,detail

def _run():
    inventory=[]
    for k in range(7):
        r,s,inp=_read(k)
        inventory.append(r)
        if k==0:
            shapes=s
            ctx=_first_storey(inp)
        assert s==shapes and r['shared_patch_sha256']==inventory[0]['shared_patch_sha256']
    unique=sorted(set(shape[1:] for shape in shapes))
    coupons=[_coupon(shape,shapes) for shape in unique]
    probes,detail=_study(ctx)
    op.wipe()
    _write('Inventory.csv',inventory)
    _write('Plate.csv',coupons)
    _write('Patch.csv',probes)
    _write('Actions.csv',detail)
    files=['Inventory.csv','Plate.csv','Patch.csv','Actions.csv','check.py','verify.py']
    code=['model/assembly','model/elastic_wall_edges','model/lintel_beam_hinge','model/wall_effective_stiffness',
          'model/common_sections','model/support_case_contract','model/input_identity','nonlinear_time_history/wall_steel_plates',
          'shared/shell_actions','sections/coupling_beam_hinge','nbc105/constants','nbc105/reinforcement_design']
    keys={f'./{v}':_sha(D/v) for v in files}
    keys.update({f'components/{v}.py':_sha(Path(f'components/{v}.py')) for v in code})
    notes=dict(study=BASE.name,history_gate='HOLD',source_checked='CASE_AND_PLAN_HASH',numerically_converged='PROBES_ONLY',
               etabs_opensees_matched='NOT_VERIFIED',experiment_validated='NOT_VERIFIED',code_accepted='NOT_VERIFIED',
               source_EDB_and_workbook='NO_MATCH_ESTABLISHED',opensees=op.version(),python=sys.version.split()[0],numpy=np.__version__,
               hashes=keys)
    (D/'Run.json').write_text(json.dumps(notes,indent=2,allow_nan=False)+'\n',encoding='utf-8')

if __name__=='__main__':
    _run()
