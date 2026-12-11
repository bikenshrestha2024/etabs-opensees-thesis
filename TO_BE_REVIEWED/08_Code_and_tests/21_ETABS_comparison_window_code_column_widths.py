"""ETABS/OpenSees comparison contract: explicit units, cases and result bases."""
from pathlib import Path
import csv,json,math,time
from components.shared.timing import operation_timing
FIELDS=['method','limit_state','case','axis','location','metric','unit','basis']
_NATIVE_FIELDS=FIELDS+['value','source_file','etabs_source_case','etabs_step_type',
                       'etabs_step_number','etabs_gravity_case','etabs_displacement_basis',
                       'support_case','seismic_mass_policy']
GUIDE='Export ETABS tables for the SAME model, mass source, effective stiffness, diaphragm, restraints, gravity/P-Delta, modes, damping, spectrum units, eccentricity and combinations. Normalize rows to this template. Modes must be paired by shape/participation, not only mode number. MRSM CQC envelopes are not signed simultaneous actions. No reinforcement-demand engine is claimed.'
_COMPARISON_FOLDER='ETABS_Comparison_V148'
_DERIVED_FOLDERS={'review_snapshots','06_review','07_export_zip'}
_DERIVED_PREFIXES=('seismic_review_packages','esm_validation_evidence_',
    'gravity_evidence_upload','gravity_etabs_opensees_evidence','organized_results',
    _COMPARISON_FOLDER.casefold())


def _derived_folder(name):
    name=name.casefold()
    return name in _DERIVED_FOLDERS or name.startswith(_DERIVED_PREFIXES)


def _selected_case_run(export, location):
    from components.inputs.export_mirror import is_linked_path
    from components.inputs.output_contract import STATE_RUN_ID, inspect_case_manifest
    from components.inputs.output_layout import STAGE_FOLDERS

    if not location.is_relative_to(export):
        return None
    parts = location.relative_to(export).parts
    if len(parts) < 4 or parts[0] not in STAGE_FOLDERS.values() or parts[1] != 'RUNS':
        return None
    problems = []
    # Probe only the documented STATE_RUN and CASE_RUN depths.
    for depth in (4, 5):
        if len(parts) < depth:
            continue
        candidate = export.joinpath(*parts[:depth])
        source = candidate / '00_INPUT_SOURCE'
        manifest = source / 'CASE_MANIFEST.json'
        if is_linked_path(source) or is_linked_path(manifest) or manifest.exists():
            report = inspect_case_manifest(candidate, expected_stage=parts[0])
            if report['valid']:
                return candidate, report
            problems.extend(report['issues'])
    if not problems and STATE_RUN_ID.fullmatch(parts[3]):
        problems.append('MISSING_CASE_MANIFEST')
    if problems:
        raise ValueError('Invalid selected comparison run: ' + ', '.join(problems))
    return None


def _comparison_destinations(source_folder, results_root):
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_layout import export_root_for, stage_review_owner
    export=export_root_for(require_unlinked_export_path(source_folder))
    selected=results_root if results_root is not None else export
    location=require_unlinked_export_path(selected).resolve()
    owner=stage_review_owner(source_folder,selected,'ETABS_COMPARISONS')
    if owner!=location and location!=export and location.is_relative_to(export):
        parts=location.relative_to(export).parts
        run_parts=parts[2:] if len(parts)>2 and parts[1]=='RUNS' else parts[1:]
        previous=owner.joinpath('RUNS',parts[0],*run_parts)
        selected_run=_selected_case_run(export,location)
        if selected_run:
            run,_=selected_run
            canonical=owner/'RUNS'/parts[0]/run.relative_to(export/parts[0]/'RUNS')
            return canonical,(previous,canonical/'02_RESULTS')
        return previous,()
    return owner/_COMPARISON_FOLDER,()


def _comparison_output(source_folder, results_root):
    return _comparison_destinations(source_folder, results_root)[0]


def _bound_source_edb(source_folder):
    """Select the exported source, checking the recorded EDB hash when available."""
    from components.inputs.project_workbooks import _source_edb_path
    from components.validation.etabs_direct_api import fingerprint
    folder=Path(source_folder)
    declared=_source_edb_path(folder)
    context=folder/'00_SOURCE_MANIFEST'/'PROJECT_CONTEXT.json'
    expected=None
    if context.is_file():
        record=json.loads(context.read_text(encoding='utf-8-sig'))
        if not isinstance(record,dict):
            raise ValueError('Original ETABS source project context is malformed.')
        context_path=record.get('source_edb')
        if declared and context_path and Path(declared).resolve()!=Path(context_path).resolve():
            raise ValueError('ETABS source path differs between topology and project context.')
        declared=declared or context_path
        expected=record.get('source_edb_sha256')
        if not isinstance(expected,str) or len(expected)!=64:
            raise ValueError('Original ETABS source SHA is missing from project context.')
    if not declared:
        raise FileNotFoundError('Original source EDB is missing from the export manifests.')
    edb=Path(declared).expanduser().resolve()
    if edb.suffix.casefold()!='.edb' or not edb.is_file():
        raise FileNotFoundError('Original source EDB is unavailable: '+str(edb))
    if expected is not None and expected!=fingerprint(edb):
        raise ValueError('Original source EDB SHA differs from the project export: '+str(edb))
    return edb

def source_execution_identity(document, expected_support_case='PHYSICAL_32',
                              expected_mass_policy='SOURCE_DISTRIBUTED'):
    """Assess MRSM execution configuration separately from geometric model SHA.

    [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]
    Older V132 records include the model SHA but omit the executed 32/76/97
    restraint profile and actual seismic mass operator. Never infer those
    from model filename, JSON case name, or matching base shear.
    """
    if not isinstance(document,dict):
        return 'MISSING_EXECUTED_SUPPORT_OR_MASS_POLICY'
    support=document.get('support_case')
    mass=document.get('seismic_mass_policy')
    if not support or not mass:
        return 'MISSING_EXECUTED_SUPPORT_OR_MASS_POLICY'
    if support!=expected_support_case:
        return ('DIAGNOSTIC_SUPPORT_CASE_NOT_PRIMARY_32'
                if expected_support_case=='PHYSICAL_32' and support in ('SOURCE_76','WALL_BASE_97')
                else 'MISMATCHED_SELECTED_SUPPORT_CASE')
    if mass!=expected_mass_policy:
        return 'MISMATCHED_SELECTED_MASS_OPERATOR'
    evidence=document.get('support_case_evidence') or {}
    if evidence.get('status')!='MATCHED_SELECTED_CASE_NOT_NATIVE_EQUIVALENT':
        return 'MISSING_ACTUAL_RUNTIME_SUPPORT_VERIFICATION'
    return 'SOURCE_IDENTIFIED_NOT_NATIVE_ETABS_APPROVED'


