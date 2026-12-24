"""Common drift, deformation and NBC 5.4 review outputs. Units m, kN."""
from pathlib import Path
import json,csv,math
from components.nbc105.clause_05_dynamic_characteristics import (
    VERTICAL_GEOMETRIC_THRESHOLD, drift_limit_ratio, vertical_geometric_irregularity,
)
from OpenSees_Timing_V130 import timed_outputs


def write_csv(path,rows):
    """Write rows to a CSV file using the union of row keys as columns. [REF docs/source/components/validation/response_checks.py.md (software rule; no external source)]"""
    if rows:
        with Path(path).open('w',newline='',encoding='utf-8-sig') as stream:
            w=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for row in rows for k in row)));w.writeheader();w.writerows(rows)

def drift_check(rows,limit_state,drift_basis=None):
    """Report §5.5.3 using one canonical Clause 5 limit.

    ``drift_basis`` is ETABS_COMPARISON (design-scaled, ESM/MRSM, like ETABS) or
    OPENSEES_ACTUAL (unscaled history response); it is written to every row.
    A known source label must agree with the requested or already observed basis.
    Rows without a specified or recorded basis remain UNLABELLED_LEGACY.

    [REF NBC105-2025 §5.5.3, printed p. 37]
    """
    from components.nbc105.clause_05_dynamic_characteristics import interstory_drift_check, drift_basis as _basis
    requested_basis = _basis(drift_basis) if drift_basis is not None else None
    observed_basis = requested_basis
    result = []
    for row in rows:
        source_basis = row.get("drift_basis")
        if source_basis not in (None, "UNLABELLED_LEGACY"):
            source_basis = _basis(source_basis)
            if observed_basis is not None and source_basis != observed_basis:
                raise ValueError(f"refusing to mix drift bases: {observed_basis}, {source_basis}")
            observed_basis = source_basis
        source_state = row.get("limit_state")
        if source_state is not None and str(source_state).upper() != str(limit_state).upper():
            raise ValueError(f"drift row limit state {source_state} conflicts with {limit_state}")
        # Input is already a design drift RATIO; pass unit storey height.
        decision = interstory_drift_check(row["design_drift_ratio"], 1.0, limit_state)
        result.append(dict(row, limit_state=limit_state, limit_ratio=decision["limit"],
                           clause="NBC 105:2025 5.5.3",
                           drift_basis=requested_basis or source_basis or "UNLABELLED_LEGACY",
                           status="PASS" if decision["pass"] else "EXCEEDS"))
    return result

def _lfrs_points(data, nodes):
    """Collect original lateral-system points in element and connectivity order.

    Args:
        data: Source frame and shell mappings.
        nodes: Source coordinates in metres, keyed by string or native tag.

    Returns:
        Ordered coordinate references, including repeated connectivity points.

    References:
        [REF docs/source/components/validation/response_checks.py.md]

    Limitations:
        Fixed source geometry within one diagnostic; no cross-run cache or
        change to source classification or physical lateral-system continuity.
    """
    return [nodes.get(str(n), nodes.get(n))
            for e in data.get('frames', []) + data.get('shells', [])
            if str(e.get('category')).upper() in ('COLUMN', 'BRACE', 'SHEAR WALL', 'SHEARWALL')
            for n in e['nodes']]


def _lfrs_width(points, z):
    """Compute the existing two-axis extent at a source storey elevation (m).

    [REF docs/source/components/validation/response_checks.py.md]
    Retain the original absolute 1e-6 m elevation predicate and extrema
    order; empty selections return two None values.
    """
    pts = [xyz for xyz in points if abs(xyz[2]-z) < 1e-6]
    return [max(v[a] for v in pts)-min(v[a] for v in pts)
            for a in (0, 1)] if pts else [None, None]


def _mass_elevations(data, nodes):
    """Collect mass-node elevations in original mapping iteration order.

    Args:
        data: Source nodal mass mapping.
        nodes: Source coordinates in metres, keyed by string or native tag.

    Returns:
        Ordered elevation references aligned with nodal mass values.

    References:
        [REF docs/source/components/validation/response_checks.py.md]

    Limitations:
        Source mappings must remain fixed during one diagnostic. Does not
        certify the native mass matrix or change the mass-source policy.
    """
    return [nodes.get(str(n), nodes.get(n))[2] for n in data.get('nodal_mass', {})]


