"""Storey gravity ledger from exact assembled source nodal contributions."""
from pathlib import Path
from functools import lru_cache
import csv,json,math,hashlib,shutil,datetime,time
from OpenSees_Timing_V130 import timed_outputs

COLUMNS=['beam_self_weight_kN','column_self_weight_kN','brace_self_weight_kN','shear_wall_self_weight_kN','slab_self_weight_kN','other_self_weight_kN','floor_finish_kN','partition_kN','other_dead_kN','live_kN','storage_live_kN','roof_live_kN','unclassified_kN']

def classify(component,pattern,pattern_type=None,*,explicit_category=None):
    """Classify a source gravity contribution without changing its weight.

    Args:
        component: Source contribution type.
        pattern: Original ETABS load pattern.
        pattern_type: Optional native ETABS pattern type.
        explicit_category: Optional reviewed load-category override.

    Returns:
        Existing report column and gravity load class.

    References:
        [REF docs/source/components/gravity/storey_loads.py.md]
        [REF components/model/load_case_purpose.py]
        [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]

    Limitations:
        Native gravity-only fallback does not certify NBC Table 5-1
        occupancy classification. No seismic mass factor is applied here.
    """
    if component.startswith('self_weight_'):
        kind=component[len('self_weight_'):].replace(' ','_')
        return {'beam':'beam','column':'column','brace':'brace','shear_wall':'shear_wall','slab':'slab','floor':'slab'}.get(kind,'other')+'_self_weight_kN','DEAD'
    from components.model.load_case_purpose import classify_load_pattern
    category=classify_load_pattern(pattern,explicit_category=explicit_category)
    name=pattern.casefold().replace('_',' ').replace('-',' ')
    if category=='STORAGE_LIVE':return 'storage_live_kN','LIVE'
    if category=='ROOF_LIVE':return 'roof_live_kN','LIVE'
    if category=='OTHER_LIVE':return 'live_kN','LIVE'
    if category=='DEAD':
        if 'finish' in name:return 'floor_finish_kN','DEAD'
        if 'partition' in name:return 'partition_kN','DEAD'
        return 'other_dead_kN','DEAD'
    # The full-gravity ledger may use native pattern types for unclassified
    # names; that fallback does not certify a Table 5-1 occupancy category.
    if 'roof' in name and pattern_type==11:return 'roof_live_kN','LIVE'
    if pattern_type in (3,4,11):return 'live_kN','LIVE'
    if pattern_type in (1,2):return 'other_dead_kN','DEAD'
    return 'unclassified_kN','UNCLASSIFIED'

def _classification_lookup():
    """Reuse identical load classifications within one gravity ledger export.

    Returns:
        Callable with the existing classify signature and exact result tuples.
    References:
        [REF docs/source/components/gravity/storey_loads.py.md]
    Limitations:
        Cache only ordinary immutable source strings and native integer types.
        Do not cache errors or retain state across exports. This does not
        classify occupancy independently or change any load or mass factor.
    """
    @lru_cache(maxsize=256)
    def cached(component, pattern, pattern_type, explicit_category):
        return classify(component, pattern, pattern_type,
                        explicit_category=explicit_category)

    def lookup(component, pattern, pattern_type=None, *, explicit_category=None):
        if (type(component) is str and type(pattern) is str
                and (pattern_type is None or type(pattern_type) is int)
                and (explicit_category is None or type(explicit_category) is str)):
            return cached(component, pattern, pattern_type, explicit_category)
        return classify(component, pattern, pattern_type,
                        explicit_category=explicit_category)

    return lookup


def _floor_lookup(groups):
    """Reuse exact original floor selections within one read-only export."""
    # Do not round elevations or rewrite the comparison at floor boundaries.
    # The input groups are already sorted and unchanged during this export.
    @lru_cache(maxsize=256)
    def lookup(z):
        return next((g for g in groups if g['master_xyz'][2]>=z-1e-7),None)
    return lookup