def _esm_execution_identity(folder, proof, model_sha, state, case, axis,
                            expected_support_case, expected_mass_policy):
    """Use the completed ESM case's calculation, response and support ledger.

    [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]
    A saved 76-restraint diagnostic must not populate a 32-support comparison.
    """
    if (axis not in ('X','Y') or not isinstance(case,str) or '/' in case or '\\' in case or
        not case.startswith(state+'_'+axis) or any(proof.get(key)!=value for key,value in {
            'model_sha256':model_sha,'limit_state':state,'response_case':case,
            'axis':axis,'gravity_baseline_subtracted':True}.items())):
        return 'MISSING_ESM_RESPONSE_BASIS'
    meta=folder/f'NBC105_ESM_OpenSees_Response_META_{case}.json'
    calc=folder/f'NBC105_ESM_Calculation_{case}_V111.json'
    support_csv=folder/f'NBC105_ESM_Support_Reactions_{case}.csv'
    timing=folder/f'NBC105_ESM_Case_Timings_{case}.json'
    try:
        settings=json.loads(calc.read_text(encoding='utf-8-sig'))
        if (settings.get('direction_case')!=case or settings.get('limit_state')!=state or
                (meta.is_file() and calc.stat().st_mtime_ns>meta.stat().st_mtime_ns)):
            return 'STALE_OR_MISMATCHED_ESM_INPUTS'
        support=settings.get('support_case')
        mass=settings.get('seismic_mass_policy')
        if timing.is_file():
            executed=json.loads(timing.read_text(encoding='utf-8-sig'))
            if any(executed.get(key)!=value for key,value in {
                    'schema':'esm-case-timing-v1','model_sha256':model_sha,
                    'limit_state':state,'response_case':case,'axis':axis,
                    'support_case':support,'seismic_mass_policy':mass}.items()):
                return 'MISMATCHED_ESM_EXECUTION_EVIDENCE'
        with support_csv.open(encoding='utf-8-sig',newline='') as stream:
            tags=[int(row['node_tag']) for row in csv.DictReader(stream)]
        count={'PHYSICAL_32':32,'SOURCE_76':76,'WALL_BASE_97':97}.get(support)
        if count is None or len(tags)!=count or len(set(tags))!=count:
            return 'MISSING_OR_MISMATCHED_ESM_SUPPORT_TAGS'
        if support=='PHYSICAL_32':
            from components.gravity.etabs_reaction_support_filter import PROJECT_PRIMARY_32
            if set(tags)!={int(tag) for tag in PROJECT_PRIMARY_32}:
                return 'MISSING_OR_MISMATCHED_ESM_SUPPORT_TAGS'
        verified_runtime={'support_case':support,'seismic_mass_policy':mass if timing.is_file() else None,
            'support_case_evidence':{'status':'MATCHED_SELECTED_CASE_NOT_NATIVE_EQUIVALENT'}}
        if support!=expected_support_case:
            # Support reactions identify the diagnostic profile even on older runs.
            return ('DIAGNOSTIC_SUPPORT_CASE_NOT_PRIMARY_32' if expected_support_case=='PHYSICAL_32'
                    else 'MISMATCHED_SELECTED_SUPPORT_CASE')
        return source_execution_identity(verified_runtime,expected_support_case,expected_mass_policy)
    except (OSError,ValueError,TypeError,AttributeError,KeyError):
        return 'MISSING_ESM_EXECUTED_SUPPORT_OR_MASS_EVIDENCE'


def _modal_comparison_source(folder, root, selected_modal, state, model_sha,
                             support_case, mass_policy, issues):
    from components.inputs.analysis_autofill import matching_modal_reference
    from components.inputs.export_mirror import is_linked_path
    from components.inputs.project_workbooks import analysis_output_folder

    filename = 'NBC105_Modal_V111.json'
    if selected_modal:
        result = root / filename
        if is_linked_path(result) or not result.is_file():
            issues.append(str(result) + ': missing or linked selected modal result')
            return None, True
        return result, True

    for parent in (analysis_output_folder(folder, state), root):
        legacy = parent / ('Modal_' + state) / filename
        if legacy.is_file() and not any(_derived_folder(part) for part in legacy.parts):
            return legacy, False
    return matching_modal_reference(folder, state, model_sha, support_case=support_case,
                                    seismic_mass_policy=mass_policy), True


