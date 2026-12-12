"""Explicit Excel → GUI mapping. Workbook formulas are not evaluated by openpyxl.

Imported data remain attributed project inputs; no import certifies code
compliance or replaces the independent ETABS/OpenSees reconciliation.
"""

__release__ = '134'
from pathlib import Path


def _runtime_repo_root():
    """Actual project root under both direct imports and root exec facades.

    Root compatibility facades execute component source with __file__ still
    naming the facade. Their _component_source points to the real module.
    """
    return Path(globals().get("_component_source", __file__)).resolve().parents[2]
import json
import math
import re

CALCULATOR='NBC105_2025_Seismic_Calculator_ETABS_Direct Interaction - Copy.xlsx'
SCALING='ULTIMATE LOAD  - NEPAL - 3 - BELT TRUSS, OUTRIGGER CAP TRUSS_NBC105_RS_Scaling.xlsx'


SERVICE_SCALING='SERVICE LOAD  - NEPAL - 3 - BELT TRUSS, OUTRIGGER CAP TRUSS_NBC105_RS_Scaling_2.xlsx'

def registered_project_source(export_dir, role, *, missing_lfs='error'):
    """Resolve explicitly registered local sources, checking EDB and file hashes.

    Registry paths stay private. No filename-based model equivalence is inferred.
    Missing registrations return None; changed registered inputs raise ValueError.
    [REF docs/source/components/inputs/project_workbooks.py.md]
    """
    import os
    import hashlib
    def digest(path):
        h = hashlib.sha256()
        with Path(path).open('rb') as stream:
            for block in iter(lambda: stream.read(1048576), b''):
                h.update(block)
        return h.hexdigest()
    from components.inputs.output_layout import export_root_for
    current_export=export_root_for(export_dir)
    locations = [Path(export_dir)/'01_ETABS_EXPORT'/'00_MANIFEST'/'PROJECT_SOURCES.private.json',
                 current_export/'01_ETABS_EXPORT'/'00_MANIFEST'/'PROJECT_SOURCES.private.json',
                 Path(export_dir)/'project_sources.private.json',
                 _runtime_repo_root()/'project_sources.private.json',
                 Path(export_dir)/'excel'/'SOURCE_REGISTRY.json',
                 _runtime_repo_root()/'excel'/'SOURCE_REGISTRY.json']
    # Once a current ETABS export has a canonical source manifest, it
    # becomes the sole source of native-table roles for that export.
    # An absent role must remain absent, not silently fall back to an
    # older bundled workbook with the same broad model name.
    canonical=current_export/'01_ETABS_EXPORT'/'00_MANIFEST'/'PROJECT_SOURCES.private.json'
    if canonical.is_file():
        locations=[canonical]
    elif os.environ.get('OPENSEES_PROJECT_SOURCES'):
        locations.insert(0, Path(os.environ['OPENSEES_PROJECT_SOURCES']))
    current = _source_edb_path(export_dir)
    for registry in locations:
        if not registry.is_file():
            continue
        data = json.loads(registry.read_text(encoding='utf-8-sig'))
        if not current or not Path(current).is_file():
            continue
        if digest(current) != data.get('source_edb_sha256'):
            continue
        entry = data.get('sources', {}).get(role)
        if not entry:
            continue
        path = Path(entry['path'])
        if not path.is_absolute():path=registry.parent/path
        if path.is_file():
            from components.inputs.lfs_workbook_recovery import (
                is_lfs_pointer, recover_lfs_pointer)
            if is_lfs_pointer(path):
                # Conversion skips optional pointers without starting LFS or
                # asking for a private workbook. Explicit verification may recover it.
                if missing_lfs == 'skip':
                    return None
                recovered, reason = recover_lfs_pointer(
                    path, expected_sha256=entry.get('sha256'))
                if not recovered:
                    if missing_lfs != 'error':
                        raise ValueError("Unsupported missing_lfs policy")
                    # Explicit downstream resolver may run after GUI
                    # conversion preflight. Reuse the EDB/SHA-bound picker,
                    # never substitute a guessed or mismatched Excel source.
                    from components.inputs.lfs_workbook_recovery import (
                        select_original_workbook_for_registered_pointer)
                    selected=select_original_workbook_for_registered_pointer(
                        pointer=path,expected_sha256=entry["sha256"],
                        export_dir=export_dir,edb_hash=data["source_edb_sha256"],
                        role=role,status=reason)
                    return str(selected.resolve())
        if not path.is_file() or digest(path) != entry.get('sha256'):
            raise ValueError('Registered source changed or missing: '+role)
        return str(path.resolve())
    return None


def copy_project_workbooks(runtime_dir, export_dir):
    """Copy small calculator inputs to a new export; reference large sources.

    Source workbooks remain read-only. Only the three established calculator/
    scaling names are copied, never the large full-table export or historical
    evidence. A fresh private registry preserves verified absolute references.
    [REF docs/source/components/inputs/project_workbooks.py.md]
    """
    import shutil
    import hashlib
    # Clear-beam rebuild variants are tied to the current source geometry.
    # Copying repository-global October/November ULS/SLS scaling workbooks
    # here would falsely present them as this model's verified input.
    config_file=Path(export_dir)/'OpenSees_Complete_Model_Config_V118.json'
    if config_file.is_file():
        config=json.loads(config_file.read_text(encoding='utf-8-sig'))
        if config.get('require_model_aligned_workbooks') is True:
            # Explicit current-source registration remains supported separately.
            return []
    source=Path(runtime_dir)/'excel'/'source'
    if not source.is_dir():source=Path(runtime_dir)/'Project_Input_Workbooks'
    target=Path(export_dir)/'excel'/'source'
    copied=[]
    for name in (CALCULATOR,SCALING,SERVICE_SCALING):
        path=source/name
        if path.is_file():
            target.mkdir(parents=True,exist_ok=True)
            dest=target/name
            if path.resolve()!=dest.resolve():shutil.copy2(path,dest)
            copied.append(str(dest))
    registry=Path(export_dir)/'project_sources.private.json'
    current=_source_edb_path(export_dir)
    if current and Path(current).is_file() and not registry.exists():
        entries={}
        for role in ('nbc_calculator','nbc_engine','etabs_assignment','etabs_full_table','slab_load_path','etabs_linked_audit'):
            path=registered_project_source(export_dir,role,missing_lfs='skip')
            if path:
                path=Path(path)
                if path.name in (CALCULATOR,SCALING,SERVICE_SCALING) and (target/path.name).is_file():path=target/path.name
                with path.open('rb') as stream:sha=hashlib.file_digest(stream,'sha256').hexdigest()
                entries[role]={'path':str(path.resolve()),'sha256':sha}
        if entries:
            with Path(current).open('rb') as stream:sha=hashlib.file_digest(stream,'sha256').hexdigest()
            registry.write_text(json.dumps({'source_edb_sha256':sha,'sources':entries},indent=2),encoding='utf-8')
    return copied

def _source_edb_path(export_dir):
    folder=Path(export_dir)
    for name in ('OpenSees_Element_Connectivity.json','OpenSees_Section_Assignment_Audit.json'):
        path=folder/name
        if path.is_file():
            value=json.loads(path.read_text(encoding='utf-8-sig')).get('source_edb')
            if value:return str(value)
    return ''


def _portable_source_stem(path):
    """Interpret ETABS .EDB filenames consistently on Windows and Linux CI.

    A Windows source path stored inside a JSON export can otherwise be
    interpreted as one literal filename on Posix, corrupting the ESM
    result-folder name and source-model identity.
    """
    normalized=str(path).replace('\\','/').rstrip('/')
    return Path(normalized).stem


def _model_floor(export_dir,source_edb=''):
    for value in (_portable_source_stem(source_edb),Path(export_dir).name):
        match=re.search(r'(?i)(?:^|[-_\s])(\d{1,2})(?=[-_\s]+(?:BELT\s+TRUSS|OUTRIGGER))',value)
        if match:return match.group(1)
    return ''


def source_limit_state(export_dir):
    """Infer a single model's ULS/SLS identity from its ETABS source filename.

    Returns (state, evidence), with state 'ULS', 'SLS', or None. It does
    not infer stiffness from a successful gravity analysis. Ambiguous and
    unlabelled EDBs require explicit user review rather than silently using
    a case from the wrong stiffness model.

    [REF docs/source/components/inputs/project_workbooks.py.md (software rule; no external source)]
    """
    path=_source_edb_path(export_dir)
    if not path:
        return None,'No source_edb in the ETABS export manifests'
    stem=_portable_source_stem(path).casefold()
    uls=bool(re.search(r'(?<![a-z])(ultimate|uls)(?![a-z])',stem))
    sls=bool(re.search(r'(?<![a-z])(service|sls)(?![a-z])',stem))
    if uls and sls:
        return None,'Ambiguous EDB state contains both ULS/Ultimate and SLS/Service: '+path
    if uls:return 'ULS','Source EDB is labelled Ultimate/ULS: '+path
    if sls:return 'SLS','Source EDB is labelled Service/SLS: '+path
    return None,'Source EDB does not identify Ultimate or Service: '+path