def _storey_mass(elevations, mass_values, lower, upper):
    """Sum source mass using the existing storey elevation bounds.

    Args:
        elevations: Ordered elevations (m) from _mass_elevations.
        mass_values: Values in the same source mapping order.
        lower: Lower storey elevation (m).
        upper: Upper storey elevation (m).

    Returns:
        Storey mass in the source mass units.

    References:
        [REF docs/source/components/validation/response_checks.py.md]
        [REF NBC105-2025 §5.4.1.5, printed p. 34]

    Limitations:
        Preserve original strict lower/inclusive upper tests and float
        conversion only for included nodes. No rescaling or regrouped sums.
    """
    lo, hi = lower+1e-7, upper+1e-7
    return sum(float(m) for z, m in zip(elevations, mass_values) if lo < z <= hi)


def irregularity(data,story_rows=None,capacity_rows=None,mass_exempt_storeys=(),plan_inputs=None):
    """Screen vertical and plan irregularities using the existing NBC checks.

    Args:
        data: Source model geometry, diaphragm groups and nodal mass.
        story_rows: Optional reviewed storey stiffness results.
        capacity_rows: Optional reviewed lateral strength capacities.
        mass_exempt_storeys: Declared exempt storey indices.
        plan_inputs: Optional reviewed plan and load-path evidence.

    Returns:
        Individual screen decisions and overall diagnostic status.

    References:
        [REF docs/source/components/validation/response_checks.py.md]
        [REF NBC105-2025 §5.4, printed pp. 32–36]

    Limitations:
        Geometry extent is a partial screen, not proof of continuity or
        compliance. Missing evidence remains explicitly NOT EVALUATED.
    """
    mass_exempt=set(mass_exempt_storeys)
    groups=sorted(data.get('diaphragms',[]),key=lambda g:g['master_xyz'][2]);nodes=data['nodes'];checks=[]
    def add(clause,kind,level,value,threshold,status,note=''):
        checks.append(dict(clause=clause,check=kind,storey=level,value=value,threshold=threshold,status=status,note=note))
    masses=[];widths=[]
    lfrs_points = None
    mass_elevations = None
    for g in groups:
        lower=max([float(data['base_z_m'])]+[q['master_xyz'][2] for q in groups if q['master_xyz'][2]<g['master_xyz'][2]-1e-7])
        # Reuse source elevations without changing the mass addition order.
        if mass_elevations is None:
            mass_elevations = _mass_elevations(data, nodes)
        masses.append(_storey_mass(mass_elevations, data.get('nodal_mass', {}).values(),
                                   lower, g['master_xyz'][2]))
        # Source classification and coordinates remain fixed within this screen.
        if lfrs_points is None:
            lfrs_points = _lfrs_points(data, nodes)
        widths.append(_lfrs_width(lfrs_points, g['master_xyz'][2]))
    for i in range(len(groups)-1):
        level=groups[i]['storey_number'];ratio=max(masses[i],masses[i+1])/min(masses[i],masses[i+1]) if min(masses[i],masses[i+1])>0 else None
        if ratio:
            from components.nbc105.clause_05_dynamic_characteristics import mass_irregularity
            mi=mass_irregularity([masses[i],masses[i+1]],exempt=[j for j in (0,1) if i+j in mass_exempt])[0]
            add('5.4.1.5','Mass irregularity',level,ratio,1.5,mi['status'],'NBC 5.4.1.5 consecutive-storey screen (clause_05.mass_irregularity), lighter-storey basis; heavier-storey reading flags: '+str(mi['irregular_vs_heavier'])+'. Light roof/penthouse/mezzanine exempt only if declared via mass_exempt_storeys.')
        else:add('5.4.1.5','Mass irregularity',level,None,1.5,'NOT EVALUATED','Zero storey mass; cannot compare.')
        for axis in (0,1):
            lower, upper = widths[i][axis], widths[i + 1][axis]
            geometry = vertical_geometric_irregularity(lower, upper) if lower and upper else None
            status = ('IRREGULAR' if geometry['irregular'] else 'PASS') if geometry else 'NOT EVALUATED'
            add('5.4.1.3', 'LFRS extent ' + ('X', 'Y')[axis], level, geometry['ratio'] if geometry else None,
                VERTICAL_GEOMETRIC_THRESHOLD, status, 'Geometry extent screen; continuity/member roles require review.')
    if story_rows:
        for i,r in enumerate(story_rows[:-1]):
            k=r.get('story_stiffness_kN_per_m');ku=story_rows[i+1].get('story_stiffness_kN_per_m')
            if k and ku and k>0 and ku>0 and math.isfinite(k) and math.isfinite(ku):add('5.4.1.2','Soft story adjacent above',r.get('story_number',i+1),k/ku,.7,'IRREGULAR' if k<.7*ku else 'PASS','V/drift secant stiffness from selected static load pattern.')
            if len(story_rows[i+1:i+4])==3:
                vals=[q.get('story_stiffness_kN_per_m') for q in story_rows[i+1:i+4]]
                if k and k>0 and math.isfinite(k) and all(v and v>0 and math.isfinite(v) for v in vals):add('5.4.1.2','Soft story three above',r.get('story_number',i+1),k/(sum(vals)/3),.8,'IRREGULAR' if k<.8*sum(vals)/3 else 'PASS')
    else:add('5.4.1.2','Soft story','ALL',None,None,'NOT EVALUATED','Run a static lateral case or supply reviewed story stiffness.')
    if capacity_rows:
        for a,b in zip(sorted(capacity_rows,key=lambda r:float(r['storey_number'])),sorted(capacity_rows,key=lambda r:float(r['storey_number']))[1:]):
            ratio=float(a['lateral_strength_kN'])/float(b['lateral_strength_kN']);add('5.4.1.1','Weak story',a['storey_number'],ratio,.8,'IRREGULAR' if ratio<.8 else 'PASS')
    else:add('5.4.1.1','Weak story','ALL',None,.8,'NOT EVALUATED','Requires reviewed lateral-strength capacities; elastic stiffness is not strength.')
    plan=plan_inputs or {}
    from components.nbc105 import clause_05_dynamic_characteristics as c5
    def _result(status):return 'IRREGULAR' if status=='IRREGULAR' else 'NOT EVALUATED' if str(status).startswith('NOT_EVALUATED') else 'PASS'
    def _missing(note):return 'Requires floor-edge center-of-mass response or reviewed plan/vertical load-path geometry; not inferred from bounding box. Missing input: '+note
    for clause,kind in [('5.4.1.4','In-plane discontinuity'),('5.4.2.1','Torsion'),('5.4.2.2','Extreme torsion'),('5.4.2.3','Re-entrant corners'),('5.4.2.4','Diaphragm discontinuity'),('5.4.2.5','Out of plane offset')]:
        if clause=='5.4.1.4' and 'in_plane_offsets' in plan:
            r=c5.in_plane_discontinuity_irregularity(plan['in_plane_offsets']);add(clause,kind,'ALL',len(r['irregular_elements']),'offset>0 and overturning',r['status'],'Input-driven (clause_05.in_plane_discontinuity_irregularity); no printed numeric threshold.')
        elif clause=='5.4.2.3' and any(k in plan for k in ('reentrant_projection_x_m','reentrant_projection_y_m')):
            r=c5.reentrant_corner_check(plan.get('reentrant_projection_x_m'),plan.get('overall_x_m'),plan.get('reentrant_projection_y_m'),plan.get('overall_y_m'))
            add(clause,kind,'ALL',max([v['ratio'] for v in (r['X'],r['Y']) if 'ratio' in v] or [None]) if any('ratio' in v for v in (r['X'],r['Y'])) else None,.15,_result(r['overall'].replace('PASS_EVALUATED_DIRECTIONS_ONLY','NOT_EVALUATED') if r['overall']=='PASS_EVALUATED_DIRECTIONS_ONLY' else r['overall']),'Input-driven (clause_05.reentrant_corner_check); a direction without projection and overall dimension is NOT EVALUATED.')
        elif clause=='5.4.2.4' and any(k in plan for k in ('diaphragm_cutout_area_m2','diaphragm_stiffness_this_storey')):
            r=c5.diaphragm_discontinuity_irregularity(plan.get('diaphragm_cutout_area_m2'),plan.get('diaphragm_gross_area_m2'),plan.get('diaphragm_stiffness_this_storey'),plan.get('diaphragm_stiffness_adjacent_storey'))
            add(clause,kind,'ALL',None,.5,_result(r['overall'].replace('PASS_EVALUATED_TRIGGERS_ONLY','NOT_EVALUATED') if r['overall']=='PASS_EVALUATED_TRIGGERS_ONLY' else r['overall']),'Input-driven (clause_05.diaphragm_discontinuity_irregularity): cutout > 50 percent of gross area or stiffness change > 50 percent; a trigger without inputs is NOT EVALUATED.')
        elif clause=='5.4.2.5' and 'out_of_plane_offsets_m' in plan:
            r=c5.out_of_plane_offset_irregularity(plan['out_of_plane_offsets_m'],plan.get('out_of_plane_tolerance_m',0.0));add(clause,kind,'ALL',len(r['irregular_elements']),'offset > declared tolerance',r['status'],'Input-driven (clause_05.out_of_plane_offset_irregularity); no printed threshold.')
        else:
            need={'5.4.1.4':'plan_inputs[in_plane_offsets] = [(offset_m, causes_overturning_on_support)]','5.4.2.3':'plan_inputs[reentrant_projection_x_m, overall_x_m, reentrant_projection_y_m, overall_y_m]','5.4.2.4':'plan_inputs[diaphragm_cutout_area_m2, diaphragm_gross_area_m2, diaphragm_stiffness_this_storey, diaphragm_stiffness_adjacent_storey]','5.4.2.5':'plan_inputs[out_of_plane_offsets_m]'}.get(clause,'storey end displacements (floor-edge center-of-mass response)')
            add(clause,kind,'ALL',None,None,'NOT EVALUATED',_missing(need))
    return dict(checks=checks,overall='IRREGULAR' if any(r['status']=='IRREGULAR' for r in checks) else 'INCOMPLETE' if any(r['status']=='NOT EVALUATED' for r in checks) else 'NO TRIGGER FOUND',note='A partial screen cannot certify regularity; missing checks remain explicit.')