def collect(folder, issues=None, *, results_root=None, expected_support_case='PHYSICAL_32', expected_mass_policy='SOURCE_DISTRIBUTED'):
    """Collect ONLY current-model, source-state-matched result evidence.

    Historical model outputs without a model hash remain on disk but are not
    silently imported. A result with a different hash is excluded. Separate
    model and limit-state identity is more important than a filename match.
    A selected manifested run supplies only its own completed stage results.

    [REF docs/source/components/validation/etabs_comparison.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    import os
    from fnmatch import fnmatch
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_layout import export_root_for, result_roots
    from components.inputs.project_workbooks import (
        analysis_output_folder, source_limit_state)
    from components.validation.etabs_direct_api import fingerprint
    folder=Path(folder)
    root=(require_unlinked_export_path(results_root).resolve() if results_root is not None
          else folder/'OpenSees_Analysis_Results')
    run = _selected_case_run(export_root_for(folder), root) if results_root is not None else None
    selected_stage = run[1]['stage'] if run else None
    if run:
        root = require_unlinked_export_path(run[0] / '02_RESULTS')
    rows={}
    ambiguous=set()
    issues=[] if issues is None else issues
    model=folder/'OpenSees_Complete_Model_Data_V118.json'
    if not model.is_file():
        raise FileNotFoundError('Cannot compare saved results without current assembled model: '+str(model))
    expected=fingerprint(model)
    selected_state,state_note=source_limit_state(folder)
    if selected_state is None:
        raise ValueError('Cannot prove one-model/one-state ETABS comparison: '+state_note)
    if run:
        case, manifest = run
        if manifest['solver_status'] != 'COMPLETED_SOLVER_ONLY':
            issues.append(f'{case}: selected comparison run requires COMPLETED_SOLVER_ONLY')
            return []
        if manifest['state'] != selected_state or manifest.get('model_sha256') not in (None, expected):
            issues.append(f'{case}: selected comparison state or assembled model SHA mismatch')
            return []
        if selected_stage not in ('03_ESM', '04_MODAL', '05_MRSM'):
            issues.append(f'{case}: no normalized comparison reader for selected stage {selected_stage}')
            return []
    # Only project and legacy selections browse neighboring result roots.
    scan_roots = [root]
    candidates=() if run else (
        *result_roots(folder, stages=('GRAVITY','ESM','MODAL','MRSM',
                                      'LTHA','NLTHA'), include_legacy=True),
        analysis_output_folder(folder, selected_state, stage='ESM'),
        analysis_output_folder(folder, selected_state),
        folder / 'OpenSees_Analysis_Results',
    )
    for candidate in candidates:
        candidate = Path(candidate).resolve()
        if candidate.is_dir() and candidate not in scan_roots:
            scan_roots.append(candidate)
    def scan(pattern, *, stage):
        if selected_stage is not None and selected_stage != stage:
            return
        selected_esm=(results_root is not None and stage == '03_ESM' and
                      any(root.glob('NBC105_ESM_OpenSees_Response_*.json')))
        bases=[root] if selected_esm else scan_roots
        seen = set()
        for base in bases:
            if not base.is_dir() or any(_derived_folder(part) for part in base.parts):
                continue
            resolved_base=base.resolve()
            for directory, subdirs, files in os.walk(base):
                subdirs[:]=sorted(name for name in subdirs if not _derived_folder(name))
                for name in sorted(files):
                    if not fnmatch(name,pattern):
                        continue
                    path=Path(directory)/name
                    resolved=path.resolve()
                    if resolved.is_relative_to(resolved_base) and resolved not in seen:
                        seen.add(resolved)
                        yield path
    artifacts=set()
    def already_collected(path, *sidecars):
        identity=(path.name,fingerprint(path),*(fingerprint(file) for file in sidecars))
        if identity in artifacts:
            return True
        artifacts.add(identity)
        return False
    def add(method,state,case,axis,loc,metric,unit,basis,value,file,execution_status=None):
        """Append one normalised OpenSees response row when ``value`` is finite.

        Args:
            method: MODAL, MRSM or ESM.
            state: Limit state (ULS or SLS).
            case: Result case name.
            axis: X, Y or empty.
            loc: Mode, story or point identifier.
            metric: Quantity name (for example base_shear or displacement).
            unit: Unit of ``value`` (s, kN, m, percent or ratio).
            basis: Response-basis label that must match the ETABS row.
            value: Numeric value or None; None and non-finite values add no row.
            file: Source file recorded in ``source_file``.
            execution_status: Optional MRSM execution identity; any value other than
                SOURCE_IDENTIFIED_NOT_NATIVE_ETABS_APPROVED marks the row as
                SOURCE_EXECUTION_NOT_VERIFIED.
        """
        if value is not None and math.isfinite(float(value)):
            row=dict(method=method,limit_state=state,case=case,axis=axis,
                location=str(loc),metric=metric,unit=unit,basis=basis,
                value=float(value),source_file=str(file),
                source_execution_status=execution_status or '',
                status=('SOURCE_EXECUTION_NOT_VERIFIED'
                        if execution_status and execution_status!='SOURCE_IDENTIFIED_NOT_NATIVE_ETABS_APPROVED'
                        else ''))
            if method=='ESM' and execution_status=='SOURCE_IDENTIFIED_NOT_NATIVE_ETABS_APPROVED':
                row.update(support_case=expected_support_case,seismic_mass_policy=expected_mass_policy)
            key=tuple(str(row[field]).strip() for field in FIELDS)
            if key in rows:
                issues.append('AMBIGUOUS_OPENSEES_KEY: '+' | '.join(key)+' from '+
                              rows[key]['source_file']+' and '+str(file))
                ambiguous.add(key)
            else:
                rows[key]=row
    def accepted(document,path,state):
        """Return True when a result document matches the selected limit state and model SHA-256.

        Rejections are appended to ``issues`` and the document is then not imported.

        Args:
            document: Decoded JSON document (expected dict).
            path: Source path used in the issue text.
            state: Limit state recorded in the document.
        Returns:
            True only when ``state`` equals the selected state and ``model_sha256`` equals the
            hash of the current assembled model.
        """
        if state!=selected_state:
            issues.append(str(path)+': rejected opposite-state '+str(state))
            return False
        actual=document.get('model_sha256') if isinstance(document,dict) else None
        if actual!=expected:
            issues.append(str(path)+': missing or mismatched assembled model SHA256; not imported')
            return False
        return True
    state=selected_state
    p, check_execution = None, False
    if selected_stage in (None, '04_MODAL'):
        p, check_execution = _modal_comparison_source(
            folder, root, selected_stage == '04_MODAL', state, expected, expected_support_case,
            expected_mass_policy, issues,
        )
    if p is not None:
        from components.inputs.output_contract import read_saved_modal_result
        try:
            d, _ = read_saved_modal_result(p)
        except (OSError, ValueError) as exc:
            issues.append(str(p) + ': unreadable or malformed modal result: ' + str(exc))
            d = None
        if d is not None and accepted(d,p,d.get('limit_state',None if check_execution else state)):
            execution = None
            if check_execution:
                evidence = d.get('selected_support_case_verification')
                evidence = evidence if isinstance(evidence, dict) else {}
                execution = source_execution_identity({
                    'support_case': evidence.get('selected_profile'),
                    'seismic_mass_policy': d.get('seismic_mass_policy'),
                    'support_case_evidence': evidence,
                }, expected_support_case, expected_mass_policy)
            for r in d.get('rows',[]):
                add('MODAL',state,'MODAL','',r['mode'],'period','s','eigen',r['period_s'],p,execution)
                for axis in ('X','Y'):
                    add('MODAL',state,'MODAL',axis,r['mode'],'individual_mass',
                        'percent','modal_mass',r.get('U'+axis+'_participation_percent'),p,execution)
            for axis in ('X','Y'):
                add('MODAL',state,'MODAL',axis,'ALL','cumulative_mass','percent','modal_mass',
                    d.get('cumulative_U'+axis+'_percent'),p,execution)
    for p in scan('MRSM_Results_V132.json', stage='05_MRSM'):
        if already_collected(p):continue
        document=json.loads(p.read_text(encoding='utf-8-sig'))
        if not isinstance(document,dict):
            issues.append(str(p)+': unexpected MRSM structure')
            continue
        for case,d in document.items():
            if not accepted(d,p,d.get('limit_state')):
                continue
            axis=d['axis']
            execution=source_execution_identity(d,expected_support_case,expected_mass_policy)
            if execution!='SOURCE_IDENTIFIED_NOT_NATIVE_ETABS_APPROVED':
                issues.append(str(p)+': '+case+' '+execution+
                              '; geometrical model SHA alone is not proof of selected '+expected_support_case+
                              ' support / '+expected_mass_policy+' mass.')
            add('MRSM',state,case,axis,'BASE','base_shear','kN',
                'CQC_force_scaled',d.get('scaled_modal_base_shear_kN'),p,execution)
            for r in d['stories']:
                add('MRSM',state,case,axis,r['story_number'],'story_shear',
                    'kN','CQC_force_scaled',r.get('scaled_story_shear_kN'),p,execution)
                # This is a master-node or extrapolated diaphragm response,
                # not a reviewed exact ETABS point/displacement location.
                add('MRSM',state,case,axis,r['story_number'],'displacement',
                    'm','CQC_design_unscaled_by_7_5',r.get('design_displacement_m'),p,execution)
                add('MRSM',state,case,axis,r['story_number'],'drift_ratio',
                    'ratio','CQC_design_unscaled_by_7_5',r.get('design_drift_ratio'),p,execution)
    esm_profiles={}
    for p in scan('NBC105_ESM_OpenSees_Response_*.json', stage='03_ESM'):
        if 'Response_META_' in p.name:continue
        document=json.loads(p.read_text(encoding='utf-8-sig'))
        if isinstance(document,list):
            meta=p.with_name(p.name.replace('OpenSees_Response_',
                                            'OpenSees_Response_META_'))
            if not meta.is_file():
                issues.append(str(p)+': legacy ESM list lacks matching model SHA256 sidecar; not imported')
                continue
            proof=json.loads(meta.read_text(encoding='utf-8-sig'))
            response_proof=(meta,)
            rr=document
        elif isinstance(document,dict):
            proof=document
            response_proof=()
            rr=document.get('rows',document.get('stories',[]))
        else:
            issues.append(str(p)+': non-object/list ESM response')
            continue
        if not accepted(proof,p,proof.get('limit_state')):
            continue
        saved_case=proof.get('response_case',p.stem)
        saved_axis=proof.get('axis','')
        if not isinstance(saved_case,str) or '/' in saved_case or '\\' in saved_case:
            issues.append(str(p)+': invalid saved ESM case identifier')
            continue
        runtime_files=tuple(file for file in (
            p.parent/f'NBC105_ESM_Calculation_{saved_case}_V111.json',
            p.parent/f'NBC105_ESM_Support_Reactions_{saved_case}.csv',
            p.parent/f'NBC105_ESM_Case_Timings_{saved_case}.json',
        ) if file.is_file())
        execution=_esm_execution_identity(p.parent,proof,expected,state,saved_case,
                    saved_axis,expected_support_case,expected_mass_policy)
        esm_profiles[(p.parent,saved_case)]=execution
        if already_collected(p,*response_proof,*runtime_files):continue
        if execution!='SOURCE_IDENTIFIED_NOT_NATIVE_ETABS_APPROVED':
            issues.append(str(p)+': '+saved_case+' '+execution)
        for record in rr:
            # Keep applied cumulative floor force separate from the
            # recovered ETABS story-section shear; they are not identical.
            loc=record.get('story_number')
            if loc is None:
                issues.append(str(p)+': response row without story_number excluded')
                continue
            case=record.get('response_case',saved_case)
            if case!=saved_case:
                issues.append(str(p)+': response row disagrees with the saved case '+saved_case)
                continue
            axis=saved_axis or record.get('direction','')
            add('ESM',state,case,axis,loc,'displacement','m',
                'static_design',record.get('U_design_m'),p,execution)
            add('ESM',state,case,axis,loc,'drift_ratio','ratio',
                'static_design',record.get('design_drift_ratio'),p,execution)
            add('ESM',state,case,axis,loc,'story_shear','kN',
                'applied_floor_force_cumulative_NOT_recovered',
                record.get('story_shear_kN'),p,execution)
    # Optional full-node static displacement comparison. The ETABS point
    # name is the only supported location key; generated mesh nodes without
    # native ETABS counterparts remain in raw CSV, not invented matches.
    for p in scan('NBC105_ESM_All_Node_Displacements_*.csv', stage='03_ESM'):
        with p.open('r',newline='',encoding='utf-8-sig') as f:
            records=list(csv.DictReader(f))
        if not records:continue
        first=records[0]
        if not accepted({'model_sha256':first.get('model_sha256')},
                        p,first.get('limit_state')):
            continue
        case_execution=esm_profiles.get((p.parent,first.get('response_case')),
                                        'MISSING_ESM_RESPONSE_BASIS')
        node_identity=(case_execution,p.name,fingerprint(p))
        if node_identity in artifacts:continue
        artifacts.add(node_identity)
        for record in records:
            if record.get('model_sha256')!=expected or record.get('limit_state')!=state:
                issues.append(str(p)+': mixed model hash or limit state at node '+str(record.get('opensees_node_tag')))
                continue
            point=record.get('etabs_point_name')
            if not point:continue
            case=record.get('response_case','')
            execution=esm_profiles.get((p.parent,case),'MISSING_ESM_RESPONSE_BASIS')
            axis='X' if '_X' in case else 'Y' if '_Y' in case else ''
            if not axis:
                issues.append(str(p)+': missing X/Y direction for node '+str(point))
                continue
            key='du_x_m' if axis=='X' else 'du_y_m'
            design_key='design_du_x_m' if axis=='X' else 'design_du_y_m'
            add('ESM',state,case,axis,point,'displacement','m',
                'static_elastic_increment',record.get(key),p,execution)
            add('ESM',state,case,axis,point,'displacement','m',
                'static_design_increment',record.get(design_key),p,execution)
    return [row for key,row in rows.items() if key not in ambiguous]

def compare(rows, etabs, policy=None):
    """Compare exact normalized response bases with explicit evidence gates. [REF docs/source/components/validation/etabs_comparison.py.md (software rule; no external source)]"""
    from components.validation.etabs_equivalence_report import evaluate
    results=evaluate(rows, etabs, FIELDS, policy)
    configurations={tuple(case.get(field) for field in ('limit_state','case','axis')):
                    (case.get('support_case'),case.get('seismic_mass_policy'))
                    for case in (policy or {}).get('cases',[]) if case.get('method')=='ESM'}
    for row in results:
        identity=row.get('source_execution_status')
        if identity and identity!='SOURCE_IDENTIFIED_NOT_NATIVE_ETABS_APPROVED':
            row['status']='NOT_COMPARABLE'
            row['note']='Executed '+row['method']+' support/mass or response basis requires review: '+identity+'. '+row.get('note','')
            if row['method']=='ESM':
                row['etabs_value']=None
                row['difference']=None
            row['percent_difference']=None
        elif row['method']=='ESM' and row.get('etabs_value') is not None and row.get('value') is not None:
            config=configurations.get(tuple(row[field] for field in ('limit_state','case','axis')))
            if (config is None or config!=(row.get('support_case'),row.get('seismic_mass_policy')) or
                    row['basis']!='static_elastic_increment'):
                row.update(status='NOT_COMPARABLE',etabs_value=None,difference=None,percent_difference=None,
                           note='ESM needs a reviewed native signed elastic point mapping with matching support and mass.')
    return results


# Wide enough for the longest status/identity strings (screenshot 2026-12-10 showed
# ETABS_DATA_NOT_LOADE and SOURCE_IDENTIFIED_NOT_ cut off at 125 px).
_COLUMN_WIDTHS={'status':210,'source_execution_status':330,'basis':250,'note':420}


def comparison_display_rows(rows, *, native_loaded):
    """[REF docs/source/components/validation/etabs_comparison.py.md]
    Explain absent native ETABS evidence in the GUI without synthesizing values.

    This changes presentation only. Comparison CSV and engineering eligibility
    retain the original normalized, source-bound calculations.
    """
    display=[]
    for original in rows:
        item=dict(original)
        if (not native_loaded and item.get("etabs_value") is None
                and not item.get("status")):
            item["etabs_value"]=None
            item["percent_difference"]=None
            item["status"]="ETABS_DATA_NOT_LOADED"
            item["note"]=(
                "No native ETABS comparison dataset loaded. Use Direct ETABS API "
                "with reviewed same-EDB case/story mapping; raw reaction preview "
                "is not a verified CQC comparison."
            )
        display.append(item)
    return display


def save(folder,etabs_path=None,etabs_rows=None,policy=None,*,results_root=None, expected_support_case='PHYSICAL_32', expected_mass_policy='SOURCE_DISTRIBUTED'):
    """Export source-normalized CSV and Excel comparisons.

    Existing CSV users remain supported. Direct ETABS API results are passed
    as etabs_rows and never require hand-editing a normalized input CSV.
    Programmatic confidence is limited to software checks; comparability
    is gated by the explicitly approved policy, not assumed.

    [REF docs/source/components/validation/etabs_comparison.py.md (software rule; no external source)]
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import refuse_source_overwrite
    from components.validation.etabs_equivalence_report import COMPARISON_WORKBOOK_NAME, export_excel

    start=time.perf_counter();folder=Path(folder)
    out=require_unlinked_export_path(_comparison_output(folder,results_root))
    if etabs_rows is not None and etabs_path:
        raise ValueError('Choose either direct API rows or an imported CSV, not both.')
    direct = etabs_rows is not None
    native_source = etabs_path
    if direct:
        native_source = require_unlinked_export_path(
            _comparison_output(folder, None) / 'ETABS_API_Normalized.csv')
    template = out / 'ETABS_Normalized_Input.csv'
    report_names = ('Comparison_Source_Exclusions.json', 'OpenSees_Normalized.csv', 'Comparison.csv',
                    'Comparison_Guide.txt', 'Comparison_Execution_Profile.json', 'run.json')
    if direct or etabs_path:
        report_names += (COMPARISON_WORKBOOK_NAME,)
    for filename in report_names:
        target = require_unlinked_export_path(out / filename)
        if etabs_path:
            refuse_source_overwrite(target, [etabs_path])
    require_unlinked_export_path(template)
    using_template = bool(etabs_path and template.is_file() and template.samefile(etabs_path))
    if etabs_path:
        with Path(etabs_path).open(encoding='utf-8-sig',newline='') as stream:
            etabs_rows=list(csv.DictReader(stream))
    out.mkdir(parents=True,exist_ok=True)
    source_issues=[]
    with operation_timing(out, 'ETABS comparison evidence collection'):
        rows=collect(folder,source_issues,results_root=results_root,
                     expected_support_case=expected_support_case,
                     expected_mass_policy=expected_mass_policy)
    with operation_timing(out, 'ETABS comparison export'):
        compared = None
        if etabs_rows is not None:
            compared = compare(rows, etabs_rows, policy)
            # Finish workbook publication before changing existing CSV evidence.
            export_excel(out, rows, etabs_rows, compared, policy or {})
        if not rows:
            source_issues.append('ZERO_SOURCE_MATCHED_ROWS: Check result location, '
                                 'model SHA, limit state and completed solver outputs.')
        (out/'Comparison_Source_Exclusions.json').write_text(json.dumps(source_issues,indent=2),encoding='utf-8')
        def write(p,rr,fields):
            with p.open('w',newline='',encoding='utf-8-sig') as h:
                w=csv.DictWriter(h,fieldnames=fields,extrasaction='ignore')
                w.writeheader();w.writerows(rr)
        output_fields=FIELDS+['value','source_file','source_execution_status','status','support_case','seismic_mass_policy']
        write(out/'OpenSees_Normalized.csv',rows,output_fields)
        if not using_template:
            draft=[{**{k:r[k] for k in FIELDS},'value':''} for r in rows]
            existing=None
            if template.is_file():
                with template.open(encoding='utf-8-sig',newline='') as stream:
                    existing=list(csv.DictReader(stream))
            if existing is None or (existing!=draft and not any(r.get('value') for r in existing)):
                write(template,draft,FIELDS+['value'])
        if compared is not None:
            if direct:
                native_source.parent.mkdir(parents=True,exist_ok=True)
                write(native_source,etabs_rows,_NATIVE_FIELDS)
            fields=list(dict.fromkeys(FIELDS+['value','source_file','etabs_value','difference',
                                           'percent_difference','status','note','matching_key']))
            write(out/'Comparison.csv',compared,fields)
            result=compared
        else:
            result=rows
            write(out/'Comparison.csv',rows,output_fields)
        (out/'Comparison_Guide.txt').write_text(GUIDE,encoding='utf-8')
        (out/'Comparison_Execution_Profile.json').write_text(json.dumps(dict(support_case=expected_support_case,seismic_mass_policy=expected_mass_policy,source_identity_status='REVIEW_EACH_ROW'),indent=2),encoding='utf-8')
        (out/'run.json').write_text(json.dumps(
            dict(elapsed_s=time.perf_counter()-start,row_count=len(result),
                 etabs_file=str(native_source or ''),direct_api=direct,
                 evidence_verified=bool((policy or {}).get('assumptions_verified')),
                 scope=GUIDE),indent=2),encoding='utf-8')
        return result,out


