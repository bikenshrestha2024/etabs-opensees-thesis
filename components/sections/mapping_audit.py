"""Current-export property/element/device audit. Identifiers remain distinct."""

__release__ = '134'
from OpenSees_Timing_V130 import timed_outputs
from datetime import date
from pathlib import Path
import json
import math
import os

OVERRIDES='OpenSees_Element_Overrides_V125.json'
ASSEMBLED_MODEL_DATA='OpenSees_Complete_Model_Data_V118.json'
ENV_REQUIRE_SINGLE_SOURCE = 'OPENSEES_REQUIRE_SINGLE_SOURCE'
STEEL_REF='https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Steel02.html'
FVD_REF='https://opensees.berkeley.edu/wiki/index.php/ViscousDamper_Material'
CONCRETE_REF='https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Concrete01.html'
FVD_EXAMPLE='https://opensees.ist.berkeley.edu/wiki/index.php?title=Dynamic_Analyses_of_1-Story_Moment_Frame_with_Viscous_Dampers'
DEVICE_INPUTS = {
    'FVD_MAXWELL': ('K', 'Cd', 'alpha'),
    'BRB_STEEL02': ('core_area', 'Fy', 'E0', 'b', 'R0', 'cR1', 'cR2', 'a1', 'a2', 'a3', 'a4'),
}
FATIGUE_INPUTS = ('E0', 'm', 'strain_min', 'strain_max', 'yielding_length_m')


def read(folder,name,default=None):
    """Read a named UTF-8-BOM-compatible export JSON or its existing default.

    Args:
        folder: Owning export directory.
        name: Export artifact filename.
        default: Optional value for an absent artifact.

    Returns:
        Parsed JSON or the supplied default (empty mapping by default).

    References:
        [REF docs/source/components/sections/mapping_audit.py.md]

    Limitations:
        Does not establish provenance or validate the contents.
    """
    path=Path(folder)/name
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.is_file() else ({} if default is None else default)


def parameter_sources():
    """Collect existing parameter values and their formulation or source labels.

    Args:
        None.

    Returns:
        Ordered parameter inventory with value, unit, source and evidence status.

    References:
        [REF docs/source/components/sections/mapping_audit.py.md]

    Limitations:
        Published formulation or specimen values do not establish project calibration.
    """
    rows=[]
    def add(family,parameter,value,unit,status,source):
        rows.append(dict(family=family,parameter=parameter,value=value,unit=unit,status=status,source=source))
    import Define_Section_V109 as definitions
    import ast
    source=Path(definitions._component_source)
    configs=next(ast.literal_eval(n.value) for n in ast.parse(source.read_text(encoding='utf-8-sig')).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='RC_SECTION_CONFIG' for t in n.targets))
    for section,config in configs.items():
        for key,value in config.items():
            unit='MPa' if key.endswith('_mpa') else 'mm' if key.endswith('_mm') else 'kN/m3' if 'unit_weight' in key else 'strain' if 'eps' in key.lower() else 'dimensionless / tag / count'
            add(section,key,value,unit,'Current editable template value; no project calibration evidence supplied','No project parameter source supplied; formulation references only: '+CONCRETE_REF+' ; '+STEEL_REF)
    for key,value in [('R0',20.),('cR1',.925),('cR2',.15)]:
        add('Steel02',key,value,'dimensionless','OpenSees recommended transition value; not a device calibration',STEEL_REF)
    for key,unit in [('K','kN/m'),('Cd','kN*(s/m)^alpha'),('alpha','dimensionless')]:
        add('FVD',key,None,unit,'Required manufacturer/test/calibration input',FVD_REF)
    for key,unit in [('core_area','m²'),('Fy','kN/m²'),('E0','kN/m²'),('b','ratio'),('a1','ratio'),('a2','ratio'),('a3','ratio'),('a4','ratio')]:
        add('BRB',key,None,unit,'Required project/test input; SHS area is not BRB core area',STEEL_REF)
    for key,value,unit in [('K_original',25.,'kN/mm'),('Cd_original',20.74,'kN*(s/mm)^0.35'),('alpha',.35,'dimensionless'),('K_converted',25000.,'kN/m'),('Cd_converted',20.74*1000**.35,'kN*(s/m)^0.35')]:
        add('Published FVD example',key,value,unit,'Reference example only; not a calibration for this building',FVD_EXAMPLE)
    from Define_Section_V109 import WALL_REFERENCE_PROFILE
    peer='https://peer.berkeley.edu/sites/default/files/webpeer-2015-12-kristijan_kolozvari_kutay_orakcal_john_wallace.pdf'
    def walk(prefix,value):
        if isinstance(value,dict):
            for key,item in value.items():walk(prefix+'.'+str(key),item)
        elif isinstance(value,(int,float,str)):
            unit='ksi' if prefix.endswith('_ksi') else 'strain' if 'eps' in prefix or prefix.endswith('.et') else 'see source parameter definition'
            add('PEER wall benchmark',prefix,value,unit,'Published specimen input; source-checked card; NOT calibrated to this building',peer+' | PEER 2015/12 Appendix B.3')
    walk('RW-A15-P10-S78',WALL_REFERENCE_PROFILE)
    for family,parameters,ref,status in [
        ('ConcreteCM','fpcc,epcc,Ec,rc,xcrn,ft,et,rt,xcrp,GapClose','https://openseespydoc.readthedocs.io/en/latest/src/ConcreteCM.html','Constitutive formulation; project backbone/calibration required'),
        ('SteelMPF','fyp,fyn,E0,bp,bn,R0,cR1,cR2,a1,a2,a3,a4','https://openseespydoc.readthedocs.io/en/stable/src/SteelMPF.html','Rebar cyclic formulation; tensile/compressive coupon/hardening calibration required'),
        ('FSAM','rho,sX,sY,conc,rhoX,rhoY,nu,alfadow','https://peer.berkeley.edu/publications/2015-12','RC panel model; reinforcement, concrete and dowel/friction calibration required'),
        ('Steel01 exploratory SHS','Fy,E0,b','https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Steel01.html','Illustrative corotTruss brace route; does not model buckling/fatigue/fracture'),
        ('ElasticMembranePlateSection','E,nu,h,rho','https://opensees.berkeley.edu/wiki/index.php/Elastic_Membrane_Plate_Section','Elastic slab/wall formulation; not nonlinear concrete damage'),
        ('ShellMITC4','nodes,section','https://openseespydoc.readthedocs.io/en/latest/src/ShellMITC4.html','Shell interpolation formulation; mesh convergence still required'),
        ('Elastic torsion/shear','G,J,A','https://openseespydoc.readthedocs.io/en/latest/src/elasticBeamColumn.html','Source elastic stiffness; fiber axial/flexural response does not establish shear failure capacity')]:
        add(family,'Required parameters',parameters,'per command definition',status,ref)
    return rows