@timed_outputs('Static drift, deformation and irregularity export','output')
def export_static_response(ops,model_script,output,story_rows,limit_state,baseline=None,design_factor=1.):
    """Export static story response and drift rows from the built OpenSees model. [REF NBC105-2025 §5.5.3; §§5.4.2.1-5.4.2.2, printed pp. 34, 37]"""
    output=Path(output);source=Path(model_script).parent/'OpenSees_Complete_Model_Data_V118.json'
    if not source.is_file():return
    data=json.loads(source.read_text(encoding='utf-8-sig'));tag=str(story_rows[0].get('limit_state',limit_state))+'_'+str(story_rows[0].get('direction','case'))
    # Unique generated runner output prefix is supplied in the row metadata.
    tag=story_rows[0].get('response_case',tag)
    checks=drift_check(story_rows,limit_state,'ETABS_COMPARISON');write_csv(output/('Drift_Check_'+tag+'_V132.csv'),checks)
    if baseline:
        groups=sorted(data['diaphragms'],key=lambda g:g['master_xyz'][2]);edge_rows=[]
        case_axis='Y' if '_Y' in tag else 'X';dof=1 if case_axis=='Y' else 0;perp=0 if case_axis=='Y' else 1;sign=1 if case_axis=='Y' else -1
        for i,g in enumerate(groups):
            below=groups[i-1] if i else None;h=g['master_xyz'][2]-(below['master_xyz'][2] if below else data['base_z_m']);pts=[data['nodes'][str(n)] for n in g['slave_node_tags'] if str(n) in data['nodes']]
            def floor_u(group,position):
                if not group:return 0.
                n=group['master_tag'];u=ops.nodeDisp(n);initial=baseline.get(n,baseline.get(str(n),[0.]*6));return (u[dof]-initial[dof])+sign*(u[5]-initial[5])*(position-group['master_xyz'][perp])
            for end,position in enumerate((min(p[perp] for p in pts),max(p[perp] for p in pts))):
                drift=abs(floor_u(g,position)-floor_u(below,position))/h
                edge_rows.append(dict(story_number=g['storey_number'],axis=case_axis,edge=end+1,floor_displacement_m=floor_u(g,position),height_m=g['master_xyz'][2]-data['base_z_m'],elastic_drift_ratio=drift,design_drift_ratio=drift*design_factor))
        write_csv(output/('Floor_Edge_Drift_'+tag+'_V132.csv'),drift_check(edge_rows,limit_state,'ETABS_COMPARISON'))
    disp={str(n):list(ops.nodeDisp(int(n))) for n in data['nodes']}
    (output/('Deformation_'+tag+'_V132.json')).write_text(json.dumps(dict(nodes=data['nodes'],elements=[e['nodes'] for e in data['frames']+data['shells']],displacements=disp,note='Total converged displacement including gravity; use design drift CSV for seismic drift acceptance.')),encoding='utf-8')
    review=irregularity(data,story_rows)
    review.update(model_sha256=__import__('hashlib').sha256(source.read_bytes()).hexdigest(),limit_state=limit_state,response_case=tag)
    if baseline and all(abs(r.get('Mz_kNm',0.))<1e-10 for r in story_rows):
        review['checks']=[r for r in review['checks'] if r['check'] not in ('Torsion','Extreme torsion')]
        for g in groups:
            magnitudes=[abs(r['floor_displacement_m']) for r in edge_rows if r['story_number']==g['storey_number']]
            ratio=max(magnitudes)/min(magnitudes) if min(magnitudes)>1e-12 else math.inf if max(magnitudes)>1e-12 else None
            for clause,name,threshold in [('5.4.2.1','Torsion',1.5),('5.4.2.2','Extreme torsion',2.5)]:
                review['checks'].append(dict(clause=clause,check=name,storey=g['storey_number'],value=('UNBOUNDED' if ratio==math.inf else ratio),threshold=threshold,status='IRREGULAR' if ratio and ratio>threshold else 'PASS' if ratio else 'NOT EVALUATED',note='Selected center-loaded static direction; also check the other direction. Extreme torsion requires configuration revision.'))
        review['overall']='IRREGULAR' if any(r['status']=='IRREGULAR' for r in review['checks']) else 'INCOMPLETE' if any(r['status']=='NOT EVALUATED' for r in review['checks']) else 'NO TRIGGER FOUND'

    (output/('Irregularity_'+tag+'_V132.json')).write_text(json.dumps(review,indent=2),encoding='utf-8');write_csv(output/('Irregularity_'+tag+'_V132.csv'),review['checks'])