def verify_native_bundle(root, edb, expected_model_sha256):
    """Verify one immutable-identity native API evidence set before auto-reuse.

    [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md §C]
    Never auto-accept a hand-edited reference CSV, stale model hash,
    opposite EDB path or a merely named 6 m-wall workbook.
    """
    from components.validation.etabs_direct_api import fingerprint, validate_mapping
    root=Path(root)
    csv_path=root/'ETABS_API_Normalized.csv'
    provenance=root/'ETABS_API_Provenance.json'
    mapping_file=root/'ETABS_API_Mapping_SELECTED.json'
    if not all(p.is_file() for p in (csv_path,provenance,mapping_file)):
        return None,'Missing approved native ETABS CSV, mapping or provenance'
    try:
        evidence=json.loads(provenance.read_text(encoding='utf-8-sig'))
        mapping=json.loads(mapping_file.read_text(encoding='utf-8-sig'))
        if not isinstance(evidence,dict) or not isinstance(mapping,dict):
            return None,'Native ETABS mapping/provenance must be JSON objects'
        if not mapping.get('assumptions_verified') is True:
            return None,'Native ETABS mapping is not approved'
        approved_cases=validate_mapping(mapping)
        same_source=(Path(str(evidence.get('edb_path',''))).resolve()==Path(edb).resolve()
                     and Path(str(mapping.get('source_edb',''))).resolve()==Path(edb).resolve()
                     and evidence.get('edb_sha256')==fingerprint(edb))
        if not same_source:
            return None,'Original source EDB path/SHA mismatch'
        if not expected_model_sha256 or evidence.get('source_model_sha256')!=expected_model_sha256:
            return None,'Assembled model SHA does not match verified ETABS mapping export'
        if evidence.get('native_csv_sha256')!=fingerprint(csv_path):
            return None,'Native ETABS CSV SHA mismatch or missing provenance; re-read same EDB'
        if 'mapping_sha256' in evidence and evidence['mapping_sha256']!=fingerprint(mapping_file):
            return None,'Native ETABS mapping SHA mismatch; re-read same EDB'
        with csv_path.open(encoding='utf-8-sig',newline='') as stream:
            values=list(csv.DictReader(stream))
        if not values:
            return None,'Native ETABS CSV has zero analyzed result rows'
        required=tuple(k for k in FIELDS if k!='axis')+('value',)
        keys=set()
        esm_cases={tuple(case[name] for name in ('limit_state','case','axis')):case
                   for case in approved_cases if case['method']=='ESM'}
        if esm_cases and not evidence.get('mapping_sha256'):
            return None,'Native ESM provenance must include the approved mapping SHA'
        esm_points={key:{point['etabs_point'] for point in case['points']}
                    for key,case in esm_cases.items()}
        for row in values:
            if any(not str(row.get(k,'')).strip() for k in required):
                return None,'ETABS normalized CSV has blank source/response identity fields'
            if row.get('method')!='MODAL' and not str(row.get('axis','')).strip():
                return None,'Directional ETABS normalized CSV has missing axis'
            if not math.isfinite(float(row['value'])):
                return None,'ETABS native row has nonfinite numerical value'
            if row['method']=='ESM':
                case_key=tuple(row[field] for field in ('limit_state','case','axis'))
                case=esm_cases.get(case_key)
                if (case is None or row['basis']!='static_elastic_increment' or
                    row['metric']!='displacement' or row['unit']!='m' or
                    row['location'] not in esm_points[case_key] or
                    any(row.get(key)!=value for key,value in {
                        'etabs_source_case':case['etabs_case'],
                        'etabs_gravity_case':case.get('etabs_gravity_case') or '',
                        'etabs_displacement_basis':case['static_displacement_basis'],
                        'support_case':case['support_case'],
                        'seismic_mass_policy':case['seismic_mass_policy'],
                    }.items())):
                    return None,'Native ESM point row differs from the approved case, point or displacement basis'
            key=tuple(str(row.get(field,'')).strip() for field in FIELDS)
            if key in keys:
                return None,'ETABS native CSV maps multiple results to the same response key'
            keys.add(key)
        return csv_path,'Source EDB, assembled model, mapping and native CSV SHA verified'
    except (OSError,ValueError,TypeError,OverflowError,KeyError) as exc:
        return None,'Native source verification failed: '+str(exc)