def library():
    """List the existing source-elastic and candidate nonlinear mappings.

    Args:
        None.

    Returns:
        Ordered mapping definitions with categories, descriptions and source labels.

    References:
        [REF docs/source/components/sections/mapping_audit.py.md]

    Limitations:
        A library entry is not an approved project material or device.
    """
    return [
        dict(name='KEEP_SOURCE_ELASTIC',kind='ANY',description='Retain exported source geometry and elastic properties',source='Current ETABS audit'),
        dict(name='RC_BEAM_600x800_FIBER',kind='BEAM',description='Existing RC template; reinforcement/material calibration required',source=CONCRETE_REF),
        dict(name='RC_COLUMN_1100x1100_FIBER',kind='COLUMN',description='Existing RC template, 1100 mm; review source material',source=CONCRETE_REF),
        dict(name='RC_COLUMN_1250x1250_FIBER',kind='COLUMN',description='Existing RC template, 1250 mm; review source material',source=CONCRETE_REF),
        dict(name='SHS_350x350x16_STEEL_FIBER',kind='BRACE',description='SHS brace section; source area/E audited separately; section may be reused for other frame roles',source=STEEL_REF),
        dict(name='RC_WALL_600_E_SFI_MVLEM3D',kind='SHEAR WALL',description='E-SFI-MVLEM-3D RC wall; 600 mm template; FSAM calibration required',source='https://kkolozvari.github.io/E-SFI-MVLEM-3D/'),
        dict(name='FVD_MAXWELL',kind='BRACE',description='ViscousDamper + twoNodeLink; K, Cd, alpha required',source=FVD_REF),
        dict(name='BRB_STEEL02',kind='BRACE',description='Steel02 + corotTruss; core area and calibrated parameters required',source=STEEL_REF)]


def source_parameter_inventory(folder,payload=None):
    """List distinct exported property values without changing source precision.

    Args:
        folder: Owning export directory.
        payload: Optional already-loaded assembled model mapping.

    Returns:
        Ordered property-value records with existing units and source labels.

    References:
        [REF docs/source/components/sections/mapping_audit.py.md]

    Limitations:
        Source identity and project nonlinear calibration remain unverified.
    """
    payload=read(folder,'OpenSees_Complete_Model_Data_V118.json') if payload is None else payload;rows=[];seen=set()
    for e in payload.get('frames',[])+payload.get('shells',[]):
        prop=e.get('properties',{});family=prop.get('section',prop.get('property','UNKNOWN'))
        for key,value in prop.items():
            ident=(family,key,str(value))
            if ident in seen:continue
            seen.add(ident);unit={'E':'kN/m2','G':'kN/m2','weight':'kN/m3','thickness':'m','A':'m2','Iy':'m4','Iz':'m4','J':'m4','nu':'dimensionless'}.get(key,'source metadata')
            rows.append(dict(family=family,parameter=key,value=value,unit=unit,status='CURRENT EXPORTED SOURCE VALUE; source identity must be checked; no nonlinear calibration inferred',source=str(Path(folder)/'OpenSees_Complete_Model_Data_V118.json')))
    return rows or [dict(family='Source inventory',status='Rebuild a selected ETABS export to load its actual parameters')]


