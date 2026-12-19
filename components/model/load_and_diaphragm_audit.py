"""Auditable shell loading, diaphragm membership and stiffness checks."""

__release__ = '134'
import json,math,collections
from pathlib import Path
from OpenSees_Timing_V130 import timed_outputs

def rigid_floor_check(data):
    """Validate the shared 3D floor constraint plan before constructing a domain.

    [REF docs/source/components/model/load_and_diaphragm_audit.py.md]
    Master tags belong to generated reference nodes, never physical joints.
    """
    groups = data.get('diaphragms', ())
    masters, members = set(), set()
    points = {int(n): xyz for n, xyz in data['nodes'].items()}
    supports = {int(n): flags for n, flags in data.get('supports', {}).items()}
    for group in groups:
        master = int(group['master_tag'])
        if master in masters or master in points or master in supports:
            raise ValueError(f'Invalid or repeated diaphragm master {master}')
        masters.add(master)
        if len(group['master_xyz']) != 3 or not all(math.isfinite(float(c)) for c in group['master_xyz']):
            raise ValueError(f'Invalid diaphragm master coordinates at {master}')
        z = float(group['master_xyz'][2])
        if not group['slave_node_tags']:
            raise ValueError(f'Empty diaphragm at master {master}')
        for raw in group['slave_node_tags']:
            node = int(raw)
            if node in members or node not in points:
                raise ValueError(f'Duplicate or missing diaphragm member {node} at master {master}')
            if (len(points[node]) != 3 or not all(math.isfinite(float(c)) for c in points[node])
                    or abs(float(points[node][2]) - z) > 1e-7):
                raise ValueError(f'Non-coplanar diaphragm member {node} at master {master}')
            if node in supports and len(supports[node]) != 6:
                raise ValueError(f'Expected six restraint flags at diaphragm node {node}')
            if node in supports and any(supports[node][i] for i in (0, 1, 5)):
                raise ValueError(f'In-plane restraint conflicts with diaphragm at node {node}')
            members.add(node)
    if groups and data.get('regular_grid_m'):
        floor = {int(n) for e in data.get('shells', ()) if e['category'] == 'FLOOR' for n in e['nodes']}
        if floor - members:
            raise ValueError(f'Regular slab node {min(floor - members)} has no diaphragm assignment')
    return dict(masters=len(masters), members=len(members), normal=3, handler='Transformation',
                constrained_dofs=[1,2,6], reference_fixities=[3,4,5],
                status='KINEMATICS_ONLY' if masters else 'NO_RIGID_DIAPHRAGMS')

