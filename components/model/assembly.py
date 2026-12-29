# THESIS MODEL-AUDIT NOTE (2026-11-03; see docs/00_THESIS_ACCEPTANCE_GATES.md).
# ETABS export geometry/loads alone do not establish project reinforcement or material calibration.
# Nonlinear wall quad -> E-SFI mapping requires local axis, node-order and opening tests.
# Sources: Kolozvari et al. (2023), DOI:10.1016/j.engstruct.2023.116700;
# PEER 2015/12. Model-specific calibration and full-record convergence remain unverified.
"""Assemble ETABS source audits into one connected model and role-specific entries.

Units: kN, m, s. Source audits remain immutable. The elastic model is a
conversion/check model; a separate nonlinear entry requires calibrated inputs.
CSI GetWall returns WallPropType, ShellType, MatProp, Thickness, ..., ret:
https://docs.csiamerica.com/help-files/etabs-api-2015/html/0fadb96f-4292-6541-f6ed-ab95e8ec92b6.htm
ShellMITC4 node/section convention:
https://openseespydoc.readthedocs.io/en/latest/src/ShellMITC4.html
Beam consistent loads below integrate cubic Hermite displacement functions;
end moments are retained, unlike the old endpoint-force-only load audit.
"""

__release__ = '134'
from OpenSees_Timing_V130 import timed_outputs
from pathlib import Path


def _runtime_repo_root():
    """Actual project root under both direct imports and root exec facades.

    Root compatibility facades execute component source with __file__ still
    naming the facade. Their _component_source points to the real module.
    """
    return Path(globals().get("_component_source", __file__)).resolve().parents[2]
import ast
import csv
import io
import json
import math
import os
import shutil
import hashlib
import time
from components.nbc105.constants import GRAVITY_M_S2
from components.shared.shell_actions import FLOOR_SHELL
from components.nbc105.constants import NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as _T5_1  # Table 5-1, printed p. 30

MANIFEST = 'OpenSees_Export_Manifest_V118.json'


def _validate_insertion_point(insertion, obj):
    """CSI: CardinalPoint, Mirror2, StiffTransform, Offset1, Offset2, CSys, ret.

    With StiffTransform=False the insertion assignment is graphical only.
    CSI reference: https://docs.csiamerica.com/help-files/etabs-api-2015/html/af52715a-299d-b81c-7372-03fef249e45f.htm
    Preserve structural offsets as an explicit blocker until mapped to target
    rigid constraints; silently centering them would change member stiffness.
    """
    if not insertion:
        return
    if (not isinstance(insertion, (list, tuple)) or len(insertion) != 7
            or insertion[-1] != 0
            or any(not isinstance(v, (list, tuple)) or len(v) != 3 for v in insertion[3:5])):
        raise ValueError(f'Frame {obj}: invalid or failed ETABS GetInsertionPoint response')
    if not isinstance(insertion[2], (bool, int)) or insertion[2] not in (False, True):
        raise ValueError(f'Frame {obj}: invalid StiffTransform flag')
    if not insertion[2]:
        return  # Display-only cardinal point and offsets do not alter stiffness.
    if int(insertion[0]) not in (5, 10, 11) or any(abs(float(v)) > 1e-8 for a in insertion[3:5] for v in a):
        raise ValueError(f'Frame {obj}: StiffTransform=True requires structural insertion-offset conversion; provide reviewed target offsets')


def _read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def _write(path, value):
    with Path(path).open('w', encoding='utf-8', newline='\n') as f:
        f.write(value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False))


def _write_element_map(path, element_map):
    """Replace the map in one step, and only when it changed, because other stages may be hashing it."""
    text = json.dumps(element_map, indent=2, ensure_ascii=False)
    if path.is_file() and path.read_bytes() == text.encode('utf-8'):
        return
    partial = path.with_name(f'{path.name}.{os.getpid()}.tmp')
    _write(partial, text)
    os.replace(partial, path)


def _dot(a,b): return sum(x*y for x,y in zip(a,b))
def _sub(a,b): return [x-y for x,y in zip(a,b)]
def _cross(a,b): return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def _unit(a):
    norm=math.sqrt(_dot(a,a))
    if norm<1e-12: raise ValueError('Zero-length member/vector')
    return [x/norm for x in a]


def _positive(x,label):
    x=float(x)
    if not math.isfinite(x) or x<=0: raise ValueError(f'Missing/invalid positive {label}')
    return x


def _wall_panel_nodes(points, object_id):
    """Order a wall quad bottom-first with a deterministic counterclockwise normal."""
    low=min(q[2] for q in points)
    bottom=[i for i,q in enumerate(points) if abs(q[2]-low)<1e-7]
    if len(bottom)!=2:
        raise ValueError(f'Wall {object_id}: inclined/non-horizontal bottom edge needs explicit panel mapping')
    if (bottom[0]+1)%4 not in bottom:
        points=list(reversed(points))
        bottom=[i for i,q in enumerate(points) if abs(q[2]-low)<1e-7]
    candidates=[i for i in bottom if (i+1)%4 in bottom]
    if not candidates:
        raise ValueError(f'Wall {object_id}: bottom nodes are not adjacent in quad ordering')
    start=candidates[0]
    points=points[start:]+points[:start]
    # Code conservatively represents strictly vertical wall panels. Width
    # is assigned by i-j in E_SFI_MVLEM_3D (not by member diagonal).
    bottom_vector=_sub(points[1],points[0])
    height_vector=_sub(points[3],points[0])
    if abs(bottom_vector[2])>1e-7 or math.hypot(height_vector[0],height_vector[1])>1e-7 or height_vector[2]<=1e-7:
        raise ValueError(f'Wall {object_id}: E-SFI quad must have horizontal i-j width and vertical i-l height')
    normal=_cross(_sub(points[1],points[0]),_sub(points[3],points[0]))
    dominant=max(range(3),key=lambda i:abs(normal[i]))
    if normal[dominant]<0:
        points=[points[1],points[0],points[3],points[2]]
    return points


def _material_table(folder,errors=None):
    """Read ETABS_Materials.csv; record skipped rows in errors (assembly_errors) when given."""
    p=folder/'ETABS_Materials.csv'
    result={}
    def note(name,why):
        if errors is not None: errors.append(f'ETABS material row {name!r} skipped: {why}')
    if p.exists():
        with p.open(encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f):
                try:
                    iso=ast.literal_eval(r['isotropic']); wm=ast.literal_eval(r['weight_mass'])
                    if iso[-1]==0 and wm[-1]==0:
                        result[r['name']]=dict(E=float(iso[0]),nu=float(iso[1]),weight=float(wm[0]))
                    else:
                        note(r.get('name'),f'API return code nonzero (isotropic={iso[-1]}, weight_mass={wm[-1]})')
                except (ValueError,TypeError,KeyError,SyntaxError,IndexError) as exc:
                    note(r.get('name'),f'unparseable ({type(exc).__name__}: {exc})')
    return result


def _area_property(row,materials):
    # Recover saved V116 wall audits using the preserved raw successful API
    # result. Do not accept the old material='1', thickness=None decoding.
    wall=str(row.get('property_type','')).lower()=='wall'
    material=row.get('material_name'); thickness=row.get('thickness_m')
    for name,raw in (row.get('raw_property_api') or {}).items():
        if (wall and name.startswith('GetWall')) or (not wall and name.startswith('GetSlab')):
            try:
                a=ast.literal_eval(raw) if isinstance(raw,str) else raw
                if len(a)>=8 and a[-1]==0 and isinstance(a[2],str):
                    material=a[2]; thickness=a[3]; break
            except (ValueError,SyntaxError,TypeError): pass
    mv=row.get('material_values') or {}
    # Fresh assignment material values outrank an older auxiliary CSV.
    current=dict(E=mv.get('E'),nu=mv.get('poisson_ratio'),weight=mv.get('weight_per_volume'))
    valid_current=all(current[k] is not None for k in ('E','nu','weight')) and float(current['E'])>0 and float(current['weight'])>0
    mat=current if valid_current else materials.get(material) or current
    return dict(property=row.get('assigned_property'),material=material,
                thickness=_positive(thickness,'area thickness'),E=_positive(mat['E'],'area E'),
                nu=float(mat['nu']),weight=_positive(mat['weight'],'area unit weight'))


def _resolve_refined_wall_supports(source_supports, source_nodes, nodes, topology,
                                   policy="SOURCE_ONLY", confirmed_edge_extension=False):
    """Derive wall mesh restraints from original ETABS supports without inventing BCs.

    SOURCE_ONLY: restraint assigned only to original, surviving ETABS nodes.
    EDGE_PROPAGATE_CONFIRMED: allow adding restraints at intermediate shell
    mesh joints if native ETABS wall auto-mesh restraint propagation is
    explicitly reviewed and confirmed on the source EDB.

    [REF CSI ETABS Wall Auto Mesh Options: Add Restraints/Constraints on Edge
    if Corners have Restraints/Constraints]
    """
    if policy not in ("SOURCE_ONLY", "EDGE_PROPAGATE_CONFIRMED"):
        raise ValueError("Unknown wall base restraint policy "+str(policy))
    supported={str(tag):list(flags) for tag,flags in source_supports.items()
               if int(tag) in nodes}
    extended=[]
    if policy=="SOURCE_ONLY":
        return supported,extended
    if confirmed_edge_extension is not True:
        raise ValueError("Wall mesh restraint propagation requires explicit ETABS confirmation")
    for e in topology["elements"]:
        if e.get("dimension")!="area_polygon":continue
        # Wall and floor edge-restraint assignments are independent in ETABS.
        # Legacy source quads lack categories; require nonhorizontal geometry
        # as well before applying this explicitly WALL-only policy.
        if e.get("category") not in (None,"SHEAR WALL"):continue
        ns=e["node_tags"]
        elevations=[source_nodes[int(n)][2] for n in ns]
        if max(elevations)-min(elevations)<1e-7:continue
        for a,b in zip(ns,ns[1:]+ns[:1]):
            if source_supports.get(str(a))!=[1]*6 or source_supports.get(str(b))!=[1]*6:
                continue
            p,q=source_nodes[int(a)],source_nodes[int(b)]
            v=_sub(q,p);l2=_dot(v,v)
            if l2<=1e-18:raise ValueError("Zero-length wall source edge")
            for n,r in nodes.items():
                if str(n) in supported:continue
                t=_dot(_sub(r,p),v)/l2
                if 1e-7<t<1.-1e-7 and math.dist(r,[p[k]+t*v[k] for k in range(3)])<1e-7:
                    supported[str(n)]=[1]*6
                    extended.append(int(n))
    return supported,sorted(set(extended))


def _gravity_wall_support_strategy(data, topology, strategy):
    """Choose a gravity-only wall-base restraint strategy without changing exported data.

    [REF docs/review/GRAVITY_ETABS_COMPARISON.md] Compare ETABS source-point
    restraints against a separate idealized continuous fixed wall-base line.
    """
    if strategy not in ('ETABS_SOURCE_SUPPORTS', 'CONTINUOUS_WALL_BASE_FIXED'):
        raise ValueError('Unknown gravity wall support strategy '+str(strategy))
    original={str(tag):list(flags) for tag,flags in data['supports'].items()}
    if strategy=='ETABS_SOURCE_SUPPORTS':
        if data.get('added_wall_mesh_support_tags'):
            raise ValueError('ETABS source-only comparison requires a SOURCE_ONLY rebuilt export')
        return original,[]
    # This is a fixed-base IDEALIZATION, not an independently validated
    # raft/soil interaction model. Propagate restraints only on horizontal
    # source WALL edges at the foundation elevation with two supported ends.
    source_nodes={int(n['opensees_node_tag']):list(map(float,n['coordinates_m']))
                  for n in topology.get('node_map',[])}
    nodes={int(k):list(map(float,v)) for k,v in data['nodes'].items()}
    base_z=float(data['base_z_m'])
    original_tags=set(source_nodes)
    added=set()
    for e in topology.get('elements',[]):
        if e.get('dimension')!='area_polygon':continue
        # Only vertical wall faces, not slabs or arbitrary area mesh regions.
        pts=[source_nodes.get(int(n)) for n in e.get('node_tags',[])]
        if not pts or any(p is None for p in pts):continue
        if max(p[2] for p in pts)-min(p[2] for p in pts)<1e-7:continue
        ns=e['node_tags']
        for a,b in zip(ns,ns[1:]+ns[:1]):
            a=int(a);b=int(b)
            p,q=source_nodes[a],source_nodes[b]
            if abs(p[2]-base_z)>1e-7 or abs(q[2]-base_z)>1e-7:continue
            if original.get(str(a))!=[1]*6 or original.get(str(b))!=[1]*6:
                continue
            edge=_sub(q,p);length2=_dot(edge,edge)
            if length2<=1e-16:raise ValueError('Degenerate wall foundation edge')
            for n,r in nodes.items():
                if n in original_tags or str(n) in original:continue
                if abs(r[2]-base_z)>1e-7:continue
                t=_dot(_sub(r,p),edge)/length2
                if 1e-7<t<1-1e-7 and math.dist(
                    r,[p[i]+t*edge[i] for i in range(3)])<1e-7:
                    original[str(n)]=[1]*6
                    added.add(n)
    return original,sorted(added)


def _frame_property(row,native_sections=None):
    b=_positive(row.get('width_m'),'frame width'); h=_positive(row.get('depth_m'),'frame depth')
    if str(row.get('section_type','')).startswith('tube'):
        tf=_positive(row.get('tube_flange_thickness_m'),'SHS flange thickness')
        tw=_positive(row.get('tube_web_thickness_m'),'SHS web thickness')
        if min(b-2*tw,h-2*tf)<=0: raise ValueError('Invalid SHS inside dimensions')
        area=b*h-(b-2*tw)*(h-2*tf)
        iy=(b*h**3-(b-2*tw)*(h-2*tf)**3)/12
        iz=(h*b**3-(h-2*tf)*(b-2*tw)**3)/12
        j=4*((b-tw)*(h-tf))**2/(2*(b-tw)/tf+2*(h-tf)/tw)
        section=str(row['assigned_section'])
        native=(native_sections or {}).get(section)
        if native is not None:
            # Use unmodified geometric section props. ETABS stiffness
            # modifiers are handled independently; never multiply weight
            # density or A by bending modifiers.
            area=_positive(native.get('A'),'ETABS SHS gross section area')
            iy=_positive(native.get('Iy'),'ETABS SHS I22')
            iz=_positive(native.get('Iz'),'ETABS SHS I33')
            j=_positive(native.get('J'),'ETABS SHS torsional constant')
    else:
        if not str(row.get('section_type','')).startswith('rectangle'): raise ValueError('Unsupported frame section family')
        area=b*h; iy=b*h**3/12; iz=h*b**3/12
        a,c=max(b,h),min(b,h)
        j=a*c**3*(1/3-.21*(c/a)*(1-c**4/(12*a**4)))
    return dict(section=row['assigned_section'],A=area,Iy=iy,Iz=iz,J=j,
                E=_positive(row.get('E_kN_m2'),'frame E'),G=_positive(row.get('G_kN_m2'),'frame G'),
                weight=_positive(row.get('weight_per_volume'),'frame unit weight'))