def validation_inventory():
    """List the existing subsystem evidence and recorded qualification limits.

    Args:
        None.

    Returns:
        Historical evidence descriptions and validation limitations.

    References:
        [REF docs/source/components/sections/mapping_audit.py.md]

    Limitations:
        Historical diagnostics are not a current native run or engineering acceptance.
    """
    return [dict(subsystem='Concrete01 / Steel02 RC templates',evidence='Existing illustrative M35/Fe550 inputs, published command formulations',validation='Project M45/rebar calibration NOT established'),
        dict(subsystem='PEER FSAM wall material card',evidence='PEER 2015/12 Appendix B.3; single-element capability checks in worked examples',validation='Published input provenance only; configured full-building gravity preload converged, but the Kobe first transient step failed (-3); not approved'),
        dict(subsystem='Exploratory building history',evidence='Recorded gravity/modal checks and transient diagnostics; nonlinear frames with either elastic or research FSAM walls',validation='Kobe first transient step failed (-3); no complete earthquake/design performance established'),
        dict(subsystem='FVD / BRB',evidence='Command formulations and separately labelled published examples',validation='Project device K/Cd/alpha or core area/backbone/test data still required'),
        dict(subsystem='Slab vertical transfer',evidence='ShellMITC4 + shared refined beam/slab nodes; Q=q*A equivalent nodal vectors',validation='V141 regression benchmark and mesh study; project mesh convergence still required')]




def summarize_assembly_warnings(warnings):
    """[REF docs/source/components/sections/mapping_audit.py.md]
    Collapse repeated per-frame release messages for a readable summary.
    Keep the untouched source-report list as full element-specific evidence.
    """
    import re
    releases=[]
    remaining=[]
    for message in warnings:
        matched=re.fullmatch(
            r"ETABS frame unique ID (\S+) \| OpenSees topology tag \S+ "
            r"\| OpenSees elastic element tags \[.*?\]: assembled with source "
            r"My/Mz end releases and zero torsional transfer\.",
            str(message))
        if matched:
            releases.append(matched.group(1))
        else:
            remaining.append(str(message))
    if releases:
        remaining.append(
            f"{len(releases)} frame release warning(s): source My/Mz end "
            f"releases and zero torsional transfer; ETABS IDs first "
            f"{releases[0]}, last {releases[-1]}. Original per-object "
            f"messages are preserved in OpenSees_Complete_Export_Report_V118.json.")
    return remaining


def _fvd_parameter_rows(folder, frames, selections):
    from components.nonlinear_time_history.device_recording import active_device_catalog

    assignments = {key: entry for key, entry in selections.get('assignments', {}).items()
                   if entry.get('target') == 'FVD_MAXWELL'}
    if not assignments or not frames:
        return []
    scenario = dict(selections, assignments=assignments)
    try:
        devices = active_device_catalog(folder, frames, scenario=scenario, include_inactive=True)
    except ValueError as exc:
        return [dict(family='Project FVD', parameter='Binding', value=None, unit='',
                     status=str(exc), source=OVERRIDES)]
    rows = []
    state = 'Active override' if selections.get('active') else 'Inactive candidate'
    for device in devices:
        key = f"SOLVER:{device['tag']}"
        setting = assignments.get(key) or assignments[f"FRAME:{device['source_frame']}"]
        for name, unit in (('K', 'kN/m'), ('Cd', 'kN/(m/s)^alpha'), ('alpha', 'dimensionless')):
            value = device['parameters'].get(name)
            present = type(value) in (int, float) and math.isfinite(value) and value > 0
            rows.append(dict(family=f'Project FVD {key}', parameter=name,
                             value=value if present else None, unit=unit,
                             status=state if present else 'Sizing input required',
                             source=setting.get('citation') or OVERRIDES))
    return rows