@timed_outputs('Load path and diaphragm assembly audit','folder')
def audit(folder,data,topology,source_loads):
    """Audit shell-load resultants and diaphragm membership without editing the model.

    Args:
        folder: Export folder containing the selected model configuration.
        data: Assembled nodes, frames, shells and diaphragm definitions.
        topology: Retained compatibility argument.
        source_loads: Original area-load records.

    Returns:
        Audit ledger, also written as LOAD_PATH_AND_DIAPHRAGM_AUDIT_V130.json.

    Units:
        Coordinates in m, pressure in kN/m², forces in kN and moments in kN·m.

    References:
        [REF docs/source/components/model/load_and_diaphragm_audit.py.md]
        [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]

    Limitations:
        Equilibrium and connectivity are not native member-force equivalence.
    """
    folder=Path(folder);xyz={int(k):v for k,v in data['nodes'].items()};shells=data['shells'];frames=data['frames']
    frame_nodes={n for e in frames for n in e['nodes']};wall_nodes={n for e in shells if e['category']=='SHEAR WALL' for n in e['nodes']}
    # Reuse the invariant connection set without changing membership or load sums.
    connection_nodes = frame_nodes | wall_nodes
    groups=collections.defaultdict(list)
    for e in shells:groups[str(e['object'])].append(e)
    cfg=json.loads((folder/'OpenSees_Complete_Model_Config_V118.json').read_text(encoding='utf-8-sig'))
    records=[];pattern_totals=collections.defaultdict(float)
    # Cache geometry only within this audit; every load retains its own force checks.
    geometry = {}
    for load in source_loads.get('applied_area_loads',[]):
        obj=str(load['object']);cells=groups[obj];q=float(load['value'])*(1 if int(load['direction_code'])==6 else -1)
        cached = geometry.get(obj)
        area = cached[0] if cached is not None else sum(float(e['area']) for e in cells)
        fz=q*area;nodal=collections.defaultdict(float)
        for cell in cells:
            for n in cell['nodes']:nodal[n]+=q*cell['area']/4
        centroid = cached[1] if cached is not None else [
            sum(e['area']*sum(xyz[n][i] for n in e['nodes'])/4 for e in cells)/area
            for i in range(3)]
        actual=[sum(nodal.values()),sum(xyz[n][1]*f for n,f in nodal.items()),-sum(xyz[n][0]*f for n,f in nodal.items())]
        expected=[fz,fz*centroid[1],-fz*centroid[0]]
        error=max(abs(a-b) for a,b in zip(actual,expected));assert error<1e-7*max(1,abs(fz))
        if cached is None:
            connection_count = len({n for e in cells for n in e['nodes']}&connection_nodes)
            geometry[obj] = (area, centroid, connection_count)
        else:
            connection_count = cached[2]
        records.append(dict(object=obj,pattern=load['pattern'],area_m2=area,q_global_z_kN_m2=q,unfactored_vertical_force_kN=fz,resultant_and_moment_error=error,beam_wall_connection_nodes=connection_count,method='Consistent uniform-load nodal vector for supported parallelogram ShellMITC4 cells; one application only'))
        records[-1]['gravity_factor']=cfg['gravity_factors'][load['pattern']]
        records[-1]['seismic_mass_weight_factor']=cfg['mass_factors'][load['pattern']]
        pattern_totals[load['pattern']]+=fz
    membership={};diaphragms=[]
    for g in data['diaphragms']:
        master=g['master_tag'];z=g['master_xyz'][2];slaves=g['slave_node_tags']
        if master in xyz or master in slaves:raise ValueError('Diaphragm master/slave tag collision')
        for node in slaves:
            if node in membership:raise ValueError('Node belongs to multiple diaphragm constraints')
            if abs(xyz[node][2]-z)>1e-7:raise ValueError('Non-coplanar diaphragm slave')
            membership[node]=master
        diaphragms.append(dict(master=master,z_m=z,slaves=len(slaves),constrained_dofs=[1,2,6],unconstrained_slab_vertical_dof=3,kinematics='ux=Ux-dy*Rz; uy=Uy+dx*Rz; rz=Rz (small rotation)'))
    floor_nodes={n for e in shells if e['category']=='FLOOR' for n in e['nodes']}
    coverage=dict(floor_nodes=len(floor_nodes),in_rigid_diaph=sum(n in membership for n in floor_nodes),without_rigid_diaph=sum(n not in membership for n in floor_nodes))
    names={r['pattern'].casefold() for r in source_loads.get('applied_area_loads',[])}
    notes=[]
    if not names&{'roof live','rooflive'}:notes.append('No roof-live area assignment was present in the supplied source audit. No roof-live load was invented. Refresh ETABS extraction if an assignment is expected.')
    result=dict(area_load_records=records,area_unfactored_global_z_kN_by_pattern=dict(pattern_totals),diaphragms=diaphragms,coverage=coverage,notes=notes,load_path='Slab shell flexure to shared beam/wall/column nodes, not a duplicated tributary beam load',limitations=['This connectivity/equilibrium audit does not establish member-by-member ETABS load-sharing equivalence.','Rigid diaphragm constrains in-plane motion only; slab vertical bending remains active.'])
    (folder/'LOAD_PATH_AND_DIAPHRAGM_AUDIT_V130.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result

def check_kinematics(ops,data):
    """Measure the largest in-plane rigid-diaphragm kinematic residual.

    Args:
        ops: Active OpenSees interface.
        data: Assembled coordinates and diaphragm constraints.

    Returns:
        Mixed translation (m) and rotation (rad) diagnostic maximum.

    References:
        [REF docs/source/components/model/load_and_diaphragm_audit.py.md]

    Limitations:
        The mixed-unit maximum is diagnostic, not a physical acceptance criterion.
    """
    worst=0.
    for g in data['diaphragms']:
        m=ops.nodeDisp(g['master_tag']);mx,my,_=g['master_xyz']
        for n in g['slave_node_tags']:
            p=data['nodes'].get(str(n),data['nodes'].get(n));u=ops.nodeDisp(n)
            worst=max(worst,abs(u[0]-(m[0]-(p[1]-my)*m[5])),abs(u[1]-(m[1]+(p[0]-mx)*m[5])),abs(u[5]-m[5]))
    return dict(max_inplane_constraint_residual=worst,units='m for translation, rad for rotation; mixed maximum is diagnostic only')


def implementation_digest(root=None):
    """Hash ordered relative paths and exact source bytes with bounded memory.

    [REF docs/source/components/model/load_and_diaphragm_audit.py.md]
    No caching or source normalization; preserve the legacy digest contract.
    """
    import hashlib
    components_root=_find_components_root(root)
    project_root=components_root.parent
    # Feed identical ordered path and file bytes into SHA-256 without buffering the tree.
    digest = hashlib.sha256()
    for path in sorted(components_root.rglob('*.py')):
        digest.update(str(path.relative_to(project_root)).encode())
        with path.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(chunk)
    return digest.hexdigest()


def modal_numeric_digest(root=None, *, source_line_ending=None):
    """Fingerprint the existing modal numerical source scope.

    Args:
        root: Optional repository or components directory.
        source_line_ending: Optional LF or CRLF bytes for checkout compatibility.

    Returns:
        SHA-256 hex digest using the established modal source selection.

    References:
        [REF docs/source/components/model/load_and_diaphragm_audit.py.md]

    Limitations:
        Source identity is not numerical convergence or ETABS equivalence.
    """
    import hashlib
    if source_line_ending not in (None, b'\n', b'\r\n'):
        raise ValueError('Modal source line ending must be LF or CRLF')
    root=_find_components_root(root)
    paths=['model/assembly.py','gravity/solver_stack.py','sections/definitions.py','modal/analysis.py','model/analysis_basis.py']
    h=hashlib.sha256()
    for name in paths:
        path=root/name;h.update(name.encode())
        if name=='model/assembly.py':
            import ast
            tree=ast.parse(path.read_text(encoding='utf-8-sig'))
            for node in tree.body:
                if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name!='autoselect_inputs':h.update(ast.dump(node,include_attributes=False).encode())
        else:
            content = path.read_bytes()
            if source_line_ending is not None:
                content = content.replace(b'\r\n', b'\n').replace(b'\n', source_line_ending)
            h.update(content)
    return h.hexdigest()


def modal_builder_digest(builder):
    """Fingerprint the assembly source tree actually loaded by a known builder.

    [REF docs/source/components/model/load_and_diaphragm_audit.py.md]
    """
    from inspect import unwrap

    filename = getattr(getattr(unwrap(builder), '__code__', None), 'co_filename', None)
    if filename is None:
        return None
    source = Path(filename).resolve()
    if not source.is_file() or source.parts[-3:] != ('components', 'model', 'assembly.py'):
        return None
    return modal_numeric_digest(source.parents[2], source_line_ending=b'\n')


def _find_components_root(root=None):
    """Resolve either a repository root or components root from facade callers."""
    candidates=[]
    if root is not None:
        candidates.extend(Path(root).resolve().parents)
        candidates.insert(0,Path(root).resolve())
    module_path=Path(__file__).resolve()
    candidates.extend((module_path.parent,*module_path.parents))
    seen=set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        if candidate.name=='components' and (candidate/'model'/'assembly.py').is_file():
            return candidate
        nested=candidate/'components'
        if (nested/'model'/'assembly.py').is_file():
            return nested
    raise FileNotFoundError(
        'Cannot locate components/model/assembly.py from the supplied root or installed package path.'
    )