def _peak_history_edge(lines, up, low, axis, perp, sign, position, g, below, h):
    """Find a critical edge row with invariant channel names and offsets.

    Args:
        lines: Accepted response rows in chronological order.
        up, low: Upper and lower storey channel names.
        axis, perp, sign: Existing displacement axis, perpendicular coordinate
            index and rotation sign.
        position: Absolute edge coordinate (m).
        g, below: Upper and lower diaphragm geometry; below is None at base.
        h: Storey height (m).

    Returns:
        Original critical row and dimensionless absolute edge drift ratio.

    References:
        [REF docs/source/components/validation/response_checks.py.md]

    Limitations:
        Fixed geometry throughout the accepted history. Preserve original
        expression order, missing-rotation default and first-peak tie behavior.
        This is a rigid-floor reconstruction, not a native torsion comparison.
    """
    up_u = up + '_U' + axis + '_m'
    up_r = up + '_RZ_rad'
    up_offset = position - g['master_xyz'][perp]
    if below:
        low_u = low + '_U' + axis + '_m'
        low_r = low + '_RZ_rad'
        low_offset = position - below['master_xyz'][perp]

        def ratio(row):
            upper = row[up_u] + sign * row.get(up_r, 0.) * up_offset
            lower = row[low_u] + sign * row.get(low_r, 0.) * low_offset
            return abs(upper - lower) / h
    else:
        def ratio(row):
            upper = row[up_u] + sign * row.get(up_r, 0.) * up_offset
            return abs(upper - 0.) / h

    critical = max(lines, key=ratio)
    return critical, ratio(critical)