def collect(folder):
    """Collect the current source topology, properties and assembled mapping audit.

    Args:
        folder: Selected source export directory.

    Returns:
        Source, solver, node, property, parameter and load audit mappings.

    References:
        [REF docs/source/components/sections/mapping_audit.py.md]
        [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]

    Limitations:
        Does not renumber tags or infer physical equivalence from source mapping.
    """
    folder=Path(folder)
    topology=read(folder,'OpenSees_Element_Connectivity.json')
    sections=read(folder,'OpenSees_Section_Assignment_Audit.json')
    area=read(folder,'OpenSees_Area_Section_Assignment_Audit.json')
    # Actual exported keys are area_assignments / assignments, not sections.
    frames={str(r.get('etabs_object',r.get('etabs_frame_object',''))):r for r in sections.get('frame_assignments',sections.get('sections',[]))}
    areas={str(r.get('etabs_area_object','')):r for r in sections.get('area_assignments',area.get('assignments',[]))}
    payload=read(folder,ASSEMBLED_MODEL_DATA)
    report=read(folder,'OpenSees_Complete_Export_Report_V118.json')
    if report.get('assembly_errors'):payload={}
    element_map={};solver_rows=[]
    for tag,e in enumerate(payload.get('frames',[]),100001):
        key='FRAME:'+str(e['object']);element_map.setdefault(key,[]).append(tag)
        solver_rows.append(dict(key=key,solver_tag=tag,node_tags=e['nodes'],category=e['category'],properties=e['properties']))
    for tag,e in enumerate(payload.get('shells',[]),100001+len(payload.get('frames',[]))):
        key='AREA:'+str(e['object']);element_map.setdefault(key,[]).append(tag)
        solver_rows.append(dict(key=key,solver_tag=tag,node_tags=e['nodes'],category=e['category'],properties=e['properties']))
    selections=read(folder,OVERRIDES,dict(active=False,assignments={}))
    nodes=[dict(**n,origin='ETABS source point') for n in topology.get('node_map',[])]
    known={str(n['opensees_node_tag']) for n in nodes}
    for tag,xyz in payload.get('nodes',{}).items():
        if str(tag) not in known:nodes.append(dict(etabs_point_name=None,opensees_node_tag=int(tag),etabs_storey_number=None,coordinates_m=xyz,origin='Generated mesh node'))
    for g in payload.get('diaphragms',[]):
        nodes.append(dict(etabs_point_name=None,opensees_node_tag=g['master_tag'],etabs_storey_number=g['storey_number'],coordinates_m=g['master_xyz'],origin='Generated diaphragm master'))
    # Reuse exactly the same display-only labels as the independent ID lookup.
    # Native ETABS names, topology tags and OpenSees integer solver tags never change.
    from components.model.display_ids import build_labels
    structural_categories={'BEAM','BRACE','COLUMN','SHEAR WALL','FLOOR',
                           'CONVENTIONAL OUTRIGGER','BELT TRUSS','CAP TRUSS'}
    label_inputs=[]
    for e in topology.get('elements',[]):
        try:
            storey=int(e.get('storey_number'))
            if isinstance(e.get('storey_number'),bool) or storey<0:continue
        except (TypeError,ValueError):
            continue
        category=str(e.get('category','')).upper().strip()
        if category in structural_categories:
            label_inputs.append(dict(native_id=str(e.get('dimension'))+':'+str(e.get('etabs_object')),
                                     category=category,storey=storey))
    display_labels=build_labels(label_inputs)
    rows=[];properties={}
    for e in topology.get('elements',[]):
        is_frame=e.get('dimension')=='line_2_node'
        if e.get('dimension') not in ('line_2_node','area_polygon'):continue
        obj=str(e['etabs_object']);key=('FRAME:' if is_frame else 'AREA:')+obj
        a=(frames if is_frame else areas).get(obj,{})
        section=e.get('assigned_section') if is_frame else e.get('assigned_property')
        section=section or a.get('assigned_section' if is_frame else 'assigned_property') or 'UNASSIGNED'
        category=e.get('category','UNKNOWN');group=category+' / '+section
        target=selections.get('assignments',{}).get(key,{}).get('target','KEEP_SOURCE_ELASTIC')
        solver_tags=element_map.get(key,[])
        status=('ASSEMBLED_SOLVER_ELEMENT' if solver_tags else
                'SOURCE_TOPOLOGY_ONLY_NO_SOLVER_ELEMENT'
                if report.get('elastic_assembled') is True else
                'ASSEMBLY_NOT_VERIFIED_NO_SOLVER_ELEMENT')
        record=dict(key=key,property=section,category=category,dimension=e['dimension'],etabs_object=obj,
                    display_label=display_labels.get(str(e['dimension'])+':'+obj,'UNCLASSIFIED_MEMBER'),
                    topology_tag=e.get('element_tag'),solver_tags=solver_tags,node_tags=e.get('node_tags',[]),
                    etabs_points=e.get('node_names',[]),storey=e.get('storey_number'),target=target,
                    assembly_status=status)
        rows.append(record)
        if group not in properties:
            physical=next((r['properties'] for r in solver_rows if r['key']==key),{})
            properties[group]=dict(group=group,property=section,category=category,material=a.get('material_name',physical.get('material')),
                thickness_m=a.get('thickness_m',physical.get('thickness')),width_m=a.get('width_m'),depth_m=a.get('depth_m'),
                E_kN_m2=physical.get('E',a.get('E_kN_m2')),area_m2=physical.get('A',a.get('A_m2')),count=0,
                source='OpenSees_Section_Assignment_Audit.json / topology / assembled payload')
        properties[group]['count']+=1
    parameters = parameter_sources() + _fvd_parameter_rows(folder, payload.get('frames', []), selections)
    return dict(folder=str(folder),source_edb=topology.get('source_edb'),properties=list(properties.values()),elements=rows,
                solver_elements=solver_rows,nodes=nodes,selections=selections,library=library(),parameters=parameters,
                load_audit=read(folder,'OpenSees_Load_Conversion_Audit.json'),assembly=read(folder,'OpenSees_Complete_Export_Report_V118.json'))