def find_verified_etabs_csv(source_folder, results_root):
    """Auto-select approved live API evidence from current or source-owned runs.

    [REF docs/source/components/validation/etabs_comparison.py.md]
    No filename similarity is ever used as a source-identity assertion.
    Only SHA-matched source EDB, assembled model and reference files qualify.
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_layout import canonical_stage_folder, export_root_for
    from components.validation.etabs_direct_api import fingerprint
    folder=Path(source_folder)
    model=folder/'OpenSees_Complete_Model_Data_V118.json'
    try:
        require_unlinked_export_path(folder)
        selected = (require_unlinked_export_path(results_root).resolve()
                    if results_root is not None else None)
        edb=_bound_source_edb(folder)
    except (OSError,ValueError,TypeError,AttributeError) as exc:
        return None,str(exc)
    if not model.is_file():
        return None,'Current assembled model file missing; cannot establish source SHA'
    expected_model=fingerprint(model)
    stage=export_root_for(folder)
    root=selected if selected is not None else stage/'OpenSees_Analysis_Results'
    reasons=[]
    try:
        current, previous = _comparison_destinations(folder, results_root)
    except (OSError, ValueError) as exc:
        # Older review packages can have only a partial run manifest.
        # The separately verified export-level native bundle is still readable.
        current, previous = None, ()
        reasons.append(str(exc))
    candidates=[current,*previous] if current is not None else []
    candidates.append(stage/canonical_stage_folder('ETABS_COMPARISONS')/_COMPARISON_FOLDER)
    if current is not None:
        candidates.append(root/_COMPARISON_FOLDER)
    candidates.extend([
        stage/'05_COMPARISONS'/_COMPARISON_FOLDER,
        folder/'05_COMPARISONS'/_COMPARISON_FOLDER,
        folder/'OpenSees_Analysis_Results'/_COMPARISON_FOLDER,
    ])
    if current is not None and root.name=='02_RESULTS':
        candidates.append(root.parent/'05_COMPARISONS'/_COMPARISON_FOLDER)
    used=set()
    for location in candidates:
        resolved=location.resolve()
        if resolved in used:continue
        used.add(resolved)
        data,note=verify_native_bundle(resolved,edb,expected_model)
        if data:
            return data,'Verified native ETABS data auto-selected: '+str(data)
        if note not in reasons:reasons.append(note)
    return None,'No SHA-verified same-model ETABS API data; '+(' | '.join(reasons[:3]) or 'no sources')


def find_approved_etabs_mapping(source_folder, edb):
    """Get the saved reviewed map for an automatic fresh native read.

    [REF docs/source/components/validation/etabs_comparison.py.md]
    The original source, assembled model and exact approved mapping must match.
    """
    from components.validation.etabs_direct_api import fingerprint, validate_mapping

    folder = Path(source_folder)
    directory = _comparison_output(folder, None)
    path = directory / 'ETABS_API_Mapping_SELECTED.json'
    try:
        evidence = json.loads((directory / 'ETABS_API_Provenance.json').read_text(encoding='utf-8-sig'))
        mapping = json.loads(path.read_text(encoding='utf-8-sig'))
        if (evidence.get('assumptions_verified') is True and mapping.get('assumptions_verified') is True
                and Path(evidence['edb_path']).resolve() == Path(mapping['source_edb']).resolve() == Path(edb).resolve()
                and evidence.get('edb_sha256') == fingerprint(edb)
                and evidence.get('source_model_sha256') == fingerprint(folder / 'OpenSees_Complete_Model_Data_V118.json')
                and evidence.get('mapping_sha256') == fingerprint(path)):
            validate_mapping(mapping)
            return path
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return None


def find_native_reference_csv(source_folder, results_root):
    """Find source-bound native reference data without approving case equivalence.

    [REF docs/source/components/validation/etabs_comparison.py.md]
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_layout import export_root_for
    from components.validation.etabs_direct_api import fingerprint
    try:
        root=require_unlinked_export_path(results_root).resolve()
        selected=_selected_case_run(export_root_for(source_folder),root)
    except (OSError,ValueError,TypeError):
        return None
    if selected:
        root=selected[0]/'02_RESULTS'
    if root.name!='02_RESULTS':
        return None
    directory=root.parent/'05_COMPARISONS'/'ETABS_NATIVE_REFERENCE'
    csv_path=directory/'ETABS_Native_Reference.csv'
    provenance=directory/'ETABS_Native_Reference_Provenance.json'
    if not (csv_path.is_file() and provenance.is_file()):
        return None
    try:
        evidence=json.loads(provenance.read_text(encoding='utf-8-sig'))
        edb=_bound_source_edb(source_folder)
        if (isinstance(evidence,dict) and edb and
            evidence.get('run_id')==root.parent.name and
            Path(evidence['source_edb']).resolve()==Path(edb).resolve() and
            evidence.get('source_edb_sha256')==fingerprint(edb) and
            evidence.get('csv_sha256')==fingerprint(csv_path)):
            return csv_path
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        pass
    return None