def require_source_state(export_dir,selected_state):
    """Prevent accidental cross-stiffness apples-to-oranges analysis. [REF docs/source/components/inputs/project_workbooks.py.md (software rule; no external source)]"""
    source,note=source_limit_state(export_dir)
    selected=str(selected_state).strip().upper()
    if selected not in ('ULS','SLS'):
        raise ValueError('Select one limit state (ULS or SLS) for a source-matched comparison.')
    if source and selected!=source:
        raise ValueError(f'Selected {selected} conflicts with the source model {source}. '+note)
    return note


def analysis_output_folder(export_dir,limit_state='ULS', *, stage=None):
    """Resolve a source-identifiable case output folder.

    Legacy callers still resolve OpenSees_Analysis_Results. New ESM producers
    explicitly request stage='ESM' and write beneath 03_ESM/RUNS/<state>/<case>.
    Stage selection does not migrate or delete historical result files.

    [REF docs/source/components/inputs/project_workbooks.py.md (software rule; no external source)]
    """
    folder=Path(export_dir)
    source_edb=_source_edb_path(folder)
    stem=_portable_source_stem(source_edb) if source_edb else folder.name
    floor=_model_floor(folder,source_edb)
    state=str(limit_state).strip().upper()
    state='ULS_SLS' if state in ('BOTH','ULS/SLS','ULS_SLS') else state
    if state not in ('ULS','SLS','ULS_SLS'):raise ValueError('limit_state must be ULS, SLS, or Both')
    slug=re.sub(r'[^A-Za-z0-9]+','_',stem).strip('_')[:72].rstrip('_') or 'ETABS_Model'
    floor_label='Floor_'+floor if floor else 'Floor_Unspecified'
    case=f'{state}_{floor_label}_{slug}'
    if stage is None or str(stage).strip().upper() == 'LEGACY':
        return folder/'OpenSees_Analysis_Results'/case
    if str(stage).strip().upper() == 'ESM':
        from components.inputs.output_layout import canonical_stage_folder
        return folder/canonical_stage_folder('ESM')/'RUNS'/state/case
    raise ValueError('analysis_output_folder stage must be ESM or LEGACY')



def esm_case_output_directory(export_dir, limit_state, selected_output=None):
    """[REF docs/source/components/inputs/project_workbooks.py.md]
    Route in-project ESM output choices to the exact model and state owner.

    A selected 02_MODEL folder, generic 03_ESM root, an old ULS run or legacy
    shared-results path must not silently receive newly generated ESM cases.
    An explicit directory outside the export root is preserved unchanged.
    Read-only resolver: no files are moved and no paths created.
    """
    from components.inputs.output_layout import export_root_for
    source = Path(export_dir).expanduser()
    if any(part.is_symlink() for part in (source, *source.parents)):
        raise ValueError("Refusing linked ESM export root")
    root = export_root_for(source)
    candidate = root if selected_output is None or not str(selected_output).strip() else (
        Path(selected_output).expanduser())
    if any(part.is_symlink() for part in (candidate, *candidate.parents)):
        raise ValueError("Refusing linked ESM output selection")
    chosen = candidate.resolve()
    if chosen == root or root in chosen.parents:
        return analysis_output_folder(root, limit_state, stage="ESM").resolve()
    return chosen


def _wall_aw_from_lines(height_m, lines):
    height=float(height_m)
    if not math.isfinite(height) or height<=0:raise ValueError('Seismic height must be finite and positive.')
    aw={'X':0.,'Y':0.};segments=[]
    for (axis,plane,thickness),intervals in lines.items():
        t=float(thickness)
        if axis not in aw:raise ValueError(f'Unsupported wall direction: {axis}')
        if not math.isfinite(t) or t<=0:raise ValueError('Wall thickness must be finite and positive.')
        merged=[]
        for start,end in sorted(intervals):
            start=float(start);end=float(end)
            if not math.isfinite(start) or not math.isfinite(end) or end<=start:
                raise ValueError('Wall segment coordinates must be finite with positive length.')
            if merged and start<=merged[-1][1]+1e-8:
                merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
            else:
                merged.append((start,end))
        for start,end in merged:
            length=end-start
            area=t*length
            # NBC 5.1.2 p.30: Lwi/H should not exceed 0.9. The numeric value is unchanged, but an exceedance is now flagged per segment (never silent).
            ratio_lwi=length/height;contribution=area*(.2+min(ratio_lwi,.9)**2)
            aw[axis]+=contribution
            segments.append(dict(axis=axis,plane_m=plane,start_m=start,end_m=end,
                                 thickness_m=t,wall_length_m=length,
                                 wall_area_m2=area,Aw_contribution_m2=contribution,
                                 lwi_over_h=ratio_lwi,lwi_over_h_limit=.9,lwi_over_h_exceeds_limit=ratio_lwi>.9))
    return aw,segments


def _wall_aw_profile(height_m, first_base_m, first_top_m, patches):
    """Non-approving effective wall-area profile across first-storey slices.

    Do not adopt the highest, lowest or average value when openings change
    the geometry. Each cross-section is diagnostic until wall piers are
    independently grouped and reviewed under the applicable NBC clause.
    """
    base=float(first_base_m);top=float(first_top_m)
    if not (math.isfinite(base) and math.isfinite(top) and top>base):
        raise ValueError("First-storey lower and upper elevations invalid")
    if not patches:raise ValueError("No source first-storey wall patches")
    cuts=sorted({base,top,*(float(p[5]) for p in patches),
                 *(float(p[6]) for p in patches)})
    rows=[];reference_signature=None;all_same=True
    for za,zb in zip(cuts,cuts[1:]):
        if zb-za<=1e-8:continue
        z=(za+zb)/2
        lines={}
        for axis,plane,thickness,start,end,zmin,zmax in patches:
            if zmin<=z+1e-8 and zmax>=z-1e-8:
                lines.setdefault((axis,plane,thickness),[]).append((start,end))
        aw,segments=_wall_aw_from_lines(height_m,lines)
        signature=tuple(sorted((part['axis'],round(part['plane_m'],6),
                  round(part['thickness_m'],6),round(part['start_m'],6),
                  round(part['end_m'],6)) for part in segments))
        if reference_signature is None:reference_signature=signature
        elif signature!=reference_signature:all_same=False
        rows.append(dict(z_bottom_m=za,z_top_m=zb,z_mid_m=z,
                         aw_x_m2=aw['X'],aw_y_m2=aw['Y'],
                         x_segment_count=sum(p['axis']=='X' for p in segments),
                         y_segment_count=sum(p['axis']=='Y' for p in segments),
                         segments=segments))
    if not rows:raise ValueError("No first-storey wall cross-section intervals")
    return dict(uniform_footprint=all_same,rows=rows)


def _continuous_wall_pier_diagnostic(height_m, profile):
    """Intersect actual wall-section intervals at every first-storey z slice.

    A positive result is only a *lower-bound-like geometric diagnostic* for
    continuous projected wall material, not a certified NBC effective Aw.
    It deliberately omits openings, transfer regions and non-axis-aligned
    contributions. Do NOT interpret it as a structural/compliance lower bound.
    Wall segments are matched by source axis, plane and thickness; each
    candidate must exist over the FULL storey height.
    """
    rows=list(profile.get('rows',[]))
    if not rows:
        return {'status':'NO_GEOMETRY','aw_candidate_m2':{'X':None,'Y':None},
                'continuous_segments':[],'warnings':['No first-storey wall slices']}
    def row_segments(row):
        grouped={}
        for seg in row.get('segments',[]):
            key=(seg['axis'],float(seg['plane_m']),float(seg['thickness_m']))
            grouped.setdefault(key,[]).append((float(seg['start_m']),float(seg['end_m'])))
        return grouped
    per_slice=[row_segments(row) for row in rows]
    shared_keys=set(per_slice[0])
    for group in per_slice[1:]:
        shared_keys.intersection_update(group)
    common={}
    for key in sorted(shared_keys):
        intervals=list(per_slice[0][key])
        for group in per_slice[1:]:
            overlap=[]
            for start,end in intervals:
                for a,b in group[key]:
                    low=max(start,a);high=min(end,b)
                    if high-low>1e-8:overlap.append((low,high))
            # Normalize overlap so element discretization cannot double count.
            merged=[]
            for low,high in sorted(overlap):
                if merged and low<=merged[-1][1]+1e-8:
                    merged[-1]=(merged[-1][0],max(merged[-1][1],high))
                else:
                    merged.append((low,high))
            intervals=merged
            if not intervals:break
        if intervals:common[key]=intervals
    from_any=any(group for group in per_slice)
    if not common:
        return dict(status='NO_FULL_HEIGHT_CONTINUOUS_WALL_SEGMENTS',
            aw_candidate_m2={'X':None,'Y':None},continuous_segments=[],
            warnings=['No identical projected wall length extends through every '
                      'first-storey slice. Do not manufacture Aw.'])
    values,segments=_wall_aw_from_lines(height_m,common)
    candidate={axis:(values[axis] if values[axis]>0 else None) for axis in ('X','Y')}
    warnings=['Derived solely from the intersection of wall material at every '
              'first-storey elevation; ignores partial-height spandrels, '
              'perforated wall group action and other physical mechanisms.',
              'GEOMETRIC DIAGNOSTIC ONLY. Not a code-approved NBC 105 Aw or '
              'a physical lower bound on actual seismic demand.']
    if from_any and any(candidate[axis] is None for axis in ('X','Y')):
        warnings.append('At least one direction lacks full-height aligned segments.')
    return dict(status='PROVISIONAL_CONTINUOUS_PIER_DIAGNOSTIC',
        aw_candidate_m2=candidate,continuous_segments=segments,warnings=warnings)