def _solver_owner_index(rows):
    """Index assembled solver tags with the original first-match precedence."""
    owners = {}
    for row in rows:
        owners.setdefault(row['solver_tag'], row['key'])
    return owners


def save_assignment(folder, keys, target, parameters=None, citation='', active=False):
    """Save selected existing mapping candidates and validate active devices.

    Args:
        folder: Owning export directory.
        keys: Source or assembled solver selection identifiers.
        target: Existing library mapping name.
        parameters: Candidate device/material inputs in their declared units.
        citation: Source of the candidate parameters.
        active: Whether to activate the separately reviewed mapping.

    Returns:
        Existing override JSON mapping written to its owning export.

    References:
        [REF docs/source/components/sections/mapping_audit.py.md]

    Limitations:
        Activation checks do not substitute for native model and device qualification;
        inactive candidates preserve the elastic baseline.
    """
    data=collect(folder);bykey={r['key']:r for r in data['elements']}
    definitions={r['name']:r for r in library()}
    if target not in definitions:raise ValueError('Unknown library target')
    assignments=data['selections'].get('assignments',{})
    # Build the index only for a solver-tag selection, and only for this
    # fresh audit. Direct source-object selections do not need it.
    solver_owners = None
    solver_segments = {}
    model_sha256 = None
    for key in keys:
        owner = key
        solver_tag = None
        if key.startswith('SOLVER:'):
            if solver_owners is None:
                solver_owners = _solver_owner_index(data['solver_elements'])
            solver_tag = int(key.split(':')[1])
            owner = solver_owners.get(solver_tag)
        if owner not in bykey:raise ValueError('No current element for '+key)
        r=bykey[owner];kind=definitions[target]['kind']
        if (target!='KEEP_SOURCE_ELASTIC'
                and r['assembly_status']=='SOURCE_TOPOLOGY_ONLY_NO_SOLVER_ELEMENT'):
            raise ValueError(
                f"{owner} has no assembled solver element in the selected source. "
                "A candidate mapping cannot act on a not assembled object; "
                "review its ETABS property and rebuild from an evidenced source.")
        if kind not in ('ANY','FRAME') and r['category']!=kind:
            raise ValueError(f"{r['category']} cannot map to {target}; device assignments require a BRACE.")
        if target=='KEEP_SOURCE_ELASTIC':assignments.pop(key,None);continue
        if kind=='FRAME' and r['dimension']!='line_2_node':raise ValueError('Frame target requires a frame object')
        assignment=dict(target=target,parameters=parameters or {},citation=citation,source_property=r['property'],
            status='candidate; not calibrated' if target in DEVICE_INPUTS else 'reviewed mapping required')
        if solver_tag is not None and target in DEVICE_INPUTS:
            if model_sha256 is None:
                from components.inputs.project_output_layout import sha256_file

                model_sha256 = sha256_file(Path(folder) / ASSEMBLED_MODEL_DATA)
                for row in data['solver_elements']:
                    solver_segments.setdefault(row['solver_tag'], row)
            segment = solver_segments[solver_tag]
            assignment.update(source_frame=r['etabs_object'], source_nodes=segment['node_tags'],
                              source_property=segment['properties']['section'], source_model_sha256=model_sha256)
        assignments[key] = assignment
    if active:
        for item in assignments.values():
            if item.get('target') in ('FVD_MAXWELL','BRB_STEEL02'):validate_device(item)
    result=dict(schema_version=125,active=bool(active),assignments=assignments,
                note='Inactive selections preserve the elastic baseline. Active device scenarios require project calibration, physical-weight review and a nonlinear analysis model.')
    Path(folder,OVERRIDES).write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result