@timed_outputs('ETABS source metadata','output')
def extract_source_metadata(sap, topology, frame_rows, output):
    """Read support, orientation, releases and offsets without modifying ETABS. [REF docs/source/components/model/assembly.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    data=dict(supports={},frames={},point_loads=[],additional_point_masses={},pattern_types={},errors=[])
    try: data['present_units']=int(sap.GetPresentUnits())
    except Exception as exc: data['errors'].append(f'ETABS present units: {exc}')
    try:
        names=list(sap.LoadPatterns.GetNameList())
        if names[-1]!=0: raise ValueError('GetNameList returned nonzero')
        for name in names[1]:
            result=list(sap.LoadPatterns.GetLoadType(name))
            if result[-1]==0: data['pattern_types'][str(name)]=int(result[0])
    except Exception as exc: data['errors'].append(f'Load-pattern types: {exc}')
    for n in topology.get('node_map',[]):
        try:
            a=list(sap.PointObj.GetRestraint(str(n['etabs_point_name'])))
            flags=next(list(v) for v in a if isinstance(v,(tuple,list)) and len(v)==6)
            if a[-1]!=0: raise ValueError('GetRestraint returned nonzero')
            if any(flags): data['supports'][str(n['opensees_node_tag'])]=[int(bool(x)) for x in flags]
        except Exception as exc: data['errors'].append(f"Point {n['etabs_point_name']} restraint: {exc}")
        try:
            # CSI GetLoadForce: NumberItems, PointName, LoadPat, LcStep,
            # CSys, F1,F2,F3,M1,M2,M3,ret (Global loads transfer directly).
            a=list(sap.PointObj.GetLoadForce(str(n['etabs_point_name'])))
            if a[-1]!=0: raise ValueError('GetLoadForce returned nonzero')
            for k in range(int(a[0])):
                data['point_loads'].append(dict(node=int(n['opensees_node_tag']),pattern=str(a[2][k]),
                    step=int(a[3][k]),coordinate_system=str(a[4][k]),values=[float(a[j][k]) for j in range(5,11)]))
        except Exception as exc: data['errors'].append(f"Point {n['etabs_point_name']} force loads: {exc}")
        try:
            a=list(sap.PointObj.GetMass(str(n['etabs_point_name'])))
            values=next(list(v) for v in a if isinstance(v,(tuple,list)) and len(v)==6)
            if a[-1]==0 and any(values): data['additional_point_masses'][str(n['opensees_node_tag'])]=values
        except Exception as exc: data['errors'].append(f"Point {n['etabs_point_name']} explicit mass: {exc}")
    # Capture native section area and inertia in the source ETABS units.
    # SHS rounded corners must never be inferred from nominal sharp-corner
    # rectangular dimensions when native GetSectProps is available.
    data['frame_section_properties']={}
    for row in frame_rows:
        obj=str(row['etabs_object']); r={}
        for method in ('GetLocalAxes','GetReleases','GetInsertionPoint','GetEndLengthOffset'):
            try: r[method]=list(getattr(sap.FrameObj,method)(obj))
            except Exception as exc: r[method]=dict(error=str(exc))
        data['frames'][obj]=r
        section=str(row.get('assigned_section') or '').strip()
        if section and section not in data['frame_section_properties']:
            try:
                props=list(sap.PropFrame.GetSectProps(section))
                if len(props)!=13 or props[-1]!=0:
                    raise ValueError('GetSectProps returned unexpected shape/status '+str(props[-1:]))
                numeric=[float(x) for x in props[:-1]]
                if any(not math.isfinite(x) for x in numeric) or numeric[0]<=0:
                    raise ValueError('Nonfinite/nonpositive section area')
                data['frame_section_properties'][section]=dict(
                    A=numeric[0],As2=numeric[1],As3=numeric[2],
                    J=numeric[3],Iy=numeric[4],Iz=numeric[5],
                    source='ETABS PropFrame.GetSectProps',api_return=0)
            except Exception as exc:
                data['errors'].append('PropFrame.GetSectProps '+section+': '+str(exc))
    # CSI frame: [A,As2,As3,J,I22,I33,MASS,WEIGHT].
    # CSI shell: [f11,f22,f12,m11,m22,m12,v13,v23,MASS,WEIGHT].
    # Record native object AND property values, without modifying source EDB.
    # [REF docs/source/components/model/physical_weight_modifiers.py.md]
    try:
        from components.model.physical_weight_modifiers import extract_native_weight_modifiers
        native_modifiers=extract_native_weight_modifiers(sap,frame_rows)
        data['etabs_property_modifiers']=native_modifiers
        if native_modifiers['errors']:
            data['errors'].extend('GetModifiers: '+e for e in native_modifiers['errors'])
    except Exception as error:
        data['errors'].append('Native ETABS property mass/weight modifier extraction: '+str(error))
    try:
        a=list(sap.LinkObj.GetNameList()); data['source_link_count']=int(a[0]) if a[-1]==0 else None
    except Exception as exc: data['errors'].append(f'ETABS link objects: {exc}')
    _write(output,data)
    return data


def _uniform_breaks(lo,hi,size):
    """Interior points splitting [lo, hi] into equal parts no longer than size."""
    gap=hi-lo
    count=math.ceil(gap/size*(1-1e-6))
    if count<=1: return []
    return [lo+gap*k/count for k in range(1,count)]


def _seed_wall_refinement_lines(records, panel_lines, original, plane_points,
                                plane_resolution, size):
    """Add conforming wall refinement points to the coplanar seed set.

    Opt-in only (``wall_max_cell_size_m``); not called for the historical mesh.
    The mesher derives every panel's grid lines from all coplanar seed points,
    so a point added here becomes a mesh line in every panel whose plane
    contains it. Vertical: one global set of wall elevations (union of all
    wall horizontal lines, each gap split uniformly to <= size) is applied to
    any wall that has a vertical cell gap above ``size``; points are put on
    both vertical panel edges so walls meeting at a corner line share them.
    Horizontal: each wall-line interval longer than ``size`` is split
    uniformly; points are put on the bottom and top edges so the floor
    planes receive the same lines. New floor-edge grid points created by
    those lines are fed back so walls on other slab edges share them. The
    loop stops when no new point appears. Units: metres.
    [REF docs/source/components/model/assembly.py.md]
    """
    keys={tuple(round(x,8) for x in q) for q in original}
    def add(point):
        key=tuple(round(x,8) for x in point)
        if key in keys: return False
        keys.add(key); original.append(point)
        for axis in range(3):
            plane_points.setdefault((axis,int(round(point[axis]*plane_resolution))),[]).append(point)
        return True
    areas=[e for e in records if e.get('dimension')=='area_polygon']
    walls=[e for e in areas if e.get('category')=='SHEAR WALL']
    floors=[e for e in areas if e.get('category')=='FLOOR']
    if not walls: return 0
    def floor_edge_points():
        found=set(); points=[]
        for e in floors:
            obj,p,a,b,area,normal,uu,vv=panel_lines(e)
            for i,u in enumerate(uu):
                for j,v in enumerate(vv):
                    if i in (0,len(uu)-1) or j in (0,len(vv)-1):
                        xyz=[p[0][k]+a[k]*u+b[k]*v for k in range(3)]
                        key=tuple(round(x,8) for x in xyz)
                        if key not in found:
                            found.add(key); points.append((key,xyz))
        return points
    baseline_floor=({key for key,_ in floor_edge_points()} if floors else set())
    levels=set()
    for e in walls:
        obj,p,a,b,area,normal,uu,vv=panel_lines(e)
        levels.update(round(p[0][2]+b[2]*v,9) for v in vv)
    levels=sorted(levels); refined=set(levels)
    for lo,hi in zip(levels,levels[1:]):
        refined.update(round(z,9) for z in _uniform_breaks(lo,hi,size))
    refined=sorted(refined)
    # Horizontal refinement lines must reach EVERY storey of a wall plane:
    # once one panel adds a line, coplanar panels already see it and would
    # not add their own floor-edge points. Keep the line seeds separately.
    line_seeds={}; line_seed_list=[]
    def seed(point):
        line_seed_list.append(point)
        for axis in range(3):
            line_seeds.setdefault((axis,int(round(point[axis]*plane_resolution))),[]).append(point)
    def seeds_in_plane(panel,normal):
        axis=max(range(3),key=lambda index:abs(normal[index]))
        if any(abs(normal[k])>1e-12 for k in range(3) if k!=axis):
            return line_seed_list
        centre=int(round(panel[0][axis]*plane_resolution))
        found=[]
        for offset in (-1,0,1):
            found.extend(line_seeds.get((axis,centre+offset),()))
        return found
    added=0
    for _iteration in range(100):
        new=0
        for e in walls:
            obj,p,a,b,area,normal,uu,vv=panel_lines(e)
            width=math.sqrt(_dot(a,a)); height=b[2]
            ulines=set()
            for u0,u1 in zip(uu,uu[1:]):
                for u in _uniform_breaks(u0,u1,size/width):
                    ulines.add(u); seed([p[0][k]+a[k]*u for k in range(3)])
            for q in seeds_in_plane(p,normal):
                d=_sub(q,p[0])
                if abs(_dot(d,normal))>1e-7: continue
                u=_dot(d,a)/(width*width)
                if 1e-7<u<1-1e-7: ulines.add(u)
            for u in sorted(ulines):
                for v in (0.,1.):
                    new+=add([p[0][k]+a[k]*u+b[k]*v for k in range(3)])
            if any((v1-v0)*height>size*(1+1e-6) for v0,v1 in zip(vv,vv[1:])):
                z0=p[0][2]; z1=z0+height
                for z in refined:
                    if z0+1e-7<z<z1-1e-7:
                        v=(z-z0)/height
                        for u in (0.,1.):
                            new+=add([p[0][k]+a[k]*u+b[k]*v for k in range(3)])
        if floors:
            for key,xyz in floor_edge_points():
                if key not in baseline_floor and add(xyz):
                    new+=1; seed(xyz)
        added+=new
        if not new: return added
    raise RuntimeError('wall_max_cell_size_m refinement did not converge in 100 passes')


def _regular_panel_lines(points, category, spacing, levels):
    """Use one horizontal lattice and preserve opening elevations on both wall directions.

    [REF docs/source/components/model/assembly.py.md]
    """
    axes, lines = [], []
    for end in (points[1], points[3]):
        vector = _sub(end, points[0])
        active = [k for k in range(3) if abs(vector[k]) > 1e-8]
        if len(active) != 1:
            raise ValueError("Regular floor grid needs axis-aligned rectangular panels")
        axis = active[0]
        axes.append(axis)
        lo, hi = sorted((points[0][axis], end[axis]))
        if axis == 2:
            knots = [lo, *(z for z in levels if lo + 1e-7 < z < hi - 1e-7), hi]
            zvals = {0., 1.}
            for bottom, top in zip(knots, knots[1:]):
                count = max(1, math.ceil((top-bottom)/spacing[2] - 1e-9))
                for j in range(1, count + 1):
                    z = bottom + j*(top-bottom)/count
                    if lo + 1e-7 < z < hi - 1e-7:
                        zvals.add((z-points[0][axis])/vector[axis])
            lines.append(sorted(zvals))
        else:
            pitch = spacing[axis]
            count = round((hi-lo)/pitch)
            if count < 1 or abs(count*pitch-(hi-lo)) > 1e-7:
                raise ValueError("Source edge cannot be divided by regular floor grid spacing")
            lines.append([j/count for j in range(count+1)])
    if (category == 'FLOOR' and set(axes) != {0, 1}) or (
            category == 'SHEAR WALL' and (axes[0] not in (0, 1) or axes[1] != 2)):
        raise ValueError("Expected horizontal floors and vertical wall panels")
    return lines


def _mesh_areas(source_nodes, records, area_rows, materials, floor_subdivisions=4,
                wall_max_cell_size_m=None, regular_grid_m=None):
    """Conforming rectangular grid over each source parallelogram.

    By default all coplanar source-node coordinate lines are used, even when a node is
    outside the individual panel. Adjacent panels therefore share subdivisions.
    No source opening is filled; each mesh cell belongs to an existing polygon.

    With regular_grid_m=(dx, dy, max_dz), equally spaced plan lines replace
    source-panel subdivisions. Both wall families use the same height breaks.

    ``wall_max_cell_size_m`` (default ``None`` = historical mesh) optionally
    adds conforming wall refinement lines so no SHEAR WALL cell edge exceeds
    the limit, matching ETABS 'Analysis - Wall Mesh Settings'.
    [REF docs/source/components/model/assembly.py.md]
    """
    from components.model.source_node_identity import unique_coordinate_lookup
    from components.model.shell_mesh_quality import validate_wall_max_cell_size
    wall_max_cell_size_m=validate_wall_max_cell_size(wall_max_cell_size_m)
    nodes=dict(source_nodes)
    lookup=unique_coordinate_lookup(nodes)
    if not nodes:
        raise ValueError("Cannot mesh ETABS area panels without source nodes")
    next_node=max(nodes)+1000; shells=[]; by_object={}
    original=list(source_nodes.values())
    if regular_grid_m is not None:
        if (not isinstance(regular_grid_m, (list, tuple)) or len(regular_grid_m) != 3
                or any(type(step) not in (int, float) or not math.isfinite(step) or step <= 0
                       for step in regular_grid_m)):
            raise ValueError("regular_grid_m requires positive finite X, Y and maximum Z spacings")
        if wall_max_cell_size_m is not None:
            raise ValueError("Choose either a regular floor and wall grid or wall_max_cell_size_m")
        levels = sorted({round(p[2], 8) for p in original})
        for p in original:
            if any(round(p[k], 8) != round(round(p[k]/step)*step, 8)
                   for k,step in enumerate(regular_grid_m[:2])):
                raise ValueError(f"Off-grid source joint {p} requires a compatible regular grid")
    # Discrete cell counts are exact integers, not truncated floating values.
    # Keep source-model assembly's wider 2..16 valid range, separate from the
    # GUI's explicit comparative mesh family (4/8/16).
    if type(floor_subdivisions) is int:
        pass
    elif isinstance(floor_subdivisions, str) and floor_subdivisions in (
            str(value) for value in range(2, 17)):
        floor_subdivisions=int(floor_subdivisions)
    else:
        raise ValueError('floor_subdivisions must be an exact integer 2..16')
    if not 2<=floor_subdivisions<=16:raise ValueError('floor_subdivisions must be 2..16; one corner-only slab cell cannot resolve beam-span load transfer')
    # Seed the complete floor plane before meshing any panel. Adjacent slabs,
    # supporting walls and frame segments share these coordinates.
    for record in (records if regular_grid_m is None else ()):
        if record.get('dimension')!='area_polygon' or record.get('category')!='FLOOR':continue
        points=[source_nodes[int(n)] for n in record['node_tags']]
        if len(points)!=4:continue
        for i in range(floor_subdivisions+1):
            for j in range(floor_subdivisions+1):
                u=i/floor_subdivisions;v=j/floor_subdivisions
                original.append([points[0][k]+u*(points[1][k]-points[0][k])+v*(points[3][k]-points[0][k]) for k in range(3)])

    # Pre-index exactly axis-aligned source planes. Previously every source/grid
    # point on every storey was rechecked for each panel (quadratic in panel
    # and mesh point counts). We MUST retain coplanar points outside a panel:
    # their projected u or v values propagate conforming mesh lines.
    plane_points = {}
    plane_resolution = 1_000_000  # 1 µm bins; use +/- one bin at query
    for _point in original:
        for _axis in range(3):
            _key = (_axis, int(round(_point[_axis] * plane_resolution)))
            plane_points.setdefault(_key, []).append(_point)

    def _coplanar_candidates(panel, normal):
        _axis = max(range(3), key=lambda index: abs(normal[index]))
        # A nearly axis-aligned panel may still be measurably tilted over a
        # long span; only use constant-coordinate buckets for an exactly
        # axis-aligned normal. All other planes retain full-scan semantics.
        if any(abs(normal[k]) > 1e-12 for k in range(3) if k != _axis):
            return original  # preserve exact semantics for inclined planes
        _center = int(round(panel[0][_axis] * plane_resolution))
        result = []
        for _offset in (-1, 0, 1):
            result.extend(plane_points.get((_axis, _center + _offset), ()))
        return result

    def _panel_lines(e):
        obj=str(e['etabs_object']); ns=e['node_tags']
        if len(ns)!=4: raise ValueError(f'Area {obj}: only four-node polygons are supported')
        p=[nodes[int(n)] for n in ns]; a=_sub(p[1],p[0]); b=_sub(p[3],p[0]); cross=_cross(a,b)
        if e['category']=='SHEAR WALL':
            # E-SFI requires bottom-first, counterclockwise node ordering.
            p=_wall_panel_nodes(p,obj); a=_sub(p[1],p[0]); b=_sub(p[3],p[0]); cross=_cross(a,b)
        area=math.sqrt(_dot(cross,cross)); normal=_unit(cross)
        if math.dist([p[1][i]+p[3][i]-p[0][i] for i in range(3)],p[2])>1e-6:
            raise ValueError(f'Area {obj}: non-parallelogram needs the ETABS analysis mesh; no guessed triangulation')
        aa,bb,ab=_dot(a,a),_dot(b,b),_dot(a,b); det=aa*bb-ab*ab
        if det<=1e-12: raise ValueError(f'Area {obj}: degenerate geometry')
        if regular_grid_m is not None:
            uu,vv=_regular_panel_lines(p,e['category'],regular_grid_m,levels)
            return obj,p,a,b,area,normal,uu,vv
        uvals={0.,1.}; vvals={0.,1.}
        for q in _coplanar_candidates(p,normal):
            d=_sub(q,p[0])
            if abs(_dot(d,normal))>1e-7: continue
            u=(_dot(d,a)*bb-_dot(d,b)*ab)/det; v=(_dot(d,b)*aa-_dot(d,a)*ab)/det
            if 1e-7<u<1-1e-7: uvals.add(round(u,9))
            if 1e-7<v<1-1e-7: vvals.add(round(v,9))
        return obj,p,a,b,area,normal,sorted(uvals),sorted(vvals)

    if wall_max_cell_size_m is not None:
        _seed_wall_refinement_lines(records,_panel_lines,original,plane_points,
                                    plane_resolution,wall_max_cell_size_m)

    _mesh_clock=time.perf_counter()
    _mesh_panels=0
    for e in records:
        if e['dimension']!='area_polygon': continue
        _mesh_panels+=1
        if _mesh_panels%75==0:
            print(f"[ASSEMBLY HEARTBEAT] mesh_panels={_mesh_panels}; "
                  f"shell_cells={len(shells)}; "
                  f"mesh_elapsed_s={time.perf_counter()-_mesh_clock:.2f}",flush=True)
        obj,p,a,b,area,normal,uu,vv=_panel_lines(e); grid={}
        prop=_area_property(area_rows[obj],materials)
        for i,u in enumerate(uu):
            for j,v in enumerate(vv):
                xyz=[p[0][k]+a[k]*u+b[k]*v for k in range(3)]; key=tuple(round(x,8) for x in xyz)
                if key not in lookup:
                    while next_node in nodes: next_node+=1
                    lookup[key]=next_node; nodes[next_node]=xyz; next_node+=1
                grid[i,j]=lookup[key]
        children=[]
        for i in range(len(uu)-1):
            for j in range(len(vv)-1):
                cell=[grid[i,j],grid[i+1,j],grid[i+1,j+1],grid[i,j+1]]
                if len(set(cell)) < 4:
                    # Two generated lines can map to the same coordinates at
                    # the solver node precision. Omit a fully collapsed strip.
                    # A single collapsed edge changes topology and needs review.
                    width = (uu[i+1] - uu[i]) * math.sqrt(_dot(a, a))
                    height = (vv[j+1] - vv[j]) * math.sqrt(_dot(b, b))
                    collapsed_width = cell[0] == cell[1] and cell[3] == cell[2] and width <= 2e-8
                    collapsed_height = cell[0] == cell[3] and cell[1] == cell[2] and height <= 2e-8
                    if collapsed_width or collapsed_height:
                        continue
                    raise ValueError(f"Area {obj}: shell cell has a collapsed edge at node tags {cell}.")
                if e['category']=='FLOOR' and normal[2]<0: cell.reverse()
                child=dict(object=obj,nodes=cell,category=e['category'],properties=prop,
                           area=area*(uu[i+1]-uu[i])*(vv[j+1]-vv[j]))
                shells.append(child); children.append(child)
        by_object[obj]=children
    return nodes,shells,by_object


def _basis(p,q,angle=0.):
    x=_unit(_sub(q,p)); ref=[1.,0.,0.] if abs(x[2])>.99 else [0.,0.,1.]
    y=_unit(_cross(ref,x)); z=_cross(x,y)
    c,s=math.cos(math.radians(angle)),math.sin(math.radians(angle))
    return x,[c*y[i]+s*z[i] for i in range(3)],[-s*y[i]+c*z[i] for i in range(3)]


def _consistent_segment_load(length,basis,start,end,w0,w1):
    """Global 12-vector from a signed line load on a segment subinterval."""
    local=[0.]*12
    # Three-point Gauss integrates Hermite (degree 3) times linear pressure.
    for xi,weight in ((-math.sqrt(3/5),5/9),(0.,8/9),(math.sqrt(3/5),5/9)):
        at=(start+end)/2+xi*(end-start)/2; t=at/length
        f=(at-start)/(end-start); w=[w0[i]+f*(w1[i]-w0[i]) for i in range(3)]
        wx,wy,wz=[_dot(w,axis)*weight*(end-start)/2 for axis in basis]
        n1,n2,n3,n4=1-3*t*t+2*t**3,length*(t-2*t*t+t**3),3*t*t-2*t**3,length*(-t*t+t**3)
        for index,value in ((0,(1-t)*wx),(6,t*wx),(1,n1*wy),(7,n3*wy),(5,n2*wy),(11,n4*wy),
                            (2,n1*wz),(8,n3*wz),(4,-n2*wz),(10,-n4*wz)):
            local[index]+=value
    return [sum(local[offset+k]*basis[k][j] for k in range(3))
            for offset in (0,3,6,9) for j in range(3)]


def package_runtime(runtime_dir, folder):
    """Copy the active code and reference bundles into the export's runtime folder.

    [REF docs/source/components/model/assembly.py.md]
    """
    runtime_dir, folder = Path(runtime_dir), Path(folder)
    runtime=folder/'OpenSees_Runtime_V118'; runtime.mkdir(exist_ok=True)
    if (runtime_dir/'components').is_dir() and (runtime_dir/'components').resolve()!=(runtime/'components').resolve():
        shutil.copytree(runtime_dir/'components',runtime/'components',dirs_exist_ok=True)
    from components.model.lintel_beam_hinge import ETABS_DEMAND, OBJECT_REGISTER
    from components.sections.taylor_workbook import TEMPLATE_PATH, TEMPLATE_SHA256
    from components.shared.file_hashing import sha256_file
    # The case-local viewer replays the published study even if the checkout moves.
    # [REF docs/source/components/model/anchored480.py.md]
    reference = Path("REPORTS/STUDIES/Size480_Clearance")
    fixed = [reference/(key+".csv") for key in ("Sections", "TransferTrial", "SourceAnchorage",
             "WallChecks", "Diagonals", "Linear")] if (folder/"SourceBars480.json").is_file() else []
    from components.sections.retained_fvd import BUNDLE
    sizing = [BUNDLE / file.name for file in (runtime_dir / BUNDLE).glob("*") if file.is_file()]
    # The design worker imports the inverted-V rating module even for a layout with zero legs.
    rating = [Path("tools/kobe_recovery") / (name + ".py")
              for name in ("apex_projection", "diagonal_rating", "inverted_design")]
    for relative in (OBJECT_REGISTER, ETABS_DEMAND, TEMPLATE_PATH, *fixed, *sizing, *rating):
        # Only the published empty design is portable. Exclude edited project workbooks.
        if relative == TEMPLATE_PATH and (not (runtime_dir/relative).is_file()
                                          or sha256_file(runtime_dir/relative) != TEMPLATE_SHA256):
            continue
        source, target = runtime_dir / relative, runtime / relative
        if source.is_file() and source.resolve() != target.resolve():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    wall_sources=runtime_dir/'wall_validation_sources'
    if wall_sources.is_dir() and wall_sources.resolve()!=(runtime/'wall_validation_sources').resolve():
        shutil.copytree(wall_sources,runtime/'wall_validation_sources',dirs_exist_ok=True)
    for bundle_name in ('Material_Catalog','Research_Components'):
        bundle=runtime_dir/bundle_name
        if bundle.is_dir() and bundle.resolve()!=(runtime/bundle_name).resolve():
            shutil.copytree(bundle,runtime/bundle_name,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
    for path in runtime_dir.iterdir():
        if path.is_file() and path.suffix in ('.py','.md','.json') and path.parent.resolve()!=runtime.resolve():
            shutil.copy2(path,runtime/path.name)
    from components.shared.workflow_registry import package_numbered_tools
    package_numbered_tools(runtime_dir, runtime)
    return runtime


def _connection_weights(cfg, nodes):
    """Net connection dead loads on existing workpoints and shell nodes, in kN."""
    data = cfg.get("connection_weights")
    if data is None:
        return []
    from components.model.common_sections import _check_receiver_elevations

    _check_receiver_elevations(data)
    if "storey_height_m" in data or "storey_height_m" in cfg.get("core_trial", {}):
        storey = data.get("storey_height_m")
        beam = cfg.get("core_trial", {}).get("resize", {}).get("beam_m")
        if (storey != cfg["core_trial"].get("storey_height_m") or beam != [.8, data.get("beam_depth_m")]
                or not math.isclose(max(x[2] for x in nodes.values()), 25 * storey, abs_tol=1.e-7)):
            raise ValueError("Receiver dimensions disagree with the frame geometry")
    if data["layout"] != cfg["outrigger_layout"]["variant"]:
        raise ValueError("Connection masses belong to another layout")
    if cfg["mass_factors"]["Self Weight"] != 1 or cfg["gravity_factors"]["Self Weight"] != 1:
        raise ValueError("Connector self weight must enter dead load and seismic mass exactly once")
    result = []
    tags = {int(tag) for tag in nodes}
    seen = set()
    for kind in ("studs", "receiver"):
        rows = data[kind]
        for label, node, weight in rows:
            key = (kind, label, node)
            if (not label or key in seen or type(node) is not int or node not in tags
                    or not math.isfinite(weight) or weight <= 0):
                raise ValueError("Invalid or repeated connection nodal weight")
            seen.add(key)
            result.append((kind, label, node, weight))
        if not math.isclose(math.fsum(row[2] for row in rows), data[kind + "_kN"], rel_tol=1e-10, abs_tol=1e-7):
            raise ValueError("Nodal connection weights do not match the schedule")
    return result


@timed_outputs('Model assembly and export','folder')
def prepare_complete_export(folder, *, runtime_dir=None, frame_mapping=None, progress=None):
    """Write the assembled data, load ledger, role manifest and runnable entries.

    Numerical source defects block model building with a precise report.
    Nonlinear calibration is never inferred from a section name or benchmark.

    [REF docs/source/components/model/assembly.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    def emit(message):
        print(message,flush=True)
        if callable(progress):
            progress(message)

    folder=Path(folder).resolve(); runtime_dir=Path(runtime_dir or _runtime_repo_root())
    report=dict(version=118,assembly_errors=[],warnings=[],analysis_ready=False,
                elastic_scope='Connected elastic conversion model; ETABS response comparison required',
                nonlinear_ready=False)
    manifest=dict(version=118,report='OpenSees_Complete_Export_Report_V118.json')
    story_file=folder/'OpenSees_Complete_Story_Masters_V118.csv'
    story_weights_file=folder/'NBC105_ESM_Story_Weights_Assembled_V118.csv'
    try:
        topology=_read(folder/'OpenSees_Element_Connectivity.json')
        sections=_read(folder/'OpenSees_Section_Assignment_Audit.json')
        loads=_read(folder/'OpenSees_Load_Conversion_Audit.json')
        source_nodes={int(n['opensees_node_tag']):list(map(float,n['coordinates_m'])) for n in topology['node_map']}
        frame_rows={str(r['etabs_object']):r for r in sections['frame_assignments']}
        area_rows={str(r['etabs_area_object']):r for r in sections['area_assignments']}
        materials=_material_table(folder,report['assembly_errors'])
        config_path=folder/'OpenSees_Complete_Model_Config_V118.json'
        default_factors={p:(0. if p.casefold()=='roof live' else .3 if p.casefold()=='live' else 1.)
                         for p in ('Self Weight','Dead','DL','Super Dead','SDead','Floor Finish','Wall','Partition','Live','Roof Live')}
        cfg=_read(config_path) if config_path.exists() else dict(gravity_factors=dict(default_factors),mass_factors=dict(default_factors),
              slab_bending_factor=.25,slab_stiffness_source='IS 16700:2023 Table 5 strength; 0.35 for serviceability',
              frame_section_mapping=frame_mapping or {},nonlinear_parameters_reviewed=False,
              nonlinear_materials_file='',nonlinear_wall_fsam_tags={},section_overrides={},area_property_overrides={})
        from components.model.load_case_purpose import fill_missing_seismic_pattern_factors
        source_patterns = [row['pattern'] for key in ('applied_area_loads', 'applied_frame_loads_as_equivalent_nodal_forces')
                           for row in loads.get(key, ())]
        source_patterns.extend(row['pattern'] for row in loads.get('etabs_load_pattern_self_weight_multipliers', ())
                               if row.get('multiplier'))
        fill_missing_seismic_pattern_factors(cfg, source_patterns)
        cfg.setdefault('floor_subdivisions',4)
        cfg.setdefault('joint_volume_weight_policy','AUDIT_ONLY')
        cfg.setdefault('joint_volume_geometry_verified',False)
        cfg.setdefault('etabs_beam_weight_policy','GROSS_SECTION_LENGTH')
        cfg.setdefault('etabs_clear_beam_weight_confirmed',False)
        cfg.setdefault('wall_base_restraint_policy','SOURCE_ONLY')
        from components.model.wall_effective_stiffness import DEFAULT_NEW_EXPORT_BASIS
        cfg.setdefault('wall_flexural_stiffness_basis',DEFAULT_NEW_EXPORT_BASIS)  # NBC 105:2025 Table 3-1
        cfg.setdefault('etabs_wall_auto_mesh_restraints_confirmed',False)
        cfg['slab_bending_factor']=.25
        cfg['slab_bending_factor_sls']=.35
        cfg['slab_stiffness_source']='IS 16700:2023 Table 5: Ig factors 0.25 strength / 0.35 serviceability; gross membrane EA retained; physical self-weight uses original thickness'
        if frame_mapping is not None: cfg['frame_section_mapping']=dict(frame_mapping)
        _write(config_path,cfg)
        for obj,row in area_rows.items(): row.update(cfg.get('area_property_overrides',{}).get(row.get('assigned_property'),{}))
        source_areas={}
        for obj,row in frame_rows.items():
            source=dict(row)
            row.update(cfg.get('section_overrides',{}).get(row.get('assigned_section'),{}))
            row.update(cfg.get('frame_property_overrides',{}).get(obj,{}))  # one object, after the section change
            if row!=source and source.get('width_m') and source.get('depth_m'):
                source_areas[obj]=float(source['width_m'])*float(source['depth_m'])  # for the ETABS beam quantity proof
        metadata_path=folder/'OpenSees_Source_Model_Metadata_V118.json'
        meta=_read(metadata_path) if metadata_path.exists() else {}
        if not meta:
            report['warnings'].append('Legacy saved audits do not record local-axis rotations, releases, insertion offsets or direct joint loads. Run a fresh EDB export to obtain that metadata; this saved-audit assembly is a diagnostic conversion model.')
        if meta.get('present_units') not in (None,6): raise ValueError('Complete model expects verified ETABS kN-m-C units (enum 6)')
        if meta.get('additional_point_masses'): raise ValueError('ETABS has additional assigned point masses: reconcile these with load-derived mass in the complete-model config first')
        if meta.get('source_link_count'): raise ValueError('ETABS has LinkObj elements; provide their target device definitions before assembled conversion')
        if meta.get('errors'): report['warnings'].append(f"{len(meta['errors'])} source metadata queries failed; inspect OpenSees_Source_Model_Metadata_V118.json before claiming ETABS equivalence")
        _phase_clock=time.perf_counter()
        emit("[ASSEMBLY PHASE START] Conforming ShellMITC4 mesh")
        # Optional ETABS 'Analysis - Wall Mesh Settings' analogue. Absent key
        # keeps the historical wall mesh; the config file is not rewritten
        # with a default so existing configs and their SHA stay unchanged.
        from components.model.shell_mesh_quality import (
            validate_wall_max_cell_size, audit_shell_mesh_quality)
        wall_max_cell_size_m=validate_wall_max_cell_size(cfg.get('wall_max_cell_size_m'))
        nodes,shells,area_children=_mesh_areas(source_nodes,topology['elements'],area_rows,materials,cfg.get('floor_subdivisions',4),
                                               wall_max_cell_size_m=wall_max_cell_size_m,regular_grid_m=cfg.get('regular_grid_m'))
        from components.nonlinear_time_history import wall_steel_plates
        for cell in shells:
            plate = wall_steel_plates.of_wall(cfg.get("core_trial"), cell["category"], cell["object"])
            if plate:
                cell["properties"][wall_steel_plates.PROPERTY] = plate
        wall_steel_plates.validate_schedule(cfg, nodes, shells)
        opening = cfg.get("core_trial", {}).get("inner_jamb_opening_m")
        if opening is not None:
            # [REF docs/source/components/model/core_trial.py.md] Keep the original mesh incidence.
            from components.model.core_trial import narrow_mesh
            narrow_mesh(nodes, shells, opening)
            source_nodes = {tag: nodes[tag] for tag in source_nodes}
            report["warnings"].append("1.5 m jamb sensitivity. Source ETABS geometry differs. Linear review only.")
        if cfg.get('regular_grid_m') is not None:
            report['regular_grid_m']=cfg['regular_grid_m']
        emit(f"[ASSEMBLY PHASE OK] Conforming ShellMITC4 mesh | "
              f"seconds={time.perf_counter()-_phase_clock:.3f} | "
              f"nodes={len(nodes)} | cells={len(shells)}")
        # Diagnostic only: geometry statistics, no numerics change.
        report['wall_max_cell_size_m']=wall_max_cell_size_m
        report['shell_mesh_quality_audit']=audit_shell_mesh_quality(
            nodes,shells,wall_max_cell_size_m=wall_max_cell_size_m,
            floor_subdivisions=None if cfg.get('regular_grid_m') else cfg.get('floor_subdivisions',4))
        if cfg.get('regular_grid_m'):
            report['shell_mesh_quality_audit']['regular_grid_m'] = cfg['regular_grid_m']
            report['warnings'].append(
                'Regular floor and wall mesh. Recheck element assignments, loads, modal response '
                'and diaphragm flexibility before using new analysis results.')
        if wall_max_cell_size_m is not None:
            report['warnings'].append(
                f'Wall mesh refined to wall_max_cell_size_m={wall_max_cell_size_m:g} m '
                '(ETABS Analysis - Wall Mesh Settings analogue). Mesh geometry only; '
                'gravity reactions and modal response must be re-solved natively.')
            if report['shell_mesh_quality_audit']['wall_max_cell_size_satisfied'] is False:
                report['warnings'].append('Some wall cell edges still exceed wall_max_cell_size_m; '
                                          'see shell_mesh_quality_audit.')
        _phase_clock=time.perf_counter()
        emit("[ASSEMBLY PHASE START] Frame-node spatial index")
        # Spatial lookup for beam intersection cuts. Old implementation
        # scanned EVERY mesh node for EVERY frame, which becomes intractable
        # with MESH_08 / MESH_16. Candidate filtering is only a broad phase:
        # the original exact geometric tolerances and cut behavior remain.
        _cell_size = 1.5  # metres; independent of selected shell subdivisions
        _node_bins = {}
        _node_order = {}
        for _order, (_tag, _xyz) in enumerate(nodes.items()):
            _node_order[_tag] = _order
            _cell = tuple(math.floor(float(value)/_cell_size) for value in _xyz)
            _node_bins.setdefault(_cell, []).append(_tag)

        def _candidate_frame_nodes(p, q):
            _low = [math.floor((min(p[k],q[k])-1e-7)/_cell_size)
                    for k in range(3)]
            _high = [math.floor((max(p[k],q[k])+1e-7)/_cell_size)
                     for k in range(3)]
            _candidate = []
            for _ix in range(_low[0], _high[0]+1):
                for _iy in range(_low[1], _high[1]+1):
                    for _iz in range(_low[2], _high[2]+1):
                        _candidate.extend(_node_bins.get((_ix,_iy,_iz), ()))
            # Sorting restores nodes.items() iteration priority in the rare
            # case of coincident nodes/cut positions.
            _candidate.sort(key=_node_order.__getitem__)
            return _candidate

        emit(f"[ASSEMBLY PHASE OK] Frame-node spatial index | "
              f"seconds={time.perf_counter()-_phase_clock:.3f} | "
              f"occupied_bins={len(_node_bins)}")
        _phase_clock=time.perf_counter()
        emit("[ASSEMBLY PHASE START] Frame segment connectivity")
        frame_elements=[]; segments={}; null_frames=[]
        hinged_release_review=[]

        _frame_count=0
        for e in topology['elements']:
            if e['dimension']!='line_2_node': continue
            _frame_count+=1
            if _frame_count%250==0:
                emit(f"[ASSEMBLY HEARTBEAT] frames={_frame_count}; "
                      f"segments={len(frame_elements)}; "
                      f"frame_elapsed_s={time.perf_counter()-_phase_clock:.2f}")
            obj=str(e['etabs_object']); row=frame_rows[obj]
            if not row.get('assigned_section'):
                null_frames.append(obj); continue  # ETABS None section carries no stiffness or self-weight.
            prop=_frame_property(row,meta.get('frame_section_properties',{})); i,j=map(int,e['node_tags']); p,q=nodes[i],nodes[j]
            if cfg.get('elastic_etabs_comparison'):
                native=meta.get('frame_section_properties',{}).get(prop['section'],{})
                for field in ('As2','As3'):
                    value=row.get(field+'_m2',native.get(field))
                    if value is not None:
                        prop[field]=float(value)
            length=math.dist(p,q); x=_unit(_sub(q,p)); cuts={0.:i,1.:j}
            frame_meta=meta.get('frames',{}).get(obj,{})
            axes=frame_meta.get('GetLocalAxes',[]); angle=float(axes[0]) if isinstance(axes,list) and axes and axes[-1]==0 else 0.
            if isinstance(axes,list) and len(axes)>2 and axes[-1]==0 and bool(axes[1]):
                raise ValueError(f'Frame {obj}: advanced ETABS local axes require explicit orientation mapping')
            identity=f"ETABS frame unique ID {obj} | OpenSees topology tag {e.get('element_tag', 'unassigned')} | OpenSees solver tag pending assembly"
            release=frame_meta.get('GetReleases',[])
            hinged=False
            if isinstance(release,list) and any(any(v) for v in release[:2] if isinstance(v,(list,tuple))):
                hinged=(len(release)==5 and release[-1]==0 and str(e['category']).upper()=='BRACE'
                        and not any(release[0][:3]+release[1][:3])
                        and all(release[0][4:6]+release[1][4:6])
                        and (release[0][3] or release[1][3])
                        and not any(release[2]+release[3]))
                if not hinged: raise ValueError(identity+': unsupported end releases or partial fixity')
                # Exact source arrays and three independent ID namespaces
                # are retained so engineers can review the connection, not
                # delete warnings or guess it is a BRB/fully moment-released.
                hinged_release_review.append({
                    "etabs_unique_frame_id": obj,
                    "opensees_topology_preview_tag": e.get("element_tag"),
                    "solver_element_tags": [],
                    "etabs_category": e["category"],
                    "etabs_section": row["assigned_section"],
                    "etabs_GetReleases_raw": release,
                    "elastic_idealization": "elasticBeamColumn My/Mz end releases; torsional GJ=0",
                    "research_nonlinear_idealization": "corotTruss + Steel01 axial-only without buckling/fracture",
                    "reviewed_nonlinear_status": "BLOCKED_UNVERIFIED_CONNECTION_AND_BRACE",
                    "engineering_action": "Compare full ETABS end release vectors, actual connection DOFs, "
                                          "outrigger/belt/cap brace group, axial-only assumption, "
                                          "compression buckling, cyclic degradation and native element responses."
                })
            insertion=frame_meta.get('GetInsertionPoint',[])
            _validate_insertion_point(insertion, identity)
            for n in _candidate_frame_nodes(p,q):
                r=nodes[n]
                d=_sub(r,p); t=_dot(d,x)/length
                if 1e-7<t<1-1e-7 and math.dist(r,[p[k]+t*(q[k]-p[k]) for k in range(3)])<1e-7: cuts[round(t,9)]=n
            cuts=sorted(cuts.items()); children=[]
            for (u,a),(v,b) in zip(cuts,cuts[1:]):
                child=dict(object=obj,nodes=[a,b],length=(v-u)*length,start=u*length,end=v*length,
                           properties=prop,category=e['category'],basis=_basis(p,q,angle),
                           physical_width_m=float(row['width_m']),
                           physical_depth_m=float(row['depth_m']),
                           hinged_brace=hinged,release_i=hinged and u==0.,release_j=hinged and v==1.)
                frame_elements.append(child); children.append(child)
                if hinged:
                    hinged_release_review[-1]["solver_element_tags"].append(
                        100000+len(frame_elements))
            segments[obj]=children
        trial = cfg.get("core_trial", {})
        tube = (trial.get("steel_width_mm", 400), trial.get("steel_wall_mm", 20))
        chevron = trial.get("inverted_v_steel") or trial.get("v_steel")
        if "chs_basis" in trial:
            from components.nbc105.reinforcement_design import CHS_BASIS
            if (trial["chs_basis"] != CHS_BASIS or not trial.get("steel_round_mm") or not trial.get("inverted_v_steel")
                    or trial.get("v_steel") or trial.get("native_shs") or trial.get("steel_rib_mm")):
                raise ValueError("The pinned CHS basis needs an inverted V round tube without ribs.")
        if (chevron or tube != (400, 20)) and cfg.get("outrigger_layout"):
            from components.model.outrigger_layout import invert_steel, resize_chevrons, round_chevrons
            layout = cfg["outrigger_layout"]
            moved = invert_steel(nodes, frame_elements, cfg["display_member_roles"], layout["damped"], _basis,
                                 lower=trial.get("v_steel", False), crossed=not chevron,
                                 storey_height_m=trial.get("storey_height_m", 3.8),
                                 storey_heights_mm=cfg.get("storey_heights_mm"))
            if len(moved) != dict(M0=0, M1=20, M2=0, M3=56, M4=36, M5=112, M6=72).get(layout["variant"]):
                raise ValueError("Unexpected number of conventional chevron legs.")
            report["v_steel" if trial.get("v_steel") else "inverted_v_steel" if chevron else "x_steel"] = moved
            if trial.get("native_shs"):
                # Reconnect the exported tube without replacing the rounded section by a rectangular approximation.
                if trial.get("steel_rib_mm") or tube != (350, 16) or trial["native_shs"] != "350*350*16 SHS":
                    raise ValueError("The native section option requires the exported 350 mm tube.")
            elif trial.get("steel_round_mm") or tube != (400, 20):
                if trial.get("steel_round_mm"):
                    round_chevrons(frame_elements, frame_rows, trial["steel_round_mm"], _frame_property,
                                   chs_basis=trial.get("chs_basis"))
                else:
                    resize_chevrons(frame_elements, frame_rows, tube[0], _frame_property,
                                    wall_mm=tube[1], ribs_mm=trial.get("steel_rib_mm") or ())
                for item in hinged_release_review:
                    item["etabs_section"] = frame_rows[item["etabs_unique_frame_id"]]["assigned_section"]
                    if trial.get("chs_basis") and item["etabs_section"].endswith(" CHS"):
                        item.update(chs_basis=trial["chs_basis"],
                            research_nonlinear_idealization="Steel02 fibre brace with initial camber and pinned workpoints. No local buckling or fracture.")
        if 'elastic_etabs_comparison' in cfg:
            from components.model.elastic_conversion_settings import compile_settings
            if (cfg.get('elastic_etabs_comparison') and
                    cfg.get('linear_shell_stiffness_policy','LEGACY_GROSS_SHELL')!='LEGACY_GROSS_SHELL'):
                raise ValueError('Use one elastic shell comparison configuration at a time.')
            elastic_settings=cfg['elastic_etabs_comparison']
            if cfg.get('rigid_end_zones') is not None:
                # Opt-in ETABS rigid end zones; absent or disabled = unchanged.
                from components.model.rigid_end_zones import resolve_end_offsets, inject_end_offsets
                rigid_offsets,rigid_audit=resolve_end_offsets(
                    cfg['rigid_end_zones'],frame_elements,metadata=meta,
                    default_workbook=cfg.get('etabs_native_assignment_workbook_path'),base_dir=folder)
                if rigid_audit is not None:
                    elastic_settings=inject_end_offsets(elastic_settings,rigid_offsets)
                    report['rigid_end_zones']=rigid_audit
            elastic_comparison=compile_settings(elastic_settings,frame_elements,shells,meta)
        else:
            if (cfg.get('rigid_end_zones') or {}).get('enabled'):
                raise ValueError('rigid_end_zones needs elastic_etabs_comparison (elastic comparison stiffness path)')
            elastic_comparison={}
        emit(f"[ASSEMBLY PHASE OK] Frame segment connectivity | "
              f"seconds={time.perf_counter()-_phase_clock:.3f} | "
              f"frames={_frame_count} | segments={len(frame_elements)}")
        _phase_clock=time.perf_counter()
        emit("[ASSEMBLY PHASE START] Member offsets, beam weights and joint-volume audits")
        report["hinged_brace_release_review"]={
            "count":len(hinged_release_review),
            "status":"SOURCE_RELEASE_PATTERN_RECORDED_NOT_ENGINEERING_VALIDATED",
            "members":hinged_release_review,
            "note":"OpenSees topology preview tags are not assembled solver tags. "
                   "Exact ETABS releases and section behavior must be reviewed; "
                   "elastic success does not certify NLTHA hinged-brace transfer."
        }
        active={n for e in frame_elements+shells for n in e['nodes']}
        nodes={n:p for n,p in nodes.items() if n in active}
        # Separate physical RCC joint-volume ownership from stiffness end offsets.
        # Default AUDIT_ONLY never changes loads/mass and never turns an
        # approximate volume estimate into an accepted building self-weight.
        from components.model.joint_volume_ownership import (
            build_joint_volume_ledger, export_joint_volume_ledger,
            export_frame_offset_weight_audit)
        # End offsets are a length/stiffness input, never by themselves an
        # automatic weight reduction. Preserve per-source evidence for audit.
        export_frame_offset_weight_audit(folder,segments,
                                         meta.get('frames',{}))
        from components.model.beam_weight_convention import (
            build_beam_weight_audit,export_beam_weight_audit)
        beam_weight_policy=cfg['etabs_beam_weight_policy']
        if (beam_weight_policy=='ETABS_BEAM_CLEAR_LENGTH' and
            cfg['joint_volume_weight_policy']=='VERIFIED_SINGLE_OWNER'):
            raise ValueError('Do not combine beam clear-length weight with single-owner RCC correction: double subtraction')
        missing_native_shs=sorted({
            str(row.get('assigned_section'))
            for row in frame_rows.values()
            if str(row.get('section_type','')).startswith('tube')
            and row.get('assigned_section') not in meta.get('frame_section_properties',{})})
        report['missing_native_shs_section_properties']=missing_native_shs
        if missing_native_shs:
            report['warnings'].append(
                'SHS native ETABS gross area/I/J unavailable for sections '+
                repr(missing_native_shs)+
                '. Sharp-corner tube properties are an unvalidated fallback; '
                're-export from ETABS v23 for full brace mass equivalence.')
        # For this source EDB, a native ETABS assignment XLSX can establish
        # original per-beam length/offset identity and independent Material
        # List weight. A boolean user flag alone is NOT adequate proof.
        # Explicit beam-clear mode is a NEW export, never an in-place change
        # to an existing solved OpenSees gravity/NLTHA model.
        if beam_weight_policy=='ETABS_BEAM_CLEAR_LENGTH':
            evidence_path=(cfg.get('etabs_native_assignment_workbook_path')
                           or os.environ.get('ETABS_GRAVITY_ASSIGNMENT_WORKBOOK','')).strip()
            if not evidence_path:
                raise ValueError('Clear-length beam self-weight requires exact '
                    'native ETABS assignment XLSX path and independent per-object audit')
            gross_candidate,_=build_beam_weight_audit(
                segments,meta.get('frames',{}),policy='GROSS_SECTION_LENGTH',source_areas=source_areas)
            candidate_path=folder/'ETABS_Beam_Weight_Candidate_Gross_Source.json'
            _write(candidate_path,gross_candidate)
            from components.validation.etabs_assignment_gravity_audit import (
                audit_native_assignment_workbook)
            native_proof=audit_native_assignment_workbook(
                evidence_path,folder,candidate_path)
            if (native_proof.get('opensees_beam_crosswalk_status')
                    !='SOURCE_IDS_OFFSETS_AND_TOTAL_MATCH'
                    or native_proof.get('clear_candidate_matches_native_quantity') is not True):
                raise ValueError('Native ETABS beam source identity/quantity gate '
                                 'FAILED: no corrected model exported')
            # The independent native workbook satisfies the numerical
            # confirmation input; retain the source config flag as an
            # additional affirmative user/reviewer decision.
            if cfg['etabs_clear_beam_weight_confirmed'] is not True:
                raise ValueError('Native quantities match, but source config '
                    'etabs_clear_beam_weight_confirmed is not explicitly true')
            report['native_etabs_beam_quantity_proof']={
                'status':native_proof['opensees_beam_crosswalk_status'],
                'workbook_sha256':native_proof['source_workbook_sha256'],
                'native_beam_weight_kN':native_proof['beam_weight_kN'],
                'native_beam_object_count':native_proof['native_beam_objects'],
                'candidate_weight_kN':native_proof['opensees_beam_clear_weight_candidate_kN'],
                'applied_to_new_export_only':True}
        weight_metadata=meta.get('frames',{})
        resize_faces=cfg.get('uniform_frame_trial',{}).get('use_column_faces',False)
        if resize_faces:
            if beam_weight_policy!='ETABS_BEAM_CLEAR_LENGTH':
                raise ValueError("Column face trial requires the verified source clear-length convention")
            from components.model.beam_weight_convention import trial_beam_faces
            weight_metadata=trial_beam_faces(segments,weight_metadata)
        beam_weight_audit,beam_weight_intervals=build_beam_weight_audit(
            segments,weight_metadata,
            policy=beam_weight_policy,
            etabs_clear_weight_confirmed=cfg['etabs_clear_beam_weight_confirmed'])
        if resize_faces:
            beam_weight_audit["status"]="TRIAL_COLUMN_FACES_AFTER_ORIGINAL_SOURCE_AUDIT"
            for row in beam_weight_audit["rows"]:
                row["evidence_state"]="TRIAL_FACES_OR_RETAINED_WALL_OFFSET"
        export_beam_weight_audit(folder,beam_weight_audit)
        report['etabs_beam_weight_audit']={
            k:v for k,v in beam_weight_audit.items() if k!='rows'}
        if resize_faces:
            report['warnings'].append("Trial beam weights use new column faces and original wall offsets. Research geometry only.")
        elif beam_weight_policy=='ETABS_BEAM_CLEAR_LENGTH':
            report['warnings'].append(
                'Beam weight uses ETABS original beam clear lengths, with source offset evidence and reviewed source beam self-weight; structural stiffness, columns, shells, and braces unchanged.')
        volume_policy=cfg['joint_volume_weight_policy']
        if volume_policy not in ('AUDIT_ONLY','VERIFIED_SINGLE_OWNER'):
            raise ValueError('Unknown joint volume policy '+str(volume_policy))
        volume_ledger=None
        frame_weight_ratios={}
        shell_weight_ratios={}
        try:
            if volume_policy=='VERIFIED_SINGLE_OWNER':
                if cfg['joint_volume_geometry_verified'] is not True:
                    raise ValueError('Joint-volume correction needs explicit verified source geometry')
                # Non-centroid ETABS insertion-point assignments can move
                # a beam's actual physical volume off its centerline.
                # Auto rigid-offset and Self Weight Option are separate.
                for e in frame_elements:
                    if e['category'] not in ('BEAM','COLUMN'):continue
                    raw=meta.get('frames',{}).get(str(e['object']),{}).get('GetInsertionPoint')
                    if not isinstance(raw,(list,tuple)) or len(raw)!=7 or raw[-1]!=0:
                        raise ValueError('Verified volume mode needs valid ETABS insertion metadata: '+str(e['object']))
                    if int(raw[0])!=10:
                        raise ValueError('Noncentroid ETABS insertion ('+str(raw[0])+
                            ') for frame '+str(e['object'])+
                            ': explicit solid placement mapping required before correcting joint volumes')
            volume_ledger=build_joint_volume_ledger(
                frame_elements,shells,nodes,
                geometry_verified=cfg['joint_volume_geometry_verified'],
                policy=volume_policy)
            export_joint_volume_ledger(folder,volume_ledger)
            from components.gravity.joint_overlap_review import review_joint_overlap
            typed_overlap=review_joint_overlap(
                volume_ledger,folder,
                beam_offset_candidate_kN=beam_weight_audit.get(
                    'potential_offset_reduction_kN'))
            report['typed_joint_overlap_diagnostic']={
                'status':'AUDIT_ONLY_NOT_APPLIED',
                'actual_potential_overlap_kN':typed_overlap[
                    'actual_ledger_global_overlap_kN'],
                'report':str(folder/'Gravity_Joint_Type_Overlap_Review.xlsx')}
            report['joint_volume_weight_audit']={
                k:v for k,v in volume_ledger.items() if k!='rows'}
            if volume_policy=='VERIFIED_SINGLE_OWNER':
                frame_weight_ratios={r['index']:r['retained_ratio']
                    for r in volume_ledger['rows'] if r['kind']=='frame'}
                shell_weight_ratios={r['index']:r['retained_ratio']
                    for r in volume_ledger['rows'] if r['kind']=='shell'}
                report['warnings'].append('VERIFIED_SINGLE_OWNER applies conservative rectangular RCC volume ownership to equivalent self-weight; source insertion, ETABS Auto weight, and local force distribution remain engineering review gates.')
            else:
                report['warnings'].append('Joint-volume ownership is AUDIT_ONLY. Original gross loads and mass remain authoritative until physical solids and ETABS weight options are verified.')
        except (ValueError,KeyError,TypeError) as exc:
            if volume_policy=='VERIFIED_SINGLE_OWNER':
                raise
            report['warnings'].append('Joint volume AUDIT_ONLY unavailable: '+str(exc))
            report['joint_volume_weight_audit']={'status':'BLOCKED', 'error':str(exc)}
        # [REF docs/source/components/gravity/slab_self_weight_audit.py.md]
        # Reconcile every original floor polygon with its meshed ShellMITC4
        # children, BEFORE applying any load pattern factor. Full physical
        # slab thickness is independent of elastic bending modification.
        from components.gravity.slab_self_weight_audit import audit_slab_self_weight
        slab_weight_audit=audit_slab_self_weight(
            shells,topology['elements'],source_nodes,
            mesh_nodes=nodes,joint_volume_ledger=volume_ledger,output_dir=folder)
        report['slab_weight_audit']={
            k:v for k,v in slab_weight_audit.items() if k!='records'}
        report['warnings'].append(
            'Slab self weight equals original floor area times physical thickness '
            'times material weight density; beam 800-150 net depth is a '
            'CONDITIONAL physical overlap, never an automatic correction.')
        # Stiffness modifiers reduce K, never gamma*physical volume.
        # Native CSI WEIGHT and MASS modifiers have separate fields, so
        # verify them explicitly and keep unverified legacy exports flagged.
        # [REF docs/source/components/model/physical_weight_modifiers.py.md]
        from components.model.physical_weight_modifiers import review_physical_weight_modifiers
        physical_modifier_audit=review_physical_weight_modifiers(
            meta.get('etabs_property_modifiers'),
            loads.get('etabs_load_pattern_self_weight_multipliers',[]),folder)
        report['physical_weight_modifier_audit']={
            k:v for k,v in physical_modifier_audit.items()
            if k not in ('modifiers','patterns')}
        if physical_modifier_audit['source_weight_conflict']:
            raise ValueError("ETABS has a nonunity WEIGHT modifier, so the "
                "proposed 100%-physical-weight transfer cannot match source "
                "ETABS unless the native source definition is reviewed. "
                "See Gravity_Physical_Weight_Modifier_Audit.xlsx")
        if not physical_modifier_audit['source_weight_modifier_verified']:
            report['warnings'].append(
                "Native ETABS mass/weight modifier evidence incomplete: "
                "physical member volume weight is retained 100%, but "
                "native ETABS equality is not certified. Re-export from source EDB.")
        # Nodal vectors remain separate per unfactored source pattern.
        patterns={}; load_provenance=[]; source_context={}
        def add(pattern,node,values):
            dst=patterns.setdefault(pattern,{}).setdefault(str(node),[0.]*6)
            for k,v in enumerate(values): dst[k]+=v
            if len(values)>2 and values[2]: load_provenance.append(dict(source_context,pattern=pattern,node=int(node),downward_kN=-float(values[2])))
        def surface(pattern,cell,total):
            for n in cell['nodes']: add(pattern,n,[0,0,total/4,0,0,0])
        def line(pattern,seg,w0,w1,start=0.,end=None):
            end=seg['length'] if end is None else end
            f=_consistent_segment_load(seg['length'],seg['basis'],start,end,w0,w1)
            if seg.get('hinged_brace'):
                # Static condensation of released rotations must also modify
                # consistent loads, otherwise artificial joint moments remain.
                import numpy as np
                L=seg['length']; basis=np.array(seg['basis']); local=np.zeros(12)
                for offset in (0,3,6,9): local[offset:offset+3]=basis@np.array(f[offset:offset+3])
                for ids,sign in (([1,5,7,11],1),([2,4,8,10],-1)):
                    k=np.array([[12,6*L,-12,6*L],[6*L,4*L*L,-6*L,2*L*L],[-12,-6*L,12,-6*L],[6*L,2*L*L,-6*L,4*L*L]],float)
                    transform=np.diag([1,sign,1,sign]); k=transform@k@transform
                    released=([1] if seg.get('release_i') else [])+([3] if seg.get('release_j') else [])
                    active=[i for i in range(4) if i not in released]
                    values=local[ids].copy()
                    if released:
                        values[active]-=k[np.ix_(active,released)]@np.linalg.solve(k[np.ix_(released,released)],values[released])
                        values[released]=0.;local[ids]=values
                for offset in (0,3,6,9): f[offset:offset+3]=(basis.T@local[offset:offset+3]).tolist()
            add(pattern,seg['nodes'][0],f[:6]); add(pattern,seg['nodes'][1],f[6:])
        for r in meta.get('point_loads',[]):
            if r['pattern'] not in cfg['gravity_factors']:
                if meta.get('pattern_types',{}).get(r['pattern']) in (5,6) or r['pattern'].startswith('~'): continue
                raise ValueError(f"No explicit gravity/mass factor for point-load pattern {r['pattern']}")
            if r['coordinate_system'].casefold()!='global' or r['step'] not in (0,1): raise ValueError(f"Joint {r['node']}: non-global or staged point load needs explicit transformation")
            if r['node'] not in nodes: raise ValueError(f"Point load on disconnected node {r['node']}")
            source_context=dict(source='JOINT:'+str(r['node']),component='point_load')
            add(r['pattern'],r['node'],r['values'])
        if any(loads.get(key)=='UNVERIFIED' for key in ('uniform_load_sets_status','direct_uniform_loads_status')):
            raise ValueError('Uniform area-load or load-set extraction is unverified. Re-export the source EDB with readable assignment/definition tables; incomplete loads cannot form a verified gravity/mass model.')
        for r in loads.get('applied_area_loads',[]):
            obj=str(r['object']); pat=r['pattern']; direction=int(r['direction_code'])
            if pat not in cfg['gravity_factors'] or pat not in cfg['mass_factors']: raise ValueError(f'No explicit load/mass factor for {pat}')
            if str(r['coordinate_system']).casefold()!='global' or direction not in (6,10): raise ValueError(f'Unsupported area load direction: {obj}')
            source_context=dict(source='AREA:'+obj,component='area_load',load_set=r.get('load_set'),load_set_component=r.get('load_set_component'))
            for cell in area_children[obj]: surface(pat,cell,float(r['value'])*cell['area']*(1 if direction==6 else -1))
        for r in sections.get('frame_distributed_load_assignments',[]):
            pat=r['pattern']; obj=str(r['object'])
            if pat.startswith('~'): continue
            if pat not in cfg['gravity_factors'] or pat not in cfg['mass_factors']: raise ValueError(f'No explicit load/mass factor for frame pattern {pat}')
            if obj not in segments: raise ValueError(f'Frame load on None-section/unconverted object {obj}')
            direction=int(r['direction_code']); vector={4:[1,0,0],5:[0,1,0],6:[0,0,1],10:[0,0,-1]}.get(direction)
            if str(r['coordinate_system']).casefold()!='global' or int(r['load_type'])!=1 or vector is None:
                raise ValueError(f'Unsupported distributed load type/coordinate system on frame {obj}')
            lo=float(r['distance_start']); hi=float(r['distance_end']); length=segments[obj][-1]['end']
            if not 0<=lo<hi<=length+1e-6: raise ValueError(f'Invalid absolute load interval on frame {obj}')
            v0=float(r['value_start']); v1=float(r['value_end'])
            for seg in segments[obj]:
                a=max(lo,seg['start']); b=min(hi,seg['end'])
                if b<=a: continue
                wa=v0+(v1-v0)*(a-lo)/(hi-lo); wb=v0+(v1-v0)*(b-lo)/(hi-lo)
                source_context=dict(source='FRAME:'+obj,component='frame_load')
                line(pat,seg,[wa*x for x in vector],[wb*x for x in vector],a-seg['start'],b-seg['start'])
        from components.model.single_count_self_weight import audit_self_weight_patterns
        self_weight_policy_audit=audit_self_weight_patterns(
            loads.get('etabs_load_pattern_self_weight_multipliers',[]),
            cfg['gravity_factors'],cfg['mass_factors'],
            beam_weight_policy=beam_weight_policy,
            joint_volume_policy=volume_policy)
        _write(folder/'Gravity_Single_Count_Self_Weight_Audit.json',
               self_weight_policy_audit)
        report['single_count_self_weight_audit']=self_weight_policy_audit
        for r in loads.get('etabs_load_pattern_self_weight_multipliers',[]):
            mult=r.get('multiplier')
            if mult is None: raise ValueError(f"Missing self-weight multiplier for {r.get('pattern')}")
            if not mult: continue
            pat=r['pattern']
            if pat not in cfg['gravity_factors'] or pat not in cfg['mass_factors']: raise ValueError(f'No load/mass factor for self-weight pattern {pat}')
            for idx,seg in enumerate(frame_elements):
                source_context=dict(source='FRAME:'+str(seg['object']),component='self_weight_'+str(seg['category']).lower(),
                                    joint_volume_retained_ratio=frame_weight_ratios.get(idx,1.),
                                    beam_self_weight_policy=beam_weight_policy)
                p=seg['properties']
                w=-float(mult)*p['A']*p['weight']*frame_weight_ratios.get(idx,1.)
                if (beam_weight_policy=='ETABS_BEAM_CLEAR_LENGTH' and
                    str(seg['category']).upper()=='BEAM'):
                    start,end=beam_weight_intervals[str(seg['object'])]
                    # Clip ORIGINAL ETABS clear-weight length to this split
                    # OpenSees segment; avoid reducing slab and column weights.
                    start=max(start,seg['start'])
                    end=min(end,seg['end'])
                    if end>start+1e-10:
                        line(pat,seg,[0,0,w],[0,0,w],
                             start=start-seg['start'],end=end-seg['start'])
                else:
                    line(pat,seg,[0,0,w],[0,0,w])
            for idx,cell in enumerate(shells):
                source_context=dict(source='AREA:'+str(cell['object']),component='self_weight_'+str(cell['category']).lower(),
                                    joint_volume_retained_ratio=shell_weight_ratios.get(idx,1.))
                p=cell['properties']
                surface(pat,cell,-float(mult)*wall_steel_plates.wall_weight(p)*cell['area']*
                        shell_weight_ratios.get(idx,1.))
        # Net steel mass less displaced concrete. Keep the original host reserve
        # and the inertial mass on the very same nodes as their gravity loads.
        for kind, label, tag, weight in _connection_weights(cfg, nodes):
            source_context = dict(source=kind.upper() + ":" + label, component="self_weight_" + kind)
            add("Self Weight", tag, [0., 0., -weight, 0., 0., 0.])
        if "anchored480" in cfg:
            from components.model.anchored480 import stub_loads
            for tag, end, load in stub_loads(cfg["anchored480"]["ends"], nodes):
                source_context = dict(source="STUB:"+end, component="self_weight_exterior_stub")
                add("Self Weight", tag, load)
        from components.model.load_case_purpose import seismic_story_load_column
        # Validate source category separately from coefficient before publishing
        # any model data or ESM ledger. A mislabeled factor must not become a
        # different occupancy category in the exported story CSV.
        story_columns={pat:seismic_story_load_column(
            pat,cfg['mass_factors'][pat],
            explicit_category=cfg.get('seismic_load_categories',{}).get(pat))
            for pat in patterns}
        nodal_mass={n:0. for n in nodes}; gravity={}; total=0.; ledger={}
        for pat,values in patterns.items():
            gf=float(cfg['gravity_factors'][pat]); mf=float(cfg['mass_factors'][pat]); ledger[pat]=0.
            if min(gf,mf)<0 or not all(math.isfinite(v) for v in (gf,mf)): raise ValueError('Load/mass factors must be finite and non-negative')
            if mf not in (0.,.3,.6,1.): raise ValueError(f'ESM component ledger does not represent custom mass factor {mf}; supply a separately reconciled story-weight CSV')
            gravity[pat]={}
            for n,vec in values.items():
                gravity[pat][n]=[v*gf for v in vec]; ledger[pat]-=vec[2]*gf
                nodal_mass[int(n)]+=-vec[2]*mf/GRAVITY_M_S2
            total+=ledger[pat]
        if any(m<-1e-8 for m in nodal_mass.values()): raise ValueError('Negative nodal seismic mass; reconcile upward loads')
        if total<=0: raise ValueError('Complete gravity load total is not positive')
        supports=meta.get('supports')
        if not supports:
            supports={str(n):[1]*6 for n in loads['base_supports']['node_tags'] if int(n) in nodes}
            report['warnings'].append('Support restraints use the existing audit fixed-base assumption; fresh ETABS extraction records actual restraints.')
        # Preserve explicit ETABS support joints (including wall ends/opening
        # edges) as the validation baseline; do not turn mesh-only nodes
        # into new fixed supports without a confirmed ETABS mesh setting.
        supports,extended_wall_supports=_resolve_refined_wall_supports(
            supports,source_nodes,nodes,topology,
            cfg['wall_base_restraint_policy'],
            cfg['etabs_wall_auto_mesh_restraints_confirmed'])
        report['wall_base_restraint_policy']=cfg['wall_base_restraint_policy']
        report['added_wall_mesh_support_tags']=extended_wall_supports
        report['wall_base_support_count']=len(supports)
        if extended_wall_supports:
            report['warnings'].append('Intermediate wall-base mesh support restraints explicitly enabled after confirmed source ETABS mesh setting.')
        else:
            report['warnings'].append('SOURCE_ONLY wall supports: no extra fixity at generated wall-base mesh points. Check ETABS wall-auto-mesh restraint propagation before certifying equivalent support conditions.')
        base_z=min(p[2] for p in nodes.values())
        # Mesh nodes on source rigid floors join their floor diaphragm. Original
        # source memberships are retained; extension requires one group/level.
        groups=[]; source_groups=topology.get('rigid_diaphragm_groups',[])
        by_z={}
        for g in source_groups: by_z.setdefault(round(g['master_xyz'][2],7),[]).append(g)
        for z,gg in by_z.items():
            if len(gg)!=1: raise ValueError(f'Multiple diaphragms at Z={z}: explicit generated-node membership required')
            g=dict(gg[0]); master=max(nodes)+1000+len(groups)
            g['master_tag']=master
            source_members={int(n) for n in g.get('slave_node_tags',[])}
            # Raw point assignments can include a physical point at the diaphragm centre
            # that older preview grouping omitted when choosing its synthetic master.
            raw_assignments=topology.get('etabs_point_diaphragm_assignments',{})
            for source_node in topology.get('node_map',[]):
                assignment=raw_assignments.get(str(source_node['etabs_point_name']),{})
                if assignment.get('diaphragm_name')==g.get('diaphragm_name') and abs(source_node['coordinates_m'][2]-z)<1e-7:
                    source_members.add(int(source_node['opensees_node_tag']))
            g['slave_node_tags']=[n for n,p in nodes.items() if abs(p[2]-z)<1e-7 and (n not in source_nodes or n in source_members)]
            groups.append(g)
        payload=dict(config_sha256=hashlib.sha256(config_path.read_bytes()).hexdigest(),nodes=nodes,frames=frame_elements,shells=shells,gravity=gravity,unfactored_patterns=patterns,nodal_mass=nodal_mass,supports=supports,
                     diaphragms=groups,total_downward_load_kN=total,gravity_by_pattern_kN=ledger,base_z_m=base_z)
        payload['load_provenance']=load_provenance
        payload['wall_flexural_stiffness_basis']=cfg['wall_flexural_stiffness_basis']
        if cfg.get('regular_grid_m') is not None:
            payload['regular_grid_m']=cfg['regular_grid_m']
        payload['slab_self_weight_audit']={
            k:v for k,v in slab_weight_audit.items() if k!='records'}
        payload['physical_weight_modifier_audit']={
            k:v for k,v in physical_modifier_audit.items()
            if k not in ('modifiers','patterns')}
        payload['single_count_self_weight_audit']=self_weight_policy_audit
        payload['joint_volume_weight_policy']=volume_policy
        payload['etabs_beam_weight_policy']=beam_weight_policy
        payload['etabs_beam_weight_audit']=report['etabs_beam_weight_audit']
        payload['joint_volume_weight_audit']=report.get('joint_volume_weight_audit')
        payload['wall_base_restraint_policy']=cfg['wall_base_restraint_policy']
        payload['added_wall_mesh_support_tags']=extended_wall_supports
        from components.modal.storey_mass_convention import (
            validate_convention as _validate_mass_convention, DEFAULT as _DEFAULT_MASS_CONVENTION)
        mass_convention=_validate_mass_convention(cfg.get('storey_mass_allocation_convention'))
        if mass_convention!=_DEFAULT_MASS_CONVENTION:
            # Opt-in storey-ledger convention; absent key keeps the payload unchanged.
            payload['storey_mass_allocation_convention']=mass_convention
        if elastic_comparison:
            payload['elastic_etabs_comparison']=elastic_comparison
            report['elastic_etabs_comparison']={
                state:dict(frame_segments=len(plan['frame_segments']),
                           shell_objects=len(plan['shell_objects']),
                           shells_with_transverse_shear_approximation=sum(
                               not shell['transverse_shear_exact'] for shell in plan['shell_objects'].values()),
                           layered_shell_candidate_objects=sum(
                               shell.get('status')=='ELASTIC_COMPONENT_CANDIDATE_NOT_ETABS_EQUIVALENCE'
                               for shell in plan['shell_objects'].values()),
                           force_based_rigid_zone_segments=sum(
                               r.get('frame_formulation')=='ELASTIC_FORCE_BASED_RIGID_ZONE_CANDIDATE'
                               for r in plan['frame_segments']),
                           segments_with_offsets=sum(bool(any(r['joint_offsets_m'])) for r in plan['frame_segments']),
                           shear_flexible_segments=sum(r['shear_flexible'] for r in plan['frame_segments']),
                           native_end_offset_coverage=plan.get('native_end_offset_coverage', {}))
                for state,plan in elastic_comparison.items()
            }
            report['warnings'].append('State-specific elastic ETABS comparison settings applied to the stiffness input only. Review joint reactions and modal results for this rebuilt model.')
            for state, plan in elastic_comparison.items():
                offset_coverage = plan.get('native_end_offset_coverage', {})
                if offset_coverage.get('status') != 'NATIVE_RIGID_ZONE_INPUTS_MATCH_SOURCE_NOT_SOLVER_VALIDATION':
                    report['warnings'].append(
                        'ETABS elastic ' + state + ': SOURCE RIGID END-ZONE COVERAGE INCOMPLETE | '
                        + 'source_active=' + str(offset_coverage.get('native_active_rigid_zone_objects'))
                        + ' | exact_configured=' + str(offset_coverage.get('native_offsets_configured_exact_count'))
                        + ' | missing=' + str(offset_coverage.get('native_offsets_unmodeled_count'))
                        + ' | metadata_unavailable=' + str(offset_coverage.get('native_offset_metadata_missing_count'))
                        + ' | source_shear_conflict=' + str(offset_coverage.get('native_rigid_zone_on_selected_shear_flexible_objects'))
                        + '. Do not claim complete native ETABS stiffness or joint-reaction equivalence.')
        from OpenSees_Storey_Gravity_V131 import export_storey_gravity
        # The user-supplied 2026-11-16 worker log measured 1,614.536 s
        # inside storey gravity and its mesh-level Excel formula exporter.
        # Keep CSV/JSON numerical reconciliation mandatory. Full XLSX is a
        # separately generated optional artifact, not a prerequisite for FE
        # model, gravity preload or nonlinear analysis readiness.
        _formula_during_import=cfg.get('export_gravity_formula_workbook_on_import',False)
        if type(_formula_during_import) is not bool:
            raise ValueError('export_gravity_formula_workbook_on_import must be boolean')
        report['storey_gravity']=export_storey_gravity(
            folder,payload,cfg,meta.get('pattern_types',{}),
            generate_workbook=_formula_during_import)
        report['storey_gravity_formula_workbook_status']=(
            'READY' if _formula_during_import else 'DEFERRED_OPTIONAL_FROM_SAVED_MODEL')
        if not _formula_during_import:
            report['warnings'].append(
                'Storey gravity CSV/JSON reconciled; optional mesh-level Excel formulas '
                'deferred. Run python -m components.gravity.storey_loads --workbook '
                'EXPORT_FOLDER without ETABS or model reconstruction.')
        from OpenSees_Model_Audit_V130 import audit
        emit(f"[ASSEMBLY PHASE OK] Model data, member audits and load ledger | "
              f"seconds={time.perf_counter()-_phase_clock:.3f}")
        _phase_clock=time.perf_counter()
        emit("[ASSEMBLY PHASE START] Independent load-path audit")
        report['load_path_audit']=audit(folder,payload,topology,loads)
        emit(f"[ASSEMBLY PHASE OK] Independent load-path audit | "
              f"seconds={time.perf_counter()-_phase_clock:.3f}")
        report.update(frame_objects=len(segments),frame_segments=len(frame_elements),area_objects=len(area_children),
                      shell_mesh_cells=len(shells),source_nodes=len(source_nodes),mesh_nodes=len(nodes),
                      excluded_none_section_frame_objects=null_frames,total_downward_load_kN=total,
                      total_seismic_weight_including_fixed_nodes_kN=sum(nodal_mass.values())*GRAVITY_M_S2,
                      active_horizontal_seismic_weight_kN=sum(m for n,m in nodal_mass.items() if not all(supports.get(str(n),[0]*6)[:2]))*GRAVITY_M_S2,gravity_by_pattern_kN=ledger,
                      elastic_assembled=False)
        for member in hinged_release_review:
            member['elastic_status']='ASSEMBLED_SOURCE_END_RELEASES'
            report['warnings'].append(
                f"ETABS frame unique ID {member['etabs_unique_frame_id']} | "
                f"OpenSees topology tag {member['opensees_topology_preview_tag']} | "
                f"OpenSees elastic element tags {member['solver_element_tags']}: "
                "assembled with source My/Mz end releases and zero torsional transfer.")
        if hinged_release_review:
            report['warnings'].append(
                'Reviewed nonlinear brace response unavailable: connection and cyclic '
                'buckling/fracture behavior are unverified. The exploratory axial-only '
                'corotTruss + Steel01 model does not establish nonlinear qualification; '
                'see hinged_brace_release_review.')
        if cfg.get('linear_shell_stiffness_policy')=='TABULATED_REVIEWED_THIN_SHELL':
            report['warnings'].append(
                'ULS tabulated linear ShellMITC4/ElasticMembranePlateSection candidate selected; OpenSees transverse shear scales with plate bending and DOES NOT exactly equal ETABS source v13/v23. Run tests and separately verify object modifiers before ETABS equivalence.')
        elif cfg.get('wall_flexural_stiffness_basis','GROSS')!='GROSS':
            report['warnings'].append(
                f"Shear-wall shells use NBC 105:2025 Table 3-1 basis {cfg['wall_flexural_stiffness_basis']} "
                '(E scaled per limit state; membrane and plate scale together). Cracked/uncracked choice is a design judgement.')
        else:
            report['warnings'].append(
                'Without explicit elastic shell comparison modifiers, core walls use gross source E/thickness; verify cracked-wall stiffness for NBC design use.')
        report['warnings'] += [
            'Standard elastic ULS frame EI uses beam 0.35 and column 0.70. Explicit elastic ETABS comparison factors take priority for their configured states.',
            'Standard floor bending uses the project IS 16700 slab factor. Physical thickness controls weight, including in elastic comparison states.',
            'Joint-volume policy is recorded separately from geometric stiffness end offsets. AUDIT_ONLY preserves gross weight, VERIFIED_SINGLE_OWNER requires verified centroidal RCC solids and must be reconciled with ETABS.',
            'Only extracted distributed frame/area loads are assembled; point loads, temperature, prestress and link actions require explicit additional transfer if assigned.']

        # Include wall/column mesh masses between floors. The old ledger only
        # summed diaphragm slaves and silently omitted these source weights.
        # Tributary convention [REF NBC105-2025 §5.2, printed p. 30]: Wi is
        # the dead plus factored live load between the mid-heights of adjacent
        # storeys; nodes below the first floor stay with floor 1 so the total
        # is preserved. Fixed-base masses are excluded consistently with the
        # horizontal eigenproblem.
        from components.modal.storey_mass_convention import storey_index_lookup, storey_share_lookup
        groups=sorted(payload['diaphragms'],key=lambda g:g['master_xyz'][2])
        # Reuse exact elevation assignments across patterns; retain every load sum.
        floor_elevations = [g['master_xyz'][2] for g in groups]
        floor_index_at = storey_index_lookup(floor_elevations)
        story_rows=[]
        for g in groups:
            story_rows.append(dict(story_number=g['storey_number'],story_name=f"Storey_{g['storey_number']}",height_m=g['master_xyz'][2]-payload['base_z_m'],master_node_tag=g['master_tag'],dead_load_kN=0.,storage_live_load_kN=0.,other_live_load_kN=0.,roof_live_load_kN_ignored=0.,input_note='All active nodal source weights included; inter-floor weights assigned by NBC 105:2025 5.2 mid-height rule; fixed-base masses excluded. Compare with ETABS tributary conventions.'))
        if mass_convention!=_DEFAULT_MASS_CONVENTION:
            from components.modal.storey_mass_convention import BASE as _BASE_ROW
            floor_shares_at = storey_share_lookup(floor_elevations, payload['base_z_m'], mass_convention)
            base_excluded=dict(dead_load_kN=0.,storage_live_load_kN=0.,other_live_load_kN=0.,roof_live_load_kN_ignored=0.)
            for row in story_rows:
                row['input_note']=('All active nodal source weights included; storey_mass_allocation_convention='
                                   +mass_convention+' (opt-in, see storey_mass_convention.py); fixed-base masses excluded.')
        for pat,values in patterns.items():
            key=story_columns[pat]
            for node,vec in values.items():
                if all(payload['supports'].get(str(node),[0]*6)[:2]):continue
                z=payload['nodes'][int(node)][2] if int(node) in payload['nodes'] else payload['nodes'][str(node)][2]
                if mass_convention!=_DEFAULT_MASS_CONVENTION:
                    for index,share in floor_shares_at(z):
                        (base_excluded if index==_BASE_ROW else story_rows[index])[key]-=float(vec[2])*share
                    continue
                index=floor_index_at(z)
                story_rows[index][key]-=float(vec[2])
        represented=sum(r['dead_load_kN']+_T5_1["storage_live"]*r['storage_live_load_kN']+_T5_1["other_live"]*r['other_live_load_kN'] for r in story_rows)
        report['story_ledger_active_weight_kN']=represented
        if mass_convention!=_DEFAULT_MASS_CONVENTION:
            excluded=base_excluded['dead_load_kN']+_T5_1["storage_live"]*base_excluded['storage_live_load_kN']+_T5_1["other_live"]*base_excluded['other_live_load_kN']
            report['storey_mass_allocation_convention']=mass_convention
            report['story_ledger_base_row_excluded_weight_kN']=excluded
            represented+=excluded  # single mass ledger: floors + base row = active nodal weight
        report['story_ledger_mass_error_percent']=100*abs(represented-report['active_horizontal_seismic_weight_kN'])/max(1.,report['active_horizontal_seismic_weight_kN'])
        if report['story_ledger_mass_error_percent']>1e-7:
            raise ValueError('Story ledger does not reconcile with the assembled active nodal mass.')

        # Keep the last complete model and story files until the new ledger reconciles.
        with story_file.open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=['story_number','story_name','master_node_tag','height_m','elevation_m']); w.writeheader()
            for g in groups:
                # Normalize sub-nanometre decimal noise in the CSV only. The
                # solver geometry and its source fingerprints retain full precision.
                height = round(g['master_xyz'][2] - payload['base_z_m'], 9)
                w.writerow(dict(story_number=g['storey_number'],story_name=f"Storey_{g['storey_number']}",master_node_tag=g['master_tag'],height_m=height,elevation_m=height))
        fields=['story_number','story_name','height_m','master_node_tag','dead_load_kN','storage_live_load_kN','other_live_load_kN','roof_live_load_kN_ignored','input_note']
        with story_weights_file.open('w',encoding='utf-8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(story_rows)
        from components.model.input_identity import geometry_sha256, input_identity
        data_path = folder/'OpenSees_Complete_Model_Data_V118.json'
        _write(data_path,payload)
        report['input_identity'] = input_identity({**payload, 'nodes': {str(n): xyz for n, xyz in nodes.items()}})
        report['model_geometry_sha256'] = geometry_sha256(payload)
        report['elastic_assembled']=True
    except Exception as exc:
        import traceback
        report['assembly_errors'].append(f'{type(exc).__name__}: {exc}')
        report['assembly_traceback']=traceback.format_exc()
        report['elastic_assembled']=False
        payload=None
        # Block model readers even if later diagnostic packaging also fails.
        _write(folder/manifest['report'],report)
    from OpenSees_ID_Audit_V120 import export_id_audit
    export_id_audit(folder, payload, report)
    # Always emit stable entries. A blocked entry reports the precise defect;
    # analysis windows do not fall back to a stale skeleton or load-only model.
    emit('[ASSEMBLY PHASE START] Export runtime packaging')
    package_runtime(runtime_dir, folder)
    from components.inputs.project_workbooks import copy_project_workbooks
    copy_project_workbooks(runtime_dir,folder)
    specs={'gravity_model_script':('OpenSees_Complete_Gravity_Model.py','elastic',False),
           'modal_model_script':('OpenSees_Complete_Linear_Model.py','elastic',True),
           'linear_model_script':('OpenSees_Complete_Linear_Model.py','elastic',True),
           'nonlinear_model_script':('OpenSees_Complete_Nonlinear_Model.py','nonlinear',True)}
    for role,(filename,mode,preload) in specs.items():
        manifest[role]=filename
        meta_inputs=dict(support_node_tags=[int(n) for n,v in (payload or {}).get('supports',{}).items() if v[2]],
                         total_downward_load_kN=(payload or {}).get('total_downward_load_kN'),load_steps=10,
                         coverage_note='Assembled frame/area distributed loads and self-weight; see V118 report for unsupported source actions and validation limits.')
        # A standalone gravity entry must not default to a reduced seismic preload.
        default_profile='GRAVITY_1.0D_1.0L' if role=='gravity_model_script' else 'SEISMIC_SOURCE'
        _write(folder/filename,"# Generated complete-model entry; units kN, m, s.\nfrom pathlib import Path\nimport sys, json, os\nos.environ.setdefault('OPENSEES_GRAVITY_PROFILE',"+repr(default_profile)+")\nHERE=Path(__file__).resolve().parent\nsys.path.insert(0,str(HERE/'OpenSees_Runtime_V118'))\nGRAVITY_GUI_INPUTS = "+repr(meta_inputs)+"\nfrom OpenSees_Complete_Export_V118 import build_complete_model\nMODEL_REPORT = build_complete_model(HERE, mode="+repr(mode)+", preload="+repr(preload)+", limit_state=os.environ.get('OPENSEES_LIMIT_STATE','ULS'))\nPD_FILE=HERE/'OpenSees_IS16700_Initial_PDelta_Results.json'\nIS16700_INITIAL_PDELTA_RESULTS=json.loads(PD_FILE.read_text(encoding='utf-8-sig')) if PD_FILE.is_file() else {}\n")
    manifest['story_master_csv']=story_file.name if payload else None
    manifest['esm_story_weight_csv']=story_weights_file.name if payload else None
    manifest['readiness_manifest']='OpenSees_Model_Readiness_Template_V116.json'
    template=runtime_dir/manifest['readiness_manifest']
    if template.exists() and not (folder/template.name).exists(): shutil.copy2(template,folder/template.name)
    area_config=folder/'OpenSees_Area_Model_Config_V116.json'
    if not area_config.exists() and (runtime_dir/'OpenSees_Area_Model_Config_TEMPLATE_V116.json').exists():
        shutil.copy2(runtime_dir/'OpenSees_Area_Model_Config_TEMPLATE_V116.json',area_config)
    manifest['elastic_assembled']=bool(payload); manifest['nonlinear_ready']=False
    _write(folder/'RUN_EXPORTED_PROJECT_GUI.py',
        "from pathlib import Path\nimport sys\nimport tkinter as tk\nHERE=Path(__file__).resolve().parent\nsys.path.insert(0,str(HERE/'OpenSees_Runtime_V118'))\nfrom ETABS_to_OpenSeesPy_Section_Review_V116_NBC105_Area_NLTHA import App\nif __name__=='__main__':\n    root=tk.Tk()\n    from OpenSees_Window_Manager_V129 import install_windows_menu\n    install_windows_menu(root)\n    app=App(root)\n    app.out.set(str(HERE))\n    root.mainloop()\n")
    if payload is not None:
        _write(folder/manifest['report'],report)
    _write(folder/MANIFEST,manifest)
    from OpenSees_Mapping_Audit_V125 import export_excel
    emit('[ASSEMBLY PHASE START] Mapping and load audit workbook')
    export_excel(folder)
    emit('[ASSEMBLY PHASE OK] Export and mapping workbook complete')
    return manifest,report


def lintel_elastic_candidate_factors():
    """Return {ETABS wall object id: stiffness factor} for the elastic lintel candidate.

    [REF docs/source/components/model/assembly.py.md]
    Default OFF. Set OPENSEES_LINTEL_ELASTIC_FACTOR (for example 0.15, the full-scale
    effective bending stiffness of L112, Naish et al. 2013) to model the 1.5 m lintel wall
    objects listed in engineering/model_candidates/lintel_wall_objects.json as ELASTIC
    shells (E and in-plane stiffness scaled by the factor) instead of E_SFI_MVLEM_3D
    panels. A model-hypothesis candidate: no nonlinear coupling-beam capacity, not ETABS
    equivalence and not an acceptance model.
    """
    raw=os.environ.get('OPENSEES_LINTEL_ELASTIC_FACTOR','').strip()
    if not raw: return {}
    factor=float(raw)
    if not 0.0<factor<=1.0: raise ValueError('OPENSEES_LINTEL_ELASTIC_FACTOR must be in (0, 1]')
    from components.model.lintel_beam_hinge import lintel_objects
    return {oid:factor for oid in lintel_objects()}


def apply_gravity_profile(data,cfg,profile,pattern_types=None):
    """Rebuild gravity only from unfactored loads; seismic mass stays unchanged. [REF docs/source/components/model/assembly.py.md (source not stated in repo; physics rule to be sourced)]"""
    from OpenSees_Storey_Gravity_V131 import classify
    from components.model.load_case_purpose import (
        audit_load_case_purpose, require_nbc_seismic_basis, classify_load_pattern)
    category_overrides=cfg.get('seismic_load_categories',{})
    if profile in ('AS_CONFIGURED','SEISMIC_SOURCE'):
        factors=dict(cfg['gravity_factors'])
        purpose_audit=audit_load_case_purpose(
            profile,factors,cfg['mass_factors'],
            category_overrides=category_overrides,
            present_patterns=data.get('unfactored_patterns',{}))
        if profile=='SEISMIC_SOURCE':
            purpose_audit=require_nbc_seismic_basis(data,cfg)
        return dict(profile=profile,factors=factors,
                    load_case_purpose_audit=purpose_audit,
                    scope='SEISMIC: configured gravity preload and independently configured seismic mass factors. NBC 105:2025 Clause 5.2 Table 5-1 requires D=1.0, storage live=0.6, other live=0.3, roof live=0.0 for seismic weight. This is intentionally not equal to gravity-only 1.0D+1.0L; inspect pattern-level audit and P-Delta purpose.')
    allowed={'GRAVITY_1.0D_1.0L':(1.0,1.0),'GRAVITY_1.2D_1.5L':(1.2,1.5),'UPLIFT_0.9D':(.9,0.)}
    if profile not in allowed:raise ValueError('Unknown gravity profile '+profile)
    if not data.get('unfactored_patterns'):raise ValueError('Case-specific PDelta needs unfactored source patterns')
    dead,live=allowed[profile];factors={};gravity={};ledger={}
    for pattern,nodes in data['unfactored_patterns'].items():
        # When a project-specific occupancy category was explicitly reviewed,
        # apply it consistently to the full-gravity comparison. An unknown
        # source pattern must still fail without a reviewed category.
        source_category=classify_load_pattern(
            pattern,explicit_category=category_overrides.get(pattern))
        if source_category!='UNCLASSIFIED':
            kind='DEAD' if source_category=='DEAD' else 'LIVE'
        else:
            kind=classify('area_load',pattern,(pattern_types or {}).get(pattern))[1]
        if kind=='UNCLASSIFIED':raise ValueError('Cannot assign DL/LL factor to unclassified pattern '+pattern)
        factor=dead if kind=='DEAD' else live;factors[pattern]=factor
        gravity[pattern]={node:[float(v)*factor for v in values] for node,values in nodes.items()}
        ledger[pattern]=-sum(values[2] for values in gravity[pattern].values())
    data['gravity']=gravity;data['gravity_by_pattern_kN']=ledger;data['total_downward_load_kN']=sum(ledger.values())
    scope='Fresh combination preload with PDelta transformations; seismic mass retained from source mass factors'
    if profile=='GRAVITY_1.0D_1.0L':
        scope='Unfactored 100% dead plus 100% live gravity comparison, including assigned roof live; seismic mass factors unchanged. Match ETABS case and model.'
    purpose_audit=audit_load_case_purpose(
        profile,factors,cfg['mass_factors'],
        category_overrides=category_overrides,
        present_patterns=data.get('unfactored_patterns',{}))
    return dict(profile=profile,factors=factors,scope=scope,
                load_case_purpose_audit=purpose_audit)


def export_gravity_beam_actions(ops,data,folder,limit_state,mode):
    """Concurrent solver end actions for the full applied gravity preload. [REF docs/source/components/model/assembly.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    rows=[]
    for tag,e in enumerate(data['frames'],100001):
        if e.get('category')!='BEAM':continue
        values=list(ops.eleResponse(tag,'localForce'))
        if len(values)!=12:continue
        for end,offset in (('I',0),('J',6)):
            rows.append(dict(source_frame=e['object'],solver_tag=tag,end=end,node=e['nodes'][0 if end=='I' else 1],limit_state=limit_state,mode=mode,N_kN=values[offset],Vy_kN=values[offset+1],Vz_kN=values[offset+2],T_kNm=values[offset+3],My_kNm=values[offset+4],Mz_kNm=values[offset+5],scope='Concurrent full gravity preload end actions; NOT unique floor-panel tributary UDL or design load-combination envelope'))
    path=Path(folder)/('Gravity_Beam_End_Actions_'+limit_state+'_V141.csv')
    if rows:
        with path.open('w',encoding='utf-8-sig',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    return path


def _thin_floor_trial(shells, audit, cfg, limit_state):
    """Validate the reviewed conventional thin floor inventory before assembly.

    The CSV snapshot is supplied as bytes. The physical thickness (m) and
    material must match each mesh cell. No wall properties are changed.
    [REF docs/source/components/model/assembly.py.md]
    """
    factor = {"ULS": .25, "SLS": .35}.get(limit_state)
    key = "slab_bending_factor_sls" if limit_state == "SLS" else "slab_bending_factor"
    if factor is None or cfg.get(key) != factor:
        raise ValueError("Check the reviewed floor bending factor and limit state.")
    if not isinstance(audit, bytes):
        raise ValueError("Supply the original floor assignment CSV as bytes.")
    assignments = {}
    for row in csv.DictReader(io.StringIO(audit.decode("utf-8-sig"))):
        if row.get("geometry_category") != "FLOOR" and row.get("property_type") != "slab":
            continue
        oid = row.get("etabs_area_object")
        if (not oid or oid in assignments or row.get("geometry_category") != "FLOOR"
                or row.get("property_type") != "slab"):
            raise ValueError("Duplicate or inconsistent floor assignment.")
        try:
            raw = json.loads(row["raw_property_api"])["GetSlab"]
            record = ast.literal_eval(raw) if isinstance(raw, str) else raw
            if (not isinstance(record, (tuple, list)) or len(record) != 8
                    or tuple(record[:2]) != (0, 1) or record[-1] != 0):
                raise ValueError("Expected a successful conventional ShellThin record.")
            assignments[oid] = (row["assigned_property"], record[2], _positive(record[3], "thickness"))
        except (KeyError, SyntaxError, ValueError, TypeError) as exc:
            raise ValueError(f"Invalid thin floor source for area {oid}.") from exc
    seen, properties, count = set(), {}, 0
    for panel in shells:
        if panel["category"] != "FLOOR":
            continue
        oid, p = str(panel["object"]), panel["properties"]
        name = p["property"]
        if (assignments.get(oid) != (name, p["material"], p["thickness"])
                or properties.setdefault(name, p) != p):
            raise ValueError(f"Mismatch between floor panel and source for area {oid}.")
        seen.add(oid)
        count += 1
    if not seen or seen != set(assignments):
        raise ValueError("Incomplete floor panel coverage.")
    return dict(element="ShellDKGQ", section="ElasticMembranePlateSection",
                bending_factor=factor, objects=len(seen), panels=count,
                source_sha256=hashlib.sha256(audit).hexdigest())


def _add_thin_floor_panel(ops, tag, panel, used_sections, trial):
    """Create an audited elastic floor. Physical depth is in m and E in kN/m².

    [REF docs/source/components/model/assembly.py.md]
    """
    if panel["category"] != "FLOOR":
        raise ValueError("Thin floor trial cannot replace a wall.")
    p = panel["properties"]
    section_key = (p["property"], "THIN_FLOOR_TRIAL")
    if section_key not in used_sections:
        sec = 500000 + len(used_sections)
        # Gross membrane and physical depth. Existing nodal mass is retained.
        ops.section(trial["section"], sec, p["E"], p["nu"], p["thickness"], 0., trial["bending_factor"])
        used_sections[section_key] = sec
    ops.element(trial["element"], tag, *panel["nodes"], used_sections[section_key])
    if ops.eleType(tag) != trial["element"] or tuple(ops.eleNodes(tag)) != tuple(panel["nodes"]):
        raise ValueError(f"Native floor connectivity mismatch at element {tag}.")


@timed_outputs('Model construction and optional gravity preload','folder')
def build_complete_model(folder, *, mode='elastic', preload=False, limit_state='ULS',
                        research_profile=None, gravity_system='UmfPack',
                        wall_boundary_manifest=None, expected_boundary_sha256=None,
                        native_edge_gravity=False, element_map_output=None, diagnostic_w42=False,
                        first_order=False, lintel_top_edge_fractions=None, wall_corner_transfer=None,
                        thin_floor_audit=None, before_preload=None, damper_hosts='AUTO'):
    """Build all supported structural families, loads, mass and diaphragms.

    [REF R10 NBC105-2025 §9.3.1, printed pp. 45–46 (3D model, gravity, P-Delta)] [REF R02 Kolozvari et al. 2023 (E-SFI-MVLEM-3D)]
    [REF components/model/section_tags.py (fibre section tags validated against ETABS section names)]
    """
    if thin_floor_audit is not None and (mode != 'nonlinear' or research_profile != 'LITERATURE_BUILDING_NL_V161'
                                         or native_edge_gravity or preload or first_order):
        raise ValueError("The thin floor comparison requires an unloaded nonlinear research assembly.")
    if first_order and (mode != 'elastic' or preload or native_edge_gravity):
        raise ValueError('First-order load combinations require an unloaded elastic assembly')
    if wall_corner_transfer is not None and (mode != 'nonlinear' or research_profile != 'LITERATURE_BUILDING_NL_V161'):
        raise ValueError('Wall corner transfer requires the full nonlinear wall research profile')
    research=research_profile in ('LITERATURE_EXPLORATORY_V138','LITERATURE_FRAME_NL_ELASTIC_WALL_V138','LITERATURE_BUILDING_NL_V161')
    research_elastic_walls=research_profile=='LITERATURE_FRAME_NL_ELASTIC_WALL_V138'
    if research_profile is not None and not research:raise ValueError('Unknown exploratory profile')
    if research and mode!='nonlinear':raise ValueError('Exploratory profile is only for the explicitly nonlinear research route')
    from components.inputs.project_output_layout import has_incomplete_import, verify_import_completion
    folder = Path(folder)
    if has_incomplete_import(folder):
        raise ValueError('Selected ETABS import is incomplete. Complete the import before analysis.')
    report_path = folder/'OpenSees_Complete_Export_Report_V118.json'
    report_bytes = report_path.read_bytes()
    report = json.loads(report_bytes.decode('utf-8-sig'))
    if report['assembly_errors']: raise ValueError('Complete export blocked: '+'; '.join(report['assembly_errors']))
    verify_import_completion(folder, report_name=report_path.name,
                             report_sha256=hashlib.sha256(report_bytes).hexdigest())
    data = _read(folder/'OpenSees_Complete_Model_Data_V118.json')
    cfg=_read(folder/'OpenSees_Complete_Model_Config_V118.json')
    elastic_edge_plan = cfg.get("elastic_wall_edge_plan") if mode == "elastic" else None
    # The nonlinear and damped runners install the dampers and remove these braces themselves.
    from components.model import damper_hosts as damper_host_rules
    from components.shared.file_hashing import sha256_file as _file_sha256
    damper_host_plan = damper_host_rules.resolve(
        folder, data, cfg, damper_hosts if mode == 'elastic' else damper_host_rules.KEEP,
        model_sha256=_file_sha256(folder/'OpenSees_Complete_Model_Data_V118.json'),
        config_sha256=_file_sha256(folder/'OpenSees_Complete_Model_Config_V118.json'))
    omitted_hosts = set(damper_host_plan['frames'])
    from components.model.input_identity import verify_assembly_identity
    identity = verify_assembly_identity(data, report)
    floor_trial = (_thin_floor_trial(data["shells"], thin_floor_audit, cfg, limit_state)
                   if thin_floor_audit is not None else None)
    print('[INPUT IDENTITY] ' + identity['label'] + ' | cap ' + str(identity['cap_truss_storeys']), flush=True)
    boundary_plan=None
    if wall_boundary_manifest:
        if research_profile!='LITERATURE_BUILDING_NL_V161' or mode!='nonlinear':
            raise ValueError('Boundary mapping is restricted to the full research nonlinear wall profile')
        from components.nonlinear_time_history.wall_boundary_mapping import load_boundary_plan
        from components.shared.file_hashing import sha256_file
        boundary_plan=load_boundary_plan(data,sha256_file(folder/'OpenSees_Complete_Model_Data_V118.json'),
            wall_boundary_manifest,int(cfg.get('wall_macro_fibers',5)),expected_sha256=expected_boundary_sha256)
    load_audit=_read(folder/'OpenSees_Load_Conversion_Audit.json')
    if any(e.get('category')=='FLOOR' for e in data.get('shells',[])) and any(load_audit.get(k)!='READ' for k in ('direct_uniform_loads_status','uniform_load_sets_status')):
        raise ValueError('Stale or unverified area-load extraction: re-export with the current launcher before analysis. Earlier equilibrium/modal PASS does not verify missing slab load sets.')
    import os
    profile=os.environ.get('OPENSEES_GRAVITY_PROFILE','AS_CONFIGURED')
    if native_edge_gravity and (
        mode != 'elastic' or preload or limit_state != 'ULS'
        or profile != 'GRAVITY_1.0D_1.0L'
        or os.environ.get('OPENSEES_SUPPORT_CASE') != 'PHYSICAL_32'
        or os.environ.get('OPENSEES_GRAVITY_GUI_MODE')
        or os.environ.get('OPENSEES_GRAVITY_WALL_SUPPORT_STRATEGY')
    ):
        raise ValueError('Native edge assembly requires the elastic ULS physical-32 full gravity run')
    meta=_read(folder/'OpenSees_Source_Model_Metadata_V118.json')
    gravity_context=apply_gravity_profile(data,cfg,profile,meta.get('pattern_types',{}))
    purpose_audit=gravity_context.get('load_case_purpose_audit',{})
    print('[LOAD CASE PURPOSE] '+json.dumps({
        'profile': profile,
        'purpose': purpose_audit.get('purpose'),
        'status': purpose_audit.get('status'),
        'issue_count': len(purpose_audit.get('issues',[])),
        'factors': gravity_context.get('factors',{}),
        'seismic_mass_factors': cfg.get('mass_factors',{}),
        'rule': purpose_audit.get('citation'),
    },default=str),flush=True)
    if purpose_audit.get('issues'):
        print('[LOAD CASE PURPOSE REVIEW] '+json.dumps(
            purpose_audit['issues'],default=str),flush=True)
    requested_strategy=os.environ.get('OPENSEES_GRAVITY_WALL_SUPPORT_STRATEGY',
                                      'ETABS_SOURCE_SUPPORTS')
    # Only the gravity GUI opts in. Other modal/RSA/NLTHA runs retain the
    # exported support baseline, even when custom environment is present.
    if requested_strategy!='ETABS_SOURCE_SUPPORTS' and not os.environ.get('OPENSEES_GRAVITY_GUI_MODE'):
        raise ValueError('Wall-base support sensitivity mode is allowed only in the gravity GUI')
    # Preserve the source's horizontal restraint classification to avoid
    # inventing base seismic mass when the 44 shell mesh restraints are freed.
    source_supports_for_mass={str(tag):list(flags) for tag,flags in data['supports'].items()}
    etabs_reaction_support_audit=None
    support_case_evidence=None
    # Shared physical boundary-condition choice for ESM, Rayleigh, modal,
    # MRSM, LTHA and NLTHA. Gravity GUI retains its legacy comparison routing
    # unless the operator explicitly invokes this shared case selector.
    from components.model.support_case_contract import (
        select_support_case, PROJECT_PRIMARY_32)
    raw_shared_case=os.environ.get('OPENSEES_SUPPORT_CASE','').strip()
    if raw_shared_case and not os.environ.get('OPENSEES_GRAVITY_GUI_MODE'):
        if requested_strategy!='ETABS_SOURCE_SUPPORTS':
            raise ValueError('Do not mix the legacy gravity sensitivity strategy and shared node case')
        source_topology=_read(folder/'OpenSees_Element_Connectivity.json')
        support_case_evidence=select_support_case(
            data,source_topology,raw_shared_case,
            wall_base_extension=_gravity_wall_support_strategy)
        data['supports']=support_case_evidence['supports']
        added_gravity_supports=support_case_evidence['added_wall_mesh_support_tags']
        requested_strategy=support_case_evidence['profile']
    elif (not raw_shared_case and not os.environ.get('OPENSEES_GRAVITY_GUI_MODE')
          and {str(x) for x in PROJECT_PRIMARY_32}.issubset(data['supports'])):
        # This thesis source has all 32 validated physical tags. Do not
        # silently apply them to foreign toy/archived models without those IDs.
        source_topology=_read(folder/'OpenSees_Element_Connectivity.json')
        support_case_evidence=select_support_case(
            data,source_topology,'PHYSICAL_32',
            wall_base_extension=_gravity_wall_support_strategy)
        data['supports']=support_case_evidence['supports']
        added_gravity_supports=[]
        requested_strategy='PHYSICAL_32'
    if support_case_evidence is not None:
        pass  # canonical selection already applied; preserve source metadata
    elif requested_strategy=='ETABS_NONZERO_REACTION_DIAGNOSTIC':
        # ETABS FZ=0 is NOT proof of a free native restraint: this is opt-in.
        if profile!='GRAVITY_1.0D_1.0L':
            raise ValueError('Reaction diagnostic requires full 1.0D+1.0L gravity')
        original_table=os.environ.get('OPENSEES_GRAVITY_ETABS_TABLE','').strip()
        audit_folder=os.environ.get('OPENSEES_GRAVITY_AUDIT_DIR','').strip()
        if not original_table or not audit_folder:
            raise ValueError('Reaction diagnostic requires original ETABS table and audit folder')
        from components.gravity.etabs_reaction_support_filter import classify_supports
        topology=_read(folder/'OpenSees_Element_Connectivity.json')
        data['supports'],etabs_reaction_support_audit=classify_supports(
            original_table,topology,data['supports'])
        added_gravity_supports=[]
        target=Path(audit_folder).resolve()
        target.mkdir(parents=True,exist_ok=True)
        (target/'ETABS_Nonzero_Reaction_Support_Audit.json').write_text(
            json.dumps(etabs_reaction_support_audit,indent=2),encoding='utf-8')
    elif os.environ.get('OPENSEES_GRAVITY_GUI_MODE'):
        topology=_read(folder/'OpenSees_Element_Connectivity.json')
        supports,added_gravity_supports=_gravity_wall_support_strategy(
            data,topology,requested_strategy)
        data['supports']=supports
    else:
        added_gravity_supports=[]
    if support_case_evidence is not None:
        print('[MODEL SUPPORT CASE]',json.dumps({
            k:v for k,v in support_case_evidence.items() if k!='supports'
        },sort_keys=True),flush=True)
        print('[MODEL SUPPORT NATIVE GATE] NOT_VERIFIED: ETABS equivalence requires '
              'source-matched wall-base force transfer. No fixed mesh count.',flush=True)
    print('[GRAVITY WALL SUPPORT STRATEGY]',
          json.dumps(dict(strategy=requested_strategy,
                          added_mesh_fixed_nodes=added_gravity_supports,
                          support_count=len(data['supports']))),flush=True)
    print('[GRAVITY PROFILE]',json.dumps(gravity_context),flush=True)
    if data.get('config_sha256')!=hashlib.sha256((folder/'OpenSees_Complete_Model_Config_V118.json').read_bytes()).hexdigest():
        raise ValueError('Model config changed after assembly. Use Rebuild from saved export before running analysis.')
    if limit_state not in ('ULS','SLS'):raise ValueError('limit_state must be ULS or SLS')
    if mode not in ('elastic','nonlinear'): raise ValueError('Unknown model mode')
    if gravity_system not in ('UmfPack', 'SparseGeneral'):
        raise ValueError('gravity_system must be UmfPack or SparseGeneral')
    comparison=data.get('elastic_etabs_comparison',{}).get(limit_state)
    if comparison is None and limit_state in cfg.get('elastic_etabs_comparison',{}):
        raise ValueError('Rebuild the configured ETABS comparison state with the current runtime.')
    if comparison is not None and mode!='elastic':
        raise ValueError('Use an elastic model for the configured ETABS comparison state.')
    stiffness_basis=('ETABS_ELASTIC_COMPARISON' if comparison is not None
                     else cfg.get('linear_shell_stiffness_policy','LEGACY_GROSS_SHELL'))
    if comparison is not None and any(
            p.get('status')=='ELASTIC_COMPONENT_CANDIDATE_NOT_ETABS_EQUIVALENCE'
            for p in comparison['shell_objects'].values()):
        stiffness_basis='ETABS_ELASTIC_LAYERED_SHELL_CANDIDATE'
    if comparison is not None and any(
            p.get('frame_formulation')=='ELASTIC_FORCE_BASED_RIGID_ZONE_CANDIDATE'
            for p in comparison['frame_segments']):
        stiffness_basis=('ETABS_ELASTIC_LAYERED_SHELL_AND_RIGID_ZONE_CANDIDATE'
                         if stiffness_basis=='ETABS_ELASTIC_LAYERED_SHELL_CANDIDATE'
                         else 'ETABS_ELASTIC_FORCE_BASED_RIGID_ZONE_CANDIDATE')
    if floor_trial is not None:
        stiffness_basis = 'RESEARCH_THIN_FLOOR_SHELLDKGQ'
        print('[THIN FLOOR TRIAL]', json.dumps(floor_trial), flush=True)
    print('[ELASTIC STIFFNESS BASIS]',limit_state,stiffness_basis,flush=True)
    if comparison is not None:
        coverage=comparison.get('native_end_offset_coverage',{})
        print('[ETABS SOURCE RIGID END-ZONE COVERAGE]',
              json.dumps({key:coverage.get(key) for key in (
                  'status','native_active_rigid_zone_objects',
                  'native_offsets_configured_exact_count',
                  'native_offsets_unmodeled_count',
                  'native_rigid_zone_on_selected_shear_flexible_objects',
                  'native_offset_metadata_missing_count',
                  'engineering_acceptance')},allow_nan=False),flush=True)
    if mode=='nonlinear' and not research and not cfg.get('nonlinear_parameters_reviewed'):
        raise ValueError('Nonlinear model requires reviewed frame and wall constitutive inputs. Set nonlinear_materials_file and nonlinear_wall_fsam_tags in OpenSees_Complete_Model_Config_V118.json after calibration. The elastic assembled model is available for conversion/gravity checks.')
    from OpenSees_Mapping_Audit_V125 import read as read_mapping,OVERRIDES,add_device
    scenario=read_mapping(folder,OVERRIDES)
    if mode == 'nonlinear' and (scenario.get('taylor_workbook_sha256') or (folder/'Taylor_FVD_Input.xlsx').exists()):
        from components.nonlinear_time_history.taylor_case import preflight as check_taylor
        check_taylor(folder, {})
    overrides=scenario.get('assignments',{}) if scenario.get('active') else {}
    if mode=='elastic' and any(v.get('target') in ('FVD_MAXWELL','BRB_STEEL02') for v in overrides.values()):
        raise ValueError('Active FVD/BRB scenario requires a calibrated nonlinear model. Disable scenario activation to run the unchanged elastic baseline.')
    device_catalog=()
    if mode=='nonlinear' and overrides:
        from components.nonlinear_time_history.device_recording import active_device_catalog
        device_catalog=active_device_catalog(folder,data['frames'],scenario=scenario,validate=True)
    from components.model.load_and_diaphragm_audit import rigid_floor_check
    rigid_floor_check(data)
    import openseespy.opensees as ops
    ops.wipe(); ops.model('basic','-ndm',3,'-ndf',6)
    for n,p in data['nodes'].items(): ops.node(int(n),*p)
    for n,flags in data['supports'].items(): ops.fix(int(n),*flags)
    for g in data['diaphragms']:
        ops.node(g['master_tag'],*g['master_xyz']); ops.fix(g['master_tag'],0,0,1,1,1,0)
        if g['slave_node_tags']: ops.rigidDiaphragm(3,g['master_tag'],*g['slave_node_tags'])
    if data.get('regular_grid_m') and data['diaphragms']:
        expected = {int(n) for group in data['diaphragms'] for n in group['slave_node_tags']}
        missing = expected.difference(ops.getConstrainedNodes())
        if missing:
            raise ValueError(f'OpenSees omitted {len(missing)} diaphragm nodes, including {min(missing)}')
    if mode=='nonlinear':
        import runpy
        from Define_Section_V109 import define_all_fiber_sections
        material_overrides={}
        brace_parameters={'fy_kN_m2':345000.,'hardening_ratio':.01}
        if research:
            from components.nonlinear_time_history.research_building_materials import (
                brace_steel_parameters, validate_material_overrides,
            )
            material_overrides=validate_material_overrides(
                json.loads(os.environ.get('OPENSEES_RESEARCH_MATERIAL_OVERRIDES','{}')))
            brace_parameters=brace_steel_parameters(material_overrides)
        if research_profile=='LITERATURE_BUILDING_NL_V161':
            from components.nonlinear_time_history.research_building_materials import define_building_materials
            research_wall=define_building_materials(
                ops,data,folder,material_overrides=material_overrides,
                boundary_plan=boundary_plan,
                device_catalog=device_catalog)
        else:
            define_all_fiber_sections(ops,unit_system='kN-m')
        if research and research_profile!='LITERATURE_BUILDING_NL_V161':
            from Define_Section_V109 import define_wall_reference_materials
            research_wall=define_wall_reference_materials(ops,unit_system='kN-m')
        elif not research:
            material_file=Path(cfg['nonlinear_materials_file'])
            if not material_file.is_absolute(): material_file=folder/material_file
            result=runpy.run_path(str(material_file)); result['define_materials'](ops)
    designed = None
    if mode=='nonlinear' and research_profile=='LITERATURE_BUILDING_NL_V161':
        # [REF NBC105-2025 Annex A] steel of the calculated design, when a run selects one
        from components.nonlinear_time_history.designed_reinforcement import install as install_design
        from components.shared.file_hashing import sha256_file
        from components.model.wall_effective_stiffness import torsion_trial
        # [REF NBC105-2025 §3.4, printed p. 19] cracked torsion of the beams that the elastic design also reduced
        designed = install_design(ops, data, folder, sha256_file(folder/'OpenSees_Complete_Model_Data_V118.json'),
                                  torsion=torsion_trial(cfg, data) if 'compatibility_candidates' in (cfg.get('core_trial') or {}) else None)
    # [REF components/model/section_tags.py; OpenSees section tag namespace]
    # Tags come from components/sections/definitions.py SECTION_TAGS (the module
    # that creates the fibre sections), optionally extended by
    # cfg['nonlinear_section_tags'] on the reviewed route. With no override this
    # equals the former literal {SHS 701, beam 611, col1100 621, col1250 631}.
    from components.model.section_tags import (
        resolve_nonlinear_section_tags, validate_frame_mapping)
    section_tags=resolve_nonlinear_section_tags(cfg,research=research)
    if mode=='nonlinear':
        # [REF NBC105-2025 §9.3.1, printed pp. 45–46] fail before element creation and list every
        # ETABS frame section lacking a mapped nonlinear section.
        validate_frame_mapping(data,cfg,section_tags,overrides=overrides,research=research,designed=designed['frames'] if designed else ())
    # [REF components/model/linear_shell_stiffness.py]
    # Explicit engineering opt-in: this approximates ETABS Shell-Thin for
    # uniformly scaled membrane/bending terms. The OpenSees section couples
    # transverse shear to plate modulus, so v13=v23=1 with m=0.1 is NOT exact.
    linear_shell_policy=cfg.get("linear_shell_stiffness_policy","LEGACY_GROSS_SHELL")
    from components.model.wall_effective_stiffness import wall_stiffness_factor as _wall_factor
    wall_stiffness_basis=cfg.get("wall_flexural_stiffness_basis","GROSS")
    wall_stiffness_factor=_wall_factor(wall_stiffness_basis,limit_state)
    print('[WALL FLEXURAL STIFFNESS BASIS]',limit_state,wall_stiffness_basis,wall_stiffness_factor,flush=True)
    if linear_shell_policy not in ("LEGACY_GROSS_SHELL","TABULATED_REVIEWED_THIN_SHELL"):
        raise ValueError("Unknown linear_shell_stiffness_policy: "+str(linear_shell_policy))
    if linear_shell_policy=="TABULATED_REVIEWED_THIN_SHELL":
        if mode!="elastic":
            raise ValueError("Tabulated ULS elastic shell stiffness is for elastic gravity, modal, ESM and MRSM only; nonlinear wall materials are separate")
        if limit_state!="ULS":
            raise ValueError("ULS tabulated property modifiers cannot be silently applied to the SLS model. Supply a separately reviewed SLS property mapping.")
    shell_audit={}
    tag=100000; used_sections={}; element_map={}; element_labels={}
    from components.model import beam_axial_release
    beam_axial=beam_axial_release.axial_ratio()
    j_factors = {}
    if "compatibility_candidates" in (cfg.get("core_trial") or {}):
        if comparison is not None or (mode != "elastic" and not designed):
            raise ValueError("The compatibility torsion factor needs the NBC elastic model or the designed nonlinear sections.")
        if mode == "elastic":
            from components.model.wall_effective_stiffness import torsion_trial
            j_factors = torsion_trial(cfg, data)
            print("[BEAM J TRIAL]", limit_state, len(j_factors), next(iter(j_factors.values())), flush=True)
    from components.nonlinear_time_history import wall_steel_plates

    elastic_wall_sections = {}
    chs_basis = (cfg.get("core_trial") or {}).get("chs_basis")
    for index,e in enumerate(data['frames']):
        tag+=1; p=e['properties']
        if "chs_basis" in p or (chs_basis and p.get("round_m")):
            from components.nbc105.reinforcement_design import chs_resistance
            if chs_basis != p.get("chs_basis") or comparison is not None:
                raise ValueError("CHS design basis differs from the assembled model or uses independent ETABS overrides.")
            if mode == "nonlinear" and before_preload is None:
                raise ValueError("Pinned CHS histories require buckling-brace installation before gravity.")
            controls = brace_parameters if mode == "nonlinear" else {}
            stiffness = controls.get("E_mpa")
            chs_resistance(e, data["nodes"], fy_kPa=controls.get("fy_kN_m2"),
                           e_kPa=None if stiffness is None else stiffness * 1000.)
        if str(e['object']) in omitted_hosts: continue
        element_labels[tag] = dict(
            source_object=str(e['object']), category=e['category'],
            nodes=e['nodes'], property=p.get('section'))
        selection=overrides.get('SOLVER:'+str(tag),overrides.get('FRAME:'+str(e['object']),{}))
        if mode=='nonlinear' and selection.get('target') in ('FVD_MAXWELL','BRB_STEEL02'):
            add_device(ops,tag,e,selection);element_map.setdefault('FRAME:'+e['object'],[]).append(tag);continue
        override=comparison['frame_segments'][index] if comparison is not None else None
        joint_offsets=override['joint_offsets_m'] if override else ()
        transform_args=('-jntOffset',*joint_offsets) if any(joint_offsets) else ()
        ops.geomTransf('Linear' if first_order else 'PDelta',tag,*e['basis'][2],*transform_args)
        if mode=='elastic':
            factor=1. if p['E']>1e8 else (.9 if limit_state=='SLS' else .7) if e['category']=='COLUMN' else (.7 if limit_state=='SLS' else .35)
            # OpenSees release codes: 1=i, 2=j, 3=both. Condensed beam
            # retains transverse-load response; torsion released at either end
            # means no torsion transfer through the member.
            # https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/elasticBeamColumn.html
            rel=int(e.get('release_i',False))+2*int(e.get('release_j',False))
            if override and override['shear_flexible']:
                q=override['properties']
                if override.get('frame_formulation')=='ELASTIC_FORCE_BASED_RIGID_ZONE_CANDIDATE':
                    from components.model.elastic_conversion_settings import elastic_offset_force_beam
                    elastic_offset_force_beam(ops,tag,e['nodes'],p['E'],p['G'],q,tag)
                else:
                    geometric_options=() if first_order else ('-geomNonlinear',)
                    ops.element('ElasticTimoshenkoBeam',tag,*e['nodes'],p['E'],p['G'],
                                q['A'],q['J'],q['Iy'],q['Iz'],q['As2'],q['As3'],tag,*geometric_options)
            else:
                q=override['properties'] if override else {**p,'Iy':p['Iy']*factor,'Iz':p['Iz']*factor}
                torsion = 0. if e.get('hinged_brace') else q['J']
                if j_factors and e['category'] == 'BEAM':
                    torsion *= j_factors.get(str(e['object']), 1.)
                ops.element('elasticBeamColumn',tag,*e['nodes'],q['A'],p['E'],p['G'],
                            torsion,q['Iy'],q['Iz'],tag,
                            '-releasey',rel,'-releasez',rel)
        else:
            if e.get('hinged_brace') and research:
                # Explicit idealized axial brace; no buckling/fracture capability claimed.
                elastic_modulus=brace_parameters['E_mpa']*1000. if brace_parameters['E_mpa'] is not None else p['E']
                mat=800000+tag;ops.uniaxialMaterial('Steel01',mat,brace_parameters['fy_kN_m2'],elastic_modulus,brace_parameters['hardening_ratio'])
                ops.element('corotTruss',tag,*e['nodes'],p['A'],mat)
                element_map.setdefault('FRAME:'+e['object'],[]).append(tag);continue
            if e.get('hinged_brace'): raise ValueError(f"ETABS frame {e['object']} | OpenSees solver tag {tag}: nonlinear end-release formulation is not implemented")
            target=selection.get('target') or cfg['frame_section_mapping'].get(p['section']); sec=section_tags.get(target)
            if designed: sec = designed['frames'].get(index, sec)
            if sec is None: raise ValueError(f"No nonlinear section mapping for {p['section']}")
            beam_axial_release.integrate(ops,tag,sec,beam_axial if e['category']=='BEAM' else beam_axial_release.HELD,
                                         modulus=p['E'],area=p['A'])
            ops.element('forceBeamColumn',tag,*e['nodes'],tag,tag,'-iter',30,1e-10)
        element_map.setdefault('FRAME:'+e['object'],[]).append(tag)
    lintel_factors=lintel_elastic_candidate_factors() if mode=='nonlinear' else {}
    if mode=='nonlinear':
        # Per-set elastic wall piers / spandrels chosen in the Studio dialog (see components/model/wall_sets.py).
        from components.model.wall_sets import load_factors
        set_factors=load_factors(folder,data)
        if set_factors and lintel_factors: raise ValueError('Use either OPENSEES_LINTEL_ELASTIC_FACTOR or the saved wall-set modes, not both')
        if set_factors: print('[WALL_SET_ELASTIC]',json.dumps(dict(objects=len(set_factors),factors=sorted(set(set_factors.values())),status='MODEL_HYPOTHESIS_NOT_ACCEPTANCE')),flush=True)
        lintel_factors=lintel_factors or set_factors
    if lintel_factors: print('[LINTEL_ELASTIC_CANDIDATE]',json.dumps(dict(objects=len(lintel_factors),factor=next(iter(lintel_factors.values())),status='ELASTIC_LINTEL_CANDIDATE_NOT_FINAL_NOT_ACCEPTANCE')),flush=True)
    from components.model.lintel_beam_hinge import (coupling_beam_basis, lintel_beam_hinge_plan,
                                                    build_lintel_beam_hinges, plan_lintel_top_edges)
    beam_hinge_basis=coupling_beam_basis(cfg, mode, data)
    if beam_hinge_basis and mode == 'elastic' and (comparison is not None or linear_shell_policy == 'TABULATED_REVIEWED_THIN_SHELL' or research_elastic_walls):
        raise ValueError("Do not combine coupling beam elements with other wall overrides.")
    if mode == 'elastic' and not beam_hinge_basis and 'beam_shell_objects' in (cfg.get('core_trial') or {}):
        from components.model.wall_effective_stiffness import header_trial
        if comparison is not None or linear_shell_policy == 'TABULATED_REVIEWED_THIN_SHELL' or research_elastic_walls:
            raise ValueError("Do not combine the opening shell sensitivity with other wall overrides.")
        lintel_factors=header_trial(cfg,data,limit_state,_file_sha256(folder/'OpenSees_Complete_Model_Data_V118.json'))
        print('[HEADER SHELL E TRIAL]', limit_state, len(lintel_factors), next(iter(lintel_factors.values())), flush=True)
    if lintel_top_edge_fractions is not None and not beam_hinge_basis:
        raise ValueError('Distributed lintel top-edge transfer requires an explicit coupling-beam model')
    # [REF L189 Lee (2022) §2.6, Fig. 2-19 and Tables 2-17 / 2-19]
    # One bay only. Retain the original nodal load and mass vectors for this comparison.
    w42_labels = {}
    if diagnostic_w42:
        if (diagnostic_w42 is not True or mode != 'nonlinear' or research_profile != 'LITERATURE_BUILDING_NL_V161'
                or beam_hinge_basis or lintel_factors or boundary_plan):
            raise ValueError('W42 requires the unmodified nonlinear research wall profile')
        from components.nonlinear_time_history.coupling_beam_probe import _building_w42
        w42_labels = _building_w42(ops, data)
        element_map['AREA:831'] = list(w42_labels)
        element_labels.update(w42_labels)
    beam_hinge_plan={}
    if beam_hinge_basis:
        if lintel_factors: raise ValueError('OPENSEES_LINTEL_BEAM_HINGE and OPENSEES_LINTEL_ELASTIC_FACTOR are mutually exclusive')
        # nonlinear stage: Hysteretic shear hinge sized from Vu; elastic stages: same topology, effective-stiffness beam, rigid mid-span spring (no Vu needed)
        beam_hinge_plan=lintel_beam_hinge_plan(data,beam_hinge_basis,with_demand=(mode=='nonlinear'),
                                               model_dir=folder, limit_state=limit_state, support_case=requested_strategy,
                                               demand_path=os.environ.get("OPENSEES_LINTEL_DEMAND_JSON") if mode=="nonlinear" else None)
        if mode == 'elastic':
            from components.model.wall_effective_stiffness import replaced_openings
            replaced_openings(cfg, beam_hinge_plan)
        if lintel_top_edge_fractions is not None:
            plan_lintel_top_edges(data, beam_hinge_plan, lintel_top_edge_fractions)
        print('[LINTEL_BEAM_HINGE_CANDIDATE]',json.dumps(dict(objects=len(beam_hinge_plan),basis=beam_hinge_basis,stage=mode,fy_mpa=next(iter(beam_hinge_plan.values()))['fy_mpa'],status=next(iter(beam_hinge_plan.values()))['status'],demand_source=next(iter(beam_hinge_plan.values()))['demand_source'],spandrel_bay_map=next(iter(beam_hinge_plan.values()))['spandrel_bay_map'])),flush=True)
    wall_edges={}
    for shell_index,e in enumerate(data['shells']):
        if str(e['object']) in beam_hinge_plan and e['category']=='SHEAR WALL':
            # The wall-edge plan names shells by tag, so a replaced spandrel keeps its number unused.
            tag += elastic_edge_plan is not None
            continue
        tag+=1; p=e['properties']; key=p['property']
        # Preserve all other panel tags for comparisons and recorder selection.
        if diagnostic_w42 and e['object']=='831' and e['category']=='SHEAR WALL':
            continue
        element_labels[tag] = dict(
            source_object=str(e['object']), category=e['category'],
            nodes=e['nodes'], property=key)
        lintel_factor=lintel_factors.get(str(e['object'])) if e['category']=='SHEAR WALL' else None
        if mode=='nonlinear' and e['category']=='SHEAR WALL' and not research_elastic_walls and lintel_factor is None:
            fsam=int(research_wall['property_tags'][key] if research_profile=='LITERATURE_BUILDING_NL_V161' else research_wall['tags']['fsam_web'] if research else cfg['nonlinear_wall_fsam_tags'][key]); width=math.dist(data['nodes'][str(e['nodes'][0])],data['nodes'][str(e['nodes'][1])])
            fibers=int(cfg.get('wall_macro_fibers',5))
            if fibers<2:raise ValueError('E_SFI wall needs separated axial macro-fibers; a single centered fiber does not supply in-plane flexural stiffness')
            end_zone=research_wall['boundary_tag'] if research else None
            if designed: fsam,end_zone=designed['walls'].get(shell_index,(fsam,end_zone))
            thick,options=wall_steel_plates.nonlinear_concrete(p['thickness'],designed.get('plates',{}).get(shell_index,0.) if designed else 0.)
            mapped=boundary_plan['mapped_panels'].get(shell_index) if boundary_plan else None
            if mapped:
                widths=mapped['widths_m']
                mats=[end_zone if region=='BOUNDARY' else fsam for region in mapped['regions']]
                element_labels[tag]['wall_macro_fiber_regions']=mapped['regions']
                element_labels[tag]['wall_macro_fiber_widths_m']=widths
                element_labels[tag]['wall_macro_fiber_fsam_tags']=mats
                wall_edges[shell_index]=[mats[0],mats[-1]]
                ops.element('E_SFI_MVLEM_3D',tag,*e['nodes'],len(widths),'-thick',*[thick]*len(widths),'-width',*widths,'-mat',*mats,'-Density',0.,*options)
            else:
                wall_edges[shell_index]=[fsam,fsam]
                ops.element('E_SFI_MVLEM_3D',tag,*e['nodes'],fibers,'-thick',*[thick]*fibers,'-width',*[width/fibers]*fibers,'-mat',*[fsam]*fibers,'-Density',0.,*options)
        elif floor_trial is not None and e['category'] == 'FLOOR':
            _add_thin_floor_panel(ops, tag, e, used_sections, floor_trial)
            element_labels[tag]['formulation'] = floor_trial['element']
        else:
            shell_override=comparison['shell_objects'].get(str(e['object'])) if comparison is not None else None
            section_key=(key,str(e['object'])) if shell_override else key
            plate=p.get(wall_steel_plates.PROPERTY,0.) if e['category']=='SHEAR WALL' else 0.
            wall_E,wall_thickness=wall_steel_plates.net_concrete(p['E'],p['thickness'],plate)
            if plate: section_key=(section_key,'CONCRETE_BESIDE_PLATE',plate)
            if lintel_factor is not None: section_key=(key,'LINTEL_ELASTIC',lintel_factor); element_labels[tag]['lintel_elastic_candidate_factor']=lintel_factor
            if section_key not in used_sections:
                sec=500000+len(used_sections); used_sections[section_key]=sec
                if lintel_factor is not None:
                    ops.section('ElasticMembranePlateSection',sec,p['E']*lintel_factor,p['nu'],p['thickness'],0.)
                elif shell_override:
                    from components.model.linear_shell_stiffness import (
                        section_command, layered_elastic_candidate_command)
                    if shell_override.get('status')=='ELASTIC_COMPONENT_CANDIDATE_NOT_ETABS_EQUIVALENCE':
                        # Elastic domain is freshly wiped; no nonlinear nD materials
                        # exist. Reserve six tags per uniquely registered section.
                        first_material=1000000+6*(sec-500000)
                        layered_elastic_candidate_command(
                            ops,sec,range(first_material,first_material+6),shell_override)
                        print('[ELASTIC_LAYERED_SHELL_CANDIDATE]',json.dumps(shell_override),flush=True)
                    else:
                        section_command(ops,sec,shell_override)
                elif linear_shell_policy=="TABULATED_REVIEWED_THIN_SHELL":
                    from components.model.linear_shell_stiffness import (
                        shell_section_parameters,section_command)
                    by_prop=cfg.get("linear_shell_modifiers_by_property",{})
                    if key not in by_prop:
                        raise ValueError("Missing reviewed ETABS shell modifier vector for "+
                                         str(key)+" | "+str(e["category"])+
                                         ". Do not replace source factors with generic NBC defaults.")
                    result=shell_section_parameters(
                        p["E"],p["nu"],p["thickness"],by_prop[key],
                        property_name=key,
                        source_kind="MANUAL_ETABS_PROPERTY_SCREENSHOT_NOT_OBJECT_LEVEL",
                        transverse_shear_policy=cfg.get(
                            "linear_shell_transverse_shear_policy","REJECT_DIFFERENCE"),
                        density=0.)
                    shell_audit[key]=result
                    section_command(ops,sec,result)
                    print("[LINEAR_SHELL_STIFFNESS]",json.dumps(result),flush=True)
                elif mode=='elastic' and e['category']=='SHEAR WALL' and not research_elastic_walls and wall_stiffness_factor!=1.:
                    # NBC 105:2025 §3.4 Table 3-1 wall EI: E scaled, so in-plane (membrane)
                    # and out-of-plane stiffness both take the factor; thickness and mass unchanged.
                    ops.section('ElasticMembranePlateSection',sec,wall_E*wall_stiffness_factor,p['nu'],wall_thickness,0.)
                else:
                    factor=float(cfg.get('slab_bending_factor_sls',.35) if limit_state=='SLS' else cfg['slab_bending_factor']) if e['category']=='FLOOR' else (.7 if limit_state=='SLS' else .5) if research_elastic_walls and e['category']=='SHEAR WALL' else 1.
                    root=math.sqrt(_positive(factor,'slab bending factor'))
                    ops.section('ElasticMembranePlateSection',sec,wall_E/root,p['nu'],wall_thickness*root,0.)
            shell_type = FLOOR_SHELL if e['category'] == 'FLOOR' else 'ShellMITC4'
            ops.element(shell_type,tag,*e['nodes'],used_sections[section_key])
            if elastic_edge_plan is not None and e["category"] == "SHEAR WALL":
                elastic_wall_sections[tag] = used_sections[section_key]
        element_map.setdefault('AREA:'+e['object'],[]).append(tag)
    if designed:
        designed['save_edges'](wall_edges)
        plates={k:v for k,v in designed.get('plates',{}).items() if k in wall_edges}
        saved={k:v for k in wall_edges if (v:=data['shells'][k]['properties'].get(wall_steel_plates.PROPERTY))}
        if saved and (saved.keys()!=plates.keys() or any(abs(plates[k]-v)>1e-9 for k,v in saved.items())):
            raise ValueError('The wall plates of the design differ from the plates of the exported model. Make the design again.')
        for shell_index,plate_tag in wall_steel_plates.place(ops,{k:data['shells'][k]['nodes'] for k in plates},plates).items():
            element_labels[plate_tag]=dict(source_object=str(data['shells'][shell_index]['object']),category='WALL_STEEL_PLATE',
                nodes=data['shells'][shell_index]['nodes'],thickness_m=plates[shell_index])
    hinge_labels={}
    if beam_hinge_plan:
        overlap = sorted(oid for oid in beam_hinge_plan if element_map.get('AREA:'+oid))
        if overlap:
            raise ValueError(f'Coupling-beam replacement would overlap assembled spandrel shells: {overlap}')
        hinge_map,hinge_labels=build_lintel_beam_hinges(ops,data,beam_hinge_plan,
            reserved_nodes=(elastic_edge_plan or {}).get('new_nodes',()))
        for oid,tags in hinge_map.items(): element_map['AREA:'+oid]=tags
        element_labels.update(hinge_labels)
    corner_transfer = None
    if wall_corner_transfer is not None:
        from components.nonlinear_time_history.wall_boundary_mapping import build_native_corner_transfer
        from components.shared.file_hashing import sha256_file

        corner_transfer = build_native_corner_transfer(
            ops, data, sha256_file(folder/'OpenSees_Complete_Model_Data_V118.json'),
            element_labels, wall_corner_transfer)
        element_labels.update(corner_transfer['elements'])
    elastic_wall_edges = None
    if elastic_edge_plan is not None:
        if native_edge_gravity or requested_strategy != "PHYSICAL_32":
            raise ValueError("The elastic wall-edge plan requires the 32-support elastic assembly.")
        from components.model.elastic_wall_edges import apply_elastic_wall_edges, plan_for_model
        elastic_wall_edges = apply_elastic_wall_edges(
            ops, data, plan_for_model(elastic_edge_plan, dict(data, supports=source_supports_for_mass),
                                      cfg.get("outrigger_layout")), elastic_wall_sections, element_map)
        print("[ELASTIC WALL EDGE PLAN]", json.dumps(elastic_wall_edges, sort_keys=True), flush=True)
    if mode == "elastic":
        shells = data["shells"]
        if any(s["properties"].get(wall_steel_plates.PROPERTY) for s in shells):
            from components.nbc105.wall_section_actions import wall_elements
            for index, tags in wall_steel_plates.place_elastic(ops, shells, wall_elements(ops, data, element_map, lines={})).items():
                element_labels.update({tag: dict(source_object=str(shells[index]["object"]), category="WALL_STEEL_PLATE",
                                                 nodes=[int(n) for n in ops.eleNodes(tag)],
                                                 thickness_m=shells[index]["properties"][wall_steel_plates.PROPERTY]) for tag in tags})
    if linear_shell_policy=="TABULATED_REVIEWED_THIN_SHELL":
        # Report is bound to the model's original config hash; the shell model
        # has not been silently "accepted" as ETABS equivalent.
        shell_audit_file=folder/"Linear_Shell_Stiffness_Audit.json"
        _write(shell_audit_file,{
            "model_config_sha256":data.get("config_sha256"),
            "linear_shell_stiffness_policy":linear_shell_policy,
            "linear_shell_property_count":len(shell_audit),
            "properties":shell_audit,
            "etabs_object_overrides_verified":False,
            "full_etabs_equivalence":"NOT_VALIDATED",
            "require_patch_and_modal_comparison":True,
            "scope":"Elastic ULS ETABS-model comparison only; no nonlinear constitutive application",
        })
        print("[LINEAR_SHELL_STIFFNESS_AUDIT]",str(shell_audit_file),flush=True)
    # The §5.2 storey-weight CSV is not by itself the OpenSees mass operator.
    # Explicitly record actual distributed vs condensed solver mass basis.
    from components.model.story_mass_operator import story_lumped_mass_plan
    mass_policy=os.environ.get('OPENSEES_SEISMIC_MASS_POLICY','SOURCE_DISTRIBUTED').strip().upper()
    if mass_policy not in ('SOURCE_DISTRIBUTED','STORY_LUMPED_NBC'):
        raise ValueError('Unknown OpenSees seismic mass operator policy: '+mass_policy)
    source_mass_model=dict(data)
    source_mass_model['supports']=source_supports_for_mass
    if mass_policy=='STORY_LUMPED_NBC':
        floor_mass_plan=story_lumped_mass_plan(source_mass_model)
    else:
        # Historical and standalone mesh/unit models can have no diaphragms
        # or intentionally nonuniform master centroids. Never block their
        # original distributed mass operator for a *diagnostic* only.
        try:
            floor_mass_plan=story_lumped_mass_plan(source_mass_model)
        except (KeyError,TypeError,ValueError) as mass_issue:
            floor_mass_plan=dict(
                plan_status='DISTRIBUTED_MASS_UNCHANGED_STORY_AUDIT_UNAVAILABLE',
                horizontal_mass_by_master={},
                active_source_horizontal_mass=None,
                intermediate_mass=None,
                native_etabs_dynamic_mass_equivalence='NOT_VERIFIED',
                diagnostic=str(mass_issue))
    # Reconcile floor Wi against the source ledger, never against a stale,
    # manually selected old workbook. A mismatch blocks condensed mode.
    if mass_policy=='STORY_LUMPED_NBC':
        import csv
        ledger=folder/'NBC105_ESM_Story_Weights_Assembled_V118.csv'
        if not ledger.is_file():
            raise ValueError('Source-matched assembled seismic story-weight CSV required for story-lumped mass')
        with ledger.open(encoding='utf-8-sig',newline='') as stream:
            mass_rows=list(csv.DictReader(stream))
        by_story={int(row['story_number']):row for row in mass_rows}
        records=floor_mass_plan['horizontal_mass_by_master']
        if len(by_story)!=len(records):
            raise ValueError('NBC §5.2 source floor-mass row count differs from assembled model')
        for master,record in records.items():
            source_row=by_story.get(record['storey_number'])
            if source_row is None or int(source_row['master_node_tag'])!=master:
                raise ValueError('NBC §5.2 source floor-mass master identity differs')
            group_xyz=next(g['master_xyz'] for g in data['diaphragms']
                           if int(g['master_tag'])==master)
            source_height=float(source_row['height_m'])
            expected_height=float(group_xyz[2])-float(data['base_z_m'])
            if not math.isfinite(source_height) or not math.isclose(
                    source_height,expected_height,rel_tol=0,abs_tol=1e-6):
                raise ValueError('NBC §5.2 source floor-mass elevation differs from assembled diaphragm')
            seismic_weight=(float(source_row['dead_load_kN'])+
                            _T5_1["storage_live"]*float(source_row['storage_live_load_kN'])+
                            _T5_1["other_live"]*float(source_row['other_live_load_kN']))
            if not math.isclose(seismic_weight,record['mass']*GRAVITY_M_S2,
                                rel_tol=0,abs_tol=.01):
                raise ValueError('NBC §5.2 story Wi != actual selected model mass; regenerate source ledger')
    for n,m in data['nodal_mass'].items():
        # Source 44 originally restrained wall-mesh nodes do not acquire
        # artificial horizontal mass when released by the intended 32 profile.
        orig_flags=source_supports_for_mass.get(str(n),[0]*6)
        source_xy_fixed=bool(orig_flags[0]) and bool(orig_flags[1])
        horizontal=0. if source_xy_fixed or mass_policy=='STORY_LUMPED_NBC' else m
        ops.mass(int(n),horizontal,horizontal,m,0.,0.,0.)
    if mass_policy=='STORY_LUMPED_NBC':
        for master,record in floor_mass_plan['horizontal_mass_by_master'].items():
            ops.mass(int(master),record['mass'],record['mass'],0.,0.,0.,record['Jz'])
    print('[SEISMIC MASS OPERATOR]',json.dumps({
        'policy':mass_policy,
        'source_active_horizontal_mass':floor_mass_plan['active_source_horizontal_mass'],
        'floor_count':len(floor_mass_plan['horizontal_mass_by_master']),
        'intermediate_mass_before_optional_lumping':floor_mass_plan['intermediate_mass'],
        'native_etabs_equivalence':'NOT_VERIFIED'
    },sort_keys=True),flush=True)

    for i,(pattern,values) in enumerate(data['gravity'].items(),700001):
        ops.timeSeries('Linear',i); ops.pattern('Plain',i,i)
        for n,vector in values.items(): ops.load(int(n),*vector)
    if before_preload is not None:
        # Supplemental devices must exist before gravity, or a link would start from a deformation jump.
        before_preload(ops, data)
    if preload:
        from OpenSees_Analysis_Stack_V110 import ELASTIC_SOLVER, ELASTIC_STEPS, run_gravity_stage
        from components.inputs.project_workbooks import analysis_output_folder
        if mode == 'elastic' and research_profile is None:
            gravity_solver = dict(ELASTIC_SOLVER, nsteps=ELASTIC_STEPS)
        else:
            gravity_solver = dict(system=gravity_system, nsteps=20,
                                  system_options=('-piv',) if gravity_system == 'SparseGeneral' else ())
        diagnostic_path = folder / ('Gravity_Failure_Diagnostics_' + limit_state + '.json')
        print('[GRAVITY SOLVER]', json.dumps(gravity_solver),
              '| adaptive=' + str(research_profile == 'LITERATURE_BUILDING_NL_V161'),
              flush=True)
        gravity_report=run_gravity_stage(
            ops, [int(n) for n,v in data['supports'].items() if v[2]],
            data['total_downward_load_kN'], model_nodes=list(map(int,data['nodes'])),
            **gravity_solver,
            diagnostic_path=diagnostic_path,
            element_labels=element_labels,
            adaptive=research_profile=='LITERATURE_BUILDING_NL_V161',
            response_output_dir=analysis_output_folder(folder,limit_state)/(
                'Gravity_Response_'+limit_state+'_'+mode+'_'+
                str(research_profile or 'STANDARD')),
            story_masters=[
                dict(story_name='Storey_'+str(g['storey_number']),
                     node=int(g['master_tag']))
                for g in sorted(data['diaphragms'],
                                key=lambda item:item['master_xyz'][2])
            ])
        from OpenSees_Model_Audit_V130 import check_kinematics
        gravity_report['diaphragm_kinematics']=check_kinematics(ops,data)
        gravity_report['gravity_context']=gravity_context
        gravity_report['limit_state']=limit_state
        _write(folder/('Gravity_Profile_'+limit_state+'_'+profile+'_V142.json'),gravity_report)
        _write(folder/'OpenSees_Complete_Gravity_Check_V118.json',gravity_report)
        export_gravity_beam_actions(ops,data,folder,limit_state,mode)
    _write_element_map(Path(element_map_output or folder/'OpenSees_Complete_Element_Map_V118.json'),element_map)
    wall_review = None
    if mode == 'nonlinear':
        from components.nonlinear_time_history.wall_boundary_mapping import (
            attach_native_corner_evidence, review_nbc_wall_model,
        )
        from components.shared.file_hashing import sha256_file
        wall_review = review_nbc_wall_model(data, sha256_file(folder/'OpenSees_Complete_Model_Data_V118.json'),
            boundary_plan=boundary_plan,
            material_basis=os.environ.get('OPENSEES_RESEARCH_MATERIAL_BASIS','PUBLISHED_REFERENCE') if research_profile=='LITERATURE_BUILDING_NL_V161' else None,
            material_overrides=material_overrides if research else {})
        attach_native_corner_evidence(ops, wall_review, element_labels)
    return dict(mode=mode,input_identity=identity,preload_completed=preload,nodes=len(ops.getNodeTags()),
                **({"thin_floor_trial": floor_trial} if floor_trial is not None else {}),
                geometric_transformation='Linear' if first_order else 'PDelta',
                damper_hosts=damper_host_plan,
                nbc_wall_review=wall_review,
                wall_corner_transfer=corner_transfer, elastic_wall_edges=elastic_wall_edges,
                lintel_nbc105_5_5={oid:r.get('nbc105_5_5') for oid,r in beam_hinge_plan.items()},
                fvd_parameters={str(d['tag']):{k:d['parameters'][k] for k in ('K','Cd','alpha')}
                                for d in device_catalog if d['kind']=='FVD'},
                diagnostic_w42_elements=w42_labels,
                elements=len(ops.getEleTags()),analysis_ready=False,
                applied_vertical_load_kN=data['total_downward_load_kN'],
                gravity_base_support_tags=[int(n) for n,flags in data['supports'].items() if flags[2]],
                gravity_support_strategy=requested_strategy,
                support_case_evidence=({k:v for k,v in (support_case_evidence or {}).items() if k!='supports'}),
                gravity_added_support_nodes=added_gravity_supports,
                stiffness_basis=stiffness_basis,
                wall_flexural_stiffness_basis=wall_stiffness_basis,wall_stiffness_factor=wall_stiffness_factor,
                seismic_mass_policy=mass_policy,
                load_case_purpose_audit=purpose_audit,
                seismic_mass_plan_evidence={k:v for k,v in floor_mass_plan.items() if k!='horizontal_mass_by_master'},
                lintel_hinge_tags={v["source_object"]: t for t,v in hinge_labels.items()
                                   if v["category"]=="LINTEL_SHEAR_HINGE"},
                lintel_top_edge_tags={t: v for t, v in hinge_labels.items()
                                      if v['category']=='LINTEL_TOP_EDGE_TRANSFER'},
                lintel_basis=beam_hinge_basis,
                model_config_sha256=data.get('config_sha256'),
                research_profile=research_profile,
                scope='EXPLORATORY_ASSUMED_MATERIALS_NOT_DESIGN_ACCEPTANCE'
                if research else 'REVIEWED_MODEL_INPUT_GATE')


def autoselect_inputs(gui, export_dir, role):
    """Populate only files named by the current export manifest. [REF docs/source/components/model/assembly.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    folder=Path(export_dir).expanduser().resolve(); path=folder/MANIFEST
    if not path.is_file(): return False
    if path.is_symlink():
        raise ValueError('Export manifest must not be a linked file: '+str(path))
    manifest=_read(path)
    if not isinstance(manifest,dict):
        raise ValueError('Export manifest must be a JSON object')

    def local_file(name, *, suffix):
        # Generated manifest entries are local, relative file paths.
        if name in (None,''):
            return None
        if not isinstance(name,str):
            raise ValueError('Invalid manifest file reference: '+repr(name))
        from pathlib import PureWindowsPath
        relative=Path(name)
        windows=PureWindowsPath(name)
        if relative.is_absolute() or windows.drive or windows.root or '..' in relative.parts or '..' in windows.parts:
            raise ValueError('Manifest file reference escapes selected export: '+name)
        target=(folder/relative).resolve()
        if folder not in target.parents or target.suffix.lower()!=suffix:
            raise ValueError('Invalid manifest file reference for selected export: '+name)
        return target if target.is_file() else None

    # Validate all manifest-controlled paths before mutating GUI fields.
    model=local_file(manifest.get(role),suffix='.py')
    if model is None: return False
    story_target=local_file(manifest.get('story_master_csv'),suffix='.csv')
    story_weights=local_file(manifest.get('esm_story_weight_csv'),suffix='.csv')
    readiness_target=local_file(manifest.get('readiness_manifest'),suffix='.json')
    variable=getattr(gui,'model_var',None) or getattr(gui,'model',None) or getattr(gui,'model_script',None)
    if getattr(variable,'get',lambda:None)()!=str(model):variable.set(str(model))
    state='ULS'
    for attr in ('ls','limit_state','state'):
        variable=getattr(gui,attr,None)
        if variable is not None:
            value=str(variable.get()).strip().upper()
            state='ULS' if value=='BOTH' else value
            break
    if role == 'gravity_model_script' and hasattr(gui, '_update_auto_gravity_output'):
        gui._update_auto_gravity_output()
    else:
        from components.inputs.project_workbooks import analysis_output_folder
        output_folder=analysis_output_folder(folder,state)
        for attr in ('output_var','output','outdir'):
            var=getattr(gui,attr,None)
            if var is not None: var.set(str(output_folder))
    for attr,key in (('stories','story_master_csv'),('readiness','readiness_manifest')):
        var=getattr(gui,attr,None)
        if var is None:
            continue
        if attr=='readiness':
            # An unbound V116 TEMPLATE must never shadow the model-bound V134
            # draft. Also clear a previous model's readiness selection.
            from components.model.readiness import select_model_bound_readiness
            draft=folder/('OpenSees_Model_Readiness_Draft_'+model.stem+'_V134.json')
            candidate=select_model_bound_readiness(model,(
                draft,readiness_target,folder/'OpenSees_Model_Readiness_V116.json'))
            var.set(str(candidate) if candidate else '')
        else:
            var.set(str(story_target) if story_target else '')
    unit_var=getattr(gui,'model_length_unit',None)
    if unit_var is not None:unit_var.set('m')  # These manifest entries are generated in kN-m-s.
    path_var=getattr(gui,'path',None)
    if path_var is not None:
        path_var.set(str(story_weights) if story_weights else '')
        if story_weights and hasattr(gui,'_load_story_metadata'):
            gui._load_story_metadata(str(story_weights))
    if hasattr(gui,'_read_code_inputs'): gui._read_code_inputs(show_error=False)
    height=getattr(gui,'height',None)
    data_file=folder/'OpenSees_Complete_Model_Data_V118.json'
    if height is not None and data_file.is_file():
        data=_read(data_file); height.set(str(max(p[2] for p in data['nodes'].values())-data['base_z_m']))
    try:
        from OpenSees_Project_Inputs_V123 import populate
        if role=='modal_model_script' and hasattr(gui,'aw_x'):populate(gui,_runtime_repo_root(),folder)
        if role in ('linear_model_script','nonlinear_model_script') and hasattr(gui,'t1x'):
            from OpenSees_Linear_Autofill_V124 import populate_linear
            populate_linear(gui,folder)
    except Exception as exc:
        status=getattr(gui,'status',None)
        if status is not None:status.set('Project input import: '+str(exc))
    return True