def launch(parent,folder,results_root=None):
 """Open the ETABS comparison window with filters, load and export actions. [REF docs/source/components/validation/etabs_comparison.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
 import tkinter as tk
 from tkinter import ttk,filedialog,messagebox
 win=tk.Toplevel(parent);win.title('ETABS comparison — verified source / cases');win.geometry('1200x750')
 path=tk.StringVar();status=tk.StringVar()
 support_filter=tk.StringVar(value='PHYSICAL_32')
 mass_filter=tk.StringVar(value='SOURCE_DISTRIBUTED')
 latest={'rows':None,'reading_etabs':False}
 bar=ttk.Frame(win,padding=5);bar.pack(fill='x')
 filter_row=ttk.Frame(bar);filter_row.pack(fill='x',pady=(0,4))
 ttk.Label(filter_row,text='Actual OpenSees foundation case:').pack(side='left')
 ttk.Combobox(filter_row,textvariable=support_filter,
              values=('PHYSICAL_32','SOURCE_76','WALL_BASE_97'),
              state='readonly',width=19).pack(side='left',padx=(4,16))
 ttk.Label(filter_row,text='Executed seismic mass operator:').pack(side='left')
 ttk.Combobox(filter_row,textvariable=mass_filter,
              values=('SOURCE_DISTRIBUTED','STORY_LUMPED_NBC'),
              state='readonly',width=22).pack(side='left',padx=5)
 ttk.Label(filter_row,text='Older 76-restraint MRSM JSON without identity stays NOT_COMPARABLE.',
           foreground='#953b19').pack(side='left',padx=8)
 file_row=ttk.Frame(bar);file_row.pack(fill='x',pady=(0,4))
 ttk.Label(file_row,text='Native ETABS normalized CSV (optional):').pack(side='left',padx=(0,5))
 ttk.Entry(file_row,textvariable=path,width=65).pack(side='left',fill='x',expand=True)
 actions=ttk.Frame(bar);actions.pack(fill='x')
 def browse():
  if latest['reading_etabs']:return
  p=filedialog.askopenfilename(parent=win,title='Normalized ETABS CSV',filetypes=[('CSV','*.csv')])
  if p:
   path.set(p)
   refresh()
 ttk.Button(actions,text='Load native ETABS CSV',command=browse).pack(side='left')
 comparison_root=(Path(results_root).expanduser().resolve() if results_root is not None
                  else Path(folder)/'OpenSees_Analysis_Results')
 comparison_output=_comparison_output(Path(folder),results_root)
 def template_for_current_edb(chosen=None):
  """Create discoverable INCOMPLETE source-bound mapping, never a verified file."""
  from components.validation.etabs_direct_api import mapping_template
  if chosen is None:
   try:chosen=str(_bound_source_edb(folder))
   except (OSError,ValueError,TypeError,AttributeError) as exc:
    status.set(str(exc))
    return
  if not chosen:return
  destination=comparison_output/'ETABS_API_Mapping_TEMPLATE.json'
  destination.parent.mkdir(parents=True,exist_ok=True)
  if not destination.exists():
   destination.write_text(
       json.dumps(mapping_template(chosen),indent=2),encoding='utf-8')
  status.set('INCOMPLETE MAPPING TEMPLATE (NOT VERIFIED): '+str(destination))
  messagebox.showinfo('ETABS case/story mapping template',
      'Template location:\n'+str(destination)+
      '\n\nFill real ETABS case names, exact story IDs and comparison basis. '
      'For ESM, provide reviewed point names, support and mass settings, and the signed static displacement basis. Remove unused case examples. '
      'Keep source_edb equal to the selected original EDB; verify matching SHA. '
      'Never select OpenSees_Source_Model_Metadata_V118.json as a case mapping.',
      parent=win)
 ttk.Button(actions,text='Create / locate mapping TEMPLATE',
            command=template_for_current_edb).pack(side='left',padx=3)
 def _mapping_file_is_selected_source(path,chosen):
  """Only JSON objects with exact source EDB are eligible for selection."""
  try:
   data=json.loads(Path(path).read_text(encoding='utf-8-sig'))
   if not isinstance(data,dict):
    return False
   return Path(str(data.get('source_edb',''))).resolve()==Path(chosen).resolve()
  except (OSError,ValueError,TypeError):
   return False
 def direct_api(approved_config=None):
  """Read native results in a COM STA thread using the reviewed map."""
  if latest['reading_etabs']:return
  import threading
  try:chosen=str(_bound_source_edb(folder))
  except (OSError,ValueError,TypeError,AttributeError) as exc:
   status.set(str(exc))
   return
  previous=comparison_output/'ETABS_API_Mapping_SELECTED.json'
  verified_previous,_=find_verified_etabs_csv(folder,comparison_root)
  if verified_previous:
   previous=verified_previous.parent/'ETABS_API_Mapping_SELECTED.json'
  config=(str(approved_config) if approved_config is not None else
          str(previous) if previous.is_file() and
          _mapping_file_is_selected_source(previous,chosen)
          else filedialog.askopenfilename(
              parent=win,title='Select verified case-and-story mapping JSON',
              filetypes=[('Mapping JSON','*.json')]))
  if not config:
   template_for_current_edb(chosen)
   return
  support=support_filter.get();mass=mass_filter.get()
  def worker():
   from components.inputs.output_contract import atomic_json
   from components.validation.etabs_direct_api import connect_and_extract, fingerprint, validate_mapping
   try:
    import comtypes
    comtypes.CoInitialize()
    try:
     if approved_config is not None and find_approved_etabs_mapping(folder,chosen)!=approved_config:
      raise ValueError('The saved ETABS case mapping or its source changed before extraction.')
     mapping=json.loads(Path(config).read_text(encoding='utf-8-sig'))
     validate_mapping(mapping)
     if Path(mapping['source_edb']).resolve()!=Path(chosen).resolve():
      raise ValueError('Selected EDB and mapping JSON source_edb differ. '
                       'EDB: '+str(Path(chosen).resolve())+
                       ' | mapping source: '+str(Path(mapping['source_edb']).resolve())+
                       '. Do not disable source-identity verification.')
     if mapping.get('assumptions_verified') is not True:
      raise ValueError('This case/story mapping remains a TEMPLATE (not verified). '
                       'Complete the true ETABS cases, matching story IDs, modal pairing '
                       'and basis checks before using Direct ETABS API.')
     model_source=Path(folder)/'OpenSees_Complete_Model_Data_V118.json'
     edb_sha=fingerprint(chosen)
     model_sha=fingerprint(model_source)
     extracted=connect_and_extract(folder,mapping,automatic=True)
     if edb_sha!=fingerprint(chosen) or model_sha!=fingerprint(model_source):
      raise ValueError('ETABS source or OpenSees assembled model changed during extraction.')
     compared,out=save(folder,etabs_rows=extracted,policy=mapping,
                      results_root=results_root,
                      expected_support_case=support,expected_mass_policy=mass)
     reference=_comparison_output(Path(folder),None)
     mapping_file=reference/'ETABS_API_Mapping_SELECTED.json'
     atomic_json(mapping_file,mapping)
     provenance={"edb_path":str(Path(chosen).resolve()),"edb_sha256":edb_sha,
                 "source_model_sha256":model_sha,
                 "native_csv_sha256":fingerprint(reference/'ETABS_API_Normalized.csv'),
                 "mapping_sha256":fingerprint(mapping_file),
                 "mapping_path":str(Path(config).resolve()),
                 "row_count":len(extracted),"assumptions_verified":bool(mapping.get('assumptions_verified'))}
     atomic_json(reference/'ETABS_API_Provenance.json',provenance)
    finally:comtypes.CoUninitialize()
    def done():
     csv_file=reference/'ETABS_API_Normalized.csv'
     latest.update(rows=compared,reading_etabs=False,
                   approved_auto_csv=str(csv_file.resolve()))
     path.set(str(csv_file))
     if (support_filter.get(),mass_filter.get())!=(support,mass):
      refresh()
      return
     show_rows(compared)
     counts={k:sum(row.get('status')==k for row in compared) for k in ('PASS','FAIL','NOT_COMPARABLE','MISSING_ETABS','MISSING_OPENSEES')}
     status.set('Direct ETABS API complete. '+str(counts)+' | Excel/chart: '+str(out/'ETABS_OpenSees_Equivalence.xlsx'))
    win.after(0,done)
   except Exception as exc:
    def failed(error=str(exc)):
     latest['reading_etabs']=False
     status.set('Direct ETABS comparison unavailable. '+error)
     if approved_config is None:
      messagebox.showerror('ETABS direct API not comparable',error,parent=win)
    win.after(0,failed)
  latest['reading_etabs']=True
  status.set('Reading the exact source EDB or an isolated copy of its saved results…')
  threading.Thread(target=worker,daemon=True).start()
 ttk.Button(bar,text='Direct ETABS API / EDB…',command=direct_api).pack(side='left')
 def observe_native(auto=False, source_edb=None):
  """Show read-only native ETABS values even before mapping is approved.

  Raw signed BaseReact quantities are NOT silently relabelled CQC scaled
  data; reviewed case/point mapping is still required to populate
  etabs_value / percent_difference for physical comparison.
  """
  if latest['reading_etabs']:return
  import threading
  try:chosen=str(source_edb or _bound_source_edb(folder))
  except (OSError,ValueError,TypeError,AttributeError) as exc:
   status.set(str(exc))
   return
  def worker():
   """Read raw native ETABS base reactions in a COM-initialised background thread.

   Writes a timestamped ``Native_Observed`` snapshot (JSON and CSV) and schedules the display
   panel. The EDB is not modified; the rows are not case or basis matched.
   """
   try:
    import comtypes
    comtypes.CoInitialize()
    try:
     from components.validation.etabs_direct_api import discover_native_base_reactions, read_native_comparison_source
     with operation_timing(comparison_output, 'ETABS native reactions read'):
      evidence=read_native_comparison_source(chosen,
          lambda sap, loaded: discover_native_base_reactions(sap,chosen,loaded_edb=loaded))
     columns=('etabs_case','case_kind','step_type','step_number','Fx_kN','Fy_kN','Fz_kN','Mx_kNm','My_kNm','Mz_kNm')
     if not auto:
      from datetime import datetime,timezone
      snapshot=(comparison_output/'Native_Observed'/
                datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ'))
      snapshot.mkdir(parents=True,exist_ok=False)
      metadata=snapshot/'ETABS_Native_Observed.json'
      metadata.write_text(json.dumps(evidence,indent=2),encoding='utf-8')
      write_rows=snapshot/'ETABS_Native_Observed.csv'
      with write_rows.open('w',newline='',encoding='utf-8-sig') as output:
       writer=csv.DictWriter(output,fieldnames=columns,extrasaction='ignore')
       writer.writeheader();writer.writerows(evidence['rows'])
    finally:
     comtypes.CoUninitialize()
    def done():
     """Show the raw native ETABS reaction rows in a panel on the UI thread.

     Also offers an explicitly unverified preview link between one raw ETABS row and one MRSM BASE
     base_shear row; the linked row is marked RAW_ETABS_PREVIEW_NOT_COMPARABLE.
     """
     latest['native_observations']=evidence
     latest['reading_etabs']=False
     status.set('ETABS SOURCE OBSERVED: '+str(len(evidence['rows']))+
                ' raw reaction rows from exact EDB; '+str(len(evidence['excluded']))+
                ' case read exceptions. Reviewed native case and response mapping is required.'+
                ('' if auto else ' '+str(snapshot)))
     if auto:
      preview=[]
      for row in evidence['rows']:
       for axis in ('X','Y'):
        preview.append(dict(method='ETABS',case=row['etabs_case'],axis=axis,location='BASE',
                            metric='base_reaction',unit='kN',basis='native_signed_reference',
                            etabs_value=row['F'+axis.lower()+'_kN'],status='NATIVE_REFERENCE_ONLY'))
      show_rows((latest['rows'] or [])+preview)
      return
     panel=tk.Toplevel(win);panel.title('Actual native ETABS BaseReact — RAW observations, not mapped comparison')
     panel.geometry('1060x530')
     ttk.Label(panel,text='Read-only native EDB / SHA256: '+str(evidence['source_edb_sha256'])+
               ' | Unpaired signed ETABS reactions. To fill verified etabs_value, use reviewed Direct ETABS API case/story map.',
               wraplength=1000).pack(fill='x',padx=8,pady=7)
     frame=ttk.Frame(panel);frame.pack(fill='both',expand=True,padx=6,pady=5)
     table=ttk.Treeview(frame,columns=columns,show='headings')
     vertical=ttk.Scrollbar(frame,orient='vertical',command=table.yview)
     horizontal=ttk.Scrollbar(frame,orient='horizontal',command=table.xview)
     table.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
     frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
     table.grid(row=0,column=0,sticky='nsew');vertical.grid(row=0,column=1,sticky='ns');horizontal.grid(row=1,column=0,sticky='ew')
     for col in columns:table.heading(col,text=col);table.column(col,width=125,stretch=False)
     for row in evidence['rows']:
      table.insert('','end',values=[row.get(col,'') for col in columns])
     def preview_link():
      """Attach actual signed native force to one selected BASE row as UNVERIFIED PREVIEW."""
      source_selected=table.selection()
      target_selected=tree.selection()
      if len(source_selected)!=1 or len(target_selected)!=1:
       messagebox.showwarning('Select both response rows',
         'Select one actual ETABS native row above and one OpenSees MRSM BASE base_shear row in the comparison table behind this window.',
         parent=panel)
       return
      ref=table.item(source_selected[0],'values')
      item=tree.item(target_selected[0],'values')
      native=dict(zip(columns,ref))
      current=dict(zip(cols,item))
      if current.get('method')!='MRSM' or current.get('metric')!='base_shear' or current.get('location')!='BASE' or current.get('axis') not in ('X','Y'):
       messagebox.showerror('Unsupported comparison preview',
         'Raw ETABS BaseReact can only be preview-linked to an OpenSees MRSM BASE base_shear row. Story response, modal modes and drift need their exact source/mapping.',
         parent=panel)
       return
      direction=current['axis']
      native_component='Fx_kN' if direction=='X' else 'Fy_kN'
      raw_value=float(native[native_component])
      # Record the ACTUAL RAW signed ETABS reaction, with no fictitious
      # CQC/NBC force normalization, percentage comparison or PASS status.
      tree.set(target_selected[0],'etabs_value',format(raw_value,'.9g'))
      tree.set(target_selected[0],'percent_difference','')
      tree.set(target_selected[0],'status','RAW_ETABS_PREVIEW_NOT_COMPARABLE')
      status.set('RAW PREVIEW ONLY: OpenSees '+str(current.get('case'))+
                ' shown alongside '+str(native['etabs_case'])+'/'+str(native['step_type'])+
                ' native '+native_component+'. No response-basis approval; exact mapping and CQC/force-scaling review required.')
     ttk.Button(panel,text='Preview-link selected ETABS base reaction to highlighted MRSM BASE row (NOT verified)',
                command=preview_link).pack(anchor='w',padx=8,pady=5)
     ttk.Label(panel,text='Source snapshot: '+str(write_rows),wraplength=1040).pack(anchor='w',padx=8,pady=4)
     ttk.Button(panel,text='Close',command=panel.destroy).pack(anchor='e',padx=8,pady=4)
    win.after(0,done)
   except Exception as exc:
    def failed(error=str(exc)):
     latest['reading_etabs']=False
     status.set('Native ETABS read unavailable. '+error+' | Source: '+chosen)
     if not auto:messagebox.showerror('Native ETABS observation unavailable',error,parent=win)
    win.after(0,failed)
  latest['reading_etabs']=True
  status.set('Reading saved native base reactions from the exact source EDB…')
  threading.Thread(target=worker,daemon=True).start()

 ttk.Button(bar,text='Read native ETABS values (live, read-only)',command=observe_native).pack(side='left',padx=3)

 ttk.Label(win,text=GUIDE,wraplength=1150).pack(fill='x');ttk.Label(win,textvariable=status,wraplength=1150).pack(fill='x')
 frame=ttk.Frame(win);frame.pack(fill='both',expand=True);cols=FIELDS+['value','etabs_value','percent_difference','status','source_execution_status'];tree=ttk.Treeview(frame,columns=cols,show='headings');sy=ttk.Scrollbar(frame,command=tree.yview);sx=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview);tree.configure(yscrollcommand=sy.set,xscrollcommand=sx.set);tree.grid(row=0,column=0,sticky='nsew');sy.grid(row=0,column=1,sticky='ns');sx.grid(row=1,column=0,sticky='ew');frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
 for c in cols:tree.heading(c,text=c);tree.column(c,width=_COLUMN_WIDTHS.get(c,150),stretch=False)
 def show_rows(rows):
  """Replace the comparison table contents, listing rows that have an ETABS value last.

  Args:
      rows: Row dictionaries keyed by the table columns.
  """
  tree.delete(*tree.get_children())
  for row in sorted(rows,key=lambda r:r.get('etabs_value') is None):
   tree.insert('','end',values=['' if row.get(c) is None else row[c] for c in cols])
 def refresh(*, verified_csv=None):
  if latest['reading_etabs']:return False
  try:
   selected=path.get()
   policy=None
   if selected and latest.get('approved_auto_csv')==str(Path(selected).resolve()):
    if verified_csv is None:
     from components.validation.etabs_direct_api import fingerprint
     model_file=Path(folder)/'OpenSees_Complete_Model_Data_V118.json'
     verified_csv,note=verify_native_bundle(Path(selected).parent,_bound_source_edb(folder),fingerprint(model_file))
     if verified_csv is None:
      raise ValueError('Saved ETABS reference is no longer current. '+note)
    policy=json.loads((verified_csv.parent/'ETABS_API_Mapping_SELECTED.json').read_text(encoding='utf-8-sig'))
   rows,out=save(folder,selected,policy=policy,results_root=results_root,
                 expected_support_case=support_filter.get(),expected_mass_policy=mass_filter.get())
   latest['rows']=rows
   native_loaded=bool(selected)
   show_rows(comparison_display_rows(rows,native_loaded=native_loaded))
   if not rows:
    audit=out/'Comparison_Source_Exclusions.json'
    reasons=json.loads(audit.read_text(encoding='utf-8')) if audit.is_file() else []
    status.set('NO COMPARABLE SAVED RESULTS. Check model SHA256, limit state, response-run completion and export folder. Exclusions: '+str(audit))
    tree.insert('','end',values=('NO_DATA','','','','','No source-matched OpenSees responses','','','', '', '', 'NOT_COMPARABLE'))
    (out/'NO_COMPARABLE_RESULTS.txt').write_text(
        'No source-model and limit-state-matched OpenSees response was imported.\\n'
        'Do not interpret an empty comparison as zero structural response.\\n'
        'Check excluded files in Comparison_Source_Exclusions.json.\\n'
        'Reasons: '+json.dumps(reasons,indent=2),encoding='utf-8')
   else:
    native_count=sum(r.get('etabs_value') is not None for r in rows)
    excluded_count=sum(bool(r.get('source_execution_status')) and
                       r['source_execution_status']!='SOURCE_IDENTIFIED_NOT_NATIVE_ETABS_APPROVED' for r in rows)
    if not native_loaded:
     status.set(f'{native_count} ETABS values | {excluded_count} OpenSees rows need execution or basis evidence | {out}')
    else:
     source='Verified ETABS source' if policy else 'Imported ETABS reference for review'
     status.set(f'{source} | {native_count} matched ETABS values / {len(rows)} rows | '
                f'{excluded_count} OpenSees rows need execution or basis evidence | Report: {out}')
   return True
  except Exception as e:
   status.set('Comparison unavailable. '+str(e))
   messagebox.showerror('Comparison inputs',str(e),parent=win)
   return False
 def plot():
  """Plot the ETABS series for the selected table row in a new window.

  Warns when no source-matched series exists; no zero values are invented.
  """
  selected=tree.selection()
  if not selected:messagebox.showinfo('Select quantity','Select a comparison row first.',parent=win);return
  key=tree.item(selected[0],'values')
  rows=latest['rows'] or []
  subset=[r for r in rows if all(str(r.get(k,''))==key[cols.index(k)] for k in ('method','limit_state','case','axis','metric','unit','basis'))]
  if not subset:
   messagebox.showwarning('No solved response','No verified source-matched response series for this selection. Review Comparison_Source_Exclusions.json; do not plot invented zeros.',parent=win)
   return
  from matplotlib.figure import Figure
  from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg,NavigationToolbar2Tk
  panel=tk.Toplevel(win);panel.title('Exact case comparison: '+key[2]);panel.geometry('950x650');fig=Figure(figsize=(9,6),layout='constrained');ax=fig.add_subplot();x=list(range(len(subset)));ax.plot(x,[r['value'] for r in subset],marker='o',label='OpenSees')
  if any(r.get('etabs_value') is not None for r in subset):ax.plot(x,[r.get('etabs_value') if r.get('etabs_value') is not None else float('nan') for r in subset],marker='x',label='ETABS')
  ax.set(xlabel='Location / mode',ylabel=key[5]+' ('+key[6]+')',title=key[0]+' '+key[1]+' '+key[2]+' | '+key[7]);ax.set_xticks(x,[r['location'] for r in subset],rotation=60);ax.legend();ax.grid(alpha=.2);canvas=FigureCanvasTkAgg(fig,master=panel);canvas.get_tk_widget().pack(fill='both',expand=True);NavigationToolbar2Tk(canvas,panel);canvas.draw()
 ttk.Button(bar,text='Plot selected case / metric',command=plot).pack(side='left')
 ttk.Button(bar,text='Refresh / export CSV' ,command=refresh).pack(side='left')
 def retry_auto():
  if latest['reading_etabs']:return
  candidate,note=find_verified_etabs_csv(folder,comparison_root)
  if candidate:
   path.set(str(candidate))
   latest['approved_auto_csv']=str(Path(candidate).resolve())
   refresh(verified_csv=candidate)
   return
  path.set('')
  latest.pop('approved_auto_csv',None)
  if not refresh():return
  raw=find_native_reference_csv(folder,comparison_root)
  if raw is not None:
   status.set('Exact-source native reference available for review. Case and response basis remain unverified. '+str(raw))
   return
  try:edb=_bound_source_edb(folder)
  except (OSError,ValueError,TypeError,AttributeError) as exc:
   status.set('Automatic ETABS comparison unavailable. '+str(exc))
   return
  approved=find_approved_etabs_mapping(folder,edb)
  if approved is not None:
   direct_api(approved)
   return
  status.set('Exact source EDB: '+str(edb)+' | '+note)
  observe_native(auto=True,source_edb=edb)
 ttk.Button(bar,text='Auto compare with source ETABS',command=retry_auto).pack(side='left')
 win.after_idle(retry_auto)
 return win