def add_device(ops, tag, e, selection):
    """Construct a validated FVD or BRB in a separately enabled nonlinear domain.

    Args:
        ops: Active OpenSees-compatible domain.
        tag: Existing solver element tag.
        e: Assembled element with ordered end nodes.
        selection: Active candidate device and declared parameters.

    Returns:
        Existing device-builder result.

    References:
        [REF docs/source/components/sections/mapping_audit.py.md]

    Limitations:
        FVD Cd uses exponent-dependent units; supplied input qualification and
        physical-weight review are required, not established by this call.
    """
    from OpenSees_FVD_BRB_Devices_V115 import define_fvd_material,add_fvd_link,define_brb_core_material,add_brb_corot_truss
    from OpenSees_FVD_BRB_Devices_V115 import define_brb_fatigue_material
    validate_device(selection)
    p=selection.get('parameters',{});target=selection['target']
    mat=900000+tag;ni,nj=e['nodes']
    if target=='FVD_MAXWELL':
        define_fvd_material(ops,material_tag=mat,K=p['K'],Cd=p['Cd'],alpha=p['alpha'])
        return add_fvd_link(ops,element_tag=tag,i_node=ni,j_node=nj,material_tag=mat)
    if target=='BRB_STEEL02':
        keys=('Fy','E0','b','R0','cR1','cR2','a1','a2','a3','a4')
        fatigue = _brb_fatigue_parameters(p)
        wrapper_tag = None
        if fatigue is not None:
            # [REF L054 Aguaguiña et al. (2019), DOI 10.1016/j.engstruct.2019.03.094, p. 448]
            # Do not send full-brace strain to a core fatigue model. Existing
            # nodes must delimit the actual yielding segment; no implicit remesh.
            coords_i, coords_j = ops.nodeCoord(ni), ops.nodeCoord(nj)
            if len(coords_i) != 3 or len(coords_j) != 3:
                raise ValueError("BRB fatigue requires three-dimensional node coordinates.")
            length = math.dist(coords_i, coords_j)
            if not math.isfinite(length) or not math.isclose(length, fatigue['yielding_length_m'], rel_tol=1e-9, abs_tol=1e-9):
                raise ValueError("BRB fatigue requires a truss spanning its documented yielding length; explicitly model transition/connection segments separately.")
            # Reserved opt-in namespace, injective in solver element tag.
            wrapper_tag = 1900000000 + int(tag)
            if not 1900000000 < wrapper_tag <= 2147483647:
                raise ValueError("BRB fatigue wrapper tag outside reserved signed-int32 range.")
        define_brb_core_material(ops,material_tag=mat,**{k:p[k] for k in keys})
        if wrapper_tag is not None:
            define_brb_fatigue_material(ops,material_tag=wrapper_tag,
                core_material_tag=mat,fatigue_E0=fatigue['E0'],fatigue_m=fatigue['m'],
                strain_min=fatigue['strain_min'],strain_max=fatigue['strain_max'],
                citation=fatigue['citation'],yielding_segment_verified=True)
        result=add_brb_corot_truss(ops,element_tag=tag,i_node=ni,j_node=nj,
            material_tag=wrapper_tag if wrapper_tag is not None else mat,core_area=p['core_area'])
        if wrapper_tag is not None:
            result.update(fatigue_model="Fatigue",core_material_tag=mat,
                yielding_length_m=fatigue['yielding_length_m'],
                fatigue_parameter_citation=fatigue['citation'])
        return result
    raise ValueError('Not an executable device target')


def _brb_fatigue_parameters(p):
    """Validate optional BRB fatigue configuration without mutating the domain.

    [REF L053 PEER 2008/08; L054 DOI 10.1016/j.engstruct.2019.03.094]
    None or an explicitly disabled mapping preserves the legacy Steel02 route.
    True requires core-specific fatigue evidence and a real yielding segment.
    Geometry is independently checked by add_device against native nodeCoord.
    """
    fatigue = p.get('fatigue')
    if fatigue is None:
        return None
    if not isinstance(fatigue, dict) or type(fatigue.get('enabled')) is not bool:
        raise ValueError("BRB fatigue requires a mapping with boolean enabled.")
    if not fatigue['enabled']:
        return None
    if fatigue.get('yielding_segment_verified') is not True:
        raise ValueError("BRB fatigue requires verified yielding-segment geometry.")
    citation = fatigue.get('citation')
    if not isinstance(citation, str) or not citation.strip():
        raise ValueError("BRB fatigue requires a specimen-specific parameter citation.")
    keys=FATIGUE_INPUTS
    if any(type(fatigue.get(k)) not in (int,float) or not math.isfinite(fatigue[k]) for k in keys):
        raise ValueError("BRB fatigue requires finite numeric parameters and yielding length.")
    if not (fatigue['E0']>0 and fatigue['m']<0 and fatigue['strain_min']<0<fatigue['strain_max'] and fatigue['yielding_length_m']>0):
        raise ValueError("Invalid BRB fatigue strain parameters or yielding length.")
    if p['a2'] <= 0 or p['a4'] <= 0:
        raise ValueError("Fatigue-enabled Steel02 requires positive a2 and a4.")
    return fatigue