@timed_outputs('Storey gravity load classification and workbook','folder',hash_artifacts=True)
def export_storey_gravity(folder,data,config,pattern_types=None,*,generate_workbook=True,
                          source_folder=None, model_sha256=None):
    """Publish the reconciled configured gravity source-load ledger.

    Args:
        folder: Derived export directory.
        data: Assembled source contributions and node elevations (m).
        config: Existing declared gravity factors and load categories.
        pattern_types: Optional native load-pattern types.
        generate_workbook: Generate the optional detailed formula workbook.

    Returns:
        Storey and source detail ledger, signed loads in kN.

    Raises:
        ValueError: Ledger mismatch or invalid output/source evidence.

    References:
        [REF docs/source/components/gravity/storey_loads.py.md]
        [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]

    Limitations:
        The configured source ledger is not a solved reaction or storey-force
        result. Full unfactored gravity and seismic weight remain distinct.
    """
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);pattern_types=pattern_types or {}
    source_folder=Path(source_folder) if source_folder is not None else folder
    groups=sorted(data.get('diaphragms',[]),key=lambda g:g['master_xyz'][2]);nodes=data['nodes'];base=float(data['base_z_m'])
    floor_at = _floor_lookup(groups)
    classify_at = _classification_lookup()
    rows={};details={}
    def row(key,z):
        if key not in rows:rows[key]=dict(storey=key,elevation_m=z,**{c:0. for c in COLUMNS},dead_total_kN=0.,live_total_kN=0.,unfactored_total_kN=0.,applied_dead_kN=0.,applied_live_kN=0.,applied_unclassified_kN=0.,applied_total_kN=0.,configured_mass_source_weight_kN=0.)
        return rows[key]
    for item in data.get('load_provenance',[]):
        xyz=nodes.get(item['node'],nodes.get(str(item['node'])));z=float(xyz[2])
        g=floor_at(z)
        label='BASE' if z<=base+1e-7 else ('Storey '+str(g['storey_number']) if g else 'UNASSIGNED ABOVE FLOORS')
        level=base if label=='BASE' else (g['master_xyz'][2] if g else z)
        out=row(label,level);column,kind=classify_at(item.get('component','unknown'),item['pattern'],pattern_types.get(item['pattern']),explicit_category=config.get('seismic_load_categories',{}).get(item['pattern']))
        value=item['downward_kN'];factor=float(config['gravity_factors'][item['pattern']]);applied=value*factor
        out[column]+=value;out['unfactored_total_kN']+=value;out['applied_total_kN']+=applied
        out['configured_mass_source_weight_kN']+=value*float(config['mass_factors'][item['pattern']])
        if kind=='DEAD':out['dead_total_kN']+=value;out['applied_dead_kN']+=applied
        elif kind=='LIVE':out['live_total_kN']+=value;out['applied_live_kN']+=applied
        else:out['applied_unclassified_kN']+=applied
        key=(label,item.get('source','unknown'),item.get('component','unknown'),item['pattern'],column,kind,factor)
        details[key]=details.get(key,0.)+value
    table=sorted(rows.values(),key=lambda r:r['elevation_m'])
    actual=sum(r['applied_total_kN'] for r in table);expected=float(data['total_downward_load_kN'])
    if not math.isclose(actual,expected,rel_tol=1e-10,abs_tol=1e-6):raise ValueError(f'Storey gravity ledger mismatch: {actual} vs {expected}')
    detail=[dict(storey=k[0],source=k[1],component=k[2],pattern=k[3],classification=k[4],load_class=k[5],gravity_factor=k[6],unfactored_kN=v,applied_kN=v*k[6]) for k,v in sorted(details.items())]
    note='Equivalent source nodal weights assigned to next diaphragm level above each node; base-node shares retained in BASE. Member weights spanning floors are apportioned by their consistent nodal forces. This is applied load by level, not storey axial force or cumulative storey reaction. Signed downward positive; upward negative. Unknown patterns remain unclassified.'
    # The configured model load and the full independent gravity benchmark
    # are distinct purposes. Do not change the actual model factors here.
    full_total=sum(r['unfactored_total_kN'] for r in table)
    case_totals=dict(full_unfactored_gravity_total_kN=full_total, configured_preload_total_kN=actual,
                     configured_mass_source_weight_before_support_screen_kN=sum(r['configured_mass_source_weight_kN'] for r in table))
    report=dict(rows=table,details=detail,total_applied_kN=actual,assembled_total_kN=expected,
                reconciliation_error_kN=actual-expected,convention=note,
                load_purpose='CONFIGURED_MODEL_LOAD_LEDGER_NOT_SOLVER_RESULT',
                configured_gravity_factors=dict(config['gravity_factors']),
                **case_totals,
                configured_minus_full_gravity_kN=actual-full_total,
                beam_weight_policy=config.get('etabs_beam_weight_policy','UNKNOWN'),
                source_model_config_sha256=data.get('config_sha256'),
                solver_status='NOT_ASSESSED_BY_LOAD_LEDGER')
    if model_sha256 is not None:
        report['assembled_model_sha256']=model_sha256
    from components.model.load_case_purpose import NBC105_2025_CLAUSE, NBC105_2025_SOURCE
    report['seismic_weight_reference']={'locator':NBC105_2025_CLAUSE,'url':NBC105_2025_SOURCE}
    (folder/'Gravity_Storey_Load_Breakdown_V131.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    for name,values in [('Gravity_Storey_Load_Breakdown_V131.csv',table),('Gravity_Source_Load_Detail_V131.csv',detail)]:
        if values:
            with (folder/name).open('w',newline='',encoding='utf-8-sig') as f:
                w=csv.DictWriter(f,fieldnames=list(values[0]));w.writeheader();w.writerows(values)
    xlsx=folder/'Gravity_Storey_Load_Breakdown_V131.xlsx'
    status=folder/'Gravity_Storey_Workbook_Status_V131.json'
    if not generate_workbook:
        # A previous run's Excel must never masquerade as the current
        # gravity case after rebuilding a source export in the same folder.
        archived=None
        if xlsx.exists():
            if xlsx.is_symlink() or not xlsx.is_file():
                raise ValueError('Previous storey workbook is not a regular source file')
            backup=folder/'09_SOFTWARE_DIAGNOSTICS'/'DEFERRED_GRAVITY_WORKBOOKS'
            backup.mkdir(parents=True,exist_ok=True)
            token=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
            archived=backup/('Gravity_Storey_Load_Breakdown_V131_'+token+'.xlsx')
            shutil.move(str(xlsx),str(archived))
        status.write_text(json.dumps({
            'status':'DEFERRED_FORMULA_WORKBOOK_NOT_A_MODEL_FAILURE',
            'reason':'Expensive openpyxl mesh-cell/node formula expansion deliberately separated from mandatory analysis assembly.',
            'original_xlsx_archived_at':str(archived) if archived else None,
            'source_model_config_sha256':data.get('config_sha256'),
            'gravity_total_kN':expected,
            **case_totals,
            'storey_rows':len(table),
            'detail_rows':len(detail),
            'generation_command':'python -m components.gravity.storey_loads --workbook "'+str(folder)+'"',
            'csv_json_ledger_verified':True},indent=2),encoding='utf-8')
        print(f'[STOREY GRAVITY] {len(table)} levels | applied={actual:.6f} kN | '
              f'reconciliation={actual-expected:.6g} kN | '
              'FORMULA_XLSX=DEFERRED (CSV/JSON verified)',flush=True)
        return report
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill
    wb=Workbook();wb.remove(wb.active)
    for title,values in [('Storey totals',table),('Source detail',detail)]:
        ws=wb.create_sheet(title)
        if values:
            ws.append(list(values[0]))
            for item in values:ws.append(list(item.values()))
            ws.freeze_panes='B2';ws.auto_filter.ref=ws.dimensions
            for c in ws[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='1E3A5F')
            # Header-only sizing: ws.columns materializes every cell in a
            # large source detail sheet and added minutes to large exports.
            for header in ws[1]:
                ws.column_dimensions[header.column_letter].width=min(42,max(16,len(str(header.value))+2))
    readme=wb.create_sheet('Read me')
    readme.append([note])
    for key in ('load_purpose','configured_gravity_factors',*case_totals,
                'configured_minus_full_gravity_kN','beam_weight_policy',
                'source_model_config_sha256','solver_status'):
        value=report[key]
        readme.append([key,json.dumps(value) if isinstance(value,dict) else value])
    readme.append(['Seismic weight and mass source', NBC105_2025_CLAUSE, NBC105_2025_SOURCE])
    readme.cell(readme.max_row,3).hyperlink = NBC105_2025_SOURCE
    readme.append(['Reading this export','Read JSON or CSV for stored numeric ledger values. Excel computes the detailed formula sheets when opened.'])
    if model_sha256 is not None:
        readme.append(['Assembled model SHA-256',model_sha256])
    # A formula workbook may be hundreds of MB. Never save directly over a
    # previously valid artifact or hash the entire XLSX in RAM. The status
    # distinguishes a currently regenerating workbook from a verified one.
    if xlsx.is_symlink() or status.is_symlink():
        raise ValueError('Refusing linked gravity workbook/status destination')
    status.write_text(json.dumps({
        'status':'FORMULA_WORKBOOK_GENERATING',
        'source_model_config_sha256':data.get('config_sha256'),
        'gravity_total_kN':expected,
        **case_totals,
        'previous_workbook_retained_until_commit':xlsx.exists()
    },indent=2),encoding='utf-8')
    try:
        from OpenSees_Load_Path_V141 import add_formula_audit
        _formula_started=time.perf_counter()
        print('[OPTIONAL EXCEL START] Mesh cell/node formula sheets',flush=True)
        add_formula_audit(wb,source_folder,data,config)
        print(f'[OPTIONAL EXCEL DONE] Formula construction: '
              f'{time.perf_counter()-_formula_started:.3f}s',flush=True)
        from components.gravity.workbook_publishing import publish_workbook
        _save_started=time.perf_counter()
        print('[OPTIONAL EXCEL START] Atomic XLSX serialization and SHA256',flush=True)
        digest=publish_workbook(wb,xlsx)
        print(f'[OPTIONAL EXCEL DONE] Atomic XLSX serialization and SHA256: '
              f'{time.perf_counter()-_save_started:.3f}s',flush=True)
        status.write_text(json.dumps({
            'status':'FORMULA_WORKBOOK_READY',
            'source_model_config_sha256':data.get('config_sha256'),
            'gravity_total_kN':expected,
            **case_totals,
            'workbook_sha256':digest,
            'source_detail_rows':len(detail)},indent=2),encoding='utf-8')
    except Exception as exc:
        status.write_text(json.dumps({
            'status':'FORMULA_WORKBOOK_EXPORT_FAILED',
            'source_model_config_sha256':data.get('config_sha256'),
            'gravity_total_kN':expected,
            **case_totals,
            'error_type':type(exc).__name__,
            'previous_workbook_preserved':xlsx.exists()
        },indent=2),encoding='utf-8')
        raise
    print(f'[STOREY GRAVITY] {len(table)} levels | applied={actual:.6f} kN | reconciliation={actual-expected:.6g} kN | FORMULA_XLSX=READY',flush=True)
    return report


def export_saved_storey_gravity(folder, *, review_root=None):
    """Export a saved, hash-matched assembly with an optional isolated ZIP.

    [REF docs/validation/GRAVITY_AND_SETTINGS_REVIEW_EXPORTS.md]
    """
    from components.shared.file_hashing import sha256_file
    from components.inputs.export_mirror import require_unlinked_export_path
    folder=Path(folder).expanduser().resolve()
    report_path=folder/'OpenSees_Complete_Export_Report_V118.json'
    model_path=folder/'OpenSees_Complete_Model_Data_V118.json'
    config_path=folder/'OpenSees_Complete_Model_Config_V118.json'
    if not all(path.is_file() and not path.is_symlink()
               for path in (report_path,model_path,config_path)):
        raise ValueError('Completed source report, assembled model and config required')
    report=json.loads(report_path.read_text(encoding='utf-8-sig'))
    if report.get('assembly_errors') or report.get('elastic_assembled') is not True:
        raise ValueError('Source assembled export is incomplete or has assembly errors')
    model_bytes=model_path.read_bytes()
    config_bytes=config_path.read_bytes()
    data=json.loads(model_bytes.decode('utf-8-sig'))
    cfg=json.loads(config_bytes.decode('utf-8-sig'))
    fingerprint=hashlib.sha256(model_bytes).hexdigest()
    if data.get('config_sha256')!=hashlib.sha256(config_bytes).hexdigest():
        raise ValueError('Config changed since model assembly; refuse stale mesh workbook')
    if not (folder/'OpenSees_Load_Conversion_Audit.json').is_file():
        raise ValueError('Missing original ETABS load audit')
    metadata_path=folder/'OpenSees_Source_Model_Metadata_V118.json'
    metadata=json.loads(metadata_path.read_text(encoding='utf-8-sig')) if metadata_path.is_file() else {}
    source_audit=folder/'OpenSees_Load_Conversion_Audit.json'
    input_hashes={model_path:fingerprint,config_path:data['config_sha256'],
                  source_audit:sha256_file(source_audit)}
    output=folder
    if review_root is not None:
        stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
        output=Path(review_root)/'02_GRAVITY'/'STOREY_LOADS'/'RUNS'/stamp
        require_unlinked_export_path(output)
        output.mkdir(parents=True,exist_ok=False)
    result=export_storey_gravity(output,data,cfg,
                                pattern_types=metadata.get('pattern_types',{}),
                                generate_workbook=True,source_folder=folder,model_sha256=fingerprint)
    if any(sha256_file(path)!=digest for path,digest in input_hashes.items()):
        raise ValueError('Saved assembly inputs changed during the export')
    paths={
        'status':'FORMULA_WORKBOOK_READY',
        'full_unfactored_gravity_total_kN':result['full_unfactored_gravity_total_kN'],
        'configured_preload_total_kN':result['configured_preload_total_kN'],
        'configured_mass_source_weight_before_support_screen_kN':result['configured_mass_source_weight_before_support_screen_kN'],
        'workbook':str(output/'Gravity_Storey_Load_Breakdown_V131.xlsx'),
    }
    if review_root is not None:
        from components.inputs.evidence_archive import publish_case_evidence_zip
        entries=[]
        expected={}
        for suffix,section in (('xlsx','EXCEL'),('csv','CSV'),('json','JSON')):
            artifact=output/f'Gravity_Storey_Load_Breakdown_V131.{suffix}'
            sidecar=output/'00_PROCESSING_METADATA'/'ARTIFACTS'/(artifact.name+'.processing.json')
            metadata=json.loads(sidecar.read_text(encoding='utf-8'))
            if metadata['size_bytes']!=artifact.stat().st_size or metadata['artifact']!=artifact.name:
                raise ValueError(f'Processing sidecar identity differs for {artifact.name}')
            archive_name=f'02_GRAVITY/STOREY_LOADS/{section}/{artifact.name}'
            sidecar_name='00_PROCESSING_METADATA/GRAVITY/'+sidecar.name
            entries.extend([(archive_name,artifact),(sidecar_name,sidecar)])
            expected[archive_name]=metadata['sha256']
            expected[sidecar_name]=sha256_file(sidecar)
        paths['zip']=str(publish_case_evidence_zip(output.parents[1],
            filename=f'Gravity_Storey_Loads_{output.name}.zip', files=entries,
            expected_sha256=expected,overwrite=False,status='SOURCE_LOAD_LEDGER_REVIEW_ONLY'))
    return paths


def main(argv=None):
    """[REF docs/source/components/gravity/storey_loads.py.md] Build Excel without ETABS."""
    import argparse
    parser=argparse.ArgumentParser(description='Generate a storey gravity ledger from a finished source export')
    parser.add_argument('--workbook',action='store_true',required=True)
    parser.add_argument('--review-zip',action='store_true',help='Publish an isolated Excel, CSV, JSON and provenance ZIP')
    parser.add_argument('--output-root',help='Root for the isolated review ZIP and snapshot')
    parser.add_argument('export_folder')
    args=parser.parse_args(argv)
    if args.output_root and not args.review_zip:
        parser.error('--output-root requires --review-zip')
    root=(args.output_root or args.export_folder) if args.review_zip else None
    print(json.dumps(export_saved_storey_gravity(args.export_folder,review_root=root),indent=2))


if __name__=='__main__':
    main()