def _wall_aw_from_patches(height_m, first_base_m, first_top_m, patches):
    """Conservatively audit first-storey projected Aw through its full height.

    A partial-height opening may produce different effective wall segments at
    distinct z slices. Combining their 2D projections would count wall
    material that is missing at some elevations. In that case the automatic
    estimate is unsafe; require an independently reviewed effective-wall Aw.
    Each patch has (axis, plane, thickness, start, end, zmin, zmax).
    """
    base=float(first_base_m); top=float(first_top_m)
    if not math.isfinite(base) or not math.isfinite(top) or top<=base:
        raise ValueError("First storey has invalid base/top elevations.")
    if not patches:
        raise ValueError("No first-storey wall patches were found.")
    cuts=sorted({base,top,*(float(p[5]) for p in patches),
                *(float(p[6]) for p in patches)})
    reference_signature=None
    reference_result=None
    for za,zb in zip(cuts,cuts[1:]):
        if zb-za<=1e-8:
            continue
        mid=(za+zb)/2.
        lines={}
        for axis,plane,thickness,start,end,zmin,zmax in patches:
            if zmin<=mid+1e-8 and zmax>=mid-1e-8:
                lines.setdefault((axis,plane,thickness),[]).append((start,end))
        area,segments=_wall_aw_from_lines(height_m,lines)
        signature=tuple(sorted((row["axis"],round(row["plane_m"],6),
                         round(row["thickness_m"],6),round(row["start_m"],6),
                         round(row["end_m"],6)) for row in segments))
        if reference_signature is None:
            reference_signature=signature
            reference_result=(area,segments)
        elif signature!=reference_signature:
            raise ValueError(
                "First-storey wall footprint changes with elevation (possible "
                "partial-height opening or discontinuity); automatic Aw cannot "
                "merge these wall patches. Review effective first-storey wall "
                "areas and openings against ETABS under NBC §5.1.2.")
    if reference_result is None:
        raise ValueError("No first-storey wall height intervals were available.")
    return reference_result

def _same_edb_file_content(source_edb, workbook_edb):
    """Allow path-renamed .EDB copies only with matching on-disk SHA256.

    A matching name after dropping '- Copy' is not evidence of equivalent
    model stiffness, masses or geometry. Never trust that heuristic.
    """
    import hashlib
    left=Path(str(source_edb));right=Path(str(workbook_edb))
    if not (left.is_file() and right.is_file()):return False
    try:
        if left.stat().st_size!=right.stat().st_size:return False
        def digest(path):
            h=hashlib.sha256()
            with path.open('rb') as handle:
                for block in iter(lambda:handle.read(1024*1024),b''):h.update(block)
            return h.digest()
        return digest(left)==digest(right)
    except (OSError,PermissionError):
        return False


def _scaling_summary(ws):
    """Read the legacy or shifted ETABS NBC scaling summary by labelled rows.

    Return (source_edb, fields), with each field mapping to (value, cell).
    This only extracts candidate values; source_workbooks() must still
    prove current-model EDB identity before importing any result.

    Layouts seen in ETABS scripts place the Source EDB field around B4/B5
    and X/Y Aw and adopted periods at B14/C14 or B16/C16. Detect each
    source row by its labels instead of importing header strings as values.
    """
    def clean(v):
        return " ".join(str(v or "").strip().casefold().split())
    def positive(v):
        if isinstance(v,bool):return False
        try:
            n=float(v)
            return math.isfinite(n) and n>0
        except (TypeError,ValueError,OverflowError):
            return False
    def path_value(v):
        v=str(v or "").strip()
        return v if v.lower().endswith(".edb") else ""
    # Fast and bounded even on large workbooks.
    source=""
    rows=list(ws.iter_rows(min_row=1,max_row=48,min_col=1,max_col=10))
    top_rows=rows[:12]
    for row in top_rows:
        for i,cell in enumerate(row):
            label=clean(cell.value)
            if "source edb" in label or "etabs model" in label:
                for neighbor in row[i+1:i+4]:
                    found=path_value(neighbor.value)
                    if found:
                        source=found
                        break
            if source:break
        if source:break
    if not source:
        for row in rows[3:5]:
            source=path_value(row[1].value)
            if source:break
    fields={}
    # Target base shear is a directional reference, not the existing RS
    # response or a fixed E7/E8 pair. The integrated workbook shifted
    # the header by one row. Bind the target column and each axis to the
    # labelled table; ambiguous or unlabelled targets stay unimported.
    # [REF docs/source/components/inputs/project_workbooks.py.md]
    target_headers=[]
    for index,row in enumerate(top_rows):
        labels=[clean(c.value) for c in row]
        axes=[i for i,label in enumerate(labels) if label=="direction"]
        targets=[i for i,label in enumerate(labels)
                 if label in ("target base shear","target base shear (kn)")]
        if len(axes)==len(targets)==1:
            target_headers.append((index,axes[0],targets[0]))
    if len(target_headers)==1:
        index,axis_col,target_col=target_headers[0]
        records={}
        duplicates=set()
        for row in top_rows[index+1:index+3]:
            axis=clean(row[axis_col].value).upper()
            if axis not in ("X","Y"):
                continue
            if axis in records:
                duplicates.add(axis)
            records[axis]=row[target_col]
        for axis,cell in records.items():
            if axis not in duplicates and positive(cell.value):
                fields["reference_base_shear_"+axis]=(cell.value,cell.coordinate)
    # Locate actual X and Y result rows. The value of the leftmost axis
    # label must be exactly X/Y or an explicit Aw-X/Aw-Y label. "X" inside
    # explanatory headers such as "Target Base Shear X" is not accepted.
    axis_rows={}
    for cells in rows[9:]:
        row=cells[:9]
        for i,cell in enumerate(row[:3]):
            v=clean(cell.value).replace("_","-")
            axis=("X" if v in ("x","x-direction","direction x","aw-x","aw x")
                  else "Y" if v in ("y","y-direction","direction y","aw-y","aw y")
                  else None)
            if axis is None:continue
            area=next((c for c in row[i+1:] if positive(c.value)),None)
            if area is None:continue
            # Aw and T occupy adjacent numeric cells in the supplied
            # integrated scaling sheet. Require two valid adjacent inputs.
            j=next((k for k,c in enumerate(row) if c.coordinate==area.coordinate),-1)
            period=next((c for c in row[j+1:] if positive(c.value)),None)
            if period is None:continue
            if axis not in axis_rows:
                axis_rows[axis]=(area,period)
    for axis in ("X","Y"):
        if axis in axis_rows:
            area,period=axis_rows[axis]
            suffix=axis.lower()
            fields["aw"+suffix]=(area.value,area.coordinate)
            fields["workbook_adopted_t"+suffix]=(period.value,period.coordinate)
    # In legacy files the X/Y rows are unlabelled, but the fixed cells
    # genuinely contain numbers. Never accept header strings as values.
    for axis,row in (("X",14),("Y",15)):
        awkey="aw"+axis.lower()
        tkey="workbook_adopted_t"+axis.lower()
        if row>len(rows):continue
        area,period=rows[row-1][1:3]
        if awkey not in fields and positive(area.value):
            fields[awkey]=(area.value,area.coordinate)
            if positive(period.value):
                fields[tkey]=(period.value,period.coordinate)
    return source,fields