def device_source_provenance(selection):
    """Trace every active device input to one declared source setup.

    A setup identifies a specimen, a paper's analytical model, or a project
    calibration. Multiple setups need a documented reason, even when they
    share a paper. Legacy free-text citations remain unclassified.
    [REF docs/source/components/sections/mapping_audit.py.md]
    """
    parameters = selection.get('parameters', {})
    target = selection.get('target')
    required = set(DEVICE_INPUTS[target])
    fatigue = parameters.get('fatigue')
    if target == 'BRB_STEEL02' and isinstance(fatigue, dict) and fatigue.get('enabled') is True:
        required.update('fatigue.' + key for key in FATIGUE_INPUTS)
    value_map = {key: (fatigue.get(key.split('.', 1)[1]) if key.startswith('fatigue.') else parameters.get(key))
                 for key in sorted(required)}
    units = {key: '1' for key in value_map}
    units.update({'K': 'kN/m', 'Cd': 'kN/(m/s)^alpha'} if target == 'FVD_MAXWELL'
                 else {'core_area': 'm2', 'Fy': 'kN/m2', 'E0': 'kN/m2'})
    if 'fatigue.yielding_length_m' in units:
        units['fatigue.yielding_length_m'] = 'm'
    fatigue_citation = fatigue.get('citation', '') if isinstance(fatigue, dict) else ''
    declaration = parameters.get('source_provenance')
    if declaration is None:
        return dict(status='LEGACY_UNCLASSIFIED', citation=selection.get('citation', ''),
                    fatigue_citation=fatigue_citation,
                    values=value_map, units=units, groups=[], mixed=False)
    groups = declaration.get('groups') if isinstance(declaration, dict) else None
    if not isinstance(groups, list) or not groups:
        raise ValueError('Device source_provenance requires a nonempty groups list.')
    normalized = []
    covered = set()
    for group in groups:
        if not isinstance(group, dict):
            raise ValueError('Each device provenance group must be a mapping.')
        fields = ('source', 'setup', 'locator', 'use')
        if any(not isinstance(group.get(key), str) or not group[key].strip() for key in fields):
            raise ValueError('Each device provenance group needs source, setup, locator and use.')
        keys = group.get('parameters')
        if (not isinstance(keys, list) or not keys or any(not isinstance(key, str) for key in keys)
                or len(set(keys)) != len(keys) or covered.intersection(keys) or not set(keys) <= required):
            raise ValueError('Device provenance must assign each active input once, using its exact parameter name.')
        covered.update(keys)
        normalized.append(dict({key: group[key].strip() for key in fields}, parameters=list(keys)))
    if covered != required:
        raise ValueError('Device provenance missing active inputs: ' + ', '.join(sorted(required - covered)))
    mixed = len({(group['source'].casefold(), group['setup'].casefold()) for group in normalized}) > 1
    reason = declaration.get('mix_reason', '')
    if not isinstance(reason, str) or (mixed and not reason.strip()):
        raise ValueError('Multiple device source setups require a nonempty mix_reason.')
    reviewed_on = declaration.get('reviewed_on')
    try:
        review_date = date.fromisoformat(reviewed_on)
    except (TypeError, ValueError) as exc:
        raise ValueError('Device source_provenance requires a reviewed_on date (YYYY-MM-DD).') from exc
    if reviewed_on != review_date.isoformat():
        raise ValueError('Device source_provenance reviewed_on must use YYYY-MM-DD.')
    return dict(status='DOCUMENTED_MIXED' if mixed else 'SINGLE_DECLARED_SETUP',
                citation=selection.get('citation', ''), fatigue_citation=fatigue_citation,
                values=value_map, units=units, groups=normalized, reviewed_on=reviewed_on,
                mix_reason=reason.strip(), mixed=mixed)


def validate_device(selection):
    """Check existing required numeric device parameters and review declarations.

    Args:
        selection: Device target, source citation and parameter mapping.

    Returns:
        Active device provenance on success. Invalid inputs raise ValueError.

    References:
        [REF docs/source/components/sections/mapping_audit.py.md]

    Limitations:
        Checks are limited to the existing parameter and declaration gates;
        actual device calibration and native response require verification.
    """
    p=selection.get('parameters',{});target=selection.get('target')
    if p.get('reference_only'):raise ValueError('The published benchmark is reference-only. Supply project-calibrated parameters before activating a device scenario.')
    citation = selection.get('citation')
    if not isinstance(citation, str) or not citation.strip() or p.get('weight_reviewed') is not True:
        raise ValueError('Device activation requires a project parameter citation and physical-weight review.')
    keys=DEVICE_INPUTS.get(target)
    if keys is None:raise ValueError('Not an executable device target')
    missing=[k for k in keys if type(p.get(k)) not in (int,float) or not math.isfinite(p[k])]
    if missing:raise ValueError('Missing/invalid calibrated device parameters: '+', '.join(missing))
    if target=='FVD_MAXWELL' and (p['K']<=0 or p['Cd']<=0 or not 0<p['alpha']<=1):raise ValueError('FVD requires K>0, Cd>0 and 0<alpha<=1')
    if target=='BRB_STEEL02' and (min(p['core_area'],p['Fy'],p['E0'],p['R0'],p['cR1'],p['cR2'])<=0 or not 0<=p['b']<1):raise ValueError('Invalid BRB core area, strengths, stiffness or hardening parameters')
    if target=='BRB_STEEL02':_brb_fatigue_parameters(p)
    provenance=device_source_provenance(selection)
    if os.environ.get(ENV_REQUIRE_SINGLE_SOURCE) == '1' and provenance['status'] != 'SINGLE_DECLARED_SETUP':
        raise ValueError('Strict single-source device checking requires one documented setup with complete provenance.')
    return provenance