def _coherent_peak_master_drift(lines, stories):
    """Return the original history row at the global master-drift maximum.

    Args:
        lines: Accepted history rows in time order.
        stories: Ordered source story descriptors.

    Returns:
        The first governing original row, not an independent peak envelope.

    References:
        [REF docs/source/components/validation/response_checks.py.md]

    Limitations:
        Retain story-major X/Y key order, absolute values, nested max and
        first-tie behavior. This is a master-drift snapshot, not edge drift
        or native element deformation acceptance.
    """
    keys = tuple(s['story_name']+'_drift_'+a for s in stories for a in ('X','Y'))
    return max(lines, key=lambda r: max(abs(r[key]) for key in keys))


def _floor_displacement_profile(lines, stories, axis):
    """Return ordered independent floor-displacement maxima in metres.

    [REF docs/source/components/validation/response_checks.py.md]
    Reuse fixed channel names, retaining original row order and abs/max
    semantics; this profile is not a coherent simultaneous shape.
    """
    keys = tuple(s['story_name']+'_U'+axis+'_m' for s in stories)
    return [max(abs(r[key]) for r in lines) for key in keys]


def export_history_checks(lines,stories,output,case,limit_state,model_script=None):
    """Publish accepted-history drift checks, deformation and profile outputs.

    Args:
        lines: Accepted response rows in source time order.
        stories: Ordered story descriptors and heights (m).
        output: Destination directory.
        case: Analysis-case identifier.
        limit_state: ULS or SLS.
        model_script: Optional model path for source geometry reconstruction.

    Returns:
        Peak floor-edge drift ratios by axis when geometry is available.

    References:
        [REF docs/source/components/validation/response_checks.py.md]
        [REF NBC105-2025 §5.5.3, printed p. 37]

    Limitations:
        Independent peak envelopes are not simultaneous deformation shapes.
        Rigid-floor edge reconstruction is not native ETABS equivalence.
    """
    rows=[]
    for s in stories:
        for axis in ('X','Y'):
            key=s['story_name']+'_drift_'+axis
            critical=max(lines,key=lambda r:abs(r[key]))
            rows.append(dict(story=s['story_name'],axis=axis,critical_time_s=critical['time_s'],design_drift_ratio=abs(critical[key]),height_m=s['height']))
    write_csv(Path(output)/('Drift_Check_'+case+'_V132.csv'),drift_check(rows,limit_state,'OPENSEES_ACTUAL'))
    edge_peaks={};edge_rows=[]
    if model_script:
        path=Path(model_script).parent/'OpenSees_Complete_Model_Data_V118.json'
        if path.is_file():
            data=json.loads(path.read_text(encoding='utf-8-sig'));groups=sorted(data['diaphragms'],key=lambda g:g['master_xyz'][2]);base=data['base_z_m']
            edge_rows=[]
            for i,g in enumerate(groups):
                below=groups[i-1] if i else None;h=g['master_xyz'][2]-(below['master_xyz'][2] if below else base);pts=[data['nodes'][str(n)] for n in g['slave_node_tags'] if str(n) in data['nodes']]
                up=stories[i]['story_name'];low=stories[i-1]['story_name'] if i else None
                for axis,perp,sign in [('X',1,-1),('Y',0,1)]:
                    for end,position in enumerate((min(p[perp] for p in pts),max(p[perp] for p in pts))):
                        critical_edge, value = _peak_history_edge(
                            lines, up, low, axis, perp, sign, position, g, below, h)
                        edge_peaks[axis] = max(value, edge_peaks.get(axis, 0.))
                        edge_rows.append(dict(story_number=g['storey_number'],axis=axis,edge=end+1,critical_time_s=critical_edge['time_s'],design_drift_ratio=value))
            write_csv(Path(output)/('Floor_Edge_Drift_'+case+'_V132.csv'),drift_check(edge_rows,limit_state,'OPENSEES_ACTUAL'))
            critical = _coherent_peak_master_drift(lines, stories)
            from OpenSees_History_Inspection_V133 import floor_snapshot
            displacement=floor_snapshot(data,stories,critical)
            result=dict(nodes=data['nodes'],dof_availability=[True,True,False,False,False,all(s['story_name']+'_RZ_rad' in lines[0] for s in stories)],elements=[e['nodes'] for e in data['frames']+data['shells']],displacements=displacement,note='Coherent time '+str(critical['time_s'])+' s at peak master drift; rigid-floor lateral reconstruction with inter-floor interpolation, not exact frame/wall curvature or vertical deformation.')
            (Path(output)/('Deformation_'+case+'_V132.json')).write_text(json.dumps(result),encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(10,6),layout='constrained')
    z=[];height=0.
    for s in stories:height+=s['height'];z.append(height)
    for axis in ('X','Y'):
        axes[0].plot(_floor_displacement_profile(lines, stories, axis), z, label=axis)
        axes[1].plot([max([r['design_drift_ratio'] for r in edge_rows if r['axis']==axis and r['story_number']==groups[i]['storey_number']] or [max(abs(r[s['story_name']+'_drift_'+axis]) for r in lines)]) for i,s in enumerate(stories)] if edge_rows else [max(abs(r[s['story_name']+'_drift_'+axis]) for r in lines) for s in stories],z,label=axis)
    axes[0].set(xlabel='Peak floor displacement (m)',ylabel='Height (m)',title='Independent floor maxima; not a simultaneous shape')
    axes[1].axvline(drift_limit_ratio(limit_state),color='r',ls='--');axes[1].set(xlabel='Drift ratio',title=limit_state+' drift screen')
    for ax in axes:ax.legend();ax.grid(alpha=.2)
    fig.savefig(Path(output)/('Drift_Profile_'+case+'_V132.png'),dpi=160);plt.close(fig)
    return edge_peaks