def _calculator_sync_summary(wb):
    """Read labelled numeric outputs written by the original ETABS engine.

    These are adopted design periods, never measured modal/Rayleigh periods.
    Read-only; no Excel calculation or formula replacement is performed.
    """
    source='';fields={}
    for name in (wb.sheetnames if hasattr(wb,'sheetnames') else wb):
        if not name.startswith('ETABS_'):
            continue
        for row in wb[name].iter_rows(min_row=1,max_row=12,max_col=2):
            if len(row)>1 and str(row[0].value).strip()=='Source EDB':
                candidate=str(row[1].value or '').strip()
                if source and source!=candidate:
                    raise ValueError('Calculator has conflicting source EDB summaries')
                source=candidate
    if 'ETABS Sync' in wb:
        axis=None
        for row in wb['ETABS Sync'].iter_rows(min_row=18,max_row=60,max_col=2):
            if len(row)<2:continue
            label=str(row[0].value or '').strip()
            if label in ('X DIRECTION','Y DIRECTION'):
                axis=label[0].lower();continue
            if axis is None:continue
            key={'Aw (m²)':'aw'+axis,'Adopted T1 (s)':'workbook_adopted_t'+axis}.get(label)
            if key:
                value=row[1].value
                if isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value) and value>0:
                    fields[key]=(value,'ETABS Sync!'+row[1].coordinate)
    return source,fields