def export_excel(folder,path=None, *, write_library=True):
    """Export a source property, element and load mapping audit workbook.

    Args:
        folder: Selected assembled export scope.
        path: Optional derived workbook destination.
        write_library: Existing library publication option.

    Returns:
        Actual saved path, including a timestamped sibling if locked.

    References:
        [REF docs/source/components/sections/mapping_audit.py.md]

    Limitations:
        The workbook reports source/solver mappings and is not native
        equivalence, device qualification or structural acceptance.
    """
    target = Path(path or Path(folder)/'OpenSees_Property_Element_Load_Audit_V125.xlsx')
    return _write_excel(folder, target, write_library=write_library)


def _style_mapping_sheet(ws):
    """Apply the existing mapping styles and display precision to one sheet."""
    from openpyxl.styles import Font, PatternFill, Alignment

    # Share immutable style values within this sheet; keep every cell's
    # original value and the original first-80-row width calculation.
    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill('solid', fgColor='17365D')
    body_alignment = Alignment(vertical='top')
    for c in ws[1]:
        c.font = header_font
        c.fill = header_fill
    for column in ws.columns:
        ws.column_dimensions[column[0].column_letter].width = min(
            55, max(17, max(len(str(c.value or '')) for c in column[:80]) + 2))
        for c in column:
            c.alignment = body_alignment
            c.number_format = '0.000000' if isinstance(c.value, float) else 'General'


@timed_outputs('Mapping and load audit workbook', 'path')
def _write_excel(folder, path, *, write_library):
    from openpyxl import Workbook
    data=collect(folder)
    wb=Workbook();wb.remove(wb.active)
    def sheet(name,records):
        ws=wb.create_sheet(name)
        if not records:ws.append(['Status']);ws.append(['No records in current export']);return
        headers=list(records[0]);ws.append(headers)
        for r in records:ws.append([json.dumps(r.get(k),ensure_ascii=False) if isinstance(r.get(k),(list,dict)) else r.get(k) for k in headers])
        ws.freeze_panes='B2';ws.auto_filter.ref=ws.dimensions
        _style_mapping_sheet(ws)
    sheet('Properties',data['properties']);sheet('Elements and mappings',data['elements'])
    sheet('Solver elements',data['solver_elements']);sheet('Nodes',data['nodes'])
    loads=data['load_audit']
    for title,key in [('Frame loads','raw_frame_api'),('Area loads','raw_area_api')]:
        records=loads.get(key,[])
        sheet(title,records if isinstance(records,list) else [dict(object=k,record=v) for k,v in records.items()])
    sheet('Pattern ledger',[dict(pattern=k,gravity_kN=v) for k,v in data['assembly'].get('gravity_by_pattern_kN',{}).items()])
    sheet('Library parameters',data['parameters'])
    sheet('Device selections',[dict(key=k,**v) for k,v in data['selections'].get('assignments',{}).items()])
    source_only=[row for row in data['elements']
                 if row['assembly_status']=='SOURCE_TOPOLOGY_ONLY_NO_SOLVER_ELEMENT']
    sheet('Scope',[
        dict(item='Source EDB (path; not an EDB SHA)',value=data['source_edb']),
        dict(item='Elastic assembled report flag',value=data['assembly'].get('elastic_assembled')),
        dict(item='Topology/source object count',value=len(data['elements'])),
        dict(item='Objects with no solver tags',value=len(source_only)),
        dict(item='Assembled solver element count',value=len(data['solver_elements'])),
        dict(item='Assembly status meaning',value='Source topology-only objects are visible but are NOT solver elements; they cannot be assigned nonlinear devices.'),
        dict(item='Load purpose',value='Source load case from selected export; compare full 1D+1L only against identical ETABS load patterns, not NBC seismic mass.'),
        dict(item='Device activation',value=data['selections'].get('active',False)),
        dict(item='Material assumptions',value='RC template values are not project-calibrated; PEER literature research is separately documented.'),
        dict(item='Assembly warning digest',value=summarize_assembly_warnings(
            data['assembly'].get('warnings',[]))),
        dict(item='Raw assembly warnings preserved',value='OpenSees_Complete_Export_Report_V118.json'),
        ])
    # A user may have the prior Excel audit open. Do not fail the review or
    # overwrite that workbook: preserve it and create a timestamped sibling.
    try:
        wb.save(path)
    except PermissionError as exc:
        from datetime import datetime
        suffix=datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        alternate=path.with_name(path.stem+'_OPEN_WORKBOOK_'+suffix+path.suffix)
        try:
            wb.save(alternate)
        except OSError as second:
            raise PermissionError(
                f"Audit workbook is locked or unwritable: {path}. "
                f"Fallback {alternate} also failed: {second}. "
                "Close Excel or choose a writable output directory."
            ) from second
        path=alternate
    if write_library:
        Path(folder,'OpenSees_Device_and_Parameter_Library_V125.json').write_text(json.dumps(dict(library=library(),parameter_sources=parameter_sources()),indent=2),encoding='utf-8')
    return path