def launch_response_viewer(parent,folder):
    """Open the response viewer window. [REF docs/source/components/validation/response_checks.py.md (software rule; no external source)]"""
    from OpenSees_Response_Viewer_V134 import launch
    return launch(parent,folder)


def launch_irregularity_legacy(parent,folder):
    """Open the legacy NBC clause 5.4 irregularity review window. [REF docs/source/components/validation/response_checks.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    import tkinter as tk
    from tkinter import ttk,messagebox,filedialog
    folder=Path(folder);win=tk.Toplevel(parent);win.title('NBC 105:2025 clause 5.4 structural irregularity review');win.geometry('1200x700')
    text=tk.Text(win,wrap='word',height=4);text.pack(fill='x');text.insert('end','Geometry/mass are read from the assembled model. Soft-story checks need a static response; weak-story checks need capacities. Torsion, discontinuity and re-entrant geometry require reviewed evidence. Missing input is INCOMPLETE, not regular. Optional reviewed-input JSON can supply explicit capacity and plan checks.');text.configure(state='disabled')
    frame=ttk.Frame(win);frame.pack(fill='both',expand=True);tree=ttk.Treeview(frame,columns=('clause','check','storey','value','threshold','status','note'),show='headings')
    for k in tree['columns']:tree.heading(k,text=k);tree.column(k,width=150,stretch=False)
    sx=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview);sy=ttk.Scrollbar(frame,command=tree.yview);tree.configure(xscrollcommand=sx.set,yscrollcommand=sy.set);sx.pack(side='bottom',fill='x');sy.pack(side='right',fill='y');tree.pack(fill='both',expand=True)
    current={'result':None}
    source_choice=tk.StringVar(value='Geometry / reviewed inputs only')
    source_box=ttk.Combobox(win,textvariable=source_choice,state='readonly',width=130);source_box.pack(fill='x')
    def sources():
        from components.inputs.output_layout import result_roots
        candidates=set()
        for root in result_roots(folder,stages=("ESM",),include_legacy=True):
            candidates.update(root.rglob('Irregularity_*_E0_V132.json'))
        values=['Geometry / reviewed inputs only'] + [
            str(p.relative_to(folder)) for p in sorted(candidates)]
        source_box['values']=values
        if source_choice.get() not in values:source_choice.set(values[0])
    sources()
    def run(review_path=None):
        try:
            data=json.loads((folder/'OpenSees_Complete_Model_Data_V118.json').read_text(encoding='utf-8-sig'));review=json.loads(Path(review_path).read_text(encoding='utf-8-sig')) if review_path else {}
            for rows_key,value_key in [('story_stiffness_rows','story_stiffness_kN_per_m'),('capacity_rows','lateral_strength_kN')]:
                for row in review.get(rows_key,[]):
                    if not math.isfinite(float(row[value_key])) or float(row[value_key])<=0:raise ValueError(rows_key+' requires finite positive values')
                    if not row.get('evidence'):raise ValueError(rows_key+' requires a project evidence reference on each row')
            result=irregularity(data,review.get('story_stiffness_rows'),review.get('capacity_rows'))
            if source_choice.get()!='Geometry / reviewed inputs only':
                selected=folder/source_choice.get();saved=json.loads(selected.read_text(encoding='utf-8-sig'))
                fingerprint=__import__('hashlib').sha256((folder/'OpenSees_Complete_Model_Data_V118.json').read_bytes()).hexdigest()
                if saved.get('model_sha256')!=fingerprint:raise ValueError('Static review has no matching current-model fingerprint. Rerun the centered ESM case using V133 before importing it.')
                result['checks']=[r for r in result['checks'] if r['check'] not in ('Torsion','Extreme torsion') and not r['check'].startswith('Soft story')]
                result['checks'].extend(r for r in saved['checks'] if r['check'] in ('Torsion','Extreme torsion') or r['check'].startswith('Soft story'))
                result['source_static_case']=str(selected)
                result['checks'].append(dict(clause='5.4',check='Other-direction static response coverage',storey='ALL',value=None,threshold=None,status='NOT EVALUATED',note='Selected centered case '+saved.get('response_case','')+'; review the other loading direction and both applicable stiffness states separately.'))
            for item in review.get('plan_and_continuity_checks',[]):
                if not item.get('evidence'):raise ValueError('Reviewed plan/continuity check requires an evidence reference.')
                if item.get('status') not in ('PASS','IRREGULAR','NOT EVALUATED'):raise ValueError('Reviewed status must be PASS, IRREGULAR or NOT EVALUATED')
                result['checks']=[r for r in result['checks'] if r['check']!=item['check']]
                result['checks'].append(item)
            result['overall']='IRREGULAR' if any(r['status']=='IRREGULAR' for r in result['checks']) else 'INCOMPLETE' if any(r['status']=='NOT EVALUATED' for r in result['checks']) else 'NO TRIGGER FOUND'
            for row in tree.get_children():tree.delete(row)
            for row in result['checks']:tree.insert('','end',values=[row.get(k,'') for k in tree['columns']])
            from components.inputs.output_contract import create_case_run
            run_root=create_case_run(folder,"SOFTWARE_DIAGNOSTICS",
                "NBC105_IRREGULARITY_REVIEW_V132",state="AS_CONFIGURED")
            out=run_root/"02_RESULTS"
            current['result']=result
            from OpenSees_Timing_V130 import StageTimer
            timer=StageTimer(out,'Irregularity review export')
            (out/'NBC105_Irregularity_V132.json').write_text(
                json.dumps(result,indent=2),encoding='utf-8')
            write_csv(out/'NBC105_Irregularity_V132.csv',result['checks'])
            timer.finish('completed')
            win.title('NBC 5.4 review: '+result['overall'])
        except Exception as exc:messagebox.showerror('Irregularity input',str(exc),parent=win)
    def load():
        path=filedialog.askopenfilename(parent=win,filetypes=[('Reviewed evidence JSON','*.json')])
        if path:run(path)
    source_box.bind('<<ComboboxSelected>>',lambda event:run())
    ttk.Button(win,text='Refresh from assembled model / saved centered cases',command=lambda:(sources(),run())).pack(anchor='w');ttk.Button(win,text='Load reviewed stiffness/capacity/plan input JSON',command=load).pack(anchor='w');run();return win


def launch_irregularity(parent,folder):
    """Open the irregularity review window. [REF docs/source/components/validation/response_checks.py.md (software rule; no external source)]"""
    from OpenSees_Irregularity_Review_V134 import launch
    return launch(parent,folder)