def read_explicit_excel_calculation(workbook_path, export_dir, limit_state):
    """Opt-in direct EXCEL-method values; preserve source EDB discrepancy.

    Unlike source_workbooks(), the requested Excel calculation is *not*
    silently rejected for EDB hashes differing from the current Copy EDB.
    Different/missing source identity stays a visible research-comparison
    restriction, not verified NBC code input. This function NEVER alters
    a workbook, EDB, OpenSees model or existing source selection.

    [REF docs/source/components/inputs/project_workbooks.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    from openpyxl import load_workbook
    from zipfile import BadZipFile
    path=Path(workbook_path).expanduser().resolve()
    if not path.is_file() or path.suffix.lower()!='.xlsx':
        raise ValueError('Select an existing genuine .xlsx NBC calculation workbook.')
    state=str(limit_state).strip().upper()
    if state not in ('ULS','SLS'):
        raise ValueError('Select one model state: Ultimate/ULS or Service/SLS.')
    require_source_state(export_dir,state)
    try:
        wb=load_workbook(path,read_only=True,data_only=True)
    except (BadZipFile,OSError,ValueError) as exc:
        raise ValueError(f'Cannot read Excel workbook {path}: {type(exc).__name__}: {exc}') from exc
    try:
        if 'SCALING SUMMARY' in wb:
            source_sheet='SCALING SUMMARY'
            source,fields=_scaling_summary(wb['SCALING SUMMARY'])
        else:
            source_sheet='ETABS Sync'
            source,fields=_calculator_sync_summary(wb)
    finally:
        wb.close()
    if not source:
        raise ValueError('SCALING SUMMARY is missing its original Source EDB; '
                         'direct Excel reference needs source attribution.')
    name=(path.stem+' '+source).casefold()
    if state=='ULS' and ('service' in name or 'sls' in name) and not (
       'ultimate' in name or 'uls' in name):
        raise ValueError('Refusing a Service/SLS workbook in Ultimate/ULS reference mode.')
    if state=='SLS' and ('ultimate' in name or 'uls' in name) and not (
       'service' in name or 'sls' in name):
        raise ValueError('Refusing an Ultimate/ULS workbook in Service/SLS reference mode.')
    values={};cells={}
    for axis in ('X','Y'):
        key='aw'+axis.lower()
        if key not in fields:
            raise ValueError(f'Excel workbook has no numeric Aw-{axis} for source {source!r}. '
                             'Check the labelled X/Y SCALING SUMMARY rows.')
        raw,cell=fields[key]
        try:area=float(raw)
        except (TypeError,ValueError,OverflowError):area=float('nan')
        if not math.isfinite(area) or area<=0:
            raise ValueError(f'Excel Aw-{axis} in {cell} must be finite and positive.')
        values[key]=area;cells[key]=cell
        tkey='workbook_adopted_t'+axis.lower()
        if tkey in fields:
            raw,cell=fields[tkey]
            try:period=float(raw)
            except (TypeError,ValueError,OverflowError):period=float('nan')
            if math.isfinite(period) and period>0:
                values[tkey]=period;cells[tkey]=cell
    current=_source_edb_path(export_dir)
    # Matching text alone is not evidence of an accessible current ETABS
    # model. The explicit Excel reference can still be viewed in research
    # mode, but it cannot be automatically source-qualified unless the
    # current EDB exists and matches the referenced on-disk EDB bytes.
    same_file_bytes=_same_edb_file_content(current,source)
    same_path=bool(current and
        _portable_source_stem(current).casefold()==_portable_source_stem(source).casefold()
        and str(current).replace('\\','/').casefold()==
            str(source).replace('\\','/').casefold())
    exact=bool(same_path and same_file_bytes)
    identical=bool(not same_path and same_file_bytes)
    status=('SAME_EDB_PATH_REFERENCE' if exact else
            'BYTE_IDENTICAL_EDB_REFERENCE' if identical else
            'DIFFERENT_EDB_RESEARCH_REFERENCE_ONLY')
    # Source XLSX can be very large. Compute provenance without allocating
    # the entire OOXML archive in memory after openpyxl has read its cells.
    # Python 3.12 file_digest consumes the already-open stream in bounded chunks.
    import hashlib
    with path.open('rb') as workbook_stream:
        workbook_sha256=hashlib.file_digest(workbook_stream,'sha256').hexdigest()
    return dict(values=values,cells=cells,source_workbook=str(path),
                source_sheet=source_sheet,workbook_source_edb=source,
                current_export_source_edb=current,source_identity=status,
                limit_state=state,
                code_accepted=False,
                notice=('The Excel values are read directly without recalculating wall '
                        'piers. A different source EDB is a research comparison only; '
                        'wall openings, effective area and code acceptance remain '
                        'unverified until reconciled.'),
                workbook_sha256=workbook_sha256)


def scaling_workbook_diagnostics(root,export_dir,limit_state='ULS'):
    """Review candidates without treating unmatched workbooks as valid data. [REF docs/source/components/inputs/project_workbooks.py.md (software rule; no external source)]"""
    from openpyxl import load_workbook
    from zipfile import BadZipFile
    export_dir=Path(export_dir);root=Path(root)
    selected=export_dir/'NBC105_Workbook_Source.json'
    roots=[export_dir/'excel'/'source',export_dir/'Project_Input_Workbooks',export_dir,
           export_dir.parent/'Project_Input_Workbooks',export_dir.parent,
           root/'excel'/'source',root/'Project_Input_Workbooks',root,
           Path(r'D:/Thesis/Main Python Programs/Excel Sheets')]
    candidates=[]
    if selected.is_file():
        try:
            references=json.loads(selected.read_text(encoding='utf-8-sig'))
            candidates.extend(Path(p) for p in references.get('workbooks',[]))
        except (OSError,ValueError) as exc:
            return ['Saved workbook selection is invalid: '+str(exc)]
    for directory in roots:
        if directory.is_dir():
            candidates.extend(directory.glob('*.xlsx'))
    expected=_source_edb_path(export_dir)
    notes=[]
    for path in dict.fromkeys(candidates):
        if not path.is_file():continue
        try:
            wb=load_workbook(path,read_only=True,data_only=True)
            if 'SCALING SUMMARY' not in wb:
                wb.close();continue
            ws=wb['SCALING SUMMARY']
            source,fields=_scaling_summary(ws)
            awx=fields.get('awx',(None,None))[0]
            awy=fields.get('awy',(None,None))[0]
            wb.close()
            def fmt(value):
                try:
                    num=float(value)
                    return f'{num:.8g}' if math.isfinite(num) and num>0 else 'INVALID '+repr(value)
                except (TypeError,ValueError,OverflowError):
                    return 'INVALID '+repr(value)
            xcell=fields.get('awx',(None,'B14'))[1]
            ycell=fields.get('awy',(None,'B15'))[1]
            notes.append(f'{path}: SCALING SUMMARY!{xcell} Aw-X={fmt(awx)}, {ycell} Aw-Y={fmt(awy)} '
                         f'(fixed or labeled rows), source EDB={source!r}')
            if source and expected and _portable_source_stem(source).casefold()!=_portable_source_stem(expected).casefold():
                identical=_same_edb_file_content(expected,source)
                notes.append(f'{path.name}: B4 source EDB differs from selected model: {source!r}; '+
                             ('files are byte-identical (SHA256 verified)' if identical else
                              'NO verified equality: do not import this workbook as current-model Aw/T.'))
        except (OSError,ValueError,KeyError,BadZipFile) as exc:
            notes.append(f'{path}: INVALID_XLSX_SKIPPED: {type(exc).__name__}: {exc}; '
                         'file must be an actual readable XLSX (OOXML ZIP archive). '
                         'Re-export as .xlsx from Excel or unselect it; original is unchanged.')
    if not candidates:notes.append('No candidate Excel workbooks found. Select the actual NBC calculator and scaling workbook.')
    if not any('SCALING SUMMARY!' in note for note in notes):
        notes.append('No SCALING SUMMARY sheet found in searched/selected workbooks. Check export directory and Excel sources.')
    return notes


def source_workbooks(root, export_dir,limit_state='ULS'):
    """Discover explicit or model-matched current Excel calculation inputs.

    Inputs: project root and ETABS export directory (Path-like), ULS/SLS state.
    Returns: [NBC Calculator workbook Path|None, scaling workbook Path|None].
    The SCALING SUMMARY B4 EDB identity and source floor/state are more
    authoritative than a similar workbook filename. A stored Windows path
    MUST be normalized on Linux CI as well as Windows Spyder. No workbook
    calculations are evaluated: openpyxl reads cached formula values.
    Selecting a workbook is NOT physical validation of wall Aw or periods;
    use the per-cell audit from import_project_inputs and real ETABS checks.
    Read source files only; never modify their values or formula caches.

    [REF docs/source/components/inputs/project_workbooks.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    root=Path(root);export_dir=Path(export_dir)
    cfg_file=export_dir/'OpenSees_Complete_Model_Config_V118.json'
    if cfg_file.is_file():
        cfg=json.loads(cfg_file.read_text(encoding='utf-8-sig'))
        if cfg.get('require_model_aligned_workbooks') is True:
            # Only an explicitly registered CURRENT 12m workbook with exact
            # ETABS source EDB byte identity can supply current-model values.
            # Without registration return no workbook, never the old repo
            # default calculator or ULS/SLS scaling file.
            from components.inputs.model_aligned_reference import verified_reference
            reference=verified_reference(export_dir,state=limit_state)
            if reference is None:
                return [None,None]
            from openpyxl import load_workbook
            candidate=Path(reference['workbook_path'])
            wb=load_workbook(candidate,read_only=True,data_only=True)
            try:
                sheets=set(wb.sheetnames)
            finally:
                wb.close()
            return [
                candidate if 'NBC Calculator' in sheets else None,
                candidate if 'SCALING SUMMARY' in sheets else None]
    state=str(limit_state).strip().upper()
    if state=='BOTH':state='ULS'
    if state not in ('ULS','SLS'):raise ValueError('limit_state must be ULS or SLS')
    # Current projects with a canonical EDB-hash-bound source manifest must
    # NEVER scan legacy repository or neighboring folders for calculator or
    # scaling values. A missing registered role is missing evidence, not
    # permission to pick a similarly named older workbook.
    from components.inputs.output_layout import export_root_for
    manifest=(export_root_for(export_dir)/'01_ETABS_EXPORT'/'00_MANIFEST'/
              'PROJECT_SOURCES.private.json')
    if manifest.is_file():
        from openpyxl import load_workbook
        roles=('nbc_calculator','nbc_scaling_'+state.lower())
        selected=[]
        for role in roles:
            candidate=registered_project_source(export_dir,role)
            if candidate is None:
                selected.append(None)
                continue
            path=Path(candidate)
            book=load_workbook(path,read_only=True,data_only=True)
            try:
                required='NBC Calculator' if role=='nbc_calculator' else 'SCALING SUMMARY'
                if required not in book.sheetnames:
                    raise ValueError('Registered '+role+' lacks '+required+' worksheet')
                if required=='SCALING SUMMARY':
                    source,_=_scaling_summary(book[required])
                    edb=_source_edb_path(export_dir)
                    if not source or not edb or not _same_edb_file_content(edb,source):
                        raise ValueError('Registered scaling workbook EDB is not byte-identical to current source')
            finally:
                book.close()
            selected.append(path)
        return selected
    # ETABS source exports and the legacy scaling workbooks are frequently
    # stored in adjacent folders rather than inside the same export folder.
    # Search a bounded directory set, and validate sheet + B4 model identity
    # before choosing anything. Never recursively search an entire drive.
    search=[export_dir/'excel'/'source',export_dir/'Project_Input_Workbooks',export_dir,
            export_dir.parent/'Project_Input_Workbooks',export_dir.parent,
            root/'excel'/'source',root/'Project_Input_Workbooks',root]
    selected=export_dir/'NBC105_Workbook_Source.json'
    if selected.is_file():
        names=json.loads(selected.read_text(encoding='utf-8-sig'))
        explicit=[Path(p) for p in names.get('workbooks',[]) if Path(p).is_file()]
    else:explicit=[]
    registered=registered_project_source(export_dir,'nbc_calculator')
    if registered:explicit.insert(0,Path(registered))

    candidates=[]
    for directory in search:
        if directory.is_dir():
            candidates.extend(path for path in directory.glob('*.xlsx') if path.is_file())
    candidates=list(dict.fromkeys(explicit+candidates))
    # Explicit choices take priority; do not hide the other workbook type
    # when the user selects only a scaling file or only a calculator.
    expected_source=_source_edb_path(export_dir)
    expected_edb=_portable_source_stem(expected_source).casefold()
    expected_floor=_model_floor(export_dir,expected_source)
    state_tokens=('service','sls') if state=='SLS' else ('ultimate','uls')

    def workbook_info(path):
        try:
            from openpyxl import load_workbook
            wb=load_workbook(path,data_only=True,read_only=True)
            sheets=set(wb.sheetnames)
            source=''
            if 'SCALING SUMMARY' in sheets:
                source=_scaling_summary(wb['SCALING SUMMARY'])[0]
            wb.close()
            return sheets,source
        except (OSError,ValueError,KeyError) as exc:
            return set(),''
        except Exception as exc:
            # openpyxl raises zipfile.BadZipFile (not an OSError or ValueError)
            # for corrupted/misnamed .xlsx. Do not hide unrelated programmer
            # errors or abort geometry extraction: only catch this known type.
            from zipfile import BadZipFile
            if isinstance(exc,BadZipFile):
                return set(),''
            raise

    records=[]
    for path in candidates:
        sheets,source=workbook_info(path)
        if sheets:records.append((path,sheets,source))

    calculator=next((path for path,sheets,_ in records
                     if 'NBC Calculator' in sheets and
                     (path.name==CALCULATOR or path in explicit)),None)
    if calculator is None:
        calculator=next((path for path,sheets,_ in records if 'NBC Calculator' in sheets),None)

    scaling=[record for record in records if 'SCALING SUMMARY' in record[1]]
    def score(record):
        path,_,source=record
        # An explicit stored EDB path for a different building is a hard
        # mismatch even when the scaling workbook has a plausible filename.
        if expected_edb and source and _portable_source_stem(source).casefold()!=expected_edb:
            # Only a binary-identical EDB copy can inherit workbook geometry
            # provenance despite a changed filename. Never drop a 'Copy'
            # suffix and assume source-model equivalence.
            if not _same_edb_file_content(_source_edb_path(export_dir),source):
                return -1
        name=(path.stem+' '+source).casefold()
        has_sls=any(token in name for token in ('service','sls'))
        has_uls=any(token in name for token in ('ultimate','uls'))
        if state=='SLS' and has_uls and not has_sls:
            return -1
        if state=='ULS' and has_sls and not has_uls:
            return -1
        # Match the EDB's floor identifier using the EDB path itself.
        # The source cell often uses Windows backslashes, which are not
        # generic regex word separators on Linux GitHub Actions.
        source_floor=_model_floor(export_dir,source) if source else ''
        filename_floor=_model_floor(export_dir,path.stem)
        actual_floor=source_floor or filename_floor
        if expected_floor and actual_floor and actual_floor != expected_floor:
            return -1
        if expected_floor and not actual_floor:
            return -1
        exact=int(bool(expected_edb) and _portable_source_stem(source).casefold()==expected_edb)
        config_tokens=[token for token in ('belt','truss','outrigger','cap') if token in expected_edb]
        config_matches=sum(token in name for token in config_tokens)
        return (exact*100+config_matches*10+
                int(any(token in path.name.casefold() for token in state_tokens))+
                (50 if path in explicit else 0))

    ranked=sorted(((score(record),record) for record in scaling),key=lambda item:item[0],reverse=True)
    scaling_book=None
    if ranked and ranked[0][0]>=0:
        best=ranked[0][0]
        matches=[record[0] for value,record in ranked if value==best]
        if len(matches)==1:
            scaling_book=matches[0]
        elif explicit:
            scaling_book=next((path for path in explicit if path in matches),None)
    if scaling_book is None:
        default_name=SERVICE_SCALING if state=='SLS' else SCALING
        # Do not bypass the source/floor/limit-state identity check through a
        # hard-coded filename fallback. This previously selected wrong-model
        # ESM Aw and adopted-period reference cells without warning.
        fallback_candidates=[record for record in scaling if record[0].name==default_name]
        valid_fallbacks=[record for record in fallback_candidates if score(record)>=0]
        if len(valid_fallbacks)==1:
            scaling_book=valid_fallbacks[0][0]
    return [calculator,scaling_book]


def import_project_inputs(root, export_dir,limit_state='ULS', *, geometry_only=False,
                          structural_system_row=None):
    """Read source-attributed ESM inputs and optionally audit wall geometry.

    Inputs: ETABS export JSONs + selected or auto-discovered spreadsheets.
    Output: {values, audit, notes}, where audit retains source/sheet/cell and
    geometry terms are separately labeled rather than silently overriding
    workbook Aw. The first story is determined using diaphragm elevations,
    with z-varying wall footprints rejected for automatic Aw computation.
    This screen does not decide physical wall grouping, construction-stage
    seismic base or the actual effective area at openings (NBC §5.1.2).
    Rayleigh cache values are accepted only when model/weight/state/Aw hashes
    and metadata match; ETABS eigenperiods remain references, not Rayleigh T.
    geometry_only skips workbook discovery and cached Rayleigh reads for
    independent model-aligned registration; never use it as a full input audit.
    A declared Table 5-2 row supplies active factors; workbook values and
    cell references remain in the output as historical source evidence.
    Side effects: none on the source ETABS files or Excel workbooks.

    [REF docs/source/components/inputs/project_workbooks.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    from openpyxl import load_workbook
    from zipfile import BadZipFile
    state=str(limit_state).strip().upper()
    if state not in ('ULS','SLS'):raise ValueError('limit_state must be ULS or SLS')
    require_source_state(export_dir,state)
    values={};audit=[];notes=[]
    # Prevent cached Excel labels and formula-error strings (e.g. 'Aw (m²)')
    # from appearing as valid wall indices or periods in the ESM GUI.
    positive_fields={
        'awx','awy','rayleigh_tx','rayleigh_ty','workbook_adopted_tx',
        'workbook_adopted_ty','Z','I','period_factor','rmu','omegau','omegas',
        'reference_base_shear_X','reference_base_shear_Y',
    }
    def put(key,value,path,sheet,cell):
        if value is None or (isinstance(value,str) and value.startswith('=')):return
        if key in positive_fields:
            if isinstance(value, bool):
                notes.append(f'Invalid {key} in {Path(path).name} {sheet}!{cell}: boolean is not a numeric engineering input.')
                return
            try:
                numeric=float(value)
            except (ValueError,TypeError,OverflowError):
                notes.append(f'Invalid {key} in {Path(path).name} {sheet}!{cell}: {value!r}; requires a finite positive number, not a label/formula error.')
                return
            if not math.isfinite(numeric) or numeric<=0:
                notes.append(f'Invalid {key} in {Path(path).name} {sheet}!{cell}: {value!r}; must be finite and positive.')
                return
            value=numeric
        values[key]=value
        audit.append(dict(field=key,value=value,source=str(path),sheet=sheet,cell=cell))
    source_books=[None,None] if geometry_only else source_workbooks(root,export_dir,limit_state)
    if geometry_only:
        notes.append('Geometry-only registration review: workbook and saved Rayleigh imports intentionally excluded.')
    if not geometry_only and source_books[1] is None:
        notes.append('No source-verified SCALING SUMMARY workbook selected. Inspect the labelled Source EDB and X/Y Aw rows (legacy B4/B14/B15 or shifted layout) and the current wall geometry audit. Manual reviewed Aw inputs remain available.')
        notes.extend(scaling_workbook_diagnostics(root,export_dir,limit_state))
    if not geometry_only and source_books[0] is None:
        notes.append('No NBC Calculator workbook selected: review soil, Z, I and any undeclared Table 5-2 factors.')
    # The calculator and scaling roles can refer to the same workbook.
    # Read it once, and never let an incidental scaling-book calculator
    # tab overwrite the independently selected calculator role.
    # [REF docs/source/components/inputs/project_workbooks.py.md]
    for path in dict.fromkeys(source_books):
        if path is None:continue
        try:
            wb=load_workbook(path,data_only=True,read_only=True)
        except (BadZipFile,OSError,ValueError) as exc:
            notes.append(f'{path}: INVALID_XLSX_SKIPPED: {type(exc).__name__}: '
                         f'{exc}. The file was not opened or modified. '
                         'Verify a genuine Excel .xlsx archive, then reselect.')
            continue
        if 'NBC Calculator' in wb and path == source_books[0]:
            ws=wb['NBC Calculator']
            for key,cell in {'soil':'B9','Z':'B10','I':'B11','period_factor':'B15','system_excel':'E10'}.items():put(key,ws[cell].value,path,ws.title,cell)
            system=ws['E10'].value
            if 'NBC Parameters' in wb:
                for row in wb['NBC Parameters'].iter_rows(min_row=16,max_row=36,max_col=4):
                    if row[0].value==system:
                        for key,c in zip(('rmu','omegau','omegas'),row[1:]):put(key,c.value,path,'NBC Parameters',c.coordinate)
            # B16/B17 are ambiguously labelled ETABS/Rayleigh in the workbook.
            # Import neither as Rayleigh without its force/displacement evidence.
            if ws['B16'].value or ws['B17'].value:notes.append('Workbook B16/B17 need a method/source classification; not assigned as Rayleigh periods.')
        # A workbook selected as a calculator can also contain a scaling
        # tab for an unrelated EDB. Only the independently identity-checked
        # scaling source is allowed to provide Aw or adopted T references.
        if 'SCALING SUMMARY' in wb and path == source_books[1]:
            ws=wb['SCALING SUMMARY']
            source,fields=_scaling_summary(ws)
            for key,(value,cell) in fields.items():
                put(key,value,path,ws.title,cell)
            # Retain actionable diagnostics for invalid legacy B14/B15
            # rather than silently omitting nonnumeric Excel error/header
            # strings. A genuinely shifted labelled row supersedes them.
            for key,coord in (('awx','B14'),('awy','B15'),
                              ('workbook_adopted_tx','C14'),
                              ('workbook_adopted_ty','C15')):
                if key not in fields:
                    put(key,ws[coord].value,path,ws.title,coord)
            if source:put('source_edb',source,path,ws.title,'labelled source EDB')
            # Target base-shear references are already imported from the
            # labelled directional table above. Never guess shifted cells.
        wb.close()
    folder=Path(export_dir)
    topology=folder/'OpenSees_Element_Connectivity.json'
    if topology.is_file():
        topo=json.loads(topology.read_text(encoding='utf-8-sig'));xyz=[n['coordinates_m'] for n in topo.get('node_map',[])]
        if xyz:
            values['breadth_X']=max(p[1] for p in xyz)-min(p[1] for p in xyz)
            values['breadth_Y']=max(p[0] for p in xyz)-min(p[0] for p in xyz)
            notes.append('Plan breadth is computed from the selected source geometry; confirm per-floor accidental eccentricity for setbacks.')
            # Recalculate effective wall areas from current first-story
            # geometry. Each continuous segment keeps its own Lwi; openings
            # and physical gaps split segments instead of using gross bay length.
            try:
                from OpenSees_Complete_Export_V118 import _area_property
                assignments=json.loads((folder/'OpenSees_Section_Assignment_Audit.json').read_text(encoding='utf-8-sig'))
                area_rows={str(r.get('etabs_area_object')):r for r in assignments['area_assignments']}
                assembled=folder/'OpenSees_Complete_Model_Data_V118.json'
                shell_thickness={}
                if assembled.is_file():
                    model=json.loads(assembled.read_text(encoding='utf-8-sig'))
                    for shell in model.get('shells',[]):
                        if shell.get('category')=='SHEAR WALL':
                            thickness=shell.get('properties',{}).get('thickness')
                            if thickness is not None:
                                shell_thickness.setdefault(str(shell.get('object')),float(thickness))
                coords={n['opensees_node_tag']:n['coordinates_m'] for n in topo['node_map']}
                base=min(p[2] for p in xyz);roof=max(p[2] for p in xyz);H=roof-base
                levels=sorted({g['master_xyz'][2] for g in topo['rigid_diaphragm_groups'] if g['master_xyz'][2]>base+1e-6})
                if not math.isfinite(H) or H<=0:raise ValueError('Source model has no positive base-to-roof height.')
                if not levels:raise ValueError('No source first-storey diaphragm elevation.')
                first=levels[0];lines={};patches=[]
                for e in topo['elements']:
                    if e['category']!='SHEAR WALL':continue
                    q=[coords[n] for n in e['node_tags']]
                    zmin=min(p[2] for p in q);zmax=max(p[2] for p in q)
                    if zmax<=base+1e-6 or zmin>=first-1e-6:continue
                    if zmin<base-1e-6 or zmax>first+1e-6:
                        raise ValueError('A wall shell crosses the first-storey bounds; review its floor/mesh assignment.')
                    dx=max(p[0] for p in q)-min(p[0] for p in q);dy=max(p[1] for p in q)-min(p[1] for p in q)
                    if dx>1e-6 and dy<1e-6:axis='X';along=0;across=1
                    elif dy>1e-6 and dx<1e-6:axis='Y';along=1;across=0
                    else:raise ValueError('Non-axis-aligned wall: directional projected properties need separate review.')
                    assignment=area_rows.get(str(e['etabs_object']),{})
                    try:
                        thickness=_area_property(assignment,{})['thickness']
                    except (KeyError,TypeError,ValueError):
                        thickness=shell_thickness.get(str(e['etabs_object']))
                        if thickness is None or not math.isfinite(thickness) or thickness<=0:
                            raise ValueError(f"Wall {e['etabs_object']} has no positive thickness in the source audit or assembled shell model.")
                    plane=round(q[0][across],6)
                    start=min(p[along] for p in q);end=max(p[along] for p in q)
                    lines.setdefault((axis,plane,thickness),[]).append((start,end))
                    patches.append((axis,plane,thickness,start,end,zmin,zmax))
                # Retain actual per-elevation sections even if openings
                # prevent adoption of a single effective Aw for ESM.
                profile=_wall_aw_profile(H,base,first,patches)
                values['wall_aw_profile']=profile
                values['wall_aw_height_m']=H
                values['wall_aw_first_base_m']=base
                values['wall_aw_first_top_m']=first
                if not profile['uniform_footprint']:
                    notes.append('First-storey wall slices vary with elevation: '+
                        '; '.join(
                          f"z={r['z_bottom_m']:.3f}..{r['z_top_m']:.3f}m: "
                          f"Aw-X={r['aw_x_m2']:.7g}, Aw-Y={r['aw_y_m2']:.7g} m²"
                          for r in profile['rows'][:12])+
                        '. These are NOT adopted NBC effective Aw values. '
                        'Review openings, wall-pier grouping and actual ULS EDB.')
                grouped=None
                source_edb=_source_edb_path(folder)
                if source_edb and Path(source_edb).is_file():
                    from components.inputs.grouped_wall_aw import verify_thesis_two_12m_wall_geometry
                    try:
                        grouped=verify_thesis_two_12m_wall_geometry(profile,H)
                    except ValueError as exc:
                        notes.append('Reviewed 12 m X wall grouping check did not match this export: '+str(exc))
                    else:
                        for axis in ('X','Y'):
                            key='aw'+axis.lower()
                            if key in values:
                                values['workbook_'+key]=values[key]
                            put(key,grouped['aw_candidate_m2'][axis],topology,
                                'reviewed first-storey wall groups',axis)
                        notes.append('Reviewed 2 × 12 m X and 3 × 6 m Y wall groups match the source export geometry. Workbook Aw remains available for historical comparison.')
                if grouped is None:
                    aw,segments=_wall_aw_from_patches(H,base,first,patches)
                    if not all(v>0 for v in aw.values()):raise ValueError('Both directions need recognized first-story walls.')
                    for axis in ('X','Y'):
                        key='aw'+axis.lower()
                        geometry_key='geometry_aw_'+axis.lower()
                        values[geometry_key]=aw[axis]
                        audit.append(dict(field=geometry_key,value=aw[axis],source=str(topology),
                                          sheet='first-story wall geometry',
                                          cell='Σ Awi·[0.2+min(Lwi/H,0.9)^2], NBC 105:2025 §5.1.2'))
                        if key in values:
                            values['workbook_'+key]=values[key]
                            try:
                                workbook_aw=float(values[key])
                                if not math.isfinite(workbook_aw) or workbook_aw<=0:
                                    notes.append(f'Workbook {key.upper()} must be a finite positive area before use; review the source cell.')
                                elif not math.isclose(workbook_aw,aw[axis],rel_tol=1e-6,abs_tol=1e-9):
                                    notes.append(f'Workbook {key.upper()} ({workbook_aw:g} m²) differs from the independent exported-geometry estimate ({aw[axis]:g} m²). The reviewed workbook input is preserved; reconcile wall grouping, openings, and Lwi before adopting either value.')
                            except (TypeError,ValueError):
                                notes.append(f'Workbook {key.upper()} is not numeric; review the source cell before period calculations.')
                        else:
                            # User's Excel NBC Calculator is the authoritative
                            # calculation path for effective Aw (including openings).
                            # Geometry-based shell slices are only diagnostics:
                            # never silently substitute them for a workbook result.
                            notes.append(
                                f'No source-verified Excel {key.upper()} was imported. '
                                f'Geometry candidate {aw[axis]:g} m² is diagnostic only; '
                                'select the matching calculation workbook or enter '
                                'an independently reviewed Aw before ESM periods.'
                            )
                    values['wall_geometry_segments']=segments
                    notes.append('The automatic geometry estimate merges shell mesh subdivisions and treats separated wall segments independently; it is an audit/fallback, not an interpretation of how to group perforated walls for NBC Aw. A reviewed workbook Aw is preserved for period calculations. Confirm wall/opening grouping, directional Lwi, and whether seismic height H excludes qualifying basements under NBC 105:2025 §5.1.2.')
            except Exception as exc:
                notes.append('Live wall Aw reconstruction unavailable; imported workbook Aw remains a review input: '+str(exc))
    if geometry_only:
        return dict(values=values,audit=audit,notes=notes)
    expected_factors=None
    if structural_system_row is not None:
        from components.nbc105.clause_05_dynamic_characteristics import table_5_2_system_factors
        adopted=table_5_2_system_factors(structural_system_row)
        source=f"NBC 105:2025 Table 5-2, row {structural_system_row}, printed p. 32"
        expected_factors={}
        for workbook_key,table_key,settings_key in (
                ('rmu','Rmu','r_mu'),('omegau','Omega_u','omega_u'),('omegas','Omega_s','omega_s')):
            value=adopted[table_key]
            if workbook_key in values:
                old=values[workbook_key]
                values['workbook_'+workbook_key]=old
                if not math.isclose(old,value,rel_tol=0,abs_tol=1e-10):
                    notes.append(f"Workbook {workbook_key}={old:g} retained as source evidence. Adopted {value:g} from {source}.")
            for record in audit:
                if record['field']==workbook_key:
                    record['field']='workbook_'+workbook_key
            values[workbook_key]=expected_factors[settings_key]=value
            audit.append(dict(field=workbook_key,value=value,source=source,
                              sheet='Table 5-2',cell=table_key))
        values['structural_system_rows']={'X':structural_system_row,'Y':structural_system_row}
        values['structural_system_basis']=dict(adopted,source=source)
        notes.append(f"Both axes use {adopted['system']} from {source}.")
    read_verified_rayleigh(folder,state,values,audit,notes,
                           expected_system_factors=expected_factors)
    notes.append('Regularity is not inferred from Excel or model symmetry. Confirm NBC §5.4 for the asymmetric building.')
    return dict(values=values,audit=audit,notes=notes)


def read_verified_rayleigh(folder,state,values,audit,notes,*, selected_ledger=None,
                           expected_settings=None,support_case=None,mass_policy=None,
                           expected_system_factors=None):
    """Import the paired directional result against independently selected source inputs.

    [REF docs/source/components/inputs/project_workbooks.py.md]
    """
    folder=Path(folder)
    state=str(state).strip().upper()
    from components.modal.rayleigh import (
        RAYLEIGH_DISPLACEMENT_BASIS, RAYLEIGH_METHOD_VERSION, rayleigh_result_prefix,
        verify_empirical_esm_reference,
    )
    from components.modal.rayleigh_ledger_audit import verify_saved_rayleigh_axis
    ray_folder=analysis_output_folder(folder,state,stage='ESM')
    legacy_ray_folder=analysis_output_folder(folder,state)
    ray=ray_folder/(rayleigh_result_prefix(state)+'.json')
    # Read historical, source-verified evidence without relocating the active
    # legacy files. New runs are written only to the canonical ESM tree.
    if not ray.is_file():
        historical=legacy_ray_folder/(rayleigh_result_prefix(state)+'.json')
        if historical.is_file():
            ray=historical
    if not ray.is_file():
        old_name='NBC105_Rayleigh_Preliminary_V123'+('_SLS' if state=='SLS' else '')+'.json'
        if any((directory/old_name).is_file() for directory in
               (ray_folder,legacy_ray_folder,folder/'OpenSees_Analysis_Results')):
            notes.append(f'Archived {state} Rayleigh report used retained-node displacements. Rerun the preliminary analysis to refresh the periods.')
        legacy_name='NBC105_Rayleigh_Preliminary_V126'+('_SLS' if state=='SLS' else '')+'.json'
        if (ray_folder/legacy_name).is_file() or (legacy_ray_folder/legacy_name).is_file():
            notes.append(f'Archived {state} Rayleigh uses the legacy 1% load reference. Rerun to generate the amplified empirical ESM seed.')
    data=folder/'OpenSees_Complete_Model_Data_V118.json'
    if ray.is_file() and data.is_file():
        from components.shared.file_hashing import sha256_file
        result=json.loads(ray.read_text(encoding='utf-8-sig'))
        recorded_settings=result.get('empirical_esm_settings')
        factor_match=(expected_system_factors is None or
                      (isinstance(recorded_settings,dict) and
                       all(recorded_settings.get(key)==value
                           for key,value in expected_system_factors.items())))
        ledger=folder/'NBC105_ESM_Story_Weights_Assembled_V118.csv'
        config=folder/'OpenSees_Complete_Model_Config_V118.json'
        valid=(config.is_file()
               and result.get('model_config_sha256')==sha256_file(config)
               and result.get('method_version')==RAYLEIGH_METHOD_VERSION
               and result.get('displacement_basis')==RAYLEIGH_DISPLACEMENT_BASIS
               and result.get('limit_state')==state
               and result.get('model_sha256')==sha256_file(data)
               and ledger.is_file()
               and result.get('story_weights_sha256')==sha256_file(ledger)
               and (selected_ledger is None or (selected_ledger.is_file()
                    and result.get('story_weights_sha256')==sha256_file(selected_ledger)))
               and (expected_settings is None or result.get('empirical_esm_settings')==expected_settings)
               and factor_match
               and (support_case is None or result.get('support_case')==support_case)
               # Older V127 results did not record this field. Only the default
               # GUI policy is eligible to load legacy evidence.
               and (mass_policy is None or result.get('seismic_mass_policy','SOURCE_DISTRIBUTED')==mass_policy))
        if valid:
            import csv
            with ledger.open(encoding='utf-8-sig', newline='') as stream:
                source_rows=list(csv.DictReader(stream))
            for axis in ('X','Y'):
                axis_result=result.get(axis,{})
                period=axis_result.get('period_s')
                try:
                    aw=float(values.get('aw'+axis.lower()))
                except (TypeError,ValueError,OverflowError):
                    valid=False
                    break
                if (not isinstance(period,(int,float)) or isinstance(period,bool)
                        or not math.isfinite(period) or period<=0
                        or not isinstance(axis_result.get('Aw_m2'),(int,float))
                        or isinstance(axis_result.get('Aw_m2'),bool)
                        or not math.isfinite(axis_result['Aw_m2']) or axis_result['Aw_m2']<=0
                        or not math.isclose(axis_result['Aw_m2'],aw,rel_tol=1e-8,abs_tol=1e-9)):
                    valid=False
                    break
                try:
                    # The status string alone is not proof. Reconstruct the
                    # period, force work, floor-translation and reaction audit.
                    proof=verify_saved_rayleigh_axis(axis_result)
                    verify_empirical_esm_reference(result,axis,source_rows=source_rows)
                    if not math.isclose(proof['period_s'],period,rel_tol=1e-8):
                        valid=False
                except (ValueError,TypeError,KeyError,OverflowError):
                    valid=False
                if not valid:
                    break
            if valid:
                for axis in ('X','Y'):
                    key='rayleigh_t'+axis.lower()
                    values[key]=result[axis]['period_s']
                    audit.append(dict(field=key,value=values[key],source=str(ray),sheet=axis,cell='period_s'))
                values['rayleigh_empirical_reference'] = {
                    'settings':result['empirical_esm_settings'],
                    'story_weights_sha256':result['story_weights_sha256'],
                    'support_case':result.get('support_case'),
                    'seismic_mass_policy':result.get('seismic_mass_policy'),
                    **{axis:{
                        **result[axis]['empirical_esm_reference'],
                        'Aw_m2':result[axis]['Aw_m2'],
                        'rayleigh_period_s':result[axis]['period_s'],
                    } for axis in ('X','Y')},
                }
        if valid:
            return True
        else:
            if not factor_match:
                notes.append(f'Saved {state} Rayleigh seed factors differ from the adopted NBC Table 5-2 row. Rerun the preliminary analysis.')
            notes.append(f'Saved {state} Rayleigh results are stale, incomplete, or inconsistent with the current model, seismic weights, or wall Aw; rerun the preliminary analysis.')
            saved_g=result.get('gravity_acceleration_m_s2')
            from components.nbc105.constants import GRAVITY_M_S2,SUPERSEDED_GRAVITY_M_S2
            if (isinstance(saved_g,(int,float)) and not isinstance(saved_g,bool) and math.isfinite(saved_g)
                    and not math.isclose(saved_g,GRAVITY_M_S2,rel_tol=1e-8)):
                notes.append(f'Saved {state} Rayleigh results were recorded with g={saved_g:g} m/s^2; this release uses g={GRAVITY_M_S2:g} m/s^2 (NBC 105:2025 printed p. 7; the superseded 2026-11-21 value was {SUPERSEDED_GRAVITY_M_S2:g}), so results saved with any other g are rejected on import and the Rayleigh analysis must be re-run.')
    return False


def populate(gui, root, folder):
    """Populate project input fields from the discovered source workbooks. [REF docs/source/components/inputs/project_workbooks.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    state=getattr(gui,'ls',getattr(gui,'limit_state',getattr(gui,'state',None)))
    state=state.get() if state is not None else 'ULS'
    import_state='ULS' if str(state).strip().upper()=='BOTH' else state
    from components.nbc105.clause_05_dynamic_characteristics import (
        RC_DUAL_SHEAR_WALL_LABEL, RC_DUAL_SHEAR_WALL_ROW)
    data=import_project_inputs(root,folder,import_state,
                               structural_system_row=RC_DUAL_SHEAR_WALL_ROW);v=data['values']
    if str(state).strip().upper()=='BOTH':
        data['notes'].append('Both ULS and SLS selected; shared project/workbook inputs are sourced from the ULS case. State-specific Rayleigh results remain separate.')
    for key in ('soil','Z','I','awx','awy','rmu','omegau','omegas','period_factor','rayleigh_tx','rayleigh_ty'):
        var=getattr(gui,key,None)
        if var is not None and key in v:var.set(str(v[key]))
    # The project's explicitly stated location, not a municipality inferred
    # from a filename or an unverified zoning lookup.
    if hasattr(gui,'location') and not gui.location.get():gui.location.set('Kirtipur')
    if hasattr(gui,'system'):gui.system.set(RC_DUAL_SHEAR_WALL_LABEL)
    for target,source in [('aw_x','awx'),('aw_y','awy'),('tr_x','rayleigh_tx'),('tr_y','rayleigh_ty')]:
        if hasattr(gui,target) and source in v:getattr(gui,target).set(str(v[source]))
    if hasattr(gui,'bdim'):
        gui.bdim.set(str(v.get('breadth_'+gui.direction.get(),'')))
    gui.project_input_audit=data
    return data


def connect_etabs():
    """Use CSI Helper attachment first; tolerate ROT registration differences. [REF docs/source/components/inputs/project_workbooks.py.md (software rule; no external source)]"""
    import comtypes.client
    errors=[]
    try:
        helper=comtypes.client.CreateObject('ETABSv1.Helper')
        try:
            from comtypes.gen import ETABSv1
            helper=helper.QueryInterface(ETABSv1.cHelper)
        except ImportError:pass
        etabs=helper.GetObject('CSI.ETABS.API.ETABSObject')
        if etabs is not None:return etabs
    except Exception as exc:errors.append(str(exc))
    try:return comtypes.client.GetActiveObject('CSI.ETABS.API.ETABSObject')
    except Exception as exc:raise RuntimeError('ETABS attachment failed. Use the same Windows account and elevation for ETABS and Python. Cached workbook inputs remain available. '+str(exc)+'; '+ '; '.join(errors)) from exc
